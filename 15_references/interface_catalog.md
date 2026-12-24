[← Home](../README.md) · [References](README.md)

# Interface Catalog — Libraries, Interfaces, Method Counts

> **Type**: reference
> **Applies to**: AmigaOS 4.1 FE for the X5000 (FE Update 1, exec 53.89, debug kernel, emulated board), compared with SDK 54.25. Missing methods and stubs also for FE Update 2 (exec 54.30, dos 54.112) and FE Update 3 (exec 54.57, dos 54.136)

## Overview

This page lists every library in the exec library list of one booted AmigaOS 4.1 FE system, with the interfaces it exports and the number of method slots in each. The table is a snapshot of that system, not a list of what every AmigaOS 4 installation provides. Some modules come from [Enhancer Software](../16_updates/enhancer_software.md), among them clipview.library, diskcache.library 3.31, mpega.library, sound.datatype 54.6 and wav.datatype 54.4 `[RE]`. The table was read from guest memory with [os4probe.py](../tools/os4probe.py) `[Live]`; the mechanism behind it is explained in [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md).

---

## How to Read the Table

- **ABI**: `native` is `LIBABI_MIFACE`, a multi-interface library; `68k ABI` is `LIBABI_68K` `[SDK]` `exec/libraries.h`.
- **Interfaces**: name, interface version, and in parentheses the number of 4-byte slots after the 60-byte `InterfaceData`: `(PositiveSize - 60) / 4` `[Inferred]` from the structure in `exec/interfaces.h`. The first four slots are `Obtain`, `Release`, `Expunge`, `Clone`; many headers name the last two `Expunge_UNIMPLEMENTED` and `Clone_UNIMPLEMENTED` `[SDK]`.
- Five slots therefore mean "one real method". For the ReAction classes that method returns the class pointer, for example `IButton->BUTTON_GetClass()` `[SDK]` `interfaces/button.h`.
- Every native library also exports the manager interface `__library` with 8 slots (92 bytes) `[Live]`; it is left out of the table.
- **Header**: the SDK file that declares the interface, when its name matches. A dash means no matching header in `interfaces/`, not that the interface is secret: `bsdsocket.library` and `usergroup.library` have theirs in the separate `netinclude` tree `[SDK]`.
- Disk-based libraries are loaded on demand, so a library that nobody had opened is absent. Kickstart modules are listed even with an open count of 0. Devices and resources also export interfaces; they are not in this list.

---

## Methods the SDK Declares but the System Lacks

An interface is a structure of function pointers. A program compiled against a newer header can read past the end of an older interface and jump to whatever lies there: there is no "missing function" error. These are the trailing methods in the SDK 54.25 headers that FE Update 1 does not have `[Live]` `[SDK]`:

| Interface | Installed module | Slots live / SDK | Missing public methods | Introduced |
|---|---|---|---|---|
| `ExecIFace` | exec 53.89 | 250 / 268 | `FindResidentTagList`, `FindResidentTags` | no version given `[AutoDoc]` |
| | | | `GetSystemInfo`, `GetSystemInfoTags` | V54.27 `[AutoDoc]` |
| | | | `SetTaskAffinity`, `SetTaskAffinityTags` | V54.48 `[AutoDoc]` |
| `DOSIFace` | dos 53.158 | 313 / 319 | `HexToLongLong`, `StrToLongLong` | V54.134 `[AutoDoc]` |
| `ElfIFace` | elf 53.27 | 33 / 34 | `GetSOHandles` | V53.42 `[AutoDoc]` |
| `GraphicsIFace` | graphics 54.226 | 218 / 219 | `SetRastColor` | no version given `[AutoDoc]` |
| `UtilityIFace` | utility 54.1 | 76 / 78 | `SortList`, `SortMinList` | V54.2 `[AutoDoc]` |
| `USBResourceIFace` | usbresource 53.14 | 24 / 30 | `USBResAddHook`, `USBResRemoveHook` | V53.25 `[AutoDoc]` |

The remaining difference in each row consists of private or reserved slots. **FE Update 3 has every slot of the SDK 54.25 header in all six interfaces.** FE Update 2 is in between `[Live]`, slots counted as above:

| Interface | FE Update 1 | FE Update 2 | FE Update 3 | Public methods still missing in FE Update 2 |
|---|---|---|---|---|
| `ExecIFace` | 53.89: 250 | 54.30: 262 | 54.57: 268 | `SetTaskAffinity`, `SetTaskAffinityTags` |
| `DOSIFace` | 53.158: 313 | 54.112: **309** | 54.136: 319 | the last four of the next section, `HexToLongLong`, `StrToLongLong` |
| `ElfIFace` | 53.27: 33 | 53.30: 33 | 54.5: 34 | `GetSOHandles` |
| `GraphicsIFace` | 54.226: 218 | 54.248: 219 | 54.256: 219 | |
| `UtilityIFace` | 54.1: 76 | 54.2: 78 | 54.2: 78 | |
| `USBResourceIFace` | 53.14: 24 | 53.22: 24 | 53.31: 30 | `USBResAddHook`, `USBResRemoveHook` |

In FE Update 1, all other interfaces in the table with an SDK header have at least as many slots as the header declares. Three have more: `CyberGfxIFace` (47 / 44), `ChooserIFace` (14 / 12) and `ScreenBlankerIFace` (15 / 12) `[Live]` `[SDK]`.

### Slots That Exist but Do Nothing

