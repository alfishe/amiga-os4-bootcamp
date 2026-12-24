[← Home](../README.md) · [Toolchain](README.md)

# SDK Layout — Headers, Autodocs, Libraries, Tools

> **Type**: reference
> **Applies to**: AmigaOS 4.1 SDK 54.25 (12.6.2026), as installed in a cross-compiler image, compared with the original installer archive; history from SDK 53.24 (2013) on in a section of its own

## Overview

The SDK (Software Development Kit) is the only official description of the AmigaOS 4 API: headers that the compiler reads, autodocs that explain each function, C runtimes to link against, and a large collection of ported libraries. This page says what is where, which of two files with the same name the compiler takes, and where the documentation has holes. How to use the SDK from another computer is the subject of [Cross Compiling](cross_compiling.md); the choice between the C libraries is explained in [C Runtimes](c_runtimes.md).

Counts were taken from the files of one installation: the copy inside the container image `walkero/amigagccondocker:os4-gcc11`. It holds everything a cross compiler needs, but not the programs that run on the Amiga, and it adds much that Hyperion's SDK does not contain: clib4, SDL, curl, GL4ES and others. See [Image and Installer](#image-and-installer).

---

## Versions

The SDK is a bundle. Each part has its own version, in text files at the top level `[SDK]`:

| File | Content |
|---|---|
| `SDK-Version.txt` | `SDK 54.25 (12.6.2026)` |
| `dos_sdk_version.txt` | `dos_sdk 54.136 (24.9.2025)` |
| `execsg_sdk_version.txt` | `execsg_sdk 54.32 (26.10.2023)` |
| `usb_stack_sdk_version.txt` | `usb_stack_sdk 53.30 (2.7.2025)` |

