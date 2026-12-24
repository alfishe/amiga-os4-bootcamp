[← Home](../README.md) · [Executables, Linking and 68k Code](README.md)

# ELF Executables

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE (dos 53.158, elf.library 53.27); differences in 54.x are marked

## Overview

Take a finished AmigaOS 4 program, remove its relocation sections with `strip -R`, and start it. On most ELF systems nothing changes, because an executable is linked for one fixed address. On AmigaOS the file still loads without any error, but every absolute address in it is wrong `[Live]`.

The reason is the memory model. All programs share one address space, so two programs cannot both live at the link address 0x01000000. A 68k AmigaOS had the same problem and solved it with the HUNK format: a list of blocks, plus a list of longwords to patch. PowerPC code needs more than longword patches, since an address is split over two instructions. AmigaOS 4 therefore uses **ELF** (Executable and Linkable Format), the format of Unix systems, but keeps the Amiga habit of relocating every program at load time.

The result looks like ELF to every standard tool and behaves like HUNK at run time:

- The file says "executable, linked at 0x01000000". The loader ignores that address.
- The file must carry the relocations that other systems discard at link time.
- After loading, dos.library still hands out a *seglist*, the linked list of memory blocks that 3.x programs know. Its blocks have a new inner layout.

The measurements below come from elf.library 53.27 in an emulated X5000. The loader is plain software, so real hardware should behave the same, but addresses will differ.

## Who Loads What

`IDOS->LoadSeg()` is the one entrance for every loadable file. It opens the file and passes it to elf.library or hunk.library `[AutoDoc dos/LoadSeg]`. The first longword tells the two formats apart `[Inferred]`.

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

A test program wrote eight small files to `RAM:` and passed each to `LoadSeg()`. The files were loaded, not started `[Live]`.

| File | `LoadSeg()` | `IoErr()` | Segments | Remark |
|---|---|---|---|---|
| Normal program | seglist | 0 | 8 | `GSLI_Native` set |
| Program without C library | seglist | 0 | 7 | |
| Object file `obj.o` (`ET_REL`) | seglist | 0 | 8 | not a program, still loads |
| Program without `.rela.*` | seglist | 0 | 8 | not relocated |
| Program with a changed `e_machine` | seglist | 0 | 8 | the CPU type is not checked |
| 68k HUNK program | seglist | 0 | 1 | `GSLI_68KHUNK` set, `IsNative()` is false |
| Text file | 0 | 212 | | `ERROR_OBJECT_WRONG_TYPE` |
| Missing file | 0 | 205 | | `ERROR_OBJECT_NOT_FOUND` |

A seglist therefore proves only that the *container* was readable. The disassembly explains the generosity: `OpenElf()` compares the four magic bytes, the class (32-bit), the byte order (big-endian), and wants a nonzero format version. It looks at neither `e_type` nor `e_machine` before it accepts the file `[RE]`.

### Kickstart Modules Are an Exception

elf.library is itself a Kickstart module and cannot load itself. The files in `Kickstart/` are linked by the separate boot loader, which refuses 68k HUNK modules (x5000-emu, `docs/os4-boot-chain.md` §5.8) `[RE]`. See [Boot Overview](../02_boot/boot_overview.md).

## The File

This is a small newlib program compiled with GCC 11.5.0 and binutils 2.40, as shown by `ppc-amigaos-readelf`:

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

A library, a device, and a Kickstart module are normally all `ET_EXEC` files of the same kind. `LIBS:asl.library` and `dos.library.kmod` show the same structure `[RE]`. Of the 59 ELF files in the examined Kickstart directory two are relocatable objects (`ET_REL`): `strap.kmod` and `CDFileSystem` `[RE]`. Only the presence of a Resident structure makes a file a library. Shared objects (`.so`) are the one case with `ET_DYN`, see [Shared Objects](shared_objects.md).

### Why the Relocations Survive

The GCC driver passes `-q` (`--emit-relocs`) to the linker. That option copies the relocations of all input objects into the output file `[RE]`. A function that increments a global variable shows what they are for:

```asm
lis   r9,0x101        # R_PPC_ADDR16_HA  counter: high half, adjusted
lwz   r10,0x10(r9)    # R_PPC_ADDR16_LO  counter: low half
addi  r10,r10,1
stw   r10,0x10(r9)    # R_PPC_ADDR16_LO  counter
blr
```