A slot inside the table is not proof of a working method. In dos.library 53.158, 14 public methods point to the same function as the slots named `Reserved2_UNIMPLEMENTED` to `Reserved10_UNIMPLEMENTED` `[Live]`:

| Slots (first = 1) | Methods | Introduced `[AutoDoc]` | dos 54.112 |
|---|---|---|---|
| 159 | `StartPart` | V54.87 | own function |
| 259 | `DoPkt64` | V54.65 | own function |
| 302, 303 | `AsyncIO`, `AsyncIOTags` | V54.91 | own functions |
| 304, 305 | `WaitForChildExit`, `CheckForChildExit` | V54.107 | own functions |
| 306–309 | `GetContext`, `SetContext`, `GetFinalData`, `SetChildPID` | V54.126 | **stub, returns 0** |
| 310, 311 | `GetCliEpilog`, `SetCliEpilog` | V54.129 | beyond the end |
| 312 | `RelativePath` | V54.130 | beyond the end |
| 313 | `SubLock` | V54.132 | beyond the end |

In dos.library 54.136 (FE Update 3) all 14 have a function of their own `[Live]`. This says that the slot is filled, not that each function was tested; [Kernel and DOS History](../16_updates/kernel_dos_history.md#test-in-the-running-system) has tests of some.

In 53.158 the shared function calls `IExec->Alert()` with 0x000C8007, which is `AG_Obsolete | AO_DOSLib` `[RE]` dos.library 53.158 `[SDK]` `exec/alerts.h`. In 54.112 it is silent: `GetContext()` returned 0 and left `IoErr()` unchanged `[Live]`. `DupCmdPathList` (slot 240, V54.81) is worse in 53.158: its slot holds the same address as `OBSOLETESeek` `[Live]`, so a call would run the old seek function with the wrong arguments `[Inferred]`. 54.112 and 54.136 have a function of its own there. For all these methods only the library version gives the right answer.

The picture puts the three systems side by side. The table became shorter in FE Update 2 and longer in FE Update 3. `SubLock()`, slot 313, is a stub, then missing, then a function: in the first case a check of the size alone says "yes" and is wrong.

<img src="assets/dos_interface_slots.svg" width="980" alt="dos.library has 313 slots in FE Update 1, 309 in Update 2 and 319 in Update 3; the last 12 slots are alert stubs in Update 1, partly silent stubs or missing in Update 2, and filled in Update 3">

*Slots of dos 53.158, 54.112 and 54.136 on the emulated X5000 `[Live]`; names, numbers and reserved slots from `interfaces/dos.h` `[SDK]`. A filled slot does not prove that the function works. The upper bars mark only the slots of the table above and slot 240.*

In the `main` interfaces of exec, utility, graphics, intuition, layers, elf, usbresource, expansion, icon, workbench, locale, cybergraphics, rexxsyslib, gadtools, datatypes and diskfont of FE Update 1, no public method was NULL or shared its address with another slot `[Live]`; only `Expunge`, `Clone` and slots named as reserved or obsolete were NULL.

### Checking at Run Time

The robust test is the version of the library, as given in the autodoc. Where no version is documented, `PositiveSize` shows whether the slot exists. That is a necessary condition, not a sufficient one, as the `SubLock` lines show. The program was run on all three systems `[Live]`; the output below is from FE Update 1.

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

```text
exec  MutexObtain  : yes
exec  GetSystemInfo: no
dos   SubLock      : slot yes, stub yes
util  SortList     : no
util  PositiveSize : 364, SDK struct: 372
```

With FE Update 2 it reports `GetSystemInfo` as present and the slot of `SubLock` as missing, with FE Update 3 both as present and no stub. `SortList` is present in both, and `PositiveSize` is 372 `[Live]`.

`IExec` and `IDOS` are opened by the newlib startup code. Prefer the documented version when there is one. The comparison with a reserved slot is a diagnostic for this one module, not a general method.

---

## Libraries and Their Interfaces

System state: Workbench started, network up, 99 libraries in the list `[Live]`.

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

Notes:

- `exec.library` exports three interfaces besides the manager: `main`, `debug` (`DebugIFace`) and `mmu` (`MMUIFace`) `[Live]` `[SDK]` `interfaces/exec.h`.
- `application.library` lists `application` and `prefsobjects` twice, as version 1 and version 2 `[Live]`. Ask for the version you were written for.
- `expansion.library` carries the PCI API as `pci`; the `pci_device` interface matches `struct PCIDevice`, the type of the device objects that `IPCI->FindDevice()` returns `[Live]` `[SDK]` `interfaces/expansion.h`.
- `mathieeedoubbas.library` and `progressbar.gadget` showed no interface except the manager `[Live]`.
- `rexxsyslib.library` was the only library in the list with the 68k ABI value `[Live]`. It has an interface all the same: `GetInterface()` returned `main` version 1 with 85 slots, the number that `RexxSysIFace` declares `[Live]` `[SDK]` `interfaces/rexxsyslib.h`. The file `LIBS:rexxsyslib.l.main` next to the 68k library probably supplies it `[Inferred]` from the name. A 68k ABI value therefore does not mean "no interface".

---

## References

- SDK 54.25: `exec/interfaces.h`, `exec/libraries.h`, `interfaces/*.h`
- SDK 54.25 autodocs: `exec.doc`, `dos.doc`, `elf.doc`, `graphics.doc`, `utility.doc`, `usbresource.doc`

## See Also

- [Module Versions](module_versions.md)
- [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)
