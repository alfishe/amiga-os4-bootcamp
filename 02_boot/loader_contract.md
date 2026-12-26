[← Home](../README.md) · [Boot Sequence](README.md)

# The Loader Contract — File List, Boot Information Block, Entry State, Module Table, HAL_BootArea

<!-- type: reference -->

> **Applies to**: AmigaOne X5000 with U-Boot 2014.04, amigaboot 53.21, `Kickstart/loader` 53.8 and kernel 53.89; what is known of other machines is in the last section

## Overview

The loader contract is the set of registers, structures and processor state that each boot stage of the AmigaOne X5000 hands to the next: U-Boot to amigaboot, amigaboot to `Kickstart/loader`, and the loader to the kernel. None of it has a public header; the layouts here were read in the disassembly of the three programs and checked by running the loader. Use this page to decode a memory dump of an early boot, or to start a Kickstart without the firmware. [Firmware and amigaboot](firmware_and_amigaboot.md) and [Kicklayout and Loader](kicklayout_and_loader.md) explain what the programs do.

All multi-byte values are big-endian. Offsets are written `+0x2C`; bit numbers are those of the AmigaOS headers, bit 0 being the least significant (`1<<0`).[^basis]

---

## The Three Hand-Overs

```mermaid
sequenceDiagram
    participant U as U-Boot, boota
    participant A as amigaboot 53.21
    participant L as loader 53.8
    participant K as kernel, HAL_start
    U->>A: r3 = block of 0x1C bytes: memory, clocks, T
    A->>U: calls through the UBootAPI table
    Note over A: builds file list, boot information<br/>block and device tree below T
    A->>L: r3 = "AmigaOS4", r4 = file list,<br/>r5 = boot information block, r6 = command line
    Note over L: module table at 0x3200,<br/>Kickstart image from 0x01800000
    L->>K: HAL_BootArea filled in the kernel data
    L->>K: r3 = four words, r4 = 0x1111,<br/>r5:r6 = "FDTVALID", r7 = device tree or 0
```

