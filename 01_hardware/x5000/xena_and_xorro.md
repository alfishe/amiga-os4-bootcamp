[← Home](../../README.md) · [Hardware](../README.md) · [AmigaOne X5000](README.md)

# Xena and Xorro — The XMOS Coprocessor of the X5000, Its Mailbox and Its Slot

<!-- type: machine -->

> **Applies to**: AmigaOne X5000, board "Cyrus Plus", after its Technical Reference Manual 1.1.1 of July 2014. Statements about AmigaOS: kernels 53.89, 54.30 and 54.57. Nothing here was measured on a board

## Overview

Every AmigaOne X5000 has a second, independent computer on its board: a microcontroller from the company XMOS, called **Xena**. It has its own memory and its own clock, and it runs its own programs. It does not run AmigaOS programs and does not make AmigaOS faster. Its strength is input and output: a program in Xena switches and reads pins with a precision of nanoseconds, which no task under a multitasking system can do.

Most of these pins lead to **Xorro**, a slot made for this chip. A card in it can be very simple, for example a few connectors and a level converter, because the "interface chip" is a program in Xena. A serial port, an SD card reader, a sound output or a controller for LED strips differ only in the program and the wiring.

Xena starts empty. After power-on it waits until the main processor, a debugger or a flash chip on the board gives it a program. AmigaOS ships none. Up to kernel 54.30 programs could not even reach the mailbox between the two processors, because the kernel gave its addresses no place in the memory map; 54.57 does.[^state]

