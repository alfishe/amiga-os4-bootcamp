[← Home](../README.md) · [Updates and Releases](README.md)

# Regressions — What a Release Broke, Repaired or Left Broken

> **Type**: reference
> **Applies to**: AmigaOS 4.1 Final Edition with FE Update 1 (exec 53.89), FE Update 2 with its hotfix (54.30) and FE Update 3 (54.57); older releases as far as their change logs name an error

## Overview

This article answers two questions for each defect: in which release did it appear, and in which did it go? The first part follows every entry of [Known Defects](../13_diagnostics/known_defects.md) through three system levels, the second lists what a release made worse, proven cases first and suspicions apart from them. Symptoms and ways round are in Known Defects; this article gives only versions and evidence. Use it before an update, and before you blame an update.

## How to Read the Tables

| Mark | Meaning |
|---|---|
| **present** | seen in a test `[Live]`, in the code `[RE]`, or both, as noted |
| **fixed** | the test passes or the code differs in the right place |
| "same file" | the release does not contain the module, so nothing can have changed |
| – | not examined |

"FE U1", "FE U2" and "FE U3" stand for FE Update 1, 2 and 3. The column FE U1 describes the X5000 disc of 2016 with kernel 53.89, which has that level. "FE U2" always means with the hotfix.

Three limits:

- **All tests ran in an emulated X5000**, apart from those of K8, K12, K13 and F10, which ran on other emulated machines (K8 and K12 on both). The kernels 53.89 and 54.30 carried a patch against K1 and K2. The 54.57 kernel had none, it was changed only where the emulator lacks hardware.
- **"Introduced" is known only as far back as files were examined.** "53.89 or earlier" means that no older kernel was tested for it.
- **A comparison by function finds differences, not errors.** The compiler changed between FE U2 and FE U3 for many modules. A regression is listed as proven only if it was read in the code or seen in a test.

## Known Defects Through Three Releases

The picture shows the state of every entry at each level; versions and evidence are in the tables below it.

<img src="assets/defects_through_updates.svg" width="1000" alt="38 known defects at the levels FE Update 1, 2 and 3: most rows stay present in all three; rows with a yellow bar were repaired, appeared or changed; cells that were not examined are marked">

*Drawn from the three tables of this section; the evidence of each cell is there. K5 has two rows, because only one half of it was repaired. K8, K9 and K13 describe the X5000. All tests ran in emulated machines.*

### Kernel

