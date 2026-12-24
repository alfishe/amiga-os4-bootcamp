[← Home](../README.md) · [References](README.md)

# Interface Catalog — Libraries, Interfaces, Method Counts

<!-- type: reference -->

> **Applies to**: AmigaOS 4.1 FE Update 1 for the X5000, compared with SDK 54.25; missing methods and stubs also for Updates 2 and 3

## Overview

The interface catalog lists the 99 libraries of a running AmigaOS 4.1 system with their interfaces, the tables of functions through which programs call them, and the number of method slots in each. The second half lists the methods that SDK 54.25 declares although an installed system lacks them or fills them with a stub, and shows how a program checks for a method at run time. The prototypes are in the SDK under `include_h/interfaces/`. See [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md) for how a program obtains and calls an interface, and [Which Call to Use](api_selection.md) if you look for a function by its purpose.

---

## Libraries and Their Interfaces

The table is a snapshot of one X5000 with Workbench started, not of what every AmigaOS 4 installation provides. Some modules in it come from [Enhancer Software](../16_updates/enhancer_software.md), among them clipview.library, diskcache.library 3.31, mpega.library, sound.datatype 54.6 and wav.datatype 54.4.[^snapshot]

### How to Read the Table

- **ABI**: `native` is `LIBABI_MIFACE`, a multi-interface library; `68k ABI` is `LIBABI_68K`.
- **Interfaces**: name, interface version, and in parentheses the number of 4-byte slots after the 60-byte `InterfaceData`: `(PositiveSize - 60) / 4`, where `PositiveSize` is a field of that structure. The first four slots are `Obtain`, `Release`, `Expunge`, `Clone`; many headers name the last two `Expunge_UNIMPLEMENTED` and `Clone_UNIMPLEMENTED`. Five slots therefore mean "one real method". For the ReAction classes that method returns the class pointer, for example `IButton->BUTTON_GetClass()`.
- **Header**: the SDK file that declares the interface, when its name matches. A dash means no matching header in `interfaces/`, not that the interface is secret: `bsdsocket.library` and `usergroup.library` have theirs in the separate `netinclude` tree.

Every native library also exports the manager interface `__library` with 8 slots (92 bytes); it is left out here. Devices and resources export interfaces, too, but are not in this list. Disk-based libraries are loaded on demand, so a library that nobody had opened is absent, while Kickstart modules are listed even with an open count of 0.[^reading]

### The Catalog

