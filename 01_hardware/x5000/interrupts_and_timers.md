[← Home](../../README.md) · [Hardware](../README.md) · [AmigaOne X5000](README.md)

# Interrupts and Timers of the X5000 — MPIC, Interrupt Numbers, Time Base, Decrementer

<!-- type: machine -->

> **Applies to**: AmigaOne X5000/20 with AmigaOS 4.1 FE, exec 53.89, timer.device 53.2; measured on the emulated board

## Overview

An **interrupt** is a signal with which a device stops the processor for a moment: the disk has finished, a network packet has arrived. A **timer** does the same after a certain time. The operating system needs both, interrupts to serve devices without asking them all the time, and timers to share the processor between tasks and to wake programs.

This article describes the hardware for it on the AmigaOne X5000: the controller that collects the interrupts of all devices, the numbers of its inputs, and the counters from which AmigaOS makes its time. What a driver or a program does with them is in [Interrupts and Timing on the X5000](../../14_driver_development/x5000_interrupts_and_timing.md).

The first thing that confuses everybody is the numbers. The SATA controller of the X5000 has the interrupt number 52, or 68, or 84, and all three are correct. The chip manual counts the internal sources, the interrupt controller counts all its inputs, and AmigaOS adds 16, because the numbers 0 to 15 belong to a chip that this machine does not have.

Time has a similar surprise. The board has eight hardware timers in the interrupt controller. The kernel programs all eight at start-up and never uses one. Everything runs on two counters of the CPU core: the time base tells the time, and the decrementer raises the alarm.

---

## The Interrupt Controller

The Multicore Programmable Interrupt Controller (MPIC) in the P5020 collects all device interrupts and presents one of them to the CPU.

```mermaid
flowchart LR
    EXT["External lines 0 to 11:<br/>PCIe INTB to INTD,<br/>power button, Ethernet PHYs"] --> M
    INT["Internal interrupts:<br/>PCIe INTA, SATA, USB,<br/>UART, SD, Ethernet"] --> M
    T["8 timers<br/>masked, not used"] -.-> M
    M["MPIC<br/>one vector and priority<br/>for each source"] -->|"exception 0x500"| C0["Core 0"]
    M -.->|"receives nothing"| C1["Core 1"]
```

