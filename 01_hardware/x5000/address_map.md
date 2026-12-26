[← Home](../../README.md) · [Hardware](../README.md) · [AmigaOne X5000](README.md)

# Address Map of the X5000 — Boot, Run Time, Physical, Registers

<!-- type: reference -->

> **Applies to**: AmigaOne X5000/20 with AmigaOS 4.1 FE, exec 53.89 debug kernel; run-time values from the emulated board with 2 GiB and one Radeon 9000

## Overview

The address map lists which range of addresses on the AmigaOne X5000 belongs to what: program code, heap, kernel, graphics memory, or the registers of the P5020 system-on-chip (SoC). It covers the map before the kernel starts, the map of the running system, the physical side, and the register window of the P5020. Use it to classify a pointer from a crash log, or to find the block behind a register address. See [Virtual Memory and Pager](../../03_exec/virtual_memory_pager.md) for how the kernel manages these ranges and [PCI Express on the X5000](pcie.md) for the third address space, that of the PCI bus.

---

## Notation

| Term | Meaning |
|---|---|
| EA | effective address, the one that a program uses |
| PA | physical address, 36 bits wide on this processor; an underscore separates the upper four bits, as in 0xF_FE000000 |
| CCSR | Configuration, Control and Status Registers, the register window of the SoC |

---

## Reading a Pointer

The first digits of an effective address are enough to tell a program from its data and a graphics card from a kernel structure. A crash log that says 0x7FBDA5B0, for example, points at code loaded from disk, not at the kernel.

| Pointer | It is probably | Typical find in a crash log |
|---|---|---|
| 0x00000000 to 0x00002FFF | a NULL pointer plus a structure offset | `DAR` of a failed access |
| 0x018xxxxx to 0x01Fxxxxx | code of the kernel or a Kickstart module | return addresses in a stack trace |
| 0x020xxxxx to 0x023xxxxx | constants or data of the kernel and Kickstart modules | ExecBase, module bases |
| 0x1xxxxxxx to 0x6xxxxxxx | heap: program data, stacks, tasks, library bases | `r1`, message pointers |
| 0x7xxxxxxx | code loaded from disk, or `MEMF_EXECUTABLE` memory | instruction pointer in a program |
| 0x8xxxxxxx to 0xBxxxxxxx | memory window of a PCI card | graphics memory, card registers |
| 0xExxxxxxx | kernel heap: contexts, small kernel objects | internal pointers |
| 0xF80xxxxx | PCI I/O space | |
| 0xFExxxxxx | register of the system-on-chip (SoC) | |
| 0xDEADBEEF, 0xABADCAFE and similar | a fill pattern of the debug kernel, not an address | use of freed or uninitialized memory |