| Library | Version | ABI | Interfaces (slots) | Header |
|---|---|---|---|---|
| anim.gadget | 53.1 | native | `main` v1 (5) | — |
| application.library | 53.12 | native | `prefsobjects` v1 (29), `application` v1 (25), `prefsobjects` v2 (29), `application` v2 (25) | `interfaces/application.h` |
| arexx.class | 53.5 | native | `main` v1 (5) | `interfaces/arexx.h` |
| asl.library | 53.49 | native | `main` v1 (18) | `interfaces/asl.h` |
| ATIRadeon.chip | 53.29 | native | `main` v1 (5) | — |
| bevel.image | 53.6 | native | `main` v1 (8) | `interfaces/bevel.h` |
| bitmap.image | 53.9 | native | `main` v1 (5) | `interfaces/bitmap.h` |
| bootkeyboard.usbfd | 52.3 | native | `main` v1 (8) | — |
| bootmouse.usbfd | 53.3 | native | `main` v1 (8) | — |
| bsdsocket.library | 4.307 | native | `main` v1 (153) | — |
| button.gadget | 53.21 | native | `main` v1 (5) | `interfaces/button.h` |
| cgxvideo.library | 42.1 | native | `main` v1 (15) | — |
| chooser.gadget | 53.21 | native | `main` v1 (14) | `interfaces/chooser.h` |
| clicktab.gadget | 53.44 | native | `main` v1 (13) | `interfaces/clicktab.h` |
| clipview.library | 1.10 | native | `main` v1 (8) | — |
| clock.gadget | 53.1 | native | `main` v1 (5) | — |
| colorwheel.gadget | 53.7 | native | `main` v1 (6) | `interfaces/colorwheel.h` |
| commodities.library | 53.7 | native | `main` v1 (34) | `interfaces/commodities.h` |
| cybergraphics.library | 43.0 | native | `main` v1 (47) | `interfaces/cybergraphics.h` |
| datatypes.library | 54.6 | native | `main` v1 (63) | `interfaces/datatypes.h` |
| datesheet.gadget | 1.9 | native | `main` v1 (8) | — |
| device.audio | 6.2 | native | `main` v1 (19) | — |
| diskcache.library | 3.31 | native | `main` v1 (5) | — |
| diskfont.library | 53.9 | native | `main` v1 (28) | `interfaces/diskfont.h` |
| docklib.library | 2.42 | native | `main` v1 (13) | — |
| dos.library | 53.158 | native | `main` v1 (313) | `interfaces/dos.h` |
| drawlist.image | 53.3 | native | `main` v1 (5) | `interfaces/drawlist.h` |
| elf.library | 53.27 | native | `main` v1 (33) | `interfaces/elf.h` |
| english-british.language | 52.1 | native | `main` v1 (23) | — |
| exec.library | 53.89 | native | `debug` v1 (18), `mmu` v1 (10), `main` v1 (250) | `interfaces/exec.h` |
| expansion.library | 53.1 | native | `main` v1 (28), `pci` v1 (9), `pci_device` v1 (42) | `interfaces/expansion.h` |
| filesave.audio | 6.5 | native | `main` v1 (19) | — |
| ft2.library | 53.2 | native | `main` v1 (13) | — |
| gadtools.library | 53.7 | native | `main` v1 (37) | `interfaces/gadtools.h` |
| getcolor.gadget | 53.10 | native | `main` v1 (5) | `interfaces/getcolor.h` |
| getfile.gadget | 53.12 | native | `main` v1 (5) | `interfaces/getfile.h` |
| getfont.gadget | 53.9 | native | `main` v1 (5) | `interfaces/getfont.h` |
| glyph.image | 53.3 | native | `main` v1 (5) | `interfaces/glyph.h` |
| gradientslider.gadget | 53.6 | native | `main` v1 (5) | — |
| graphics.library | 54.226 | native | `main` v1 (218) | `interfaces/graphics.h` |
| hid.usbfd | 53.12 | native | `main` v1 (8) | — |
| hub.usbfd | 53.10 | native | `main` v1 (8) | — |
| hunk.library | 53.4 | native | `main` v1 (8) | `interfaces/hunk.h` |
| icon.library | 53.16 | native | `main` v1 (41) | `interfaces/icon.h` |
| iffparse.library | 53.1 | native | `main` v1 (44) | `interfaces/iffparse.h` |
| ilbm.datatype | 53.3 | native | `main` v1 (5) | — |
| infowindow.class | 53.11 | native | `main` v1 (5) | — |
| integer.gadget | 53.12 | native | `main` v1 (5) | `interfaces/integer.h` |
| intuition.library | 54.26 | native | `main` v1 (234) | `interfaces/intuition.h` |
| keymap.library | 53.9 | native | `main` v1 (19) | `interfaces/keymap.h` |
| label.image | 53.13 | native | `main` v1 (5) | `interfaces/label.h` |
| layers.library | 54.12 | native | `main` v1 (63) | `interfaces/layers.h` |
| layout.gadget | 54.2 | native | `main` v1 (13) | `interfaces/layout.h` |
| listbrowser.gadget | 53.62 | native | `main` v1 (26) | `interfaces/listbrowser.h` |
| locale.library | 54.2 | native | `main` v1 (35) | `interfaces/locale.h` |
| massstorage.usbfd | 53.83 | native | `main` v1 (8) | — |
| mathieeedoubbas.library | 52.1 | native | — | — |
| mounter.library | 53.19 | native | `private` v1 (5), `main` v1 (7) | `interfaces/mounter.h` |
| mpega.library | 2.4 | native | `main` v1 (11) | — |
| muiasl.library | 21.8 | native | `main` v1 (18) | — |
| newlib.library | 53.36 | native | `main` v1 (910) | — |
| PCIGraphics.card | 53.15 | native | `main` v1 (6) | — |
| penmap.image | 53.5 | native | `main` v1 (5) | `interfaces/penmap.h` |
| petunia.library | 53.6 | native | `main` v1 (13) | — |
| Picasso96API.library | 54.18 | native | `main` v1 (43) | `interfaces/Picasso96API.h` |
| picture.datatype | 53.7 | native | `main` v1 (6) | `interfaces/picture.h` |
| png.datatype | 53.10 | native | `main` v1 (5) | — |
| popupmenu.class | 53.2 | native | `main` v1 (11) | `interfaces/popupmenu.h` |
| popupmenu.library | 53.11 | native | `main` v1 (35) | — |
| progressbar.gadget | 53.12 | native | — | — |
| radiobutton.gadget | 53.9 | native | `main` v1 (12) | `interfaces/radiobutton.h` |
| requester.class | 53.18 | native | `main` v1 (5) | `interfaces/requester.h` |
| rexxsyslib.library | 53.4 | 68k ABI | `main` v1 (85) | `interfaces/rexxsyslib.h` |
| rtg.library | 54.90 | native | `main` v1 (81) | — |
| screenblanker.library | 53.6 | native | `main` v1 (15) | `interfaces/screenblanker.h` |
| scroller.gadget | 53.14 | native | `main` v1 (5) | `interfaces/scroller.h` |
| select.gadget | 53.6 | native | `main` v1 (18) | — |
| shared.image | 2.1 | native | `main` v1 (5) | — |
| slider.gadget | 53.15 | native | `main` v1 (5) | `interfaces/slider.h` |
| sliderbar.gadget | 53.21 | native | `main` v1 (5) | — |
| sound.datatype | 54.6 | native | `main` v1 (5) | — |
| space.gadget | 53.6 | native | `main` v1 (5) | `interfaces/space.h` |
| string.gadget | 53.20 | native | `main` v1 (5) | `interfaces/string.h` |
| textclip.library | 53.1 | native | `main` v1 (7) | `interfaces/textclip.h` |
| texteditor.gadget | 53.24 | native | `main` v1 (5) | `interfaces/texteditor.h` |
| tickbox.gadget | 53.14 | native | `main` v1 (5) | — |
| time.gadget | 1.14 | native | `main` v1 (5) | — |
| timezone.library | 53.8 | native | `main` v1 (10) | `interfaces/timezone.h` |
| usbprivate.library | 53.14 | native | `main` v1 (25) | — |
| usbresource.library | 53.14 | native | `main` v1 (24) | `interfaces/usbresource.h` |
| usergroup.library | 4.30 | native | `main` v1 (44) | — |
| utility.library | 54.1 | native | `main` v1 (76) | `interfaces/utility.h` |
| version.library | 53.15 | native | `main` v1 (12) | `interfaces/version.h` |
| wav.datatype | 54.4 | native | `main` v1 (5) | — |
| window.class | 54.7 | native | `main` v1 (8) | `interfaces/window.h` |
| workbench.library | 53.53 | native | `main` v1 (34) | `interfaces/wb.h` |
| xadmaster.library | 13.1 | native | `main` v1 (49) | `interfaces/xadmaster.h` |
| xpkmaster.library | 5.2 | native | `main` v1 (25) | — |
| z.library | 53.9 | native | `main` v1 (43) | `interfaces/z.h` |

