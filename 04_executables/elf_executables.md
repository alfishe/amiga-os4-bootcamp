[← Home](../README.md) · [Executables, Linking and 68k Code](README.md)

# ELF Executables — File Format, Loading, Relocation, Seglist

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (dos 53.158, elf.library 53.27); differences in 54.x are marked

## Overview

A program on disk has to be brought into memory before it can run. This article describes the file that the compiler produces for AmigaOS 4, what the loader does with it, and what the loaded program looks like in memory. The whole way from the Shell command or the double click to the first line of `main()`, with the processes that do each step, is in [Program Start](program_start.md); this article is the part from `LoadSeg()` to the entry point. You need it when a program does not start, when you load code yourself, for plug-ins for example, or when you match a crash address with a place in the source.

The format is **ELF** (Executable and Linkable Format), the same that Linux and most Unix systems use. A file consists of *sections*: `.text` holds the code, `.rodata` constants, `.data` variables with a start value, `.bss` variables that begin as zero. Standard ELF tools can read it.

AmigaOS treats the file in its own way, because of its memory model. All programs share one address space, so two programs cannot both live at the address that the linker chose, 0x01000000. The loader therefore places each program where there is room and corrects all absolute addresses in it. That is called *relocation*, and the list of places to correct is part of the file.

A 68k AmigaOS had the same problem and solved it with the HUNK format: a list of blocks, plus a list of longwords to patch. PowerPC code needs more than longword patches, since an address is split over two instructions. So AmigaOS 4 took ELF, but kept the Amiga habit of relocating every program at load time.

The result looks like ELF to every standard tool and behaves like HUNK at run time. The file says "executable, linked at 0x01000000", and the loader ignores that address. The file must carry the relocations that other systems discard at link time. Remove them with `strip -R`, and the program still loads without any error, but every absolute address in it is wrong.[^stripped]

After loading, dos.library still hands out a *seglist*, the linked list of memory blocks that 3.x programs know, though its blocks have a new inner layout.

You should know what a compiler and a linker do. How to build a program is in [Cross Compiling](../12_toolchain/cross_compiling.md), the rules for registers and calls are in [PowerPC ABI](ppc_abi.md).

## Basic Use

In normal work you never touch any of this: the Shell loads and starts a program for you. A program that wants to load code itself needs three calls.

```c fragment
/* Excerpt: load a program file, run it with arguments, unload it. */
BPTR seglist = IDOS->LoadSeg("Work:Tools/convert");

if (seglist != ZERO) {
    int32 rc = IDOS->RunCommand(seglist, 65536, "in.dat out.dat\n", 15);
    printf("return code %ld\n", (long)rc);
    IDOS->UnLoadSeg(seglist);
} else {
    IDOS->PrintFault(IDOS->IoErr(), "convert");
}
```

To look into a file on the computer where you compile, use the tools of the compiler:

```sh
ppc-amigaos-readelf -h myprogram      # type, processor, entry point
ppc-amigaos-readelf -S myprogram      # sections; .rela.text must be there
ppc-amigaos-objdump -d myprogram      # disassembly
```

### Which Call for Which Purpose

| You want to | Use | Not |
|---|---|---|
| Load code or a plug-in and call it | `LoadSeg()` with `GetSegListInfo()` | elf.library directly |
| Find the function in a crash address | `IDebug->ObtainDebugSymbol()` | your own symbol reader |
| Read sections of a file without running it | `OpenElfTags()` with `OET_Filename` | `LoadSeg()` |
| Know if a file is native | `GSLI_Native` or `IsNative()` on the code | the file name |
| Share code between programs | a library, see [Writing a Library](writing_a_library.md) | a seglist passed around |

## Who Loads What

`IDOS->LoadSeg()` is the one entrance for every loadable file. It opens the file and passes it to elf.library or hunk.library, apparently after a look at the first longword.[^loadseg]

