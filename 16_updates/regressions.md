[← Home](../README.md) · [Updates and Releases](README.md)

# Regressions — What a Release Broke, Repaired or Left Broken

<!-- type: reference -->

> **Applies to**: AmigaOS 4.1 Final Edition with FE Update 1 (exec 53.89), FE Update 2 with its hotfix (54.30) and FE Update 3 (54.57); older releases as far as their change logs name an error

## Overview

A regression is something that worked in one release and fails in a later one. This article follows 38 of the 39 [known defects](../13_diagnostics/known_defects.md) of this base through the three updates of AmigaOS 4.1 Final Edition (the 39th, L3 in loader 53.8, has no row here, because no later loader was disassembled): when each one appeared, when it went, which changes only look like errors, and what is mere suspicion. Read it before you install an update, and before you blame one for a problem. Symptoms and ways round are in [Known Defects](../13_diagnostics/known_defects.md); the defects of graphics drivers, 3D libraries and sound, most of which are not among the 38, are indexed in [Graphics, 3D and Sound Defects](../13_diagnostics/graphics_3d_sound_defects.md). The modules of each update in the [Release Matrix](release_matrix.md).

## How to Read the Tables

- "FE U1", "FE U2" and "FE U3" stand for the updates of the Final Edition. FE U1 is represented by the X5000 disc of 2016 with kernel 53.89, and "FE U2" always means with the hotfix.
- Every defect has an ID, such as K1 for the first one of the kernel. The ID leads to its entry in Known Defects.
- "Same file" means that the release does not contain the module, so nothing can have changed, and a dash means not examined. "Open" says that the newest release still has the defect.
- Nearly all of this was seen on emulated machines, not on boards.[^tables]

## Should You Update?

