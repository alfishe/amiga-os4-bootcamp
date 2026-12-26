[← Home](../README.md) · [Boot Sequence](README.md)

# What AmigaOS 4 Expects of the Hardware — What the X5000 Boot Touches, What May Be Missing, Emulator Against Board

<!-- type: concept -->

> **Applies to**: AmigaOne X5000/20 with loader 53.8 and the kernels 53.89, 54.30 and 54.57. From the disassembly of kernel and drivers and from runs of an emulated board, compared with the manuals of chip and board; no device was removed from a real board. The other boards are covered in outline only

## Overview

This page answers one question: which parts of the machine must answer, and how, for AmigaOS 4 to get from the first instruction of the loader to the Workbench. It lists, block by block, who touches the hardware at which stage of the boot and what happens when the block is absent or answers wrongly. You need it when you build a machine model, port a firmware, or look at a board that stops halfway and want to know which missing answer could be the reason. The stages themselves are described in [Boot Overview](boot_overview.md); the blocks of the board in [AmigaOne X5000](../01_hardware/x5000/amigaone_x5000.md).

The answer is shorter than the size of the chip suggests. The system reaches the Workbench with **memory, one serial port, the interrupt controller, a running time base, a disk and a graphics card**. The SD card, the clock chip, USB, Ethernet and the second core may all be missing: their drivers give up, some of them at once and some after a long wait. What stops the boot for good is almost never a missing device. It is **a bit that the hardware is expected to change by itself**, and that a board model keeps as written: the kernel then waits in a loop without a time limit.