The address 0x01010010 is spread over the immediate fields of three instructions. The HUNK type `HUNK_RELOC32` could patch only complete longwords. The "HA" (high adjusted) form adds 1 to the upper half when the lower half is negative as a signed number, because `lwz` sign-extends its offset.

elf.library 53.27 handles these relocation types `[RE]`:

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

The order below was read from the disassembly of `ElfLoadSeg()` in elf.library 53.27 and compared with memory after a load `[RE]`.

1. **Open.** `OpenElf()` reads the 52-byte ELF header, then the section header table. Section headers are used only when `e_shentsize` is 40.
2. **Allocate.** Each program header of type `PT_LOAD` gets one block, except the one that contains `.rodata`. The sections of that program header, and sections outside every program header, are allocated one by one. Sections inside one allocated `PT_LOAD` keep their distances. The blocks themselves can be anywhere, in any order.
3. **Read.** Every section with the flag `SHF_ALLOC` is read to its place. `.bss` has no content in the file and is cleared.
4. **Resolve.** If a `.dynamic` section exists, the needed shared objects are loaded first. Normal programs skip this step.
5. **Relocate.** All `SHT_RELA` sections are read in portions of 100 entries and applied. The base of each reference is the block that holds the target section, so `.text` and `.data` can move independently.
6. **Protect.** Executable sections that are not writable, and sections that are only allocated, become read-only through the MMU interface of exec. A constant section that the linker placed inside a writable `PT_LOAD` stays writable; elf.library only writes a debug message about it.
7. **Hand over.** dos.library receives the seglist, registers it with `TrackSegmentList()` so that `FindTrackedAddress()` can name the program behind an address `[AutoDoc dos/LoadSeg]`, and closes the file.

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

The internal error codes of elf.library (`ELF32_UNKNOWN_RELOC`, `ELF32_REQUIRED_OBJECT_MISSING` and others in `libraries/elf.h`) are visible only to a program that calls the library itself. `LoadSeg()` reduces them to a zero and `IoErr()`.

### Memory Protection After the Load

The table shows the live state of one program's sections. `GetMemoryAttrs()` returned the attributes `[Live]`.

| Section | In memory | Attributes | Access |
|---|---|---|---|
| `.text` | yes | 0x2C0 | executable, read-only |
| `.rodata` | yes | 0x0C0 | read-only |
| `.data`, `.sdata`, `.ctors`, `.bss` | yes | 0x080 | read and write |
| `.shstrtab` | yes | | kept for the ELF handle |
| `.rela.*`, `.symtab`, `.strtab` | no | | read when needed |

This is a real difference from 3.x. A string constant or a `const` table is in memory that nobody may write, not even the program itself.

## The Seglist in Memory

3.x programs know a segment as "a BPTR to the next segment, then code". The segments of a native program instead start with a 28-byte header. What follows the header has changed between the versions of dos.library:

<img src="assets/seglist_three_layouts.svg" width="980" alt="Three segment layouts side by side: in the old one code follows the link directly; in dos 53.158 and 54.112 the same place holds ps_Jump; in 54.112 the section image lies outside the segment">

*Emulated X5000: dos 53.158 with elf.library 53.27, dos 54.112 with elf.library 53.30 `[Live]`; header from `dos/dosextens.h` `[SDK]`; reference to the image `[AutoDoc dos/GetSegListInfo]`.*

The header is defined in `dos/dosextens.h`:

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

| Field | Observed value `[Live]` | Role |
|---|---|---|
| longword before `ps_Next` | total size of the block | as in 3.x |
| `ps_Jump` | 0x4E714EF9 | 68k code: `NOP`, then the opcode of `JMP address` |
| `ps_Entry` | `_start` in the first segment, a dummy function in the others | operand of that `JMP` |
| `ps_Ikey` | 0x7F454C46 (`PSIKEY_ELF32`) | marks a segment that came from ELF |
| `ps_Data` in the first segment | the ELF handle | use `GSLI_ElfHandle` instead |

