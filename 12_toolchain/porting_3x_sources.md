[← Home](../README.md) · [Toolchain](README.md)

# 3.x Sources Under GCC — Compiler Keywords, amiga_compiler.h, Structure Layout, No Startup Code, MUI

<!-- type: guide -->

> **Applies to**: SDK 54.25 with `ppc-amigaos-gcc` 11.5.0; statements about SAS/C and 68k GCC come from the SDK header `amiga_compiler.h`

## Overview

Sources written for AmigaOS 3.x are full of words that belong to a compiler, not to C: `__saveds`, `__asm`, `register __a0`, `__chip`, `geta4()`, `#pragma libcall`. The PowerPC compiler of the AmigaOS 4 SDK knows none of them. This guide says what each one meant, what replaces it, and how to write the line so that one source still builds for both systems.

The good news is that most of these words have **no successor because the problem is gone**. They told a 68k compiler in which register an argument arrives and how a function finds its data. On the PowerPC the ABI fixes the registers, and a function finds its data without help. So the port of a keyword is usually its removal, and the SDK header `amiga_compiler.h` offers macros that are the old keyword on a 68k compiler and nothing on this one.

The remaining cases need a decision: data that had to lie in chip memory, structures whose layout a file or a 68k program depends on, pragma files of your own libraries, and programs that brought their own startup code. The guide closes with a note on sources that use MUI.

The general porting steps are in [AmigaOS 4 for 3.x Programmers](../00_overview/os4_for_3x_programmers.md); read that first. Registers and data addressing are explained in [PowerPC ABI](../04_executables/ppc_abi.md).

## Prerequisites

- The cross compiler: [Cross Compiling](cross_compiling.md)
- A source that builds for 3.x

## Step 1: Replace the Keywords

What the compiler does with each word was tried with `ppc-amigaos-gcc` 11.5.0 and `-mcrt=newlib`.[^tried]