These numbers describe the *interface description*, not the system you run on. A machine with exec 53.89 accepts programs built with SDK 54.25, but lacks the methods that came later. [Interface Catalog](../15_references/interface_catalog.md#methods-the-sdk-declares-but-the-system-lacks) lists them, also for exec 54.30 and 54.57.

---

## Top Level

On an Amiga the root is the assign `SDK:`. The counts are those of the image. The lower part of the table is only in the installer archive `[SDK]`.

| Directory | Files | Content |
|---|---|---|
| `include/` | 1,422 | system headers, interface descriptions, network headers |
| `newlib/`, `clib2/`, `clib4/` | 129, 105, 175 | the three C runtimes: headers, startup code, link libraries. **`clib4/` is an addition of the image** |
| `local/` | 22,538 | ported libraries for each C runtime, most of them additions of the image |
| `Documentation/` | 339 | autodocs and manuals |
| `Examples/` | 797 | example programs, many with compiled binaries |
| `Tools/` | 2 | `set_defGCC`, a script that selects the default compiler |
| `gcc/` | installer only | the native compilers GCC 6.4.0, 8.4.0, 11.5.0 |
| `vbcc/` | installer only | the vbcc compiler, with its own C library |
| `C/`, `S/`, `Data/` | installer only | 34 native commands, start-up scripts, data of `FDTrans` and abc-shell |

The manual contradicts itself about the versions: chapter 4 calls both 8.4.0 and 11.5.0 experimental, and two paragraphs later recommends 8.4.0 as the default because it is well tested. It says of 11.5.0 that it generates faster code `[SDK]`. GCC 6.4.0 is included for the SPE unit of the A1222; see [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md#floating-point).

### Native Commands

These programs are in `C/` of the SDK 54.25 installer (`base.lha`) `[SDK]`. Most are old: `gdb`, `make`, `gmake`, `sh`, `tar`, `gzip`, `distcc` and `ModList` are the same files, byte for byte, as in SDK 53.24 of 2013.

| Command | Purpose | Documentation |
|---|---|---|
| `idltool` | generates headers, stubs and a library skeleton from an interface description | `Documentation/Tools/IDLTool`; [Writing a Library](../04_executables/writing_a_library.md) |
| `BumpRev` | counts up a version number and writes it into a header | `Documentation/Tools/BumpRev`; [Building Projects](building_projects.md) |
| `CatComp`, `localize` | translate text catalogs | `Documentation/Tools/Locale`, `Localize` |
| `DOSList`, `StackUse` | new in 54.25: list volumes, devices and assigns; list processes and tasks with stack size and stack used `[Inferred]` from the strings | none found |
| `usbiotrace`, `usblogtrace` | new in 54.25: print the I/O and log events of the USB stack; they use the hooks of `usbresource.library` | `Documentation/Tools/usbiotrace`, `usblogtrace` |
| `USBSnoop`, `FSTest`, `FSVPTool`, `MakeAudioMode` | from 53.30 on: tools for USB, file systems and AHI | only for `MakeAudioMode` |
| `DosPatchFinder`, `FileHandleScan`, `MakeLongPath`, `RomTags`, `Scan` | from 53.34 on: tests and searches around DOS | none found |
| `Expunge` | asks unused libraries to leave memory | `Documentation/Tools/Expunge.doc` |
| `ListDynDep` | showed which shared objects a program needs. **Removed in 54.25**; in 53.30 to 54.16. The documentation is still there. `ppc-amigaos-readelf -d` does the job on the cross compiler | `Documentation/Tools/ListDynDep` |
| `ModList` | lists the resident modules of the running system | `Documentation/Tools/ModList` |
| `autodoc` | extracts autodocs from source files | none found |
| `gdb` | GNU debugger 6.3 | `Documentation/Debugger`; [Debugging Programs](debugging_programs.md) |
| `make`, `gmake`, `sh`, `tar`, `gzip`, `distcc` | ports of the GNU tools | `Documentation/Tools/Make` |

`make` runs commands with the AmigaDOS shell, `gmake` with a Unix-like shell `[SDK]` (`Documentation/Tools/Make/README.AmigaOS`). A makefile written for one usually fails with the other.

---

## Headers

`include/include_h/` holds 1,236 header files. The same interface appears in up to six forms:

| Path | Example | Content | Use it? |
|---|---|---|---|
| `proto/` | `proto/exec.h` | declares the library base and the interface pointer, then includes the right file below | **yes, always this one** |
| `interfaces/` | `interfaces/exec.h` | the structure of function pointers, for example `struct ExecIFace` | included by `proto/`; read it to look up a method |
| `inline4/` | `inline4/exec.h` | macros that turn `FindTask(x)` into `IExec->FindTask(x)` | only with `__USE_INLINE__` |
| `clib/` | `clib/exec_protos.h` | 3.x prototypes | no; the 68k branch of `proto/` |
| `inline/`, `pragma/`, `pragmas/` | `inline/exec.h` | 3.x register calls for GCC, SAS/C and others | no |
| `ppcinline/` | 4 files | PowerPC calls of other systems | no |

A `proto/` header picks the branch with the macro `__amigaos4__`, which the compiler defines `[SDK]` `proto/exec.h`. The old files stay so that one source can be compiled for both systems.

Three macros change what `proto/` declares `[SDK]` `proto/exec.h`:

| Macro | Effect |
|---|---|
| `__NOLIBBASE__` | no declaration of `SysBase` and the like |
| `__NOGLOBALIFACE__` | no declaration of `IExec` and the like; needed when the interface pointer is a local variable or a structure field, as in a library or driver |
| `__USE_INLINE__` | also includes `inline4/`. The macros have common names such as `Wait`, `Insert`, `Signal`, `Remove` and collide with other code |

The other directories hold structures and constants, sorted by subsystem as in 3.x: `exec/`, `dos/`, `intuition/`, `graphics/`, `devices/`, `libraries/`, `gadgets/`, `classes/`, `images/`. `usb/`, `expansion/pci.h` and `exec/exectags.h` are examples of files without a 3.x ancestor. `reaction/reaction_macros.h` has macros for building GUIs.

### Interface Descriptions

`include/interfaces/` contains 111 XML files and their document type `library.dtd`. They are the source: `idltool` generates `proto/`, `interfaces/`, `inline4/` and `clib/` from them, as the first comment of each generated file says `[SDK]`. The XML also says something the headers do not, the register and slot of the 68k function behind each method:

```text
<method name="AllocateTagItems" result="struct TagItem *" m68kslot="6">
  <arg name="numTags" type="ULONG" m68kreg="D0"/>
</method>
```

`m68kslot` counts from 0 at the first public function, which lies at −30 from the library base; every jump takes 6 bytes. The offset is therefore −30 − 6 × slot: −66 for slot 6, which is the offset that follows from the 3.x function list `utility_lib.fd` `[Inferred]`. A disassembler script for 68k programs can take its names from here.

### Network Headers

`include/netinclude/` belongs to the Roadshow TCP/IP stack: `proto/bsdsocket.h`, `sys/socket.h`, `netinet/`. The C runtimes have files with the same names, for example `netdb.h`, `sys/socket.h` and `errno.h`. The runtime's version is found first; see the next section. [Sockets](../10_networking/bsdsocket.md) explains when each fits.

---

## Which File Wins

The compiler driver adds the SDK directories with `-idirafter`, in this order `[RE]` (`ppc-amigaos-gcc -dumpspecs`, GCC 11.5.0):

| Order | Directory | Remark |
|---|---|---|
| 1 | directories given with `-I`, then `-isystem` | yours |
| 2 | headers of the compiler itself | `stddef.h`, `stdarg.h`, `altivec.h` |
| 3 | `newlib/include` (or `clib2/`, `clib4/`) | chosen with `-mcrt=` |
| 4 | `local/newlib/include` (or `clib2/`, `clib4/`) | |
| 5 | `include/include_h` | |
| 6 | `include/netinclude` | |
| 7 | `local/common/include` | last |

Libraries are searched in a similar order: `newlib/lib`, `local/newlib/lib`, `local/common/lib`.

The last place of `local/common/include` has a practical effect: a file there is invisible if the system headers have one of the same name. In the examined installation this concerns 143 files, and all 143 differ. One is `amiga_compiler.h`, harmless. The other 142 are OpenSSL:

| Directory | `OPENSSL_VERSION_TEXT` | Belongs to |
|---|---|---|
| `include/include_h/openssl` | `OpenSSL 4.1.0 23 Oct 2026` | `amissl.library` |
| `local/common/include/openssl` | `OpenSSL 3.5.7 9 Jun 2026` | the static `libcrypto.a` and `libssl.a` in `local/*/lib` |

A program that includes `openssl/ssl.h` and links with `-lssl -lcrypto` is therefore compiled with the 4.1.0 headers and linked with 3.5.7 code. This was confirmed with the compiler and all three runtimes `[RE]`. Put the matching headers first, with `-isystem`. The solid arrows show the default, in which the 3.5.7 headers are never reached; the dotted one shows what `-isystem` changes:

```mermaid
flowchart LR
    subgraph C["Compile: the first match wins"]
        INC["include openssl/ssl.h"] --> H1["include/include_h<br/>4.1.0 headers"]
        INC -.->|"with -isystem"| H2["local/common/include<br/>3.5.7 headers"]
    end
    subgraph L["Link: the first match wins"]
        LIB["-lssl -lcrypto"] --> L1["newlib/lib<br/>no such file"]
        L1 --> L2["local/newlib/lib<br/>3.5.7 code"]
    end
    H1 --> P["Program: 4.1.0 headers<br/>with 3.5.7 code"]
    L2 --> P
```

*Directories and versions of SDK 54.25 in the examined installation, runtime newlib `[RE]`.*

```sh
ppc-amigaos-gcc -isystem $SDK/local/common/include client.c -lssl -lcrypto
```

**`-I` does not work here.** GCC ignores `-I` for a directory that is already in its list of system directories, and the driver has put this one there. The directory keeps its last place, and the program still gets 4.1.0. `-v` shows the reason: `ignoring duplicate directory ... as it is a non-system directory that duplicates a system directory` `[RE]`.

---

## Link Libraries of the System

| Option | File | Content |
|---|---|---|
| `-lauto` | `libauto.a` | opens libraries and interfaces before `main()`, on demand: 67 libraries, classes and devices, plus the `debug` interface of exec |
| `-lamiga` | `libamiga.a` | functions of the old amiga.lib: `NewList`, `HotKey`, `CreateExtIO`. **Not** `DoMethod()` and `CoerceMethod()`: `amiga_lib.doc` describes them, but the library has only empty objects of that name and linking fails `[RE]`. Use `IIntuition->IDoMethod()` |
| `-ldebug` | `libdebug.a` | `kprintf()` and its family; use `IExec->DebugPrintF()` in new code |
| `-lunix` | `libunix.a` | Unix path names; see [C Runtimes](c_runtimes.md) |
| `-lm` | `libm.a` | empty with newlib and clib4, needed with clib2 |
| `-lsocket`, `-lraauto` | 8-byte files | empty archives, so that old makefiles still link |

With newlib, `IExec`, `IDOS`, `IUtility` and `INewlib` exist without `-lauto`; the startup code sets them `[RE]` (`newlib/lib/crtbegin.o`).

`libauto.a` calls `OpenLibrary()` with **version 0** `[RE]` (`autoinit_intuition_base.o`). It accepts every library, however old. If the library is missing, it prints `ERROR: Failed to open '...'.` and calls `abort()`. A program that needs a certain version must check `lib_Version` itself.

---

## Documentation

`Documentation/AutoDocs/` has 171 files, one per library, device, resource or class. Their names tell the kind:

| Ending | Subject | Example |
|---|---|---|
| none | library, device or handler | `exec.doc`, `timer.doc`, `con-handler.doc` |
| `_gc` | gadget class | `listbrowser_gc.doc` |
| `_ic` | image class | `label_ic.doc` |
| `_cl` | other BOOPSI class | `window_cl.doc`, `arexx_cl.doc` |
| `_dtc` | DataType class | `picture_dtc.doc` |
| `_dev`, `_lib` | a few devices and link libraries | `serial_dev.doc`, `amiga_lib.doc`, `debug_lib.doc` |

`dos` has three files: `dos.doc` for the current functions, `dos.obsolete.doc` for the replaced ones, and `dos.dospackets.doc` for the messages between DOS and file systems. Subdirectories `MCC/` and `MUI/` describe the MUI classes.

Not in the SDK, although programs use them: the autodocs of `ogles2.library` and of Warp3D Nova. See [3D Overview](../07_3d/3d_overview.md).

### Holes in the Autodocs

A method can be in the header and have no autodoc. The interface headers were compared with all autodocs `[SDK]`. A method counts as documented if its name appears in a table of contents, a `NAME` line or a `SYNOPSIS`, also in its variant with another ending (`...Tags`, `...TagList`, `...A`). Slots named as private, reserved or obsolete are left out.

| Interface | Public methods | No autodoc | Which |
|---|---|---|---|
| `ExecIFace` | 217 | 1 | `OwnerOfMem` |
| `DOSIFace` | 277 | 5 | `DoPkt0` to `DoPkt4`, the variants of `DoPkt` with a fixed number of arguments |
| `DebugIFace`, `MMUIFace` | 14, 6 | 0 | |
| `UtilityIFace`, `ElfIFace` | 74, 30 | 0 | |
| `ExpansionIFace`, `PCIIFace` | 24, 5 | 0 | |
| `IconIFace`, `DiskfontIFace` | 31, 24 | 0 | |
| `ApplicationIFace`, `PrefsObjectsIFace` | 21, 25 | 0 | |
| `GraphicsIFace` | 212 | 9 | the display database functions such as `AddDisplayInfo`, `WeighTAMatch`, `InitBoardTagList`; `SetDefaultMonitor` |
| `IntuitionIFace` | 222 | 24 | among them `LockGUIPrefs`, `GetMarkedBlock`, `SetDisplayBeepHook`, `FindMenuKey`, `IntuitionControlA`, `FindClass` |
| `LayersIFace` | 59 | 5 | `ComposeLayersA`, `GetOffScreenLayerBitMap`, `SetForegroundAlpha`, `SetLayerOverlayRect` |
| `LocaleIFace` | 29 | 2 | `Locale_DateToStr`, `Locale_StrToDate`; the character tests `IsAlpha` and so on share the entry `IsXXXX` |
| `AslIFace` | 11 | 4 | `AslAllocVec`, `AslFreeVec`, `AslControl`, `AslControlTags` |
| `SocketIFace` | 131 | 15 | the default domain and name server functions, `ChangeRouteTagList`, the packet filter functions `ipf_...` |

Several functions share one entry, so search the **text** of an autodoc and not only its table of contents: `HexToLongLong` is described under `HexToLong`. A name that is found says nothing about quality: some entries are one line. For the undocumented rest, the header gives the prototype, the examples may show a call, and the running system can be tested.

### How to Read the Version Marks

`(V53.72)` behind a function or tag means that it exists since that version *of the library in question*. `exec.doc` has 46 marks `(V50)` and 20 marks `(V51)`, but only 13 for V53 and 4 for V54 `[AutoDoc]`. No mark means "always" or "nobody wrote it down". Methods added at the end of a structure are the dangerous ones, because calling a missing one jumps to a random address.

---

## Local

`local/` is the place for everything that is not part of the system. An update of the SDK replaces the other directories, so nothing should be added there `[SDK]` (manual, chapter 7).

| Directory | Content | Link libraries (`.a`) |
|---|---|---|
| `local/common/include` | headers that do not depend on the C runtime | – |
| `local/newlib` | libraries compiled for newlib | 90 |
| `local/clib2` | the same for clib2 | 64 |
| `local/clib4` | the same for clib4 | 186 |
| `local/Documentation`, `local/examples` | documentation of the ports | – |

In the image the ports include SDL 2 and 3, zlib, libpng, libjpeg, freetype2, curl, SQLite, Lua, OpenSSL, MiniGL and GL4ES. A static library is bound to the C runtime it was compiled for. That is the reason for the three directories, and mixing them is the mistake that [C Runtimes](c_runtimes.md#pitfalls) shows.

`lib/pkgconfig/` in each of them has files for `pkg-config`, and several `*-config` scripts are in `bin/`.

---

## Image and Installer

The image is not a plain copy of the SDK. Compared with the installer archive of 54.25 `[SDK]`:

| Part | Installer | Image |
|---|---|---|
| C runtimes | newlib 53.87, clib2 | the same and clib4 |
| Ports in `local/` | AmiSSL, cairo, expat, pthreads, MiniGL, MUI, Python and a few more | also SDL 2 and 3, curl, OpenSSL, libpng, SQLite, Lua, GL4ES, OpenAL, headers of Mesa and OpenGL ES 2 |
| `include/include_h` | 1,201 headers | 1,236; 151 differ, all but three of them from AmiSSL and OpenSSL |
| `fsldma.resource` | 13 slots, with `CopyMemDMA64()` | **older headers** with 10 slots |
| Native programs, compilers | yes | no |

So "it is in the SDK" is true for a program built with the image, and can be false for a developer who installed Hyperion's SDK on an Amiga. clib4 is the important case: no archive of the installer contains it. Conversely, a cross-compiled program cannot call `CopyMemDMA64()` until the headers from `execsg_sdk-54.32.lha` are copied over.

## Mixed Dates

An installation can be newer than the SDK version it reports. In the examined image the version file says June 2026, but the OpenSSL headers are from October 2026 and `clib4.library` identifies itself as `2.4 (17.10.2026)`. The startup code of clib4 in the same image demands version 2.5, so a program built there does not start with the library that lies beside it. See [C Runtimes](c_runtimes.md#clib4).

For a build that others must reproduce, note the SDK version **and** the identity of the installation, for example the digest of the container image.

---

## How the SDK Changed

| SDK | Version file | System headers | Interface files (`.xml`) | Autodocs | Compiler in the package |
|---|---|---|---|---|---|
| 53.24 | 11.10.2013 | 953 | 95 | 144 | GCC 4.2.4 |
| 53.30 | 5.9.2015 | 996 | 100 | 150 | the same archive |
| 53.34 | 15.12.2021 | 1,043 | 108 | 169 | the same archive |
| 54.16 | 22.8.2022 | 1,043 | 108 | 170 | GCC 6.4.0, 8.4.0, 10.3.0, 11.2.0 |
| 54.25 | 12.6.2026 | 1,201 | 110 | 171 | GCC 6.4.0, 8.4.0, 11.5.0 |

*Counted in the unpacked `base.lha`, for 53.24 with `docs.lha`, from 53.34 on with the exec archive `[SDK]`. Of the 158 additional headers of 54.25, 142 are OpenSSL and 14 AmiSSL, which moved into the base package.*

### What SDK 53.30 Changed

This is the SDK for the Final Edition, and the first one that describes its new functions. Its release notes list six steps from 53.25 to 53.30 within two months of 2015. Compared with 53.24 `[SDK]`:

| Interface | Slots | New in the header |
|---|---|---|
| graphics `main` | 190 → 211 | monitor and board data, `LockBitMapTagList()`, true-color pixels, `ReadPixelArray()`, `WritePixelArray()`, `GraphicsControlTagList()` |
| utility `main` | 65 → 76 | eleven functions for UTF-8 and UCS-4 |
| dos `main` | 305 → 306 | `WriteProtectVolumePort()`; five renamed calls, see below |
| keymap `main` | 17 → 19 | `KeyMapControlTagList()` |
| exec `debug` | 14 → 15 | `IsIn68kEmulator()` |
| exec `main`, intuition `main` | 244, 234 | no new method |
| btree, bzip2, camddriver, diffview, diskio, filesysbox, xadmaster, z | new | first description of these libraries |

Constants and tags are new as well: `ASOT_EXTMEM` with its tags and policies, the CPU family E5500, `COMPTAG_SrcYUVStandard` and `COMPTAG_SrcYUVMatrix` for YUV bitmaps, and `intuition/menuclass.h` for BOOPSI menus. The AHI documentation and the examples moved into the base package, and the general articles were removed with a note that they are on the wiki.

Three changes break old source code:

- **Renamed DOS methods.** `CurrentDir`, `GetConsoleTask`, `SetConsoleTask`, `GetFileSysTask` and `SetFileSysTask` are now `SetCurrentDir`, `GetConsolePort`, `SetConsolePort`, `GetFileSysPort` and `SetFileSysPort`. The slots did not move, so compiled programs are not affected. `dos/obsolete.h` maps the old names, but no other header includes it.
- **The `pixie` interface is gone** from `interfaces/graphics.h`. The release notes say so.
- **Private names.** Nine graphics slots, for example `AddDisplayInfo` and `SetDefaultMonitor`, are called `Private1` to `Private9`. SDK 53.34 gives the old names back.

For comparison, 53.34 is the SDK for FE Update 2. According to its release notes it also collects 53.31 and 53.32, the SDK parts of FE Updates 1 and 2 `[SDK]`. These came inside the update archives, whose installers write `SDK 53.31 (24.12.2015)` and `SDK 53.32 (23.12.2020)` into the version file `[RE]`; only 53.33 (10.3.2021) is called internal `[SDK]`. A function of FE Update 1, such as `GetTaskAttrs()` or `PIP_OpenTagList()`, is therefore missing in 53.30 although the SDK is called the one for the Final Edition `[SDK]`.

### What SDK 54.25 Changed

This is the SDK for FE Update 3. The headers and interface descriptions of 54.16 and 54.25 were compared slot by slot and macro by macro `[SDK]`:

| Interface | Slots | New in the header |
|---|---|---|
| dos `main` | 309 → 319 | `GetContext()`, `SetContext()`, `GetFinalData()`, `SetChildPID()` in slots that were reserved; `GetCliEpilog()`, `SetCliEpilog()`, `RelativePath()`, `SubLock()`, `HexToLongLong()`, `StrToLongLong()` |
| elf `main` | 33 → 34 | `GetSOHandles()` |
| filesysbox `main` | 19 → 20 | `FbxGetUpTime()` |
| usbsys `main` | 74 → 76 | `USBTraceIoHcdA()` |
| usbresource `main` | 22 → 30 | `USBResAddHook()`, `USBResRemoveHook()`, six private slots |
| fsldma `main` | 10 → 13 | `CopyMemDMA64()`, `CopyMemDMA64TagList()` |
| amissl, amisslmaster | new | moved from the AmiSSL package into the base package |
| exec, graphics, intuition, utility `main` | 268, 219, 234, 78 | no change; bsdsocket `main` has none either |

- **Tags and macros.** New are twelve tags in `dos/dostags.h`, for example `SYS_Priority`, `SYS_StackSize` and `SYS_CurrentDir`, baud rates up to 921,600 in `intuition/preferences.h`, and `usb/eventhooks.h` and `usb/usb_dev_bos.h`.
- **Little is gone.** No public method was removed, and only two macros: `USBERR_IOERROR`, and the misspelled `USBGETSTAUS_ENDPOINT_HALT`. `MODE_UPDATE` is a new name for `MODE_READWRITE`; both have the value 1004. A file that includes `dos/obsolete.h` now gives a message at every build.
- **Tools.** `DOSList`, `StackUse`, `usbiotrace` and `usblogtrace` came, `ListDynDep` and `AmiDock39-40PrefsConv` went, as did GCC 10. GCC 11 is 11.5.0. `idltool` is 53.38.
- **The release notes are not exact.** They name `FSVPTool` 53.36; the file says 53.35.

The new DOS methods need FE Update 3. The four in reserved slots return 0 without a message on FE Update 2, and the six behind them are outside its table. The header does not warn: a call of `SubLock()` on FE Update 2 compiles and jumps to an address behind the table, see [Interface Catalog](../15_references/interface_catalog.md#methods-the-sdk-declares-but-the-system-lacks).

---

## What Is Not Known

- What `DOSList` and `StackUse` do in detail: they were not run, and no documentation was found.
- Whether the installer copies every file as the archives have it: they were unpacked, the installer was not run.

## References

- SDK 54.25: `AmigaOS 4.1 SDK.pdf`, `SDK-Version.txt`, `include/`, `Documentation/`, `Tools/set_defGCC`
- `install.py` of the archives of FE Update 1 and FE Update 2 (January 2021)
- SDK installer archives 53.24, 53.30, 53.34, 54.16 and 54.25: `SDK-Version.txt`, `sdk_relnotes` (from 53.30 on), `base.lha`, `docs.lha` (53.24 only)
- Output of `ppc-amigaos-gcc -dumpspecs` and of `ppc-amigaos-objdump`, GCC 11.5.0, binutils 2.40
- [AmigaGCConDocker](https://github.com/walkero-gr/AmigaGCConDocker), source of the container image
- [adtools](https://github.com/adtools), the GCC port

## See Also

- [Cross Compiling](cross_compiling.md)
- [C Runtimes](c_runtimes.md)
- [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md): what the structures in `interfaces/` mean at run time
- [Interface Catalog](../15_references/interface_catalog.md)
- [How Complete Is OS 4](../15_references/os3_api_coverage.md)
