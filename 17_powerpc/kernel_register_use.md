[← Home](../README.md) · [PowerPC](README.md)

# Special Registers and Privileged Instructions of the X5000 Kernels — Inventory, Wait Loops, What the Firmware Must Leave

<!-- type: reference -->

> **Applies to**: X5000 kernels of exec 53.89 and 54.30, stock and debug, by a scan of the files; 54.57 and the kernels of the other boards only as far as other articles have read them

## Overview

This page lists every special-purpose register (SPR) that the X5000 kernels read or write with `mfspr` and `mtspr`, and every privileged instruction they contain, with the place and the purpose as far as the code was followed. It is meant for somebody who checks a model of the e5500 core, or a trace of a real one, against what ExecSG does: which registers must work, which may be plain storage, and where the kernel waits for a bit to change. What the registers mean is in [Exceptions and Privilege](exceptions_and_privilege.md) and [MMU](mmu.md); the devices outside the core are in [What AmigaOS 4 Expects of the Hardware](../02_boot/what_the_system_needs.md).

---

## What the Inventory Rests On

The tables come from a **static scan**: the instruction words of the four kernel files (53.89 and 54.30, each as `kernel` and `kernel.debug`) were decoded, and every `mfspr`, `mtspr` and privileged instruction was counted with its address. A scan finds what the file contains. It does not prove that an instruction is ever executed, and it can take a constant inside the code for an instruction. Where a purpose is given, the code around the address was read, or a line of the debug log shows the routine at work; "not followed" marks the rest.[^scan]

Not scanned: the kernel of 54.57 (its facts below are taken from the articles that read it, and are marked), the kernels of the other boards, the loader, and the Kickstart modules outside the kernel file. Drivers are not expected to touch SPRs, with one known exception, `performancemonitor.resource`.