```mermaid
flowchart TB
    CMD["Shell command or Workbench"] --> ISS{"Script bit set?"}
    ISS -->|"yes"| SCR["Shell interprets the text"]
    ISS -->|"no"| LS["IDOS->LoadSeg()"]
    LIB["ramlib: OpenLibrary() from disk"] --> LS
    LS -->|"0x7F454C46"| ELF["elf.library"]
    LS -->|"0x000003F3"| HUNK["hunk.library"]
    LS -->|"anything else"| ERR["0, IoErr() = 212"]
    ELF --> SEG["Seglist with ELF handle"]
    HUNK --> SEG2["Seglist of 68k hunks"]
    SEG --> RUN["Native process code"]
    SEG2 --> EMU["68k emulator"]
```

### What LoadSeg() Accepts

`LoadSeg()` checks very little. These are the results for eight small files, loaded and not started:

| File | `LoadSeg()` | `IoErr()` | Segments | Remark |
|---|---|---|---|---|
| Normal program | seglist | 0 | 8 | `GSLI_Native` set |
| Program without C library | seglist | 0 | 7 | |
| Object file `obj.o` (`ET_REL`) | seglist | 0 | 8 | not a program, still loads |
| Program without `.rela.*` | seglist | 0 | 8 | not relocated |
| Program with a changed `e_machine` | seglist | 0 | 8 | the CPU type is not checked |
| 68k HUNK program | seglist | 0 | 1 | `GSLI_68KHUNK` set, `IsNative()` is false |
| Text file, also a script | 0 | 212 | | `ERROR_OBJECT_WRONG_TYPE` |
| Missing file | 0 | 205 | | `ERROR_OBJECT_NOT_FOUND` |

A seglist therefore proves only that the *container* was readable. The code explains the generosity: `OpenElf()` compares the four magic bytes, the class (32-bit) and the byte order (big-endian), and wants a nonzero format version. It looks at neither `e_type` nor `e_machine` before it accepts the file.[^eight]

There is one place where `LoadSeg()` cannot help. elf.library is itself a Kickstart module and cannot load itself, so the files in `Kickstart/` are linked by the separate boot loader, which refuses 68k HUNK modules. See [From Power-On to Workbench](../02_boot/boot_overview.md).

## What Is in the File

This is a small newlib program, as `ppc-amigaos-readelf` shows it:[^file]

| Property | Value | Meaning |
|---|---|---|
| Class, data | ELF32, big-endian | the only accepted combination |
| `e_type` | `ET_EXEC` (2) | programs, but also `.library` and nearly all `.kmod` files |
| `e_machine` | 20, PowerPC | |
| Text base | 0x01000000 | set by the linker script, only a nominal address |
| Data base | 0x01010000 | next 64 KiB boundary |
| Program headers | 4 `PT_LOAD` | code, two read-only parts, data |
| Relocation sections | `.rela.text`, `.rela.sdata` | 70 entries in this program |
| `__amigaos4__` | absolute symbol, value 1 | set by the linker command line |

A library, a device, and a Kickstart module are normally all `ET_EXEC` files of the same kind; `LIBS:asl.library` and `dos.library.kmod` show the same structure. Of the 59 ELF files in one Kickstart directory only two are relocatable objects (`ET_REL`), `strap.kmod` and `CDFileSystem`. What makes a file a library is only the presence of a Resident structure. Shared objects (`.so`) are the one case with `ET_DYN`, see [Shared Objects](shared_objects.md).

### Why the Relocations Survive

The GCC driver passes `-q` (`--emit-relocs`) to the linker. That option copies the relocations of all input objects into the output file. A function that increments a global variable shows what they are for:

```asm
lis   r9,0x101        # R_PPC_ADDR16_HA  counter: high half, adjusted
lwz   r10,0x10(r9)    # R_PPC_ADDR16_LO  counter: low half
addi  r10,r10,1
stw   r10,0x10(r9)    # R_PPC_ADDR16_LO  counter
blr
```

The address 0x01010010 is spread over the immediate fields of three instructions. The HUNK type `HUNK_RELOC32` could patch only complete longwords. The "HA" (high adjusted) form adds 1 to the upper half when the lower half is negative as a signed number, because `lwz` sign-extends its offset.

elf.library handles these relocation types:[^types]

