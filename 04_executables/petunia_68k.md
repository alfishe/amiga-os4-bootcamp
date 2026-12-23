[← Home](../README.md) · [Executables, Linking and 68k Code](README.md)

# 68k Code and Petunia

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE (exec 53.89, petunia 53.6); differences in 54.x are marked

## Overview

Type `C:ShowAppList` or start RexxMast on an AmigaOne X5000 and you run Motorola 68k machine code on a PowerPC. Nothing announces it: there is no emulator window, no configuration, and no second operating system. The program opens the same `dos.library` as a native program, gets the same file handles, and appears in the same task list.

This is the opposite of an emulator like UAE, which simulates a complete Amiga with its chips and runs the old Kickstart in it. AmigaOS 4 emulates **only the CPU**. The operating system around it is the native one. When 68k code calls `OpenWindow()`, the call leaves the emulation, runs PowerPC code, and returns.

The benefit is integration and speed: most of the time of a typical program is spent in the system, and the system is native. The price is that every program that goes around the operating system, straight to the hardware, cannot work. Two questions decide the fate of an old program:

- Does it reach the machine only through libraries and devices? Then it has a good chance.
- Does it write to 0xDFF000 or take over the interrupts? Then it needs UAE.

This matters also for new code. A native library can be called by a 68k program, a native program may get a pointer to a 68k function in a hook, and a crash log can show registers of both processors.

## Two Emulators

| | Interpreter | Petunia |
|---|---|---|
| Method | decodes one instruction after the other | JIT (just-in-time) compiler, translates to PowerPC code |
| Origin | successor of the BlackBox emulation | new for AmigaOS 4, first in the 4.0 pre-release 4 |
| Location | the kernel, `emulator.resource` 53.1 | `petunia.library.kmod` 53.6 |
| Speed | mediocre | fast |
| Reaction time | very low | higher, code must be translated first |
| Compatibility | higher | lower |
| Used for | interrupts, short code, blacklisted programs, fallback | applications loaded by `LoadSeg()` |
| Can be removed | no | yes, in `Kickstart/Kicklayout` |

The table follows the document `emulators.readme` on the system disk and the official product page `[Web]`. Module versions are those of a 4.1 FE disk `[RE]`.

Both emulate all user and supervisor instructions of the 68040 and the instructions of the 68881 and 68882 FPU. The system tells programs only that a 68020 with 68881 is present, because that is the safest level. The live `AttnFlags` were 0xC013 on the X5000: 68010, 68020 and 68881 are set, 68030 and 68040 are not. The same three 68k bits are set on the emulated Pegasos II (0x9813), Sam460ex (0xA013) and Classic with a CyberStormPPC (0x8213); the higher bits name the PowerPC `[Live]`.

The two work together inside one program. Petunia translates the code segments of the program itself. When execution leaves them, for example for code that the program generated or copied somewhere, the interpreter takes over. When it returns, Petunia continues. A program that runs from a decruncher buffer therefore works, but slowly.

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
3. **Lock the stack.** The pager may not move the stack of a process that runs 68k code to disk. The process is started as if `NP_LockStack` were set `[AutoDoc dos/CreateNewProc]`.
4. **Emulate.** The register set of the 68k is a block of memory. `a7` points into the normal stack of the process.
5. **Cross over.** A call to a system library ends in a stub that switches to native code.

A 40-byte HUNK file with the two instructions `moveq #0,d0` and `rts` was written to `RAM:` and started through `SystemTags()`. It ended with return code 0 `[Live]`. `IExec->IsNative()` returned false for the address of its first instruction `[Live]`.

### Where Is 68k Code Still Used?

A scan of a 4.1 FE system disk found most HUNK files in these places. Bitmap fonts, the material for UAE, MUI images, and a few single files are left out `[RE]`:

| Directory | Files | Examples |
|---|---|---|
| `Libs/` | 50 | `rexxsyslib.library`, `rexxmathlib.library`, `mathtrans.library`, `xpk` packers, `xad` clients |
| `C/` | 23 | `xadUnFile`, `xPack`, `Show68kLoads`, `ShowAppList` |
| `System/`, `Utilities/`, `L/` | 3 | `RexxMast`, `IconEdit`, `AHI-Handler` |

ARexx is the prominent case: its interpreter is still 68k code. Without the emulator, no ARexx script would run.

## Crossing the Border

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

