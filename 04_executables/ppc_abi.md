[← Home](../README.md) · [Executables, Linking and 68k Code](README.md)

# PowerPC ABI — Registers, Stack Frames, Arguments, Data Addressing

<!-- type: reference -->

> **Applies to**: AmigaOS 4.1 FE, 32-bit code from GCC 11.5.0 (`ppc-amigaos`); measured with exec 53.89

## Overview

An ABI (application binary interface) is the contract between separately compiled pieces of code: which register holds which argument, who saves what, how the stack and structures are laid out. AmigaOS 4 uses the 32-bit System V ABI for PowerPC with three additions: an implicit interface argument, variable arguments that always go to the stack, and base-relative data.[^sysv] The compiler follows these rules by itself; you need them for assembler code, for reading disassemblies and crash logs, and for functions that the system calls, such as library methods and hooks. The instructions are explained in [Instruction Set](../17_powerpc/instruction_set.md), the calls through interfaces in [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md).

| You look for | Section |
|---|---|
| what a register holds, and who saves it | [Registers](#registers) |
| the callers of a function in a memory dump | [Stack Frame](#stack-frame) |
| where argument 5 or a `double` is | [Arguments and Results](#arguments-and-results) |
| `VARARGS68K`, tag lists | [Variable Arguments](#variable-arguments) |
| `Self`, `APICALL`, entry points | [Interface Calls](#interface-calls) |
| `r13`, `r2`, `-msdata`, `-mbaserel` | [Data Addressing](#data-addressing) |
| sizes, alignment, 68k layout of structures | [Types](#types) |

## Registers

| Register | Role | Preserved by a called function |
|---|---|---|
| `r0` | scratch, used in prologues | no |
| `r1` | stack pointer, always 16-byte aligned | yes |
| `r2` | System V: reserved. AmigaOS: data base with `-mbaserel` | see [Base-Relative Data](#base-relative-data) |
| `r3`, `r4` | arguments 1 and 2, return value | no |
| `r5` to `r10` | arguments 3 to 8 | no |
| `r11`, `r12` | scratch, used by call stubs | no |
| `r13` | small data pointer `_SDA_BASE_` | constant in a program |
| `r14` to `r31` | local variables | yes |
| `f0` | scratch | no |
| `f1` to `f8` | floating-point arguments, `f1` = return value | no |
| `f9` to `f13` | scratch | no |
| `f14` to `f31` | local variables | yes |
| `CR0`, `CR1`, `CR5` to `CR7` | condition fields | no |
| `CR2` to `CR4` | condition fields | yes |
| `LR`, `CTR`, `XER` | return address, call target, carry | no |

Only the use of `r2` departs from System V. The interface pointer has no fixed register: it is an ordinary first argument in `r3`. On 68k AmigaOS, `a6` always holds the library base during a call.

<img src="assets/register_roles.svg" width="980" alt="The registers r0 to r31, f0 to f31 and the condition fields CR0 to CR7 as rows of cells: r3 to r10 and f1 to f8 carry arguments, r14 to r31, f14 to f31 and CR2 to CR4 are preserved by a called function, r1 is the stack pointer, r2 and r13 are data bases, the others are scratch">

*The table as a map. In a crash log, the right half of the `r` and `f` rows still belongs to the function or to one of its callers; the left half is only reliable at the first instruction.*

| Registers in a crash log | What to expect |
|---|---|
| `r1` | must lie inside the stack of the task |
| `r3` to `r10` | arguments only at the first instruction, scratch values later |
| `r14` to `r31` | variables of the function, or of one of its callers |
| `LR` | the last return address; in a function without a frame, its caller |

Normal programs find the value 2 in `r2`. No document describes its meaning.[^r2]

### AltiVec

The P5020 CPU of the AmigaOne X5000 has no AltiVec unit. For the processors that have one, `-maltivec` makes GCC pass and return vectors in `v2` and up and keep the mask register `VRSAVE` up to date. `struct ExceptionContext` has space for 32 vector registers and `VRSAVE`.[^altivec]

## Stack Frame

The stack grows down, and each frame begins with a pointer to the one before. The odd part is the return address: the called function stores it in the frame of its caller.

<img src="assets/stack_frame_back_chain.svg" width="940" alt="The frame of a called function below the frame of its caller: the back chain at r1 points to the old r1, and the return address of the called function is stored at old r1 + 4, inside the frame of the caller">

*Left the general order for a function that saves registers and calls others, right the frame of the function listed below. A function leaves out the parts that it does not need.*[^frame]

| Offset from `r1` | Content |
|---|---|
| 0 | back chain: address of the frame of the caller |
| 4 | `LR` save word, written by the *called* function |
| 8 | first argument that did not fit into registers |

In code it looks like this:

```asm
stwu  r1,-32(r1)      # new frame and back chain in one step
mflr  r0
stw   r0,36(r1)       # LR goes into the frame of the caller
stw   r31,28(r1)
...
lwz   r0,36(r1)
mtlr  r0
lwz   r31,28(r1)
addi  r1,r1,32
blr
```

A stack trace follows the back chain, whose last link is 0, and reads the word at offset 4 of each frame. This is how the crash log of the kernel finds its callers. A leaf function without locals has no frame and does not appear in it. And there is no safe area below `r1`: System V calls the content undefined.

## Arguments and Results

Integer and floating-point registers are counted separately, so `f(int a, double d, float f)` uses `r3`, `f1`, `f2`.[^args]

| Type | Passed in | Returned in |
|---|---|---|
| integer up to 32 bits, pointer | next of `r3` to `r10` | `r3` |
| 64-bit integer | next pair `r3`/`r4`, `r5`/`r6`, `r7`/`r8`, `r9`/`r10`; high word first | `r3` (high), `r4` (low) |
| `float`, `double` | next of `f1` to `f8` | `f1` |
| `struct`, `union` | pointer to a copy, as an integer argument | up to 8 bytes: `r3`, `r4` |
| larger `struct` as a result | the caller passes a hidden pointer in `r3`; other arguments move up by one | in that memory |
| everything beyond the registers | stack, from `8(r1)` | |

A 64-bit argument that would start in an even register skips it: in `ll(int a, long long b)` the value `b` is in `r5` and `r6`, and `r4` is unused. A `double` or a 64-bit integer on the stack is aligned to 8 bytes.

The rules of this section and of the next one, applied to one argument after the other, from left to right:

```mermaid
flowchart TD
    A["Next argument"] --> L{"Variable argument of a<br/>linear function?"}
    L -->|"yes"| LS["Stack, from 8(r1), in the order written"]
    L -->|"no"| T{"Type"}
    T -->|"float, double"| F{"One of f1 to f8<br/>still free?"}
    F -->|"yes"| FR["Next of f1 to f8"]
    T -->|"struct, union"| CP["The caller makes a copy,<br/>its address is the argument"]
    CP --> G
    T -->|"integer up to 32 bits,<br/>pointer"| G{"One of r3 to r10<br/>still free?"}
    G -->|"yes"| GR["Next of r3 to r10"]
    T -->|"64-bit integer"| P{"A pair r3/r4, r5/r6,<br/>r7/r8 or r9/r10 still free?"}
    P -->|"yes"| PR["Next pair, high word first;<br/>a register in front of the pair stays unused"]
    F -->|"no"| SK["Stack, from 8(r1);<br/>a double or a 64-bit integer<br/>is aligned to 8 bytes"]
    G -->|"no"| SK
    P -->|"no"| SK
```

*Two hidden arguments take `r3` before the first visible one: the interface pointer of a [method](#interface-calls), and the pointer to the result of a function that returns a larger `struct`.*

## Variable Arguments

AmigaOS 4 has two different conventions. Mixing them compiles, if the prototype is wrong, and fails at run time.

| | Standard C | Linear |
|---|---|---|
| Selected by | `...` in a normal prototype | `VARARGS68K`, or `APICALL` with `...` |
| GCC attribute | none | `linearvarargs`, `libcall` |
| Fixed arguments | registers | registers |
| Variable arguments | registers first, then the stack | **always the stack**, from `8(r1)` |
| Condition bit 6 | 1 if arguments are in `f` registers | set to 1 in the tested code |
| Read with | `va_start`, `va_arg` | `va_startlinear`, `va_getlinearva` |
| Used by | `printf()`, all C libraries | methods such as `AllocVecTags()` |

The linear form exists for tag lists. The arguments lie in memory in the same order as an array of `struct TagItem`, so a function can pass their address on as a tag list, without any copy. The two calls side by side:

```asm
# standard: f(3, 10, 20, 30)        # linear: f(3, 10, 20, 30)
li    r3,3                          li    r9,30
li    r4,10                         stw   r9,16(r1)
li    r5,20                         li    r9,20
li    r6,30                         stw   r9,12(r1)
crclr 4*cr1+eq                      li    r9,10
bl    f                             stw   r9,8(r1)
                                    li    r3,3
                                    crset 4*cr1+eq
                                    bl    f
```

<img src="assets/standard_and_linear_varargs.svg" width="920" alt="The same call twice: standard C puts 10, 20 and 30 into r4 to r6 and leaves the stack unused; the linear form puts them on the stack at 8(r1) to 16(r1) and leaves old values in r4 to r6; a double among linear arguments leaves one word unused">

*In the linear form the registers `r4` to `r6` still hold old values. A callee that reads them, because its prototype was wrong, gets those.*[^varargs]

A `double` among linear arguments is aligned to 8 bytes: the values `0x11111111, 2.0, 0x44444444` occupy five words, the second one unused. Do not walk such a list as an array of longwords.

This example forwards its variable arguments as a tag list:

```c
#include <proto/exec.h>
#include <exec/exectags.h>
#include <stdarg.h>

/* Allocates shared memory that is always cleared, plus caller tags. */
APTR VARARGS68K alloc_cleared(uint32 size, ...)
{
    va_list ap;
    va_startlinear(ap, size);
    const struct TagItem *more = va_getlinearva(ap, const struct TagItem *);

    APTR memory = IExec->AllocVecTags(size,
        AVT_Type,           MEMF_SHARED,
        AVT_ClearWithValue, 0,
        TAG_MORE,           more);
    va_end(ap);
    return memory;
}
```

## Interface Calls

The attribute `libcall`, spelled `APICALL` in the SDK, marks the function pointers of an interface. It changes a call through a structure in two ways:[^libcall]

1. The structure pointer is passed as the first argument without being written. `IExec->FindTask(NULL)` has one visible argument and passes two: `IExec` in `r3` and `NULL` in `r4`.
2. Variable arguments are linear.

```asm
lwz   r9,OFFSET(r3)   # method pointer from the interface
li    r4,1            # first visible argument
mtctr r9
bctrl                 # r3 still holds the interface
```

The implementation is an ordinary function with an explicit first parameter `Self`. A method with variable arguments must be declared `VARARGS68K` there. See [Writing a Library](writing_a_library.md).

Two other entry points have a fixed order of arguments as well. When you read a crash log, this table tells you what `r3` to `r5` held when the function began:

| Called code | `r3` | `r4` | `r5` |
|---|---|---|---|
| Interface method | interface (`Self`) | argument 1 | argument 2 |
| Program entry `_start` | argument string | its length | exec base |
| Library `CLT_InitFunc` | library base | seglist | exec interface |

## Data Addressing

| Compiler option | Access to a global variable | Base | Limit |
|---|---|---|---|
| default | `lis` with `lwz`, absolute | none | none |
| `-msdata=sysv` | `lwz r3,x(r13)` for small items | `r13` = `_SDA_BASE_` | 64 KiB of small data |
| `-mbaserel` | `addis` with `lwz`, offset from `r2` | `r2` = `_DATA_BASE_` | none |
| `-fpic` | table entry, 16-bit offset | `r30` in the tested code | 64 KiB table |
| `-fPIC` | table entry (`.got2`) | `r30` in the tested code | none |

The compiler puts items of up to 8 bytes into `.sdata` and `.sbss` (option `-G`). `-msdata` and `-mbaserel` cannot be combined; GCC reports an error.[^data]

### Small Data

The newlib startup code loads `r13` with `_SDA_BASE_` in every program, with or without `-msdata`, and restores the old value at the end. In our test program the register pointed 0x8000 behind the start of the data segment, so that signed 16-bit offsets reach 64 KiB.

A new process does **not** inherit the register. A function started with `NP_Entry` found 0x0000000D in `r13`.[^small]

### Base-Relative Data

With `-mbaserel` all variables are addressed relative to `r2`, so one copy of the code can work with several copies of the data. That is the basis for programs that can be made resident, and for libraries with separate data for each opener. elf.library supports it with `CopyDataSegment()`, which returns a new data segment and an offset. Their sum is the value for `r2`. Before version 53.35 the function could fail to apply relocations to the copy, and FE has 53.19 to 53.30 up to Update 2, and 54.5 in Update 3.[^copy]

| Piece | Purpose |
|---|---|
| Relocations 210 to 213 (`R_PPC_AMIGAOS_BREL_…`) | offset from `_DATA_BASE_`, skipped at load time |
| `lib/baserel/` in the C library directory | startup code and libraries built with `-mbaserel` |
| `__attribute__((baserel_restore))` | the function saves `r2`, calls `__baserel_get_addr()`, and restores `r2` at the end |
| `__baserel_get_addr()` | supplied by the programmer; must return the data base in `r2` |

The attribute is for functions that foreign code calls, for example the methods of a library. Their caller has its own value, or none, in `r2`.

> [!WARNING]
> The macro `BREL_RESTORE` in `amiga_compiler.h` expands to `baserel_restore__`, with underscores only at the end. GCC 11.5.0 ignores that name with a warning, and the function is compiled without the restore code. Write the attribute without the macro.

## Types

| Type | Size | Alignment | Remark |
|---|---|---|---|
| `char` | 1 | 1 | **unsigned** by default |
| `short` | 2 | 2 | |
| `int`, `long`, pointer, `size_t` | 4 | 4 | |
| `wchar_t` | 4 | 4 | `long int` |
| `long long`, `int64` | 8 | 8 | |
| `float` | 4 | 4 | |
| `double`, `long double` | 8 | 8 | System V defines a 16-byte `long double` |

System structures that existed on 68k keep their 68k layout: the SDK headers switch to 2-byte packing with `#pragma pack(2)`. `struct Library` therefore has 34 bytes. Your own structures use the native alignment unless you ask for the other one, see [Structures with a 68k Layout](#structures-with-a-68k-layout); a packed structure can put a `float` or `double` at an odd multiple of 2, which matters on the X5000 ([Alignment](../01_hardware/powerpc_for_os4.md#alignment)). The compiler can check such assumptions:

```c
#include <exec/libraries.h>
#include <exec/types.h>
#include <stddef.h>

struct NativeAligned { char tag; double value; };

_Static_assert(sizeof(struct Library) == 34, "68k layout");
_Static_assert(offsetof(struct NativeAligned, value) == 8, "native layout");
_Static_assert(sizeof(long double) == 8, "long double is a double");
_Static_assert((char)-1 > 0, "char is unsigned");
```

### Structures with a 68k Layout

A structure of your own needs the 68k layout in three cases: it is written to or read from a file that 3.x programs share, it is passed to 68k code (a plug-in, a client of a [68k jump table](library_68k_jump_table.md)), or it extends a system structure whose size old code knows. On the 68k, compilers aligned everything larger than a byte to 2 bytes; the native rule aligns a `uint32` to 4 and a `double` to 8, so the same declaration gives other offsets.

Do what the SDK headers do: switch to 2-byte packing in front of the declarations and back to the default behind them. With GCC that is `#pragma pack(2)` and `#pragma pack()`; the headers give vbcc `#pragma amiga-align` and `#pragma default-align` for the same purpose.[^pack] Then let the compiler prove the offsets:

```c
#include <exec/types.h>
#include <stddef.h>
#include <string.h>

/* System headers first: they switch the packing on and off for themselves. */

#pragma pack(2)
struct OldRecord                    /* layout of the 3.x program */
{
    uint8  kind;                    /* offset 0, then one pad byte */
    uint32 length;                  /* offset 2; native: 4 */
    uint16 flags;                   /* offset 6 */
    float  gain;                    /* offset 8 */
    double position;                /* offset 12; native: 16 */
};
#pragma pack()

_Static_assert(offsetof(struct OldRecord, length) == 2, "68k layout");
_Static_assert(offsetof(struct OldRecord, position) == 12, "68k layout");
_Static_assert(sizeof(struct OldRecord) == 20, "68k layout");

/* Floating-point members of such a structure are read through a copy. */
double record_position(const struct OldRecord *record)
{
    double value;

    memcpy(&value, &record->position, sizeof(value));
    return value;
}
```

Three rules go with it:

- **Never leave the pragma open.** A header that ends without `#pragma pack()` changes every structure declared after it, in every file that includes it.
- **Floating-point members are the hazard.** With 2-byte packing a `float` or `double` can lie at an address that is not a multiple of 4. Reading it in place is slow or fatal on some processors: on the e5500 of the X5000 a misaligned `float` load ends the program, see [Alignment](../01_hardware/powerpc_for_os4.md#alignment). The same holds for a pointer into a byte buffer read from a file. Copy the bytes with `memcpy()` into an aligned variable, as `record_position()` does; the compiler turns the copy of a member it knows to be packed into safe instructions. Integers are harmless.
- **Do not pass the address of a packed member** to a function that expects a normal pointer (`&record->position` as `double *`); GCC warns with `-Waddress-of-packed-member`, and the callee will read it in place.

Byte order needs no care between 68k and PowerPC: both are big-endian. A file from a little-endian machine is a different problem.

### Predefined Macros

| Macro | Meaning |
|---|---|
| `__amigaos4__` | AmigaOS 4 target; use this one in new code |
| `__amigaos__`, `AMIGA`, `__AMIGA__` | also defined by compilers for 3.x |
| `__PPC__`, `__powerpc__` | PowerPC |
| `_CALL_SYSV` | System V calling convention |
| `__BIG_ENDIAN__` | byte order |
| `__CHAR_UNSIGNED__` | `char` is unsigned |

## Common Mistakes

| Mistake | Effect | Correction |
|---|---|---|
| Vararg method without `VARARGS68K` in the implementation | arguments are read from registers that hold old values | add `VARARGS68K` to the function |
| `char c; if (c == -1)` or `c < 0` | never true | use `signed char` or `int` |
| `-msdata` in a program with `NP_Entry` processes | the first access to a small variable uses a random address and crashes | build without `-msdata`, or load `r13` first |
| `-msdata` in hooks, methods, interrupt code | same, the caller owns `r13` | build that code without `-msdata` |
| `-mbaserel` without checking `r2` | crash at a global access, see below | inspect the generated code, prefer explicit context structures |
| Inline assembler that changes `r2` or `r13` | delayed crash somewhere else | leave both alone |
| `CR2` to `CR4` changed in assembler without a save | wrong branches in the caller | save `CR` or use other fields |

The first one in code, because the compiler cannot warn about it:

```c fragment
/* Wrong: reads r5 to r10, but the caller has put the values on the stack. */
static int32 my_Sum(struct MyIFace *Self, uint32 count, ...);
/* Right. */
static int32 VARARGS68K my_Sum(struct MyIFace *Self, uint32 count, ...);
```

The base-relative mistake deserves a warning of its own. In a newlib program built with `-mbaserel`, `r2` was 0 after the first `printf()`, and the next global access crashed. We do not know why. Perhaps newlib.library has a value of its own in `r2` while it runs; the test did not separate this from other explanations.[^mistakes]

## Compared with Other ABIs

| | AmigaOS 4 | System V, 32-bit PowerPC Linux | AmigaOS 3.x, 68k | Linux, x86-64 |
|---|---|---|---|---|
| Integer arguments | `r3` to `r10` | the same | chosen per system function; C code: normally the stack | 6 registers |
| Floating-point arguments | `f1` to `f8` | the same | C code: stack | 8 registers |
| Return address | `LR`, saved in the frame of the caller | the same | on the stack | on the stack |
| Library base or object | first argument in `r3` | no such thing | `a6` | no such thing |
| Variable arguments of system calls | always on the stack | as for `printf()` | on the stack | as for `printf()` |
| `r2` | data base with `-mbaserel` | thread pointer | | |
| `char` | unsigned | unsigned | signed with GCC and vbcc | signed |

Code that was compiled for PowerPC Linux therefore expects its arguments in the same registers, but it does not run here: system calls, startup and thread data are different.[^others]

## References

- [System V ABI, PowerPC Processor Supplement](https://refspecs.linuxfoundation.org/elf/elfspec_ppc.pdf), September 1995: registers, stack frame, parameter passing, small data area
- SDK 54.25: `amiga_compiler.h`, `exec/libraries.h`, `exec/interrupts.h`, `elf.doc` (`CopyDataSegment`), `dos.doc` (`RunCommand`), `exec.doc` (`CreateLibrary`)
- Output of GCC 11.5.0 and binutils 2.40 for `ppc-amigaos`

## See Also

- [ELF Executables](elf_executables.md)
- [Shared Objects](shared_objects.md)
- [Writing a Library](writing_a_library.md)
- [A 68k Jump Table for a Native Library](library_68k_jump_table.md)
- [68k Code and Petunia](petunia_68k.md)
- [PowerPC for OS 4 Programmers](../01_hardware/powerpc_for_os4.md)
- [Instruction Set](../17_powerpc/instruction_set.md)
- [Reading Crash Logs](../13_diagnostics/crash_logs.md)

[^sysv]: The rules without another note come from the System V supplement of September 1995, see References. Everything about the compiler was read from the output of GCC 11.5.0; measurements are from the emulated X5000.
[^r2]: Seen with exec 53.89 on the emulated X5000.
[^altivec]: Output of GCC 11.5.0; `exec/interrupts.h`.
[^frame]: Left: System V supplement. Right: offsets from the output of GCC 11.5.0. On the emulated X5000 the frames of a test program were all 16-byte aligned, and the back chain of the first one was 0.
[^args]: System V supplement, confirmed in the output of GCC 11.5.0.
[^varargs]: Calls from the output of GCC 11.5.0; the `double` in the lower part of the picture was tested on the emulated X5000.
[^libcall]: `amiga_compiler.h` and the output of GCC 11.5.0. The other entry points: `dos.doc/RunCommand` and `exec.doc/CreateLibrary`.
[^data]: Output and error message of GCC 11.5.0.
[^small]: Startup code of newlib in the SDK; both register values seen on the emulated X5000.
[^copy]: `elf.doc/CopyDataSegment`, and the versions of elf.library on the discs and in the updates.
[^pack]: The pragmas stand at the top and the end of the SDK headers, for example `exec/emulation.h` and `workbench/startup.h`: `#pragma pack(2)` under `__GNUC__` and `__PPC__`, `#pragma amiga-align` under `__VBCC__`. The offsets in the example are checked by the compiler, GCC 11.5.0. What the memory copy compiles to was not inspected; that it is safe for a packed member is the rule of GCC for objects of reduced alignment.
[^mistakes]: Both crashes, with `-msdata` and with `-mbaserel`, happened in test programs on the emulated X5000.
[^others]: PowerPC: the System V supplement in the References; `r2`: [`tls.h` of glibc](https://github.com/bminor/glibc/blob/master/sysdeps/powerpc/nptl/tls.h). AmigaOS 3.x: ROM Kernel Reference Manual on [library calls](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node0290.html), for `char` the [m68k part of GCC](https://github.com/gcc-mirror/gcc/blob/master/gcc/config/m68k/m68k.h) and the [vbcc manual](http://www.ibaug.de/vbcc/doc/vbcc.pdf). x86-64: [System V ABI](https://gitlab.com/x86-psABIs/x86-64-ABI).