| 3.x keyword | Meaning on the 68k | This compiler | On AmigaOS 4 | Both-systems idiom |
|---|---|---|---|---|
| `__asm`, `register __a0 type x` (SAS/C), `x __asm("a0")` (GCC) | argument in a named register | syntax error | not needed: arguments arrive in `r3` to `r10` by the ABI | `ASM` and `REG(a0, type x)` of `amiga_compiler.h` |
| `__saveds`, `geta4()` | load the data base into `A4` at function entry | syntax error; `geta4()` is an undefined reference | not needed: a program addresses its data by absolute, relocated addresses. See the two exceptions below | `SAVEDS`; put `geta4()` under `#ifndef __amigaos4__` |
| `__far`, `__near` | data model of one variable | syntax error | not needed | `FAR` |
| `__stdargs`, `__regargs` | arguments on the stack, or in registers | syntax error | not needed | `STDARGS`, `REGARGS` |
| `__interrupt` | function is safe as interrupt code | syntax error | not needed, but the **parameters of a server changed**: [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md#writing-an-interrupt-server) | `INTERRUPT` |
| `__chip` | put the variable into the chip memory hunk | syntax error | no counterpart in an ELF file, see [Step 3](#step-3-chip-data) | none; allocate at run time |
| `__aligned` | align a stack variable to 4 bytes, usually a `FileInfoBlock` | error: `'__aligned' undeclared` | `__attribute__((aligned(4)))`; for DOS objects use `AllocDosObjectTags()` | allocate the object |
| `__inline` | inline function | accepted | | `INLINE` |
| `#pragma libcall`, `#pragma amicall`, `#pragma syscall` | describe the registers of a library function | ignored, with a warning under `-Wall` | the SDK brings the headers for the system; for your own library see [Step 5](#step-5-pragma-files-of-your-own-libraries) | include `<proto/name.h>` only |
| `chkabort()`, `__chkabort()` | Ctrl-C test of the C library | undefined reference with newlib | newlib tests in its output functions; switch that off with `signal(SIGINT, SIG_IGN)` and test the signal yourself: [C Runtimes](c_runtimes.md#5-ctrl-c-ends-the-program-inside-printf) | `#ifdef` |
| `long __stack = n;` (SAS/C), `__stack_size` (clib2) | minimum stack of the program | compiles as an ordinary variable; no object of newlib refers to it | the `$STACK:` cookie in the file: [ELF Executables](../04_executables/elf_executables.md); `__stack_size` still works with clib2 | keep the variable for 3.x and add the cookie |

The two exceptions to "a function finds its data": code built with `-msdata` reaches small variables through `r13`, and code built with `-mbaserel` reaches all of them through `r2`. A hook or an interrupt server is entered with the caller's registers, so such code must be built without `-msdata`; `-mbaserel` has an attribute that does what `__saveds` did. [PowerPC ABI](../04_executables/ppc_abi.md#data-addressing) has both, with the defect of the macro `BREL_RESTORE`.

### The Macros of amiga_compiler.h

`#include <amiga_compiler.h>` defines one set of names for SAS/C, GCC for the 68k, GCC for the PowerPC and VBCC.[^header]

| Macro | SAS/C | GCC, 68k | GCC, PowerPC (this SDK) |
|---|---|---|---|
| `ASM` | `__asm` | empty | empty |
| `REG(a0, type x)` | `register __a0 type x` | `type x __asm("a0")` | `type x` |
| `SAVEDS` | `__saveds` | `__saveds` | empty |
| `STDARGS`, `REGARGS` | `__stdargs`, `__regargs` | the same | empty |
| `INTERRUPT` | `__interrupt` | `__interrupt` | empty |
| `FAR` | `__far` | empty | empty |
| `INLINE` | `__inline` | `__inline__` | `__inline__` |
| `VARARGS68K` | empty | empty | `__attribute__((linearvarargs))` |
| `APICALL` | empty | empty | `__attribute__((libcall))` |
| `USED`, `UNUSED`, `DEPRECATED` | empty | attributes | attributes |

There is no macro for `__chip` and none for `__aligned`.

On the PowerPC `REG()` drops the register name. **The order of the parameters in the source now decides**, and for a hook it must be hook, object, message, which is `a0`, `a2`, `a1` and not the order of the register numbers:

```c
#include <amiga_compiler.h>
#include <dos/dos.h>
#include <exec/types.h>
#include <proto/exec.h>
#include <proto/utility.h>
#include <stdio.h>
#include <utility/hooks.h>

/* 3.x, SAS/C:  ULONG __saveds __asm count_fn(register __a0 struct Hook *hook,
 *                  register __a2 APTR object, register __a1 APTR message)   */
static ULONG SAVEDS ASM count_fn(REG(a0, struct Hook *hook),
                                 REG(a2, APTR object),
                                 REG(a1, APTR message))
{
    ULONG *calls = hook->h_Data;

    (void)object;
    (void)message;
    return ++*calls;
}

int main(void)
{
    ULONG calls = 0;
    struct Hook hook;

    hook.h_Entry    = (HOOKFUNC)count_fn;
    hook.h_SubEntry = NULL;
    hook.h_Data     = &calls;

    IUtility->CallHookPkt(&hook, NULL, NULL);    /* never hook.h_Entry(...) */
    printf("called %lu time(s)\n", (unsigned long)calls);
    return RETURN_OK;
}
```

The file compiles and links for AmigaOS 4 with `-lauto`; it was not run, and the 3.x side was not built here.[^hook] The cross-compiler image also has `SDI_compiler.h` and `SDI_hook.h` in `SDK/local/common/include`, a set of the same kind that covers MorphOS and AROS too and has macros for hooks and dispatchers (`HOOKPROTO`, `MakeHook`, `DISPATCHER`).[^sdi] Sources that already use the SDI headers keep them.

## Step 2: Structures With a 68k Layout

A 68k compiler aligns a `ULONG` to 2 bytes, this compiler to 4. The system headers hide that: each one switches to 2-byte packing with `#pragma pack(2)` and back at its end. **Your own structures get the native layout**, so a structure that is written to a file, sent to a 68k program or read by a 68k plug-in changes its size.[^pack]

```c
#include <exec/types.h>
#include <stddef.h>

struct Native                 /* 12 bytes here, 8 on the 68k */
{
    UWORD kind;
    ULONG length;             /* offset 4 here, 2 on the 68k */
    UBYTE flag;
};

#pragma pack(2)               /* the layout of the 68k compilers */
struct OnDisk
{
    UWORD kind;
    ULONG length;
    UBYTE flag;
};
#pragma pack()

_Static_assert(sizeof(struct Native) == 12 && offsetof(struct Native, length) == 4, "native");
_Static_assert(sizeof(struct OnDisk) ==  8 && offsetof(struct OnDisk, length) == 2, "68k layout");
```

| Structure | Needs `#pragma pack(2)` |
|---|---|
| Record of a file format of your own, written by the 68k version | yes |
| Message or ARexx data shared with a 68k program, structure that a 68k plug-in reads | yes |
| IFF chunk content | yes, if it was declared as a C structure on the 68k |
| Structure that only this program uses | no |
| Structure from a system header | already packed by the header |

`#pragma pack(push, 2)` and `#pragma pack(pop)` work as well. `__attribute__((packed))` is something else: it packs to 1 byte, so the example structure becomes 7 bytes long, which no 68k compiler produced. The price of packing is small on this processor family, since a `ULONG` at an even but not fourfold address is read with one ordinary instruction; `float` and `double` are the exception on some cores, see [PowerPC for OS 4](../17_powerpc/powerpc_for_os4.md). Keep the `_Static_assert` lines in the source: they compile on both systems and fail at build time, not in the user's files.

Byte order is not affected: both processors are big-endian. Files that come from a little-endian system are another matter, see [Porting Little-Endian Code](porting_little_endian_code.md).

## Step 3: Chip Data

`__chip` made the 68k linker put a table (a sprite image, a sound sample, a copper list) into a hunk that the loader placed in chip memory. An ELF file has no such section, and on a machine designed for PowerPC there is no chip memory and no custom chip that could read the table: draw the image with graphics.library and play the sample with AHI.

On a Classic Amiga with a PowerPC card the chips exist. A program that feeds them there allocates the block at run time with `MEMF_CHIP` and copies the table into it; [Programming a Classic Amiga](../14_driver_development/machine_classic.md) shows the rules, and [Memory](../03_exec/memory.md#chip-memory-on-a-machine-without-chips) what the flag does elsewhere.

## Step 4: Programs With Their Own Startup Code

3.x tools often replaced the startup code of the compiler to stay small or to be *pure*. The motive is weaker now: a program without any startup code and a newlib program with `printf()` were both about 67 KiB as files here, because the size is dominated by the alignment of the sections.[^size] A reason that remains is independence from newlib.library, for a command that must run before `LIBS:` exists.

The loader calls the entry point `_start` with three arguments: the argument string, its length, and the exec base. Without startup code the program does by itself what the C library did:

```c
#include <dos/dos.h>
#include <dos/dosextens.h>
#include <exec/execbase.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <workbench/startup.h>

struct ExecIFace *IExec;                     /* nobody sets these but us */
struct DOSIFace  *IDOS;

int32 _start(STRPTR args, int32 length, struct ExecBase *sysbase)
{
    struct Process   *me;
    struct WBStartup *wbmsg = NULL;
    struct Library   *dosbase;
    int32 rc = RETURN_FAIL;

    (void)args;                              /* the raw line, not split into argv */
    (void)length;
    IExec = (struct ExecIFace *)sysbase->MainInterface;
    IExec->Obtain();

    me = (struct Process *)IExec->FindTask(NULL);
    if (me->pr_CLI == ZERO)                  /* started from Workbench: */
    {                                        /* the start message must be taken */
        IExec->WaitPort(&me->pr_MsgPort);
        wbmsg = (struct WBStartup *)IExec->GetMsg(&me->pr_MsgPort);
    }

    dosbase = IExec->OpenLibrary("dos.library", 50);
    if (dosbase != NULL)
    {
        IDOS = (struct DOSIFace *)IExec->GetInterface(dosbase, "main", 1, NULL);
        if (IDOS != NULL)
        {
            if (wbmsg == NULL)               /* only a Shell start has an output stream */
                IDOS->PutStr("no startup code\n");
            rc = RETURN_OK;
            IExec->DropInterface((struct Interface *)IDOS);
        }
        IExec->CloseLibrary(dosbase);
    }

    if (wbmsg != NULL)
    {
        IExec->Forbid();                     /* the 3.x rule: reply as the last act */
        IExec->ReplyMsg(&wbmsg->sm_Message);
    }
    IExec->Release();
    return rc;
}
```

```sh
ppc-amigaos-gcc -std=gnu99 -O2 -Wall -Wextra -nostartfiles -nostdlib -o tool tool.c
```

The program compiles and links; it was **not run**.[^nostart] The rules that follow from the missing startup code:

| Missing | Consequence |
|---|---|
| Nobody sets `IExec`, `IDOS` or any other interface pointer | take `IExec` from the third argument, open the rest by hand; `-lauto` does not work, its constructors are never called |
| No `main()`, no `argv` | parse `args` yourself or call `IDOS->ReadArgs()` |
| No C library | no `printf()`, `malloc()`, `errno`; `-nostdlib` makes the linker say so. Functions that GCC calls on its own, such as `memcpy()` for a structure copy, need a version of yours or `-lgcc` and care |
| Nobody loads `r13` | do not build with `-msdata`: the first small variable is read at a random address ([PowerPC ABI](../04_executables/ppc_abi.md#small-data)) |
| Nobody takes the Workbench start message | take it and reply it as above, or the program must never get an icon. The protocol is the one of 3.x; [Started from Workbench](../08_gui/workbench_startup.md) describes the message |
| Nobody runs C++ constructors or `atexit()` functions | C only |

The `$STACK:` and `$VER:` strings work as in any program, because the loader and the `Version` command read them from the file: [Building Projects](building_projects.md).

## Step 5: Pragma Files of Your Own Libraries

A `#pragma libcall` line told the 68k compiler the offset and the registers of one library function. A native caller needs an **interface** instead, and the SDK generates its headers from a description in XML with `idltool`: `proto/`, `interfaces/`, `inline4/` and, for 68k callers, the offsets and registers of the jump table. So the port of a pragma file is the port of the library: [Writing a Library](../04_executables/writing_a_library.md) describes the XML file and the tool, which runs on AmigaOS and is not in the cross-compiler image.

If the library stays a 68k binary, a native program cannot call it through a pragma. It needs `EmulateTags()` with the registers as tags, or an interface file for the 68k library: [68k Code and Petunia](../04_executables/petunia_68k.md#from-native-to-68k-emulatetags), [Foreign Interfaces](../03_exec/libraries_and_interfaces.md#foreign-interfaces-native-calls-into-68k-libraries).

## One Source for Both Systems

| Difference | Idiom |
|---|---|
| Compiler keywords | macros of `amiga_compiler.h` (or the SDI headers) |
| Library calls | `#define __USE_INLINE__` before the `proto` headers keeps `AllocVec(...)` in the source; on OS 4 it becomes an interface call |
| Opening libraries | `-lauto` on OS 4, the compiler's auto-open on 3.x; or one function under `#ifdef __amigaos4__` that also obtains the interfaces |
| Hooks | one C function with `SAVEDS ASM` and `REG()`, always called through `CallHookPkt()` |
| amiga.lib functions (`DoMethod()`, `NewList()`, `CreatePort()`) | [Link Libraries of the System](sdk_layout.md#link-libraries-of-the-system) says which of them `-lamiga` still has |
| C library | clib2 exists for both systems: [C Runtimes](c_runtimes.md#when-to-use-which) |
| Everything else | `#ifdef __amigaos4__` |

The compiler defines `__amigaos4__`; it does not define `__SASC` or `mc68000`.

## Sources That Use MUI

MUI (Magic User Interface) is a GUI toolkit of its own beside ReAction, with a class tree on top of BOOPSI. This base does not describe it; the following is what a porter needs to find the way.

- **On the system.** AmigaOS 4 ships MUI. `muimaster.library` was 20.6271 on the Final Edition disc and is 21.1 (MUI 5) since FE Update 1, 21.210 in FE Update 2 and 21.227 in the archive of FE Update 3; the table with all releases is in [Graphics and GUI History](../16_updates/graphics_gui_history.md). Its libraries may sit in a second directory of the `LIBS:` assign: [Examining Objects](../05_dos/examining_objects.md#multi-assigns-hide-entries).
- **In the SDK.** Headers (`libraries/mui.h`, `proto/muimaster.h`, `mui/*_mcc.h` for 31 custom classes), autodocs in `Documentation/AutoDocs/MUI` and `MCC`, and examples in `Examples/MUI`. The header in the cross-compiler image carries the years 2006 to 2021 and sets `MUIMASTER_VMIN` to 20.[^mui]
- **Development.** The project page is [github.com/amiga-mui/muidev](https://github.com/amiga-mui/muidev). Which builds it offers for AmigaOS 4 was not checked.

What changes in a 3.x MUI source is what changes in any BOOPSI source, and [BOOPSI on PowerPC](../08_gui/boopsi_on_ppc.md) has the details:

| 3.x | OS 4 |
|---|---|
| `DoMethod(obj, ...)` of amiga.lib | `IIntuition->IDoMethod(obj, ...)`; `DoSuperMethodA()` → `IIntuition->IDoSuperMethodA()` |
| `MUI_NewObject()`, `MUI_DisposeObject()`, `MUI_CreateCustomClass()` | methods of `IMUIMaster`, same arguments. `-lauto` of the image does not open muimaster.library: open it and get the interface by hand |
| Dispatcher `ULONG __saveds __asm disp(register __a0 struct IClass *, register __a2 Object *, register __a1 Msg)` | plain C function `uint32 disp(struct IClass *, Object *, Msg)`, in this order; the macro `DISPATCHER()` of `SDI_hook.h` writes both forms |
| Hook functions | as in [Step 1](#step-1-replace-the-keywords); MUI calls them through the system |
| Varargs wrappers that build a tag list or a method message | `VARARGS68K`, see [PowerPC ABI](../04_executables/ppc_abi.md) |

A minimal native MUI program, with the library opened by hand and `IDoMethod()` for the notification and the input loop, compiled and linked here; it was not run.[^muitest]

Not documented and not tested here: whether a native program can use custom classes (`.mcc` files) that exist only as 68k code, and what an MUI 3.8 program meets in MUI 5 beyond the names the header marks with `MUI_OBSOLETE`.

## Best Practices

1. Remove a keyword through a macro, not by deleting it, as long as the 3.x build is alive.
2. Write the hook parameters in the order hook, object, message.
3. Put `#pragma pack(2)` and a `_Static_assert` on every structure that leaves the program.
4. Build without `-msdata` whatever is called by others: hooks, dispatchers, interrupt code.
5. Keep the startup code of the C library unless a measured reason speaks against it.
6. Compile with `-Wall`: an ignored `#pragma` shows up only as a warning.

## Pitfalls

### 1. The Registers in Numeric Order

```c fragment
/* wrong on OS 4: compiled as (hook, message, object) */
ULONG SAVEDS ASM fn(REG(a0, struct Hook *h), REG(a1, APTR msg), REG(a2, APTR obj));
```

On the 68k the names placed the arguments; here only the order does. The function gets the object where it expects the message.

### 2. The Packed Attribute

`__attribute__((packed))` on a 68k structure gives 1-byte packing: a `UBYTE` followed by a `ULONG` puts the `ULONG` at offset 1, where the 68k compiler had it at 2. Use `#pragma pack(2)`.

### 3. The Silent Pragma

`#pragma libcall MyBase MyFunc 1e 0802` is skipped. The call then needs a prototype from somewhere, and with an old `clib/` header it compiles to a call of a function `MyFunc` that no library file provides: the error comes from the linker, far from the cause.

### 4. Small Data Without Startup Code

A `-nostartfiles` program built with `-msdata` stores its first global through a register that nobody loaded. Without the option the same access is absolute and correct.

## Troubleshooting

| Message or symptom | Cause |
|---|---|
| `expected '=', ',', ';', 'asm' or '__attribute__' before` a name | `__saveds`, `__stdargs`, `__regargs`, `__interrupt`, `__far` or `__near` before the name |
| `expected identifier or '(' before '__asm'`, `expected ';', ',' or ')' before '__asm'` | `__asm` before a function name, or behind a parameter |
| `'__aligned' undeclared` | `__aligned` on a local variable, see [Step 1](#step-1-replace-the-keywords) |
| `unknown type name '__chip'`, or `expected ';' before` the type | [Step 3](#step-3-chip-data) |
| `undefined reference to 'geta4'`, `'chkabort'` | [Step 1](#step-1-replace-the-keywords) |
| `ignoring '#pragma libcall'` | [Step 5](#step-5-pragma-files-of-your-own-libraries) |
| Hook is called, arguments are swapped | parameters in register-number order |
| File of the 68k version reads shifted | [Step 2](#step-2-structures-with-a-68k-layout) |

## References

- SDK 54.25: `amiga_compiler.h` 53.31, `exec/nodes.h` (packing), `exec/execbase.h` (`MainInterface`), `workbench/startup.h`, `dos.doc/RunCommand`
- Cross-compiler image `walkero/amigagccondocker:os4-gcc11`: `SDK/local/common/include/SDI_compiler.h` 1.36, `SDI_hook.h` 1.27, `libraries/mui.h`, `SDK/clib2/include/dos.h`
- [Migration Guide](https://wiki.amigaos.net/wiki/Migration_Guide) in the documentation wiki of Hyperion: include files, interfaces, 68k hooks and interrupts, varargs
- ROM Kernel Reference Manual: Libraries, chapter "Workbench and Icon Library", for the start message of 3.x

## See Also

- [AmigaOS 4 for 3.x Programmers](../00_overview/os4_for_3x_programmers.md)
- [PowerPC ABI](../04_executables/ppc_abi.md)
- [C Runtimes](c_runtimes.md)
- [Which Call to Use](../15_references/api_selection.md)

[^tried]: One small file per keyword, compiled with `ppc-amigaos-gcc` 11.5.0, `-mcrt=newlib -std=gnu99 -Wall -Wextra`; the link errors from a link with newlib. "No object of newlib refers to it": `nm` over `SDK/newlib/lib` of the image finds no reference to `__stack`. `__stack_size` and `__check_abort_enabled` are declared in `SDK/clib2/include/dos.h`.
[^header]: `amiga_compiler.h` 53.31 (18.12.2019) of SDK 54.25, read branch by branch; the VBCC branch is left out of the table.
[^hook]: Compiled and linked with `ppc-amigaos-gcc` 11.5.0, `-mcrt=newlib -lauto`. Parameter order of a hook: `utility/hooks.h` and `utility.doc/CallHookPkt`.
[^sdi]: `SDI_compiler.h` 1.36 (30.03.2015) and `SDI_hook.h` 1.27 (04.04.2015) in the image. Whether the installer of the official SDK puts them there too was not checked.
[^pack]: The sizes and offsets are the `_Static_assert` lines of the example, which compile with GCC 11.5.0; the same test gave 7 bytes for `__attribute__((packed))` and accepted `#pragma pack(push, 2)`. The generated code reads the packed `length` with `lwz 3,2(3)`. The 68k figures are those of 2-byte alignment, as `exec/nodes.h` requests it for the system structures; no 68k compiler was run.
[^size]: `ls -l` of the two linked files: 66,816 bytes without startup code and library, 67,836 bytes for a newlib program that calls `printf()` and `signal()`; `-O2`, not stripped.
[^nostart]: Compiled and linked with the command shown; `readelf` gives `_start` as the entry point. Arguments of `_start`: `dos.doc/RunCommand` and [ELF Executables](../04_executables/elf_executables.md#starting-the-program). `IExec` from `MainInterface`: `exec/execbase.h`. The start message protocol is that of the ROM Kernel Reference Manual for 3.x and of the comment on `__WBenchMsg` in clib2's `dos.h`; that Workbench of AmigaOS 4 still needs the `Forbid()` before the reply was not checked.
[^mui]: Files of the image under `SDK/local/common/include`, `SDK/Documentation/AutoDocs` and `SDK/Examples`. Versions on the system: [Release Matrix](../16_updates/release_matrix.md).
[^muitest]: An application object with one window and one text object, about 60 lines, `-mcrt=newlib -lauto`, GCC 11.5.0. `IDoMethod()`: `intuition.doc`.
