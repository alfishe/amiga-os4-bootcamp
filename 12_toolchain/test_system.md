[← Home](../README.md) · [Toolchain](README.md)

# A System to Test On — Real Machines, Public QEMU Machines, Getting a Program Across

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 Final Edition and its updates; QEMU machines `amigaone`, `pegasos2` and `sam460ex` as documented for QEMU 10 and later. What was run for this knowledge base and what was only read is marked in each section

## Overview

A cross compiler gives you a program for AmigaOS 4, and nothing to start it on. This guide is about the other half: a system that runs AmigaOS 4, either a real machine or an emulated one, and a way to carry a file from your computer to it. It is the step between [Cross Compiling](cross_compiling.md), which ends with a finished binary, and everything that needs a running system.

There is no free AmigaOS 4. The system is sold per machine, and an emulator needs the edition of the machine it imitates. **Three editions can be bought as a download today, and two of them fit a machine that QEMU models**: the Pegasos II and the Sam460ex. That is the cheapest way in for a developer who owns no Amiga.

This knowledge base cannot give you a tested installation walk-through for it, and says so here instead of at the end. Our own Pegasos II and Sam460ex systems ran in QEMU, but their disks were filled by a script and not by the installer of a bought disc, and most examples of the base ran on a private model of the X5000 that is not published. The sections below therefore separate three kinds of statement: what the QEMU project documents, what we ran, and what nobody here has tried.