`Instruction` is 0x4EF80000, the 68k code for "jump to absolute address 0". No sane program does that, so the emulator takes it as the signal to switch. It then calls `Function` as PowerPC code. The parameter is a pointer to the 68k registers, with `d0` at byte offset 0, `a0` at 32, and `a6` at 56. `Type` 4 stores the result in `d0`; type 5 has no result. The header packs the structure to 2 bytes, so a record has 10 bytes.

All of this was confirmed in exec 53.89 `[Live]`. The vector at -294 of the exec base is a 68k `jmp` to such a record of type 4, and its function is native. A program can also build its own record: 68k code reached it with `jsr`, the native function saw the values of `d0`, `a0`, and `a6`, and with type 4 its result came back in `d0`. With type 5 `d0` kept its old value.

elf.library 53.27 shows a complete stub for a call with parameters in `a0` and `a1` `[RE]`:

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

*Record from `exec/emulation.h` `[SDK]`; path through the stub from elf.library 53.27 `[RE]`; the slot and the record were checked with the exec base of 53.89 `[Live]`.*

This is why `struct ExtendedLibrary` has the field `MainIFace` with the comment "For 68k cross-calls", and why `CreateLibrary()` has the tags `CLT_Vector68K`, `CLT_Legacy`, and `CLT_NoLegacyIFace`. A library without a 68k vector table offers 68k programs only the four standard functions.

### From Native to 68k: EmulateTags()

A native program enters 68k code with `IExec->EmulateTags()`. The call behaves like a `jsr`: it runs until the matching `rts` and returns the content of `d0`.

| Tag | Meaning |
|---|---|
| `ET_RegisterD0` to `ET_RegisterA6` | initial register values; all others are undefined |
| `ET_RegisterA7` | in the header, not in the autodoc, which says that `a7` is always loaded with the current stack pointer; use `ET_StackPtr` |
| `ET_Offset` | added to the start address; use the library base plus a negative offset for a 68k library |
| `ET_SaveParamRegs` | restore `d2` to `d7` and `a2` to `a6` as far as they were passed; advised for native code that emulated code may call |
| `ET_SaveRegs` | restore all of `d2` to `d7` and `a2` to `a6` |
| `ET_StackPtr` | other stack for the 68k code |
| `ET_SuperState` | run in supervisor mode |
| `ET_NoJIT` | in the header, not in the autodoc; by its name, use the interpreter; accepted in a test, with the same result `[Live]` |
| `ET_FPRegisters`, `ET_FPRegisterMask` | documented, but the autodoc lists them as not implemented |

The complete program below multiplies two numbers in 68k code. It printed 42 on the emulated X5000, Sam460ex and Classic `[Live]`.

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

More results from the same system `[Live]`:

| Test | Result |
|---|---|
| `IsNative()` for 68k code in `.rodata` and in allocated memory | false; `main()` of the program gives true |
| the same code run directly from `.rodata` | 42 |
| start address plus 30 with `ET_Offset, -30` | 42 |
| `move.l a7,d0` | address inside the stack of the process |
| `move.l a7,d0` with `ET_StackPtr` | the given top minus 4, the return address of the `jsr` |
| `FindTask(NULL)` through the 68k vector: exec base, `ET_Offset, -294`, `a6` and `a1` set | the same task as the native call |

### Function Pointers From Both Worlds

The value of a pointer does not tell which processor the code is for. exec places native code into specially marked memory, and everything outside it counts as 68k code `[AutoDoc utility/CallHookPkt]`. Most system functions that take a callback accept both kinds: hooks through `CallHookPkt()`, and process entry points. They ask the same question that you must ask when you call a foreign pointer yourself: `IExec->IsNative(pointer)`. In a test `CallHookPkt()` ran a native and a 68k hook function with the same arguments. The 68k function received the hook in `a0`, the object in `a2`, and the message in `a1` `[Live]`.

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
| patches system functions with `SetFunction()` | native programs call through interfaces and do not see the patch | `SetMethod()`, with its own dangers |
| reads private fields of system structures | the common public fields kept their offsets, but some hold no useful value any more, and private data differs: [ExecBase](../03_exec/execbase_and_structures.md) | correct the program |
| WarpOS or PowerUP code for older PowerPC boards | not 68k code | separate compatibility libraries, not tested here |

The first row is documented `[Web]`. The others follow from the design described above and were not tested `[Inferred]`. The kernel has its own messages for faults of emulated code, for example "68k ILLEGAL INSTRUCTION", and others for privilege violations and for line A and line F codes `[RE]`.

## Controlling the Emulation