The value in `ps_Jump` is the compatibility trick. Old software converts the BPTR and jumps to the longword after the link. As 68k code, that longword and the next form a jump to the real entry point. Native programs are started through `ps_Entry`, and `ps_Jump` only validates the segment `[AutoDoc dos/AllocSegList]`.

A small program produced eight segments, and only some of them hold program sections. elf.library puts its own bookkeeping into the same list: the handle, the section headers, the program headers, and the section table `[Live]`. `UnLoadSeg()` can therefore release everything by walking one list `[Inferred]`. It also means that **the number and the order of segments say nothing about the number of sections**.

> [!IMPORTANT]
> The table and the eight segments describe dos 53.158 with elf.library 53.27. Since V54.40 the section image is no longer inside the segment, which only holds a reference to it `[AutoDoc dos/GetSegListInfo]`. With dos 54.112 and elf.library 53.30 (emulated X5000 and Pegasos II) the list has one segment of 60 bytes for each loaded section that is not empty, and `ps_Entry` is `_start` in all of them `[Live]`. Ask `GetSegListInfo()` for `GSLI_SectionData` and `GSLI_SectionSize`. These tags work in 54.112; dos 53.158 does not know them, and a query matched none `[Live]`.

## Starting the Program

`RunCommand()` and `CreateNewProc()` call the entry point `_start` with three arguments: the argument string, its length, and the exec base `[AutoDoc dos/RunCommand]`. In registers these are `r3`, `r4`, and `r5`. The C startup code sets up its library and calls `main()`.