The borders are those of this machine and of kernel 53.89. A new kernel shifts the borders. With exec 54.30 on the same board, ExecBase was at 0x023AECC2 outside every range of the table: the Kickstart data of that system ends at 0x0246FFFF. The other lines fell into the same ranges, also on the emulated Pegasos II and Sam460ex. A Classic Amiga uses quite different ranges, see [Kernel Cold Start](../../02_boot/kernel_coldstart.md#on-other-machines).[^pointer]

[A program that classifies addresses](../../13_diagnostics/crash_logs.md#a-program-that-classifies-addresses) applies the table to pointers of a running system.

---

## The Map at Boot: What U-Boot Hands Over

U-Boot leaves this map to the boot loader and the kernel. The last column says whether loader and kernel use the translation before the kernel has written its own:[^handoff]

| EA | PA | Size | Content | Used before the kernel's own map |
|---|---|---|---|---|
| 0x00000000 | 0x0_00000000 | size of the RAM | main memory, EA = PA | **yes**: loader and kernel run and write here |
| 0x80000000 | 0xC_00000000 | 512 MiB | PCIe 1, memory | no |
| 0xA0000000 | 0xC_20000000 | 512 MiB | PCIe 2, memory | no |
| 0xC0000000 | 0xC_40000000 | 512 MiB | PCIe 3, memory | no |
| 0xE0000000 | 0xF_E0000000 | 64 KiB | local bus, chip select 0: board logic (CPLD) | no |
| 0xF0000000 | 0xF_00000000 | 4 MiB | debug control and status registers (DCSR) | no |
| 0xF4000000 | 0xF_F4000000 | 2 MiB | Buffer Manager portals | no |
| 0xF4200000 | 0xF_F4200000 | 2 MiB | Queue Manager portals | no |
| 0xF8000000 | 0xF_F8000000 | 3 × 64 KiB | PCIe 1, 2, 3, I/O space | no |
| 0xFE000000 | 0xF_FE000000 | 16 MiB | Configuration, Control and Status Registers of the SoC (CCSR) | **yes**: serial output and the first register reads of the kernel |

These translations are entries of TLB1, the part of the translation buffer that software fills with pages of any size ([MMU](../../17_powerpc/mmu.md#tlb1-what-is-mapped-for-good)). All of them lie in **address space 0**, which is selected while the bits IS and DS of the machine state register are 0, and all are for the supervisor only, which is the mode the loader and the kernel start in. The two that are needed look like this:

| Entry | Pages | Rights | Cache |
|---|---|---|---|
| main memory | made by U-Boot after it has sized the memory, one entry per large block; the emulator writes entries of 1 GiB | supervisor read, write, execute | cached |
| CCSR | one entry of 16 MiB | supervisor read, write | inhibited, guarded |

Our emulator starts the loader with exactly these two kinds of entries and nothing else (it grants them user rights too, which nothing depends on), and the system reaches the Workbench. That shows the others are not needed up to the kernel's own map, at least by the examined loader 53.8 and kernels 53.89 to 54.57. The kernel then writes its own entries for **address space 1** and switches to it; the entries of the firmware stay behind in space 0, where the kernel keeps using them during exceptions.

The kernel does not keep the map as it is. In its own map, EA 0xE0000000 belongs to the kernel heap, and nothing maps DCSR or the portals. The local bus is not mapped by 53.89 and 54.30; 54.57 maps two pages of it at 0xF5000000 and 0xF5008000.

<img src="assets/x5000_map_boot_and_run_time.svg" width="960" alt="Two columns of effective addresses. U-Boot hands over main memory one to one below 0x80000000 and windows for three PCIe controllers, local bus, DCSR, portals, I/O and CCSR. The kernel divides low memory into page table, Kickstart, heap and executable memory, uses 0xE0000000 as kernel heap, and maps nothing for PCIe 3, DCSR and the portals">

*Follow a row from left to right to see what became of a range. The right column is the subject of [The Map at Run Time](#the-map-at-run-time-effective-addresses).*

### Low Memory During the Boot

The Kickstart is built in low memory, where the effective address equals the physical one. Two of these areas are used for something else later; see [Kicklayout and Loader](../../02_boot/kicklayout_and_loader.md).

| EA = PA | Content | Until |
|---|---|---|
| 0x00000000 to 0x00002FFF | exception vectors | stays |
| 0x00003200 | module table of the loader | copied early by the kernel |
| 0x01000000 | loader, later overwritten by the page table | kernel start |
| 0x01800000, 8 MiB | code of the kernel and all Kickstart modules | stays |
| 0x02000000 | their constants, then their data | stays |
| 0x02120000 (stock kernel), 0x02140000 (debug kernel) | start of the data; it follows the constants, so it moves with their size | stays |
| 0x02379A20 (stock kernel), 0x023A0000 (debug kernel) | end of the used data; with the debug kernel the end of what the kernel maps and marks as used, rounded up to 64 KiB | stays |
| 0x02400000 | end of the area that the loader may fill, the same for both kernels | |

---

## The Map at Run Time: Effective Addresses

The kernel divides the address space once, before the memory allocator starts, and says so in its log:

```text
[HAL_GetMemoryMap] Node 1 (IO area, IO): 0x80000000 - 0xFFFFFFFF
[HAL_GetMemoryMap] Node 2 (executable memory, EXECUTABLE): 0x70000000 - 0x7FFFFFFF
[HAL_GetMemoryMap] Node 3 (page memory, VIRTUAL): 0x10000000 - 0x6FFFFFFF
```

The fourth, "Node 0", is the kernel memory below 0x10000000.

### Mapped Pages

A range is only a reservation. The kernel's page table, with one entry for each page of 4 KiB, shows what is behind it. These are all its valid entries in a running system, joined into runs with equal rights:[^mapped]

| EA | PA | Pages | Rights | Cache | Content |
|---|---|---|---|---|---|
| 0x01000000–0x017FFFFF | same | 2,048 | 0x07 | coherent | the page table itself |
| 0x01800000–0x0213FFFF | same | 2,368 | 0x03 | cached | Kickstart code and constants |
| 0x02140000–0x0239FFFF | same | 608 | 0x0F | cached | Kickstart data |
| 0x10000000–0x6FFFFFFF | scattered | 111,112 | 0x03, 0x05, 0x0F | cached | heap |
| 0x70000000–0x7FFFFFFF | scattered | 2,236 | 0x33, 0x3F | cached | code from disk |
| 0x80000000–0x87FFFFFF | 0xC_00000000 | 32,768 | 0x0F | inhibited, coherent | graphics memory, 128 MiB |
| 0x88000000–0x8800FFFF | 0xC_08000000 | 16 | 0x0F | inhibited, coherent, guarded | registers of the graphics card |
| 0xE0000000–0xEFFFFFFF | scattered | 1,820 | 0x07, 0x0F | cached | kernel heap |
| 0xF8000000–0xF801FFFF | 0xF_F8000000 | 32 | 0x0F | inhibited, guarded | PCI I/O space of both controllers |
| 0xFE114000–0xFF113FFF | 0x0_FE114000 | 4,096 | 0x0F | inhibited, guarded | see the remark below |

Rights are bits with the value `1<<n`: 0x01 supervisor read, 0x02 user read, 0x04 supervisor write, 0x08 user write, 0x10 supervisor execute, 0x20 user execute. The numbers of heap pages change with every program that starts. The other rows are fixed by the kernel and by the cards in the machine.

<img src="assets/x5000_address_spaces.svg" width="960" alt="Effective addresses on the left, 36-bit physical addresses on the right: page table and Kickstart are mapped one to one, heap, code and kernel heap are scattered over RAM pages, PCI Express windows and SoC registers come from above 4 GiB">

*The same map with the physical side, which is listed under [Physical Addresses](#physical-addresses). Low addresses are mapped one to one, the heap is scattered over RAM, and the devices come from above 4 GiB. The faulty mapping at 0xFE114000 is left out.*

**Page 0 is not mapped.** The entries for 0x0000 to 0x2FFF are invalid, so an access through a NULL pointer is caught. The log shows that the kernel maps this range at first, for the vectors.

### TLB1 Entries That Override the Page Table

The SoC registers do not appear in the page table at all. The window at 0xFE000000 is translated by one large entry of 16 MiB in the CPU (TLB1), which the kernel writes at start-up. It does the same for the page table and for Kickstart code and data, with entries of 64 KiB to 4 MiB. For them the page table has entries too, but the CPU does not need to ask it.

Where both exist, TLB1 decides, and that changes the rights in both directions:[^tlb]

- The page table allows user programs to read the page table itself (0x07), but its TLB1 entry is supervisor only. In 53.89 and 54.30, a program that reads there gets a data storage exception, vector 0x300. The code of 54.57 gives the TLB1 entry the right to read for programs too; we did not try a read there. See [MMU](../../17_powerpc/mmu.md#tlb1-what-is-mapped-for-good).
- The page table marks the Kickstart constants from 0x02000000 on as read-only (0x03), but the TLB1 entries allow writing, and a program can store there.

The order in which the CPU asks explains both cases:

```mermaid
flowchart TD
    A["Access to effective address A"] --> T{"Does a TLB1 entry cover A?"}
    T -->|"yes: SoC registers, page table,<br/>Kickstart code and data"| R1["The rights of the TLB1 entry decide.<br/>The page table is not asked"]
    T -->|"no"| P{"Valid entry for A<br/>in the page table?"}
    P -->|"yes"| R2["The rights of the<br/>page table entry decide"]
    P -->|"no"| X["Storage exception:<br/>pager, trap handler or crash report"]
    R1 --> E1["Read of the page table at 0x01000000:<br/>table 0x07 allows it, TLB1 refuses:<br/>vector 0x300 in 53.89 and 54.30"]
    R1 --> E2["Store to Kickstart constants from 0x02000000:<br/>table 0x03 forbids it, TLB1 allows it:<br/>the store succeeds"]
```

*TLB1 is asked first and has the last word. The way through the page table is drawn in full in [MMU](../../17_powerpc/mmu.md#from-a-load-instruction-to-the-pager).*

The last entry of the table, at 0xFE114000, is a mistake of the system. The kernel log contains `Trying to map 0xFE114000 to 0xFE114000, length 0x1000000`, at the time when bootsd.resource starts. The physical address lacks its upper four bits (the window lies at 0x0_FE000000 only after a reset, until U-Boot moves it), and the length is 16 MiB for a block of 4 KiB. As far as we can tell, the error has no effect as long as the large TLB1 entry covers the block. A driver that copies this call for a block outside CCSR gets a mapping to nowhere. See [PCI Express](pcie.md) for the 36-bit problem.

### Ranges Reserved for Old Amiga Hardware

Three ranges exist only to catch old programs that reach for Amiga hardware. They are reserved in the kernel's resource map and have a fault handler of their own; see [Virtual Memory and the Pager](../../03_exec/virtual_memory_pager.md).

| EA | Use |
|---|---|
| 0x00BF0000–0x00BFFFFF | interceptor for accesses to the CIA chips of classic Amigas |
| 0x00DA0000–0x00DFFFFF | the same for the custom chips |
| 0x00F80000–0x00FFFFFF | the same for the Kickstart ROM |

---

## Physical Addresses

Only main memory lies below 4 GiB, so a 32-bit physical address, for example from `GetPhysicalAddress()`, cannot name a device. And EA 0x80000000 and above belongs to devices and the kernel heap, so RAM beyond 2 GiB has no fixed effective address. The kernel uses it only when the boot option `moremem` is given.[^physical]

| PA | Size | Content |
|---|---|---|
| 0x0_00000000 | up to the installed size | main memory |
| 0xC_00000000 | 512 MiB | PCIe 1, memory window |
| 0xC_20000000 | 512 MiB | PCIe 2, memory window |
| 0xC_40000000 | 512 MiB | PCIe 3, memory window |
| 0xF_00000000 | 4 MiB | DCSR |
| 0xF_E0000000 | 64 KiB | local bus, chip select 0: board logic (CPLD) and [mailbox of Xena](xena_and_xorro.md#the-mailbox) |
| 0xF_E1000000 | 4 KiB | local bus, chip select 1 |
| 0xF_F4000000 | 2 MiB + 2 MiB | Buffer and Queue Manager portals |
| 0xF_F8000000 | 3 × 64 KiB | PCIe I/O windows |
| 0xF_FE000000 | 16 MiB | CCSR |

---

## Registers of the SoC (CCSR)

EA = 0xFE000000 + offset. "User" is the AmigaOS component that accesses the block; the details are in [Programming the AmigaOne X5000](../../14_driver_development/machine_x5000.md). Watch the byte order: SATA and the EHCI registers of USB are little-endian, the other blocks are big-endian.[^ccsr]

| Offset | Block | Byte order | User |
|---|---|---|---|
| 0x000000 | CCSRBAR (base address of this window), at 0x000C00 the local access windows | big | kernel, reads |
| 0x008000, 0x009000 | memory controllers 1, 2 | big | firmware only |
| 0x010000, 0x011000 | platform cache 1, 2 | big | kernel, reads |
| 0x040000 | interrupt controller (MPIC) | big | kernel |
| 0x0E0000 | device configuration and pin control, "global utilities" in Linux and U-Boot; System Version Register at 0x0E00A4 | big | `p50x0_eth.device` |
| 0x0E1000 | clocks: state of the multipliers | big | none found |
| 0x0E2000 | run control and power management; time base source at 0x0E208C | big | kernel, reads |
| 0x0EA000 | SerDes lanes | big | firmware only |
| 0x100000, 0x101000 | DMA engines 1, 2; channels from + 0x100, general status at + 0x300 | big | none found in 53.89; `fsldma.resource` in the kernels 54.30 and 54.57, see [Programming the AmigaOne X5000](../../14_driver_development/machine_x5000.md#the-dma-engines) |
| 0x110000 | SPI (flash chip of Xena) | big | none found |
| 0x114000 | SD card controller | big | `bootsd.resource` |
| 0x118000, 0x118100, 0x119000, 0x119100 | I²C 1 to 4 | byte registers | `i2c.resource` |
| 0x11C500 | UART 1 | byte registers | kernel (debug output), `serial.device` unit 0 |
| 0x11C600 | UART 2 | byte registers | the kernel sets 38400 baud and does not use it; leads to the [supervisor chip](amigaone_x5000.md#the-supervisor) |
| 0x11D500 | UART 3 | byte registers | `serial.device` unit 1, but [no pins on this board](../../14_driver_development/machine_x5000.md#4-two-owners-for-the-first-serial-port) |
| 0x11D600 | UART 4 | byte registers | none found; no pins on this board |
| 0x124000 | local bus controller | big | none found |
| 0x130000 | GPIO | big | kernel, `p5020sata.device` |
| 0x200000, 0x201000 | PCI Express 1, 2 | big | kernel |
| 0x202000, 0x203000 | PCI Express 3, 4 | big | none found |
| 0x210000, 0x211000 | USB 1, 2; EHCI registers at + 0x100 | **little** below + 0x200, big from + 0x400 | `ehci.usbhcd` |
| 0x220000, 0x221000 | SATA 1, 2 | **little** | `p5020sata.device` |
| 0x300000 | crypto engine | big | none found |
| 0x316000, 0x320000 | pattern matcher (P5020 only), RAID engine | big | none found |
| 0x318000, 0x31A000 | Queue Manager, Buffer Manager | big | none found |
| 0x400000 | Frame Manager 1 | big | `p50x0_eth.device` |
| 0x500000 | Frame Manager 2, P5040 only | big | `p50x0_eth.device` |

The blocks are in the physical order of the chip's manual; the gaps are not listed. The blocks that both chips have lie at the same offsets. The P5040 of the X5000/40 lacks the fourth PCI Express controller (0x203000), the pattern matcher (0x316000) and RapidIO, a bus that the table leaves out (0x0C0000, 0x0D0000, 0x1E0000). It adds the second Frame Manager (0x500000), a control block for a fourth group of serial lanes (0x0EB000) and a second GPIO block for voltage codes (0x131000). On the emulated board an unknown register reads as 0 and swallows writes. The chip promises nothing of the kind: its manual does not guarantee predictable values for reserved registers.[^reserved]

### What the Kernel Reads, and Which Answer It Needs

Three blocks have "kernel, reads" as their user. This is what kernel 53.89 reads there and what it does with the answer:[^reads]

| Register | Offset | Read for | Answer it needs |
|---|---|---|---|
| CCSRBARH, CCSRBARL | 0x000000, 0x000004 | the physical address of this window, upper and lower half | **0x0000000F and 0xFE000000**, set by U-Boot; after a reset the chip holds 0 and 0xFE000000. With 0 the kernel takes physical address 0 for the registers, and its serial output goes into RAM |
| local access windows, 32 of them | from 0x000C00 | read back; no decision of the kernel that depends on them was found | not known; 0 after a reset of the chip. The emulator returns what was stored, and in a start without firmware that is 0, too |
| control register of the platform cache (CPCCSR0) | 0x010000 | printed in the debug line `old registers: ... cpccsr0 = ...`, twice | any; 0 on the emulator, 0xC0000000 expected on a board, where U-Boot has switched on the cache (0x80000000) and its error checking (0x40000000) |
| time base source (CTBCKSELR) | 0x0E208C | bit with the value 1, for core 0: clear means "Platform clock/32", set means "RTC Signal" | any. The bit changes only the text of the log line. The frequency is always computed as bus clock / 32. In the P5040 the divider is 16, and the register has a bit for each of its four cores |

So 0 is a valid answer for all registers of the table above that the kernel only reads, with the one exception of CCSRBAR. The registers of the blocks that the kernel or a driver programs are another matter: [What AmigaOS 4 Expects of the Hardware](../../02_boot/what_the_system_needs.md) lists the bits that must change by themselves.

### Interrupt Controller

**Never read the acknowledge register**: the read itself takes the pending interrupt away from the kernel. The meaning of the sources is in [Interrupts and Timers](interrupts_and_timers.md).

| Offset | Registers |
|---|---|
| 0x040000 | per-CPU registers of the calling core: task priority at + 0x80, "who am I" at + 0x90, acknowledge at + 0xA0, end of interrupt at + 0xB0 |
| 0x041000 | feature register |
| 0x041020 | global configuration: reset bit 0x80000000, clears itself; mixed mode bit 0x20000000 |
| 0x0410E0 | spurious vector; the kernel writes 0xFFFF |
| 0x0410F0 | timer frequency, then timers of group A at 0x041100 |
| 0x0420F0 | the same for group B |
| 0x050000 + 0x20 × n | external interrupts, n = 0 to 11: vector and priority; destination at + 0x10, kind of output at + 0x18 |
| 0x050200 + 0x20 × n | internal interrupts, same layout |
| 0x060000 + 0x1000 × c | per-CPU registers of core c |

Kernel 53.89 uses the block at 0x040000 for priority, acknowledge and end of interrupt, not the per-core block at 0x060000: the base address it stores for these registers is 0xFE040000. It writes 0 as end of interrupt. The feature register reads 0x00C30102 on the emulated controller in the boot logs of all three kernels, 53.89, 54.30 and 54.57; the notes of the emulator project quote 0x00C30002 from an earlier log. The difference is in the emulator, not in the kernels. The manual of the chip gives 0x00C30102, too: two cores, OpenPIC 1.2. The kernel only prints the value.[^mpicregs]

---

## References

- Boot log and page table of the emulated X5000, exec 53.89 debug kernel
- x5000-emu, `docs/os4-boot-chain.md` §2, §5.9, §6.8; `docs/x5000-peripherals.md` §1.2, §2, §13; `docs/os4-internals.md` §2
- NXP, *QorIQ P5020 Reference Manual*, P5020RM, Rev. 5, June 2016 ([product page](https://www.nxp.com/products/P5020), download with an account); "P5020 manual" in the notes
- NXP, *QorIQ P5040 Reference Manual*, P5040RM, Rev. 3, June 2016 ([product page](https://www.nxp.com/products/P5040), download with an account), table 2-5
- SDK 54.25: `exec/memory.h`; autodoc `exec.doc` (section `MMU`)

## See Also

- [Virtual Memory and the Pager](../../03_exec/virtual_memory_pager.md): the page table format and the owners of the ranges
- [Memory](../../03_exec/memory.md): how programs get memory in these ranges
- [PCI Express on the X5000](pcie.md): bus addresses and byte order
- [Fixed Addresses: Rules for Drivers](../../14_driver_development/x5000_pci_access.md#fixed-addresses-rules-for-drivers): what a driver may do with the numbers of this page
- [Kernel Cold Start](../../02_boot/kernel_coldstart.md): when the map is built
- [AmigaOne X5000](amigaone_x5000.md): the devices behind the registers
- [What AmigaOS 4 Expects of the Hardware](../../02_boot/what_the_system_needs.md): which blocks the boot touches and what happens when one is missing

[^pointer]: Ranges observed with exec 53.89 on the emulated X5000. Fill patterns: [Kernel Cold Start](../../02_boot/kernel_coldstart.md).
[^handoff]: From the U-Boot sources of the board; x5000-emu, `docs/os4-boot-chain.md` §2.1, the entries and their rights in §2.2. What the emulator writes before it starts the loader: `docs/x5000-machine.md` §9.3. The table of low memory comes from §5.9 and §6.8 of `docs/os4-boot-chain.md`; the end of the used data of the stock kernel is start plus size as given in [Kicklayout and Loader](../../02_boot/kicklayout_and_loader.md#memory-layout).
[^mapped]: Page table of the emulated X5000 with 2 GiB, exec 53.89 debug kernel.
[^tlb]: TLB1 entries from the disassembly (x5000-emu, `docs/os4-boot-chain.md` §2.2). Tried from a program: reads at 0x01000000 and 0x017FFFFC with 53.89 and 54.30, and a store to the constants.
[^physical]: x5000-emu, `docs/os4-boot-chain.md` §2.1 and §6.6, `docs/x5000-peripherals.md` §13.
[^reserved]: P5020 manual, section 2.6.3.
[^reads]: Reset values and meaning of the bits: P5020 manual, sections 4.4, 2.4, 8.2.1 and 28.3.16. CCSRBAR: x5000-emu, `docs/os4-boot-chain.md` §2.3, seen when the emulated register returned 0. Platform cache: debug string and the two reads in the trace of a boot, `docs/x5000-peripherals.md` §12; the value on a board follows from the U-Boot source and was not read on one (`docs/limitations.md` §1). Time base source: `kernel.debug` 53.89, 0x01007764 to 0x010077EC; `docs/x5000-machine.md` §5.1. Local access windows: `docs/x5000-peripherals.md` §12 and `docs/limitations.md` §2.
[^mpicregs]: Disassembly of `kernel.debug` 53.89: set-up at 0x0101A2E0, called at 0x01008E1C with 0xFE040000 for both bases and 0xFE050000 for the sources; acknowledge and end of interrupt at 0x0101B23C to 0x0101B338. Offsets: P5020 manual, section 24.3; its overview in table 2-5 puts the internal interrupts at 0x051200, which neither chapter 24 nor the kernel confirms. Feature register: P5020 manual, section 24.3.8; line `Raw feature register` in the boot logs of the debug kernels 53.89, 54.30 and 54.57 on the emulated X5000; the other value in x5000-emu, `docs/x5000-peripherals.md` §2.2.
[^ccsr]: Offsets: P5020 manual, table 2-5 and section 20.3 (DMA). Byte order: sections 16.3 (USB), 18.12.1.2.3 (big-endian as the rule) and 21.3 (SATA). The second Frame Manager and the users from the disassembly of kernel and drivers; x5000-emu, `docs/x5000-peripherals.md` §1.2 and §3. Interrupt controller: §2.