| Starting point | Effect |
|---|---|
| exec 54.28 | the hotfix (54.30) and FE U3 repair the mutex error that can stop task switching |
| FE U2 with hotfix | of the defects listed here FE U3 adds only two crashes in USB drivers (U1, U2), wrong handling of service names (N3) and errors of the performance monitor (K13); on the X5000 one error of trap handlers replaces another (K9 for K8). U1 needs a file with a long line in `DEVS:USB/fdclasses`. Programs that use `getaddrinfo()` gain |
| hangs with FE U2 | do not expect a cure: the three known causes, K1, K2 and K7, are still in the code of FE U3. See [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md) |
| a system with Enhancer Software | the order of installation decides more than the update does. FE Update 2 installed over Enhancer 2.2 puts back sound.datatype 53.7, and WAV files (probably MP3 too) no longer open: [cause and repair](enhancer_software.md#wav-files-fail-after-fe-update-2-cause-and-repair). These collisions are not among the numbered defects below; see [Conflicts with FE Updates](enhancer_software.md#conflicts-with-fe-updates), and for errors that came with new versions of Nova, ogles2 and the Radeon drivers [Summary: Improvements and New Errors](enhancer_software.md#summary-improvements-and-new-errors) |
| a support case after an update | compare the module version with the [defect tables](#known-defects-through-three-releases), then ask for a log of the debug kernel |

## Known Defects Through Three Releases

Most of the 38 defects were already present in FE Update 1 and are there still. Each of the two later updates repaired a handful and brought a few of its own.

**The three defects that can stop the whole system have survived both updates**: two locks taken in opposite orders (K1), an alert raised while the memory lock is held (K2), and what happens when no page is left (K7).

FE Update 2 made crash reports more reliable (K6 and half of K5), and repaired relative soft links in the root of `RAM:` (F5) and a kernel crash on a request for 0 bytes (K10). In exchange, hard links in the root of `RAM:` now crash the caller (F9), and on the X5000 an illegal instruction jumps to address 0 (K8). The new function `WaitForChildExit()` came with a gap of its own (F10).

FE Update 3 closed K8 and, by the autodoc, F10, and gave the name functions of the network their code (N1). It also brought two crashes in the USB drivers (U1, U2), a `getaddrinfo()` that mishandles service names (N3), and a performance monitor on the X5000 with errors (K13). On that machine a trap handler is called again, but the way back from it fails (K9). A missing shared object probably no longer ends in a guru (L1).

<img src="assets/defects_through_updates.svg" width="1000" alt="38 known defects at the levels FE Update 1, 2 and 3: most rows stay present in all three; rows with a yellow bar were repaired, appeared or changed; cells that were not examined are marked">

*Follow a row from left to right: most never change color. K5 has two rows, because only one half of it was repaired. K8, K9 and K13 describe the X5000.*

### Kernel

| ID | Defect | FE U1, 53.89 | FE U2, 54.30 | FE U3, 54.57 | Verdict |
|---|---|---|---|---|---|
| [K1](../13_diagnostics/known_defects.md#k1-deadlock-in-the-pager) | lock orders in the page layer | present | present | present | **open**; came with 53.89 or earlier |
| [K2](../13_diagnostics/known_defects.md#k2-alert-with-the-memory-lock-held) | alert while the memory lock is held | present | present | present | **open** |
| [K3](../13_diagnostics/known_defects.md#k3-interrupt-chains-do-not-stop) | result 1 does not end a chain | present | present | present | **open**, or the autodoc is wrong |
| [K4](../13_diagnostics/known_defects.md#k4-extended-memory-policies) | `Map()` with `EXTMEMPOLICY_ACCESS` | present | present | present | **open** |
| [K5](../13_diagnostics/known_defects.md#k5-wrong-statements-in-crash-reports) | store called a load | present | **fixed** | fixed | fixed in FE U2, not in its change log |
| K5 | section offset too small | present | present | present | **open** |
| [K6](../13_diagnostics/known_defects.md#k6-crash-report-cut-off) | report ends after a jump to 0 | present | **fixed** | fixed | fixed in FE U2, not in its change log |
| [K7](../13_diagnostics/known_defects.md#k7-extended-memory-when-no-page-is-left) | full memory maps physical page 0 | present | present | present | **open** |
| [K8](../13_diagnostics/known_defects.md#k8-program-exceptions-jump-to-address-0) | illegal instruction or `trap` jumps to 0 | correct | **present**, also in 54.28 | fixed | regression of FE U2 on the X5000 only, fixed in FE U3 |
| [K9](../13_diagnostics/known_defects.md#k9-return-from-a-trap-handler) | result of a trap handler used as an address | correct | in the code, hidden by K8 | **present** | regression on the X5000 only, **open** |
| [K10](../13_diagnostics/known_defects.md#k10-zero-bytes-of-executable-memory) | 0 bytes of executable memory crash the kernel | present | **fixed** | fixed | fixed in FE U2 |
| [K11](../13_diagnostics/known_defects.md#k11-cachecleare-for-generated-code) | `CacheClearE()` with `CACRF_ClearI` writes back one line | present | present | present | **open**; X5000, Sam440, Sam460; came with 53.89 or earlier |
| [K12](../13_diagnostics/known_defects.md#k12-start-values-of-the-floating-point-registers) | FPU state of a new process not defined | present | present | present | **open** on all machines; Classic already with 53.16 |
| [K13](../13_diagnostics/known_defects.md#k13-performancemonitorresource) | `SetBreakpoint()`, `CounterControl()` of performancemonitor.resource | no resource on the X5000; `CounterControl()` wrong on Classic with 53.70 | no resource on the X5000; `CounterControl()` wrong on the Pegasos II | present | `CounterControl()` is older than FE U2; both came to the X5000 with FE U3, **open** |

The change log of FE Update 3 speaks of possible races that were resolved. The wrong order of the locks behind K1 is not among them. Under 54.57 a program that wrote to `RAM:` and a task that started a process blocked each other, this time over the backend lock and the lock of the page descriptor allocator; earlier hangs used the page lock and the backend lock.[^k1] The table with both sides is in [K1](../13_diagnostics/known_defects.md#k1-deadlock-in-the-pager).

```mermaid
flowchart LR
    W["Writer to RAM:<br/>holds backend lock"] -->|"wants a page descriptor"| A["allocator lock"]
    P["Task that starts a process<br/>holds allocator lock"] -->|"allocator grows: PageMap"| B["backend lock"]
    A -. "held by" .-> P
    B -. "held by" .-> W
```

K2 did not change at all. The two functions that free a page are identical in 54.30 and 54.57, instruction for instruction, except for the address of ExecBase. The alert 0x0100000F is still the last act of the function, and the caller gives the memory lock back only after the return.[^k2] With the 54.57 debug kernel, a wrong `FreeVec()` stops the log at the known line:

```text
[mem_page_free] *** Warning: No matching page for free memory request 0x74652031
[_impl_Alert] Alert (0x0100000F) called from 0x01849DA4
[_impl_SuspendTask] Suspending self (Background CLI)

Kernel command line: serial debuglevel=7

Registers pointing to code:
```

The first line is the clue in practice. Only the debug kernel prints it, and it names the wrong pointer.

Crash reports did improve. Since FE Update 2, a jump to address 0 gives a complete report: "No Disassembly (ISI)", registers, code around LR, task lists. The section offsets in it are still not to be trusted. A symbol at the start of its section appears as "section 10 @ 0xFFFFFFFC", which is 4 too small, and for files in "section 0" both 54.x kernels are 0x24 too small, see [K5](../13_diagnostics/known_defects.md#k5-wrong-statements-in-crash-reports).[^reports]

### Loader, DOS, Network, USB

The new errors in this group have a pattern: F9, F10, N3 and U1 each came along with an improvement of the same module.[^second]

| ID | Defect | FE U1 | FE U2 | FE U3 | Verdict |
|---|---|---|---|---|---|
| [L1](../13_diagnostics/known_defects.md#l1-missing-shared-object) | missing shared object ends in a guru | present | – | not seen | stated as fixed in FE U3 (the log says elf 54.4, the file is 54.5) |
| [L2](../13_diagnostics/known_defects.md#l2-libzso1-is-missing) | `libz.so.1` missing | disk of 2021 | stated: links reset | installer makes the links | fixed by the installers |
| [F1](../13_diagnostics/known_defects.md#f1-ram-disk-and-4-gib-offsets) | seek beyond 4 GiB in `RAM:` | present, handler 53.172 | present, 54.24 | present, same file | **open** |
| [F2](../13_diagnostics/known_defects.md#f2-foreach) | `ForEach` without `STEP` | present, 53.3 | same file as FE U3 | present, 53.4 | **open**; the cause is known now |
| [F3](../13_diagnostics/known_defects.md#f3-smartfilesystem-above-2-tib) | SmartFilesystem above 2 TiB | seen with 1.293 of the Enhancer Software, not a file of AmigaOS | not in the package | not in the package | **open**; 1.290 of AmigaOS not tested |
| [F4](../13_diagnostics/known_defects.md#f4-other-limits-above-2-tib) | mounter and USB disks above 2 TiB | present, 53.83 | – | mounter: file of FE U2. USB: 53.86 not tested | **open** or unknown |
| [F5](../13_diagnostics/known_defects.md#f5-relative-soft-links-in-the-root-of-ram) | relative soft links in the root of `RAM:` | present | **fixed** | fixed | fixed in FE U2 |
| [F6](../13_diagnostics/known_defects.md#f6-ngfs-loses-changes-at-dismount), [F7](../13_diagnostics/known_defects.md#f7-ngfs-with-an-invalid-root-directory) | NGFS: changes lost at dismount; crash with an invalid root directory | present, 54.34 | same file | same file | **open**; the file came with the X5000 disc |
| [F8](../13_diagnostics/known_defects.md#f8-ngfcheck-repairs-only-a-part) | incomplete repair by `NGFCheck` | present, 54.23 | same file | same file | **open** |
| [F9](../13_diagnostics/known_defects.md#f9-hard-links-in-the-root-of-ram) | hard link in the root of `RAM:` crashes the caller | correct, 53.172 | **present**, 54.24 | same file | **regression of FE U2**, open |
| [F10](../13_diagnostics/known_defects.md#f10-waitforchildexit-misses-the-end-of-a-child) | `WaitForChildExit()` misses the end of a child | function is a stub | **present**, 54.112 | stated: repaired in 54.120; in 54.136 the call waited correctly in 13 of 13 tries, see [Processes](../05_dos/processes.md) | new with the function; stated as fixed in 54.120, so require dos 54.136, the first public version after that |
| [N1](../13_diagnostics/known_defects.md#n1-name-functions-without-code) | name functions without code | present, 4.307 | present, same file | **fixed**, 4.370 | fixed in FE U3, not in its change log |
| [N2](../13_diagnostics/known_defects.md#n2-network-interface-added-again) | interface added again | seen, 4.307 | same file | – | unknown |
| [N3](../13_diagnostics/known_defects.md#n3-service-names-in-getaddrinfo) | service name gives port 0; no socket type gives an error | function had no code | the same | **present** | new, came with the repair of N1 |
| [U1](../13_diagnostics/known_defects.md#u1-long-lines-in-usb-driver-descriptions) | long line in a driver description | – | correct, 53.22 | **present**, 53.31 | **regression of FE U3** |
| [U2](../13_diagnostics/known_defects.md#u2-hidusbfd-without-nonvolatilelibrary) | HID driver crashes without `nonvolatile.library` | – | correct, 53.14 | **present**, 53.23 | regression of FE U3; not expected on a board |

### Input, Windows, Graphics

Here almost nothing moved, because the updates mostly did not touch the modules concerned.[^third]

| ID | Defect | FE U1 | FE U2 | FE U3 | Verdict |
|---|---|---|---|---|---|
| [I1](../13_diagnostics/known_defects.md#i1-nested-lockscreen) | nested `LockScreen()` | present, intuition 54.26 | present, 54.28 | present, 54.33 | **open** |
| [I2](../13_diagnostics/known_defects.md#i2-catalogs-in-utf-8) | catalogs in UTF-8 or US-ASCII | present, locale 54.2 | same file | present | **open** |
| [I3](../13_diagnostics/known_defects.md#i3-mouse-axes-in-amigainput) | mouse axes | present, driver 52.1 | same file | same file | **open** |
| [I4](../13_diagnostics/known_defects.md#i4-getinterface-on-keyboarddevice) | `GetInterface()` on keyboard.device | present | present | present | **open**, same file 53.12 |
| [G1](../13_diagnostics/known_defects.md#g1-pcigraphicscard-loses-the-start-of-video-memory) | start of video memory | present, 53.15 | present, 53.18 | same file | **open** |
| [G2](../13_diagnostics/known_defects.md#g2-atiradeonchip-and-pci-addresses) | ATIRadeon.chip uses the bus address as a pointer | present, 53.29 | same file; probably no effect with exec 54.30 | same file, the same | **open** in the driver, hidden by the kernel |
| [G3](../13_diagnostics/known_defects.md#g3-negative-offsets-in-compositing) | ATIRadeon.chip ignores negative offsets | present, 53.29 | same file | same file | **open** |
| [G4](../13_diagnostics/known_defects.md#g4-forced-software-composition) | forced software composition | present, 54.226 | – | each source format alone works, 54.256 | unknown |

## Proven Regressions

A regression counts as proven only if it was read in the code or seen in a test. Six meet that bar:[^proven]

| Release | Module | What got worse | Until |
|---|---|---|---|
| FE U3 | usbsys.device 53.31 | buffer overflow on a long line, U1 | open |
| FE U3 | hid.usbfd 53.23 | crash if `nonvolatile.library` cannot be opened | open |
| FE U2, both archives | exec 54.28 and 54.30, X5000 | program exceptions jump to address 0, K8 | 54.57 |
| FE U2, visible in FE U3 | exec, X5000 | the return from a handler for program exceptions fails, K9 | open |
| FE U2 | ram-handler 54.24 | a hard link in the root of `RAM:` crashes the caller, F9 | open |
| FE U2, first archive | exec 54.28 | a failed `MutexAttempt()` leaves task switching off, see [the hotfix](kernel_dos_history.md#what-the-hotfix-repaired) | 54.30 |

### usbsys.device 53.31: Overflow on Long Lines

usbsys.device used to cut every line of a driver description at 1024 characters. FE Update 3 reads longer lines, but it enlarges its buffer only once, whatever the length. An icon file in the drawer of the descriptions, with a first line of more than 9400 bytes, is copied into a buffer of 2052, and the USB stack crashes at boot. The line reader before and after the change:[^usbsys]

| Step | 53.22 (0x010017EC to 0x01001820) | 53.31 (0x010013A0 to 0x01001454) |
|---|---|---|
| Buffer | fixed length | 1028 bytes at the start; capacity counted as 1024 |
| Length of the line above 1024? | set to 1024 | allocate capacity + 1028 = 2052 bytes, capacity becomes 2048 |
| Is the new buffer large enough? | – | **not checked** |
| Copy | at most 1024 bytes | the whole line, then a zero byte |

The author probably wanted longer lines because a description can now list several products. The step that is missing is the third one. In C the new version looks like this:

```c fragment
/* reconstruction in C, not the original source; an excerpt without declarations */
if (length > 1024) {
    char *bigger = alloc(capacity + 1024 + 4);    /* wrong: too small for a long line */
    capacity += 1024;
    buffer = bigger;
}
memcpy(buffer, line, length);                      /* length can be 9419 */
buffer[length] = 0;
```

In one boot log the size of the copy was 9419 bytes and the buffer began at 0x6D6C9000. The store failed at 0x6D6CB000, two pages later, and everything between the end of the buffer and that page had been overwritten by then.

<img src="assets/usbsys_line_overflow.svg" width="1000" alt="To scale: 53.22 copies at most 1024 bytes; 53.31 has a buffer of 2052 bytes for a line of 9419 bytes, overwrites the memory behind it without a message and fails at 0x6D6CB000, two pages after the start">

*To scale: the old version stops inside its buffer, the new one runs through the memory of others until a page is missing.*

The failing address changes from start to start, the function does not. Lines of 1025 to 2050 characters fit into the enlarged buffer and are now read completely, which is the intended improvement.

### hid.usbfd 53.23 Without nonvolatile.library

The new HID driver uses an interface pointer without a check. If `nonvolatile.library` cannot be opened, the pointer is NULL and the driver crashes with a read at address 0xCC. Version 53.14 ran without the library.[^hid]

This was seen only in an emulator that has no NVRAM, where the library never opens. On a real X5000 it should open, so the missing check is **no explanation for problems on a board**.

## Behavior Changes That Look Like Regressions

These are not errors of the new version. A program that relied on the old behavior fails all the same:[^behavior]

| Release | Change | What happens |
|---|---|---|
| FE U2 hotfix | `ReleaseSemaphore()` raises an alert also for one release too many | alert 0x01000008 in an old program; the fault is in the program |
| FE U2 | an empty library slot returns 0 | no crash any more, but a silent failure |
| FE U2 | dos.library interface four slots shorter ([why](kernel_dos_history.md#why-the-interface-became-shorter)) | a call behind the end of the table |
| FE U2 | ARexx port of the notifications renamed to `NOTIFYA` | old scripts find no port |
| FE U2 | `C:Info` needs the colon in a device name | scripts stop |
| FE U2 | `C:Assign` no longer accepts `DISMOUNT` | the command only prints that the option is obsolete |
| FE U2 | window.class: key events with characters (`WMHI_VANILLAKEY`) come when the key goes down, not when it goes up | code that waited for the release reacts earlier |
| FE U3 | `HexToLong()` returns −1 for a value above 32 bits; before, it dropped the first digits, so that "123456789" gave 9 and 0x23456789. Leading zeros do no harm | value 0 instead of a wrong value |
| FE U3 | timesync.library: the tag `RS_ERRSTR` only returns NULL since 53.10; FE U2 has 53.8, FE U3 53.11. The header renames it to `RS_ERRSTR_OBSOLETE` | an old program gets no error text, and its source does not compile with SDK 53.34 or later |
| FE U3 | Shell tabs: right Amiga with `<` or `>`, not Alt-Tab | habit |
| FE U3 | pointing devices with absolute positions are treated as tablets | another path for the events |

`HexToLong()` was the only difference that a comparison of the everyday functions of dos.library brought to light, although FE Update 3 restructured that library. Strings, patterns, dates, paths, files, links and arguments behave in 54.136 as in 54.112. Notifications, asynchronous I/O and packets were not compared.

How long each of these lasted, together with three rows of the [next section](#regressions-named-in-the-change-logs) whose beginning and end both lie between FE U1 and the hotfix:

<img src="assets/regression_lifespans.svg" width="1000" alt="Time axis from the end of 2016 to 2026 with nine bars: two errors of FE Update 1 that lasted four years until FE Update 2, two errors of FE Update 2 that the Hotfix repaired after 20 days, K8 from FE Update 2 to FE Update 3, F9 and K9 from FE Update 2 and still open, and U1 and U2, which are new in FE Update 3 and open">

*The length of a bar is set by the release calendar, not by the error: what the Hotfix caught lived 20 days, what it missed lived almost five years or still lives. Solid bars were read in the code or seen in a test, dashed bars rest on a change log.*[^lifespans]

## Regressions Named in the Change Logs

A line such as "broken since" in a change log tells which release had an error, even when the author wrote it for another reason. These are claims of the authors, not checked by us:[^logs]

| Broken in | Module | Error | Repaired in |
|---|---|---|---|
| exec 53.80 | memory allocator on BlizzardPPC | crashes, instability | FE U2, 54.28 |
| loader 53.6 | caches not flushed before the loaded code starts | the boot stops on the Pegasos II and the AmigaOne | FE U2, 54.2 |
| window.class 51.12 | background fill of a subclass | freeze when the window opens, if the GUI preferences set no background picture | FE U2, 54.14 |
| diskfont.library 53.8 | not described | `.otag` files could appear twice | FE U1, 53.9 |
| filesysbox.library 53.29 | path buffers made too small | memory overwritten in `FbxUpdatePaths()` | FE U2, 54.9 |
| textclip-handler 53.2 | wrong field of the file handle used | not described | hotfix, 53.4 |
| application.library 53.29 | unfinished code was shipped | trouble with some programs | hotfix, 53.30 |
| Console preferences 53.23 | old icon stays behind | cosmetic | FE U2, 53.28 |
| mounter.library before 53.20 | a rule for floppy-like media was lost when the library was split off | an existing unit number was not used for such media | FE U2, 53.20 |
| newlib.library before 53.61 | test for a feature of bsdsocket.library | sockets did not open with older versions of that library | FE U2, 53.61 |
| graphics.library, the version before 54.248 | a change that is not described; `AttemptBitMapExtra()` now reads the pixel format without `GetBitMapAttr()` | "some problems" | FE U2, 54.248 |
| graphics.library since about 2005 (the log speaks of 15 years) | comparison of fonts by the aspect ratio of the screen | `OpenDiskFont()` returned a font that was already open although its aspect ratio was wrong; in 3.x this worked | FE U2, 54.248 |
| system disk of the X5000 | `libpng12.so` | file was broken | FE U2 |
| dos.library, "recent restructuring", version not named | object names with paths relative to the root | malformed names in notifications | FE U3, 54.136 |
| dos.library 54.112 (hotfix) | the internal check `Memory_Readable()` was narrowed to pages that the user may write | read-only memory probably counted as unreadable | FE U3, 54.136 |
| dos.library, "introduced earlier" | soft links to drawers | not resolved | FE U3, 54.136 |
| SDK, early V53 | macro `EXD_IS_SOFTLINK` tested unassigned bits | `ExamineDir()` seems to return wrong types | worked around in dos 54.112 and 54.136 |
| string.gadget, the version before 53.24 (FE U2 has 53.22) | cursor at the end of the text | sometimes a wrong width | FE U3, 53.24 |

The error on the BlizzardPPC hit Classic owners hardest. The FE U1 archive of 2016 contains exec 53.89, and the correction came with 54.28 in 2020.

The row about `EXD_IS_SOFTLINK` concerns you as a developer, because the macro is compiled into programs. A program that was built with the old SDK keeps the error, and the library only hides it. Build again.

The soft link row could not be reproduced: relative and absolute links in `RAM:` resolve correctly in 54.112 and in 54.136. The error probably existed only in versions between the two, or on other file systems. And `listbrowser.gadget` 53.81 accepts the Tab key in inline editing "again?", with the question mark in the log; in which version it was lost is not known.

Older updates had their own errors, for example the wrong loop bounds in the kernels from 4.0 to 4.1 Update 3: [From 4.0 to 4.1 Update 6](os40_to_update6.md#unlockmem-wrong-page-counts-up-to-update-3). Files that a later package replaced by an **older** version are in [Release Matrix](release_matrix.md#downgrades-by-installation).

## Unproven Suspicions

| Module | What was noticed | Why it is not proven |
|---|---|---|
| exec 54.57, X5000 | the function that switches on the second-level cache waits as long as the register reads back the value that was written | on a board the loop evidently ends. The emulator needs a change to pass it |
| graphics.library 54.256 | one DMA task with priority 0 serves all programs | a delay behind busy tasks follows from the design, but cannot be tested without a DMA controller |
| console.device 53.130 | large additions, many fixes for lock-ups | no new lock-up was seen; no long test was made |
| ehci.usbhcd 53.42 | text segment nearly doubled | isochronous transfers explain it; no hardware test |
| hub.usbfd 53.20 | a port is switched off and on when a device does not attach | a slow device could be reset more often than before; not observed |
| elf.library 54.5 | constructors are now called by the library, no longer by code in the program | programs from other compilers may have relied on the old way. Programs built with the current compiler ran |

In elf, intuition, console, ehci and hub no proven new error was found. That is a weak statement, because the compiler or the structure of these modules changed so much that no complete reading was possible.[^suspicions]

## Not Known

- How often K1 strikes with 54.57. One hang was seen in a handful of test starts; no series was made.
- Whether the regressions behave in the same way on real boards. U1 is in the code and does not depend on the hardware.
- Regressions in modules that were not tested at all: datatypes, preferences, MUI, printing.

## References

- Change logs of FE Update 1, FE Update 2, its hotfix and FE Update 3 (`ChangeLog.guide` in the archives)
- Disassembly of the X5000 kernels 53.89, 54.30 and 54.57, `usbsys.device` 53.22 and 53.31, `C:ForEach` 53.4
- x5000-emu, `docs/os4-pager-deadlock.md`, `docs/os4-defects.md`
- SDK of FE Update 3: `dos.doc` (`HexToLong`), `bsdsocket.doc` (`getaddrinfo`)

## See Also

- [Known Defects](../13_diagnostics/known_defects.md): symptoms and ways round
- [Final Edition Update 3](update3.md)
- [Kernel and DOS History](kernel_dos_history.md)
- [Drivers and Network History](drivers_network_history.md)
- [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md): the locks behind K1 and K2
- [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md)

[^tables]: Tests ran on an emulated X5000, those of K8, K12, K13 and F10 also or only on other emulated machines (K8 and K12 on both). The kernels 53.89 and 54.30 carried a patch against K1 and K2; 54.57 had none and was changed only where the emulator lacks hardware. "53.89 or earlier" means that no older kernel was tested. K1 was read in all three kernels and seen live; K2 and K4 read in all three, seen live in 53.89 and 54.57. K3: calls of the second server on the vertical blank chain, 73 of 73 in 53.89, 75 of 75 in the other two. K5: the first half read in 54.30 and 54.57 and seen in 54.57, the offsets seen in both. K6 and K10 seen live, K6 in 54.30 also read. K7 read in all three, hangs seen in 53.89 and 54.30, page 0 overwritten in 54.57. K8 and K9 read and tested, 54.28 only read. K11 read only. K12 read in all, tested in 54.30. K13 tested on Classic and Pegasos II, read for the X5000.
[^k1]: Seen once on the emulated X5000 with the 54.57 debug kernel.
[^k2]: Stock kernels: 0x010538E4 and 0x01053DC0 in 54.30, 0x010569F4 and 0x01056ED0 in 54.57; the alert at 0x01056B40. The log is from the emulated X5000.
[^reports]: Two jumps to address 0 in a trap handler on the emulated X5000 with 54.30. The text "No Disassembly" is in the debug kernels 54.30 and 54.57, not in 53.89.
[^second]: The repair of F5 is probably the entry of dos.library in the log of FE Update 2 about soft-linked files in the root of a vector-port file system. Tested on the emulated X5000: L1 (two test programs with 54.5, no control run with the old library), F1, F2, F5 to F9, N1, N3, U1 and U2. Also read in the code: F2, F9 (53.172 and 54.24), F10 and U1. The repair of F10 is stated in the autodoc, `dos.doc`; the links of L2 were read in the installer.
[^third]: Tested on the emulated X5000. I1 with 54.28 and 54.33 in one run each. That G2 has no effect with exec 54.30 is our conclusion.
[^proven]: All but the last were seen on emulated machines, K8 with 54.30 and K9 with 54.57; all but the HID driver were also read in the code. `MutexAttempt()` is stated in the change log of the hotfix and was read in the code.
[^lifespans]: Rows from the tables of this article: [Proven Regressions](#proven-regressions), [Regressions Named in the Change Logs](#regressions-named-in-the-change-logs). The two errors of FE U1 are drawn from that package on, because exec 53.80 is in no package examined and mounter.library first does the mounting in FE U1 ([Final Edition and FE Update 1](final_edition_and_update1.md)). Dates: [Release Matrix](release_matrix.md#releases).
[^usbsys]: Read in the disassembly of both versions, twice and independently. The boot log is from one start of the emulated X5000 with exec 54.57. The motive of the author is our conclusion.
[^hid]: One start of the emulated X5000 with the icon of U1 removed; the driver crashed twice, and the log line before says that the library could not be opened. The new driver crashed on kernel 54.30 as well, so the kernel is not the reason.
[^behavior]: `ReleaseSemaphore()` by the code; the change log of the hotfix says only that the check for a corrupt semaphore was fixed; the empty slots by the code; the dos interface and `HexToLong()` tried with dos 53.158, 54.112 and 54.136; `RS_ERRSTR` from SDK `libraries/timesync.h`; the rest from the change logs. The comparison of dos.library had 72 result lines.
[^logs]: Change logs of FE Update 1 (diskfont.library), FE Update 2, its hotfix and FE Update 3, each under the name of the module; the loader under Kickstart, `libpng12.so` under Shared Objects, the Console preferences under Preferences. The log of FE Update 2 gives only the last version of a module, so the correction can be in an earlier one that was never released. The log used here is that of January 2021, which names exec 54.30; that the BlizzardPPC error was repaired by 54.28 follows because the log of the hotfix does not have it. The effect of `Memory_Readable()` is concluded from the entries of both logs. The soft links were tried on the emulated X5000.
[^suspicions]: Comparison by function, which finds differences, not errors. The wait for the second-level cache is at 0x01003ED8 in kernel 54.57; the DMA task and the port reset were read in the code.
