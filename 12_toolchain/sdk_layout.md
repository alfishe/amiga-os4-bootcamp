[← Home](../README.md) · [Toolchain](README.md)

# SDK Layout — Headers, Autodocs, Libraries, Tools

<!-- type: reference -->

> **Applies to**: AmigaOS 4.1 SDK 54.25 (12.6.2026), as installed in a cross-compiler image, compared with the original installer archive; history from SDK 53.24 (2013) on in a section of its own

## Overview

The SDK (Software Development Kit) is the official description of the AmigaOS 4 API: C headers, link libraries, the C runtimes, the function reference (*autodocs*), examples, and compilers and tools that run on the Amiga. This page describes release 54.25, directory by directory, as it is installed in the container image `walkero/amigagccondocker:os4-gcc11`; the image lacks the programs that run on the Amiga and adds clib4, SDL, curl, GL4ES and others, see [Image and Installer](#image-and-installer).[^counts] How to use the SDK from another computer is the subject of [Cross Compiling](cross_compiling.md); the choice between the C libraries is explained in [C Runtimes](c_runtimes.md).

### Where Do I Find It?

| You look for | Place |
|---|---|
| the prototype of a function | `include/include_h/interfaces/NAME.h`, see [Headers](#headers) |
| what a function does | `Documentation/AutoDocs/NAME.doc`, see [Documentation](#documentation) |
| the header to include for a library | `proto/NAME.h` |
| a structure, flag or tag | the directory of the subsystem, for example `exec/exectags.h` |
| the version in which a function appeared | a mark such as `(V53.72)` in the autodoc, see [How to Read the Version Marks](#how-to-read-the-version-marks) |
| the 68k offset of a function | [Interface Descriptions](#interface-descriptions) |
| the option for a link library | [Link Libraries of the System](#link-libraries-of-the-system) |
| a ported library such as zlib | `local/newlib`, see [Local](#local-ported-libraries) |
| which of two headers with the same name is used | [Which File Wins](#which-file-wins) |
| a function without documentation | [Holes in the Autodocs](#holes-in-the-autodocs) |
| what changed since an older SDK | [How the SDK Changed](#how-the-sdk-changed) |

---

## Versions

The SDK is a bundle. Each part has its own version, in text files at the top level:

| File | Content |
|---|---|
| `SDK-Version.txt` | `SDK 54.25 (12.6.2026)` |
| `dos_sdk_version.txt` | `dos_sdk 54.136 (24.9.2025)` |
| `execsg_sdk_version.txt` | `execsg_sdk 54.32 (26.10.2023)` |
| `usb_stack_sdk_version.txt` | `usb_stack_sdk 53.30 (2.7.2025)` |

These numbers describe the *interface description*, not the system you run on. A machine with exec 53.89 accepts programs built with SDK 54.25, but lacks the methods that came later. [Interface Catalog](../15_references/interface_catalog.md#methods-the-sdk-declares-but-the-system-lacks) lists them, also for exec 54.30 and 54.57.

---

## Directories at the Top Level

On an Amiga the root is the assign `SDK:`. The lower part of the table is only in the installer archive.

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

The same tree as a picture, with two things that the table cannot show at a glance: who brought a directory, and in which order the compiler searches the ones that hold headers.

<img src="assets/sdk_tree.svg" width="1000" alt="Directory tree of SDK 54.25: include with include_h, interfaces and netinclude, the runtimes newlib, clib2 and clib4, local with the ported libraries, Documentation, Examples and Tools; clib4 and most of local are marked as additions of the image, gcc, vbcc, C, S and Data as parts of the installer only; numbers 3 to 7 give the header search order">

*Green names exist only because the image added them, orange ones only in Hyperion's archive. The search numbers explain why a header in `local/common/include` loses against one of the same name in `include_h`: [Which File Wins](#which-file-wins).*[^tree]

Which of the native compilers should you take? The manual contradicts itself: chapter 4 calls both 8.4.0 and 11.5.0 experimental, and two paragraphs later recommends 8.4.0 as the default because it is well tested. It says of 11.5.0 that it generates faster code. GCC 6.4.0 is included for the SPE unit of the A1222; see [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md#floating-point).

### Native Commands

These programs are in `C/` of the installer. Most are old: `gdb`, `make`, `gmake`, `sh`, `tar`, `gzip`, `distcc` and `ModList` are the same files, byte for byte, as in SDK 53.24 of 2013.[^commands]

| Command | Purpose | Documentation |
|---|---|---|
| `idltool` | generates headers, stubs and a library skeleton from an interface description | `Documentation/Tools/IDLTool`; [Writing a Library](../04_executables/writing_a_library.md) |
| `BumpRev` | counts up a version number and writes it into a header | `Documentation/Tools/BumpRev`; [Building Projects](building_projects.md) |
| `CatComp`, `localize` | translate text catalogs | `Documentation/Tools/Locale`, `Localize` |
| `DOSList`, `StackUse` | new in 54.25: to judge by their strings, they list volumes, devices and assigns, and processes and tasks with stack size and stack used | none found |
| `usbiotrace`, `usblogtrace` | new in 54.25: print the I/O and log events of the USB stack; they use the hooks of `usbresource.library` | `Documentation/Tools/usbiotrace`, `usblogtrace` |
| `USBSnoop`, `FSTest`, `FSVPTool`, `MakeAudioMode` | from 53.30 on: tools for USB, file systems and AHI | only for `MakeAudioMode` |
| `DosPatchFinder`, `FileHandleScan`, `MakeLongPath`, `RomTags`, `Scan` | from 53.34 on: tests and searches around DOS | none found |
| `Expunge` | asks unused libraries to leave memory | `Documentation/Tools/Expunge.doc` |
| `ListDynDep` | showed which shared objects a program needs. **Removed in 54.25**; in 53.30 to 54.16. The documentation is still there. `ppc-amigaos-readelf -d` does the job on the cross compiler | `Documentation/Tools/ListDynDep` |
| `ModList` | lists the resident modules of the running system | `Documentation/Tools/ModList` |
| `autodoc` | extracts autodocs from source files | none found |
| `gdb` | GNU debugger 6.3 | `Documentation/Debugger`; [Debugging Programs](debugging_programs.md) |
| `make`, `gmake`, `sh`, `tar`, `gzip`, `distcc` | ports of the GNU tools | `Documentation/Tools/Make` |

`make` runs commands with the AmigaDOS shell, `gmake` with a Unix-like shell. A makefile written for one usually fails with the other.

---

## Headers

`include/include_h/` holds 1,236 header files. The same interface appears in up to six forms, and you need only the first:

| Path | Example | Content | Use it? |
|---|---|---|---|
| `proto/` | `proto/exec.h` | declares the library base and the interface pointer, then includes the right file below | **yes, always this one** |
| `interfaces/` | `interfaces/exec.h` | the structure of function pointers, for example `struct ExecIFace` | included by `proto/`; read it to look up a method |
| `inline4/` | `inline4/exec.h` | macros that turn `FindTask(x)` into `IExec->FindTask(x)` | only with `__USE_INLINE__` |
| `clib/` | `clib/exec_protos.h` | 3.x prototypes | no; the 68k branch of `proto/` |
| `inline/`, `pragma/`, `pragmas/` | `inline/exec.h` | 3.x register calls for GCC, SAS/C and others | no |
| `ppcinline/` | 4 files | PowerPC calls of other systems | no |

A `proto/` header picks the branch with the macro `__amigaos4__`, which the compiler defines. The old files stay so that one source can be compiled for both systems. Three more macros change what `proto/` declares:[^proto]

| Macro | Effect |
|---|---|
| `__NOLIBBASE__` | no declaration of `SysBase` and the like |
| `__NOGLOBALIFACE__` | no declaration of `IExec` and the like; needed when the interface pointer is a local variable or a structure field, as in a library or driver |
| `__USE_INLINE__` | also includes `inline4/`. The macros have common names such as `Wait`, `Insert`, `Signal`, `Remove` and collide with other code |

The other directories hold structures and constants, sorted by subsystem as in 3.x: `exec/`, `dos/`, `intuition/`, `graphics/`, `devices/`, `libraries/`, `gadgets/`, `classes/`, `images/`. `usb/`, `expansion/pci.h` and `exec/exectags.h` are examples of files without a 3.x ancestor. `reaction/reaction_macros.h` has macros for building GUIs.

### Interface Descriptions

`include/interfaces/` contains 111 XML files and their document type `library.dtd`. They are the source: `idltool` generates `proto/`, `interfaces/`, `inline4/` and `clib/` from them, as the first comment of each generated file says. The XML also says something the headers do not, the register and slot of the 68k function behind each method:

```text
<method name="AllocateTagItems" result="struct TagItem *" m68kslot="6">
  <arg name="numTags" type="ULONG" m68kreg="D0"/>
</method>
```

One description becomes four kinds of header, and your source needs only one of them:

```mermaid
flowchart TD
    XML["include/interfaces/exec.xml<br/>methods, 68k slots and registers"] --> IDL["idltool generates"]
    IDL --> PR["proto/exec.h"]
    IDL --> IF["interfaces/exec.h<br/>struct ExecIFace"]
    IDL --> I4["inline4/exec.h<br/>macros without IExec->"]
    IDL --> CL["clib/exec_protos.h<br/>3.x prototypes"]
    PR -->|"__amigaos4__<br/>defined"| IF
    PR -.->|"only with<br/>__USE_INLINE__"| I4
    PR -.->|"68k branch"| CL
    SRC["your source:<br/>#include &lt;proto/exec.h&gt;"] --> PR
```

`m68kslot` counts from 0 at the first public function, which lies at −30 from the library base; every jump takes 6 bytes. The offset is therefore −30 − 6 × slot, or −66 for slot 6.[^slots] A disassembler script for 68k programs can take its names from here.

### Network Headers

`include/netinclude/` belongs to the Roadshow TCP/IP stack: `proto/bsdsocket.h`, `sys/socket.h`, `netinet/`. The C runtimes have files with the same names, for example `netdb.h`, `sys/socket.h` and `errno.h`. The runtime's version is found first; see the next section. [Sockets](../10_networking/bsdsocket.md) explains when each fits.

---

## Which File Wins

The compiler driver adds the SDK directories with `-idirafter`, in this order:[^order]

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

The last place of `local/common/include` has a practical effect: a file there is invisible if the system headers have one of the same name. In this installation that concerns 143 files, and all 143 differ. One is `amiga_compiler.h`, harmless. The other 142 are OpenSSL:

| Directory | `OPENSSL_VERSION_TEXT` | Belongs to |
|---|---|---|
| `include/include_h/openssl` | `OpenSSL 4.1.0 23 Oct 2026` | `amissl.library` |
| `local/common/include/openssl` | `OpenSSL 3.5.7 9 Jun 2026` | the static `libcrypto.a` and `libssl.a` in `local/*/lib` |

The consequence: include `openssl/ssl.h`, link with `-lssl -lcrypto`, and the cross compiler gives you the headers of OpenSSL 4.1.0 with the code of 3.5.7, with all three runtimes. In the diagram, the solid arrows show the default, in which the 3.5.7 headers are never reached:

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

The dotted arrow is the cure. Put the matching headers first, with `-isystem`:

```sh
ppc-amigaos-gcc -isystem $SDK/local/common/include client.c -lssl -lcrypto
```

**`-I` does not work here.** GCC ignores `-I` for a directory that is already in its list of system directories, and the driver has put this one there. The directory keeps its last place, and the program still gets 4.1.0. `-v` shows the reason: `ignoring duplicate directory ... as it is a non-system directory that duplicates a system directory`.

---

## Link Libraries of the System

| Option | File | Content |
|---|---|---|
| `-lauto` | `libauto.a` | opens libraries and interfaces before `main()`, on demand: 67 libraries, classes and devices, plus the `debug` interface of exec |
| `-lamiga` | `libamiga.a` | functions of the old amiga.lib: `NewList`, `HotKey`, `CreateExtIO`. **Not** `DoMethod()` and `CoerceMethod()`, see below |
| `-ldebug` | `libdebug.a` | `kprintf()` and its family; use `IExec->DebugPrintF()` in new code |
| `-lunix` | `libunix.a` | Unix path names; see [C Runtimes](c_runtimes.md) |
| `-lm` | `libm.a` | empty with newlib and clib4, needed with clib2 |
| `-lsocket`, `-lraauto` | 8-byte files | empty archives, so that old makefiles still link |

`amiga_lib.doc` describes `DoMethod()` and `CoerceMethod()`, but the library has only empty objects of that name, and linking fails. Use `IIntuition->IDoMethod()`.

`libauto.a` calls `OpenLibrary()` with **version 0**. It accepts every library, however old. If the library is missing, it prints `ERROR: Failed to open '...'.` and calls `abort()`. A program that needs a certain version must check `lib_Version` itself. With newlib, `IExec`, `IDOS`, `IUtility` and `INewlib` exist without `-lauto`; the startup code sets them.[^linklibs]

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

A method can be in the header and have no autodoc. The holes are few in exec and DOS, and many in Intuition:[^holes]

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

`(V53.72)` behind a function or tag means that it exists since that version *of the library in question*. No mark means "always" or "nobody wrote it down". `exec.doc` has 46 marks `(V50)` and 20 marks `(V51)`, but only 13 for V53 and 4 for V54. Methods added at the end of a structure are the dangerous ones, because calling a missing one jumps to a random address.

---

## Local: Ported Libraries

`local/` is the place for everything that is not part of the system. An update of the SDK replaces the other directories, so nothing should be added there.[^local]

| Directory | Content | Link libraries (`.a`) |
|---|---|---|
| `local/common/include` | headers that do not depend on the C runtime | – |
| `local/newlib` | libraries compiled for newlib | 90 |
| `local/clib2` | the same for clib2 | 64 |
| `local/clib4` | the same for clib4 | 186 |
| `local/Documentation`, `local/examples` | documentation of the ports | – |

In the image the ports include SDL 2 and 3, zlib, libpng, libjpeg, freetype2, curl, SQLite, Lua, OpenSSL, MiniGL and GL4ES. A static library is bound to the C runtime it was compiled for. That is the reason for the three directories, and mixing them is the mistake that [C Runtimes](c_runtimes.md#pitfalls) shows.

Two things in these directories are not where a newcomer looks. SDL 2 is present as `libSDL2.a` and as the shared object `libSDL2-2.32.so`, but there is no file named `libSDL2.so`, so `-lSDL2` always links the static library. And the headers of ogles2.library (`proto/ogles2.h`, `ogles2/GLES2/gl2.h`) exist only below `local/clib4/include`; they contain nothing of clib4, and a newlib program reaches them with two `-I` options. Both are worked through in [SDL, GL4ES and Mesa](../07_3d/sdl_gl4es_mesa.md#basic-use).[^localfind]

`lib/pkgconfig/` in each of them has files for `pkg-config`, and several `*-config` scripts are in `bin/`.

---

## Image and Installer

The image is not a plain copy of the SDK. The differences from the installer archive of 54.25:[^installer]

| Part | Installer | Image |
|---|---|---|
| C runtimes | newlib 53.87, clib2 | the same and clib4 |
| Ports in `local/` | AmiSSL, cairo, expat, pthreads, MiniGL, MUI, Python and a few more | also SDL 2 and 3, curl, OpenSSL, libpng, SQLite, Lua, GL4ES, OpenAL, headers of Mesa and OpenGL ES 2 |
| `include/include_h` | 1,201 headers | 1,236; 151 differ, all but three of them from AmiSSL and OpenSSL |
| `fsldma.resource` | 13 slots, with `CopyMemDMA64()` | **older headers** with 10 slots |
| Native programs, compilers | yes | no |

So "it is in the SDK" is true for a program built with the image, and can be false for a developer who installed Hyperion's SDK on an Amiga. clib4 is the important case: no archive of the installer contains it. Conversely, a cross-compiled program cannot call `CopyMemDMA64()` until the headers from `execsg_sdk-54.32.lha` are copied over.

## Mixed Dates

An installation can be newer than the SDK version it reports. In this image the version file says June 2026, but the OpenSSL headers are from October 2026 and `clib4.library` identifies itself as `2.4 (17.10.2026)`. The startup code of clib4 in the same image demands version 2.5, so a program built there does not start with the library that lies beside it. See [C Runtimes](c_runtimes.md#clib4).

For a build that others must reproduce, note the SDK version **and** the identity of the installation, for example the digest of the container image.

---

## How the SDK Changed

Between 2013 and 2026 the API grew slowly. The big jump in the number of headers at the end is mostly OpenSSL: of the 158 additional headers of 54.25, 142 are OpenSSL and 14 AmiSSL, which moved into the base package.[^history]

| SDK | Version file | System headers | Interface files (`.xml`) | Autodocs | Compiler in the package |
|---|---|---|---|---|---|
| 53.24 | 11.10.2013 | 953 | 95 | 144 | GCC 4.2.4 |
| 53.30 | 5.9.2015 | 996 | 100 | 150 | the same archive |
| 53.34 | 15.12.2021 | 1,043 | 108 | 169 | the same archive |
| 54.16 | 22.8.2022 | 1,043 | 108 | 170 | GCC 6.4.0, 8.4.0, 10.3.0, 11.2.0 |
| 54.25 | 12.6.2026 | 1,201 | 110 | 171 | GCC 6.4.0, 8.4.0, 11.5.0 |

An SDK has so far followed its system release by eight to twelve months, and the update archives carried interim SDK files of their own:

```mermaid
timeline
    title System releases and the SDK that describes them
    2014 to 2015 : Final Edition, December 2014
                 : SDK 53.30 for it, September 2015
    2016 : FE Update 1, December, with SDK files 53.31 in its archive
    2020 to 2022 : FE Update 2, December 2020, with SDK files 53.32 in its archive
                 : SDK 53.34 for it, December 2021
                 : SDK 54.16, August 2022
    2025 to 2026 : FE Update 3, October 2025, with SDK files 54.17 in its archive
                 : SDK 54.25 for it, June 2026
```

A program written right after an update therefore has no complete header for the new functions; [Release Matrix](../16_updates/release_matrix.md#releases) has the dates of the systems.[^sdkdates]

### What SDK 53.30 Changed

This is the SDK for the Final Edition, and the first one that describes its new functions. Its release notes list six steps from 53.25 to 53.30 within two months of 2015. Compared with 53.24:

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

Although 53.30 is called the SDK for the Final Edition, functions of FE Update 1 are missing in it, such as `GetTaskAttrs()` or `PIP_OpenTagList()`. The SDK parts of the FE Updates 1 and 2, 53.31 and 53.32, came inside the update archives, whose installers write `SDK 53.31 (24.12.2015)` and `SDK 53.32 (23.12.2020)` into the version file. According to its release notes, 53.34, the SDK for FE Update 2, collects them; only 53.33 (10.3.2021) is called internal.

### What SDK 54.25 Changed

This is the SDK for FE Update 3. Slot by slot against 54.16:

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

New are also twelve tags in `dos/dostags.h`, for example `SYS_Priority`, `SYS_StackSize` and `SYS_CurrentDir`, baud rates up to 921,600 in `intuition/preferences.h`, and `usb/eventhooks.h` and `usb/usb_dev_bos.h`. Little is gone: no public method, and only two macros, `USBERR_IOERROR` and the misspelled `USBGETSTAUS_ENDPOINT_HALT`. `MODE_UPDATE` is a new name for `MODE_READWRITE`; both have the value 1004. A file that includes `dos/obsolete.h` now gives a message at every build.

Among the tools, `DOSList`, `StackUse`, `usbiotrace` and `usblogtrace` came, `ListDynDep` and `AmiDock39-40PrefsConv` went, as did GCC 10. GCC 11 is 11.5.0. `idltool` is 53.38. Do not trust the release notes to the last digit: they name `FSVPTool` 53.36, and the file says 53.35.

**The new DOS methods need FE Update 3.** The four in reserved slots return 0 without a message on FE Update 2, and the six behind them are outside its table. The header does not warn: a call of `SubLock()` on FE Update 2 compiles and jumps to an address behind the table, see [Interface Catalog](../15_references/interface_catalog.md#methods-the-sdk-declares-but-the-system-lacks).

---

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

[^counts]: Counted in the files of one installation, the image named here.
[^tree]: File counts and marks as in the tables of this article; search order from `ppc-amigaos-gcc -dumpspecs`. The contents of `newlib/lib` were listed in the image.
[^sdkdates]: SDK dates from the version files named in the table above and from the `install.py` of the update archives; 54.17 (1.10.2025) is what the installer of FE Update 3 writes, see [Final Edition Update 3](../16_updates/update3.md#steps-and-conditions-of-the-installer). System dates: [Release Matrix](../16_updates/release_matrix.md#releases).
[^commands]: `base.lha` of the installer archives, compared file by file. We did not run `DOSList` and `StackUse`. The two makes: `Documentation/Tools/Make/README.AmigaOS`.
[^proto]: All of this can be read in `proto/exec.h`.
[^slots]: The formula is our conclusion from the first offset and the size of a jump; −66 is also the offset that follows from the 3.x function list `utility_lib.fd`.
[^order]: `ppc-amigaos-gcc -dumpspecs`, GCC 11.5.0. The effect on OpenSSL was confirmed by compiling and linking.
[^linklibs]: Contents of the archives, `autoinit_intuition_base.o` in `libauto.a`, and the disassembly of `newlib/lib/crtbegin.o`.
[^holes]: The interface headers were compared with all autodocs. A method counts as documented if its name appears in a table of contents, a `NAME` line or a `SYNOPSIS`, also in its variant with another ending (`...Tags`, `...TagList`, `...A`). Slots named as private, reserved or obsolete are left out.
[^local]: `AmigaOS 4.1 SDK.pdf`, chapter 7.
[^localfind]: Search for the file names in `SDK/local` of the image `walkero/amigagccondocker:os4-gcc11`.
[^installer]: Compared with the unpacked archives. The installer itself was not run, so whether it copies every file as the archives have it is not known.
[^history]: Counted in the unpacked `base.lha`, for 53.24 with `docs.lha`, from 53.34 on with the exec archive. The changes were found by comparing headers and interface descriptions; dates and reasons come from the release notes in the archives, the version lines of the updates from their `install.py`.