You need a program compiled as in [Cross Compiling](cross_compiling.md). If you have never sat in front of an Amiga, read [First Steps on a Running System](../00_overview/os4_for_posix_programmers.md#first-steps-on-a-running-system) once the desktop is up: it says how to open a Shell and start a program there.

---

## Which Way

```mermaid
flowchart TD
    A{"Do you own a machine<br/>that runs AmigaOS 4?"}
    A -->|"yes"| R["Use it. Transfer by network<br/>or USB stick"]
    A -->|"no"| B{"What do you<br/>want to test?"}
    B -->|"logic of a program:<br/>files, GUI, network"| Q["Public QEMU machine:<br/>pegasos2 or sam460ex,<br/>with the edition for it"]
    B -->|"AltiVec code"| P["pegasos2 with its<br/>default G4 processor"]
    B -->|"speed, timing, caches,<br/>a 64-byte cache line,<br/>the A1222 without FPU"| H["Real hardware only:<br/>ask a user to test"]
    Q --> T["Transfer over user-mode<br/>network or an ISO image"]
    P --> T
    R --> S["Open a Shell,<br/>run the program"]
    T --> S
```

| Way | You must have | Covers | Does not cover |
|---|---|---|---|
| Real machine | the machine and its edition of the system | everything on this one machine | the other machines |
| Public QEMU machine | QEMU, the bought edition for that machine, for two of the three machines a firmware file | logic, system calls, crashes; AltiVec on the G4 models | speed, timing, caches, the on-board devices that QEMU does not model |
| Private X5000 emulator of this knowledge base | – | – | it is not published, so you cannot rebuild the systems behind our "emulated X5000" footnotes; a result from it is a hint for a real X5000, not a set-up to copy |

---

## What Can Be Bought

Hyperion Entertainment sells AmigaOS 4.1 Final Edition as a download for three machines. This is the list of its direct-download page in December 2026:[^shop]

| Edition | Fits | Remark of the seller |
|---|---|---|
| Final Edition for Pegasos 2 | a Pegasos II; the QEMU machine `pegasos2` | – |
| Final Edition for AmigaOne 500/Sam460 | a Sam460ex, Sam460cr or AmigaOne 500; the QEMU machine `sam460ex` | – |
| Final Edition for Classic | an Amiga 1200, 3000 or 4000 with a PowerPC card | emulators such as WinUAE and FS-UAE "are not officially supported platforms" |

Editions for the AmigaOne XE, the Sam440ep, the X1000 and the X5000 are not on that page. Boxed versions go through dealers, according to the same site; which dealer still has which edition was not checked. The X5000 and the A1222 are sold with their system. Prices are shown only in the check-out and are not given here.

The pages do not mention QEMU, neither as allowed nor as forbidden. Read the license that comes with the download before you decide; this knowledge base gives no legal opinion.

All three pages recommend registering the copy on Hyperion's website, because registration "will be required for downloading possible future updates and bugfixes". The updates matter for a test system: a Final Edition disc of 2014 has the modules of 2014, and your users may have FE Update 1, 2 or 3. [Versions](../00_overview/os_versions.md#milestones-for-developers) says what each step adds, and [Regressions](../16_updates/regressions.md) what each step broke.

---

## The Public QEMU Machines

QEMU has four machine models of this family; the fourth, `pegasos1`, is the first Pegasos, for which no AmigaOS 4 exists. Its documentation calls them boards "primarily used for running Amiga like OSes", says of the AmigaOne and the Sam460ex that their U-Boot was changed for AmigaOS 4, and then gives instructions for Linux only.[^qemu]

| | `amigaone` | `pegasos2` | `sam460ex` |
|---|---|---|---|
| Board | AmigaOne XE | Pegasos II | Sam460ex |
| Processor | 7457 (G4); `-cpu` also takes `g3`, `750cxe`, `750fx`, `750gx` | 7457 (G4); also `g3`, `750cxe` | 460EX |
| AltiVec | with the G4 | with the G4 | no |
| Cache line | 32 bytes | 32 bytes | 32 bytes |
| Edition of AmigaOS 4.1 | for the AmigaOne; **not among the downloads** | Final Edition for Pegasos 2 | Final Edition for AmigaOne 500/Sam460 |
| Firmware | U-Boot, changed, source lost; to be cut out of an updater file from Hyperion's download page | Open Firmware, closed; to be cut out of an updater file of the maker, kept by the Internet Archive | U-Boot, **included in QEMU** |
| Start without the firmware file | BBoot | BBoot | – |
| Disk controller of the model | IDE in the VIA south bridge | IDE in the VIA south bridge | SiI3112 SATA card, two ports |
| Graphics of the model | a PCI VGA card; `ati-vga` as an option | a PCI VGA card | SM501 on board |
| Ran for this knowledge base | no | yes, exec 54.30, started with BBoot | yes, exec 54.30 |

For the newcomer the table reduces to one choice. **Take `sam460ex` if you want the fewest parts:** its firmware comes with QEMU and its edition can be bought. **Take `pegasos2` if you need AltiVec**, and plan for a firmware file or for BBoot. The `amigaone` model is useful only to somebody who already owns the edition for the AmigaOne.

### Firmware

The two firmware files cannot be shipped with QEMU, so its documentation tells you to cut them out of update files that the makers published. The commands are the documentation's:[^qemu]

```sh
# amigaone: the last 512 KiB of the updater image from Hyperion's download page
tail -c 524288 updater.image > u-boot-amigaone.bin

# pegasos2: 512 KiB out of the updater up050404 of bPlan
tail -c +85581 up050404 | head -c 524288 > pegasos2.rom
```

Neither file was used here. The `amigaone` firmware also cannot run the usual VGA BIOS of QEMU; the documentation names a replacement file and passes it with `romfile=`.

### Starting Without the Firmware: BBoot

BBoot is a small boot loader written for exactly this case. It takes the place of the second-level boot loader (`amigaboot.of` on the Pegasos II, `slb_v2` on the AmigaOne) and needs no firmware file: on `pegasos2` it runs on the small Open Firmware that QEMU has built in, on `amigaone` without U-Boot. It reads the Kickstart modules from a ZIP archive that QEMU puts into memory, and starts the loader of AmigaOS. It has no disk drivers and no boot menu.[^bboot]

The archive is not part of BBoot and not on any download page: you pack the `Kickstart` directory of your own installation, the one with the file `Kicklayout`, as described in [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md). BBoot starts the first configuration of that file. The start line of its read-me, for QEMU 8.1 or later:

```sh
qemu-system-ppc -M pegasos2 -kernel bboot -initrd Kickstart.zip
```

Options for the AmigaOS kernel go into `-append`, for example `-append "serial debuglevel=3"`. For `amigaone` the same options need QEMU 10.0 and BBoot 0.8; the machine itself exists since 8.2, and the read-me gives a longer line with two `-device loader` options for the older versions.

This is what "a changed start" means in the footnotes of this knowledge base. Our Pegasos II ran this way, with BBoot 0.8, so everything it shows before the loader of AmigaOS is the emulator's and not the board's. Our Sam460ex ran with the U-Boot that QEMU carries. In both systems the disk was filled by a script instead of the installer, and the Pegasos II used a graphics driver that is not Hyperion's. The complete list is in [The Test Systems](../15_references/README.md#the-test-systems).

BBoot does not solve the first installation: with no disk drivers it cannot start a disc, and the archive it needs comes from a system that is already installed. The read-me describes a second way, with the firmware file, in which BBoot and the archive lie on the hard disk. Neither way from a bought disc image to a first desktop was gone here.

### A Command Line, as Far as It Is Documented

The QEMU documentation shows how each machine starts a Linux disc. The lines below are those lines with the name of the disc image replaced; **none was run here in this form**, and an AmigaOS installation from them was not tried:[^qemu]

```sh
# sam460ex: the documentation puts the CD drive on the second port of the SATA card
qemu-system-ppc -machine sam460ex -serial stdio \
    -drive if=none,id=cd,format=raw,file=AmigaOS41FE.iso \
    -device ide-cd,drive=cd,bus=ide.1

# pegasos2 with its firmware file; -device VGA,romfile="" because
# the firmware cannot run the VGA BIOS of QEMU
qemu-system-ppc -machine pegasos2 -bios pegasos2.rom \
    -cdrom AmigaOS41FE.iso -device VGA,romfile="" -serial stdio
```

What you type at the firmware prompt to start the AmigaOS disc on a real board is in [Boot by Machine](../02_boot/boot_by_machine.md); for the Pegasos II the installation guide cited there gives the commands. Whether the emulated boards accept them unchanged is not documented and was not tested here. How much memory each model accepts is not stated in the QEMU documentation either.

`-serial stdio` is worth keeping in every line: it puts the first serial port of the board into your terminal, and that is where the kernel writes its debug output and its crash reports when asked to ([Kernel Debug Output](../13_diagnostics/kernel_debug_output.md)).

### Network

The transfer methods below need a network card in the guest, and the driver for it must be on the disc. The Final Edition discs for the PowerPC boards carry drivers for four PCI chips: RTL8139, RTL8169, 3Com and VIA Rhine, besides the RTL8029 that the Classic disc also has.[^net] QEMU models the RTL8139 as the device `rtl8139`:

```sh
    -netdev user,id=n0 -device rtl8139,netdev=n0
```

With `-netdev user` QEMU itself plays router and DHCP server; the guest reaches the host under the address 10.0.2.2, and nothing can reach the guest from outside. This pair is what our emulated X5000 used for every example of the base, and the Pegasos II system had an `rtl8139.device` unit as well. On the real boards the same driver does not serve the on-board port: the Pegasos II uses `via-rhine.device` for it and the Sam460ex `ppc460ex_eth.device`, and neither was seen running here.

In AmigaOS the card must be made known once, in the network part of the installer or later in the preferences; [bsdsocket.library](../10_networking/bsdsocket.md) describes the stack behind it.

---

## Getting a Program Across

A program is one file. It must arrive unchanged and get its execute bit, one of the protection bits that AmigaOS keeps for each file ([Examining Objects](../05_dos/examining_objects.md)).

| Way | Works with | Needs on the Amiga side | Status here |
|---|---|---|---|
| HTTP request from the guest to the host, automated: `tools/os4run.py` | QEMU with `-netdev user` | Python 2.5, part of AmigaOS | used for all examples, on the emulated X5000 |
| HTTP request by hand | any machine that reaches your computer | Python 2.5, or `wget` from FE Update 3 on | the calls are those of `os4run.py`; the line below was not run |
| USB stick with FAT32 | real machines | nothing: FAT is always present and mounted automatically | file system tested on the emulated X5000; a stick on a real machine not tried |
| ISO image as a CD drive | QEMU | nothing | not tried |
| LhA archive, by any of the ways above | all | `LhA`, part of the system | the archive of [Building Projects](building_projects.md) was unpacked and tested in the guest |
| SFTP through `ssh2-handler` | systems with FE Update 2 or Enhancer Software | mounting the handler | not tried |
| FTP, SMB | real machines | third-party programs | not examined |

### By Network, Automated

[os4run.py](../tools/os4run.py) compiles, transfers, starts and returns the output; [Cross Compiling, Step 3](cross_compiling.md#step-3-run-it-in-a-guest) shows it at work. It was written for a QEMU guest with user-mode networking and is fixed to it in two places: the server listens on 127.0.0.1 only, and the agent that runs in the guest asks the address 10.0.2.2.

For a real machine both would have to change: the server would have to listen on the address of your network card, and the agent would have to ask that address. We have not done this. Mind that the server has no password: whoever reaches the port can fetch the queued programs and post answers. On a network that is not yours alone, use one of the manual ways.

### By Network, by Hand

Serve the directory with the program from the host:

```sh
python3 -m http.server 8000          # serves the current directory; stop it with Ctrl-C
```

In a Shell of the Amiga, fetch the file to the RAM disk, make it executable and start it. `HOST` is 10.0.2.2 in a QEMU guest with user-mode networking and the address of your computer otherwise:

```text
python -c "import urllib;open('RAM:sysinfo','wb').write(urllib.urlopen('http://HOST:8000/sysinfo').read())"
Protect RAM:sysinfo rwed
RAM:sysinfo
```

`urllib.urlopen()` and the write to `RAM:` are the calls that the agent of `os4run.py` makes; this one-line form was not run. FE Update 3 installs `wget`, which does the same as the first line; earlier releases have none.[^wget]

### By USB Stick

FAT32 is the file system to use for exchange with another computer: its handler, CrossDOSFileSystem, is part of the system and a stick is mounted when it is plugged in, under a device name that begins with `USB`, such as `USB1:`.[^fat] Three properties matter for a program file:

- FAT has no protection bits. Run `Protect NAME rwed` after copying if the Shell says `file is not executable`, or carry an LhA archive, which stores the bits.
- Keep names short. A name of more than 106 characters was created and then not found again.
- Copy the file to the hard disk or to `RAM:` and start it there; pulling the stick while a file on it is open ends in a requester that demands the volume back.

All of this comes from the emulated X5000, where the "stick" was an emulated USB device. We have not carried a file to a real machine this way.

### Bringing a File Back

Results travel the same ways in the other direction: copy to the stick, or post over HTTP. `os4run.py` does the latter for the text that a program prints. It has no command for a binary file, such as an icon made in the guest; the manual way for that, a `POST` from Python in the guest to a server of your own on the host, was not tried here. The plain `http.server` above only serves and does not accept files.

---

## What an Emulator Shows and What Not

[Hardware Platforms](../00_overview/hardware_platforms.md#what-the-differences-mean-for-programs) lists the range that one binary meets. This is how much of it a public QEMU machine lets you test:

| Risk | Testable in QEMU | How, or why not |
|---|---|---|
| Little memory | partly | start the guest with a small `-m`. The smallest size that each model accepts with AmigaOS was not tried |
| Old system release | yes | install the disc without updates; then one update per copy of the disk image |
| System without Enhancer Software | yes | a fresh installation has none of it |
| AltiVec, and the path without it | yes | `pegasos2` with the default G4 has it, `-cpu g3` and `sam460ex` do not. An AltiVec function gave the right result on our emulated Pegasos II |
| 64-byte cache line | **no** | only the X1000 and the X5000 have it, and neither has a public model |
| No floating-point unit (A1222) | **no** | no public model |
| Speed, frame rate, timing | **no** | the clock rates and timings of an emulator are its own |
| Caches, DMA without a cache flush, shared interrupt lines | **no** | QEMU has no caches; a driver that forgets a flush works there and fails on a board |
| Graphics cards and their drivers | hardly | the models have a simple card. Radeon HD and RX, Warp3D Nova and OpenGL ES 2 need hardware |

A program can report itself what the system under it offers, and that line belongs into every test report.

---

## Complete Example: What Does This Test System Cover?

The program prints the properties from the table above that a program can ask for. Compile it as in [Cross Compiling](cross_compiling.md) with `-lauto`, which opens expansion.library:

```c
#include <exec/exectags.h>
#include <exec/execbase.h>
#include <exec/memory.h>
#include <expansion/expansion.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <proto/expansion.h>
#include <stdio.h>

int main(void)
{
    uint32 type = MACHINETYPE_UNKNOWN, vector = VECTORTYPE_NONE;
    uint32 family = CPUFAMILY_UNKNOWN, line = 0;
    CONST_STRPTR machine = NULL, cpu = NULL;
    struct Library *exec = (struct Library *)SysBase;

    IExpansion->GetMachineInfoTags(GMIT_Machine, &type,
                                   GMIT_MachineString, &machine, TAG_DONE);
    IExec->GetCPUInfoTags(GCIT_Family, &family, GCIT_ModelString, &cpu,
                          GCIT_VectorUnit, &vector,
                          GCIT_CacheLineSize, &line, TAG_DONE);

    printf("machine    type %lu, %s\n", type, machine ? machine : "no name");
    printf("CPU        %s\n", cpu ? cpu : "unknown");
    printf("exec       %u.%u\n", exec->lib_Version, exec->lib_Revision);
    printf("memory     %lu MB in all, %lu MB free\n",
           (uint32)(IExec->AvailMem(MEMF_TOTAL) >> 20),
           (uint32)(IExec->AvailMem(MEMF_ANY) >> 20));
    printf("AltiVec    %s\n", vector == VECTORTYPE_ALTIVEC ? "yes" : "no");
    printf("FPU        %s\n", family == CPUFAMILY_E500 ? "emulated" : "hardware");
    printf("cache line %lu bytes\n", line);
    return RETURN_OK;
}
```

Compiles; not run. The single calls are those of the examples in [Hardware Platforms](../00_overview/hardware_platforms.md#asking-for-the-machine) and [Cross Compiling](cross_compiling.md#step-1-compile), which ran on the emulated X5000 and printed type 9, a 64-byte cache line and exec 53.89 there. The family is the only hint about the floating-point unit, as [PowerPC for AmigaOS 4](../17_powerpc/powerpc_for_os4.md) explains.

---

## A Test Bench for Drivers

A driver needs more of the test system than an application: a card to drive, the serial log, and a way to load a new build without a restart. The driver guides of this base built that bench on the private X5000 model, with an emulated RTL8139 network card and an ES1370 sound card. The same two devices exist in every QEMU, as `-device rtl8139` and `-device ES1370`, and can be added to `pegasos2` and `sam460ex`; **that combination was not run here**, apart from the network card on the Pegasos II.

What carries over from the guides without change: the serial log through `-serial stdio`, the transfer of a build with `os4run.py`, and the monitor and GDB connection of [Inspecting a Live System](../13_diagnostics/live_inspection.md), except for the script there that finds the kernel's structures, which knows the X5000 kernels only. What a driver author must test on a board is the "no" rows of the table above. [PCI Drivers](../14_driver_development/pci_drivers.md) says at each step what the emulator did not check.

---

## Best Practices

1. Keep one disk image per system release, and test on the oldest one that your read-me promises.
2. Keep one image without Enhancer Software and without your own earlier installations: that is what a new user has.
3. Put the output of the example above into every test report.
4. Start the guest with `-serial stdio` and keep the log of a crash.
5. Copy a program to `RAM:` or the hard disk before you start it, never from the stick.
6. Do not publish timings from an emulator as timings of a machine.
7. For the "no" rows, find a user with that machine before the release, not after it.

## Pitfalls

### 1. "It Ran in QEMU": Conclusions About the Board

The emulated machine starts in a way no real one does, with other firmware and often another disk controller and graphics card. A program that only calls the system does not notice. A statement about firmware variables, boot menus, on-board network or sound made from such a system is a statement about the emulator.

### 2. The Wrong Edition

The Final Edition is one disc per machine, each with the kernel, the loader and the drivers of that machine. Buy the edition of the model you start: the one for the Pegasos II for `pegasos2`, the one for the Sam460 for `sam460ex`. [Final Edition and Update 1](../16_updates/final_edition_and_update1.md#the-three-discs-of-2014-are-not-the-same) compares the discs.

### 3. The File Arrives, the Bit Does Not

```text
> RAM:sysinfo
file is not executable
> Protect RAM:sysinfo rwed
> RAM:sysinfo
```

A file written by Python or copied from FAT can lack the execute bit. `Protect` sets it; an LhA archive keeps it.

---

## Troubleshooting

| Symptom | Cause | Cure |
|---|---|---|
| `file is not executable` | execute bit missing | `Protect NAME rwed` |
| `requires newlib.library 53.xx or newer!` | the program needs a newer C library than this release has | [The Library Version Trap](cross_compiling.md#the-library-version-trap) |
| the guest does not reach 10.0.2.2 | no network card, no driver, or the interface was never configured | add `-netdev user` with a card the disc has a driver for; configure it in the network preferences |
| `os4run.py` on a real machine gets no answer | server bound to 127.0.0.1, agent fixed to 10.0.2.2 | see [By Network, Automated](#by-network-automated) |
| QEMU refuses `-kernel` on `amigaone` | QEMU older than 10.0 | newer QEMU, or the `-device loader` form of the BBoot read-me |
| BBoot does not find a module that is in `Kickstart.zip` | BBoot compares names with regard to case, AmigaOS does not; the read-me names `SFSFileSystem` against `SFSFilesystem` | make the name in `Kicklayout` and the name in the archive the same, letter by letter |
| BBoot shows nothing | it writes to the serial port | `-serial stdio` |
| black window, nothing on the serial port | firmware file missing or wrong, or no boot device chosen | compare with the Linux lines of the QEMU documentation first: they separate a QEMU problem from an AmigaOS problem |

## FAQ

**Is there a free or trial version of AmigaOS 4?** None is offered on the pages cited here.

**Can I use the Classic edition in UAE?** The seller says that such emulators are not officially supported. Our Classic system ran in a UAE with the processor core of QEMU, with unpacked files instead of an installation; it is described in [The Test Systems](../15_references/README.md#the-test-systems) and is no recipe.

**Why do your footnotes say "emulated X5000" if I cannot get one?** Because that is where the statement was checked. The model is private. The kernel and the libraries in it are those of FE Update 1 to 3 for the X5000, so what the footnote says about exec, dos or Intuition holds for those versions; what it says about devices holds for that model.

**Which machine do most users have?** No reliable figure was found: [Hardware Platforms](../00_overview/hardware_platforms.md#what-is-not-known).

## What Is Not Known

- An installation of a bought edition in QEMU from the disc image to the desktop: not done here.
- Whether Hyperion's license allows the use in an emulator: not examined.
- Memory limits of the three models under AmigaOS; sound and USB devices of the models under AmigaOS.
- A file transfer to a real machine by any of the ways above: not tried here.

---

## References

- [QEMU: AmigaNG boards](https://www.qemu.org/docs/master/system/ppc/amigang.html), and [network options](https://www.qemu.org/docs/master/system/invocation.html) of the QEMU manual
- [BBoot](https://codeberg.org/qmiga/bboot), read-me
- Hyperion Entertainment, [direct downloads](https://www.hyperion-entertainment.com/index.php/where-to-buy/direct-downloads)
- [os4run.py](../tools/os4run.py)

## See Also

- [Cross Compiling](cross_compiling.md): from the source to the binary, and `os4run.py` at work
- [First Steps on a Running System](../00_overview/os4_for_posix_programmers.md#first-steps-on-a-running-system): Shell, volumes, starting a program
- [Hardware Platforms](../00_overview/hardware_platforms.md): all machines, and what differs for a program
- [Boot by Machine](../02_boot/boot_by_machine.md): what each firmware expects
- [The Test Systems](../15_references/README.md#the-test-systems): what was not genuine in ours
- [File System Catalog](../05_dos/filesystem_catalog.md): FAT and the others
- [Building Projects](building_projects.md): archive and release

[^shop]: Hyperion Entertainment, [direct downloads](https://www.hyperion-entertainment.com/index.php/where-to-buy/direct-downloads) and the three product pages linked there, read on 24 December 2026; the sentence on dealers is from [Where to buy](https://www.hyperion-entertainment.com/index.php/where-to-buy). Which edition fits which QEMU machine is our conclusion from the machine names.
[^qemu]: [QEMU documentation, AmigaNG boards](https://www.qemu.org/docs/master/system/ppc/amigang.html): devices, processors, firmware and the commands. Cache line and AltiVec per board: [Hardware Platforms](../00_overview/hardware_platforms.md#what-the-differences-mean-for-programs). Which models ran here: [The Test Systems](../15_references/README.md#the-test-systems).
[^bboot]: [BBoot](https://codeberg.org/qmiga/bboot), read-me: purpose, archive, command lines and QEMU versions. That our Pegasos II started with BBoot 0.8: its serial log, see [Boot by Machine](../02_boot/boot_by_machine.md).
[^net]: Drivers on the discs: [Classic and Native](../00_overview/classic_and_native.md) and [Final Edition and Update 1](../16_updates/final_edition_and_update1.md). `-netdev user` and the address 10.0.2.2: QEMU manual, network options. The unit `rtl8139.device.0` appears in a crash log of the emulated Pegasos II. On-board ports: [Programming the Pegasos II](../14_driver_development/machine_pegasos2.md) and [Programming the Sam460ex](../14_driver_development/machine_sam460ex.md).
[^wget]: `wget` 1.14 is new in the archive of FE Update 3: [Final Edition Update 3](../16_updates/update3.md). Python 2.5 has been part of the system since the update of July 2007: [Versions](../00_overview/os_versions.md).
[^fat]: [File System Catalog](../05_dos/filesystem_catalog.md#fat) and [Disks and Partitions](../09_devices/disks_and_partitions.md), both from the emulated X5000. That FAT stores no Amiga protection bits is our conclusion from the format, which has no field for them; how CrossDOSFileSystem reports the bits of such a file was not tested.