| ID | Defect | FE U1, 53.89 | FE U2, 54.30 | FE U3, 54.57 | Verdict |
|---|---|---|---|---|---|
| [K1](../13_diagnostics/known_defects.md#k1-deadlock-in-the-pager) | lock orders in the page layer | present, `[RE]` `[Live]` | present, `[RE]` `[Live]` | present, `[RE]` `[Live]` | **open**; came with 53.89 or earlier |
| [K2](../13_diagnostics/known_defects.md#k2-alert-with-the-memory-lock-held) | alert while the memory lock is held | present, `[RE]` `[Live]` | present, `[RE]` | present, `[RE]` `[Live]` | **open** |
| [K3](../13_diagnostics/known_defects.md#k3-interrupt-chains-do-not-stop) | result 1 does not end a chain | present, 73 of 73 | present, 75 of 75 | present, 75 of 75 | **open**, or the autodoc is wrong |
| [K4](../13_diagnostics/known_defects.md#k4-extended-memory-policies) | `Map()` with `EXTMEMPOLICY_ACCESS` | present, `[RE]` `[Live]` | present, `[RE]` | present, `[RE]` `[Live]` | **open** |
| [K5](../13_diagnostics/known_defects.md#k5-wrong-statements-in-crash-reports) | store called a load | present | **fixed** `[RE]` | fixed, `[RE]` `[Live]` | fixed in FE U2, not in its change log |
| K5 | section offset too small | present | present `[Live]` | present `[Live]` | **open** |
| [K6](../13_diagnostics/known_defects.md#k6-crash-report-cut-off) | report ends after a jump to 0 | present | **fixed** `[RE]` `[Live]` | fixed `[Live]` | fixed in FE U2, not in its change log |
| [K7](../13_diagnostics/known_defects.md#k7-extended-memory-when-no-page-is-left) | full memory maps physical page 0 | present, `[RE]`; hang seen | present, `[RE]`; hang seen | present, `[RE]` `[Live]` | **open**; first described here |
| [K8](../13_diagnostics/known_defects.md#k8-program-exceptions-jump-to-address-0) | illegal instruction or `trap` jumps to 0 | correct, `[RE]` `[Live]` | **present**, `[RE]` `[Live]`; also in 54.28 `[RE]` | fixed, `[RE]` `[Live]` | regression of FE U2 on the X5000 only, fixed in FE U3 |
| [K9](../13_diagnostics/known_defects.md#k9-return-from-a-trap-handler) | result of a trap handler used as an address | correct, `[RE]` `[Live]` | in the code, hidden by K8 | **present**, `[RE]` `[Live]` | regression on the X5000 only, **open** |
| [K10](../13_diagnostics/known_defects.md#k10-zero-bytes-of-executable-memory) | 0 bytes of executable memory crash the kernel | present, `[RE]` `[Live]` | **fixed** `[Live]` | fixed `[Live]` | fixed in FE U2 |
| [K11](../13_diagnostics/known_defects.md#k11-cachecleare-for-generated-code) | `CacheClearE()` with `CACRF_ClearI` writes back one line | present `[RE]` | present `[RE]` | present `[RE]` | **open**; X5000, Sam440, Sam460; came with 53.89 or earlier |
| [K12](../13_diagnostics/known_defects.md#k12-start-values-of-the-floating-point-registers) | FPU state of a new process not defined | present `[RE]` | present, `[RE]` `[Live]` | present `[RE]` | **open** on all machines; Classic already with 53.16 `[RE]` |
| [K13](../13_diagnostics/known_defects.md#k13-performancemonitorresource) | `SetBreakpoint()`, `CounterControl()` of performancemonitor.resource | no resource on the X5000; `CounterControl()` wrong on Classic with 53.70 `[Live]` | no resource on the X5000; `CounterControl()` wrong on the Pegasos II `[Live]` | present `[RE]` | `CounterControl()` is older than FE U2; both came to the X5000 with FE U3, **open** |

*Counts for K3: calls of the second server on the vertical blank chain, one run per system, same program `[Live]`.*

**K6 and the offsets of K5 in 54.30.** Two jumps to address 0 in a trap handler gave a complete report: "No Disassembly (ISI)", registers, code around LR, task lists `[Live]`. The text "No Disassembly" is in the debug kernels 54.30 and 54.57, not in 53.89 `[RE]`. The same reports show a symbol at the start of its section as "section 10 @ 0xFFFFFFFC", which is 4 too small `[Live]`. For files in "section 0" both 54.x kernels are 0x24 too small, see [K5](../13_diagnostics/known_defects.md#k5-wrong-statements-in-crash-reports).

**K2, compared for this article.** The two functions that free a page are at 0x010538E4 and 0x01053DC0 in the stock 54.30 kernel, at 0x010569F4 and 0x01056ED0 in 54.57. They are identical instruction for instruction, except for the address of ExecBase. The alert 0x0100000F is still the last act of the function (0x01056B40), and the caller gives the memory lock back only after the return `[RE]`. With the 54.57 debug kernel a wrong `FreeVec()` stopped the log at the known line `[Live]`:

```text
[mem_page_free] *** Warning: No matching page for free memory request 0x74652031
[_impl_Alert] Alert (0x0100000F) called from 0x01849DA4
[_impl_SuspendTask] Suspending self (Background CLI)

Kernel command line: serial debuglevel=7

Registers pointing to code:
```

The first line is the clue in practice. Only the debug kernel prints it, and it names the wrong pointer.

**K1, seen live with 54.57.** The change log of FE U3 speaks of possible races that were resolved. The order of the locks is not among them: a program that wrote to `RAM:` and a task that started a process blocked each other over the backend lock and the lock of the page descriptor allocator. Earlier hangs used the page lock and the backend lock. The table with both sides is in [K1](../13_diagnostics/known_defects.md#k1-deadlock-in-the-pager).

```mermaid
flowchart LR
    W["Writer to RAM:<br/>holds backend lock"] -->|"wants a page descriptor"| A["allocator lock"]
    P["Task that starts a process<br/>holds allocator lock"] -->|"allocator grows: PageMap"| B["backend lock"]
    A -. "held by" .-> P
    B -. "held by" .-> W
```

### Loader, DOS, Network, USB

| ID | Defect | FE U1 | FE U2 | FE U3 | Verdict |
|---|---|---|---|---|---|
| [L1](../13_diagnostics/known_defects.md#l1-missing-shared-object) | missing shared object ends in a guru | present `[Live]` | – | not seen with two test programs `[Live]` | stated as fixed in elf 54.5; no control run |
| [L2](../13_diagnostics/known_defects.md#l2-libzso1-is-missing) | `libz.so.1` missing | disk of 2021 | stated: links reset | installer makes the links `[RE]` | fixed by the installers |
| [F1](../13_diagnostics/known_defects.md#f1-ram-disk-and-4-gib-offsets) | seek beyond 4 GiB in `RAM:` | present, handler 53.172 | present, 54.24 | present, same file | **open** `[Live]` |
| [F2](../13_diagnostics/known_defects.md#f2-foreach) | `ForEach` without `STEP` | present, 53.3 | same file as FE U3 | present, 53.4 `[RE]` `[Live]` | **open**; the cause is known now |
| [F3](../13_diagnostics/known_defects.md#f3-smartfilesystem-above-2-tib) | SmartFilesystem above 2 TiB | seen with 1.293 of the Enhancer Software, not a file of AmigaOS | not in the package | not in the package | **open**; 1.290 of AmigaOS not tested |
| [F4](../13_diagnostics/known_defects.md#f4-other-limits-above-2-tib) | mounter and USB disks above 2 TiB | present, 53.83 | – | mounter: file of FE U2. USB: 53.86 not tested | **open** or unknown |
| [F5](../13_diagnostics/known_defects.md#f5-relative-soft-links-in-the-root-of-ram) | relative soft links in the root of `RAM:` | present | **fixed** | fixed | fixed in FE U2 `[Live]` |
| [F6](../13_diagnostics/known_defects.md#f6-ngfs-loses-changes-at-dismount), [F7](../13_diagnostics/known_defects.md#f7-ngfs-with-an-invalid-root-directory) | NGFS: changes lost at dismount; crash with an invalid root directory | present, 54.34 `[Live]` | same file | same file | **open**; the file came with the X5000 disc |
| [F8](../13_diagnostics/known_defects.md#f8-ngfcheck-repairs-only-a-part) | incomplete repair by `NGFCheck` | present, 54.23 `[Live]` | same file | same file | **open** |
| [F9](../13_diagnostics/known_defects.md#f9-hard-links-in-the-root-of-ram) | hard link in the root of `RAM:` crashes the caller | correct, 53.172 `[RE]` | **present**, 54.24, `[RE]` `[Live]` | same file | **regression of FE U2**, open |
| [F10](../13_diagnostics/known_defects.md#f10-waitforchildexit-misses-the-end-of-a-child) | `WaitForChildExit()` misses the end of a child | function is a stub | **present**, 54.112, `[RE]` `[Live]` | stated: repaired in 54.120; 54.136 not tested | new with the function; stated as fixed in 54.120 `[AutoDoc]` |
| [N1](../13_diagnostics/known_defects.md#n1-name-functions-without-code) | name functions without code | present, 4.307 | present, same file | **fixed**, 4.370 | fixed in FE U3 `[Live]`, not in its change log |
| [N2](../13_diagnostics/known_defects.md#n2-network-interface-added-again) | interface added again | seen, 4.307 | same file | – | unknown |
| [N3](../13_diagnostics/known_defects.md#n3-service-names-in-getaddrinfo) | service name gives port 0; no socket type gives an error | function had no code | the same | **present** `[Live]` | new, came with the repair of N1 |
| [U1](../13_diagnostics/known_defects.md#u1-long-lines-in-usb-driver-descriptions) | long line in a driver description | – | correct, 53.22 `[RE]` | **present**, 53.31 | **regression of FE U3** |
| [U2](../13_diagnostics/known_defects.md#u2-hidusbfd-without-nonvolatilelibrary) | HID driver crashes without `nonvolatile.library` | – | correct, 53.14 `[Live]` | **present**, 53.23 | regression of FE U3; not expected on a board |

### Input, Windows, Graphics

| ID | Defect | FE U1 | FE U2 | FE U3 | Verdict |
|---|---|---|---|---|---|
| [I1](../13_diagnostics/known_defects.md#i1-nested-lockscreen) | nested `LockScreen()` | present, intuition 54.26 | present, 54.28 `[Live]`, one run | present, 54.33 `[Live]`, one run | **open** |
| [I2](../13_diagnostics/known_defects.md#i2-catalogs-in-utf-8) | catalogs in UTF-8 or US-ASCII | present, locale 54.2 | same file | present `[Live]` | **open** |
| [I3](../13_diagnostics/known_defects.md#i3-mouse-axes-in-amigainput) | mouse axes | present, driver 52.1 | same file | same file | **open** |
| [I4](../13_diagnostics/known_defects.md#i4-getinterface-on-keyboarddevice) | `GetInterface()` on keyboard.device | present `[Live]` | present `[Live]` | present `[Live]` | **open**, same file 53.12 |
| [G1](../13_diagnostics/known_defects.md#g1-pcigraphicscard-loses-the-start-of-video-memory) | start of video memory | present, 53.15 | present, 53.18 | same file | **open** |
| [G2](../13_diagnostics/known_defects.md#g2-atiradeonchip-and-pci-addresses) | ATIRadeon.chip uses the bus address as a pointer | present, 53.29 | same file; no effect expected with exec 54.30 `[Inferred]` | same file, the same | **open** in the driver, hidden by the kernel |
| [G3](../13_diagnostics/known_defects.md#g3-negative-offsets-in-compositing) | ATIRadeon.chip ignores negative offsets | present, 53.29 | same file | same file | **open** |
| [G4](../13_diagnostics/known_defects.md#g4-forced-software-composition) | forced software composition | present, 54.226 | – | each source format alone works, 54.256 `[Live]` | unknown |

**Summary of the first part.** Of the 38 entries, FE Update 2 repaired F5, K6, K10 and the first half of K5, and brought K8, F9 and F10. FE Update 3 repaired N1 and K8, by the autodoc also F10, and brought N3, U1, U2 and, with a resource that is new on the X5000, K13; K9 takes effect only there. L1 is probably gone. L2 was a matter of missing files. The three defects that can stop the whole system, K1, K2 and K7, have survived both updates.

## Proven Regressions

| Release | Module | What got worse | Until | Evidence |
|---|---|---|---|---|
| FE U3 | usbsys.device 53.31 | buffer overflow on a long line, U1 | open | `[RE]` `[Live]` |
| FE U3 | hid.usbfd 53.23 | crash if `nonvolatile.library` cannot be opened | open | `[Live]`, see below |
| FE U2, both archives | exec 54.28 and 54.30, X5000 | program exceptions jump to address 0, K8 | 54.57 | `[RE]`; `[Live]` with 54.30 |
| FE U2, visible in FE U3 | exec, X5000 | the return from a handler for program exceptions fails, K9 | open | `[RE]`; `[Live]` with 54.57 |
| FE U2 | ram-handler 54.24 | a hard link in the root of `RAM:` crashes the caller, F9 | open | `[RE]` `[Live]` |
| FE U2, first archive | exec 54.28 | a failed `MutexAttempt()` leaves task switching off | 54.30 | stated and `[RE]`, see [the hotfix](kernel_dos_history.md#the-hotfix-checked-in-the-code) |

### usbsys.device 53.31, Analyzed Again

The line reader was read a second time, independently of the first finding, in both versions `[RE]`:

| Step | 53.22 (0x010017EC to 0x01001820) | 53.31 (0x010013A0 to 0x01001454) |
|---|---|---|
| Buffer | fixed length | 1028 bytes at the start; capacity counted as 1024 |
| Length of the line above 1024? | set to 1024 | allocate capacity + 1028 = 2052 bytes, capacity becomes 2048 |
| Is the new buffer large enough? | – | **not checked** |
| Copy | at most 1024 bytes | the whole line, then a zero byte |

The author wanted to remove the limit of 1024 characters, probably because a description can now list several products `[Inferred]`. An `if` where a loop or a direct size is needed made a crash out of a harmless cut:

```c fragment
/* reconstruction in C, not the original source; an excerpt without declarations */
if (length > capacity) {
    char *bigger = alloc(capacity + 1024 + 4);    /* wrong: use length + 1 */
    capacity += 1024;
    buffer = bigger;
}
memcpy(buffer, line, length);                      /* length can be 9419 */
buffer[length] = 0;
```

In a boot log the size of the copy was 9419 bytes and the buffer began at 0x6D6C9000; the store failed at 0x6D6CB000, two pages later `[Live]`:

<img src="assets/usbsys_line_overflow.svg" width="1000" alt="To scale: 53.22 copies at most 1024 bytes; 53.31 has a buffer of 2052 bytes for a line of 9419 bytes, overwrites the memory behind it without a message and fails at 0x6D6CB000, two pages after the start">

*Drawn to scale. Sizes from the code `[RE]`; line length and addresses of 53.31 from one start of the emulated X5000 with exec 54.57 `[Live]`.*

Everything between the end of the buffer and the failing page had been overwritten before the crash. The failing address changed from start to start, the function did not. Lines of 1025 to 2050 characters fit into the enlarged buffer and are now read completely, which is the intended improvement.

### hid.usbfd 53.23 Without nonvolatile.library

In one start with the U1 icon removed, the driver from disk crashed twice with a read at address 0xCC: a call through an interface pointer that was NULL. The log line before says that `nonvolatile.library` could not be opened `[Live]`. The library never opens in this emulator, because it has no NVRAM. With FE U2 the same emulator runs `hid.usbfd` 53.14 without this crash. The new driver on kernel 54.30 crashed as well, so the kernel is not the reason `[Live]`.

On a real X5000 the library is expected to open `[Inferred]`. So this is a missing check, and **no explanation for problems on a board**.

## Behavior Changes That Look Like Regressions

These are not errors of the new version. A program that relied on the old behavior fails all the same:

| Release | Change | What happens | Evidence |
|---|---|---|---|
| FE U2 hotfix | `ReleaseSemaphore()` raises an alert also for one release too many | alert 0x01000008 in an old program; the fault is in the program | stated, `[RE]` |
| FE U2 | an empty library slot returns 0 | no crash any more, but a silent failure | `[RE]` |
| FE U2 | dos.library interface four slots shorter | a call behind the end of the table | `[Live]`, see [why](kernel_dos_history.md#why-the-interface-became-shorter) |
| FE U2 | ARexx port of the notifications renamed to `NOTIFYA` | old scripts find no port | stated |
| FE U2 | `C:Info` needs the colon in a device name | scripts stop | stated |
| FE U3 | `HexToLong()` returns −1 for a value above 32 bits; before, it dropped the first digits. Leading zeros do no harm | value 0 instead of a wrong value | `[Live]`: "123456789" gives 9 and 0x23456789 in 53.158 and 54.112 |
| FE U3 | timesync.library: the tag `RS_ERRSTR` only returns NULL since 53.10; FE U2 has 53.8, FE U3 53.11. The header renames it to `RS_ERRSTR_OBSOLETE` | an old program gets no error text, and its source does not compile with SDK 53.34 or later | `[SDK]` `libraries/timesync.h` |
| FE U3 | Shell tabs: right Amiga with `<` or `>`, not Alt-Tab | habit | stated |
| FE U3 | pointing devices with absolute positions are treated as tablets | another path for the events | stated |

A battery of 72 result lines from string, pattern, date, path, file, link and argument functions of dos.library gave the same output with 54.112 and 54.136, with one exception: `HexToLong()` `[Live]`. The restructuring of dos.library in FE U3 therefore left no trace in the everyday functions that were tested. Notifications, asynchronous I/O and packets were not in this test.

## Regressions That the Change Logs Name

A line such as "broken since" in a change log tells which release had an error, even when the author wrote it for another reason. All entries are stated, not verified:

| Broken in | Module | Error | Repaired in |
|---|---|---|---|
| exec 53.80 | memory allocator on BlizzardPPC | crashes, instability | FE U2, 54.28 |
| window.class 51.12 | background fill of a subclass | freeze when the window opens | FE U2, 54.14 |
| filesysbox.library 53.29 | path buffers made too small | memory overwritten in `FbxUpdatePaths()` | FE U2, 54.9 |
| textclip-handler 53.2 | wrong field of the file handle used | not described | hotfix, 53.4 |
| application.library 53.29 | unfinished code was shipped | trouble with some programs | hotfix, 53.30 |
| Console preferences 53.23 | old icon stays behind | cosmetic | FE U2, 53.28 |
| mounter.library before 53.20 | a rule for floppy-like media was lost when the library was split off | an existing unit number was not used for such media | FE U2, 53.20 |
| newlib.library before 53.61 | test for a feature of bsdsocket.library | sockets did not open with older versions of that library | FE U2, 53.61 |
| graphics.library before 54.248 | change in `GetBitMapAttr()` for the pixel format | "some problems" | FE U2, 54.248 |
| system disk of the X5000 | `libpng12.so` | file was broken | FE U2 |
| dos.library between 54.112 and 54.136 | restructuring of paths | wrong object names in notifications | 54.136 |
| dos.library 54.112 (hotfix) | the internal check `Memory_Readable()` was narrowed to pages that the user may write | read-only memory counted as unreadable `[Inferred]` from the entries of both logs | FE U3, 54.136 |
| dos.library, "introduced earlier" | soft links to drawers | not resolved | 54.136 |
| SDK, early V53 | macro `EXD_IS_SOFTLINK` tested unassigned bits | `ExamineDir()` seems to return wrong types | worked around in dos 54.112 and 54.136 |
| string.gadget 53.22 | cursor at the end of the text | wrong width | FE U3, 53.24 |

*Sources: change logs of FE Update 2, its hotfix and FE Update 3.*

Notes:

- **Classic owners lived with the first row from 2016 to 2020.** The FE U1 archive contains exec 53.89, and the correction came with 54.28.
- **The soft link row was not reproduced.** Relative and absolute links in `RAM:` resolved correctly in 54.112 and in 54.136 `[Live]`. The error probably existed only in versions between the two, or on other file systems `[Inferred]`.
- **The macro is compiled into programs.** A program that was built with the old SDK keeps the error; the library only hides it. Build again.
- **`listbrowser.gadget` 53.81** accepts the Tab key in inline editing "again?", with the question mark in the log. In which version it was lost is not known.

Errors that older updates introduced and that were found in the code, for example the wrong loop bounds in the examined kernels from 4.0 to 4.1 Update 3, are in [From 4.0 to 4.1 Update 6](os40_to_update6.md#three-kernels-and-one-memory-lock). Files that a later package replaced by an **older** version are in [Release Matrix](release_matrix.md#downgrades-by-installation).

## Suspicions, Not Proven

| Module | What was noticed | Why it is not proven |
|---|---|---|
| exec 54.57, X5000 | the function that switches on the second-level cache waits as long as the register reads back the value that was written (0x01003ED8) `[RE]` | on a board the loop evidently ends. The emulator needs a change to pass it |
| graphics.library 54.256 | one DMA task with priority 0 serves all programs `[RE]` | a delay behind busy tasks follows from the design, but cannot be tested without a DMA controller |
| console.device 53.130 | large additions, many fixes for lock-ups | no new lock-up was seen; no long test was made |
| ehci.usbhcd 53.42 | text segment nearly doubled | isochronous transfers explain it; no hardware test |
| hub.usbfd 53.20 | a port is switched off and on when a device does not attach `[RE]` | a slow device could be reset more often than before; not observed |
| elf.library 54.5 | constructors are now called by the library, no longer by code in the program | programs from other compilers may have relied on the old way. Programs built with the current compiler ran |

For elf, intuition, console, ehci and hub the comparison by function found **no** proven new error. That is a weak statement: the compiler or the structure of these modules changed so much that no complete reading was possible.

## What an Update Changes for Known Defects

| Starting point | Effect |
|---|---|
| exec 54.28 | the hotfix (54.30) and FE U3 repair the mutex error that can stop task switching |
| FE U2 with hotfix | of the defects listed here FE U3 adds only U1, U2, N3 and K13; K9 replaces K8. U1 needs a file with a long line in `DEVS:USB/fdclasses`. Programs that use `getaddrinfo()` gain |
| hangs with FE U2 | K1, K2 and K7 are still in the code of FE U3. See [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md) |
| a support case after an update | compare the module version with the first table, then ask for a log of the debug kernel |

## Not Known

- How often K1 strikes with 54.57. One hang was seen in a handful of test starts; no series was made.
- Whether the regressions behave in the same way on real boards. U1 is in the code and does not depend on the hardware.
- Regressions in modules that were not tested at all: datatypes, preferences, MUI, printing.

## References

- Change logs of FE Update 1, FE Update 2, its hotfix and FE Update 3 (`ChangeLog.guide` in the archives)
- Disassembly of the X5000 kernels 53.89, 54.30 and 54.57, `usbsys.device` 53.22 and 53.31, `C:ForEach` 53.4 `[RE]`
- Test programs in three emulated X5000 systems and their serial logs `[Live]`
- x5000-emu, `docs/os4-pager-deadlock.md`, `docs/os4-defects.md`
- SDK of FE Update 3: `dos.doc` (`HexToLong`), `bsdsocket.doc` (`getaddrinfo`)

## See Also

- [Known Defects](../13_diagnostics/known_defects.md): symptoms and ways round
- [Final Edition Update 3, Module by Module](update3.md)
- [Kernel and DOS History](kernel_dos_history.md)
- [Drivers and Network History](drivers_network_history.md)
- [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md): the locks behind K1 and K2
- [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md)