Addresses are **link addresses** of the stock kernels. The code of an X5000 kernel is linked at 0x01000080 and runs at 0x01800000, so add 0x007FFF80 for the address in a running system; see [Relocation](../02_boot/kicklayout_and_loader.md#relocation). Masks are C constants with bit 0 as the least significant bit.

---

## Registers Written Once at Start

| SPR | Name | 53.89 | 54.30 | What the kernel does |
|---|---|---|---|---|
| 63 | IVPR | **not written** | written, 0 | base of the vectors. 53.89 relies on the value it finds |
| 400–408, 410–415 | IVOR0–8, IVOR10–15 | written | written | offsets 0x100 to 0x2000: [The Vectors of the X5000](exceptions_and_privilege.md#the-vectors-of-the-x5000) |
| 531, 532, 533 | IVOR35, 36, 37 | written | written | performance monitor 0x2100, doorbells 0x2200 and 0x2300 |
| 432–435 | IVOR38–41 | written | written | hypervisor vectors; IVOR41 = 0x2400 is the "generic" exception of the log |
| 440–443 | GIVOR2, 3, 4, 8 | written | written | guest vectors, same offsets as IVOR2, 3, 4, 8. Never taken: the kernel does not enter guest state |
| 340 | TCR | written, 0 | written, 0 | all timer interrupts off until the scheduler starts; later writes [below](#timer-registers-tcr-tsr-dec) |
| 624, 625, 626, 627, 944 | MAS0, MAS1, MAS2, MAS3, MAS7 | written | written | the loop that writes TLB1 from a table of four words per entry, then `tlbwe` and `tlbsync` |
| 628 | MAS4 | written, 0x100 | written, 0x100 | defaults for a miss: TLB0, 4 KiB. Directly after it the kernel sets IS and DS, which puts it into address space 1 |
| 1010, 1011 | L1CSR0, L1CSR1 | read, written | read, written | cache set-up, [below](#cache-registers-and-their-wait-loops) |
| 1017 | L2CSR0 | read, written | read, written | the same for the L2 cache |
| 287 | PVR | read twice | read twice | once the value is discarded, once it goes into the CPU description (`CPU: e5500 1.2` in the log) |
| 1023 | SVR | – | read twice | bits 18 to 16 equal to 4 select the machine type of the X5000/40; the other read goes into the CPU description |
| 1015 | MMUCFG | read | read | printed in a debug line, not used otherwise as far as followed |

IVOR9 (SPR 409) is in none of the files. The manual of the core contradicts itself about the vector registers after reset: all zeros in the register description, indeterminate in the chapter on interrupts, which tells software to initialize them.[^start]

---

## Registers of the Exception Path

These are used on every exception, which includes every device interrupt, every decrementer tick, every `SuperState()` in user mode and every task switch.

| SPR | Name | Access | Purpose |
|---|---|---|---|
| 26, 27 | SRR0, SRR1 | read, written | return address and saved MSR of the standard level; written before each `rfi` |
| 58, 59 | CSRR0, CSRR1 | read, written | the same for the critical level (three stubs), with `rfci` |
| 570, 571 | MCSRR0, MCSRR1 | read, written | machine check level, with `rfmci` |
| 572, 573 | MCSR, MCAR | read in 53.89 only | reason and address in the machine check report; 54.30 has no such read |
| 61, 62 | DEAR, ESR | read | faulting address and reason; they go into `dar` and `dsisr` of the context |
| 272 | SPRG0 | read, written | pointer to the exception stack; lowered at entry, raised at exit |
| 273, 274, 275 | SPRG1, SPRG2, SPRG3 | read, written | 53.89 and 54.30 park LR, r1 and r3 here in the first instructions of a stub |
| 604, 605 | SPRG8, SPRG9 | – | used for the same purpose by 54.57, as [The Path of an Exception](exceptions_and_privilege.md#the-path-of-an-exception) describes; in neither scanned file |
| 574, 575 | DSRR0, DSRR1 | – | debug level; only 54.57 reads them. 53.89 and 54.30 contain no `rfdi` |

The MSR is read with `mfmsr` (35 places in 53.89, 52 in 54.30) and written with `mtmsr` (32 and 48). `wrteei 0` and `wrtee` change only the EE bit; they frame the cache and TLB routines.[^path]

A task switch has no registers of its own. It goes through the system call exception, where r3 holds the address of a kernel function, and comes back through the ordinary exit of the exception path with the context of another task. The process ID register is not involved, see the next section.

---

## Registers of the MMU at Run Time

| SPR | Name | Access | Where |
|---|---|---|---|
| 61 | DEAR | read | data TLB miss handler: the address that missed |
| 26 | SRR0 | read | instruction TLB miss handler: the same role |
| 626, 627, 944 | MAS2, MAS3, MAS7 | read (MAS2), written | both miss handlers, then `tlbwe` |
| 276, 277 | SPRG4, SPRG5 | read, written | the miss handlers save r3 and r4 here |
| 278, 279 | SPRG6, SPRG7 | read, written in 53.89 | r5 and r6; 54.30 uses SPRG1 and SPRG3 for them |
| 273, 274 | SPRG1, SPRG2 | read, written | r7 (53.89) or r5 (54.30), and the condition register |
| 630 | MAS6 | written, 1 | before `tlbivax`: address space 1, process ID 0. The e5500 ignores both in the comparison |
| 624, 625 | MAS0, MAS1 | written; MAS1 read | a loop with `tlbre` that clears the valid and protection bits of TLB1 entries, used when the kernel replaces the entries of the firmware |
| 688 | TLB0CFG | read in 54.30 | a second loop of the same kind over TLB0, which nothing calls: [below](#the-unused-tlb0-loop-of-5430) |
| 339, 341, 689 | MAS5, MAS8, TLB1CFG | read in 54.30 | the crash report, which prints TLB1 and all MAS registers |

**The process ID register (SPR 48) is neither read nor written** in any of the four files. Every TLB1 entry in the dumps has `tid = 0`, and MAS6 selects process ID 0 for invalidations. A miss handler entry gets its process ID from the hardware, which copies the register. The value does not matter on this core: `tlbivax` of the e5500 compares neither the process ID nor the address space. It does compare the partition fields of MAS5, and `tlbwe` copies those of MAS8 into every new entry. The kernel writes neither register, so **both must be 0 when it starts**, the value after reset.[^mmu]

The miss handlers never leave address space 0 and never touch memory outside the page table: all their saved registers are in SPRGs. If the entry is invalid they restore the registers and branch to the absolute address 0x300 or 0x400. The details, and the TLB1 as a crash report prints it, are in [MMU](mmu.md#tlb1-what-is-mapped-for-good).

### The Unused TLB0 Loop of 54.30

Kernel 54.30 contains, directly before its data miss handler, a routine that 53.89 does not have. It reads the number of TLB0 entries from TLB0CFG and is built like the loop that drops the firmware's TLB1 entries: select an entry, `tlbre`, clear the valid and protection bits in MAS1, `tlbwe`.

```asm
; exec 54.30, stock kernel, link addresses
01004000  li     r3, 0            ; index
01004004  mfspr  r4, 688          ; TLB0CFG
01004008  andi.  r4, r4, 0x0FFF   ; number of entries
0100400C  rotlwi r5, r3, 16
01004010  mtspr  624, r5          ; MAS0: TLB0, entry r3
01004018  tlbre
01004020  mfspr  r5, 625
01004024  clrlwi r5, r5, 2        ; MAS1 without valid and protection bit
01004028  mtspr  625, r5
01004030  tlbwe
01004038  addi   r3, r3, 1
0100403C  addi   r4, r4, -1
01004040  cmpwi  r4, 0
01004044  bne    0x01004000       ; back to the first instruction
01004048  blr
```

*The `isync` instructions between the steps are left out.*

Two things can be read from the file. **Nothing leads to the routine**: no branch in the code and no relocation entry of any section of the file points at 0x01004000, and the instruction before it is the `rfi` of another routine. The debug kernel has the same code at 0x01005CC0, also without a reference. And the routine could not finish if it were called: its closing branch returns to the first instruction, which sets the index to 0 and reads the count again, so the counter reaches 0 only on a core that reports a single TLB0 entry. The e5500 reports 512.

So this is dead code with a defect in it, not a place where 54.30 can hang, as far as a static reading can tell. The kernel empties TLB0 the way 53.89 does, with `tlbivax` on address 4. A jump through a computed address would not show in this reading; none was found, and a model that sees the program counter at this address has found something that this page does not know.[^tlb0]

---

## Timer Registers: TCR, TSR, DEC

| Place (53.89, 54.30) | Register | What is written |
|---|---|---|
| 0x01000154, 0x01000150 | TCR | 0, in the first routine of the kernel |
| 0x01003688, 0x0100635C | TCR | sets `0x04000000` (decrementer interrupt), clears `0x00C00000` (fixed-interval interrupt, auto-reload) |
| 0x01007984, 0x01003538 | TCR | sets `0x04000000`; clears `0x01000000` in 53.89 and `0x00C00000` in 54.30 |
| 0x0100AFA8, 0x01003D48 | TCR | the watchdog set-up: period bits from a calculation, `0x30000000` (reset action) cleared, `0x08000000` (watchdog interrupt) set |
| 0x01003B68, 0x0100685C | DEC | `0x7FFF0000` at the start of the decrementer handler, then the value of the scheduler or of the timer hook |
| 0x01003B78, 0x01006868 | TSR | `0xC8000000`: clears the watchdog bits `0x80000000` and `0x40000000` and the decrementer status `0x08000000` |
| 0x0100AFD4, 0x01003D74 | TSR | `0x40000000` in the watchdog handler, which then loads DEC with 50 if it is 0 and the scheduler flag is set |

The debug log shows the result. `[HAL_SetupTCR] TCR = 0x04000000` appears in the log of 54.57, and the watchdog set-up ends with `tcr set up as 0xCC140000` in 53.89 and 54.30 and with `0x4C140000` in 54.57:[^timer]

| Mask | Field | 0xCC140000 | 0x4C140000 |
|---|---|---|---|
| `0xC0000000` | watchdog period, low part | 3 | 1 |
| `0x30000000` | watchdog reset action | 0: none | 0: none |
| `0x08000000` | watchdog interrupt enable | 1 | 1 |
| `0x04000000` | decrementer interrupt enable | 1 | 1 |
| `0x03000000` | fixed-interval period, low part | 0 | 0 |
| `0x00800000` | fixed-interval interrupt enable | 0 | 0 |
| `0x00400000` | auto-reload | 0 | 0 |
| `0x001E0000` | watchdog period, high part | 10 | 10 |
| `0x0001E000` | fixed-interval period, high part | 0 | 0 |

High and low part of the period together name a bit of the 64-bit time base, counted from the most significant bit: 43 in the first value, 41 in the second, as the log says (`Watchdog selected bit 43`). The watchdog expires when that bit changes from 0 to 1. The first expiry only sets the TSR bit `0x80000000`; the next one sets `0x40000000`, and that raises the interrupt. Each decrementer interrupt clears both. A reset action that the firmware had set would survive the kernel's write of 0: by the architecture only a reset clears that field. A model therefore needs the decrementer as a one-shot counter with an interrupt, the watchdog interrupt at the critical level with a period taken from both fields, and write-one-to-clear status bits. It does not need auto-reload, the fixed-interval timer or a reset by the watchdog. The decrementer auto-reload register (SPR 54) and the writable time base (SPR 284, 285) are in none of the files; the time base is only read, through SPR 268 and 269.

---

## Cache Registers and Their Wait Loops

A model that stores these registers as plain values hangs in the first loop of this table. Each row is a write followed by a loop that reads the register until the bit has the stated value:

| Place in 53.89; second address: 54.30 | Register and bit | Loop ends when | Purpose |
|---|---|---|---|
| 0x0100A2F4 | L1CSR0 `0x2`, flash invalidate | the bit reads 0 | before the data cache is enabled with `0x1` |
| 0x0100A7A8 | L1CSR1 `0x2`, flash invalidate | the bit reads 0 | before the instruction cache is enabled |
| 0x0100A7C0 | L1CSR1 `0x1`, enable | the bit reads 1 | instruction cache on |
| 0x0100AEC0 | L2CSR0 `0x400`, lock flash clear | the bit reads 0 | L2 set-up |
| 0x0100AEE0 | L2CSR0 `0x00200000`, flash invalidate | the bit reads 0 | L2 set-up |
| 0x0100AF00, 0x0100AF20 | L2CSR0 `0x80000000`, enable | the bit reads 1 | L2 on; the log prints `Writing to l2csr0` |
| 0x0100AE80 | L2CSR0 `0x80000000` cleared | the bit reads 0 | L2 off |
| 0x01004DF8, 0x010036D0 | L2CSR0 `0x800`, flush | the bit reads 0 | flush of the L2 cache, interrupts off |
| 0x01004E4C, 0x01003724 | L1CSR0 `0x80` | the bit reads 0 | data cache flush: after the loop the routine reads 64 KiB and then executes `dcbf` over 64 KiB |
| 0x01004EC4, 0x0100379C | L1CSR1 `0x2`, flash invalidate | the bit reads 0 | instruction cache invalidation, interrupts off |

The last three rows are the routines behind `CacheClearU()` and `CacheClearE()`, described from the caller's side in [Caches and DMA](caches_and_dma.md). Bit `0x80` of L1CSR0 is a surprise: the manual of the e5500 lists it (bit 56 in its numbering, lock overflow allocate) among the fields the core does **not** implement, and such bits always read 0. On a real core the loop ends at once.

The flush bit `0x800` of L2CSR0 has a condition. By the manual it works only while the L2 cache is enabled; otherwise nothing is flushed, **the bit stays set**, and the loop would never end. In a running system the condition holds, because the kernel switches the cache on at start.[^cache]

Bit `0x8` of L1CSR0, which makes `dcbz` clear 32 bytes instead of a whole line, is never written by these kernels. It is 0 after reset; its state in a running system is the one the firmware left.

At the start the kernel reads L1CSR0, L1CSR1, L2CSR0 and the control register of the platform cache at 0xFE010000 and prints them as `old registers`. Under the emulator with a direct start of the loader they are 0, 0, 0x00000002 and 0, and the kernel switches the caches on itself. What a board with U-Boot shows in this line is not recorded here.

---

## The Other Privileged Instructions

| Instruction | 53.89 | 54.30 | Use |
|---|---|---|---|
| `rfi` | 23 | 24 | end of every standard exception; also the jump from the start routine into the kernel proper, with SRR1 = `0x3000` |
| `rfci` | 3 | 3 | the stubs of the critical level |
| `rfmci` | 1 | 1 | machine check |
| `rfdi` | 0 | 0 | 54.57 has it |
| `sc` | 8 | 8 | call of a kernel function in supervisor mode, r3 = address |
| `tlbwe` | 4 | 5 | TLB1 loop, both miss handlers, the loop that drops entries; the fifth of 54.30 is in the unused TLB0 loop |
| `tlbre` | 1 | 3 | the loop that drops entries; in 54.30 also the TLB dump and the unused TLB0 loop |
| `tlbivax` | 2 | 2 | one page of TLB0, and the whole TLB0 (address 4) |
| `tlbsync` | 3 | 2 | after `tlbwe` in the TLB1 loop and after `tlbivax` |
| `tlbsx`, `tlbilx` | 0 | 0 | |
| `wrteei`, `wrtee` | 5, 3 | 5, 3 | interrupts off and back to the old state around the cache and TLB routines |
| `dcbi` | 1 | 1 | one loop over a range; `dcbf` (5, 4), `dcbst` (1, 1) and `icbi` (3, 3) are not privileged |
| `wait` | 3 | 3 | one endless loop behind `wrteei 0`, a stop of the machine; and the loop of the idle task, two `wait` instructions and a branch, which stops the core until the next interrupt. The instruction is not privileged |
| `mfpmr`, `mtpmr` | 0 | 0 | performance monitor registers; 54.57 has 28 such instructions in its counter driver |
| `mfdcr`, `mtdcr`, `mtmsrd` | 0 | 0 | |

The counts are those of the stock files. The debug files differ from them by single reads and writes of the cache registers and by two `mbar`; the rest of the table is the same.[^other]

---

## What the Kernel Expects to Find

The loader enters the kernel with the registers that [Kernel Cold Start](../02_boot/kernel_coldstart.md) lists. For the special registers, the scan gives these conditions:

| Register or state | Needed at kernel entry | Basis |
|---|---|---|
| IVPR | 0 for 53.89, which never writes it; any value for 54.30 | scan |
| Process ID register | any value on the e5500 | manual, see [above](#registers-of-the-mmu-at-run-time) |
| MAS5, MAS8 | 0 | scan and manual, see the same place |
| TLB1 | a 1:1 mapping of the memory that holds the Kickstart, and of the registers of the chip at 0xFE000000, in address space 0 | the start routine clears IS and DS first and runs there until its own entries exist |
| MSR | any; the kernel clears IS and DS itself, and takes interrupts off by leaving through `rfi` with only FP and ME set | disassembly of the start routine |
| L1CSR0, L1CSR1, L2CSR0 | any value; set bits that mean "operation running" must read back as finished. The loader before the kernel needs the L2 cache enabled: [The Loader Contract](../02_boot/loader_contract.md#what-the-loader-does-to-the-caches) | wait loops |
| L1CSR0 bit `0x8` | decides the size of `dcbz` for all programs; the kernel does not touch it | scan |
| HID0 | not read or written by the kernel | scan; the loader sets bit `0x800` before it, which is a reserved bit on the e5500 |
| Time base | running; its rate must be the bus clock divided by 32, because the kernel computes the rate and does not measure it. That is the default source of the P5020 (the P5040 divides by 16), but its enable bit at 0xFE0E2084 is 0 after reset, so the firmware must set it | P5020 manual, sections 28.3.15 and 28.3.16; [Interrupts and Timers](../01_hardware/x5000/interrupts_and_timers.md) |
| Debug registers | none is touched in 53.89 and 54.30 | scan |

Not found in either version: DBCR0 to DBCR2, DBSR, the address compare registers, EPCR, MMUCSR0, BUCSR, L1CSR2, L2CSR1, the alternate time base and the configuration registers L1CFG0, L1CFG1 and L2CFG0. For 54.57 two additions are known from other articles: DSRR0 and DSRR1 in the debug stub, and SPR 1013 (BUCSR), which `SetBreakpoint()` of `performancemonitor.resource` writes by mistake.[^expect]

---

## Other Boards

No scan was made for the kernels of the Sam boards, the AmigaOne, the Pegasos II, the X1000 and Classic. What is known about their privileged instructions is spread over three places: the count of MMU instructions per kernel in [MMU](mmu.md#three-kinds-of-mmu), the vectors and return instructions in [Exceptions and Privilege](exceptions_and_privilege.md#what-the-kernels-install), and the counter registers of the Classic kernel in [Performance](performance.md#rules-of-the-resource). No kernel for the A1222 was available.

---

## What Is Not Known

- The kernel of 54.57 was not scanned for this page. Its use of SPRG8 and SPRG9, of the debug registers and of the performance monitor registers is known; whether it writes IVPR or new cache bits is not.
- Which of the listed places are executed in an ordinary boot was established only where a log line or a followed call shows it.
- The values of HID0 and of the cache registers that U-Boot leaves on a real X5000.
- Whether kernel 54.57 still contains the unused TLB0 loop of 54.30, and whether anything calls it there.

---

## References

- NXP/Freescale, *e5500 Core Reference Manual*, Rev. 4: table 2-3 (SPR numbers), section 2.9.4 (IVOR), section 2.12 (HID0), sections 2.14.1 to 2.15 (cache registers), section 2.16 (MAS registers), section 4.8, section 6.4.5 (`tlbivax`), section 6.7.1 and table 6-6 (what the hardware writes into the MAS registers), section 11.3.3 (values after reset)
- NXP/Freescale, *EREF: A Programmer's Reference Manual for Freescale Power Architecture Processors*, Rev. 1: sections 4.7.1 and 4.7.2 (timer control and status), section 8.8.12 (watchdog)
- NXP, *QorIQ P5020 Reference Manual*, Rev. 5: section 7.3.4.2 (SVR), sections 28.3.15 and 28.3.16 (time base)
- Kernel files of the X5000: exec 53.89 (FE Update 1) and 54.30 (FE Update 2 with Hotfix), `kernel` and `kernel.debug`
- x5000-emu, `docs/os4-boot-chain.md` §3.5, §5.12, §6.3 and §6.8; `docs/x5000-machine.md` §5.1 and §9.3

## See Also

- [Exceptions and Privilege](exceptions_and_privilege.md) — what the vectors and levels mean
- [MMU](mmu.md) — TLB0, TLB1, the page table and the miss handler
- [Caches and DMA](caches_and_dma.md) — the cache calls from the caller's side
- [Interrupts and Timers](../01_hardware/x5000/interrupts_and_timers.md) — decrementer, watchdog, time base
- [What AmigaOS 4 Expects of the Hardware](../02_boot/what_the_system_needs.md) — the same question for the devices
- [Kernel Cold Start](../02_boot/kernel_coldstart.md) — the phases in which the start-up writes happen

[^scan]: The four files were disassembled and every word with primary opcode 31 (extended opcodes 339, 467, 83, 146, 131, 163, 946, 978, 914, 786, 566, 470, 62, 334, 462 and the cache instructions), 19 (`rfi`, `rfci`, `rfdi`, `rfmci`) and 17 (`sc`) was collected with its address. LR, CTR and XER were left out.
[^start]: Scan; the purposes from the code of the start routine at 0x010000E0 and the routine it calls first, and x5000-emu, `docs/os4-boot-chain.md` §6.3. SVR test: 54.30, 0x01002A7C; in the P5020 manual, table 7-2, the three bits are the variant of the chip, 0 for the P5020. Reset values: e5500 Core Reference Manual Rev. 4, sections 2.9.4 and 11.3.3 against section 4.8. SPR numbers and names: table 2-3 of the same manual.
[^path]: Scan of 53.89 and 54.30. The stub of 53.89 that was read begins at 0x01000494 and continues at 0x010004B8. SPRG8, SPRG9, DSRR0 and DSRR1 in 54.57: [Exceptions and Privilege](exceptions_and_privilege.md).
[^mmu]: Miss handlers: 53.89, 0x010013F8 (data) and 0x010014A8 (instructions); 54.30, 0x0100404C. Invalidation with MAS6: 53.89, 0x010013A8; 54.30, 0x01003FB8. TLB1 loops: 53.89, 0x010012F4 and 0x01001348. Dumps: crash reports of the debug kernels 54.30 and 54.57 on the emulated X5000, which print `mas4 = 0x00000100` and `mas6 = 0x00000001`. What the hardware copies into MAS1 on a miss: e5500 manual, table 6-6. Comparison of `tlbivax`: section 6.4.5; MAS5 and MAS8: sections 2.16.6.6 and 2.16.6.9. That no kernel writes MAS5 or MAS8: scan.
[^tlb0]: Disassembly of `kernel` and `kernel.debug` 54.30; the search for references covered the branch targets of the code and the relocation entries of all sections, which a relocatable kernel file needs for every absolute address. The number of TLB0 entries: e5500 Core Reference Manual Rev. 4, section 2.16.5. The routine was not executed.
[^timer]: Addresses from the scan; the field layout from EREF Rev. 1, sections 4.7.1 and 4.7.2, the course of the watchdog from section 8.8.12 there. Log lines: debug kernels 53.89, 54.30 and 54.57 on the emulated X5000. The names of the routines (`HAL_SetupTCR`, `HAL_SetupWatchdog`) are those of the log; that the addresses belong to them is our assignment.
[^cache]: Scan and reading of the loops in 53.89; the three flush routines were also read in 54.30. Field names: e5500 Core Reference Manual Rev. 4, section 2.14.1 (table 2-13 and the list of fields that are not implemented) and table 2-19, which also has the condition for the flush. Log lines `[HAL_BookECacheControl]` and `[HAL_E5500InitL2]`: debug kernels on the emulated X5000; the value 0x00000002 in L2CSR0 is explained in x5000-emu, `docs/os4-boot-chain.md` §5.12.
[^other]: Scan. The `sc` convention: [Exceptions and Privilege](exceptions_and_privilege.md#the-system-call-instruction). Performance monitor instructions in 54.57: [FE Update 3](../16_updates/update3.md).
[^expect]: Scan of 53.89 and 54.30 for the SPR numbers of these registers. HID0 in the loader: x5000-emu, `docs/os4-boot-chain.md` §5.2; its fields: e5500 manual, table 2-12. `SetBreakpoint()`: [Known Defects](../13_diagnostics/known_defects.md).