The [AmigaOne X1000](../x1000/amigaone_x1000.md#xena-and-xorro) has the same chip and the same slot, but connects them to the processor in another way. Programs for one machine therefore need changes for the other. What AmigaOS offers to programs is in [Programming the AmigaOne X5000](../../14_driver_development/machine_x5000.md#xena).

---

## At a Glance

| Property | Value |
|---|---|
| Chip | XMOS XS1-L16A-128, formerly named XS1-L2; package with 124 pins |
| Processors | 2 tiles ("Xcore 0" and "Xcore 1") with up to 8 hardware threads each |
| Clock | 500 MHz, from a 25 MHz oscillator multiplied by 20 |
| Speed | 500 MIPS for each tile, shared by its threads |
| Memory | 64 KB for each tile, for code and data together; no cache, no external memory |
| One-time programmable memory | 8 KB for each tile |
| Way to the main processor | mailbox with shared memory in the board logic (CPLD) |
| Interrupts | one line in each direction |
| Loading a program | JTAG through the CPLD, a debugger at a header, or an SPI flash chip on the board |
| Slot | Xorro, 98 contacts, 3.3 V signals |
| Status of the chip | no longer made |

The sources are in the note.[^glance]

---

## How It Is Connected

```mermaid
flowchart LR
    subgraph CPU["P5020"]
        LB["local bus,<br/>chip select 0"]
        IRQ["external interrupt 2"]
        SPI["SPI, GPIO 28 and 29"]
        U0["UART 1"]
    end
    subgraph CPLD["Board logic (CPLD)"]
        MB["mailbox and<br/>shared memory"]
        JT["JTAG and reset<br/>registers"]
    end
    subgraph XENA["Xena"]
        X1["Xcore 1"]
        X0["Xcore 0"]
    end
    LB --- MB
    LB --- JT
    MB ---|"16 data lines"| X1
    MB --> IRQ
    JT --> XENA
    SPI --- FL["SPI flash"]
    FL --- X0
    U0 --- HZ["header H7"]
    HZ --- X0
    X1 ---|"pins"| XO["Xorro slot"]
    X0 ---|"pins, links"| XO
```

*Four ways lead from the main processor to Xena: the mailbox for data, JTAG for programs, the flash chip for a program at power-on, and a serial line for slow or simple traffic.*[^wiring]

The CPLD, a programmable logic chip of the type Lattice MachXO2-2000, sits between the two processors. On the X1000 Xena was wired to the local bus of the processor directly, and its weak output drivers could not follow: a developer reports that transfers from Xena to the processor worked only with the slowest timing and half the clock. On the X5000 the CPLD drives the bus, and Xena talks only to the CPLD.[^x1000bus]

---

## Inside the Chip

A thread of Xena is not a task that a scheduler switches. The hardware issues one instruction of each active thread in turn, so a program knows how long each piece of it takes. Up to four threads get 125 MIPS each. With more, the 500 MIPS of the tile are divided:

| Active threads on a tile | 1 to 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|
| Least MIPS for each | 125 | 100 | 83 | 71 | 63 |

- **Ports** are groups of 1, 4, 8 or 16 pins that a thread reads or writes with one instruction. A port takes its timing from a clock block, so that data and clock on the pins stay in step. Several ports share the same pins; a narrow port that is switched on takes its pins away from a wider one.
- **Channels** carry data between threads, also across the two tiles. A small buffer takes at least one word of 32 bits; when it is full, a write waits until the other side reads.
- **Links** extend channels to other XMOS chips, for example on a Xorro card.
- **Timers** count in steps of 10 ns.

**Events take the place of interrupts.** A thread names the pins, timers and channels it cares about and stops. As soon as one of them is ready, the hardware continues the thread at the code meant for it, without saving registers, because the thread was not doing anything else. Classic interrupts, which break into running code, exist as well. They cost the predictable timing and are the exception.[^chip]

### How It Is Programmed

XMOS programs are written in C, C++, assembler or **XC**, a C dialect with words for the hardware: `par` starts threads, `select` waits for several events, `<:` and `:>` write to and read from ports and channels. The XC compiler refuses programs in which one thread changes a variable that another one uses at the same time, and a separate tool, the timing analyzer, checks at compile time whether a piece of code meets its deadline. In C and assembler the programmer has to take care of shared variables.

The tools run on Windows, Linux and Mac OS X, not on AmigaOS. Program and data of a tile must fit into its 64 KB, so Xena is a place for drivers and signal generators and not for applications.[^program]

---

## The Mailbox

Two processors with different clocks exchange data through memory that both can reach. In the X5000 this memory lies in the CPLD, together with a few registers.

Neither side sees the CPLD as ordinary memory. Both use two steps: write the number of a register or memory word to the **index register**, then read or write the **data register**. While the shared memory is accessed, the index moves on by itself, so a block needs only one index.

<img src="assets/xena_mailbox.svg" width="960" alt="On the left the window of the local bus with the index register at offset 0x0000 and the data register at 0x8000. In the middle the address space of the CPLD with identification, mailbox, JTAG and board status registers and the shared memory from 0x8000 to 0x8FFF. On the right Xcore 1, which selects index or data with one pin. Arrows show the two interrupt directions">

*Both processors reach the mailbox and the shared memory through an index and a data register of their own. The registers in the dashed boxes are listed for the CPU only.*[^mailbox]

For the main processor the window is chip select 0 of the local bus at physical address 0xF_E0000000, 16 bits wide:

| Offset in the window | Name | R/W | Description |
|---|---|---|---|
| 0x0000 | index | W | number of the register or memory word |
| 0x8000 | data | R/W | the register or word that the index selects |

The words need no swapping: XTools reads the signature 0xDEAD with an ordinary 16-bit load of the big-endian processor.[^order]

Do not confuse the two uses of the number 0x8000. In the window it is the place of the data register; as an index it is the first word of the shared memory.

### Registers of the CPLD

The register numbers are values for the index, not addresses.

| Index | Name | R/W | For Xena too | Description |
|---|---|---|---|---|
| 0x0000, 0x0001 | SIG1, SIG2 | R | yes | signature: 0xDEAD, 0xBEEF |
| 0x0002 | HWREV | R | yes | hardware revision |
| 0x0004 | IA_LBALIVE | R | no | 1: the local bus works |
| 0x0005 | MBC2X | R/W | yes | mailbox from the CPU to Xena |
| 0x0006 | MBX2C | R | yes | mailbox from Xena to the CPU |
| 0x000C | XDEBUG | mixed | no | reset and debug line of Xena, see below |
| 0x000D | XJTAG | mixed | no | JTAG lines of Xena, see below |
| 0x0010 | FAN_TACHO1 | R | no | processor fan, revolutions per second; read it several times, a single value may be wrong |
| 0x0011, 0x0012 | VID_CA_CB2, VID_PL2 | R | no | voltage codes, X5000/40 only |
| 0x0013 | PEX_SIG | R | no | which PCI Express slots hold a card; wake line |
| 0x0020 | ETH2STATE | R | no | 1: two Ethernet transceivers fitted |
| 0x0021 to 0x0024 | DATE_LB, DATE_UB, TIME_LB, TIME_UB | R | no | build date and time of the CPLD, decimal digits |
| 0x0030, 0x0031 | SCR1, SCR2 | R/W | yes | free for tests; Xena's list calls them XSCR1 and XSCR2, and whether both sides share them is not said |
| 0x8000 to 0x8FFF | RAM | R/W | yes | shared memory, words of 16 bits |

The manual gives the size of the memory as "16 bits wide, 4kbytes", its block diagram as 4096 x 16. The index range has 4096 numbers, and that makes 8 KiB if each one selects a word of 16 bits. We take the diagram to be right; it was not tried.[^registers]

### The Two Interrupts

- **CPU to Xena.** After the main processor has written its data, Xena gets a signal on its pin P1F, for which a thread can wait.
- **Xena to CPU.** Xena writes to MBX2C, and the CPLD raises **external interrupt 2** of the P5020, virtual IRQ 18 under AmigaOS. The interrupt line INTC of PCI Express controller 1 has the same number, so a server has to share it; see [Interrupts and Timers](interrupts_and_timers.md#numbers-of-the-x5000).[^irq]

The table of Xena's side in the manual marks MBX2C as read-only, although Xena is the one that writes it. That looks like a copy of the table for the CPU.

---

## Giving Xena a Program

Jumper JP5 selects the way at power-on, and the chip follows two of its mode pins:

```mermaid
flowchart TD
    P["Power-on or reset"] --> J{"JP5 fitted?"}
    J -->|"no"| W["Xena waits for JTAG"]
    W --> A["CPU: registers XDEBUG and XJTAG"]
    W --> B["XTAG debugger at its header"]
    J -->|"yes"| F["Xcore 0 reads the SPI flash<br/>and starts Xcore 1"]
    A --> R["program runs"]
    B --> R
    F --> R
```

**JTAG by the CPU.** The main processor moves the JTAG lines bit by bit. The loaded program lives in the memory of Xena and is gone after a reset. In the chip, each tile puts two controllers into the JTAG chain directly after a reset, one for testing the pins and one that reaches memory, switch and one-time memory. For Xena that makes four.[^jtag]

The second controller contains a switch of its own: it connects the chain either to the core or to the interconnect of the tile, or to neither. Behind it lie registers, for example one that lets the core enter its debug state, eight registers for the conversation with a debugger, and copies of the program counter of all eight threads. A tile can thus be watched while it runs.

| Bit | XDEBUG (index 0x000C) | XJTAG (index 0x000D) |
|---|---|---|
| 0 | RESET#, R/W | TCK, R/W |
| 1 | DEBUG in, R | TMS, R/W |
| 2 | DEBUG out, R/W | TDI, R/W |
| 3 | DEBUG output enable, R/W | TDO, R |
| 6 | Xorro card present, R | |
| 7 | debugger connected, R | TRST#, R/W |

A Xorro card with JTAG devices of its own is inserted into the chain **before** Xena as soon as it pulls the line PRESENT# low. Software then has to count the devices and cannot assume that Xena is the first.

**Debugger.** If an XTAG adapter of XMOS is plugged in, the CPLD releases most of its pins and leaves the control of Xena to it. It still leads the JTAG chain through a Xorro card.

**Flash chip.** This way is new on the X5000. The flash is connected either to the SPI controller of the P5020, which writes it, or to Xena, which starts from it. Two GPIO pins of the P5020 belong to it: 28 and 29. The manual contradicts itself on their roles. Its tables call pin 28 the input that reads the jumper and pin 29 the output that switches the flash to the CPU. Its text and both block diagrams have it the other way round. The tables are right. The manual of the P5020 puts GPIO 28 and 29 on the pins of the external interrupts 10 and 11, and for these the board manual names the jumper as input and the switch as output. The firmware sets the directions accordingly.[^boot]

Xcore 0 expects a simple image at address 0 of the flash: the length in words, the program, and a checksum (CRC-32), each 32-bit number with its lowest byte first. The value 0x0D15AB1E in place of the checksum switches the check off. It copies the program to the start of its memory and jumps there. The clock is slow, about 2.5 MHz, so 64 KB take about 0.2 seconds. **The bits of each byte come lowest first**, the reverse of what most tools for flash chips write.

**Do not experiment with the one-time memory.** It can be written over JTAG and by a program running in Xena, and only once. One of its bits switches off JTAG access to a tile for good. Another makes the tile always start from this memory instead of the source that JP5 selects. With both set we see no way left to load that tile from the X5000.[^image]

### The Program File

The XMOS tools produce files with the ending `.xe`. **This is not the image that the flash chip needs**; it is meant for a loader. A loader has to understand little of it. The numbers in it are **little-endian**, so a program on the X5000 must swap them; program code is copied byte for byte. After the text `XMOS`, a version number and two empty bytes follows a list of sectors, each with a type and a length and, if it has contents, a checksum:

| Type | Name | What a loader does |
|---|---|---|
| 0x1 | binary | copy the data to the given address of the given tile |
| 0x2 | ELF | load the segments of the ELF file inside; it names its own addresses |
| 0x3, 0x8 | description of the system, in XML | may be skipped |
| 0x4 | chip identification | compare with the connected chip |
| 0x5 | start | start the tile and go on |
| 0x6 | call | start the tile, wait until its program reports that it is done, then go on |
| 0xFFFF | skip | ignore the sector |
| 0x5555 | end | last sector |

The sectors are worked through in order. A program starts at its symbol `_start` if it came as an ELF file, otherwise at the address in the start or call sector. A tile can be loaded several times: a first program sets up the links and ends, the real one follows.

### Tools That Run on AmigaOS

Nobody has to write a loader. [XTools 1.8](https://os4depot.net/?function=showfile&file=development/misc/xtools.lha), a package of command line tools from June 2026, loads and starts `.xe` files from the Shell, resets Xena and shows the registers of a running program. It supports the X1000 and the X5000; by its documentation the X5000 part was tested by several owners. The package is open source and derived from tools by Segher Boessenkool. It is also the only description we know of the step that the XMOS documents leave out, the JTAG instructions by which memory is written.

A program is compiled with the tools of XMOS on a PC. [Gabrielle](https://os4depot.net/?function=showfile&file=development/misc/gabrielle.lha) does it from AmigaOS, but **sends the source text to a server of its author**, which compiles it and returns the `.xe` file. A first test needs no card: the example "Wiggle" lets the two LEDs of Xena on the board blink.[^xe]

---

## The Xorro Slot

The slot has the connector of a PCI Express x8 slot and stands in line with a PCI Express x1 slot. **It is not PCI Express.** A PCI Express card must not be put into it. A Xorro card may reach into the x1 slot as well and use both. If no Xorro card is fitted, the x1 slot takes any normal card.

| Contacts | Carry |
|---|---|
| A1, A4, A6, A7 | card present, 25 MHz clock, debug, reset |
| B3, B5 to B8 | JTAG for chips on the card |
| A2, A9, B2, B9 | 3.3 V |
| A11, B11 | 5 V |
| A13 to A15, B13 to B15 | Xcore 0: six single pins. A13, A14, B13 and B14 are also used by the flash chip, see below. A13 and B14 belong to link A, A15 to link B, if these use five wires |
| A17 to A24, B17 to B24 | Xcore 0: 16-bit port P16A, or two links to other XMOS chips |
| A26 to A36, B26 to B36 | Xcore 0: 16-bit port P16B and single pins. B26 belongs to link B, if it uses five wires |
| A38 to A48, B38 to B48 | Xcore 1: 8-bit port P8C and single pins |
| A8 | reserved |
| the remaining ones, and A28, B28, A40, B40, A45, B45 | ground |

More than half of the pins of Xcore 1 are missing here: port P16A and five single pins go to the mailbox, and one drives an LED.

**Two links for more XMOS chips.** A card can carry further chips of this family and connect them to Xena. A link uses two wires in each direction or, faster, five:

| Time between two signal changes | Two wires, MB/s | Five wires, MB/s |
|---|---|---|
| 7.5 ns | 13.3 | 33.3 |
| 5 ns | 20 | 50 |

The figures are for traffic in one direction, without the headers of packets. The datasheet of the chip specifies 7.5 ns only; whether 5 ns works depends on the wiring. The two links are not equal. Link A needs the pins X0D1 and X0D10 in its five-wire form, which also belong to the flash chip; the chip maker rules out that combination for a chip that starts from flash. Link B is free of this conflict. A second chip that is to receive its program over a link must be connected by **its own** link B.[^links]

What to observe when building a card:

- **Voltage.** The signals are for 3.3 V. The AmigaOS wiki warns not to apply more than 3.3 V or less than 0 V to any input; it also lists 12 V on the Xorro card of the X1000, which the contact tables of neither board have.
- **A card must connect PRESENT# to ground.** A card without JTAG devices must join TDI and TDO, otherwise the chain is broken and Xena cannot be loaded.
- **Shared pins.** The flash chip uses the pins X0D0, X0D1, X0D10 and X0D11, and X0D1, X0D10 and X0D11 also lead to header H7. A card that uses them must allow for that.[^xorro]

### The Serial Header H7

Header H7, called "Haze Xorro", brings the lines RX and TX of the board's RS-232 port, UART 1 of the chip, next to pins X0D1 and X0D10 to X0D12 of Xena. With jumpers a program in Xena can talk to this port or record the kernel's debug output. A developer wrote such a recorder for the X1000, which stores the log on an SD card. The manual warns that Xena must not drive the lines that the CPU drives.[^haze]

---

## What AmigaOS Does with It

| Kernel | Mailbox window | `xena.resource` |
|---|---|---|
| 53.89 | not mapped: an access ends in an exception | on the disc, version 53.2 |
| 54.30 (FE Update 2) | not mapped | 53.3, its change log names the X5000 |
| 54.57 (FE Update 3) | mapped at 0xF5000000 (index) and 0xF5008000 (data), one page each | 53.3 |

The resource is only a list of who uses which wires; it does not touch the chip. Kernel 54.57 maps the two pages and enters them as "CPLD Part 1" and "CPLD Part 2" in its list of memory areas. We found no other use of these addresses in it. Up to 54.30 a program has to map the registers itself; XTools does so, see [Programming the AmigaOne X5000](../../14_driver_development/machine_x5000.md#xena). No module of the examined systems loads a program into Xena, reads the fan through the CPLD or installs a server for interrupt 2.[^aos]

In a user forum, one owner of an X5000 wrote a test program for the mailbox in 2023. They measured about 10 MB/s with a simple buffer and about 20 MB/s after optimization, in one direction at a time. This is the only figure for a real board that we know of.[^speed]

---

## Compared with the X1000

| | X1000 | X5000 |
|---|---|---|
| Chip | XS1-L2 | XS1-L16A, the newer name of the same chip |
| Data way | Xena directly on the local bus of the processor | mailbox and shared memory in the CPLD |
| Interrupt to the CPU | a pin of Xena to GPIO 4 | the CPLD to external interrupt 2 |
| Start from flash | no such way described | SPI flash, jumper JP5 |
| Serial header | not described | H7 |
| Loading by JTAG | through the board logic | through the CPLD, registers 0x000C and 0x000D |
| Contacts of the Xorro slot | the same 98 signals | the same |

The comments in the SDK header `resources/xena.h` describe the wiring of the X1000. On the X5000 the unit names still make sense, the wires behind them are others.[^compare]

---

## What Is Not Known

- What is connected to chip select 1 of the local bus. The firmware opens a window of 4 KiB for it, and the manual does not mention it.
- Whether later boards differ from the manual of 2014. The boards for customers were made in 2015 as revision 2.2.
- What the register numbers do that the manual reserves (0x0018 to 0x001A) or leaves out, such as 0x0003.
- Which contents the flash chip has when a board is delivered.
- Whether the memory of Xena survives a reset of the machine.

---

## References

- A-EON Technology, *Cyrus Plus Motherboard Technical Reference Manual*, version 1.1.1, 16 July 2014, chapters 3, 4, 6, 7 and 10 ([online viewer](https://www.manualslib.com/manual/1379947/A-Eon-Amigaone-X5000.html))
- NXP, *QorIQ P5020 Reference Manual*, P5020RM, Rev. 5, June 2016 ([product page](https://www.nxp.com/products/P5020), download with an account)
- XMOS, [*XS1-L16A-128-QF124 Datasheet*](https://www.farnell.com/datasheets/2239310.pdf), X8006, 25 June 2014
- XMOS, documents for the chip family, in copies of the Internet Archive: [*The XMOS XS1 Architecture*](https://web.archive.org/web/2020/https://www.xmos.com/download/The-XMOS-XS1-Architecture) (instruction set, 2009), [*XS1-L System Specification*](https://web.archive.org/web/2020/https://www.xmos.com/download/XS1-L-System-Specification(X1151A).pdf) (start and links, 2012), [*Programming XC on XMOS Devices*](https://web.archive.org/web/2020/https://www.xmos.com/download/Programming-XC-on-XMOS-Devices(X9577A).pdf) (2009), [*Tools Developer's Guide*](https://web.archive.org/web/2020/https://www.xmos.com/download/Tools-Development-Guide(2.1).pdf) (file format, 2015), [*XS1 Link Performance and Design Guidelines*](https://web.archive.org/web/2020/https://www.xmos.com/download/public/XS1-L-Link-Performance-Design-Guidelines%281.1%29.pdf) (2013)
- [XTools 1.8](https://os4depot.net/?function=showfile&file=development/misc/xtools.lha) and the [source of XTools](https://svn.code.sf.net/p/xena-xtools/code/trunk/Source/); [blog of its maintainer](https://jaokim.github.io/amiga/xena) with first steps
- [github.com/xcore](https://github.com/xcore): open source modules of XMOS for this chip generation, among them S/PDIF, I²S, SD card, UART
- AmigaOS wiki: [Writing apps for Xena](https://wiki.amigaos.net/wiki/Writing_apps_for_Xena), for the X1000
- [The Xena Research Project](https://amigaonthelake.com/blog/the-xena-research-project/): the chip on an X5000, identified by its marking
- SDK 54.25: `resources/xena.h`, autodoc `xenares.doc`

## See Also

- [Programming the AmigaOne X5000](../../14_driver_development/machine_x5000.md#xena): `xena.resource` and the way to the mailbox
- [AmigaOne X5000](amigaone_x5000.md): the board around it
- [Xena on the X1000](../x1000/amigaone_x1000.md#xena-and-xorro)
- [Address Map](address_map.md): the local bus among the other windows

[^state]: Boot source and board: Technical Reference Manual, sections 6.3 to 6.5. AmigaOS: see the section "What AmigaOS Does with It".
[^glance]: Chip, clock, package: Technical Reference Manual, section 6.3. Threads, MIPS, memory: datasheet X8006, chapters 2, 5 and 8. End of production: a statement of an owner in the [forum of amigans.net](https://www.amigans.net/modules/newbb/viewtopic.php?topic_id=9358), December 2023.
[^wiring]: Technical Reference Manual, figures 1 and 2, tables 3, 4 and 9. The manual counts the UARTs from 0; this knowledge base counts them from 1, as it does for the other blocks of the chip.
[^x1000bus]: Type of the CPLD: Technical Reference Manual, figure 1. The X1000: a developer of the tools in the [Hyperion forum](https://forum.hyperion-entertainment.com/viewtopic.php?p=39327), November 2016, and at [amigans.net](https://www.amigans.net/modules/newbb/viewtopic.php?topic_id=9358), October 2023. They had no X5000 and judged its solution from the manual.
[^chip]: Datasheet X8006, sections 2, 5.1 to 5.4 and figure 3. Channels, events and interrupts: *The XMOS XS1 Architecture*, sections 12 and 16. That interrupts are the exception is our summary of "a thread normally enables one or more events and then waits".
[^program]: Languages and tools: Tools Developer's Guide, section 1.1; `par`, `select` and the rule on shared variables: Programming XC, chapters 2 and 3; systems: datasheet X8006, chapter 1.
[^jtag]: Datasheet X8006, chapter 9. Switch in the controller and registers: XS1-L System Specification, chapter 6 and sections 9.2 and 9.3. The document does not say on which of the two controllers of a tile the switch sits; that it is the second follows from the datasheet, which gives this one the access to core and interconnect.
[^mailbox]: Technical Reference Manual, sections 6.5 and 7.1, tables 7, 8 and 10.
[^order]: `x5000_cpld_read()` and the check in `x5000_setup()`, file `xena_x5000.c` in the [source of XTools](https://svn.code.sf.net/p/xena-xtools/code/trunk/Source/), which refuses to work if the values differ.
[^registers]: Technical Reference Manual, tables 10 to 13 and section 7.1.4 (build date); figure 2 for the size of the memory. Physical address, width and size of the window: board file `cyrus.h` and `law.c` of U-Boot, which open 64 KiB. That this window leads to the CPLD follows from the manual, which has one local bus and one device on it, and from kernel 54.57, whose log maps exactly the offsets 0x0000 and 0x8000 under the name "CPLD".
[^irq]: Technical Reference Manual, table 4 and section 6.5; figure 2 shows the line XMOS_IRQ# from the CPLD to the CPU. Shared with INTC: P5020 manual, table 25-3. Virtual number: 16 plus the number of the external interrupt.
[^boot]: Technical Reference Manual, sections 6.4, 7.1.1 and 7.1.2, tables 3, 4, 11 and 12, figures 1 to 3; pins of the interrupts 10 and 11: P5020 manual, section 3.5.6; boot sources of the chip: datasheet X8006, chapter 7. Directions of the pins: the U-Boot board file sets the GPIO direction register to 0x3C000004.
[^image]: Image, checksum, clock and bit order: XS1-L System Specification, sections 2.1 and 2.2; datasheet X8006, chapter 7. 0.2 seconds: our calculation. The documents give 2.5 MHz for a core clock of 400 MHz; Xena runs at 500 MHz, so the real clock may be somewhat higher. One-time memory: datasheet X8006, sections 8.1 and 9 with figure 8; that no way is left with both bits set is our conclusion.
[^xe]: Tools Developer's Guide, chapter 3. The advice to swap bytes follows from the byte order of AmigaOS. Where a program starts: section 3.1.2.5. The JTAG formats were searched for in the five XMOS documents and in the datasheet; the [source of XTools](https://svn.code.sf.net/p/xena-xtools/code/trunk/Source/) has them in `jtag.c`. Tests, authors and tools: `XTools.txt` of version 1.8, guide of Gabrielle 1.7. We tried none of these programs.
[^links]: XS1 Link Performance and Design Guidelines, sections 1 to 5 and 7, one-way column; 7.5 ns: datasheet X8006, figure 23; pins of the links: Technical Reference Manual, tables 24 and 25, which call them XLA and XLB; use of link B for the start: XS1-L System Specification, section 2.3, and Link Performance, section 4.
[^xorro]: Technical Reference Manual, chapter 6 and section 10.5 with tables 24 to 26, figure 2 for the pins of the flash; signal voltage and warning: AmigaOS wiki, Writing apps for Xena. The grouping of the contacts is ours.
[^haze]: Technical Reference Manual, section 6.10 and table 9. The recorder: AmigaOS wiki and Hyperion forum, as above. The use of jumpers is our reading of the pin table, which puts a CPU line opposite each pin of Xena.
[^aos]: Boot logs of the emulated X5000 with the three debug kernels; `kernel.debug` 54.57: mapping at 0x01001934 to 0x01001968, memory areas from 0x01002014 on, and a search of the disassembly for the constant 0xF500. `xena.resource` 53.2: complete disassembly. That an access fails under kernels without the mapping was also reported by an owner of a real board at amigans.net, October 2023.
[^speed]: [amigans.net, "Xena questions"](https://www.amigans.net/modules/newbb/viewtopic.php?topic_id=9358), posts of 16 and 17 December 2023.
[^compare]: Contacts: tables of the slot in the [manual of the X1000](https://amigaone.wordpress.com/wp-content/uploads/2014/11/x1000_trm.pdf), version 1.5, compared line by line with tables 24 and 25 of the X5000 manual. X1000: [its article](../x1000/amigaone_x1000.md#xena-and-xorro) and `resources/xena.h`. X5000: Technical Reference Manual.