| Type | Number | Use |
|---|---|---|
| `R_PPC_ADDR32` | 1 | pointers in data |
| `R_PPC_ADDR16`, `_LO`, `_HI`, `_HA` | 3 to 6 | split addresses in code |
| `R_PPC_REL24`, `R_PPC_LOCAL24PC` | 10, 23 | `bl` calls |
| `R_PPC_REL14`, `R_PPC_REL32` | 11, 26 | conditional branches, relative data |
| `R_PPC_PLTREL24`, `_COPY`, `_JMP_SLOT` | 18, 19, 21 | dynamic linking |
| `R_PPC_SDAREL16` | 32 | small data, needs `_SDA_BASE_` |

Four AmigaOS-specific types, 210 to 213, are recognized and skipped. They describe offsets inside the data segment for base-relative code, and these do not change when the segment moves. See [PowerPC ABI](ppc_abi.md). `R_PPC_NONE` (0) and `R_PPC_RELATIVE` (22) are skipped as well. Any other type ends the load with `ELF32_UNKNOWN_RELOC`.

## How a Program Is Loaded

The work is done by `ElfLoadSeg()` in elf.library, in this order:[^load]

1. **Open.** `OpenElf()` reads the 52-byte ELF header, then the section header table. Section headers are used only when `e_shentsize` is 40.
2. **Allocate.** Each program header of type `PT_LOAD` gets one block, except the one that contains `.rodata`. The sections of that program header, and sections outside every program header, are allocated one by one, for a reason that is not documented. Sections inside one allocated `PT_LOAD` keep their distances. The blocks themselves can be anywhere, in any order.
3. **Read.** Every section with the flag `SHF_ALLOC` is read to its place. `.bss` has no content in the file and is cleared.
4. **Resolve.** If a `.dynamic` section exists, the needed shared objects are loaded first. Normal programs skip this step.
5. **Relocate.** All `SHT_RELA` sections are read in portions of 100 entries and applied. The base of each reference is the block that holds the target section, so `.text` and `.data` can move independently.
6. **Protect.** Executable sections that are not writable, and sections that are only allocated, become read-only through the MMU interface of exec. A constant section that the linker placed inside a writable `PT_LOAD` stays writable; elf.library only writes a debug message about it.
7. **Hand over.** dos.library receives the seglist, registers it with `TrackSegmentList()` so that `FindTrackedAddress()` can name the program behind an address, and closes the file.

```mermaid
sequenceDiagram
    participant D as dos.library
    participant E as elf.library
    participant M as exec memory and MMU
    D->>E: OpenElf(file)
    E->>E: check magic, read headers
    D->>E: ElfLoadSeg(handle)
    E->>M: allocate blocks for PT_LOAD headers and single sections
    E->>E: read SHF_ALLOC sections
    E->>E: apply SHT_RELA sections
    E->>M: make code and constants read-only
    E-->>D: first segment
    D->>D: track the seglist
    D-->>D: close the file
```

If something goes wrong, you learn little. The internal error codes of elf.library (`ELF32_UNKNOWN_RELOC`, `ELF32_REQUIRED_OBJECT_MISSING` and others in `libraries/elf.h`) are visible only to a program that calls the library itself. `LoadSeg()` reduces them to a zero and `IoErr()`.

### Access Rights: Constants Are Read-Only

After the load, each section has the access rights it asked for:[^protection]

| Section | In memory | Attributes | Access |
|---|---|---|---|
| `.text` | yes | 0x2C0 | executable, read-only |
| `.rodata` | yes | 0x0C0 | read-only |
| `.data`, `.sdata`, `.ctors`, `.bss` | yes | 0x080 | read and write |
| `.shstrtab` | yes | | kept for the ELF handle |
| `.rela.*`, `.symtab`, `.strtab` | no | | read when needed |

<img src="assets/elf_file_to_memory.svg" width="980" alt="Left the parts of an ELF program file: header, program headers, .text, .rodata, the data sections, .bss without content, relocation sections, symbol tables and the section header table. Right the memory blocks after loading: .text executable and read-only, .rodata read-only, the data sections with .bss writable, .shstrtab kept for the handle. Relocation and symbol sections are not in memory">

*Read it from left to right: only four kinds of content reach memory, each with its own rights, and the relocations are used up on the way. The file is linked for one fixed address, and the blocks on the right are wherever exec found room.*

This is a real difference from 3.x. A string constant or a `const` table is in memory that nobody may write, not even the program itself.

## The Seglist in Memory