A few entries need a comment.[^notes] `exec.library` exports three interfaces besides the manager: `main`, `debug` (`DebugIFace`) and `mmu` (`MMUIFace`). `application.library` lists `application` and `prefsobjects` twice, as version 1 and version 2; ask for the version you were written for. `expansion.library` carries the PCI API as `pci`, and the `pci_device` interface matches `struct PCIDevice`, the type of the device objects that `IPCI->FindDevice()` returns. `mathieeedoubbas.library` and `progressbar.gadget` showed no interface except the manager.

`rexxsyslib.library` is the only one with the 68k ABI value, and it has an interface all the same: `GetInterface()` returned `main` version 1 with 85 slots, the number that `RexxSysIFace` declares. Judging by its name, the file `LIBS:rexxsyslib.l.main` next to the 68k library supplies it. So a 68k ABI value does not mean "no interface".

---

## Methods the SDK Declares but the System Lacks

An interface is a structure of function pointers, and nothing checks its length when you call through it. A program compiled against a newer header can read past the end of an older interface and jump to whatever lies there; there is no "missing function" error. These are the trailing methods in the SDK 54.25 headers that FE Update 1 does not have:[^missing]

<img src="assets/interface_layout.svg" width="980" alt="An interface in memory: 60 bytes of InterfaceData, the four slots Obtain, Release, Expunge and Clone, then the method slots; the installed utility interface ends after slot 76 at offset 364, while the structure of the SDK goes on with SortList at offset 364 and SortMinList at 368">