| Hand-over | Registers | Structures | Section |
|---|---|---|---|
| U-Boot to amigaboot | r3 | block of 0x1C bytes; the `UBootAPI` table for calls back | [U-Boot to amigaboot](#u-boot-to-amigaboot) |
| amigaboot to loader | r3 to r6, r1 | file list, boot information block, command line | [amigaboot to Loader](#amigaboot-to-loader) |
| loader to kernel | r3 to r7 | `HAL_BootArea`, module table | [Loader to Kernel](#loader-to-kernel) |

---

## U-Boot to amigaboot

The U-Boot command `boota` loads amigaboot to 0x200000, switches the data cache off and calls the entry point with r3 pointing to a block of 0x1C bytes in U-Boot's own data:[^boota]

| Offset | Size | Content |
|---|---|---|
| +0x00 | 8 | memory base, 64 bits |
| +0x08 | 8 | memory size in bytes, 64 bits; amigaboot takes 0 as 4 GiB |
| +0x10 | 4 | bus clock in Hz |
| +0x14 | 4 | CPU clock in Hz |
| +0x18 | 4 | T, the top of the RAM that a loader may use: the address of U-Boot's global data minus 1 MiB, rounded down to 1 MiB |

amigaboot has two other ways in, which `boota` does not use. With r3 = 0 it asks the API for the memory. With r6 = 0x45504150 (`EPAP`) it takes r3 as the address of a device tree and reads `/memory` there.

### The UBootAPI Table

amigaboot has no drivers. It searches the memory **above its stack**, over at most 3 MiB, for the eight characters `UBootAPI` followed by a valid CRC32. This is the standard application interface of U-Boot (`CONFIG_API`). The structure behind the signature is public:[^api]

| Offset | Size | Field | Content |
|---|---|---|---|
| +0x00 | 8 | `magic` | `UBootAPI` |
| +0x08 | 2 | `version` | 1 in U-Boot 2014.04 |
| +0x0C | 4 | `checksum` | CRC32 of the structure with this field set to 0 |
| +0x10 | 4 | `syscall` | entry point of the API |

Every call goes through the one entry point, `int syscall(int call, int *retval, ...)`: the number of the call in r3, a pointer for the result in r4, the arguments from r5 on. When it is entered through `boota`, amigaboot 53.21 uses nine numbers; on the path with r3 = 0 it asks for the memory with a tenth, number 6 (`API_GET_SYS_INFO`):

| Number | Name in the U-Boot source | Used for |
|---|---|---|
| 1, 2, 3 | `API_GETC`, `API_PUTC`, `API_TSTC` | keyboard, all output |
| 5 | `API_RESET` | after its main function returns |
| 8 | `API_GET_TIMER` | countdown of the menu |
| 9, 10, 12 | `API_DEV_ENUM`, `API_DEV_OPEN`, `API_DEV_READ` | disks, with 32-bit block numbers |
| 15 | `API_ENV_GET` | the variables |

In the dumped U-Boot image the signature lies at offset 0x64DA0. In which steps amigaboot advances while it searches was not recorded; the example code of U-Boot starts at a 1 MiB boundary and advances by 8 bytes.

---

## amigaboot to Loader

amigaboot treats the `EXEC` file as raw code and calls its first byte. It prints `About to call loader entry at` with the address first.[^abloader]

| Register | Content | Loader 53.8 |
|---|---|---|
| r1 | stack of the caller | uses it; it never sets up a stack of its own |
| r3 | pointer to the string `AmigaOS4` | ignores it |
| r4 | file list | walks it |
| r5 | boot information block | reads six words |
| r6 | command line, a C string, or NULL | scans it for `PUBMEM`, copies it |

### State at the Entry of the Loader

The loader checks none of this. The right column says what was seen to happen, or what must happen by the code, if a condition does not hold.[^state]

| Item | Required state | Otherwise |
|---|---|---|
| Privilege | supervisor mode: the loader executes `mfmsr`, `mtmsr` and `mtspr` | |
| Translation | on, in address space 0 (`MSR[IS]` and `MSR[DS]` clear). The kernel still runs its first instructions on these entries, see [Kernel Cold Start](kernel_coldstart.md#3-mmu-code-is-protected-data-is-not) | |
| RAM mapping | effective address = physical address from 0 to at least 0x02400000, writable and executable; in practice all RAM that holds the raw files | stores to 0x3200, to the scratch memory below 0x01000000 or to the image from 0x01800000 fault |
| Register window | the registers of the processor chip (CCSR) at effective address 0xFE000000, 16 MiB, not cached. The loader prints through the kernel's serial function as soon as the kernel is linked, and the kernel uses the window before it has entries of its own | the first serial output faults or vanishes |
| Interrupts | any; the loader clears `MSR[EE]` in its first function | |
| Stack | r1 valid, outside the ranges below. The depth that the loader needs was not measured; the emulator's direct boot gives it the memory below 0x00BFFFF0 | stack and image overwrite each other |
| Caches | as U-Boot left them. `boota` switches the data cache off before it calls amigaboot, and amigaboot switches the instruction cache on. The loader flushes each word of its own copy with `dcbf` and `icbi` and writes the L2 control register before the jump, see [below](#what-the-loader-does-to-the-caches). By the manual of the e5500 **the L2 cache must be enabled** at this point | with the L2 cache off, a real e5500 leaves the flush bit set and the loader waits forever. In turn, an emulator must let the flush bits of the cache control registers read back as 0, or the loader waits forever: [what the kernels use](../17_powerpc/kernel_register_use.md) |
| Place of the loader file | anywhere, except shortly below 0x01000000: the loader copies itself forward to 0x01000000 | within 26 KiB below that address the copy overwrites words that it has not read yet |
| Place of the raw files | not where the loader writes: 0x3200 to 0x5C3A, the scratch memory that grows down from 0x00FFFFF0, 0x01000000 to 0x023FFFFF. amigaboot puts everything into the 64 MiB below T | a file is overwritten before it is read |

Which fixed entries U-Boot leaves in the MMU, with page sizes and rights, is listed in [Address Map](../01_hardware/x5000/address_map.md#the-map-at-boot-what-u-boot-hands-over); the state of the devices in [Programming the AmigaOne X5000](../14_driver_development/machine_x5000.md#what-the-firmware-leaves-behind); the whole list of what the system needs from the board in [What the System Needs](what_the_system_needs.md).

### The File List in r4

r4 points to a list header of the Exec kind, three pointers of 4 bytes: head, tail (always 0) and last node. The loader starts at the head and stops at the node whose successor pointer is 0, which is the tail field of the header itself. Every file is one node:[^list]

| Offset | Size | Content | Read by loader 53.8 |
|---|---|---|---|
| +0x00 | 4 | successor; in the last node the address of the header's tail field | yes |
| +0x04 | 4 | predecessor; in the first node the address of the header | no |
| +0x08 | 4 | **pointer** to the name, a C string such as `Kickstart/kernel` | yes: copied into the module table, at most 0xC0 bytes |
| +0x0C | 4 | not read | no |
| +0x10 | 2 | type: 1 = `EXEC`, 2 = `MODULE` | yes: only type 2 is taken |
| +0x12 | 2 | flags. Bit 0 (0x0001): load this file. Bit 5 (0x0020): if it is a data file, put it into the read-only area instead of the data area | yes: a node without bit 0 is skipped |
| +0x14 | 8 | not read | no |
| +0x1C | 4 | address of the raw file in memory | yes |
| +0x20 | 4 | size of the file in bytes | yes |

The loader reads nothing behind +0x23, so the true size of a node is not known from it. The emulator's direct boot uses nodes of 0x40 bytes with zeros in all fields that are not read, and that boots.

One public program fills the fields that loader 53.8 does not read: BBoot, a stand-in for the firmware loaders of the Pegasos II and the AmigaOne. Its structure has the same offsets and calls +0x0C `options`, +0x14 `alloc` and +0x18 `dealloc`; it sets the flags to 3 and lets the two pointers point to themselves. That is the reading of its author, not a document of the maker.

**`dtb` and `BootDevice`** are nodes of type 2 like every module. The loader does not tell them apart by type: it looks at the first word of each file, takes anything that is neither ELF nor HUNK as a data file, and later searches its module table for the name `dtb`. Which flags amigaboot 53.21 gives its nodes was not recorded. When the dumped firmware ran in the emulator, the kernel received a device tree at 0x0211E400, inside the read-only area, so the `dtb` node must have carried bit 5; that is our conclusion. The `EXEC` file need not be in the list at all: the simulated loader ran without such a node.

The header and the first node as the emulator's direct boot builds them for the 47 modules of the stock Kicklayout. The kernel is the first file, 725,264 bytes loaded to 0x04000000; the header lies at 0x00D00000, the nodes from 0x00D00400 and the names from 0x00D02C00:

```text
00D00000: 00D00400 00000000 00D00F80            header: head, tail, last node of 47
00D00400: 00D00440 00D00000 00D02C00 00000000   successor, predecessor, name pointer, not read
00D00410: 0002 0001 00000000 00000000 04000000  type 2, flags 1, not read, address of the file
00D00420: 000B1110 00000000 00000000 00000000   size, rest of the 0x40 bytes zero
00D02C00: "Kickstart/kernel", 0
```

*The bytes are put together here from the documented field values of that boot; they are not a memory dump.*

### The Boot Information Block in r5

amigaboot 53.21 allocates 0x48 bytes and writes eight fields. Loader 53.8 reads six words. The layout up to +0x37 is that of the board information structure `bd_t` which U-Boot handed to a program on the first AmigaOne boards; the names in the last column are from the U-Boot source and are our identification by offset, not a statement of the maker.[^info]

| Offset | Size | Content written by amigaboot 53.21 | Loader 53.8 | Field of `bd_t` |
|---|---|---|---|---|
| +0x00 | 4 | memory base | forwards it to `HAL_BootArea` +0x030; no use in the kernel was found | `bi_memstart` |
| +0x04 | 4 | memory size in bytes, 0 if 4 GiB or more | forwards it; the kernel prints it as `Physical memory on board` | `bi_memsize` |
| +0x08 to +0x2B | 36 | not written by the code that was read | not read | flash and SRAM ranges, boot flags, IP address, Ethernet address and speed |
| +0x2C | 4 | CPU clock in Hz | forwards it | `bi_intfreq` |
| +0x30 | 4 | bus clock in Hz; **must not be 0** | forwards it; the time base is this value divided by 32 (P5020) | `bi_busfreq` |
| +0x34 | 4 | 115200, the serial speed | not read | `bi_baudrate` |
| +0x38 | 4 | not written | not read | |
| +0x3C | 4 | magic 0x12345678 | if present, +0x44 is checked | |
| +0x40 | 2 | not written | not read | |
| +0x42 | 2 | size of the block, 0x48 | not read | |
| +0x44 | 4 | pointer to the device tree | checked for a valid header; on failure `fdt_check_header() failed` is printed and the boot goes on. 53.8 does not keep the pointer | |

Whether amigaboot clears the fields that it does not write was not recorded. The loader does not depend on them: the direct boot of the emulator sets +0x04, +0x2C and +0x30, leaves everything else 0, and the system starts.

The block is built from the r3 block that `boota` passed: memory base, memory size and the two clocks are the same four values, narrowed to 32 bits.

A bus clock of 0 stops the kernel. It derives the periods of decrementer and watchdog from the value with a loop that shifts left until the top bit is set, and with 0 that loop never ends; what you see is silence after the first messages.

### The Device Tree That amigaboot Builds

When amigaboot is entered through `boota`, it builds a device tree of its own in a block of 8 KiB and drops the one of U-Boot. The tree has a single node:[^dtb]

```text
/memory {
    device_type = "memory";
    reg = <base size>;
};
```

The cell sizes of `reg`, and therefore how 4 GiB and more are written, were not recorded. The tree reaches the kernel twice: as the pointer at +0x44 of the boot information block, which loader 53.8 only checks, and as the list node `dtb`, which the loader wraps in a RomTag and passes in r7.

### The Command Line in r6

The content of the variable `os4_commandline`, at most 200 characters in amigaboot 53.21, or NULL. The loader copies it with `strcpy` into a field of 256 bytes in `HAL_BootArea`; with NULL it stores an empty string. The copy has no length check, so a caller must stay below 256 bytes.

---

## The Direct Boot of the Emulator

Several articles of this base mention a "direct boot". It is the way the emulated X5000 of this knowledge base usually starts: the emulator does the work of U-Boot and amigaboot itself and enters the real `Kickstart/loader`. From the loader on, all code is that of AmigaOS. It is the smallest state that is known to start the system, so it serves as a worked example of the contract.[^direct]

| Item | Direct boot of the emulator | Real amigaboot 53.21 |
|---|---|---|
| Loader file | at 0x00E00000 | in the 64 MiB below T |
| Raw files | from 0x04000000, aligned to 4 KiB | below T, aligned to 32 bytes |
| File list | header at 0x00D00000, nodes of 0x40 bytes from 0x00D00400, names from 0x00D02C00; type 2, flags 1 | below T; plus the nodes `dtb` and, if asked for, `BootDevice` |
| Boot information block | at 0x00D00040: memory size, CPU clock 2,000,000,000, bus clock 800,000,000, everything else 0 | all eight fields |
| Device tree | none: no magic at +0x3C, no `dtb` node, r7 = 0 at the kernel | magic, pointer and `dtb` node |
| Command line | at 0x00D00100, default `serial` | `os4_commandline` |
| r1 | 0x00BFFFF0 | stack of U-Boot |
| r3 | 0 | pointer to `AmigaOS4` |
| MSR | reset value: supervisor, address space 0, interrupts off | as U-Boot left it |
| Fixed MMU entries | RAM one to one in entries of 1 GiB up to 2 GiB, not write-protected; CCSR at 0xFE000000, 16 MiB, cache-inhibited and guarded | those of U-Boot: [Address Map](../01_hardware/x5000/address_map.md#the-map-at-boot-what-u-boot-hands-over) |
| Devices | PCI Express already enumerated by the emulator, base address registers assigned | by U-Boot |

Two consequences reach into the running system. Without a tree the kernel option `moremem` has nothing to read. And a firmware variable cannot be read from a system started this way unless the emulator also provides a boot card.

---

## Loader to Kernel

The loader links the modules, fills `HAL_BootArea` in the kernel's data and calls `HAL_start`:[^kernel]

| Register | Value | Kernel 53.89 |
|---|---|---|
| r1 | stack of the loader | replaced at once by the kernel's own |
| r3 | **pointer** to four words on the loader's stack: +0x00, +0x04, +0x2C and +0x30 of the boot information block, in this order | not read by `HAL_start`; the kernel uses the copies in `HAL_BootArea` |
| r4 | 0x00001111 | not read by `HAL_start`; meaning unknown |
| r5, r6 | 0x46445456, 0x414C4944: the text `FDTVALID` | compared; only then r7 is stored |
| r7 | pointer to the device tree of a `dtb` module, or 0 | kept for `moremem` |
| MSR | interrupts off, translation unchanged | |

### What the Loader Does to the Caches

Directly before the call of `HAL_start`, loader 53.8 runs three steps on the cache control registers of the e5500. Each is a write followed by a loop without a time limit:

| Address | Write | Loop ends when |
|---|---|---|
| 0x01000D84 | L2CSR0 (SPR 1017) with bit `0x400` set, the lock flash clear | L2CSR0 reads the bit as 0 |
| 0x01000DB0 | L2CSR0 with bit `0x800` set, the flush of the L2 cache | L2CSR0 reads the bit as 0 |
| 0x01000DC8 | reads L1CSR1 (SPR 1011), sets bit `0x2`, the flash invalidate of the instruction cache, and **writes the result to L2CSR0**, not to L1CSR1 | L1CSR1 reads bit `0x2` as 0 |

The third step looks like a slip in the code: the register that is read and tested is L1CSR1, the register that is written is L2CSR0. Two things follow from the instructions alone. The instruction cache is never flash-invalidated by this loader, and L2CSR0 is left holding the former content of L1CSR1 plus bit `0x2`, whatever U-Boot had set in it before, its enable bit `0x80000000` included.

What this means on a board follows from the manual. The enable bit is a reserved bit in L1CSR1 and reads 0 there, so the third step switches the L2 cache off, directly after the flush that has to come first. Its error checking (`0x40000000`) and replacement settings are lost too. If error checking was on for the instruction cache, its bit `0x00010000` lands on the L2 bit "data only". The kernel's log in the emulator shows that the kernel keeps stray bits when it enables the cache, so the L2 would then hold no instructions. This is our conclusion from the register descriptions, not an observation.

In the emulator, where L1CSR1 reads 0 at this point, the kernel prints exactly that value as the state it finds: `old registers: l1csr0 = 0x00000000, l1csr1 = 0x00000000, l2csr0 = 0x00000002`. The kernel then sets up all caches itself ([Kernel Register Use](../17_powerpc/kernel_register_use.md#cache-registers-and-their-wait-loops)). A real core would not show the 2: reserved bits read as 0. **What the slip does on a real board was not observed**: the emulator has no caches, and no log of a board with this line was available. The change log of loader 54.2 mentions a boot failure from unflushed caches for the Pegasos II and AmigaOne loaders from 53.6 on ([Kernel and DOS History](../16_updates/kernel_dos_history.md#the-loader)); whether it means this code is not known, and loaders 54.2 and 54.3 were not disassembled.[^lcache]

### HAL_BootArea

A structure of 0x15C bytes in the `.bss` section of the kernel, found by the loader through the kernel's symbol table. In the stock system it lies at 0x022836F4.

| Offset | Content | Example, stock system with 2 GiB |
|---|---|---|
| +0x000 | address of the kernel's serial output function | 0x01805500 |
| +0x004 | address of the kernel's serial input function | 0x0180551C |
| +0x008 to +0x013 | set to 0 by the loader; no use found | 0 |
| +0x014 | start of the code area | 0x01800000 |
| +0x018 | end of the code area | 0x01FFFFFF |
| +0x01C | start of the read-only area | 0x02000000 |
| +0x020 | end of the used part of the data area, rounded up to 64 KiB, minus 1 | 0x0237FFFF |
| +0x024 | a second end address, rounded to 64 KiB, see below | 0x0207FFFF |
| +0x028 | address of the module table | 0x00003200 |
| +0x02C | number of entries; the kernel refuses more than 160 | 47 |
| +0x030 | +0x00 of the boot information block | |
| +0x034 | RAM size in bytes | 0x80000000 |
| +0x038 | not written by the loader | 0 |
| +0x03C, +0x040 | start and end of an optional extra range, which the kernel maps if they are not 0; loader 53.8 stores 0 | 0 |
| +0x044 | copy of the command line, 256 bytes | `serial` |
| +0x144 | 0xCCCCCCCC, written by the loader; no use found | |
| +0x148 | not written by the loader | 0 |
| +0x14C | CPU clock in Hz | |
| +0x150 | bus clock in Hz | |

The word at +0x024 is computed as the start of the read-only area plus the size of the read-only and data areas, minus the used part. The kernel prints +0x020 plus 1 and this word as its first memory node, `Node 0 (kernel memory, KERNEL): 0x023A0000 - 0x0205FFFF` with the debug kernel, a range whose end lies below its start. What the kernel does with it is not known.

### One Entry of the Module Table

The table starts at 0x3200 and has one entry of 0xE6 bytes for each loaded file. The kernel copies it; the resident `modules` prints its `Code:`, `ROData:` and `Data:` lines from that copy. The entries are not aligned: the second one starts at 0x32E6.

| Offset | Size | Content | Kernel 53.89, first entry |
|---|---|---|---|
| +0x00 | 192 | name as in the list node, padded with zeros | `Kickstart/kernel` |
| +0xC0 | 4 | address of the read-only section | 0x02000000 |
| +0xC4 | 4 | size of the read-only section | 0x00009B60 |
| +0xC8 | 2 | state bits: bit 0 HUNK file, bit 1 data file, bit 2 loaded | 0x0004 |
| +0xCA | 4 | size of the code | 0x00068620 |
| +0xCE | 4 | size of the data, from `.data` to `.bss` | 0x00242920 |
| +0xD2 | 4 | address of the code | 0x01800000 |
| +0xD6 | 4 | address of the data | 0x02120000 |
| +0xDA | 4 | always 0 in the examined list | 0 |
| +0xDE | 4 | address of the list node that the entry came from | |
| +0xE2 | 4 | handle in the loader's scratch memory, meaningless after the hand-over | |

To find the module that contains an address, walk the entries and compare the address with the three ranges (address, size) of each. A wrapped data file has its size at +0xCE, or at +0xC4 if its node carried flag bit 5.

---

## On Other Machines

For no other machine were the loader or the kernel disassembled. What can be said comes from the programs that stand in for the firmware in emulators, because they have to produce what the next stage accepts:[^others]

| Machine | What enters the `EXEC` file | Basis |
|---|---|---|
| Pegasos II | `loader.of`, loaded to 0x00400000, is called like the X5000 loader: r3 = `AmigaOS4`, r4 = a file list with the node layout above, r6 = command line. **r5 is not a block of values but the entry point of the Open Firmware client interface**, as BBoot got it from the firmware; what `loader.of` and the kernel call through it was not examined. The command line is the property `os4_commandline` of `/options`, or else `bootargs` of `/chosen` | source of BBoot; this base ran kernel 54.30 behind BBoot 0.8 |
| AmigaOne SE, XE, Micro-A1 | `loader`, loaded to 0x01000000, same four registers; r5 points to a U-Boot board information structure, of which BBoot fills memory size, CPU clock, bus clock, serial speed 115200, flash start and boot flags | source of BBoot; not run for this base |
| Sam440ep, Sam460ex | not examined. The SLB starts the `EXEC` file; the interface between U-Boot and the SLB is public, the one behind it is not: [Boot by Machine](boot_by_machine.md#sam440-and-sam460-the-same-scheme-with-published-source) | – |
| X1000 | not known | – |
| A1222 | not known; the change log of loader 54.2 names the board, so a loader of this family exists | change log |
| Classic | no loader. What `BootLoader` leaves for the kernel is in [Classic Amiga: Start and Memory](classic_start_and_memory.md) | – |

BBoot also shows what the Pegasos II kernel expects of the device tree. Before it starts `loader.of` it gives every PCI node an `assigned-addresses` property, assigns the base address registers, turns 64-bit registers into 32-bit ones because, as its source says, the Pegasos II kernel cannot handle them, and gives the `/rtas` node a name. Which properties the kernel reads was not examined.

What the loaders of these machines pass on to their kernels (the counterpart of `HAL_BootArea`, the registers at the kernel entry) is not known for any of them.

---

## What Is Not Known

- The true size of a list node and the meaning of +0x0C and +0x14 to +0x1B beyond the names that BBoot gives them.
- The flags that amigaboot 53.21 sets in its nodes.
- Whether amigaboot clears the unwritten fields of the boot information block.
- The use of `HAL_BootArea` +0x030, +0x024 and +0x144 in the kernel, and the constant 0x1111.
- The stack depth of the loader.
- Whether the loader's write to L2CSR0 has the effect on a real board that the manual suggests, and the values of L1CSR1 and L2CSR0 that U-Boot leaves there.
- Everything about loaders 54.2 and 54.3: they were not disassembled. Their change log states that 54.2 hands the device tree to the kernel directly and accepts read-only data modules: [Kernel and DOS History](../16_updates/kernel_dos_history.md#the-loader).
- Nothing on this page was checked on a physical X5000.

---

## References

- x5000-emu, `docs/os4-boot-chain.md` §4.4, §5.2 to §5.5, §5.7 to §5.9, §5.12, §5.13, §6.5, §10, §11.2
- x5000-emu, `docs/x5000-boot-sd.md` §5.5, §7; `docs/firmware-boot-walkthrough.md` §11
- [U-Boot 2014.04, `include/api_public.h`](https://github.com/u-boot/u-boot/blob/v2014.04/include/api_public.h) and [`examples/api/glue.c`](https://github.com/u-boot/u-boot/blob/v2014.04/examples/api/glue.c); [`arch/powerpc/include/asm/u-boot.h`](https://github.com/u-boot/u-boot/blob/v2014.04/arch/powerpc/include/asm/u-boot.h)
- [BBoot](https://codeberg.org/qmiga/bboot): `bboot.c`, `boot_aos.c`, `brd_pegasos2.c`, `brd_amigaone.c`

## See Also

- [Firmware and amigaboot](firmware_and_amigaboot.md)
- [Kicklayout and Loader](kicklayout_and_loader.md)
- [Kernel Cold Start](kernel_coldstart.md)
- [Boot by Machine](boot_by_machine.md)
- [Address Map](../01_hardware/x5000/address_map.md)

[^basis]: Disassembly of U-Boot 2014.04 and amigaboot 53.21 from the dump of one boot card of 2016, of loader 53.8 and kernel 53.89, and a simulation that executed the real loader on the 47 modules of the stock kicklayout (x5000-emu, `docs/os4-boot-chain.md` and `docs/x5000-boot-sd.md`).
[^boota]: Disassembly of `boota` in U-Boot 2014.04 and of the entry code of amigaboot 53.21 (x5000-emu, `docs/x5000-boot-sd.md` §5.5, §7.1). The meaning of the fields is taken from the use that amigaboot makes of them.
[^api]: Search, CRC check and the numbers of the calls: disassembly of amigaboot 53.21 (x5000-emu, `docs/x5000-boot-sd.md` §7.1). Layout of the structure, names of the calls and the calling convention: `include/api_public.h` and `examples/api/glue.c` of U-Boot 2014.04; that the X5000 firmware uses this layout unchanged is our conclusion from the matching signature and numbers. The offsets assume the usual alignment of a 32-bit PowerPC compiler.
[^abloader]: Disassembly of amigaboot 53.21 and loader 53.8. The message was seen when the dumped firmware ran in the emulator (x5000-emu, `docs/firmware-boot-walkthrough.md` §11).
[^state]: Requirements from the disassembly of loader 53.8 and from the simulation (x5000-emu, `docs/os4-boot-chain.md` §4.4, §5.2, §5.12); the state that U-Boot leaves from §3.5 there, where the state of `MSR[EE]` and of the L1 cache at this point is marked as not known. Cache handling of `boota` and amigaboot: `docs/x5000-boot-sd.md` §5.5, §7.1.
[^list]: Fields and their use: disassembly of loader 53.8, confirmed by the simulation; node size and example values: the emulator's boot code (x5000-emu, `docs/os4-boot-chain.md` §5.3, §5.7, §5.8, §10.2). Names of the unread fields: `module_t` in `boot_aos.c` of [BBoot](https://codeberg.org/qmiga/bboot). The device tree at 0x0211E400: `docs/firmware-boot-walkthrough.md` §11.1.
[^info]: Written fields: disassembly of amigaboot 53.21 (x5000-emu, `docs/x5000-boot-sd.md` §7.6). Read fields and the check of the tree: disassembly of loader 53.8 (`docs/os4-boot-chain.md` §5.4). `bd_t`: `arch/powerpc/include/asm/u-boot.h` of U-Boot 2014.04, in the variant without a register base field, which a 74xx board such as the AmigaOne uses; the offsets +0x00, +0x04, +0x2C, +0x30 and +0x34 then agree. The loop on a bus clock of 0 was read in the kernel and seen as silence in the emulator.
[^dtb]: Disassembly of amigaboot 53.21 (x5000-emu, `docs/x5000-boot-sd.md` §7.1, §7.6) and of loader 53.8 (`docs/os4-boot-chain.md` §5.7, step 8).
[^direct]: Boot code of the emulator and its comparison with the real firmware: x5000-emu, `docs/os4-boot-chain.md` §10. The clock values are those that the kernel log of such a start prints.
[^kernel]: Disassembly of loader 53.8, values from the simulation with the stock kicklayout (x5000-emu, `docs/os4-boot-chain.md` §5.13, §6.5, §11.2). That `HAL_start` reads neither r3 nor r4: disassembly of kernel 53.89. The line of the memory node: log of the debug kernel 53.89 on the emulated X5000.
[^lcache]: Disassembly of loader 53.8, 0x01000D84 to 0x01000DEC; x5000-emu, `docs/os4-boot-chain.md` §5.12, which also quotes the log line (debug kernel 53.89, direct boot of the emulator). Register and bit names, reserved bits, the condition for the flush and the order of flush and disable: e5500 Core Reference Manual Rev. 4, tables 2-14 and 2-19. The value after the kernel's set-up in the emulator: `new registers: ... l2csr0 = 0x80000002`. The consequences for a board are our conclusions from the instructions.
[^others]: [BBoot](https://codeberg.org/qmiga/bboot), state of December 2026: the call of the `EXEC` file and the source of the command line in `bboot.c`, the load addresses and the board structures in `brd_pegasos2.c` and `brd_amigaone.c`, the device tree changes in `brd_pegasos2.c`. BBoot is a third party's replacement that these loaders accept, so it shows a sufficient hand-over, not necessarily the one of the original firmware programs.