The processor finds out which device it was by reading the **acknowledge register**, which returns the vector of the pending source with the highest priority. The kernel has programmed each vector to be equal to the source number. When the source has been served, the processor writes the **end-of-interrupt register**. If nothing is pending, the acknowledge register returns the **spurious vector**. It is 0xFFFF: the kernel writes this value to the spurious vector register at start-up. The registers for acknowledge, end of interrupt and task priority belong to the block of the calling core at CCSR offset 0x040000 (CCSR is the register window of the chip); their offsets are in [Address Map](address_map.md#interrupt-controller).[^handler]

A line is a level, not a pulse: as long as the cause is set in the device, the source is pending again after each end of interrupt. The power button is the exception on this board. Its input is programmed as a level like the others, but the board sends a low pulse of 1 ms.[^button]

The e5500 has no fixed exception vectors. "0x500" here, and 0x900 and 0x1000 further down, are offsets that the kernel itself chooses through the IVOR registers of the core; the table is in [Exceptions and Privilege](../../17_powerpc/exceptions_and_privilege.md#the-vectors-of-the-x5000). What the kernel does between the exception and the driver is in [From Device to Server](../../14_driver_development/x5000_interrupts_and_timing.md#from-device-to-server).

---

## Three Numbers for One Interrupt

| Numbering | Used by | SATA 1 | PCIe 1 INTA | Power button |
|---|---|---|---|---|
| Chip manual: "internal interrupt *n*" or "external IRQ *n*" | P5020 documentation | internal 52 | internal 24 | external 4 |
| MPIC source | kernel log, Linux device tree | 68 | 40 | 4 |
| **Virtual IRQ** | `AddIntServer()`, `MapInterrupt()` | **84** | **56** | **20** |

The numbers follow from each other:

```text
MPIC source  = n            for external IRQ 0 to 11
             = n + 16       for internal interrupt n
virtual IRQ  = MPIC source + 16
```

<img src="assets/interrupt_numbers.svg" width="960" alt="Four parallel rulers: SATA 1 is 52 in the manual, 68 at the MPIC and 84 as a virtual IRQ; PCIe 1 INTA is 24, 40 and 56; the power button is external 4, source 4 and virtual IRQ 20; virtual IRQs 0 to 15 have no hardware line">

*The three examples of the table on parallel rulers. Equal numbers on different rulers can mean different devices.*[^numbers]

52 is SATA 1 in the manual and the first pair of UARTs as a virtual IRQ. Virtual IRQs 16 to 263 stand for the MPIC sources 0 to 247, with gaps: the chip has the external sources 0 to 11, the internal ones 16 to 143, message registers at 176 to 183 and the sources for message signaled interrupts of PCI Express at 224 to 247. The numbers 0 to 15 are the interrupt levels of the old Paula chip and have no hardware here.

### Numbers of the X5000

This table is for reading logs. The number of a PCI card depends on its slot. Which server AmigaOS installs for a number is in [Servers of a Running System](../../14_driver_development/x5000_interrupts_and_timing.md#servers-of-a-running-system).[^devices]

| Virtual IRQ | MPIC source | Device |
|---|---|---|
| 17, 18, 19 | external 1, 2, 3 | PCIe 1 INTB, INTC, INTD. 19: also the transceiver chip (PHY) of the first Ethernet port. 17: that of the second. 18: also the mailbox of [Xena](xena_and_xorro.md#the-two-interrupts), without a server |
| 20 | external 4 | power button |
| 21, 22, 23 | external 5, 6, 7 | PCIe 2 INTB, INTC, INTD. 21: also the [supervisor chip](amigaone_x5000.md#the-supervisor), after the board manual; no server found |
| 32 | 16 | errors, collected: memory controllers, platform cache, on-chip bus, PCIe, Frame Manager and others |
| 52, 53 | 36, 37 | UART pairs 1 and 2 |
| 54, 55 | 38, 39 | I²C controllers 1 and 2, 3 and 4 |
| 56, 57 | 40, 41 | PCIe 1 and 2 INTA |
| 60, 61 | 44, 45 | USB 1 and 2 |
| 64 | 48 | SD card controller |
| 84, 85 | 68, 69 | SATA 1 and 2 |
| 112 | 96 | Ethernet (Frame Manager) |

The numbers in the table hold for both models. In the X5000/40 a second Frame Manager is added, with the virtual IRQ 113 (source 97). One number is missing there: 59 (source 43), INTA of PCI Express controller 4, which the P5040 does not have.[^p5040irq]

The chip joins the messages INTB to INTD with the pins of the external interrupts. Virtual IRQs 17, 18, 19 and 21 therefore have two users each; on 19 these are the PHY of the first Ethernet port and any card with INTD on controller 1.

---

## Priorities: All Sources Are Equal

On the classic Amiga, Paula had six fixed levels, and a disk interrupt could wait behind the serial port. Here every source has the same priority. The controller, not AmigaOS, decides which of two devices is served first, and its order is fixed: the external interrupts 0 to 11 come before the internal ones, and within each group the lower number wins.

The registers of a running system show it; bits are given as values, `1<<n`:[^mpic]

| Setting | Value | Meaning |
|---|---|---|
| Vector of source *n* | *n* | |
| Priority of every source | 8, of 0 to 15 | 15 is the highest, 0 blocks the source. With equal values no source can interrupt another one |
| External 0 to 9 | level, active low | the usual sense of PCI interrupts. 1 to 7 have devices, see [Numbers of the X5000](#numbers-of-the-x5000); the pins 0, 8 and 9 are unused on the board. The P5020 shares them with PCIe controllers 3 and 4, which this board does not use either; in the P5040 only 9 is shared, with controller 3 |
| External 10, 11 | level, active high | not usable as interrupts on this board: the pins are GPIO, and for such pins the chip manual demands "active high" |
| Destination | core 0 | the second core receives nothing |
| Task priority of the CPU | 0 | all priorities above 0 pass |
| Unmasked sources | 3, 4, 40, 44, 45, 68, 69, 96 | exactly those with a server |

The kernel initializes 248 sources; the log says `Hardware reports 195 interrupt sources`. The second number comes from the feature register of the controller. The manual of the P5020 gives its value as 0x00C30102, 195 in the field for the sources and two processor cores (the P5040 has 0x00DB0302: 219, and four cores), and the emulated controller returns the same in the logs of the kernels 53.89, 54.30 and 54.57. The number does not matter for the start: the kernel prints it and goes on with its own constant, 248, which reaches up to the last source for message signaled interrupts.

Before it programs the sources, the kernel resets the controller: it sets the reset bit (0x80000000) of the global configuration register and **waits until the bit reads as 0 again**. A controller model that stores the bit as a plain value stops the boot here, before the first line about interrupts. Then it writes 15 to the task priority register, programs sources and timers, and lowers the task priority to 0.

---

## Where Time Comes From

The processor core has two counters that run with the same clock. The **time base** counts up and tells what time it is. The **decrementer** counts down and raises an exception when it reaches zero; it wakes whatever has to happen next.

```mermaid
flowchart TD
    P["Platform clock / 32<br/>800 MHz / 32 = 25 MHz"] --> TB["Time base<br/>64 bits, counts up"]
    P --> DEC["Decrementer<br/>32 bits, counts down"]
    TB --> RE["System time, E-clock"]
    TB -->|"one bit, every 84 ms"| WD["Watchdog"]
    DEC -->|"exception 0x900"| H["AmigaOS: timer requests,<br/>task switch"]
    H -->|"load next deadline"| DEC
    WD -->|"exception 0x1000"| W["Kernel checks<br/>the decrementer"]
    W -->|"if stopped: load 50"| DEC
```

### Time Base

The time base is a 64-bit counter that runs all the time once the firmware has enabled it. One tick is 40 ns on the X5000/20. User programs can read it with `mftb` and `mftbu`. The E-clock of `timer.device` is the same counter, with a frequency of 25,000,000 there.[^timebase]

**The X5000/40 counts faster.** Its chip, the P5040, divides the platform clock by 16 instead of 32. With a platform clock of 800 MHz that makes 50 MHz and a tick of 20 ns; this is our calculation, not a measurement. All times in this article that are derived from ticks hold for the X5000/20 and are half as long there, unless the kernel computes them from the frequency. Kernel 53.89 always divides by 32, so on an X5000/40 its clock would run at the wrong speed; the change log of 54.28 names an own time base for this model.[^timebase40]

The kernel does not measure the frequency. It takes the bus frequency from the firmware, reads one register to learn the source, and divides by 32. The other source that the chip offers is an external clock input:

```text
[HAL_CalibrateTimer] Timebase clock select is Platform clock/32
[HAL_CalibrateTimer] U-Boot bus frequency reported as 800000000
```

On other machines the frequency is different: 33,333,333 on the emulated Pegasos II and 1,150,000,011 on the emulated Sam460ex.

### Decrementer

The decrementer counts down with the same clock and raises an exception when it reaches zero. AmigaOS uses it in "one shot" mode: after each exception the kernel loads the distance to the next event. There is only one such register for all of this, so the scheduler and all timer requests share it; [how they do that](../../14_driver_development/x5000_interrupts_and_timing.md#decrementer-one-register-for-everybody) is a matter of software.

That the exception has happened stands in the timer status register (TSR, SPR 336). It has the bits "watchdog enabled next", "watchdog interrupt" and "decrementer interrupt", with the mask 0xC8000000 for all three, and each is cleared by writing a 1.[^decrementer]

### The Watchdog Does Not Reboot a Hung Machine

The core has a watchdog. When it expires a second time without an answer, it can raise an interrupt at the MPIC, reset the core, or signal a reset request to the board. AmigaOS sets the reset action to "none" and enables only the interrupt. The selected tap goes from 0 to 1 once every 2^21 ticks, about 84 ms.

All of this is in one register, the timer control register (TCR, SPR 340). The kernel first writes 0x04000000 and then, when it sets up the watchdog, 0xCC140000. Decoded, with the bits as mask values:

| Field | Mask | Value | Meaning |
|---|---|---|---|
| WP, watchdog period | 0xC0000000 | 3 | together with WPEXT: bit 43 of the time base, counted from the most significant bit as the manual does |
| WRC, watchdog reset control | 0x30000000 | 0 | no reset when the watchdog expires twice |
| WIE, watchdog interrupt enable | 0x08000000 | 1 | watchdog exception, a critical interrupt |
| DIE, decrementer interrupt enable | 0x04000000 | 1 | decrementer exception |
| FP, FIE, FPEXT: fixed-interval timer | 0x03000000, 0x00800000, 0x0001E000 | 0 | off |
| ARE, auto-reload | 0x00400000 | 0 | off: the decrementer stops at 0, and the kernel reloads it by hand |
| WPEXT, extension of the period | 0x001E0000 | 10 | see WP |

The kernels 53.89 and 54.30 set this value. Kernel 54.57 logs 0x4C140000: the same settings with another watchdog period, bit 41 of the time base. [Kernel Register Use](../../17_powerpc/kernel_register_use.md#timer-registers-tcr-tsr-dec) lists all timer registers that the kernels access.

An emulated core therefore needs the decrementer without auto-reload, the watchdog interrupt with this period, and write-one-to-clear status bits. It needs no fixed-interval timer and no watchdog reset. The watchdog exception is a critical interrupt and arrives only while the bit CE (0x00020000) of the machine state register is set. Tasks run with it: a task on the emulated X5000 had the machine state 0x0002F030.

Each decrementer exception clears the watchdog status. If none happens for one to two periods, the watchdog exception comes. Its handler looks at the decrementer. If that has stopped at zero, it loads 50, two microseconds, and starts it again. So this watchdog repairs a lost timer interrupt, and by our reading of the code that is all it does.[^watchdog]

### Timers That Are Not Used

The MPIC has two groups of four timers with 31 bits. They count down with half the platform clock divided by 8, unless software selects another ratio: 50 MHz on the X5000. The kernel gives them a count and a vector and leaves them masked, and nothing touched them later in the trace of a complete boot. The fixed-interval timer of the core is off.[^unused]

---

## What Is Not Known

- Which time base frequency an X5000/40 reports, and which servers AmigaOS installs on it. The numbers of the chip are known, a log of this model was not available.

---

## References

- Boot log and registers of the emulated X5000, exec 53.89 debug kernel
- `kernel.debug` 53.89, disassembly
- x5000-emu, `docs/x5000-peripherals.md` §2
- NXP, *QorIQ P5020 Reference Manual*, P5020RM, Rev. 5: chapters 24 (MPIC), 25 (interrupt assignments), 28 (time base clock); see [Sources](../../15_references/sources.md)
- NXP, *QorIQ P5040 Reference Manual*, P5040RM, Rev. 3: chapter 24 (interrupt assignments)
- A-EON Technology, *Cyrus Plus Motherboard Technical Reference Manual*, version 1.1.1: section 4.4, external interrupts
- Freescale, *e5500 Core Reference Manual*, Rev. 4, and *EREF*, Rev. 1: timer registers, exceptions

## See Also

- [Interrupts and Timing on the X5000](../../14_driver_development/x5000_interrupts_and_timing.md): from the exception to the server of a driver, rules, choosing a time source
- [Interrupts and Exceptions](../../03_exec/interrupts_and_exceptions.md): servers, soft interrupts and traps on all machines
- [timer.device](../../09_devices/timer_device.md): how a program waits and measures time
- [Tasks and Scheduling](../../03_exec/tasks_and_scheduling.md): quantum and task switch
- [Address Map](address_map.md): register offsets of the MPIC
- [Exceptions and Privilege](../../17_powerpc/exceptions_and_privilege.md#the-vectors-of-the-x5000): how the kernel chooses the offsets 0x500, 0x900 and 0x1000
- [What AmigaOS 4 Expects of the Hardware](../../02_boot/what_the_system_needs.md): which of these registers must answer for the system to start
- [PCI Express on the X5000](pcie.md): how card interrupts reach the MPIC
- [PowerPC for AmigaOS 4](../../17_powerpc/powerpc_for_os4.md): the CPU side
- [AmigaOne X5000](amigaone_x5000.md): the devices behind the lines

[^handler]: Disassembly of `kernel.debug` 53.89: acknowledge at 0x0101B2C0, end of interrupt at 0x0101B23C. The value 0xFFFF is stored and written to the register in the set-up function at 0x0101A2E0. These are link addresses; for the address in a running system see [Relocation](../../02_boot/kicklayout_and_loader.md#relocation). The registers and their effects: P5020 manual, sections 24.3.6, 24.3.7, 24.3.14 and 24.4.1.2; 0xFFFF is also the spurious vector after a reset.
[^button]: Board manual, table 4 (level, active low) and section 8.1.1 (pulse).
[^numbers]: Internal and external numbers: P5020 manual, section 25.2, and board manual, table 4. The MPIC source counts the register sets of 0x20 bytes from offset 0x050000 on; which ones exist is in the memory map in section 24.3. Virtual IRQs: X5000/20; x5000-emu, `docs/x5000-peripherals.md` §2.1.
[^p5040irq]: P5040 manual, tables 24-1 to 24-3, compared with tables 25-1 to 25-3 of the P5020 manual: internal interrupts 27 and 81.
[^devices]: P5020 manual, tables 25-1 (internal), 25-2 (collected errors) and 25-3 (INTB to INTD); board manual, table 4 (external); x5000-emu, `docs/x5000-peripherals.md` §2.2 to §2.4. No driver uses the number of the SD card controller.
[^mpic]: Values read on the emulated X5000. Order of equal priorities: P5020 manual, section 24.4.1.2.2; feature register: 24.3.8; polarity of GPIO pins: 3.5.6; pins shared with PCIe: 25.3; reset bit: 24.3.9. The use of the pins: board manual, table 4. Reset of the controller and the order of the writes: `kernel.debug` 53.89, 0x0101A2E0 to 0x0101A760.
[^timebase40]: Dividers: P5040 manual, section 27.3.16; P5020 manual, section 28.3.16; the same numbers in `config_mpc85xx.h` of U-Boot. Platform clock of 800 MHz from the system clock of 100 MHz and the multiplier 8: board file and configuration word cited in x5000-emu, `docs/x5000-peripherals.md` §11.1. Change log entry: [Kernel and DOS History](../../16_updates/kernel_dos_history.md).
[^timebase]: Clock source and enable bit: P5020 manual, sections 28.3.15 and 28.3.16. Over one second the difference of `ReadEClock()` agreed with that of the time base to within 600 ticks, 24 microseconds, in two runs on the emulated X5000.
[^decrementer]: `kernel.debug` 53.89, 0x01003B40 to 0x01003BB0; the status write is at 0x01003B74. Bits of the register: EREF, section 4.7.2.
[^watchdog]: The timer control register is 0xCC140000 in the running system, and the boot log has both writes: `[HAL_SetupMachineEvents] TCR: 0x00000000, setting to 0x04000000` and `[HAL_SetupWatchdog] Done, tcr set up as 0xCC140000`, with `Watchdog selected bit 43 for time period` between them. Field layout: EREF Rev. 1, section 4.7.1, to which the e5500 manual refers. What the second expiry can do: P5020 manual, section 7.3.6.1. Handler: `kernel.debug` 53.89, 0x0100E824 to 0x0100E854. Machine state of a task: read in a program on the emulated X5000, exec 54.30.
[^unused]: x5000-emu, `docs/x5000-peripherals.md` §2.5. Clock of the timers: P5020 manual, section 24.3.20; the kernel does not write that register. In the running system the timers were counting and masked.