*The compiler takes the offset of a method from the lower structure, and the running system has the upper one. Everything right of the dashed line is memory that does not belong to the interface.*[^layout]

| Interface | Installed module | Slots live / SDK | Missing public methods | Introduced |
|---|---|---|---|---|
| `ExecIFace` | exec 53.89 | 250 / 268 | `FindResidentTagList`, `FindResidentTags` | no version given |
| | | | `GetSystemInfo`, `GetSystemInfoTags` | V54.27 |
| | | | `SetTaskAffinity`, `SetTaskAffinityTags` | V54.48 |
| `DOSIFace` | dos 53.158 | 313 / 319 | `HexToLongLong`, `StrToLongLong` | V54.134 |
| `ElfIFace` | elf 53.27 | 33 / 34 | `GetSOHandles` | V53.42 |
| `GraphicsIFace` | graphics 54.226 | 218 / 219 | `SetRastColor` | no version given |
| `UtilityIFace` | utility 54.1 | 76 / 78 | `SortList`, `SortMinList` | V54.2 |
| `USBResourceIFace` | usbresource 53.14 | 24 / 30 | `USBResAddHook`, `USBResRemoveHook` | V53.25 |

The remaining difference in each row consists of private or reserved slots. **FE Update 3 has every slot of the SDK 54.25 header in all six interfaces.** FE Update 2 is in between:

| Interface | FE Update 1 | FE Update 2 | FE Update 3 | Public methods still missing in FE Update 2 |
|---|---|---|---|---|
| `ExecIFace` | 53.89: 250 | 54.30: 262 | 54.57: 268 | `SetTaskAffinity`, `SetTaskAffinityTags` |
| `DOSIFace` | 53.158: 313 | 54.112: **309** | 54.136: 319 | the last four of the next section, `HexToLongLong`, `StrToLongLong` |
| `ElfIFace` | 53.27: 33 | 53.30: 33 | 54.5: 34 | `GetSOHandles` |
| `GraphicsIFace` | 54.226: 218 | 54.248: 219 | 54.256: 219 | |
| `UtilityIFace` | 54.1: 76 | 54.2: 78 | 54.2: 78 | |
| `USBResourceIFace` | 53.14: 24 | 53.22: 24 | 53.31: 30 | `USBResAddHook`, `USBResRemoveHook` |

Watch the bold number: the interface of dos.library became *shorter* in FE Update 2. A program that found a slot on the older system may not find it on the newer one.

In FE Update 1, all other interfaces of the catalog with an SDK header have at least as many slots as the header declares. Three have more: `CyberGfxIFace` (47 / 44), `ChooserIFace` (14 / 12) and `ScreenBlankerIFace` (15 / 12).

### Slots That Exist but Do Nothing

A slot inside the table is not proof of a working method. In dos.library 53.158, 14 public methods point to the same function as the slots named `Reserved2_UNIMPLEMENTED` to `Reserved10_UNIMPLEMENTED`:[^stubs]