The stack size is the largest of several requests: the caller's parameter, the `$STACK:` cookie in the file, `pr_StackSize`, the shell's default, and the minimum from the DOS preferences `[AutoDoc dos/RunCommand]`. The cookie is an ordinary string anywhere in an allocated section. A test program with `"$STACK: 65536"` made `FindSegmentStackSize()` return 65536 `[Live]`. The answer can be stale, see [pitfall 5](#5-the-cookie-of-the-previous-program).

A program that returns -1 is reported as `RETURN_FAIL`, with `ERROR_NOT_EXECUTABLE` in `IoErr()` unless another error is already set `[AutoDoc dos/RunCommand]`. Libraries use the entry point for the opposite purpose: it must exist and return an error, in case somebody types the name of the library in a shell.

## HUNK Files and Scripts

**HUNK.** hunk.library loads 68k executables, including overlay files, and does the classic relocation. The seglist has the old form: in the test, the longword after the link was 0x70004E75, the first 68k instructions of the program. `IExec->IsNative()` returned false for that address `[Live]`. dos.library then starts the code through the emulator, which is the subject of [68k Code and Petunia](petunia_68k.md).

**Scripts.** `LoadSeg()` does not load scripts; it returns error 212. The decision is made earlier, by the shell, from the protection bit `EXDF_SCRIPT` of the file. The two steps were tested: a one-line text file failed in `LoadSeg()`, and the same file ran through `SystemTags()` after `SetProtection()` had set the bit `[Live]`.

## Example: Inspect the Running Program

The program finds its own seglist, reopens the ELF handle that dos.library keeps, and lists the sections with their addresses. It needs `-lauto` to open elf.library and was run in the emulated X5000 `[Live]`.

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

## When to Look at Which Level

| You want to | Use | Not |
|---|---|---|
| Load code or a plug-in and call it | `LoadSeg()` with `GetSegListInfo()` | elf.library directly |
| Find the function in a crash address | `IDebug->ObtainDebugSymbol()` | your own symbol reader |
| Read sections of a file without running it | `OpenElfTags()` with `OET_Filename` | `LoadSeg()` |
| Know if a file is native | `GSLI_Native` or `IsNative()` on the code | the file name |
| Share code between programs | a library, see [Writing a Library](writing_a_library.md) | a seglist passed around |

## Pitfalls

### 1. "The Relocation Eater"

**Wrong**:

```sh
ppc-amigaos-strip -R .rela.text -R .rela.sdata myprogram
```

**Why**: the file gets smaller and `LoadSeg()` accepts it `[Live]`. The code keeps the addresses of the link, around 0x01000000, which belong to somebody else. The same happens with post-processing tools from other ELF systems that treat relocations of an `ET_EXEC` file as garbage.

**Right**: plain `ppc-amigaos-strip` is safe. It removes debug data and keeps the relocations and the symbols they need `[RE]`.

### 2. "Code at Segment Plus Four"

**Wrong**:

```c fragment
int32 (*entry)(void) = (int32 (*)(void))((uint32 *)BADDR(seglist) + 1);
entry();
```

**Why**: this was correct on 3.x. Now the address holds `ps_Jump`, which is 68k code, and the PowerPC executes its bits as something else.

**Right**: use `RunCommand()` or `CreateNewProcTags()` with `NP_Seglist`. For data in the segment, use the `GSLI_` tags.

### 3. "Constants You Can Edit"

**Wrong**:

```c fragment
char *path = "RAM:file.000";
path[9] = '1';
```

**Why**: the string is in `.rodata`. After the load the MMU protects it, and the write raises a DSI (data storage interrupt) exception. 3.x placed it in ordinary RAM, so ported code may have done this for decades.

**Right**: declare an array, `char path[] = "RAM:file.000";`, or copy the string.

### 4. "It Loaded, so It Is a Program"

**Wrong**: a plug-in loader that calls any file for which `LoadSeg()` returned a seglist.

**Why**: object files and files for another CPU load as well `[Live]`.

**Right**: look for something you define, for example a Resident structure (`GSLI_ResidentStruct`) or a version string. Better, make the plug-in a library.

### 5. "The Cookie of the Previous Program"

**Wrong**: rely on the `$STACK:` cookie alone, and trust the first test after a rebuild.

**Why**: `FindSegmentStackSize()` in dos 53.158 keeps the last ten results. The autodoc dates this cache to V54 `[AutoDoc dos/FindSegmentStackSize]`, but 53.158 already has it `[RE]`. A cached result is valid for 20 seconds, and each hit starts that time again. An entry is recognized by the address of the seglist, its next pointer, and the size of its first segment, not by the content `[RE]`. Unloading a program does not remove its entry. `RunCommand()` uses this function `[AutoDoc dos/RunCommand]`, so a program can start with the stack size of another one. In a test, segments of equal size were created and freed one after the other at the same address. The first had the cookie 77777. The next three also returned 77777, although two contained 88888 and one had no cookie at all. A segment with another size at that address gave the correct answer `[Live]`. The example above once printed `stack request: 0` for the same reason, because another program had just been at its address `[Live]`. dos 54.112 has the same weakness: the same test gave 77777 for all four `[Live]`, emulated X5000 and Pegasos II.

**Right**: a program with a large stack requirement compares `tc_SPUpper` and `tc_SPLower` of its own task at the start, and runs its main work in a new process with `NP_StackSize` if the stack is too small.

## What Programmers From Other Systems Get Wrong

- **From 3.x**: a segment is not a hunk. There are no `MEMF_CHIP` hunks in ELF files, so graphics data must be copied or allocated at run time.
- **From Linux**: `ET_EXEC` does not mean a fixed address, and `-fPIC` is not needed to make a program or library relocatable. Two instances of a program normally mean two complete copies, code included, unless the program was made resident.
- **From both**: there is no `fork()` and no page-wise loading from the file. The complete program is read before its first instruction runs.

## What Is Not Known

- Why elf.library 53.27 skips the program header with `.rodata` and allocates its sections separately is not documented.
- The internals of the loader after elf.library 53.30 were not examined. With 53.30 the loader accepted and refused the same test files as 53.27 `[Live]`.

## References

- SDK 54.25: `dos.doc` (`LoadSeg`, `GetSegListInfo`, `RunCommand`, `AllocSegList`), `elf.doc`, `hunk.doc`
- SDK 54.25: `dos/dosextens.h`, `dos/dostags.h`, `libraries/elf.h`
- Disassembly of elf.library 53.27 and dos.library 53.158, and compiler output of GCC 11.5.0 with binutils 2.40
- x5000-emu, `docs/os4-boot-chain.md` §5.8 (the Kickstart loader)

## See Also

- [Shared Objects](shared_objects.md)
- [PowerPC ABI](ppc_abi.md)
- [Writing a Library](writing_a_library.md)
- [68k Code and Petunia](petunia_68k.md)
- [Boot Overview](../02_boot/boot_overview.md)
- [Module Versions](../15_references/module_versions.md)