3.x programs know a segment as "a BPTR to the next segment, then code". The segments of a native program instead start with a 28-byte header, and what follows the header has changed between the versions of dos.library:

<img src="assets/seglist_three_layouts.svg" width="980" alt="Three segment layouts side by side: in the old one code follows the link directly; in dos 53.158 and 54.112 the same place holds ps_Jump; in 54.112 the section image lies outside the segment">

*Follow the longword after the link: code in the old layout, `ps_Jump` in the other two. On the right, the content of the section has left the segment.*[^layouts]

```c sdk=dos/dosextens.h
struct PseudoSegList
{
    BPTR    ps_Next;       /* BPTR   - Pointer to next segment. Or 0.       */
    uint32  ps_Jump;       /* uint32 - Internal compatibility magic.        */
    APTR    ps_Entry;      /* APTR   - The function entry pointer.          */
    uint32  ps_Ikey;       /* uint32 - Identification key.                  */
    uint32  ps_DosPrivate; /* uint32 - DOS Private use only.                */
    uint32  ps_Reserved1;  /* uint32 - Block alignment - reserved.          */
    uint32  ps_Reserved2;  /* uint32 - Block alignment - reserved.          */
    uint8   ps_Data[4];    /* uint8  - First 4 bytes of aligned data area.  */
};
```

`ps_Jump` holds a compatibility trick. Its value is 0x4E714EF9, which is 68k code: a `NOP`, then the opcode of `JMP address`, and the operand of that `JMP` is the next field, `ps_Entry`. Old software that converts the BPTR and jumps to the longword after the link therefore lands at the real entry point. Native programs are started through `ps_Entry`, and `ps_Jump` only validates the segment.

The other fields of a loaded program, as dos 53.158 fills them:[^fields]

| Field | Observed value | Role |
|---|---|---|
| longword before `ps_Next` | total size of the block | as in 3.x |
| `ps_Entry` | `_start` in the first segment, a dummy function in the others | operand of the `JMP` |
| `ps_Ikey` | 0x7F454C46 (`PSIKEY_ELF32`) | marks a segment that came from ELF |
| `ps_Data` in the first segment | the ELF handle | use `GSLI_ElfHandle` instead |

A small program produced eight segments, and only some of them hold program sections. elf.library puts its own bookkeeping into the same list: the handle, the section headers, the program headers, and the section table. `UnLoadSeg()` can then release everything by walking one list. It also means that **the number and the order of segments say nothing about the number of sections**.

> [!IMPORTANT]
> Since V54.40 the section image is no longer inside the segment, which only holds a reference to it. With dos 54.112 and elf.library 53.30 the list has one segment of 60 bytes for each loaded section that is not empty, and `ps_Entry` is `_start` in all of them. Ask `GetSegListInfo()` for `GSLI_SectionData` and `GSLI_SectionSize`. These tags work in 54.112; dos 53.158 does not know them, and a query matched none.[^v54]

## Starting the Program