- **One program without JIT**: add it with `Prefs/Compatibility`. The program edits `DEVS:applications.dos`, where a file is identified by `FILEXSUM` and `FILESIZE`, not by name. Each library and plug-in of the program is a separate file and needs its own entry.
- **Stop or question a known bad program**: the same file has `RUNOPTION` with 0 = run, 1 = stop, 2 = deny with a message, 3 = ask.
- **No JIT at all**: put a semicolon before the `petunia.library.kmod` line in `Kickstart/Kicklayout` and reboot. It saves about 1 MB for the module plus the tables and translated code `[RE]`.
- **See what runs**: `IDebug->IsIn68kEmulator()` checks a suspended or crashed task (V53.59+). The crash log prints `d0` to `d7` and `a0` to `a7` below the PowerPC registers, zero for a native task `[Live]`.

## When to Use, When Not

| Situation | Advice |
|---|---|
| Old tool that works | use it, no action needed |
| Old tool that crashes | first add it to the Compatibility list, then look for a native version |
| Game that needs the chipset | UAE |
| New program or library | native; do not build 68k code for AmigaOS 4 |
| New library that 68k programs should use | `CLT_Vector68K` with EmuTrap records, only for an existing user base |
| Plug-in host that must load old plug-ins | `EmulateTags()`, with `IsNative()` before each call |

## Pitfalls

### 1. "Just a Function Pointer"

**Wrong**:

```c fragment
uint32 result = ((uint32 (*)(struct Hook *, APTR, APTR))hook->h_Entry)(hook, object, message);
```

**Why**: if the hook came from a 68k program, the PowerPC executes 68k opcodes. The bits form other, valid or invalid, instructions, and the crash is far from the cause.

**Right**: `IUtility->CallHookPkt(hook, object, message)`.

### 2. "Self-Made Code Without a Cache Clear"

**Wrong**: a 68k program, or a native one for the emulator, changes code in memory and runs it again.

**Why**: this failed already on a 68040. With a JIT there is one more copy, the translated code, that can be stale `[Inferred]`. A short test did not show the fault: changed code in allocated memory ran correctly through `EmulateTags()` without a cache clear `[Live]`. That proves nothing for code that Petunia has translated, or for hardware with real caches.

**Right**: call `CacheClearE()` or `CacheClearU()` after every change.

### 3. "The Registers I Did Not Set"

**Wrong**:

```c fragment
IExec->EmulateTags(library_base, ET_Offset, -30, ET_RegisterD1, name, TAG_DONE);
```

**Why**: a 68k library function expects its base in `a6`. A register without a tag is undefined, so `a6` is not the base.

**Right**: add `ET_RegisterA6, library_base`. If the caller may be 68k code itself, add `ET_SaveParamRegs, TRUE`.

### 4. "Only the Main Program Is on the List"

**Wrong**: add `UnArc` to the Compatibility list and expect that no JIT is used.

**Why**: its work is done in `xadmaster.library` and the files in `LIBS:xad/`. These are separate executables with separate checksums.

**Right**: add every part, as `emulators.readme` explains for exactly this program.

## What 3.x Programmers Get Wrong

- **"My 68k build is good enough."** It runs, but it sees the old API only. Interfaces, 64-bit file functions, and functions marked "not callable by legacy 68K applications" are missing.
- **"The JIT makes it as fast as native."** The document calls that possible in theory. No speed was measured for this article, and an emulated X5000 would give misleading numbers.
- **"petunia.library not found means a broken system."** The debug kernel prints this for each task that starts before the module is initialized. It is harmless (x5000-emu, `docs/os4-boot-chain.md`) `[Live]`.

## What Is Not Known

- The rules by which `EmulateTags()` chooses between interpreter and Petunia for a small piece of code are not documented.
- The test above cannot tell which of the two emulators ran the code, so the effect of `ET_NoJIT` is not proven.
- How long translated code is kept, and what happens when its memory is full, is not described anywhere we found.

## References

- `Documentation/emulators.readme` and `Devs/applications.dos` of the 4.1 FE system disk
- SDK 54.25: `exec/emulation.h`, `exec/libraries.h`, `exec.doc` (`Emulate`, `IsNative`, `CreateLibrary`, `IsIn68kEmulator`), `dos.doc` (`CreateNewProc`, `GetSegListInfo`)
- [Extensive 68K Emulation Capabilities](https://amigaos.net/content/127/extensive-68k-emulation-capabilities), amigaos.net
- Disassembly of elf.library 53.27, strings of the kernel 53.89

## See Also

- [ELF Executables](elf_executables.md)
- [PowerPC ABI](ppc_abi.md)
- [Writing a Library](writing_a_library.md)
- [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)
- [Boot Overview](../02_boot/boot_overview.md)
