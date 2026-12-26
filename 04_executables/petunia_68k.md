[← Home](../README.md) · [Executables, Linking and 68k Code](README.md)

# 68k Code and Petunia — Emulation, EmuTrap Stubs, EmulateTags()

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (exec 53.89, petunia 53.6); differences in 54.x are marked

## Overview

The first Amigas had a Motorola 68000 processor or one of its successors, together called **68k**. AmigaOS 4 runs on PowerPC processors, which cannot execute that code. Many old programs run all the same, because the system contains an *emulator*: software that reads 68k instructions and does what they say. *Petunia* is the faster of its two parts.

You start an old program like any other. Type `C:ShowAppList` or start RexxMast on an AmigaOne X5000, and you run 68k machine code on a PowerPC. Nothing announces it: there is no emulator window, no configuration, and no second operating system. The program opens the same `dos.library` as a native program, gets the same file handles, and appears in the same task list.

This is the opposite of an emulator like UAE, which simulates a complete Amiga with its chips and runs the old Kickstart in it. AmigaOS 4 emulates **only the CPU**. The operating system around it is the native one. When 68k code calls `OpenWindow()`, the call leaves the emulation, runs PowerPC code, and returns.

The benefit is integration and speed: most of the time of a typical program is spent in the system, and the system is native. The price is paid by programs that go around the operating system, straight to the hardware. An old program that reaches the machine only through libraries and devices has a good chance. One that writes to 0xDFF000 or takes over the interrupts needs UAE.

If you write native code, you will still meet the 68k. A 68k program can call your library, your program may get a pointer to a 68k function in a hook, and a crash log can show registers of both processors. For these parts you should know what an interface is, see [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md).

## Basic Use