`RunCommand()` and `CreateNewProc()` call the entry point `_start` with three arguments: the argument string, its length, and the exec base. In registers these are `r3`, `r4`, and `r5`. The C startup code sets up its library and calls `main()`; its steps are in [C Runtimes](../12_toolchain/c_runtimes.md#start-up).[^run]

A command typed in a Shell runs through `RunCommand()` in the process of the Shell itself; `Run`, `SystemTags()` and Workbench create a process first. [Program Start](program_start.md#the-four-ways-to-start) compares the four ways.

### Stack Size: Where the Number Comes From

The stack size is the **largest** of five requests:[^stacksize]

| Request | Set by | Value on the examined systems |
|---|---|---|
| the `stacksize` parameter of `RunCommand()`, or `NP_StackSize` | the caller | 0 means "no wish" |
| the `$STACK:` cookie in the file | the programmer | an ordinary string anywhere in an allocated section, such as `"$STACK: 65536"` |
| `pr_StackSize` of the running process | whoever created that process | for a child without `NP_StackSize`: the size of the parent |
| `cli_DefaultStack` of the Shell | the command `Stack` | the start value of a new Shell was not read back |
| the minimum of the DOS preferences (`DC_MinProcStackR` of `DosControl()`) | the user, in the DOS preferences | 65536 bytes; the autodoc allows 8 KiB to 512 KiB |

A program started from a Shell therefore gets at least what that Shell was told with `Stack`, and never less than the DOS minimum. `FindSegmentStackSize()` reads the cookie, but the answer can be stale, see [pitfall 5](#5-the-cookie-of-the-previous-program).

**A Workbench start has no Shell.** The size comes from the icon (the stack field in the Information window, `do_StackSize`), for a program without a valid number from a default of Workbench, 4096 bytes by the autodoc, and the DOS minimum and the cookie apply on top by our reading of the rules above; we did not start a test program from an icon. Either way a double click can give a program far less stack than the Shell in which it was developed.

The stack is made by `NewStackRun()`: mapped with guard pages when the command starts, unmapped when it ends. That is the place where the kernel deadlock [K1](../13_diagnostics/known_defects.md#k1-deadlock-in-the-pager) arises, see [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md#hang-1-page-lock-against-backend-lock).

A program that needs more than it got can run its real work on a stack of its own choice, in the same process:

```c fragment
/* Excerpt: real_main(argc, argv) is the program proper; NEEDED its stack in bytes. */
struct Task *me = IExec->FindTask(NULL);
uint32 have = (uint32)me->tc_SPUpper - (uint32)me->tc_SPLower;

if (have >= NEEDED)
    return real_main(argc, argv);
return IExec->NewStackRunTags(real_main,
    NSR_StackSize, NEEDED,
    NSR_Arg1,      argc,
    NSR_Arg2,      argv,
    TAG_DONE);                      /* -1: the stack could not be made */
```

`NewStackRunTags()` exists from V52.6. The other way, a new process with `NP_StackSize`, is shown in [Processes](../05_dos/processes.md#what-a-new-process-gets).

From the call that starts a program to its return code:

```mermaid
sequenceDiagram
    participant C as Caller
    participant D as dos.library
    participant S as _start,<br/>C startup code
    participant M as main()
    C->>D: RunCommand() or CreateNewProc()
    D->>D: stack = largest of the parameter, the $STACK cookie,<br/>pr_StackSize, shell default, DOS preferences
    D->>S: entry point with r3 = argument string,<br/>r4 = its length, r5 = exec base
    S->>S: set up the C library
    S->>M: main()
    M-->>S: return value
    S-->>D: return code
    D-->>C: result, -1 becomes RETURN_FAIL
```

A program that returns -1 is reported as `RETURN_FAIL`, with `ERROR_NOT_EXECUTABLE` in `IoErr()` unless another error is already set. Libraries use the entry point for the opposite purpose: it must exist and return an error, in case somebody types the name of the library in a shell.

## HUNK Files and Scripts

68k executables, including overlay files, are loaded by hunk.library, which does the classic relocation. Their seglist has the old form: in our test file the longword after the link was 0x70004E75, the first 68k instructions of the program, and `IExec->IsNative()` returned false for that address. dos.library then starts the code through the emulator, which is the subject of [68k Code and Petunia](petunia_68k.md).

Scripts never get that far. `LoadSeg()` does not load them; it returns error 212. The decision is made earlier, by the shell, from the protection bit `EXDF_SCRIPT` of the file. A one-line text file that failed in `LoadSeg()` ran through `SystemTags()` as soon as `SetProtection()` had set the bit.[^scripts]

## Complete Example: Inspect the Running Program

The program finds its own seglist, reopens the ELF handle that dos.library keeps, and lists the sections with their addresses. It needs `-lauto` to open elf.library, and it runs on the emulated X5000.

```c
#include <proto/dos.h>
#include <proto/elf.h>
#include <proto/exec.h>
#include <dos/dostags.h>
#include <stdio.h>

static const char stack_cookie[] __attribute__((used)) = "$STACK: 65536";

int main(void)
{
    /* NULL = the current process; GPSLF_RUN = the code it is running. */
    BPTR seglist = IDOS->GetProcSegList(NULL, GPSLF_RUN);
    if (seglist == ZERO)
        return RETURN_FAIL;

    /* The handle in the seglist is closed. It must be reopened for use. */
    Elf32_Handle closed = NULL;
    IDOS->GetSegListInfoTags(seglist, GSLI_ElfHandle, &closed, TAG_DONE);
    if (closed == NULL)
        return RETURN_FAIL;             /* not an ELF program */

    Elf32_Handle elf = IElf->OpenElfTags(OET_ElfHandle, closed, TAG_DONE);
    if (elf == NULL)
        return RETURN_FAIL;             /* for example: file was deleted */

    uint32 count = 0, names = 0;
    IElf->GetElfAttrsTags(elf, EAT_NumSections, &count,
                               EAT_SectionStringTable, &names, TAG_DONE);

    for (uint32 i = 0; i < count; i++)
    {
        Elf32_Shdr *header = IElf->GetSectionHeaderTags(elf,
            GST_SectionIndex, i, TAG_DONE);
        if (header == NULL || !(header->sh_flags & SWF_ALLOC))
            continue;                   /* no memory at run time */

        CONST_STRPTR name = IElf->GetElfString(elf, names, header->sh_name);
        APTR address = IElf->GetSectionTags(elf,
            GST_SectionIndex, i, GST_Load, FALSE, TAG_DONE);
        printf("%-18s linked 0x%08lx loaded %p size %lu\n",
               name ? name : "?", (unsigned long)header->sh_addr,
               address, (unsigned long)header->sh_size);
    }

    printf("stack request: %lu\n",
           (unsigned long)IDOS->FindSegmentStackSize(seglist));

    /* Give the handle back in its closed state. dos.library still owns it. */
    IElf->CloseElfTags(elf, CET_ReClose, TRUE, TAG_DONE);
    return RETURN_OK;
}
```

## Best Practices

1. Strip with plain `ppc-amigaos-strip`, never with `-R` for a `.rela` section.
2. Keep an unstripped copy of every version that you give away; crash addresses need its symbols.
3. Start a loaded program with `RunCommand()` or `NP_Seglist`, not through a pointer that you computed.
4. Read segments with the `GSLI_` tags; the layout has changed twice.
5. Put a cookie `$STACK:` into the program, and check the real stack at the start if the need is large.
6. Declare text that you change as an array, not as a pointer to a literal.
7. Test what you loaded for something of your own before you call it.

## Pitfalls

### 1. "Strip Everything the Program Does Not Need": Lost Relocations

```sh
# Wrong.
ppc-amigaos-strip -R .rela.text -R .rela.sdata myprogram
```

The file gets smaller and `LoadSeg()` accepts it. The code keeps the addresses of the link, around 0x01000000, which belong to somebody else. The same happens with post-processing tools from other ELF systems that treat relocations of an `ET_EXEC` file as garbage.

Plain `ppc-amigaos-strip` is safe. It removes debug data and keeps the relocations and the symbols they need:

```sh
# Right.
ppc-amigaos-strip myprogram
```

### 2. "Code at Segment Plus Four": The Old Segment Layout

```c fragment
/* Wrong. */
int32 (*entry)(void) = (int32 (*)(void))((uint32 *)BADDR(seglist) + 1);
entry();
```

This was correct on 3.x. Now the address holds `ps_Jump`, which is 68k code, and the PowerPC executes its bits as something else. Use `RunCommand()` or `CreateNewProcTags()` with `NP_Seglist`:

```c fragment
/* Right: dos.library finds the entry point. */
struct Process *proc = IDOS->CreateNewProcTags(
    NP_Seglist,     seglist,
    NP_FreeSeglist, TRUE,          /* unload it at the end */
    NP_Name,        "plugin",
    TAG_DONE);
if (proc == NULL)
    IDOS->UnLoadSeg(seglist);      /* it is still ours */
```

For data in the segment, use the `GSLI_` tags.

### 3. "Constants You Can Edit": Writing to a Literal

```c fragment
/* Wrong. */
char *path = "RAM:file.000";
path[9] = '1';
```

The string is in `.rodata`. After the load the MMU protects it, and the write raises a DSI (data storage interrupt) exception. 3.x placed it in ordinary RAM, so ported code may have done this for decades. Declare an array, or copy the string:

```c fragment
/* Right: the array is a variable, filled from the constant. */
char path[] = "RAM:file.000";
path[9] = '1';
```

### 4. "It Loaded, so It Is a Program"

A plug-in loader that calls any file for which `LoadSeg()` returned a seglist will sooner or later call an object file, or a program for another CPU. Look for something you define, for example a Resident structure or a version string:

```c fragment
/* Excerpt: accept only native files with a Resident structure (dos V53.70+). */
struct Resident *res = NULL;
struct PseudoSegList *native = NULL;

IDOS->GetSegListInfoTags(seglist, GSLI_Native, &native,
                         GSLI_ResidentStruct, &res, TAG_DONE);
if (native == NULL || res == NULL)
    IDOS->UnLoadSeg(seglist);       /* not one of ours */
```

Better, make the plug-in a library.

### 5. "The Cookie of the Previous Program"

Change the `$STACK:` cookie, rebuild, start the program again, and it may still get the old stack. `FindSegmentStackSize()` keeps the last ten results. An entry is recognized by the address of the seglist, its next pointer, and the size of its first segment, not by the content, and unloading a program does not remove it. A result is valid for 20 seconds, and each hit starts that time again.

`RunCommand()` uses this function, so a program can start with the stack size of another one. To see it, we created and freed segments of equal size one after the other at the same address. The first had the cookie 77777. The next three also returned 77777, although two contained 88888 and one had no cookie at all. A segment with another size at that address gave the correct answer. The example above once printed `stack request: 0` for the same reason, because another program had just been at its address. The autodoc dates this cache to V54, but dos 53.158 already has it, and 54.112 still does.[^cookie]

This is not only a nuisance while you rebuild and rerun. A released program can meet it on a user's machine whenever another program of the same first-segment size was at the same address less than 20 seconds before; how often that happens was not measured, but nothing prevents it, and a start from Workbench has no large Shell default to fall back on. So the check is a must for a program that really needs its stack: compare `tc_SPUpper` and `tc_SPLower` of your own task at the start, and run the main work on a new stack if it is too small, as shown under [Stack Size](#stack-size-where-the-number-comes-from).

## Compared with Other Systems

| | AmigaOS 4 | AmigaOS 3.x | Linux | Windows |
|---|---|---|---|---|
| Format | ELF, 32-bit, big-endian | HUNK | ELF | PE |
| Address of a program | wherever there is room | wherever there is room | its own address space | its own address space |
| Relocation | always, every address | always, whole longwords | only for position-independent files, mostly in one table of addresses | if the file is not at its preferred address |
| Loaded | completely before the start | completely, or in overlays | page by page when touched | page by page when touched |
| Code of two instances | two copies, unless resident | two copies, unless resident | shared pages | shared pages |
| Writing to a constant | exception | works | signal `SIGSEGV` | access violation |

A good model for the loader is the one of the Linux kernel for its modules: relocatable code is copied into an address space that is shared with everybody and patched there. The comparison ends at the linker: kernel modules are object files that find symbols by name, while an AmigaOS program is linked completely.[^others]

From **3.x**: a segment is not a hunk. There are no `MEMF_CHIP` hunks in ELF files, so graphics data must be copied or allocated at run time.

From **Linux**: `ET_EXEC` does not mean a fixed address, and `-fPIC` is not needed to make a program or library relocatable. Two instances of a program normally mean two complete copies, code included, unless the program was made resident.

There is also no `fork()` and no page-wise loading from the file. The complete program is read before its first instruction runs.

## FAQ

**Why is my program larger than on Linux?** It carries its relocations, and ported libraries such as zlib are normally linked into it instead of loaded as shared objects. Strip the debug data with `ppc-amigaos-strip`.

**Where is my program in memory?** Somewhere in the executable heap for the code, elsewhere for the data. The [example](#complete-example-inspect-the-running-program) prints the addresses.

**How do I find the source line for a crash address?** See [Reading Crash Logs](../13_diagnostics/crash_logs.md).

## References

- SDK 54.25: `dos.doc` (`LoadSeg`, `GetSegListInfo`, `RunCommand`, `AllocSegList`), `elf.doc`, `hunk.doc`
- SDK 54.25: `dos/dosextens.h`, `dos/dostags.h`, `libraries/elf.h`
- Disassembly of elf.library 53.27 and dos.library 53.158, and compiler output of GCC 11.5.0 with binutils 2.40
- x5000-emu, `docs/os4-boot-chain.md` §5.8 (the Kickstart loader)

## See Also

- [Program Start](program_start.md)
- [Shared Objects](shared_objects.md)
- [PowerPC ABI](ppc_abi.md)
- [Writing a Library](writing_a_library.md)
- [68k Code and Petunia](petunia_68k.md)
- [Processes](../05_dos/processes.md)
- [From Power-On to Workbench](../02_boot/boot_overview.md)
- [Module Versions](../15_references/module_versions.md)

[^stripped]: Tried with elf.library 53.27 on the emulated X5000, like all tests in this article unless another version is named. The loader is plain software, so real hardware should behave the same, with other addresses.
[^loadseg]: `dos.doc/LoadSeg`. That the first longword decides is our conclusion.
[^eight]: The files were written to `RAM:` and loaded with dos 53.158; the checks of `OpenElf()` were read in the disassembly of elf.library 53.27. elf.library 53.30 accepted and refused the same files. The Kickstart loader: x5000-emu, `docs/os4-boot-chain.md` §5.8.
[^file]: Compiled with GCC 11.5.0 and binutils 2.40. The linker options were read from the output of the compiler driver, the comparison with library and Kickstart files from the files of the system disk.
[^types]: Disassembly of elf.library 53.27.
[^load]: Disassembly of `ElfLoadSeg()` in elf.library 53.27, compared with memory after a load. Tracking of the seglist: `dos.doc/LoadSeg`. The loader of later versions than 53.30 was not examined.
[^protection]: Attributes returned by `GetMemoryAttrs()` for one loaded program.
[^layouts]: Middle: dos 53.158 with elf.library 53.27. Right: dos 54.112 with elf.library 53.30. Both on the emulated X5000. The header is that of `dos/dosextens.h`, the reference to the image is described in `dos.doc/GetSegListInfo`.
[^fields]: Memory of the emulated X5000. The purpose of `ps_Jump`: `dos.doc/AllocSegList`. What `UnLoadSeg()` gains from the common list is our conclusion.
[^v54]: `dos.doc/GetSegListInfo`; measured on the emulated X5000 and Pegasos II.
[^run]: `dos.doc/RunCommand`, also for the choice of the stack size. The test program with the cookie shown made `FindSegmentStackSize()` return 65536.
[^stacksize]: The five requests and that the largest wins: `dos.doc/RunCommand`. The minimum and its range: `dos.doc/DosControl`, tag `DC_MinProcStackW`; 65536 is what a child with `NP_StackSize` 4096 got on the emulated X5000, see [Processes](../05_dos/processes.md#what-a-new-process-gets). Workbench: `workbench.doc/WorkbenchControlA` (`WBCTRLA_GetDefaultStackSize`). `NewStackRun()`: `exec.doc/NewStackRun`.
[^scripts]: Both observed with dos 53.158 on the emulated X5000.
[^cookie]: `dos.doc/FindSegmentStackSize` and `dos.doc/RunCommand`; the cache was read in the disassembly of dos 53.158. The test gave the same results with 53.158 and, on the emulated X5000 and Pegasos II, with 54.112.
[^others]: AmigaOS 3.x: [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2), `dos.doc/LoadSeg` and `dos/doshunks.h`; the ROM Kernel Reference Manual on [missing memory protection](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node000C.html); the command [`Resident`](https://wiki.amigaos.net/wiki/AmigaOS_Manual:_AmigaDOS_Command_Reference). Linux: [elf(5)](https://man7.org/linux/man-pages/man5/elf.5.html), [execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html), [`-fpic`](https://gcc.gnu.org/onlinedocs/gcc/Code-Gen-Options.html), [demand paging](https://docs.kernel.org/admin-guide/mm/concepts.html), the [program loader](https://github.com/torvalds/linux/blob/master/fs/binfmt_elf.c) and the [module loader](https://github.com/torvalds/linux/blob/master/kernel/module/main.c). Windows: [PE format](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format), [one copy in physical memory](https://learn.microsoft.com/en-us/windows/win32/dlls/advantages-of-dynamic-linking), [memory protection](https://learn.microsoft.com/en-us/windows/win32/memory/memory-protection), [working set](https://learn.microsoft.com/en-us/windows/win32/memory/working-set). That Windows reads a program page by page is our conclusion from the last source, which describes mapped files.
