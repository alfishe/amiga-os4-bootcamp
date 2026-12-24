[← Home](../README.md) · [PowerPC](README.md)

# Exceptions and Privilege — MSR, Vectors, the Path Through the HAL

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE; kernels of FE Update 3 (exec 54.57) for all boards, 54.30 where marked; examples run with 54.30 on the emulated X5000; traps and machine states also on the emulated Pegasos II and Sam460ex (54.30) and a Classic system (53.70)

## Overview

A crash report of an X5000 says trap type `0x300`, and so does the report of an AmigaOne with a 7447A. On the 7447A the number is the address where the processor put the program counter. On the e5500 of the X5000 no such address exists in the architecture: the manual leaves every vector to the software. The kernel chose the old numbers itself, and copied its code to the old places `[RE]` `[Live]`.

That is typical. "PowerPC" covers three different designs for privilege and exceptions, and OS 4 runs on all of them. The hardware layer of the kernel (HAL, hardware abstraction layer) hides the difference: each board has its own kernel file with its own vector code, and above it exec sees one `struct ExceptionContext` and one table of traps.

This article follows an exception from the failing instruction to the handler and back. The calls that a program uses are in [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md); why exec has two modes at all is in [ExecSG Overview](../03_exec/execsg_overview.md#privilege-where-exec-runs).

Words: PowerPC manuals call the *event* an exception and the *jump* an interrupt, so a page fault "takes a data storage interrupt". This article says exception for both and keeps "interrupt" for devices and timers. Bit masks are written as C constants with bit 0 as the least significant bit, as in `1<<n`; the manuals count from the other end.

---

## The Machine State Register

The machine state register (MSR) is the mode of the processor. Everything that an exception must change and restore is in it.

| Mask | Name | Meaning when 1 | Cores |
|---|---|---|---|
| `0x00004000` | PR | user mode ("problem state") | all |
| `0x00008000` | EE | external interrupts and the decrementer may interrupt | all |
| `0x00002000` | FP | floating-point instructions allowed | all with an FPU |
| `0x02000000` | VEC | AltiVec instructions allowed | 74xx, PA6T |
| `0x00001000` | ME | machine check allowed | all |
| `0x00000002` | RI | the last exception saved its state; the next one is recoverable | 60x, 7xx, 74xx, PA6T; kept for compatibility on the e5500 |
| `0x00000020`, `0x00000010` | IR, DR | address translation on, for instructions and data | 60x, 7xx, 74xx, PA6T |
| the same two bits | IS, DS | **which** of two address spaces is used; translation is always on | 440EP, 460EX, e500v2, e5500 |
| `0x00020000` | CE | critical interrupts allowed | 440EP, 460EX, e500v2, e5500 |

`[Manual]` e5500 Core Reference Manual Rev. 4, section 2.7.1; EREF 2.0; the 60x column from the kernels, which use these masks `[RE]`.

The pair at `0x30` shows the trap in this table: the same bits, set in the same way by the kernels of both families, have different meanings. On a 7447A clearing DR gives access to physical memory. On an e5500 it selects the other half of the TLB (translation lookaside buffer) entries, and there is no way to switch translation off.

A program can look at its own mode. `mfmsr` is privileged, so the example at the end of this article reads the register in a function called by `Supervisor()`. With exec 54.30 on the emulated X5000 the value is `0x0002B030`: supervisor, interrupts **on**, floating point on `[Live]`. `SuperState()` and `Supervisor()` do not disable interrupts or task switches.

The same program on four emulated machines `[Live]`:

| Machine, exec | Supervisor, FPU used | New task, user mode | After its first floating-point instruction |
|---|---|---|---|
| X5000, 54.30 | `0x0002B030` | `0x0002D030` | `0x0002F030` |
| Pegasos II, 54.30 | `0x0200B030` (VEC on) | `0x0000D030` | `0x0000F030` |
| Sam460ex, 54.30 | `0x0002B030` | `0x0000D030` | `0x0000F030` |
| Classic with 604e, 53.70 | `0x0000B070` | `0x0000F070` | `0x0000F070` |

The user mode values are the supervisor values that the program printed, with PR added. On the Classic system the FPU is on from the start, and bit `0x40` (IP) is set: this is the bit that selects the high vectors. On the Sam460ex the main program had CE set and the new task had not; the reason was not looked for.

---

## Three Exception Designs in Seven Kernels

| | Classic design: 603e, 604e, 750, 74xx | 64-bit server design: PA6T | Book E: 440EP, 460EX, e5500 |
|---|---|---|---|
| Vector address | fixed offsets, `0x00000000` or `0xFFF00000` as base | fixed offsets | base in IVPR plus one offset register (IVOR) per type |
| Save registers | one pair, SRR0 and SRR1 | the same pair, 64 bits wide | one pair **per level** |
| Return | `rfi` | `rfid` | `rfi`, `rfci`; on the 460EX and e5500 also `rfmci`, on the e5500 also `rfdi` |
| Reason of a program exception | bits in SRR1 | bits in SRR1 | ESR, the exception syndrome register |
| Bad address, reason of a data fault | DAR, DSISR | DAR, DSISR | DEAR, ESR |
| MMU state after the jump | translation off | translation off | translation on, address space 0 |
| TLB miss | hardware walks a hash table (603e: software) | hardware, plus segment faults | always software |

Sources: EREF 2.0 and e5500 manual, sections 4.1, 4.8 and 4.9 `[Manual]`; `rfmci` of the 460EX from Linux `[Web]` [1], [2]; the first two columns from the kernels for these boards, which use exactly these registers and return instructions `[RE]`, exec 54.57.

### What the kernels install

At start `HAL_SetupMachineEvents()` copies small pieces of code, the *stubs*, to low memory. The list is a table with start, end, destination and name of each stub. These are the destinations in the debug kernels of 54.57 `[RE]`:

| Vector | Classic | AmigaOne, Pegasos II | Sam440, Sam460 | X1000 | X5000 |
|---|---|---|---|---|---|
| `0x100` | – | – | critical input | – | critical input |
| `0x200` | machine check | ✓ | ✓ | ✓ | ✓ |
| `0x300`, `0x400` | data access (DSI), instruction access (ISI) | ✓ | ✓ | ✓ | ✓ |
| `0x380`, `0x480` | – | – | – | data segment, instruction segment | – |
| `0x500` | external interrupt | ✓ | ✓ | ✓ | ✓ |
| `0x600`, `0x700`, `0x800` | alignment, program, FPU unavailable | ✓ | ✓ | ✓ | ✓ |
| `0x900` | decrementer | ✓ | ✓ | ✓ | ✓ |
| `0xC00` | system call | ✓ | ✓ | ✓ | ✓ |
| `0xD00` | trace (single step) | ✓ | – | ✓ | – |
| `0xF00` | – | performance monitor | – | performance monitor, a branch to `0x2000` | – |
| `0xF20` | – | AltiVec unavailable | – | AltiVec unavailable | – |
| `0x1000` and up | TLB misses of the 603e, `0x1300` instruction breakpoint | `0x1300`, `0x1600` AltiVec assist | TLB misses | `0x1300`, `0x1700` AltiVec assist | see below |

Three observations:

- **The Classic kernel uses the high vectors**, `0xFFF00700` instead of `0x00000700` `[RE]`; the running system has the bit IP set in every task and code at `0xFFF00700` `[Live]` (53.70). Low memory on such a machine is chip memory and belongs to the custom chips and the 68k side `[Inferred]`.
- **Two boards with Book E cores, one habit.** The Sam440 and Sam460 kernels write their IVORs like the X5000 kernel, with the same offsets up to IVOR15 (Sam460, stock, `0x01000458`) `[RE]`. The stubs for the decrementer and the TLB misses are not in this list; they are copied apart from it.
- **The X1000 kernel fills unused low memory with the `trap` instruction** (`0x7FE00008`), so that a jump into it is caught `[RE]`.

### The X5000 in detail

The e5500 has one 16-byte aligned offset register per exception type, and the registers contain nothing useful after reset (e5500 manual, section 4.8 `[Manual]`). The kernel sets the base IVPR to 0 and the offsets as follows. All lines but the last were read back from the running system `[Live]` (54.30, emulated X5000); the last one is from the kernel code `[RE]`.

| Register | Offset | Exception | Saved in | Return |
|---|---|---|---|---|
| IVOR0 | `0x100` | critical input | CSRR0/1 | `rfci` |
| IVOR1 | `0x200` | machine check, error report, NMI | MCSRR0/1 | `rfmci` |
| IVOR2, IVOR3 | `0x300`, `0x400` | data storage, instruction storage | SRR0/1 | `rfi` |
| IVOR4 | `0x500` | external input, from the MPIC | SRR0/1 | `rfi` |
| IVOR5 | `0x600` | alignment | SRR0/1 | `rfi` |
| IVOR6 | `0x700` | program: illegal, privileged, trap, floating point | SRR0/1 | `rfi` |
| IVOR7 | `0x800` | FPU unavailable | SRR0/1 | `rfi` |
| IVOR8 | `0xC00` | system call | SRR0/1 | `rfi` |
| IVOR10 | `0x900` | decrementer | SRR0/1 | `rfi` |
| IVOR11, IVOR12 | `0x1000` | fixed-interval timer; watchdog | SRR0/1; CSRR0/1 | `rfi`; `rfci` |
| IVOR13 | `0x1100` | data TLB miss | SRR0/1 | `rfi` |
| IVOR14 | `0x1800` | instruction TLB miss | SRR0/1 | `rfi` |
| IVOR15 | `0x2000` | debug | DSRR0/1 | `rfdi` |
| IVOR35 | `0x2100` | performance monitor | SRR0/1 | `rfi` |
| IVOR36, IVOR37 | `0x2200`, `0x2300` | doorbell, critical doorbell | SRR0/1, CSRR0/1 | `rfi`, `rfci` |
| IVOR41 | `0x2400` | "generic", hypervisor privilege | SRR0/1 | `rfi` |

IVOR9 (auxiliary processor unavailable) is never written, and IVOR11 and IVOR12 share one address although the hardware saves them in different registers `[RE]`. The columns "saved in" and "return" are the hardware's rule (e5500 manual, sections 4.1.1 to 4.1.4 and 4.9) `[Manual]`. What the kernel does with it is a different question, answered [below](#four-levels-and-what-the-kernel-makes-of-them).

`Context->Traptype` contains this offset. A tool that prints crash reports therefore needs one table of names, not one per board. The numbers from `0x1000` up are the exception: they mean different things on different machines.

---

## The Path of an Exception

A load from an unmapped address in a user program, on the X5000 with exec 54.57 (debug kernel, stub `0x01008034`) `[RE]`:

```mermaid
sequenceDiagram
    participant P as Program
    participant C as CPU
    participant S as Stub (HAL)
    participant H as Trap table (HAL)
    participant E as exec handler
    P->>C: lwz from a bad address
    Note over C: SRR0 = ip, SRR1 = MSR,<br/>DEAR, ESR
    C->>S: clear PR, EE, FP, then jump to IVOR2
    Note over S: take 4 KB of<br/>exception stack,<br/>fill ExceptionContext
    S->>H: entry 1 of the table: data, code
    H->>E: r3 = context, r4 = ExecBase, r5 = data
    Note over E: debugger hook,<br/>task trap handler,<br/>or crash report
    E-->>S: context, perhaps changed
    S->>C: restore registers, rfi
    C->>P: SRR1 to MSR, SRR0 to ip
```

1. **Hardware.** The CPU writes the address of the instruction to SRR0 and the MSR to SRR1. It loads an MSR in which only ME, CE, DE and RI survive: supervisor mode, no interrupts, **no floating point**. It does not touch the stack and saves no general register.
2. **Two registers free.** The stub parks r1 and r3 in SPRG8 and SPRG9, special registers without a function. 54.30, and the kernels of the other boards in 54.57, use SPRG1 to SPRG3 and one more jump.
3. **MSR for the kernel.** It sets FP, ME, IS and DS and clears EE and CE.
4. **Stack.** SPRG0 points to the exception stack. The stub takes the pointer and stores it back lowered by 4096 bytes. A second exception inside the handler thus gets its own 4 KB. In the other six kernels the step is 8192 bytes.
5. **Context.** 992 bytes are reserved; `struct ExceptionContext` begins 16 bytes above the stack pointer. After SRR0 and SRR1 are in memory the stub sets RI: from here on the state could be recovered. It then saves the general registers, CR, XER, CTR, LR, and the FPU registers **only if FP was set** in SRR1.
6. **Reason.** ESR goes to `dsisr`, DEAR to `dar`, the vector offset to `Traptype`. The field names are those of the older design; the *bits* in `dsisr` are those of the ESR on this machine.
7. **Dispatch.** A table with 12 bytes per entry gives a data pointer and a function. Default is a handler that asks the debugger hook of the task, then the task's own trap handler from `SetTaskTrap()`, and at last reports the crash.
8. **Return.** Everything is loaded back from the context, SPRG0 gets its old value, `rfi`. A handler that changed `Context->ip` or `Context->gpr[]` has changed the program.

Interrupts from devices take the same way through steps 1 to 5 with a shorter context, and end in the MPIC code: [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md#from-the-line-to-the-handler). On the way out of an external interrupt the kernel also runs soft interrupts and, if neither `Forbid()` nor `Disable()` is active, the scheduler.

Step 6 has a practical consequence. A handler that decodes `Context->dsisr` works on one family only. The mask for "it was a store" is an example: ST is `0x00800000` in the ESR of the e5500 (e5500 manual, table 2-7 `[Manual]`), while DSISR on the older design has its own layout. `Context->dar` and `Context->ip` are portable.

---

## Four Levels, and What the Kernel Makes of Them

One pair of save registers has a weak point. Between the jump and the moment when SRR0 is in memory, a second exception would overwrite it, and the first return address would be lost. The older design has one answer: interrupts off, and a flag (RI) that tells the machine check handler whether it hit that window. Book E adds levels with registers of their own:

<img src="assets/save_register_pairs.svg" width="1000" alt="Upper lane: with one pair a second exception before SRR0 is saved overwrites the return address of the program, and the first handler returns into itself. Lower lane: in Book E standard, critical, debug and machine check level nest, each with its own register pair and return instruction">

*Not to scale. Levels, registers and return instructions of the e5500 `[Manual]` (e5500 Core Reference Manual Rev. 4, sections 4.1.1 to 4.1.4). The upper lane is a possible course `[Inferred]`, not an observed one.*

| Level | Enabled by | Registers | Can interrupt | Sources on the e5500 |
|---|---|---|---|---|
| Standard | EE, for the asynchronous ones | SRR0/1 | programs | page faults, traps, devices, decrementer |
| Critical | CE | CSRR0/1 | standard | critical input, watchdog, critical doorbell |
| Debug | DE | DSRR0/1 | critical | breakpoints, single step |
| Machine check | ME; NMI and error reports cannot be masked | MCSRR0/1 | everything | bus errors, parity, NMI |

`[Manual]` e5500 Core Reference Manual, sections 4.1.1 to 4.1.4. The 440 has no separate debug level in the kernels examined: they contain `rfci`, but neither `rfdi` nor `rfmci` `[RE]`.

A level is worth something only if the handler uses the right pair. The kernels do not do it everywhere `[RE]`. This was read in the debug kernels and never observed as a failure:

- **Debug, 54.30.** The stub reads SRR0 and SRR1, although the e5500 saves a debug exception in DSRR0 and DSRR1. The kernel contains no `rfdi` at all. 54.57 reads the right registers (SPR 574 and 575) and ends with `rfdi`. A hardware breakpoint or single step on 54.30 would therefore return to an old address `[Inferred]`.
- **Critical and machine check, X5000, 54.57.** `ip` and `msr` of the context come from the right pair. But the test "was the FPU in use" looks at SRR1, the register of the *standard* level (`0x010008AC`, `0x01007324`). It then holds the MSR of whichever standard exception came last. If that one had FP clear, the FPU registers of the interrupted program are not saved, and the handler may destroy them `[Inferred]`.
- **Machine check, Sam460, 54.57.** The stub at `0x200` reads SRR0 and SRR1, writes them back at the end and then executes `rfci`, which returns through CSRR0 and CSRR1 (`0x01006A70`, `0x01006CD4`). Entry and exit do not agree, and neither fits the processor: Linux handles a machine check of the 460EX with MCSRR0, MCSRR1 and `rfmci`, and only that of the 440EP as a critical exception with CSRR0 and CSRR1 `[Web]` [1], [2]. The manual of the core was not available.

None of this matters for normal programs. It matters for somebody who writes a debugger or a machine check handler. The effect on real hardware was not tested.

---

## The Program Exception

One vector, `0x700`, covers four different reasons. The kernel must sort them before it can choose a trap number `[RE]`, exec 54.57:

| Reason | Older design: SRR1 | Book E: ESR | Trap number |
|---|---|---|---|
| Illegal instruction | `0x00080000` | `0x08000000` (PIL) | `TRAPNUM_ILLEGAL_INSTRUCTION` |
| Privileged instruction in user mode | `0x00040000` | `0x04000000` (PPR) | `TRAPNUM_PRIVILEGE_VIOLATION` |
| Enabled floating-point exception | `0x00100000` | `0x01000000` (FP) | `TRAPNUM_FPU`; the Sam kernels have no case for it and report `TRAPNUM_TRAP` |
| `tw`, `twi` | the rest | the rest | `TRAPNUM_TRAP` |

The ESR masks agree with table 4-16 and table 2-7 of the e5500 manual `[Manual]`. Installing a task handler for these classes does not work in 54.30 and 54.57 **on the X5000**: see [K8 and K9](../13_diagnostics/known_defects.md#k8-program-exceptions-jump-to-address-0). On other machines it does `[Live]`:

| Machine, exec | `tw` | Illegal | Privileged | Enabled division by zero |
|---|---|---|---|---|
| Pegasos II, 54.30 | works | works | works | `TRAPNUM_FPU` |
| Sam460ex, 54.30 | works | works | works | arrives as **`TRAPNUM_TRAP`**; `SetTaskTrap(TRAPNUM_FPU, ...)` is refused |
| Classic, 53.70 | works | works | works | `TRAPNUM_FPU` |

"Works" means: the handler ran, moved `ip` behind the instruction and returned 1, and the task went on. For the last column the handler of an earlier trap had set FE0 and FE1 in the saved MSR, and the program had set `ZE`. On the Sam460ex the field `dsisr` holds the ESR, 0x01000000 in this case, so a handler for `TRAPNUM_TRAP` can separate the two reasons. On the Pegasos II and the Classic system `dsisr` still held the value of an older data fault: for a program exception the reason is in the upper half of `msr`.

Before anything is reported, some cases are dealt with silently. They explain why code works that, by the manual, should not.

### Instructions That the Kernel Emulates

| Instruction | Where | What happens |
|---|---|---|
| `lswi`, `lswx`, `stswi`, `stswx` (string loads and stores) | X5000 kernel | emulated in software; Freescale cores of this line do not have them (EREF 2.0, description of XER, `[Manual]`) |
| an unknown member of the `sync` group (opcode 31, extended opcode 598) | X5000 kernel | skipped, `ip` + 4 |
| `lwz` or `lwzx` from address 4, on a data fault | X5000, and the same function in the AmigaOne kernel | the target register gets the pointer to ExecBase |

`[RE]`, exec 54.57. The AmigaOne and X1000 kernels contain no emulation in this place. The read from address 4 delivers the pointer on all four machines that were run: X5000, Pegasos II and Sam460ex with 54.30, Classic with 53.70 `[Live]`.

The last line keeps an old habit alive. On a 68k Amiga the longword at address 4 is the pointer to ExecBase. On OS 4 page 0 is not mapped. The first thing the data fault handler does is to look at the failing instruction: if the address is 4 and the instruction is `lwz` or `lwzx`, it supplies the value and goes on. A native program that reads `*(struct ExecBase **)4` thus gets the right answer `[Live]`, but through a complete exception. `lwzu`, a load of a half word, or an access through a floating-point register is not covered `[RE]`.

String instructions deserve a warning. A single `lswi` becomes an exception, a context of almost 1 KB, a decoder and a loop. Code compiled for the older cores with string instructions runs on the X5000, only slowly, and nothing tells you. The gate for it is the compiler option; see [Instruction Set](instruction_set.md#optional-instructions).

### FPU and AltiVec: Off Until Used

A new task starts without the FPU on all machines but Classic, where the unit is on from the beginning `[Live]`. The first floating-point instruction raises the exception at `0x800`. Its stub is six instructions long and has no C code behind it (X5000, 54.57 debug, `0x01008000`) `[RE]`:

```asm
mtsprg  2,r5
mfsrr1  r5
ori     r5,r5,0x2000    ; FP bit of the interrupted program
mtsrr1  r5
mfsprg  r5,2
rfi                     ; repeat the instruction, now with FPU
```

From then on the task keeps the bit, also over task switches `[Live]`, and each of its exceptions saves 32 more registers. A task that never touches the FPU never pays for it. The AmigaOne and X1000 kernels do the same at `0xF20` with the VEC bit and load the vector status register `[RE]`.

---

## How Privilege Changes Hands

User mode cannot set PR to 0; only an exception can. OS 4 uses two doors.

### The privileged instruction as a call

`SuperState()`, `UserState()` and `Supervisor()` all go through one tiny kernel routine. It takes a mask of bits to set in r3 and a mask of bits to clear in r4 `[RE]` (X5000 54.57 debug, `0x010071D0`):

```asm
mfmsr   r5              ; privileged: in user mode this traps
mr      r0,r5
or      r5,r5,r3
or      r5,r5,r4
xor     r5,r5,r4
msync
mtmsr   r5
msync
mr      r3,r0           ; old MSR
blr
```

In supervisor mode this runs as written. In user mode the *first* instruction raises a program exception. The stub at `0x700` compares SRR0 with the address of this routine before it looks at anything else. If they are equal, it applies the two masks to SRR1, puts the old MSR into r3, sets SRR0 to the final `blr` of the routine and executes `rfi` `[RE]` (same kernel, `0x01008ABC` to `0x01008B0C`). The program continues in supervisor mode on the same stack. If the address is a different one, the exception takes the normal path, for example as a real privilege violation.

```mermaid
sequenceDiagram
    participant P as Program
    participant R as Kernel routine
    participant C as CPU
    participant S as Stub at 0x700
    Note over P,R: user mode, call of SuperState()
    P->>R: set nothing, clear 0x4000
    R->>C: mfmsr
    C->>S: program exception, SRR0 = address of mfmsr
    Note over S: SRR0 = address<br/>of the routine?
    alt yes
        Note over S: masks to SRR1,<br/>old MSR to r3,<br/>SRR0 = final blr
        S->>C: rfi
        C->>R: continue at blr, PR is 0
        R-->>P: old MSR, now in supervisor mode
    else no
        Note over S: normal path,<br/>for example<br/>privilege violation
    end
```

`SuperState()` calls the routine with "clear `0x4000`", `UserState()` with "set `0x4000`". All seven kernels work this way. Consequences:

- **The cost is one exception**, not a function call. Do not switch per element of a loop; switch once around it.
- **No permission is checked.** User mode protects against accidents, not against programs.
- **The mode belongs to the task**, because MSR is part of its context. Interrupts and other tasks go on.

### The system call instruction

`sc` is not the programming interface that it is on other systems. The handler takes a **function address** from r3 and calls it in supervisor mode with the context as argument `[RE]`. exec uses it in a few places of its own, for example to switch tasks. There are no call numbers and no table. A library function such as `IExec->AllocVecTags()` is an ordinary call in user mode.

---

## Choosing a Way

| Need | Use | Not |
|---|---|---|
| Read one privileged register | `Supervisor()` with a short function | `SuperState()` around half the program |
| Several supervisor-only calls, for example on `IMMU` | `SuperState()`, calls, `UserState()` | one switch per call |
| Stop interrupts for some instructions | `Disable()` | `mtmsr` by hand: exec's own counter does not know about it |
| Learn which CPU it is | `GetCPUInfoTags()`, works in user mode | reading PVR in supervisor mode |
| Test whether an address is readable | `IMMU->GetMemoryAttrs()` | a trap handler that skips instructions |
| Test whether an instruction exists | `GetCPUInfoTags()`, then a table of families | executing it: the handler is broken on the X5000 in 54.30 and 54.57 |
| Time base | `mftb`, allowed in user mode | supervisor mode |

---

## Complete Example: Look at the Mode and the Vectors

The program reads the MSR in three situations and, on an e5500 only, the vector registers. The function passed to `Supervisor()` makes no OS calls. Run with exec 54.30 on the emulated X5000 `[Live]`. `IExec` is opened by the C startup code.

```c
#include <exec/exec.h>
#include <exec/exectags.h>
#include <proto/dos.h>
#include <proto/exec.h>

#include <stdio.h>

#define MSR_EE 0x00008000   /* external interrupts, timers */
#define MSR_PR 0x00004000   /* 1 = user mode */
#define MSR_FP 0x00002000   /* floating-point unit usable */

#define MFSPR(n) ({ uint32 v_; \
    __asm__ volatile ("mfspr %0,%1" : "=r" (v_) : "i" (n)); v_; })

static const uint16 ivor_spr[] =   /* for the printout only */
    { 400, 401, 402, 403, 404, 405, 406, 407, 408, 410, 413, 414, 415 };
static uint32 vectors[14];

/* Called by Supervisor(): short, no OS calls, nothing that can fault. */
static uint32 read_msr(struct ExecIFace *exec)
{
    uint32 msr;

    (void)exec;
    __asm__ volatile ("mfmsr %0" : "=r" (msr));
    return msr;
}

static uint32 read_vectors(struct ExecIFace *exec)
{
    (void)exec;
    vectors[0]  = MFSPR(400);   vectors[1]  = MFSPR(401);
    vectors[2]  = MFSPR(402);   vectors[3]  = MFSPR(403);
    vectors[4]  = MFSPR(404);   vectors[5]  = MFSPR(405);
    vectors[6]  = MFSPR(406);   vectors[7]  = MFSPR(407);
    vectors[8]  = MFSPR(408);   vectors[9]  = MFSPR(410);
    vectors[10] = MFSPR(413);   vectors[11] = MFSPR(414);
    vectors[12] = MFSPR(415);   vectors[13] = MFSPR(63);   /* IVPR */
    return 0;
}

struct Report
{
    struct Task    *parent;
    uint32          before, after;
    volatile double number;
};

static struct Report report;

static void child(void)
{
    report.before = IExec->Supervisor(read_msr);
    report.number = report.number * 2.0;      /* first use of the FPU */
    report.after  = IExec->Supervisor(read_msr);

    IExec->Forbid();                          /* parent waits for our end */
    IExec->Signal(report.parent, SIGF_SINGLE);
}

static void show(const char *when, uint32 msr)
{
    printf("%-22s 0x%08lx  EE=%d PR=%d FP=%d\n", when, (unsigned long)msr,
           (msr & MSR_EE) != 0, (msr & MSR_PR) != 0, (msr & MSR_FP) != 0);
}

int main(void)
{
    uint32 family = CPUFAMILY_UNKNOWN;
    uint32 i;

    IExec->GetCPUInfoTags(GCIT_Family, &family, TAG_DONE);

    show("main, supervisor", IExec->Supervisor(read_msr));

    report.parent = IExec->FindTask(NULL);
    report.number = 1.5;
    IExec->SetSignal(0, SIGF_SINGLE);
    if (IExec->CreateTaskTags("msr child", 0, child, 65536, TAG_DONE) == NULL)
        return 20;
    IExec->Wait(SIGF_SINGLE);
    show("child, before FP", report.before);
    show("child, after FP", report.after);

    if (family == CPUFAMILY_E5500)            /* these SPRs are Book E */
    {
        IExec->Supervisor(read_vectors);
        printf("IVPR 0x%08lx\n", (unsigned long)vectors[13]);
        for (i = 0; i < 13; i++)
            printf("IVOR%-2d 0x%04lx%s", ivor_spr[i] - 400,
                   (unsigned long)vectors[i], (i % 5 == 4) ? "\n" : "   ");
        printf("\n");
    }
    return 0;
}
```

```text
main, supervisor       0x0002b030  EE=1 PR=0 FP=1
child, before FP       0x00029030  EE=1 PR=0 FP=0
child, after FP        0x0002b030  EE=1 PR=0 FP=1
IVPR 0x00000000
IVOR0  0x0100   IVOR1  0x0200   IVOR2  0x0300   IVOR3  0x0400   IVOR4  0x0500
IVOR5  0x0600   IVOR6  0x0700   IVOR7  0x0800   IVOR8  0x0c00   IVOR10 0x0900
IVOR13 0x1100   IVOR14 0x1800   IVOR15 0x2000
```

The numbers of the special registers must be constants, because they are part of the instruction. That is why the reads are written out instead of using a loop. The CPU test is not decoration: on a 7447A SPR 400 does not exist, and `mfspr` in supervisor mode would raise an illegal instruction inside the kernel's most delicate state.

---

## Pitfalls

### 1. Privileged code in user mode

```c fragment
uint32 msr;
__asm__ volatile ("mfmsr %0" : "=r" (msr));    /* fragment: crashes */
```

The code works in a driver test that happens to run in supervisor mode and dies in a normal program with a privilege violation. Put it into a function and call it with `Supervisor()`, as above.

### 2. Forgetting that the old state may be "supervisor"

```c fragment
/* fragment: wrong */
APTR old = IExec->SuperState();
IMMU->GetMemoryAttrs(address, 0);
IExec->UserState(old);
```

If the caller was in supervisor mode already, `SuperState()` returns NULL `[AutoDoc]` `exec.doc/SuperState`. `UserState(NULL)` is ignored only from V53.73 on `[AutoDoc]` `exec.doc/UserState`. Write `if (old != NULL) IExec->UserState(old);`.

### 3. Waiting or faulting in supervisor mode

Supervisor mode has the same stack and the same task, so `Wait()` or `printf()` seem to work. But a bug there is no longer caught by page protection of the kernel's own data, and which exec calls are allowed is stated per function in the autodocs. Keep the section short and free of calls that can block.

### 4. Decoding `dsisr` or the MSR with constants of another family

A handler that tests the DSISR store bit of the 74xx reads an ESR on the X5000, a different register with a different layout. Use `Context->dar` and `Context->ip`; if you need "load or store", decode the instruction at `ip`, which is the same on all machines.

### 5. A probe by exception where a query exists

Each caught fault costs a full context save and restore. For memory rights there is `GetMemoryAttrs()`, for CPU features `GetCPUInfoTags()`.

---

## What a 3.x or Linux Programmer Will Get Wrong

- **68k: `move.l 4.w,a6`.** In native code the same read is an emulated instruction inside an exception. Use the global `SysBase` or the pointer passed to the entry point.
- **68k: vector base register and `TRAP #n`.** There is no documented way to replace a vector. Interrupts go through `AddIntServer()`, faults through `SetTaskTrap()`.
- **68k: supervisor stack.** There is only one stack per task in both modes since V50 `[AutoDoc]` `exec.doc/SuperState`. The exception stack is separate and belongs to the kernel.
- **68k: seven interrupt levels.** The four levels of Book E are not priorities of devices. All devices share one input and one level.
- **Linux: `sc` with a call number.** It calls an address from r3. A Linux binary's system call would jump to a small number.
- **Linux: a system call as a security border.** Any task can become supervisor.
- **Linux on 64-bit cores:** the kernel here runs the e5500 as a 32-bit machine and the context holds 32-bit registers; see [64-Bit Cores in a 32-Bit System](../01_hardware/powerpc_for_os4.md#64-bit-cores-in-a-32-bit-system).

---

## What Is Not Known

- Whether the FPU test in the critical and machine check code ever does harm on a real X5000. Nothing was triggered on purpose.
- Which device, if any, raises a critical interrupt on the X5000 in normal use.
- Whether the machine check handler uses the saved RI bit. In a running task RI is clear (`0x0002B030` has no `0x2`) `[Live]`.
- The A1222 (e500v2): FE Update 3 contains no kernel for it, so its vectors were not examined.
- All live values come from emulated machines: X5000, Pegasos II, Sam460ex, Classic. The vectors of the AmigaOne, the X1000 and the Sam440 are read from their kernel files.

---

## References

- NXP/Freescale, *e5500 Core Reference Manual*, Rev. 4: section 2.7.1 (MSR), tables 2-6 to 2-9 (IVOR, ESR, MCSR), table 3-1, sections 4.1 to 4.9
- NXP/Freescale, *EREF 2.0: A Programmer's Reference Manual for Freescale Power Architecture Processors*, Rev. 0, chapter 7
- SDK 54.25: `exec/interrupts.h`, `exec/exectags.h`; autodocs `exec.doc` (`SuperState`, `UserState`, `Supervisor`, `SetTaskTrap`)
- Kernel files of FE Update 2 (exec 54.30) and FE Update 3 (exec 54.57), stock and debug; addresses are those of the X5000 debug kernel 54.57 unless stated
- x5000-emu, `docs/os4-boot-chain.md` §6.3 (IVOR set-up)
- [1] [Linux `cpu_specs_44x.h`](https://github.com/torvalds/linux/blob/master/arch/powerpc/kernel/cpu_specs_44x.h): `machine_check_4xx` for the 440EP, `machine_check_440A` for the 460EX
- [2] [Linux `head_44x.S`](https://github.com/torvalds/linux/blob/master/arch/powerpc/kernel/head_44x.S) and [`head_booke.h`](https://github.com/torvalds/linux/blob/master/arch/powerpc/kernel/head_booke.h): the two machine check entries and their registers

## See Also

- [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md) — servers, soft interrupts, trap handlers for programs
- [ExecSG Overview](../03_exec/execsg_overview.md) — why there are two modes and what is protected
- [Interrupts and Timers](../01_hardware/interrupts_and_timers.md) — MPIC, decrementer, time base
- [MMU](mmu.md) — what the TLB miss vectors do
- [Instruction Set](instruction_set.md) — reading the disassembly quoted here
- [Known Defects](../13_diagnostics/known_defects.md) — K8 and K9, the broken program exception
- [Crash Logs](../13_diagnostics/crash_logs.md) — from a trap type to the failing line