| Slots (first = 1) | Methods | Introduced | dos 54.112 |
|---|---|---|---|
| 159 | `StartPart` | V54.87 | own function |
| 259 | `DoPkt64` | V54.65 | own function |
| 302, 303 | `AsyncIO`, `AsyncIOTags` | V54.91 | own functions |
| 304, 305 | `WaitForChildExit`, `CheckForChildExit` | V54.107 | own functions; `WaitForChildExit()` is reliable only from 54.136, see [Kernel and DOS History](../16_updates/kernel_dos_history.md#minimum-versions-of-dos-functions) |
| 306–309 | `GetContext`, `SetContext`, `GetFinalData`, `SetChildPID` | V54.126 | **stub, returns 0** |
| 310, 311 | `GetCliEpilog`, `SetCliEpilog` | V54.129 | beyond the end |
| 312 | `RelativePath` | V54.130 | beyond the end |
| 313 | `SubLock` | V54.132 | beyond the end |

What the stub does depends on the version. In 53.158 it calls `IExec->Alert()` with 0x000C8007, which is `AG_Obsolete | AO_DOSLib`. In 54.112 it is silent: `GetContext()` returned 0 and left `IoErr()` unchanged. In dos.library 54.136 (FE Update 3) all 14 have a function of their own. That says that the slot is filled, not that each function was tested; [Kernel and DOS History](../16_updates/kernel_dos_history.md#the-same-dos-calls-under-three-versions) has tests of some.

`DupCmdPathList` (slot 240, V54.81) is worse in 53.158. Its slot holds the same address as `OBSOLETESeek`, so a call would run the old seek function with the wrong arguments. 54.112 and 54.136 have a function of its own there.

<img src="assets/dos_interface_slots.svg" width="980" alt="dos.library has 313 slots in FE Update 1, 309 in Update 2 and 319 in Update 3; the last 12 slots are alert stubs in Update 1, partly silent stubs or missing in Update 2, and filled in Update 3">

*Follow `SubLock()`, slot 313, through the three systems: a stub, then missing, then a function. On the first one a check of the size alone says "yes" and is wrong. The upper bars mark only the slots of the table above and slot 240.*[^picture]

For all these dos methods only the library version gives the right answer. In the other central interfaces of FE Update 1 no such case turned up: no public method was NULL or shared its address with another slot in the `main` interfaces of exec, utility, graphics, intuition, layers, elf, usbresource, expansion, icon, workbench, locale, cybergraphics, rexxsyslib, gadtools, datatypes and diskfont. Only `Expunge`, `Clone` and slots named as reserved or obsolete were NULL.

### Checking at Run Time

The robust test is the version of the library, as given in the autodoc. Where no version is documented, `PositiveSize` shows whether the slot exists. As a decision:

```mermaid
flowchart TD
    A["method you want to call"] --> B{"Does its autodoc<br/>name a version?"}
    B -->|"yes"| C{"lib_Version and lib_Revision<br/>at least that version?"}
    C -->|"yes"| OK["call it"]
    C -->|"no"| NO["do not call it"]
    B -->|"no"| D{"Is PositiveSize large enough<br/>for the slot?"}
    D -->|"no"| NO
    D -->|"yes"| E["the slot exists, which is necessary<br/>and not sufficient: call it only where<br/>no stubs are known, see above"]
```

The size test is a necessary condition, not a sufficient one, as the `SubLock` lines of this program show:

```c
#include <stddef.h>
#include <stdio.h>

#include <exec/exec.h>
#include <interfaces/dos.h>
#include <interfaces/utility.h>
#include <proto/dos.h>
#include <proto/exec.h>

/* TRUE if the interface object is large enough to hold the method. */
#define HAS_METHOD(iface, type, method) \
    ((iface)->Data.PositiveSize >= \
     offsetof(struct type, method) + sizeof(((struct type *)0)->method))

int main(void)
{
    int result = 20;

    printf("exec  MutexObtain  : %s\n",
           HAS_METHOD(IExec, ExecIFace, MutexObtain) ? "yes" : "no");
    printf("exec  GetSystemInfo: %s\n",
           HAS_METHOD(IExec, ExecIFace, GetSystemInfo) ? "yes" : "no");

    /* The slot exists, but dos 53.158 fills it with the "reserved" stub. */
    printf("dos   SubLock      : slot %s, stub %s\n",
           HAS_METHOD(IDOS, DOSIFace, SubLock) ? "yes" : "no",
           HAS_METHOD(IDOS, DOSIFace, SubLock) &&
           (APTR)IDOS->SubLock == IDOS->Reserved2_UNIMPLEMENTED ? "yes" : "no");

    struct Library *base = IExec->OpenLibrary("utility.library", 53);
    if (base != NULL)
    {
        struct UtilityIFace *util = (struct UtilityIFace *)
            IExec->GetInterface(base, "main", 1, NULL);
        if (util != NULL)
        {
            printf("util  SortList     : %s\n",
                   HAS_METHOD(util, UtilityIFace, SortList) ? "yes" : "no");
            printf("util  PositiveSize : %lu, SDK struct: %lu\n",
                   (unsigned long)util->Data.PositiveSize,
                   (unsigned long)sizeof(struct UtilityIFace));
            IExec->DropInterface((struct Interface *)util);
            result = 0;
        }
        IExec->CloseLibrary(base);
    }
    return result;
}
```

Output on FE Update 1:[^program]

```text
exec  MutexObtain  : yes
exec  GetSystemInfo: no
dos   SubLock      : slot yes, stub yes
util  SortList     : no
util  PositiveSize : 364, SDK struct: 372
```

With FE Update 2 it reports `GetSystemInfo` as present and the slot of `SubLock` as missing, with FE Update 3 both as present and no stub. `SortList` is present in both, and `PositiveSize` is 372.

`IExec` and `IDOS` are opened by the newlib startup code. The comparison with a reserved slot is a diagnostic for this one module, not a general method.

---

## References

- SDK 54.25: `exec/interfaces.h`, `exec/libraries.h`, `interfaces/*.h`
- SDK 54.25 autodocs: `exec.doc`, `dos.doc`, `elf.doc`, `graphics.doc`, `utility.doc`, `usbresource.doc`

## See Also

- [Module Versions](module_versions.md)
- [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)

[^snapshot]: Every library in the exec library list of the emulated X5000 with FE Update 1 (exec 53.89, debug kernel), Workbench started and network up, read from guest memory with [os4probe.py](../tools/os4probe.py). The origin of the Enhancer files was determined from the files of its packages.
[^missing]: Slot counts read on the three systems and compared with the structures in the SDK headers, counted as described under "How to Read the Table". Versions in the last column from the autodocs of the functions; "no version given" refers to them, too.
[^stubs]: Slot addresses compared on the running systems with dos 53.158, 54.112 and 54.136; versions from `dos.doc`. The alert was read in the disassembly of dos.library 53.158, its name is in `exec/alerts.h`. The effect of a call to `DupCmdPathList` is our conclusion.
[^picture]: Slots of dos 53.158, 54.112 and 54.136 on the emulated X5000; names, numbers and reserved slots from `interfaces/dos.h`. A filled slot does not prove that the function works.
[^layout]: `exec/interfaces.h` for `struct InterfaceData` and the four standard slots, `interfaces/utility.h` for the last two methods; the sizes 364 and 372 are the output of the program under [Checking at Run Time](#checking-at-run-time).
[^program]: The program was run on the emulated X5000 with all three updates.
[^reading]: `exec/libraries.h` for the ABI values, `exec/interfaces.h` for the structure from which the formula follows, `interfaces/button.h` for the example; the manager interface was read on the running system.
[^notes]: Read on the running system and compared with `interfaces/exec.h`, `interfaces/expansion.h` and `interfaces/rexxsyslib.h`.
