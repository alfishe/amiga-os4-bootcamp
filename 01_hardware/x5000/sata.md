[← Home](../../README.md) · [Hardware](../README.md) · [AmigaOne X5000](README.md)

# SATA on the X5000 — Two Freescale Controllers, Their Registers and Command Slots

<!-- type: machine -->

> **Applies to**: AmigaOne X5000/20 (P5020) and X5000/40 (P5040). Statements about AmigaOS: `p5020sata.device` 54.69 and `p50x0sata.device` 54.79. Behavior was observed on the emulated X5000 unless another source is named

## Overview

Hard disks, SSDs and DVD drives are connected to the AmigaOne X5000 by Serial ATA (SATA), the same cable and plug as in a PC. The board has two SATA ports. The controllers behind them are not a chip on the board: they are part of the processor chip, the P5020 or P5040, and each serves exactly one port.

The controller moves data between the drive and memory on its own (direct memory access, DMA). Software describes a command in memory, tells the controller where it lies, and gets an interrupt when it is done. The processor does not touch the data.

What surprises people who come from the PC is the programming interface. PCs use a standard called AHCI, so that one driver fits the controllers of all makers. The P5020 contains **Freescale's own design, not AHCI**, and it does not appear on the PCI bus. It needs a driver written for it. AmigaOS has one, as have Linux and the firmware U-Boot.[^intro]

This article describes the hardware. The driver and what a program sees of it are in [Block Storage](../../09_devices/block_storage.md), how to choose and prepare a disk in [Disks and Partitions](../../09_devices/disks_and_partitions.md).

---

## At a Glance

| Property | Value |
|---|---|
| Ports | 2 on the board, "SATA 0" and "SATA 1"; one drive each |
| Speed | 1.5 or 3.0 Gbit/s (SATA 2). A 6 Gbit/s drive runs at 3.0 |
| Upper limit for data | 300 MB/s per port, before the overhead of the protocol |
| Command slots | 16 per controller |
| Native command queuing (NCQ) | supported by the controller |
| Port multiplier | supported by the controller; use under AmigaOS not tried |
| Optical drives (ATAPI) | yes |
| Registers | 0xFE220000 and 0xFE221000, **little-endian** |
| Interrupts | virtual IRQ 84 and 85 |
| Lanes | 16 and 17 of the chip's serial lanes, direct to the connectors |
| Disk LED | header P10, driven by GPIO 5; software switches it, not the controller |
| Drivers | `p5020sata.device`, from FE Update 2 `p50x0sata.device` |

The sources are in the note.[^glance]

The 300 MB/s follow from the coding of the line: ten bits carry one byte. No measured speed of a real X5000 is known to this knowledge base.

---

## Where It Sits

```mermaid
flowchart LR
    subgraph SOC["P5020"]
        CORE["cores"] ---|"registers"| S1["SATA 1<br/>0xFE220000"]
        CORE ---|"registers"| S2["SATA 2<br/>0xFE221000"]
        S1 & S2 ---|"DMA"| MEM["memory controllers"]
        S1 & S2 -->|"internal 52, 53"| PIC["interrupt controller"]
        GPIO["GPIO 5"]
    end
    S1 ---|"lane 16"| P0["port SATA 0"]
    S2 ---|"lane 17"| P1["port SATA 1"]
    MEM --- RAM["DDR3"]
    GPIO --> LED["disk LED, P10"]
```

*The controllers share nothing but the chip: two register blocks, two interrupts, two lanes.*[^where]

The names are counted differently. The chip documentation starts at 1, the board, the firmware and the driver start at 0. Port "SATA 0" of the board is served by controller SATA 1 of the chip, by the task `Port 0` of the driver and by virtual IRQ 84. The connector follows from the serial lanes: lane 16 leads to "SATA 0" on the board and belongs to SATA 1 in the chip.

Unlike all PCI Express cards behind the switch, the disks do not share their way with other devices. A PCI card with a SATA controller on it works too if a driver for it exists; the drivers of the family `sii*ide.device` are part of AmigaOS, but [some installations do not load them](../../15_references/module_versions.md).

---

## How a Command Runs

The driver keeps three structures in memory for each controller. The controller finds them by physical addresses, one from the other:

<img src="assets/sata_command_chain.svg" width="960" alt="Register CHBA points to the command header table with 16 entries of 16 bytes. Entry 1 points to a command descriptor with the command for the drive at 0x00, the answer of the drive at 0x20, the ATAPI packet at 0x40 and the list of memory pieces from 0x60. Two entries of the list point to two pieces of the data buffer">

*Register, table, descriptor, data. A list entry is needed for each piece of the buffer that is contiguous in physical memory.*[^chain]

1. **Command header table.** 16 entries of 16 bytes, one per slot. Register CHBA holds its address. An entry contains the address of the descriptor, the length of the command block and of the list, the number of bytes to transfer, and flags.
2. **Command descriptor.** The command as the drive gets it (32 bytes), room for the drive's answer (32 bytes), the packet for an optical drive (16 bytes), and the list of memory pieces.
3. **List of memory pieces.** 16 entries fit into the descriptor. The last one can point to a further list if a buffer is scattered more widely.

All fields are little-endian; the data are bytes in the order of the disk. [Block Storage](../../09_devices/block_storage.md#what-the-controller-reads-from-memory) has the offsets and an example from a trace.

```mermaid
sequenceDiagram
    participant D as Driver
    participant M as Memory
    participant C as SATA controller
    participant H as Drive
    D->>M: descriptor and header of slot n
    D->>C: CQPMP, then CQR: bit n = 1
    C->>M: read header, descriptor
    C->>H: command
    H->>C: data (read) or ready for data (write)
    C->>M: DMA into the buffer
    H->>C: status
    C->>M: write the answer into the descriptor
    C->>D: CCR: bit n = 1, interrupt
    D->>C: clear bit n in CCR and the event in HStatus
```

*For one command the driver touches only a few registers: CQPMP and CQR to start it, CCR and HStatus to acknowledge it.*[^issue]

If the drive reports an error, the controller sets the bit in CER instead, marks the drive in DER and **stops the queue** for this drive. All other commands of this drive, waiting or already sent, count as aborted and have to be started again once the driver has cleared the error.[^errors]

---

## Registers

The offsets are relative to 0xFE220000 or 0xFE221000. Every register in the table has 32 bits and is little-endian. A store by a big-endian program therefore has to swap the bytes: the driver's message `CHBA = 0x2400000` belongs to a store of 0x00004002.

| Address | Name | R/W | Reset | Description |
|---|---|---|---|---|
| 0x000 | CQR | R/W | 0 | command queue: write bit *n* to start slot *n* |
| 0x008 | CAR | R | 0 | command active: sent to the drive, not finished |
| 0x010 | CCR | R, clear with 1 | 0 | command completed |
| 0x018 | CER | R, clear with 1 | 0 | command ended with an error |
| 0x020 | DER | R, clear with 1 | 0 | drive with an error, one bit for each port of a multiplier |
| 0x024 | CHBA | R/W | 0 | physical address of the command header table |
| 0x028 | HStatus | R, events clear with 1 | 0x20000000 | host status, see below |
| 0x02C | HControl | mixed | 0x00000100 | host control, see below |
| 0x030 | CQPMP | R/W | 0 | port of the multiplier for the next command |
| 0x034 | SIG | R | 0xFFFFFFFF | signature of the drive: 0x00000101 disk, 0xEB140101 optical drive |
| 0x038 | ICC | R/W | 0x01000000 | interrupt coalescing: number of commands (bits 28 to 24) and time after which an interrupt comes |
| 0x100 | SStatus | R | 0 | state of the link |
| 0x104 | SError | R, clear with 1 | 0 | errors of the link |
| 0x108 | SControl | R/W | 0x00000300 | speed limit, reset, power saving of the link |
| 0x10C | SNotification | R, clear with 1 | 0 | messages of the drive, for example a new disc |

The registers from 0x140 on set up transport and link layer; nothing here depends on them. The last one, the priority register at 0x410, is the only big-endian register of the block.[^regs]

**HStatus and HControl** have the same layout in their lowest bits. A bit in HStatus reports an event, the same bit in HControl allows it to raise the interrupt. Bits are given as values, `1<<n`:

| Bit | HStatus | HControl |
|---|---|---|
| 31 | controller is online | 1: go online, resets the link |
| 30 | going offline | read-only: waits for the running command before it goes offline. Linux writes the bit and calls it "force offline" |
| 12 | length of the data did not match the descriptor | |
| 10 | | watch the caches when reading the command header |
| 5 | fatal error | interrupt on it |
| 4 | link came up or went down | interrupt on it |
| 3 | signature of a drive arrived | interrupt on it |
| 2 | notification of the drive | interrupt on it |
| 1 | error of one drive | interrupt on it |
| 0 | command completed | interrupt on it |

The table lists the bits that matter here; an empty cell does not mean that the bit is unused. At the end of its set-up the AmigaOS driver sets the lowest six bits (0x3F) and leaves the others as they are; this allows all six events.[^bits]

---

## Finding a Drive

```mermaid
stateDiagram-v2
    [*] --> Offline
    Offline --> Waiting: HControl bit 31 = 1
    Waiting --> Link: drive answers, HStatus bit 4
    Waiting --> Empty: no answer in 500 ms
    Link --> Ready: signature arrives, HStatus bit 3
    Ready --> Offline: reset after an error
    Empty --> Offline: next attempt
```

The driver of AmigaOS makes this sequence itself and does not rely on the firmware. In a boot log it looks like this for a disk at port 0 and an empty port 1:

```text
6ata0: SATA max UDMA/133 irq 84
6ata0: SATA link up 3.0 Gbps (SStatus 123 SControl 0)
6ata1: SATA max UDMA/133 irq 85
6ata1: SATA link down (SStatus 0 SControl 0)
```

Read SStatus from the right, digit by digit: 3 means that a drive is there and the link works, 2 is the speed (1 = 1.5 Gbit/s, 2 = 3.0 Gbit/s), 1 says that the link is not in a power saving mode. `UDMA/133` is only an old name for a mode of the ATA command set and says nothing about the speed.[^detect]

An empty port costs little time. A port whose controller answers nothing at all costs much more: the driver tries again with waits of 9.5, 9.5 and 34.5 seconds, limits the speed, and tries once more. This was seen in an emulator without a SATA controller and took nearly two minutes for both ports.

---

## Particular Points

**Length of data from optical drives.** The controller compares the number of bytes received with the number in the header. Optical drives may return less than asked for. The version of the controller in the P5020 reports that as an error (HStatus bit 12), although nothing is wrong. Freescale published a workaround for Linux in 2012; the same steps are in `p5020sata.device` 54.69. `p50x0sata.device` 54.79 corrects a wrong queue length for optical drives in addition.[^dlm]

**Caches.** Three switches make the controller look into the caches of the processor: bit 10 in HControl for the header, a flag in the header for the descriptor, and a flag in each list entry for the data.[^snoop] A driver still has to pair `StartDMA()` and `EndDMA()`; see [Block Storage](../../09_devices/block_storage.md#what-the-controller-reads-from-memory).

**One command at a time.** The hardware can work on 16 commands. The AmigaOS driver 54.69 was only seen to start one after the other, on an emulated disk that does not offer NCQ.

**The disk LED** shows what the driver does, not what the controller does. A system without this driver, for example one that starts from USB, leaves it dark.

---

## Compared with Other Machines

| Machine | Controller for disks | Interface | Found by |
|---|---|---|---|
| **X5000** | 2 in the processor chip | Freescale | fixed address |
| X1000 | in the SB600 south bridge | on PCI | PCI scan |
| Sam460ex | in the processor chip | its own, with a separate DMA controller | fixed address |
| Pegasos II | IDE in the south bridge | IDE | PCI scan |
| PC | in the chip set | AHCI | PCI scan |

The details of the others are in [AmigaOne X1000](../x1000/amigaone_x1000.md), [Sam460ex](../sam460ex/sam460ex.md) and [Pegasos II](../pegasos2/pegasos2.md).

---

## What Is Not Known

- The speed that a real X5000 reaches with an SSD.
- Whether the AmigaOS drivers use NCQ and port multipliers with real drives. Both appear in the messages inside `p5020sata.device`.
- Whether a drive may be connected while the machine runs. The controller supports it; for the board and AmigaOS no statement was found.

---

## References

- NXP, *QorIQ P5020 Reference Manual*, P5020RM, Rev. 5, June 2016, chapter 21, "SATA Controller" ([product page](https://www.nxp.com/products/P5020), download with an account)
- NXP, *QorIQ P5040 Reference Manual*, P5040RM, Rev. 3, June 2016 ([product page](https://www.nxp.com/products/P5040), download with an account), chapter 19
- Freescale, *P5020 QorIQ Integrated Processor* data sheet, Rev. 1, section 2.20.8, "Serial ATA"
- A-EON Technology, *Cyrus Plus Motherboard Technical Reference Manual*, version 1.1.1 ([online viewer](https://www.manualslib.com/manual/1379947/A-Eon-Amigaone-X5000.html))
- Linux, [`drivers/ata/sata_fsl.c`](https://github.com/torvalds/linux/blob/master/drivers/ata/sata_fsl.c)
- x5000-emu, `docs/x5000-peripherals.md` §9

## See Also

- [Block Storage](../../09_devices/block_storage.md): commands, cache and the inside of the SATA driver
- [Writing a Block Device Driver](../../14_driver_development/block_device_driver.md)
- [Programming the AmigaOne X5000](../../14_driver_development/machine_x5000.md): the driver of each block
- [Interrupts and Timers](interrupts_and_timers.md): the numbers 84 and 85
- [Address Map](address_map.md): the register window of the chip

[^intro]: Number and version of the controllers: P5020 data sheet, features on page 1. Register interface: Linux `sata_fsl.c`, which serves the P5020 (`fsl,pq-sata-v2`), and the accesses of the AmigaOS driver on the emulated X5000. The board: Technical Reference Manual, figure 1.
[^glance]: Speeds: P5020 data sheet, 2.20.8, which gives electrical limits for 1.5 and 3.0 Gbit/s only. Slots, NCQ, port multiplier, ATAPI, both speeds: P5020 manual, sections 21.2 and 21.4; the same limits in `sata_fsl.c`. Lanes and LED header: Technical Reference Manual, tables 2, 3 and 19. LED and interrupts: disassembly of `p5020sata.device` 54.69. 300 MB/s: our calculation.
[^where]: Technical Reference Manual, figure 1 and table 2; internal interrupts: P5020 manual, table 25-1; addresses and virtual IRQ from `p5020sata.device` 54.69 at 0x01000EC4 to 0x01000EF0. Lanes of the controllers: P5020 manual, table 3-14.
[^chain]: P5020 manual, section 21.4 with figures 21-2 and 21-3; `sata_fsl.c`; layout written by the AmigaOS driver: x5000-emu, `docs/x5000-peripherals.md` §9.6.1. 63 entries for a descriptor in Linux and in the AmigaOS driver.
[^issue]: `p5020sata.device` 54.69 at 0x01005454 to 0x01005474 (start), 0x01006A4C and 0x010069A4 (acknowledge); P5020 manual, section 21.4.
[^snoop]: P5020 manual, section 21.3.8 and tables 21-4 and 21-9.
[^errors]: P5020 manual, sections 21.3.1 to 21.3.5.
[^regs]: P5020 manual, section 21.3; the P5040 manual, section 19.3, has the same registers. The offsets agree with those of `sata_fsl.c` and with the accesses of the AmigaOS driver. The byte swap: message and logged store on the emulated X5000.
[^bits]: P5020 manual, sections 21.3.7 and 21.3.8; the writing of bit 30 in `sata_fsl.c`. Setting the six bits: `p5020sata.device` 54.69 at 0x01005358 to 0x01005368; the same in `sata_fsl_thaw()`.
[^detect]: Log lines from the emulated X5000 with kernel 54.57. Meaning of the digits: P5020 manual, section 21.3.12. Waits: log of `p5020sata.device` 54.69 on the emulator before it had a SATA controller, x5000-emu, `docs/x5000-peripherals.md` §9.3.
[^dlm]: Linux: [message of 4 September 2012](https://lkml.iu.edu/1209.0/00781.html). AmigaOS: `p5020sata.device` 54.69 at 0x010068F4 to 0x01006A24. 54.79: ChangeLog of FE Update 2, see [Drivers and Network History](../../16_updates/drivers_network_history.md).
