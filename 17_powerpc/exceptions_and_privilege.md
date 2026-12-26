[← Home](../README.md) · [PowerPC](README.md)

# Exceptions and Privilege — MSR, Vectors, the Path Through the HAL

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; what is said about single kernels holds for exec 54.57 unless another version is named

## Overview

An *exception* is an event that makes the processor leave the running program and jump to a fixed place in the kernel: a load from an address that does not exist, an unknown instruction, a signal from a device, the tick of a timer. *Privilege* is the right to execute instructions that control the machine, for example to switch interrupts off or to change address translation. Programs run in **user mode** without this right, the kernel in **supervisor mode** with it, and an exception is the only way from the first to the second.

An ordinary program never handles this itself. You need this page when you write a debugger, a crash tool or a driver, or when you want to know what the numbers in a crash report mean. The calls that a program uses are in [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md); why exec has two modes at all is in [ExecSG Overview](../03_exec/execsg_overview.md#privilege-where-exec-runs).

A crash report of an X5000 says trap type `0x300`, "data access", and so does the report of an AmigaOne with a 7447A. Behind the same number stand two different processors. On the 7447A it is the address where the processor put the program counter. On the e5500 of the X5000 no such address exists in the architecture: the manual leaves every vector to the software. The kernel chose the old numbers itself, and copied its code to the old places.[^oldnumbers]

This is typical. "PowerPC" covers three different designs for privilege and exceptions, and OS 4 runs on all of them. The hardware layer of the kernel (HAL, hardware abstraction layer) hides the difference. Each board has its own kernel file with its own vector code, and above it exec sees one `struct ExceptionContext` and one table of traps.

A note on words. PowerPC manuals call the *event* an exception and the *jump* an interrupt, so a page fault "takes a data storage interrupt". Here both are exceptions, and "interrupt" is kept for devices and timers. Bit masks are C constants with bit 0 as the least significant bit, as in `1<<n`; the manuals count from the other end.

---

## Basic Use

To read a privileged register, put the instruction into a short function and let exec call it in supervisor mode:

```c fragment
static uint32 read_msr(struct ExecIFace *exec)
{
    uint32 msr;

    __asm__ volatile ("mfmsr %0" : "=r" (msr));     /* privileged */
    return msr;
}

/* in the program: */
msr = IExec->Supervisor(read_msr);
```

It is an excerpt of the [complete example](#complete-example-look-at-the-mode-and-the-vectors) below.

### Which Way for Which Purpose

| Need | Use | Not |
|---|---|---|
| Read one privileged register | `Supervisor()` with a short function | `SuperState()` around half the program |
| Several supervisor-only calls, for example on `IMMU` | `SuperState()`, calls, `UserState()` | one switch per call |
| Stop interrupts for some instructions | `Disable()` | `mtmsr` by hand: exec's own counter does not know about it |
| Learn which CPU it is | `GetCPUInfoTags()`, works in user mode | reading PVR in supervisor mode |
| Test whether an address is readable | `IMMU->GetMemoryAttrs()` | a trap handler that skips instructions |
| Test whether an instruction exists | `GetCPUInfoTags()`, then a table of families | executing it: the handler is broken on the X5000 in 54.30 and 54.57 |
| Time base | `mftb`, allowed in user mode | supervisor mode |

### Trap Types in a Crash Report

These numbers mean the same on all machines. How to go on from there to the faulty line is described in [Crash Logs](../13_diagnostics/crash_logs.md); the complete list for each kernel is [below](#what-the-kernels-install).

| Trap type | Exception | Usual cause in a program |
|---|---|---|
| `0x200` | machine check | an error on the bus or in a memory, not an ordinary bad pointer |
| `0x300` | data access | bad pointer in a load or store |
| `0x400` | instruction access | jump through a bad pointer, or into memory [without the execute right](mmu.md#1-the-heap-jump-executing-from-memf_shared) |
| `0x600` | alignment | a `float` loaded from an odd address, or `lwarx` on a misaligned word: [Alignment](powerpc_for_os4.md#alignment). Other misaligned accesses never reach a report, see [What the Kernel Handles Without a Report](#what-the-kernel-handles-without-a-report) |
| `0x700` | program | illegal or privileged instruction, `trap`, see [The Program Exception](#the-program-exception) |

---

## The Machine State Register

The machine state register (MSR) is the mode of the processor. Everything that an exception must change and restore is in it.[^msr]

| Mask | Name | Meaning when 1 | Cores |
|---|---|---|---|
| `0x00004000` | PR | user mode ("problem state") | all |
| `0x00008000` | EE | external interrupts and the decrementer may interrupt | all |
| `0x00002000` | FP | floating-point instructions allowed | all with an FPU |
| `0x02000000` | VEC | AltiVec instructions allowed | 74xx, PA6T |
| `0x00001000` | ME | machine check allowed | all |
| `0x00000002` | RI | the last exception saved its state; the next one is recoverable | 60x, 7xx, 74xx, PA6T; on the e5500 a mark for the machine check handler, which only a machine check clears |
| `0x00000020`, `0x00000010` | IR, DR | address translation on, for instructions and data | 60x, 7xx, 74xx, PA6T |
| the same two bits | IS, DS | **which** of two address spaces is used; translation is always on | 440EP, 460EX, e500v2, e5500 |
| `0x00020000` | CE | critical interrupts allowed | 440EP, 460EX, e500v2, e5500 |
| `0x00000200` | DE | debug exceptions allowed | 440EP, 460EX, e500v2, e5500 |
| `0x00000800`, `0x00000100` | FE0, FE1 | together not 0: an [enabled floating-point exception](floating_point_and_vectors.md#exceptions-do-not-interrupt-a-program) interrupts the program | all with an FPU |
| `0x00000040` | IP | vectors at `0xFFF00000` instead of 0 | 60x, 7xx, 74xx |
| `0x10000000` | GS | guest state, for a system that runs under a hypervisor | e5500; 0 in every value we saw: OS 4 runs in the highest of the three levels, the hypervisor state |
| `0x80000000` | CM | 64-bit computation mode | e5500; 0 in every value we saw, the kernel runs the core as a 32-bit machine |

Look at the pair at `0x30`. The same bits, set in the same way by the kernels of both families, have different meanings. On a 7447A clearing DR gives access to physical memory. On an e5500 it selects the other half of the TLB (translation lookaside buffer) entries, and there is no way to switch translation off.

`mfmsr` is privileged, so a program that wants to see its own mode reads the register in a function called by `Supervisor()`, as the example at the end does. On an X5000 the value is `0x0002B030`: supervisor, interrupts **on**, floating point on. `SuperState()` and `Supervisor()` do not disable interrupts or task switches.

The other machines start their tasks with other bits:[^modes]

| Machine, exec | Supervisor, FPU used | New task, user mode | After its first floating-point instruction |
|---|---|---|---|
| X5000, 54.30 | `0x0002B030` | `0x0002D030` | `0x0002F030` |
| Pegasos II, 54.30 | `0x0200B030` (VEC on) | `0x0000D030` | `0x0000F030` |
| Sam460ex, 54.30 | `0x0002B030` | `0x0000D030` | `0x0000F030` |
| Classic with 604e, 53.70 | `0x0000B070` | `0x0000F070` | `0x0000F070` |

Everywhere but on Classic, the FPU bit appears with the first floating-point instruction, which is explained [below](#fpu-and-altivec-off-until-used). On the Classic system the FPU is on from the start, and bit `0x40` (IP) is set, which selects the high vectors.

<img src="assets/msr_bits_by_mode.svg" width="1000" alt="The 32 bits of the machine state register with the named bits VEC, CE, EE, PR, FP, ME, IP, IR or IS, DR or DS and RI, and below them five values with their set bits: supervisor mode, a new task and a task after its first floating-point instruction on the X5000, supervisor mode on the Pegasos II, a new task on Classic">

*Compare the second and third row: one bit, FP, is the whole difference between a task that has used the FPU and one that has not. The first row lacks PR, which is all that supervisor mode means. The bit numbers follow from the masks of the table above: `0x00004000` is bit 17 when bit 0 is the most significant. The manual of the 64-bit e5500 counts the same 32 bits from 32 to 63, so there it is bit 49.*

---

## The Path of an Exception

The HAL installs a short piece of code, a *stub*, at the address of each exception. The registers SRR0 and SRR1 (*save and restore*) keep what the processor needs to come back. On the X5000 a register named IVOR2 holds the address for data faults; the [next section](#three-exception-designs-in-seven-kernels) compares the machines.

A user program on the X5000 loads from an unmapped address:[^path]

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
3. **MSR for the kernel.** It sets FP, ME, IS and DS and clears EE and CE. IS and DS bring the processor back to address space 1, where the kernel is mapped; the hardware had switched to space 0 in step 1.
4. **Stack.** SPRG0 points to the exception stack. The stub takes the pointer and stores it back lowered by 4096 bytes. A second exception inside the handler thus gets its own 4 KB. In the other six kernels the step is 8192 bytes.
5. **Context.** 992 bytes are reserved; `struct ExceptionContext` begins 16 bytes above the stack pointer. After SRR0 and SRR1 are in memory the stub sets RI: from here on the state could be recovered. It then saves the general registers, CR, XER, CTR, LR, and the FPU registers **only if FP was set** in SRR1.
6. **Reason.** ESR goes to `dsisr`, DEAR to `dar`, the vector offset to `Traptype`. The field names are those of the older design; the *bits* in `dsisr` are those of the ESR on this machine.
7. **Dispatch.** A table with 12 bytes per entry gives a data pointer and a function. Default is a handler that asks the debugger hook of the task, then the task's own trap handler from `SetTaskTrap()`, and at last reports the crash.
8. **Return.** Everything is loaded back from the context, SPRG0 gets its old value, `rfi`. A handler that changed `Context->ip` or `Context->gpr[]` has changed the program.

Step 6 is the one that breaks portable handlers. The mask for "it was a store" is `0x00800000` in the ESR of the e5500, while DSISR on the older design has its own layout, so code that decodes `Context->dsisr` works on one family only. `Context->dar` and `Context->ip` are portable.

Interrupts from devices take the same way through steps 1 to 5 and end in the MPIC code: [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md#from-the-line-to-the-handler). The context may be incomplete there: it can lack r14 to r31, the registers that a C function must preserve anyway. The exit code tests the flag `ECF_FULL_GPRS` of the context before it loads them, so a stub is free to save only the registers that a C function may destroy and to leave the flag clear; the header `exec/interrupts.h` calls r14 to r31 invalid in that case. Which stub of which kernel does so was not determined: the test was read in 54.57, and the servers that we ran on 53.89 always saw the full set. On the way out of an external interrupt the kernel also runs soft interrupts and, if neither `Forbid()` nor `Disable()` is active, the scheduler.

### Which Address Space at Which Step

Book E cannot switch translation off, so the stub itself needs valid translations from its first instruction. They come from TLB1, the table of fixed mappings that the kernel writes at start and that is described in [TLB1: What Is Mapped for Good](mmu.md#tlb1-what-is-mapped-for-good):[^spaces]

| Step | IS, DS | Code runs at | Mapped by |
|---|---|---|---|
| 1, 2: entry, registers parked | 0, 0 | the vector in low memory, then the kernel code at 0x018xxxxx | the 1:1 entry for the first GiB in space 0 |
| first store to the exception stack, in 53.89 and 54.30 | 0, 0 | kernel code | the same entry; the stack lies in the Kickstart data at 0x02xxxxxx |
| 3 and later: SRR0 and SRR1 saved, context filled, C code | 1, 1 | kernel code | the entries of space 1 for the Kickstart code and data |
| TLB miss handler, all of it | 0, 0 | kernel code | the 1:1 entry; it touches only the page table and saves its registers in SPRGs |

Every address that the stub touches before SRR0 and SRR1 are in memory is thus covered by a protected TLB1 entry in the space that is active at that moment. A TLB miss, which would overwrite the same two registers, cannot happen in this window as long as SPRG0 points into the Kickstart data. In 53.89 and 54.30 the miss handler also uses SPRG1 and SPRG2, the registers in which these stubs park LR and r1, so the kernel depends on this. It is our conclusion from the code and from the TLB1 that crash reports print; nobody provoked a miss there to see what happens.

The addresses in the footnotes of this page are **link addresses**. The code of an X5000 kernel is linked at 0x01000080 and loaded at 0x01800000, so a breakpoint belongs at the link address plus 0x007FFF80. This was checked in the files of 53.89 and 54.30, stock and debug; the log of 54.57 shows the same load address. [Relocation](../02_boot/kicklayout_and_loader.md#relocation) has the distances of the other sections.

---

## Three Exception Designs in Seven Kernels

The designs differ in where the processor jumps, where it saves the return address, and whether address translation is still on when the handler begins:[^designs]

| | Classic design: 603e, 604e, 750, 74xx | 64-bit server design: PA6T | Book E: 440EP, 460EX, e5500 |
|---|---|---|---|
| Vector address | fixed offsets, `0x00000000` or `0xFFF00000` as base | fixed offsets | base in IVPR plus one offset register (IVOR) per type |
| Save registers | one pair, SRR0 and SRR1 | the same pair, 64 bits wide | one pair **per level** |
| Return | `rfi` | `rfid` | `rfi`, `rfci`; on the 460EX and e5500 also `rfmci`, on the e5500 also `rfdi` |
| Reason of a program exception | bits in SRR1 | bits in SRR1 | ESR, the exception syndrome register |
| Bad address, reason of a data fault | DAR, DSISR | DAR, DSISR | DEAR, ESR |
| MMU state after the jump | translation off | translation off | translation on, [address space 0](#which-address-space-at-which-step) |
| TLB miss | hardware walks a hash table (603e: software) | hardware, plus segment faults | always software |

### What the Kernels Install

At start `HAL_SetupMachineEvents()` copies small pieces of code, the *stubs*, to low memory. The list is a table with start, end, destination and name of each stub, and it gives the destinations below. The stubs for the decrementer and the TLB misses of the Sam boards are copied apart from it.[^stubs]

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

The offsets from `0x100` to `0xC00` are the same on all boards, although the Book E cores of the Sam boards and the X5000 would accept any address. Two kernels do something unusual with low memory. The Classic kernel uses the high vectors, `0xFFF00700` instead of `0x00000700`; low memory on such a machine is chip memory, which, we suppose, was to be left to the custom chips and the 68k side. The X1000 kernel fills unused low memory with the `trap` instruction (`0x7FE00008`), so that a jump into it is caught.

### The Vectors of the X5000

The e5500 has one 16-byte aligned offset register per exception type, and the registers contain nothing useful after reset. The base, IVPR, is 0, and the kernel sets the offsets as follows. Who makes the base 0 depends on the kernel: 54.30 writes it, 53.89 contains no write to IVPR and relies on the value it finds, and 54.57 was not examined for it ([Registers Written Once at Start](kernel_register_use.md#registers-written-once-at-start)).[^ivors]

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

IVOR9 (auxiliary processor unavailable) is never written; the e5500 has the register but no exception that uses it. Without guest state, only the instruction `ehpriv` leads to IVOR41. And IVOR11 and IVOR12 share one address although the hardware saves them in different registers. The columns "saved in" and "return" are the rule of the hardware. Whether the kernel follows it is a different question, answered [below](#critical-debug-and-machine-check-levels).

`Context->Traptype` contains this offset. A tool that prints crash reports therefore needs one table of names, not one per board. Only the numbers from `0x1000` up mean different things on different machines.

---

## The Program Exception

One vector, `0x700`, covers four different reasons. The kernel must sort them before it can choose a trap number:[^reasons]

```mermaid
flowchart TD
    E["Exception at vector 0x700"] --> D{"SRR0 = address of the<br/>mode-switch routine?"}
    D -->|"yes"| SW["Change the mode in SRR1 and return:<br/>SuperState(), UserState(), Supervisor()"]
    D -->|"no"| Q{"An instruction that<br/>the kernel emulates?"}
    Q -->|"yes"| EM["Emulate or skip it,<br/>the program continues"]
    Q -->|"no"| R{"Reason: bits in SRR1,<br/>on Book E in the ESR"}
    R -->|"illegal instruction"| T1["TRAPNUM_ILLEGAL_INSTRUCTION"]
    R -->|"privileged instruction"| T2["TRAPNUM_PRIVILEGE_VIOLATION"]
    R -->|"enabled floating-point<br/>exception"| T3["TRAPNUM_FPU;<br/>Sam kernels: TRAPNUM_TRAP"]
    R -->|"tw, twi"| T4["TRAPNUM_TRAP"]
    T1 --> H["Debugger hook of the task,<br/>then its trap handler,<br/>then the crash report"]
    T2 --> H
    T3 --> H
    T4 --> H
```

*The first two questions are answered without any report; they are described under [Instructions That the Kernel Emulates](#instructions-that-the-kernel-emulates) and [How a Program Enters Supervisor Mode](#how-a-program-enters-supervisor-mode). The table gives the bits behind the third.*

| Reason | Older design: SRR1 | Book E: ESR | Trap number |
|---|---|---|---|
| Illegal instruction | `0x00080000` | `0x08000000` (PIL) | `TRAPNUM_ILLEGAL_INSTRUCTION` |
| Privileged instruction in user mode | `0x00040000` | `0x04000000` (PPR) | `TRAPNUM_PRIVILEGE_VIOLATION` |
| Enabled floating-point exception | `0x00100000` | `0x01000000` (FP) | `TRAPNUM_FPU`; the Sam kernels have no case for it and report `TRAPNUM_TRAP` |
| `tw`, `twi` | the rest | the rest; the processor sets `0x02000000` (PTR) | `TRAPNUM_TRAP` |

A task can install a handler for these classes with `SetTaskTrap()`, except **on the X5000**, where it does not work in 54.30 and 54.57: see [K8 and K9](../13_diagnostics/known_defects.md#k8-program-exceptions-jump-to-address-0). On other machines it does. "Works" in this table means that the handler ran, moved `ip` behind the instruction and returned 1, and the task went on:[^works]

| Machine, exec | `tw` | Illegal | Privileged | Enabled division by zero |
|---|---|---|---|---|
| Pegasos II, 54.30 | works | works | works | `TRAPNUM_FPU` |
| Sam460ex, 54.30 | works | works | works | arrives as **`TRAPNUM_TRAP`**; `SetTaskTrap(TRAPNUM_FPU, ...)` is refused |
| Classic, 53.70 | works | works | works | `TRAPNUM_FPU` |

The Sam460ex mixes up division by zero with `tw`, but a handler for `TRAPNUM_TRAP` can separate the two reasons: there the field `dsisr` holds the ESR, 0x01000000 in this case. Do not look into `dsisr` on the Pegasos II and the Classic system. It still held the value of an older data fault; for a program exception the reason is in the upper half of `msr`.

Before anything is reported, some cases are dealt with silently. They explain why code works that, by the manual, should not.

### Instructions That the Kernel Emulates

| Instruction | Where | What happens |
|---|---|---|
| `lswi`, `lswx`, `stswi`, `stswx` (string loads and stores) | X5000 kernel | emulated in software; Freescale cores of this line do not have them |
| an instruction with primary opcode 31 and extended opcode 598, the encoding of `sync`, that the core reports as illegal | X5000 kernel, 54.30 and 54.57 | skipped, `ip` + 4 |
| `lwz` or `lwzx` from address 4, on a data fault | X5000, and the same function in the AmigaOne kernel | the target register gets the pointer to ExecBase |

The second row needs a word. The handler does not compare a whole instruction: it masks the word down to the two opcode fields, so `sync` with any value in its other fields passes, for example the forms `lwsync` and `ptesync` of newer architecture versions, which differ from `sync` in one field. By its manual the e5500 executes `sync` and `lwsync`; it does not describe `ptesync`, and promises no illegal instruction exception for an invalid form, only an undefined result. Which word the case was made for, and which module contains one, was not looked for; under the emulator all forms execute and the path was never taken.

The last line keeps an old habit alive. On a 68k Amiga the longword at address 4 is the pointer to ExecBase. On OS 4 page 0 is not mapped, so the read faults, and the first thing the data fault handler does is to look at the failing instruction. If the address is 4 and the instruction is `lwz` or `lwzx`, it supplies the value and goes on. A native program that reads `*(struct ExecBase **)4` thus gets the right answer on every machine we tried, but through a complete exception. `lwzu`, a load of a half word, or an access through a floating-point register is not covered.[^emulated]

String instructions deserve a warning. A single `lswi` becomes an exception, a context of almost 1 KB, a decoder and a loop. Code compiled for the older cores with string instructions runs on the X5000, only slowly, and nothing tells you. The compiler option decides about it; see [Instruction Set](instruction_set.md#optional-instructions).

### FPU and AltiVec: Off Until Used

A new task starts without the FPU on all machines but Classic. The first floating-point instruction raises the exception at `0x800`. Its stub is six instructions long and has no C code behind it:

```asm
mtsprg  2,r5
mfsrr1  r5
ori     r5,r5,0x2000    ; FP bit of the interrupted program
mtsrr1  r5
mfsprg  r5,2
rfi                     ; repeat the instruction, now with FPU
```

From then on the task keeps the bit, also over task switches, and each of its exceptions saves 32 more registers. A task that never touches the FPU never pays for it. The AmigaOne and X1000 kernels do the same at `0xF20` with the VEC bit and load the vector status register.[^lazy]

---

## What the Kernel Handles Without a Report

Several vectors have cases that end without a crash report and without a call of the task's trap handler. This table gathers them; "read" names the kernels in whose code the case was found:[^silent]

| Vector | Case | Read in | Result |
|---|---|---|---|
| `0x300` | `lwz` or `lwzx` from address 4 | X5000 54.57, AmigaOne 54.57; run on four emulated machines | the pointer to ExecBase, see [above](#instructions-that-the-kernel-emulates) |
| `0x300`, `0x400` | the page belongs to a memory area with a fault handler | all | the pager supplies the page and the access is repeated: [Virtual Memory](../03_exec/virtual_memory_pager.md) |
| `0x600` | misaligned `lfd`, `stfd` and their update and indexed forms | X5000 53.89 | completed in software |
| `0x600` | `dcbz` that the core refuses, for example on memory that is not cached | X5000 53.89 | 32 bytes are cleared, whatever the line size |
| `0x700` | `mfmsr` at the address of the mode switch routine | all seven kernels of 54.57 | [the mode changes](#superstate-and-supervisor-a-privileged-instruction-as-a-call) |
| `0x700` | `lswi`, `lswx`, `stswi`, `stswx` | X5000 53.89, 54.30, 54.57 | emulated |
| `0x700` | illegal instruction with the opcodes of `sync` | X5000 54.30, 54.57; not in 53.89 | skipped |
| `0x800` | first floating-point instruction of a task | all but Classic | FP is set and the instruction repeated, see [below](#fpu-and-altivec-off-until-used) |
| `0xF20` | first AltiVec instruction of a task | AmigaOne, X1000 | VEC is set and the instruction repeated |
| `0x1100`, `0x1800` | TLB miss with a valid entry in the page table | X5000 | the entry is loaded: [MMU](mmu.md#the-page-table-and-the-miss-handler) |

Everything else on these vectors goes to the debugger hook, the trap handler of the task and the crash report. For the alignment vector that includes misaligned `lfs` and `stfs`, `lmw`, `stmw`, `lwarx` and `stwcx.`; the full table is in [Alignment](powerpc_for_os4.md#alignment). The alignment handler was read in 53.89 only. The files of 54.30 contain the same message text for an emulated access, but its handler and that of 54.57 were not compared, and neither were the alignment handlers of the other boards.

---

## How a Program Enters Supervisor Mode

User mode cannot set PR to 0; only an exception can. OS 4 uses two of them: the program exception and the system call.

### `SuperState()` and `Supervisor()`: a Privileged Instruction as a Call

`SuperState()`, `UserState()` and `Supervisor()` all go through one tiny kernel routine. It takes a mask of bits to set in r3 and a mask of bits to clear in r4:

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

In supervisor mode this runs as written. In user mode the *first* instruction raises a program exception, and that is intended. The stub at `0x700` compares SRR0 with the address of this routine before it looks at anything else. If they are equal, it applies the two masks to SRR1, puts the old MSR into r3, sets SRR0 to the final `blr` of the routine and executes `rfi`. The program continues in supervisor mode on the same stack. Any other address takes the normal path, for example as a real privilege violation.[^door]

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

`SuperState()` calls the routine with "clear `0x4000`", `UserState()` with "set `0x4000`". All seven kernels work this way.

So a switch costs one exception, not a function call: do not switch per element of a loop, switch once around it. No permission is checked, which means that user mode protects against accidents, not against programs. And because the MSR is part of a task's context, the mode belongs to the task, while interrupts and other tasks go on.

### The System Call Instruction

`sc` is not the programming interface that it is on other systems. The handler takes a **function address** from r3 and calls it in supervisor mode with the context as argument. exec uses it in a few places of its own, for example to switch tasks: [What a Task Switch Saves and Restores](../03_exec/tasks_and_scheduling.md#what-a-task-switch-saves-and-restores) follows that path from `Wait()` to the next task. There are no call numbers and no table. A library function such as `IExec->AllocVecTags()` is an ordinary call in user mode.

---

## Critical, Debug and Machine Check Levels

One pair of save registers has a weak point. Between the jump and the moment when SRR0 is in memory, a second exception would overwrite it, and the first return address would be lost. The older design has one answer: interrupts off, and a flag (RI) that tells the machine check handler whether it hit that window. Book E adds levels with registers of their own:

<img src="assets/save_register_pairs.svg" width="1000" alt="Upper lane: with one pair a second exception before SRR0 is saved overwrites the return address of the program, and the first handler returns into itself. Lower lane: in Book E standard, critical, debug and machine check level nest, each with its own register pair and return instruction">

*Above, a second exception arrives too early, and the first handler returns into itself. Below, each level of the e5500 brings its own pair of registers. Not to scale.*[^levels]

| Level | Enabled by | Registers | Can interrupt | Sources on the e5500 |
|---|---|---|---|---|
| Standard | EE, for the asynchronous ones | SRR0/1 | programs | page faults, traps, devices, decrementer |
| Critical | CE | CSRR0/1 | standard | critical input, watchdog, critical doorbell |
| Debug | DE | DSRR0/1 | critical | breakpoints, single step |
| Machine check | ME; NMI and error reports cannot be masked | MCSRR0/1 | everything | bus errors, parity, NMI |

A level is worth something only if the handler uses the right pair, and the kernels do not do it everywhere. Three cases stand out in the debug kernels. We have only read the code and not seen it fail. Normal programs are not affected, but the author of a debugger or a machine check handler is.[^wrongpair]

**Single step and breakpoints on the X5000, 54.30.** The stub reads SRR0 and SRR1, although the e5500 saves a debug exception in DSRR0 and DSRR1. The kernel contains no `rfdi` at all, so a hardware breakpoint should return to an old address. 54.57 reads the right registers (SPR 574 and 575) and ends with `rfdi`.

**Critical and machine check on the X5000, 54.57.** `ip` and `msr` of the context come from the right pair. But the test "was the FPU in use" looks at SRR1, the register of the *standard* level, which then holds the MSR of whichever standard exception came last. If that one had FP clear, the FPU registers of the interrupted program are not saved, and the handler may destroy them.

**Machine check on the Sam460, 54.57.** The stub at `0x200` reads SRR0 and SRR1, writes them back at the end and then executes `rfci`, which returns through CSRR0 and CSRR1. Entry and exit do not agree, and neither fits the processor, if Linux is right: it handles a machine check of the 460EX with MCSRR0, MCSRR1 and `rfmci`, and only that of the 440EP as a critical exception with CSRR0 and CSRR1. The manual of the core was not available. The two 440 kernels have no separate debug level either; they contain `rfci`, but neither `rfdi` nor `rfmci`.

---

## Complete Example: Look at the Mode and the Vectors

The program reads the MSR in three situations and, on an e5500 only, the vector registers. The function passed to `Supervisor()` makes no OS calls. `IExec` is opened by the C startup code.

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

On the emulated X5000 with exec 54.30 it prints:

```text
main, supervisor       0x0002b030  EE=1 PR=0 FP=1
child, before FP       0x00029030  EE=1 PR=0 FP=0
child, after FP        0x0002b030  EE=1 PR=0 FP=1
IVPR 0x00000000
IVOR0  0x0100   IVOR1  0x0200   IVOR2  0x0300   IVOR3  0x0400   IVOR4  0x0500
IVOR5  0x0600   IVOR6  0x0700   IVOR7  0x0800   IVOR8  0x0c00   IVOR10 0x0900
IVOR13 0x1100   IVOR14 0x1800   IVOR15 0x2000
```

The numbers of the special registers must be constants, because they are part of the instruction. That is why the reads are written out instead of using a loop. The CPU test is needed: on a 7447A SPR 400 does not exist, and `mfspr` in supervisor mode would raise an illegal instruction inside the kernel's most delicate state.

---

## Best Practices

1. Stay in user mode; ask with `GetCPUInfoTags()` or `GetMemoryAttrs()` before you think of an exception.
2. Use `Supervisor()` for one short function, `SuperState()` for a few calls in a row.
3. Restore the old mode only if `SuperState()` did not return NULL.
4. In supervisor mode do not wait, print or allocate.
5. Switch once around a loop, not once per element: each switch is an exception.
6. Test the CPU family before you read a special register that only one family has.
7. In a trap handler use `Context->ip` and `Context->dar`; treat `Context->dsisr` as specific to one family.

---

## Pitfalls and Antipatterns

### 1. The Bare `mfmsr`: Privileged Code in User Mode

```c fragment
uint32 msr;
__asm__ volatile ("mfmsr %0" : "=r" (msr));    /* fragment: crashes */
```

The code works in a driver test that happens to run in supervisor mode and dies in a normal program with a privilege violation. Put it into a function and call it with `Supervisor()`, as above.

### 2. The Blind Return: Ignoring What `SuperState()` Said

```c fragment
/* fragment: wrong */
APTR old = IExec->SuperState();
IMMU->GetMemoryAttrs(address, 0);
IExec->UserState(old);
```

If the caller was in supervisor mode already, `SuperState()` returns NULL. `UserState(NULL)` is ignored only from V53.73 on. Write `if (old != NULL) IExec->UserState(old);`.[^userstate]

### 3. The Long Stay: Waiting or Faulting in Supervisor Mode

```c fragment
/* fragment: wrong */
APTR old = IExec->SuperState();
attrs = IMMU->GetMemoryAttrs(address, 0);
printf("0x%08lx\n", (unsigned long)attrs);      /* DOS output, may wait */
if (old != NULL)
    IExec->UserState(old);
```

Supervisor mode has the same stack and the same task, so `Wait()` or `printf()` seem to work. But a bug there is no longer caught by page protection of the kernel's own data, and which exec calls are allowed is stated per function in the autodocs. Keep the section short and free of calls that can block. In the example, print after `UserState()`.

### 4. The Wrong Dictionary: Decoding `dsisr` or the MSR With Constants of Another Family

A handler that tests the DSISR store bit of the 74xx reads an ESR on the X5000, a different register with a different layout. Use `Context->dar` and `Context->ip`; if you need "load or store", decode the instruction at `ip`, which is the same on all machines.

### 5. The Expensive Question: a Probe by Exception Where a Query Exists

Each caught fault costs a full context save and restore. For memory rights there is `GetMemoryAttrs()`, for CPU features `GetCPUInfoTags()`.

---

## Compared with Other Systems

| Subject[^compexc] | AmigaOS 4 | AmigaOS 3.x (68k) | Linux | Where the comparison ends |
|---|---|---|---|---|
| Way into the kernel | an ordinary function call; the mode changes only where it must | the same | system call | on Linux the change of mode is also the border of security, here it is not |
| Get supervisor rights | `SuperState()`, `Supervisor()` | the same two functions | a kernel module | any task may do it |
| Catch a fault | `SetTaskTrap()`, debugger hook | `tc_TrapCode` | signal handler for `SIGSEGV`, `SIGILL` | the handler here runs in supervisor mode |
| Change a vector | not documented | write the vector table | – | |
| Page fault as a service | paging of memory areas | none | demand paging, copy on write | see [Virtual Memory](../03_exec/virtual_memory_pager.md) |

- **68k: `move.l 4.w,a6`.** In native code the same read is an emulated instruction inside an exception. Use the global `SysBase` or the pointer passed to the entry point.
- **68k: vector base register and `TRAP #n`.** There is no documented way to replace a vector. Interrupts go through `AddIntServer()`, faults through `SetTaskTrap()`.
- **68k: supervisor stack.** Since V50 a task has only one stack, in both modes. The exception stack is separate and belongs to the kernel.
- **68k: seven interrupt levels.** The four levels of Book E are not priorities of devices. All devices share one input and one level.
- **Linux: `sc` with a call number.** Linux takes the number from r0 and the first argument from r3. The handler here calls the address that it finds in r3.
- **Linux on 64-bit cores.** The kernel here runs the e5500 as a 32-bit machine and the context holds 32-bit registers; see [64-Bit Cores in a 32-Bit System](powerpc_for_os4.md#64-bit-cores-in-a-32-bit-system).

---

## FAQ

**Are interrupts off in supervisor mode?** No. `SuperState()` and `Supervisor()` change the mode only. Use `Disable()` for the other purpose.

**Can I install my own vector?** There is no documented way. Use `AddIntServer()` for devices and `SetTaskTrap()` for faults, and read first where the latter [does not work](#the-program-exception).

**Why is my string-heavy code slow on an X5000 only?** It may contain string instructions, which the kernel [emulates one exception at a time](#instructions-that-the-kernel-emulates).

---

## What Is Not Known

Whether the wrong register pairs ever do harm on real hardware has not been tested. No device raises a critical interrupt after reset: the interrupt controller of the P5020 sends every source to the ordinary input until software writes another target into its level register. Whether a kernel or driver does that was not examined; the watchdog of the core uses the critical level in any case. It is open whether the machine check handler uses the saved RI bit; in a running task RI is clear (`0x0002B030` has no `0x2`). FE Update 3 contains no kernel for the A1222 (e500v2), so its vectors were not examined.[^unknown]

---

## References

- NXP/Freescale, *e5500 Core Reference Manual*, Rev. 4: section 2.7.1 (MSR), tables 2-6 to 2-9 (IVOR, ESR, MCSR), section 3.1.1, sections 4.1 to 4.9
- NXP/Freescale, *EREF: A Programmer's Reference Manual for Freescale Power Architecture Processors*, Rev. 1: section 4.6.1 (MSR), chapter 8 (interrupts)
- NXP, *QorIQ P5020 Reference Manual*, Rev. 5: section 24.1 (interrupt controller)
- NXP/Freescale, *EREF 2.0: A Programmer's Reference Manual for Freescale Power Architecture Processors*, Rev. 0, chapter 7
- SDK 54.25: `exec/interrupts.h`, `exec/exectags.h`; autodocs `exec.doc` (`SuperState`, `UserState`, `Supervisor`, `SetTaskTrap`)
- Kernel files of FE Update 2 (exec 54.30) and FE Update 3 (exec 54.57), stock and debug; addresses are those of the X5000 debug kernel 54.57 unless stated
- x5000-emu, `docs/os4-boot-chain.md` §6.3 (IVOR set-up)
- [Linux `cpu_specs_44x.h`](https://github.com/torvalds/linux/blob/master/arch/powerpc/kernel/cpu_specs_44x.h): `machine_check_4xx` for the 440EP, `machine_check_440A` for the 460EX
- [Linux `head_44x.S`](https://github.com/torvalds/linux/blob/master/arch/powerpc/kernel/head_44x.S) and [`head_booke.h`](https://github.com/torvalds/linux/blob/master/arch/powerpc/kernel/head_booke.h): the two machine check entries and their registers

## See Also

- [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md) — servers, soft interrupts, trap handlers for programs
- [ExecSG Overview](../03_exec/execsg_overview.md) — why there are two modes and what is protected
- [Interrupts and Timers](../01_hardware/x5000/interrupts_and_timers.md) — MPIC, decrementer, time base
- [MMU](mmu.md) — what the TLB miss vectors do
- [Special Registers and Privileged Instructions of the X5000 Kernels](kernel_register_use.md) — every SPR the kernels touch, and where they wait for a bit
- [Instruction Set](instruction_set.md) — reading the disassembly quoted here
- [Known Defects](../13_diagnostics/known_defects.md) — K8 and K9, the broken program exception
- [Crash Logs](../13_diagnostics/crash_logs.md) — from a trap type to the failing line

[^oldnumbers]: Free choice of vectors: e5500 Core Reference Manual, section 4.8. Copying of the stubs: disassembly; the offsets were also read back on the emulated X5000 with exec 54.30.
[^msr]: e5500 Core Reference Manual Rev. 4, section 2.7.1, and section 6.1 for the three levels; EREF Rev. 1, section 4.6.1; for the 60x column the masks that the kernels use.
[^modes]: The example program on four emulated machines. It printed supervisor values; the user mode values are the same with PR added. On the Sam460ex the main program had CE set and the new task had not; the reason was not looked for.
[^designs]: Book E: EREF 2.0 and e5500 manual, sections 4.1, 4.8 and 4.9; `rfmci` of the 460EX: Linux `head_44x.S`. The first two columns from the kernels for these boards, exec 54.57, which use exactly these registers and return instructions.
[^stubs]: Table of stubs in the debug kernels of 54.57. The Sam460 sets its IVORs at `0x01000458` (stock), with the same offsets as the X5000 up to IVOR15. High vectors: read in the Classic kernel, and seen on a running system with 53.70, where IP is set in every task and code stands at `0xFFF00700`.
[^ivors]: Reset state: e5500 manual, section 4.8. IVPR and all offsets but the last were read back from the emulated X5000 with 54.30; IVOR41 is from the kernel code. The write to IVPR, present in 54.30 and absent in 53.89: scan of the instruction words of both kernel files, as described in the linked article. Save registers and returns: e5500 manual, sections 4.1.1 to 4.1.4 and table 4-2; IVOR41: section 4.9.19.
[^path]: Disassembly of the X5000 debug kernel 54.57, stub at `0x01008034`. Store bit in the ESR: e5500 manual, table 2-7.
[^levels]: Levels, registers and return instructions, in the picture and the table: e5500 Core Reference Manual Rev. 4, sections 4.1.1 to 4.1.4. The upper lane is a possible course that follows from the rule, not an observed one.
[^wrongpair]: Disassembly of the debug kernels. X5000 54.57, FPU test at `0x010008AC` and `0x01007324`; Sam460 54.57, `0x01006A70` and `0x01006CD4`. What would go wrong is our conclusion. Linux: `cpu_specs_44x.h`, `head_44x.S` and `head_booke.h`, see References.
[^reasons]: Disassembly, exec 54.57. The ESR masks agree with tables 4-16 and 2-7 of the e5500 manual.
[^works]: Run on the emulated machines. For the last column the handler of an earlier trap had set FE0 and FE1 in the saved MSR, and the program had set `ZE`.
[^emulated]: Disassembly, exec 54.57; the comparison for `sync` is also in the X5000 kernel 54.30 (0x01005DFC) and not in 53.89, and it tests the word masked with `0x7FE` against 1196. The AmigaOne and X1000 kernels contain no emulation of string instructions or `sync`. Missing string instructions: e5500 manual, section 3.1.1, whose list of categories lacks Move Assist, and EREF Rev. 1, description of XER. Forms of `sync`: e5500 manual, tables 3-35 and 4-16. The read from address 4 was run on the X5000, Pegasos II and Sam460ex with 54.30 and on Classic with 53.70, all emulated.
[^spaces]: Order of the instructions: stubs of the X5000 kernels 53.89 (0x01000494 and 0x010004B8) and 54.30. TLB1: crash reports of the debug kernels 54.30 and 54.57 on the emulated X5000, which also give `Current kernel stack pointer: 0x022797A0` for 54.57. Miss handler: 53.89, 0x010013F8; 54.30, 0x0100404C. That the hardware clears IS and DS: e5500 manual, tables 4-11 and 4-25.
[^silent]: Program vector: comparison of the instruction word in 53.89 (0x01003110) and 54.30 (0x01005DC4); 54.57 as described above. Alignment: handler of `kernel.debug` 53.89, see [PowerPC for AmigaOS 4](powerpc_for_os4.md#alignment). The other rows are described with their sources in the sections they link to.
[^lazy]: The stub: X5000 54.57 debug, `0x01008000`. That the bit appears and stays was observed with the example program.
[^door]: Disassembly of the X5000 debug kernel 54.57: routine at `0x010071D0`, comparison at `0x01008ABC` to `0x01008B0C`.
[^userstate]: `exec.doc/SuperState` and `exec.doc/UserState`; the single stack since V50 is also in the first one.
[^unknown]: Targets of the interrupt controller: P5020 manual, sections 24.1.5 and 24.1.6.1; the level registers are 0 after reset. Everything observed comes from emulated machines: X5000, Pegasos II, Sam460ex, Classic. The vectors of the AmigaOne, the X1000 and the Sam440 are read from their kernel files.
[^compexc]: 3.x: `exec.doc` of the [NDK 3.2](https://aminet.net/dev/misc/NDK3.2.lha), [Task Traps](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node02C6.html), [mmu.library](https://aminet.net/util/libs/MMULib.readme) for the missing support of the MMU; vectors and `TRAP`: [M68000 Family Programmer's Reference Manual](https://bitsavers.org/components/motorola/68000/68000/M68000PM_AD_Rev_1_Programmers_Reference_Manual_1992.pdf). Linux: [`syscall64-abi.rst`](https://github.com/torvalds/linux/blob/master/Documentation/arch/powerpc/syscall64-abi.rst), [init_module(2)](https://man7.org/linux/man-pages/man2/init_module.2.html), [signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html), [`mm/concepts.rst`](https://github.com/torvalds/linux/blob/master/Documentation/admin-guide/mm/concepts.rst).