As a user you need nothing but the program. If it crashes, add it to the list in `Prefs/Compatibility`; it then runs in the slower and more compatible emulator. The other settings are under [Controlling the Emulation](#controlling-the-emulation).

As a programmer you need two calls. `IsNative()` tells whether a pointer leads to PowerPC code, and `EmulateTags()` runs 68k code like a subroutine:

```c fragment
/* Excerpt: `code` points to a function that takes a number in d0. */
if (!IExec->IsNative(code))
    result = IExec->EmulateTags(code, ET_RegisterD0, 6, TAG_DONE);
```

### What to Do with a 68k Program

| Situation | Advice |
|---|---|
| Old tool that works | use it, no action needed |
| Old tool that crashes | first add it to the Compatibility list, then look for a native version |
| Game that needs the chipset | UAE |
| New program or library | native; do not build 68k code for AmigaOS 4 |
| Ported library that old 68k programs must keep using | a 68k jump table: [A 68k Jump Table for a Native Library](library_68k_jump_table.md), only for an existing user base |
| Native callback or hook that an unchanged 68k program calls with `jsr` | one EmuTrap record: [Native Code That 68k Code Calls Directly](#native-code-that-68k-code-calls-directly) |
| Plug-in host that must load old plug-ins | `LoadSeg()`, then `EmulateTags()` with `IsNative()` before each call. The entry of a 68k seglist is at `BADDR(seglist) + 1` longword, see [pitfall 2 of ELF Executables](elf_executables.md#2-code-at-segment-plus-four-the-old-segment-layout). The plug-in's own calls into system libraries need nothing from you: they go through the jump tables |
| Old program whose speed under emulation decides whether to port it | try it; there is no figure to decide by, see [Is It Fast Enough?](#is-it-fast-enough) |

## Two Emulators

AmigaOS 4 has two emulators, an interpreter and Petunia, because no single one is good at everything. An interpreter reacts at once and is slow in the long run; a JIT (just-in-time) compiler has to translate first and is fast afterwards.[^two]

| | Interpreter | Petunia |
|---|---|---|
| Method | decodes one instruction after the other | JIT compiler, translates to PowerPC code |
| Origin | successor of the BlackBox emulation | new for AmigaOS 4, first in the 4.0 pre-release 4 |
| Location | the kernel, `emulator.resource` 53.1 | `petunia.library.kmod` 53.6 |
| Speed | mediocre | fast |
| Reaction time | very low | higher, code must be translated first |
| Compatibility | higher | lower |
| Used for | interrupts, short code, blacklisted programs, fallback | applications loaded by `LoadSeg()` |
| Can be removed | no | yes, in `Kickstart/Kicklayout` |

The two work together inside one program. Petunia translates the code segments of the program itself. When execution leaves them, for example for code that the program generated or copied somewhere, the interpreter takes over. When it returns, Petunia continues. A program that runs from a decruncher buffer therefore works, but slowly.

At any moment one of three parties executes the instructions of a 68k program, and these are the events that pass control from one to the next:

```mermaid
stateDiagram-v2
    state "Native PowerPC code" as NAT
    state "68k emulation" as EMU {
        state "Petunia, translated code of the program segments" as JIT
        state "Interpreter, one instruction after the other" as INT
        JIT --> INT: execution leaves the segments, e.g. into generated or copied code
        INT --> JIT: execution returns into the segments
    }
    [*] --> EMU: LoadSeg() of a HUNK file, the process starts
    EMU --> NAT: 68k code jumps to an EmuTrap record
    NAT --> EMU: the native function returns to the emulator
    NAT --> EMU: EmulateTags()
    EMU --> NAT: the matching rts, EmulateTags() returns d0
    EMU --> [*]: final rts, return code in d0
```

*The arrows between emulation and native code are the subject of [Calls Between 68k and Native Code](#calls-between-68k-and-native-code). A program that is listed without JIT in `DEVS:applications.dos`, or that runs on a system without Petunia, never enters the Petunia state.*

Both emulate all user and supervisor instructions of the 68040 and the instructions of the 68881 and 68882 FPU. A program that asks for the processor nevertheless hears of a 68020 with 68881, because that is the safest level: in `AttnFlags`, 68010, 68020 and 68881 are set, 68030 and 68040 are not. Every machine we looked at has the same three 68k bits; the higher bits name the PowerPC.[^attnflags]

## How a 68k Program Runs

```mermaid
sequenceDiagram
    participant D as dos.library
    participant H as hunk.library
    participant E as 68k emulator
    participant S as Stub
    participant N as Native method
    D->>H: load HUNK file
    H-->>D: seglist of 68k hunks
    D->>D: check DEVS:applications.dos
    D->>E: run at the first hunk, a0 and d0 = arguments
    E->>E: 68k instructions
    E->>S: jsr -x(a6) into a system library
    S->>N: interface method with r3 to r10
    N-->>S: result in r3
    S-->>E: result in d0
    E-->>D: final rts, return code in d0
```

1. **Load.** `LoadSeg()` sees the HUNK magic 0x000003F3 and uses hunk.library. The result has the old layout, and `GSLI_68KHUNK` identifies it. See [ELF Executables](elf_executables.md).
2. **Check.** dos.library knows the size and a checksum of the file. It compares them with the list `DEVS:applications.dos`. An entry there can stop a program, warn the user, or keep the JIT away from it.
3. **Lock the stack.** The pager, the part of the kernel that can move memory pages to a swap partition ([Virtual Memory and the Pager](../03_exec/virtual_memory_pager.md)), may not move the stack of a process that runs 68k code to disk. The process is started as if `NP_LockStack` were set.
4. **Emulate.** The register set of the 68k is a block of memory. `a7` points into the normal stack of the process.
5. **Cross over.** A call to a system library ends in a stub that switches to native code.

What these steps add to the start of a program, and where such a start can wait, for example for the requester of an entry in `DEVS:applications.dos`, is in [Program Start](program_start.md#what-a-68k-start-adds).

It does not take much to be a 68k program. A HUNK file of 40 bytes with the two instructions `moveq #0,d0` and `rts` starts through `SystemTags()` and ends with return code 0.[^run]

### Where Is 68k Code Still Used?

A 4.1 FE system disk carries most of its HUNK files in these places:[^scan]

| Directory | Files | Examples |
|---|---|---|
| `Libs/` | 50 | `rexxsyslib.library`, `rexxmathlib.library`, `mathtrans.library`, `xpk` packers, `xad` clients |
| `C/` | 23 | `xadUnFile`, `xPack`, `Show68kLoads`, `ShowAppList` |
| `System/`, `Utilities/`, `L/` | 3 | `RexxMast`, `IconEdit`, `AHI-Handler` |

ARexx is the prominent case: its interpreter is still 68k code. Without the emulator, no ARexx script would run.

68k interrupt code works too, as far as the machine has the source. A server that an emulated program adds with `AddIntServer()` is called through the interpreter inside the interrupt ([Writing an Interrupt Server](../03_exec/interrupts_and_exceptions.md#writing-an-interrupt-server)), with the register contents a 68k server expects ([Programming a Classic Amiga](../14_driver_development/machine_classic.md#interrupts-custom-chip-sources-and-68k-servers)). Which interrupt numbers exist on a machine without custom chips is in [Interrupt Numbers](../03_exec/interrupts_and_exceptions.md#interrupt-numbers).

## Calls Between 68k and Native Code

### From 68k to Native: the EmuTrap

A 68k program calls a function with `jsr -30(a6)`. The jump table below the base of a native library holds jumps to small records in memory. `exec/emulation.h` defines them:

```c sdk=exec/emulation.h
struct EmuTrap
{
    uint32  Instruction;                 /* TRAPINST, see below    */
    uint16  Type;                        /* TRAPTYPE or TRAPTYPENR */
    uint32  (*Function)(uint32 *Reg68K); /* PPC function address,
                                          * also see "enRegConst" below
                                          * but watch out byteoffsets!
                                          */
};
```

`Instruction` is 0x4EF80000, the 68k code for "jump to absolute address 0". No sane program does that, so the emulator takes it as the signal to switch. It then calls `Function` as PowerPC code. The parameter is a pointer to the 68k registers, with `d0` at byte offset 0, `a0` at 32, and `a6` at 56. `Type` 4 stores the result in `d0`; type 5 has no result, and `d0` keeps its old value. The header packs the structure to 2 bytes, so a record has 10 bytes.

You can follow the chain in a running system: the vector at -294 of the exec base is a 68k `jmp` to such a record of type 4, and its function is native. A program can also build a record of its own and let 68k code reach it with `jsr`.[^emutrap]

The function behind the record is a small stub that fetches the arguments. This one, from elf.library, serves a call with parameters in `a0` and `a1`:

```asm
stub_CloseElfPPC:
lwz   r10,56(r3)      # a6 = library base
lwz   r4,32(r3)       # a0 = first argument
lhz   r9,18(r10)      # lib_PosSize
lwz   r5,36(r3)       # a1 = second argument
add   r9,r10,r9       # struct ExtendedLibrary behind the base
lwz   r3,32(r9)       # MainIFace = Self
lwz   r9,84(r3)       # method pointer
mtctr r9
bctr                  # the method returns directly to the emulator
```

Together, slot, record, stub, and interface form one chain of pointers:

<img src="assets/emutrap_call_path.svg" width="980" alt="A 68k call jumps through the slot of the jump table to the EmuTrap record; the record names the PowerPC stub; the stub reads the 68k registers and MainIFace behind the library base and jumps to the native method, whose result goes back to d0">

*Follow the numbers from the `jsr` at the top left to the result in `d0` at the top right.*[^chain]

This is why `struct ExtendedLibrary` has the field `MainIFace` with the comment "For 68k cross-calls", and why `CreateLibrary()` has the tags `CLT_Vector68K`, `CLT_Legacy`, and `CLT_NoLegacyIFace`. A library without a 68k vector table offers 68k programs only the four standard functions. How to give your own library such a table, with stubs written in C, is shown in [A 68k Jump Table for a Native Library](library_68k_jump_table.md).

### Native Code That 68k Code Calls Directly

An unchanged 68k program gets a function pointer from your native plug-in or library, a callback or the `h_Entry` of a hook, and jumps to it with `jsr`. It executes whatever lies there as 68k code. PowerPC instructions there mean a crash, so the pointer you hand out must lead to an EmuTrap record, and the record to your function.

Whether you need this depends on how the 68k program calls. If it calls a hook through `CallHookPkt()` of utility.library, the call arrives in the native function of that name, which asks `IsNative()` and calls a native `h_Entry` directly: nothing to do. If it loads `h_Entry` and jumps there itself, as much 3.x code and the link library function `CallHookA()` do, **nobody arranges anything**: only the record helps. That follows from the mechanism above; when in doubt, hand out the record, because it serves both kinds of callers.

The record is constant data of your program. The function behind it has the fixed form of all trap functions: one parameter, the pointer to the 68k registers. A hook function finds the hook in `a0`, the object in `a2` and the message in `a1`:

```c
#include <proto/exec.h>
#include <exec/emulation.h>
#include <utility/hooks.h>
#include <dos/dos.h>
#include <stdio.h>
#include <string.h>

/* The native hook function, in the form the emulator calls. */
static uint32 double_it(uint32 *regs)
{
    struct Hook *hook    = (struct Hook *)regs[REG68K_A0 / 4];
    uint32      *message = (uint32 *)regs[REG68K_A1 / 4];
    uint32      *calls   = hook->h_Data;

    (*calls)++;
    return *message * 2;            /* TRAPTYPE: the result goes to d0 */
}

/* What 68k code may jump to: 10 bytes, in the constant data of the program. */
static const struct EmuTrap double_it_trap = { TRAPINST, TRAPTYPE, double_it };

/* Stands for the unchanged 68k program, which calls the hook in a0 itself:
 * movea.l 8(a0),a3 ; jsr (a3) ; rts          (8 = offset of h_Entry) */
static const uint16 caller68k[] = { 0x2668, 0x0008, 0x4E93, 0x4E75 };

int main(void)
{
    uint32 calls = 0, message = 21;
    struct Hook hook;

    memset(&hook, 0, sizeof(hook));
    hook.h_Entry = (HOOKFUNC)&double_it_trap;   /* the record, not the function */
    hook.h_Data  = &calls;

    uint16 *code = IExec->AllocVecTags(sizeof(caller68k), AVT_Type, MEMF_PRIVATE, TAG_DONE);
    if (code == NULL)
        return RETURN_FAIL;
    memcpy(code, caller68k, sizeof(caller68k));
    IExec->CacheClearE(code, sizeof(caller68k), CACRF_ClearI | CACRF_ClearD);

    uint32 result = IExec->EmulateTags(code,
        ET_RegisterA0, &hook,
        ET_RegisterA1, &message,
        ET_RegisterA2, NULL,
        TAG_DONE);
    printf("result %lu after %lu call\n", (unsigned long)result, (unsigned long)calls);

    IExec->FreeVec(code);
    return RETURN_OK;
}
```

Compiles; not run in this form. Expected output: `result 42 after 1 call`. A record of this kind, reached from 68k code with `jsr`, was run earlier for this article: its function saw the values of `d0`, `a0` and `a6`, and types 4 and 5 behaved as described.[^emutrap]

For a function that is not a hook the only difference is which registers you read; you define them, as the author of a 3.x library did with its FD file. A function without a result uses `TRAPTYPENR`, so that `d0` keeps its value. The record must stay valid as long as any 68k code can still call it, which constant data of a loaded program or library guarantees; whether a record may be built in allocated memory, and of which type, was not tested.

### From Native to 68k: EmulateTags()

A native program enters 68k code with `IExec->EmulateTags()`. The call behaves like a `jsr`: it runs until the matching `rts` and returns the content of `d0`. This complete program multiplies two numbers in 68k code and prints 42:

```c
#include <proto/exec.h>
#include <exec/emulation.h>
#include <dos/dos.h>
#include <stdio.h>
#include <string.h>

/* muls.w d1,d0 ; rts */
static const uint16 code[] = { 0xC1C1, 0x4E75 };

int main(void)
{
    /* Not executable memory, so that IsNative() is false for the code. */
    uint16 *copy = IExec->AllocVecTags(sizeof(code),
        AVT_Type, MEMF_PRIVATE, TAG_DONE);
    if (copy == NULL)
        return RETURN_FAIL;

    memcpy(copy, code, sizeof(code));
    /* Other 68k code may have been at this address before. */
    IExec->CacheClearE(copy, sizeof(code), CACRF_ClearI | CACRF_ClearD);

    uint32 result = IExec->EmulateTags(copy,
        ET_RegisterD0, 6,
        ET_RegisterD1, 7,
        TAG_DONE);
    printf("%lu\n", (unsigned long)result);

    IExec->FreeVec(copy);
    return RETURN_OK;
}
```

The tags set up the processor before the jump:[^emulate]

| Tag | Meaning |
|---|---|
| `ET_RegisterD0` to `ET_RegisterA6` | initial register values; all others are undefined |
| `ET_RegisterA7` | in the header, not in the autodoc, which says that `a7` is always loaded with the current stack pointer; use `ET_StackPtr` |
| `ET_Offset` | added to the start address; use the library base plus a negative offset for a 68k library |
| `ET_SaveParamRegs` | restore `d2` to `d7` and `a2` to `a6` as far as they were passed; advised for native code that emulated code may call |
| `ET_SaveRegs` | restore all of `d2` to `d7` and `a2` to `a6` |
| `ET_StackPtr` | other stack for the 68k code |
| `ET_SuperState` | run in supervisor mode |
| `ET_NoJIT` | in the header only; the autodoc mentions that a call can exclude the JIT, but not how. Accepted, its effect is not proven |
| `ET_FPRegisters`, `ET_FPRegisterMask` | documented, but the autodoc lists them as not implemented |

Which emulator runs your code? The system picks the "most appropriate" one, says the autodoc, and gives no rule. With variations of the example you can at least see what the 68k code gets to work with:[^experiments]

| Experiment | Result |
|---|---|
| `IsNative()` for 68k code in `.rodata` and in allocated memory | false; `main()` of the program gives true |
| the same code run directly from `.rodata` | 42 |
| start address plus 30 with `ET_Offset, -30` | 42 |
| `move.l a7,d0` | address inside the stack of the process |
| `move.l a7,d0` with `ET_StackPtr` | the given top minus 4, the return address of the `jsr` |
| `FindTask(NULL)` through the 68k vector: exec base, `ET_Offset, -294`, `a6` and `a1` set | the same task as the native call |

### Function Pointers From Both Worlds

The value of a pointer does not tell which processor the code is for. exec places native code into specially marked memory, and everything outside it counts as 68k code. The question to ask is `IExec->IsNative(pointer)`.

Most system functions that take a callback ask it for you and accept both kinds: hooks through `CallHookPkt()`, and process entry points. `CallHookPkt()` gives a native and a 68k hook function the same arguments; the 68k function receives the hook in `a0`, the object in `a2`, and the message in `a1`.[^hooks]

```mermaid
flowchart TB
    P["Function pointer from outside"] --> Q{"IsNative()?"}
    Q -->|"true"| C["Call as a C function: arguments in r3, r4, r5"]
    Q -->|"false"| K{"Register convention known?"}
    K -->|"yes"| E["EmulateTags() with ET_Register tags"]
    K -->|"no"| X["Cannot be called"]
    H["struct Hook"] --> U["CallHookPkt(): decides by itself"]
```

## What Cannot Work

| Program does | Result | Way out |
|---|---|---|
| writes to custom chips or CIA registers | there are none in an AmigaOne, Sam or Pegasos. A Classic Amiga has them; whether such programs work there was not tested | E-UAE, started through RunInUAE |
| own copper lists, blitter code | same | same |
| boots from a floppy, takes over the system | not a process that dos.library can load | same |
| uses an MMU or accelerator library for a 68k board | manages hardware that is not there | not needed, remove it |
| depends on exact CPU speed | the speed varies between translation and execution | rarely fixable |
| patches system functions with `SetFunction()` | native programs call through interfaces and do not see the patch | see [What Replaces a SetFunction() Patch](../03_exec/patching_system_functions.md#what-replaces-a-setfunction-patch); `SetMethod()` has its own dangers |
| reads private fields of system structures | the common public fields kept their offsets, but some hold no useful value any more, and private data differs: [ExecBase](../03_exec/execbase_and_structures.md) | correct the program |
| WarpOS or PowerUP code for older PowerPC boards | not 68k code | separate compatibility libraries, not tested here |

The first row is documented. The others follow from the design described above; we did not try them. When emulated code fails, the kernel has messages of its own for it, for example "68k ILLEGAL INSTRUCTION", and others for privilege violations and for line A and line F codes.[^cannot]

## Controlling the Emulation

- **One program without JIT**: add it with `Prefs/Compatibility`. The program edits `DEVS:applications.dos`, where a file is identified by `FILEXSUM` and `FILESIZE`, not by name. Each library and plug-in of the program is a separate file and needs its own entry.
- **Stop or question a known bad program**: the same file has `RUNOPTION` with 0 = run, 1 = stop, 2 = deny with a message, 3 = ask.
- **No JIT at all**: put a semicolon before the `petunia.library.kmod` line in `Kickstart/Kicklayout` and restart the machine from cold. It saves about 1 MB for the module plus the tables and translated code.
- **See what runs**: `IDebug->IsIn68kEmulator()` checks a suspended or crashed task (V53.59+). The crash log prints `d0` to `d7` and `a0` to `a7` below the PowerPC registers, zero for a native task.[^control]

## Is It Fast Enough?

There is no figure in this base, and none in the documentation of the system, that answers the question for your program: nothing was timed on hardware, and a JIT running inside an emulated machine says little about the same JIT on a processor. **The advice is: try the old program on the target machine before you decide to port it for speed.**

What you can do yourself, on the machine that matters:

| Question | Method |
|---|---|
| How much slower is my inner loop as 68k code? | Run the same loop twice in one native test program: compiled natively, and as 68k code through `EmulateTags()`; time both with the time base as in [Performance](../17_powerpc/performance.md). Report the ratio, not the times. Run the 68k loop long enough that translation does not dominate |
| What does one call into the system cost? | Time many calls of a trivial library function through its 68k vector, as in the `FindTask()` experiment above, against the same number of direct calls |
| JIT or interpreter? | Compare the run time with the program on the Compatibility list (no JIT) and off it. No documented call tells from inside which one runs; `ET_NoJIT` showed no difference in our test. The disk carries a 68k tool `C:Show68kLoads`, which was not examined |

A program that spends its time in system calls gains little from a port of its own code, because those calls are native already. One that calculates in its own loops gains most.

## Best Practices

1. Build new code natively; 68k code sees only the old functions.
2. Ask `IsNative()` before you call a function pointer that came from outside.
3. Call hooks with `CallHookPkt()`, which does this for you.
4. Set every register that the 68k function reads, `a6` for library functions.
5. Give `ET_SaveParamRegs, TRUE` when 68k code may be your caller.
6. Clear the caches after you write or change 68k code.
7. Put every file of a problem program on the Compatibility list, libraries included.

## Pitfalls

### 1. "Just a Function Pointer": Calling 68k Code as C

```c fragment
/* Wrong. */
uint32 result = ((uint32 (*)(struct Hook *, APTR, APTR))hook->h_Entry)(hook, object, message);
```

If the hook came from a 68k program, the PowerPC executes 68k opcodes. The bits form other, valid or invalid, instructions, and the crash is far from the cause. Let utility.library decide:

```c fragment
/* Right: works for native and for 68k hooks. */
uint32 result = IUtility->CallHookPkt(hook, object, message);
```

### 2. "Self-Made Code Without a Cache Clear"

```c fragment
/* Wrong: the old translation or the old cache line may run. */
code[0] = 0xD081;                       /* add.l d1,d0 */
IExec->EmulateTags(code, ET_RegisterD0, 6, ET_RegisterD1, 7, TAG_DONE);
```

A 68k program, or a native one for the emulator, changes code in memory and runs it again. This failed already on a 68040, and with a JIT there is one more copy that can be stale, the translated code.

You may not notice in a test. Changed code in allocated memory ran correctly through `EmulateTags()` without a cache clear when we tried it, which proves nothing for code that Petunia has translated, or for hardware with real caches. Call `CacheClearE()` or `CacheClearU()` after every change:

```c fragment
/* Right. */
code[0] = 0xD081;
IExec->CacheClearE(code, code_size, CACRF_ClearI | CACRF_ClearD);
IExec->EmulateTags(code, ET_RegisterD0, 6, ET_RegisterD1, 7, TAG_DONE);
```

How long translated code is kept, and what happens when its memory is full, is not described anywhere we found.[^cache]

### 3. "The Registers I Did Not Set": a6 Is Missing

```c fragment
/* Wrong. */
IExec->EmulateTags(library_base, ET_Offset, -30, ET_RegisterD1, name, TAG_DONE);
```

A 68k library function expects its base in `a6`. A register without a tag is undefined, so `a6` is not the base. Add it. If the caller may be 68k code itself, add `ET_SaveParamRegs, TRUE` as well:

```c fragment
/* Right. */
IExec->EmulateTags(library_base,
    ET_Offset,        -30,
    ET_RegisterA6,    library_base,
    ET_RegisterD1,    name,
    ET_SaveParamRegs, TRUE,
    TAG_DONE);
```

### 4. "Only the Main Program Is on the List"

Add `UnArc` to the Compatibility list, and the JIT is still used. Its work is done in `xadmaster.library` and the files in `LIBS:xad/`, which are separate executables with separate checksums. Add every part, as `emulators.readme` explains for exactly this program.

## Compared with Other Systems

Changing the processor and keeping the programs is an old problem, and other systems have solved it in a similar way:

| System | Old code | New processor | Method | Calls into the system |
|---|---|---|---|---|
| **AmigaOS 4** | 68k | PowerPC | interpreter and JIT compiler | through stubs into native libraries |
| MorphOS | 68k | PowerPC | JIT compiler, part of the system | native libraries |
| Mac OS 7 to 9 | 68k | PowerPC | interpreter, later a translating emulator, in the system | mixed: parts of the system were 68k code themselves |
| Mac OS X with Rosetta | PowerPC | x86 | translation at run time, per process | libraries of the old processor, native kernel |
| macOS with Rosetta 2 | x86-64 | ARM64 | mostly translated before the start | libraries of the old processor, native kernel |
| UAE | a whole Amiga | any | processor and chips emulated | none: the old system runs inside |

Classic Mac OS is the closest relative: 68k and native code share one address space and call each other, through "universal procedure pointers" there and through `IsNative()` and EmuTrap records here. Rosetta never mixes both in one process, so it needs no such test.[^others]

Three beliefs of 3.x programmers that do not hold:

- **"My 68k build is good enough."** It runs, but it sees the old API only. Interfaces, 64-bit file functions, and functions marked "not callable by legacy 68K applications" are missing.
- **"The JIT makes it as fast as native."** The documentation does not say so. `emulators.readme` says only that translated code can, in theory, run faster than the original code on its original processor. We have no numbers: an emulated X5000 would give misleading ones. See [Is It Fast Enough?](#is-it-fast-enough).
- **"petunia.library not found means a broken system."** The debug kernel prints this for each task that starts before the module is initialized. It is harmless.[^harmless]

## FAQ

**How do I see whether a program is 68k?** `GetSegListInfo()` with `GSLI_68KHUNK` tells a program. A HUNK file starts with 0x000003F3, an ELF file with 0x7F454C46.

**Can a 68k program use a PowerPC library?** Yes, if the library has a 68k jump table. Those that already existed in 3.x normally do, some new ones such as application.library do not, see [Foreign Interfaces](../03_exec/libraries_and_interfaces.md#foreign-interfaces-native-calls-into-68k-libraries).

## References

- `Documentation/emulators.readme` and `Devs/applications.dos` of the 4.1 FE system disk
- SDK 54.25: `exec/emulation.h`, `exec/libraries.h`, `exec.doc` (`Emulate`, `IsNative`, `CreateLibrary`, `IsIn68kEmulator`), `dos.doc` (`CreateNewProc`, `GetSegListInfo`)
- [Extensive 68K Emulation Capabilities](https://amigaos.net/content/127/extensive-68k-emulation-capabilities), amigaos.net
- Disassembly of elf.library 53.27, strings of the kernel 53.89

## See Also

- [ELF Executables](elf_executables.md)
- [Program Start](program_start.md)
- [A 68k Jump Table for a Native Library](library_68k_jump_table.md)
- [PowerPC ABI](ppc_abi.md)
- [Writing a Library](writing_a_library.md)
- [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)
- [From Power-On to Workbench](../02_boot/boot_overview.md)

[^two]: `Documentation/emulators.readme` on the system disk, and the official product page (see References), also for the emulated instruction sets. The module versions are those of a 4.1 FE disk.
[^attnflags]: The values are 0xC013 on the X5000, 0x9813 on the Pegasos II, 0xA013 on the Sam460ex and 0x8213 on a Classic with CyberStormPPC, all emulated.
[^run]: Tried on the emulated X5000 with exec 53.89, where `IExec->IsNative()` returned false for the first instruction. The stack rule: `dos.doc/CreateNewProc`.
[^scan]: Scan of the files on one disk. Bitmap fonts, the material for UAE, MUI images, and a few single files are left out.
[^emutrap]: `exec/emulation.h`; followed and rebuilt on the emulated X5000 with exec 53.89. In our own record the native function saw the values of `d0`, `a0` and `a6`; the results of type 4 and type 5 behaved as described.
[^chain]: Record from `exec/emulation.h`, stub from the disassembly of elf.library 53.27, slot and record checked at the exec base of 53.89.
[^emulate]: `exec.doc/Emulate` and `exec/emulation.h`.
[^experiments]: Emulated X5000, exec 53.89. The example itself also printed 42 on the emulated Sam460ex and Classic. `ET_NoJIT` gave the same result as without it, and the test cannot tell which emulator ran the code.
[^hooks]: `utility.doc/CallHookPkt`; both kinds of hook functions were called on the emulated X5000.
[^cannot]: Documented on the product page in the References. The messages are strings in the kernel 53.89.
[^control]: `exec.doc/IsIn68kEmulator`, the comments in `Devs/applications.dos`, `emulators.readme`; the 1 MB is the size of the module file. The crash log was seen on the emulated X5000.
[^cache]: The danger from translated code is our conclusion from the way a JIT works.
[^harmless]: Seen in the boot log; explained in x5000-emu, `docs/os4-boot-chain.md`.
[^others]: MorphOS: [introduction](https://www.morphos-team.net/intro) and [developer manual](https://archive.org/download/morphos-3.17/morphos-3.17.iso/Docs%2FMorphOS-dev.pdf). Mac OS: Inside Macintosh, [PowerPC system software](https://developer.apple.com/legacy/library/documentation/mac/pdf/PPC_System_Software/Intro_to_PowerPC.pdf) and [Mixed Mode Manager](https://developer.apple.com/library/archive/documentation/mac/pdf/PPC_System_Software/Mixed_Mode_Mgr.pdf); the translating emulator: [Technical Note PT39](https://web.archive.org/web/2003/http://developer.apple.com/technotes/pt/pt_39.html). Rosetta: Apple on the [PowerPC version](https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/universal_binary/universal_binary_exec_a/universal_binary_exec_a.html) and on [Rosetta 2](https://developer.apple.com/documentation/apple-silicon/about-the-rosetta-translation-environment). UAE: [WinUAE](https://www.winuae.net/) and [FS-UAE](https://fs-uae.net/).