That knowledge has an unusual source. The emulator behind this knowledge base started with one device for the whole register window that returned 0 for every read and swallowed every write. Blocks were then modeled one at a time, and each step was logged. So "missing" on this page means exactly that: **the register reads 0 and ignores writes**. The chip manual promises that answer only for a few blocks, and an address that no window of the chip covers can end in a machine check instead: [What Is Not Known](#what-is-not-known).

---

## Where the Boot Touches Hardware

```mermaid
flowchart TD
    FW["Firmware has left:<br/>RAM and SoC registers mapped,<br/>PCIe numbered, GPIO and UART set"] --> L["Loader:<br/>RAM only, cache control registers"]
    L --> K1["Kernel start:<br/>serial port, CCSRBAR,<br/>MMU, caches"]
    K1 --> K2["Kernel, before multitasking:<br/>time base source, I2C controllers,<br/>interrupt controller, timers"]
    K2 --> K3["First residents:<br/>power button, PCIe scan"]
    K3 --> R1["graphics.library:<br/>graphics card"]
    R1 --> R2["battclock, timer.device:<br/>clock chip over I2C"]
    R2 --> R3["bootsd.resource, nonvolatile.library:<br/>SD controller and card"]
    R3 --> R4["USB stop, SATA driver:<br/>both USB and both SATA controllers"]
    R4 --> D["Boot disk found:<br/>from here on, drivers from disk"]
    D --> E["Network start:<br/>Frame Manager, PHYs"]
```

*The order in which hardware is touched for the first time, from the log of the debug kernel 53.89. Each box names only what is new at that stage.*[^order]

Three kinds of dependence have to be told apart, and the rest of the page is sorted by them:

| Kind | What it means | Example |
|---|---|---|
| Must answer | without the right answer the boot stops, mostly in silence | the reset bit of the interrupt controller |
| Costs time | the driver waits for a time-out and goes on | empty SATA ports |
| Skipped | the driver ends, something is missing later, the boot goes on | the SD card |

---

## What Must Answer

Every row was either met as a stop while the emulator was built, or follows from a loop in the code that has no time limit.[^must]

| What | Needed by, when | If it is missing or wrong |
|---|---|---|
| RAM from address 0, effective = physical, up to at least 0x02400000, and the Kickstart files above that | loader | no start at all. The translations: [Address Map](../01_hardware/x5000/address_map.md#the-map-at-boot-what-u-boot-hands-over) |
| The register window at 0xFE000000 → 0xF_FE000000 in address space 0 | kernel, first instructions: serial output, CCSRBAR | the first access faults before any exception handler exists |
| CCSRBAR reads as 0x0000000F, 0xFE000000 | kernel, MMU set-up | the kernel maps the registers to physical address 0: no further serial output, writes go into RAM |
| The values of the loader contract: memory size, **bus clock not 0** | kernel | with bus clock 0, silence after `Calibrating time base`. See [The Loader Contract](loader_contract.md) |
| Cache control: the "flash clear" and "flush" bits of the L2 register (0x400, 0x800) and the "flash invalidate" bit of the L1 instruction cache register (0x2) read as 0 | loader, last step before the kernel | the loader spins forever in front of the jump. The loader never sets the third bit itself, it only waits for it: [What the Loader Does to the Caches](loader_contract.md#what-the-loader-does-to-the-caches). On the real chip the flush bit clears itself only while the L2 cache is enabled, so the firmware must hand it over switched on. The kernel has loops of the same kind: [Kernel Register Use](../17_powerpc/kernel_register_use.md#cache-registers-and-their-wait-loops) |
| UART 1: the line status register reports an empty transmitter | kernel, every character of debug output | the writer polls that bit before each character; with a register that reads 0 the first message never ends |
| Interrupt controller: the reset bit of the global configuration register (0x041020, 0x80000000) clears itself | kernel, set-up of the controller | endless loop in the set-up of the controller, before the first interrupt source is programmed |
| Interrupt controller: the acknowledge register returns the spurious vector 0xFFFF when nothing is pending | kernel, every external interrupt | the handler loop never ends; see [Interrupts and Timing on the X5000](../14_driver_development/x5000_interrupts_and_timing.md#from-device-to-server) |
| A time base that runs, and a decrementer that raises its exception | kernel: all waits, the scheduler | the waits that poll a device are limited by the time base, so with a stopped time base a device that does not answer is waited for forever; without the decrementer no task is ever preempted and no timer request returns |
| The core raises a program exception for the string instructions `lswi`, `stswi`, `lswx`, `stswx` | `usbsys.device`, during the USB start | the kernel emulates them. A core model that executes them is fine too; one that ignores them corrupts a copy of 18 bytes |
| PCI Express: bus numbers, card addresses and the outbound windows already set | kernel, PCIe scan | the kernel configures nothing itself: it assigns no bus numbers and no addresses. What it makes of a card that the firmware has not set up was not tried. See [PCI Express](../01_hardware/x5000/pcie.md) |
| A graphics card that a chip driver accepts | graphics.library | the stock kernel's last message is `cannot configure your graphics board!`. No start without a card went further than that; whether the system would run on without a screen was not examined |
| A boot disk on SATA or USB | `diskboot`, `strap` | the "insert disk" picture, and the system waits |

The special registers and privileged instructions that the core itself must offer are listed in [Kernel Register Use](../17_powerpc/kernel_register_use.md).

---

## What May Be Missing, and What It Costs

Here the register window answered with zeros and the system went on.[^may]

| Block | Probed by, when | With zeros | Later effect |
|---|---|---|---|
| Local access windows, platform cache, time base source | kernel, early | read, no effect: see [Address Map](../01_hardware/x5000/address_map.md#what-the-kernel-reads-and-which-answer-it-needs) | none |
| Timers of the interrupt controller | kernel: 24 writes for the eight timers | accepted, never read again | none |
| I²C controllers 1 to 4 | kernel: four writes and one read per bus | accepted | none by themselves |
| Clock chip at the fourth I²C controller (bus 3, counted from 0) | `timer.device`, through `battclock.resource`: one read of 7 bytes | every byte runs into the time limit of the I²C wait, about 9,400 polls of the status register; then the read fails | the system date starts at 2 January 2020 |
| SD controller | `bootsd.resource` | the capability register lacks the bit for 3.3 V: the init function returns 0, no resource. Version 54.5 returns at once; in a start of 54.57 with version 54.9 ten seconds passed in this module | `nonvolatile.library` prints `IN 283 can't open res` and `IN 245 no SD res, exit` and does not open: no firmware variables, and every module that asks gets `Library "nonvolatile.library" not found` |
| SD card with a damaged variable block | `nonvolatile.library` | `SD Card CRC is bad` | as above |
| GPIO | `p5020sata.device`: disk LED | read, change one bit, write | the reset and power-off bits are written as 0, see [Reset, Power Off and the Disk LED](../14_driver_development/machine_x5000.md#reset-power-off-and-the-disk-led) |
| USB controllers | `ehci_early_stop`, then `ehci.usbhcd` | command and interrupt registers written with 0; the driver starts its tasks | no keyboard and no mouse; the Workbench still appears |
| SATA controllers | `p5020sata.device`, one task per port | each port: hard reset, 500 ms wait for "online", three retries after 9.5 s, 9.5 s and 34.5 s, then `reset failed; giving up`. Both ports together took about 110 s by the driver's own counter | none, if the boot disk is elsewhere. A port that reports "no link" at once costs nothing |
| Power button (external interrupt 4) | kernel, "Shutdown Handler" | the server is installed and never called | no orderly power-off by the button. Held for more than 5 seconds it still switches the board off, without the system |
| Frame Manager (Ethernet) | `p50x0_eth.device`, loaded from disk when the network starts | not tried. The driver first compares the System Version Register at 0x0E00A4, without its security bit 0x00080000, with 0x8220xxxx (P5020) and 0x8204xxxx (P5040) and ends if neither fits | no network |
| Second core | nobody | – | none: kernel 53.89 never starts it |
| Memory controllers, SerDes, local bus, DMA, SPI, crypto, PCIe 3 and 4, queue and buffer managers | nobody in 53.89 | – | none |

"Not tried" for the Frame Manager is literal: by the time the Ethernet driver was first loaded, the emulator already had a model of the block.

A pattern is worth knowing for the search on a real board. A missing device that is polled through the time base costs seconds, and the log shows it. A missing device whose driver waits for an interrupt costs nothing, because the driver is asleep. A bit that never clears costs everything, and the log ends in the middle of a line.

---

## Example: Which Optional Blocks Answered in This Boot

From inside the running system the same question can be asked the other way round: which of the optional blocks did answer? The program looks at the traces that the table above describes. It opens nothing for use and changes nothing.

```c
#include <dos/dos.h>
#include <exec/exec.h>
#include <proto/dos.h>
#include <proto/exec.h>

#include <stdio.h>

/* Days from 1 January 1978 to 1 January 2021. Without an answer from the
   clock chip the system date starts on 2 January 2020. */
#define DAYS_TO_2021 15706

static void report(CONST_STRPTR block, BOOL answered, CONST_STRPTR meaning)
{
    printf("%-22s %-3s %s\n", block, answered ? "yes" : "no", meaning);
}

/* A resource is never closed: OpenResource() only looks it up. */
static BOOL have_resource(CONST_STRPTR name)
{
    return IExec->OpenResource(name) != NULL;
}

int main(void)
{
    struct DateStamp now;
    struct Library *nv;

    IDOS->DateStamp(&now);
    report("clock chip (I2C)", now.ds_Days >= DAYS_TO_2021,
           "system date is later than the default");

    report("SD controller", have_resource("bootsd.resource"),
           "bootsd.resource exists");

    nv = IExec->OpenLibrary("nonvolatile.library", 0);
    report("firmware variables", nv != NULL,
           "nonvolatile.library opens");
    if (nv != NULL)
        IExec->CloseLibrary(nv);

    report("DMA engines", have_resource("fsldma.resource"),
           "fsldma.resource exists (kernel 54.30 or later)");
    return 0;
}
```

The program compiles against SDK 54.25; it was not run. Two of its lines need care when you read the output. A date after 2020 also appears when the user has set the clock by hand, and `fsldma.resource` exists on the emulated board although no DMA engine answers there: the resource does not test its hardware when it starts.

---

## What Newer Kernels Touch in Addition

[Firmware and Hardware by Release](../16_updates/firmware_and_hardware_by_release.md) has the table of what each step from 53.89 to 54.57 newly depends on: the device tree from the loader, the DMA controllers, the System Version Register for the machine type, the performance monitor, the wait loop of the second-level cache. Three details from the boot logs belong on this page because they are register-level:[^newer]

| Kernel | Seen in the log | Meaning for a machine model |
|---|---|---|
| 54.30 and 54.57 | `fsldma.resource` installs eight interrupt servers, on virtual IRQ 44 to 51 | interrupt sources 28 to 35 of the controller, the eight channels of the two DMA engines at 0x100000 and 0x101000. With registers that read 0 the resource still starts; a DMA copy would never finish |
| 54.57 | `Trying to map 0xF5000000 to 0xE0000000, length 0x1000` and the same for 0xF5008000, then `CPLD Part 1 VMArea created`, `CPLD Part 2 VMArea created` | the kernel maps two pages of the local bus, chip select 0, as "CPLD", the board logic. 53.89 and 54.30 have no such lines. The two pages are the index and the data register of the CPLD, see [Xena and Xorro](../01_hardware/x5000/xena_and_xorro.md#the-mailbox). In the disassembly of 54.57 the addresses occur only where the pages are mapped and listed, so no register needs to answer |
| 54.30 and 54.57 | `SYSTEM_CCSRBAR = 0xFE000000, ccsrbar[0] = 0x0000000F, ccsrbar[1] = 0xFE000000` | the same read as in 53.89, now printed: a quick check that the two registers answer as they must |

---

## Emulator Against Board: Where the Differences Are Written Down

Most of this knowledge base was measured on an emulated X5000. Where the emulator behaves differently from the chip, the article concerned says so, but the remarks are spread over many pages. This table gathers them. The devices that the emulator lacks are listed in [References](../15_references/README.md#the-emulated-x5000-in-detail); this table is about the **behavior of the processor**, which no list of devices shows.[^versus]

| Behavior | Real e5500, by the manual or the kernel code | Emulator | Consequence for a result | Described in |
|---|---|---|---|---|
| `lfs`, `lfd`, `stfd` at an address that is not a multiple of 4 | alignment exception; the kernel completes `lfd` and `stfd` and fails on `lfs` | completed without an exception | code with a misaligned `float` runs in the emulator and ends on the board | [Alignment](../17_powerpc/powerpc_for_os4.md#alignment) |
| Enabled floating-point exceptions | the target register of an invalid operation stays unchanged | not reproduced | a program that sets the enable bits computes differently | [Floating Point and Vectors](../17_powerpc/floating_point_and_vectors.md) |
| The bit `NI` of the FPSCR | replaces denormalized numbers by 0 | ignored | results near zero differ | the same article |
| Reservation of `lwarx` | `stwcx.` to another address in the same 64-byte granule succeeds | refused | a test of atomic code proves less than it seems | [Memory Model and Atomics](../17_powerpc/memory_model_and_atomics.md) |
| Order of stores as another core sees it | weakly ordered | one virtual core, no reordering | missing barriers never show | the same article |
| Unusual forms of `sync` | may be illegal instructions; the kernels 54.30 and 54.57 skip them in the program exception | all forms execute | the skip path was never taken | [Exceptions and Privilege](../17_powerpc/exceptions_and_privilege.md#what-the-kernel-handles-without-a-report) |
| Caches | separate data and instruction caches, 64-byte lines | none | new code runs without a flush; the cache defect K11 cannot appear | [Caches and DMA](../17_powerpc/caches_and_dma.md), [Known Defects](../13_diagnostics/known_defects.md) |
| Cache control registers | flash and flush bits clear themselves, the L2 register reads back changed | plain values, except the bits that the loader waits for | the L2 loop of kernel 54.57 does not end without a change to the emulator | [Regressions](../16_updates/regressions.md#unproven-suspicions) |
| Control register of the platform cache | 0 after a reset; 0xC0000000 (cache and error checking on) expected after U-Boot | 0 when the firmware is skipped | the kernel reports no level 3 cache there; what it reports on a board is open | [PowerPC for AmigaOS 4](../17_powerpc/powerpc_for_os4.md) |
| Time, pipeline, branch prediction, cache misses | real | none; the clock rates are those the emulator reports | no timing is a hardware timing | [Performance](../17_powerpc/performance.md#what-emulation-cannot-show) |
| Alternate time base | counts at the core clock, 80 times the time base | nearly the same value as the time base | "cycles" computed from it are wrong by a factor of 80 | the same section |
| Performance counters | count | QEMU's Pegasos II: all zero | a run shows that the calls are accepted, nothing more | [Performance](../17_powerpc/performance.md) |
| Unknown register of the SoC | no predictable value; reserved bits "in general" read as 0 | reads 0, swallows writes | a driver that works has shown its logic | [Address Map](../01_hardware/x5000/address_map.md#registers-of-the-soc-ccsr) |
| Speed of the USB ports | high speed is possible but faulty, and not supported by the chip maker | a hub connects at high speed without faults | errors of a real board at high speed do not appear: [High Speed on the X5000](../09_devices/usb_stack.md#high-speed-on-the-x5000) | [The USB Stack](../09_devices/usb_stack.md#host-controllers) |
| TLB entries at the start | twelve and more, with supervisor rights only | RAM and registers only, with all rights | nothing found that depends on it | [Address Map](../01_hardware/x5000/address_map.md#the-map-at-boot-what-u-boot-hands-over) |
| PCI Express | switch, PCI bridge, link training, own base address register of the root complex | cards directly behind the root ports | bus numbers and interrupt routing of the board are not exercised | [PCI Express](../01_hardware/x5000/pcie.md) |

---

## The Other Boards

For no other board was a start followed register by register, and none was built up from an empty model by us. What can be said comes from the emulated machines that reached the Workbench although parts were absent:[^others]

| Machine | Absent or replaced on the emulated machine | Still reached the Workbench | Not known |
|---|---|---|---|
| Sam460ex, kernel 54.30 | the SATA controller of the chip, its Ethernet controllers, the FPGA (reads as zero: `FPGA: Revision 00`), valid firmware variables | yes, with a SATA card and a network card added | what the loader and the kernel receive from U-Boot; which of the four interrupt controllers must answer how. See [Sam460ex](../14_driver_development/machine_sam460ex.md#what-is-not-known-about-the-software) |
| Pegasos II, kernel 54.30 | Open Firmware itself (a stand-in loader builds the device tree), gigabit Ethernet, FireWire, the Rhine Ethernet | yes | which nodes and properties the kernel needs. The stand-in loader had to add `assigned-addresses` to every PCI node: [Pegasos II](../14_driver_development/machine_pegasos2.md#what-the-kernel-needs-from-the-device-tree) |
| Classic with CyberStormPPC, kernel 53.70 | PCI bus, USB, any graphics card other than the custom chips | yes | what `BootLoader` leaves for the kernel: [Classic Amiga: Start and Memory](classic_start_and_memory.md#what-the-kernel-finds-at-its-entry) |
| AmigaOne X1000, AmigaOne SE/XE/Micro-A1, Sam440ep | – | not run by us | everything on this page |
| A1222 | – | no kernel for it was available | everything on this page |

---

## Pitfalls for Whoever Builds or Repairs a Machine

### 1. Storing a Self-Clearing Bit

The three hard stops of the table "What Must Answer" that cost the most time while the emulator was built were all of this kind: the cache bits of the loader, the reset bit of the interrupt controller, and in 54.57 the L2 register. A register model that returns what was written is right for most registers and fatal for these. When a start ends without a message, look for a loop that reads one register again and again before you suspect a missing device.

### 2. Starting Without the Firmware and With Zeros in the GPIO

The SATA driver changes its LED bit by reading, changing and writing the whole data word. If direction, open-drain and data registers start at 0 instead of the values U-Boot leaves, that write leaves 0 in the bits for reset and power-off, and both lines act when they are low. In the real chip a pin whose direction bit is 0 is an input, so nothing happens yet; the power-off by the button then has no effect, because it relies on the direction that U-Boot has set. A model that connects the lines and ignores the direction resets when the disk driver starts. The values are in [Programming the AmigaOne X5000](../14_driver_development/machine_x5000.md#what-the-firmware-leaves-behind).

### 3. Taking the Emulated Minimum for the Minimum of a Board

The system starts in the emulator without an SD card. That does not mean a board starts without one: on a board the firmware itself is on that card. And "reads 0" is the mildest way for a block to be absent. A board with a defective block may answer with a machine check or hold an interrupt line active, and then the tables above do not apply.

---

## What Is Not Known

- What a real P5020 answers for a block that is switched off. The manual says how the firmware switches a block off, by stopping its clock until the next reset, but not what an access then returns. For reserved registers it promises no value, and an address outside all windows is recorded as a "local access error"; a load that ends with an error raises a machine check in the core.[^absent]
- Whether the system reaches a usable state without any graphics card, for example for work over the serial port alone.
- The behavior with a missing Frame Manager, and with an interrupt controller whose feature register reports fewer sources than the kernel programs.
- The complete list for the X5000/40 and for every board other than the X5000/20.
- Which changes the emulator needed for kernel 54.57 besides the cache loop; they are not recorded in this knowledge base.

---

## References

- Boot logs of the emulated X5000 with the debug kernels 53.89, 54.30 and 54.57
- `kernel.debug` 53.89, `p5020sata.device` 54.69, `bootsd.resource` 54.5, `battclock.resource` 54.1, `p50x0_eth.device` 52.6: disassembly
- x5000-emu, `docs/os4-boot-chain.md` §2, §5.12, §6.4, §12; `docs/x5000-peripherals.md` §2 to §13; `docs/x5000-machine.md` §5.1, §9, §10.5, §12; `docs/limitations.md`
- Freescale, *e5500 Core Reference Manual*, Rev. 4
- NXP, *QorIQ P5020 Reference Manual*, P5020RM, Rev. 5
- A-EON Technology, *Cyrus Plus Motherboard Technical Reference Manual* 1.1.1

## See Also

- [AmigaOne X5000](../01_hardware/x5000/amigaone_x5000.md): the board and its blocks; [Programming the AmigaOne X5000](../14_driver_development/machine_x5000.md): their drivers, what the firmware leaves behind
- [Address Map](../01_hardware/x5000/address_map.md): the map at boot, register offsets, what the kernel reads
- [Interrupts and Timers](../01_hardware/x5000/interrupts_and_timers.md): the interrupt controller and the timers in detail
- [The Loader Contract](loader_contract.md): registers and structures at the entry of the loader and of the kernel
- [Kernel Cold Start](kernel_coldstart.md): the kernel phases named in the diagram
- [Kernel Register Use](../17_powerpc/kernel_register_use.md): special registers and privileged instructions
- [Firmware and Hardware by Release](../16_updates/firmware_and_hardware_by_release.md): what each release adds
- [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md): when the system stops after the boot
- [References: the test systems](../15_references/README.md#the-emulated-x5000-in-detail): devices that the emulated X5000 lacks

[^order]: Order of the first messages of each module in the serial log of the emulated X5000, debug kernel 53.89; the loader's accesses from its disassembly (x5000-emu, `docs/os4-boot-chain.md` §5.12). The Ethernet driver is loaded when the network stack opens its interface (`docs/x5000-peripherals.md` §10.2).
[^must]: CCSRBAR, bus clock, graphics card, boot disk: stops met on the emulator, x5000-emu, `docs/os4-boot-chain.md` §2.3 and `docs/x5000-machine.md` §10.5 and §12. Cache bits: loader 53.8, 0x01000D84 to 0x01000DEC, `docs/os4-boot-chain.md` §5.12. UART: `kernel.debug` 53.89, writer at 0x01019E78 with the test of bit 0x20 of the register at offset 5 at 0x0101A058, by our reading of the code; the emulator's model always reports an empty transmitter (`docs/limitations.md` §10). Interrupt controller: `kernel.debug` 53.89, 0x0101A400 to 0x0101A44C and 0x0101B2C0 to 0x0101B338; the loop without a limit is our reading, it was not provoked. The bits themselves agree with the manuals: L2CSR0 and L1CSR1 in the e5500 manual, sections 2.14.2 and 2.15.2, which also has the condition for the flush bit; that the L2 cache must therefore be on at this point is our conclusion. Transmitter bit, reset bit and spurious vector: P5020 manual, sections 17.5.11, 24.3.9 and 24.3.14; string instructions, which the e5500 does not have: e5500 manual, section 4.9.8. Time base: the wait at 0x0101B7FC compares the time base with a limit (`docs/x5000-peripherals.md` §4.4). String instructions: `docs/x5000-peripherals.md` §12; [Exceptions and Privilege](../17_powerpc/exceptions_and_privilege.md#instructions-that-the-kernel-emulates). PCI Express: `docs/limitations.md` §13.
[^may]: Runs of the emulator before the block concerned was modeled, with all register accesses logged: x5000-emu, `docs/x5000-peripherals.md` §2.5 (timers), §4.3 and §5.4 (I²C and clock chip), §6.5 (GPIO), §7.3 (SD controller, with the single bit that decides), §8.6 (USB), §9.3 (SATA; 11,052 ticks of 10 ms on the driver's counter), §10.2 (Ethernet), §12 (the untouched blocks). The ten seconds of `bootsd.resource` 54.9: time stamps 0.666 and 10.645 around the module in the log of the debug kernel 54.57, on an emulator without a card; where the time goes was not examined. The messages are quoted from the logs. Hardware: SD capability bit 0x01000000 and version register: P5020 manual, sections 15.3.17 and 27.3.8; bus of the clock chip and power button: board manual, table 5 and section 8.1.1.
[^newer]: Serial logs of the emulated X5000 with the debug kernels 54.30 and 54.57; none of the lines occurs in the log of 53.89. Source numbers: virtual IRQ minus 16, see [Interrupts and Timers](../01_hardware/x5000/interrupts_and_timers.md#three-numbers-for-one-interrupt). That 0xE0000000 with the attribute word 0xF000008E means physical address 0xF_E0000000, the window of chip select 0, is our conclusion from the address map of the firmware. The index register at the start of the window and the data register at + 0x8000: board manual, section 7.1. DMA channels and their interrupts: P5020 manual, section 20.3 and table 25-1.
[^versus]: Each row repeats the article in its last column, where the source is given. TLB entries: x5000-emu, `docs/os4-boot-chain.md` §2.2 and `docs/x5000-machine.md` §9.3. Platform cache: `docs/limitations.md` §1; meaning and reset value of the bits: P5020 manual, section 8.2.1. Alignment and alternate time base: e5500 manual, sections 4.9.7 and 2.8.6. Reserved registers and USB: P5020 manual, sections 2.6.3 and 16.1.2.
[^absent]: P5020 manual, sections 2.6.3 (reserved registers), 9.2.5 (local access error), 27.3.4 and 27.3.5 (device disable registers); e5500 manual, section 4.9.3.3 (errors on a load). The manual of the GPIO block, section 26.4, does promise zeros for its undefined addresses. GPIO directions: section 26.4.1.
[^others]: Sam460ex: [Sam460ex](../14_driver_development/machine_sam460ex.md#4-the-emulated-board-is-not-the-board). Pegasos II: [Pegasos II](../14_driver_development/machine_pegasos2.md#6-the-emulator-taken-for-the-board) and the log of its stand-in loader. Classic: [Programming a Classic Amiga](../14_driver_development/machine_classic.md#unknown-or-not-tested). The test systems: [References](../15_references/README.md#the-test-systems).
