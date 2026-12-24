[← Home](../README.md) · [Diagnostics](README.md)

# Graphics, 3D and Sound Defects — Index by Symptom and Module

<!-- type: reference -->

> **Applies to**: AmigaOS 4.1 FE with graphics.library 54.x, and the drivers and libraries of Enhancer Software up to 2.2; versions are named in each row

## Overview

This index gathers the defects of graphics drivers, 3D libraries, the compositor and sound that are described in other articles of this base, with the symptom, the affected versions and a link to the article that holds the details. It continues [Known Defects](known_defects.md), whose entries G1 to G4 it repeats in one line each. The other letters (D, C, NV, W, M, S) are used on this page only. Most of the modules here are third-party files of [Enhancer Software](../16_updates/enhancer_software.md), not parts of AmigaOS.

## How Far Each Entry Is Proven

The column "Basis" says how the base knows the defect. Nothing here was seen on a real board.[^basis]

| Word | Meaning |
|---|---|
| test | seen in a test on an emulated machine |
| code | read in the machine code of the module |
| change log | stated by the author of the module in its Readme; not checked here |
| autodoc | stated in the SDK documentation |

## Find by Symptom

| What you see | Look at |
|---|---|
| The picture freezes, the processor runs, the pointer may still move | [D1](#drivers-of-the-graphics-card), [D3](#drivers-of-the-graphics-card), [NV1](#warp3d-nova-and-opengl-es-2), [NV2](#warp3d-nova-and-opengl-es-2); if the heartbeat says `memory BUSY`, it is [K1](known_defects.md#k1-deadlock-in-the-pager) instead |
| A 3D window stays black or empty, and no call reports an error | first [the checklist for Nova](../07_3d/warp3d_nova.md#4-the-silent-screen-nothing-appears-no-error), then [NV6](#warp3d-nova-and-opengl-es-2), [W2](#warp3d-and-minigl) |
| Wrong geometry, wrong letters or wrong textures in an OpenGL ES 2 program | [NV6](#warp3d-nova-and-opengl-es-2), [NV7](#warp3d-nova-and-opengl-es-2) |
| Missing or damaged textures | [NV4](#warp3d-nova-and-opengl-es-2), [W2](#warp3d-and-minigl) |
| A program opens an 8-bit screen for 3D | [NV3](#warp3d-nova-and-opengl-es-2) |
| An old 3D game is white, washed out, too dark or garish | [W1](#warp3d-and-minigl), [M1](#warp3d-and-minigl) |
| Broken geometry in a MiniGL program | [M2](#warp3d-and-minigl) |
| Garbage instead of the mouse pointer | [G1](known_defects.md#g1-pcigraphicscard-loses-the-start-of-video-memory) |
| `CompositeTags()` reports success and draws nothing | [G3](known_defects.md#g3-negative-offsets-in-compositing) |
| Crash with `ip` 0 inside graphics.library during composition | [G4](known_defects.md#g4-forced-software-composition) |
| The system locks during composition with triangles | [C1](#compositor-and-2d) |
| The system becomes unstable after an OpenGL ES 2 program has ended | [NV8](#warp3d-nova-and-opengl-es-2) |
| No sound at all, although card and driver are installed | [S2](#sound), [S3](#sound) |
| WAV files do not open, other sound works | [S1](#sound) |

## Drivers of the Graphics Card

| ID | Module, versions | Defect | Basis | State | Details |
|---|---|---|---|---|---|
| D1 | RadeonHD.chip 0.65, 2.22, 3.6, 3.7 | when the GPU hangs, the driver waits for it without a limit while it holds the board lock of graphics.library; every task that draws then waits too. No reset, usually no message | code | open in 3.7 | [When the GPU Hangs](../06_graphics/radeon_hd_and_rx_drivers.md#when-the-gpu-hangs) |
| D2 | RadeonHD.chip before 3.2 and before 3.7 | a crash in connection with paging (corrected in 3.2); addresses above 4 GiB (corrected in 3.7) | change log | repaired | [RadeonHD.chip](../16_updates/enhancer_software.md#radeonhdchip) |
| D3 | RadeonRX.chip betas 1.12 to 2.2 | endless loops, a buffer overflow and a data storage exception, corrected in 2.9 and 2.10; 1.18 broke the loading of the firmware | change log | repaired in 2.11 | [RadeonRX.chip](../16_updates/enhancer_software.md#radeonrxchip) |
| G1 | PCIGraphics.card 53.15, 53.18 | the start of video memory is lost on classic Radeon cards with a ROM | code | open | [G1](known_defects.md#g1-pcigraphicscard-loses-the-start-of-video-memory) |
| G2 | ATIRadeon.chip 53.29 | uses a bus address as a pointer; stops at start with kernel 53.89 | code | open | [G2](known_defects.md#g2-atiradeonchip-and-pci-addresses) |

RadeonRX.chip 2.11 reports a hung queue on the serial port and tries a soft reset after three seconds. That is the practical difference between the two drivers when a picture freezes.[^drivers]

## Compositor and 2D

| ID | Module, versions | Defect | Basis | State | Details |
|---|---|---|---|---|---|
| G3 | ATIRadeon.chip 53.29 | `CompositeTags()` with a negative offset draws nothing | code | open | [G3](known_defects.md#g3-negative-offsets-in-compositing) |
| G4 | graphics.library 54.226 | forced software composition with mixed source formats jumps to address 0 | test | trigger not isolated | [G4](known_defects.md#g4-forced-software-composition) |
| C1 | graphics.library, `CompositeTags()` with triangles | no software path as of 4.1 Update 3, and indices are not checked: a wrong one can lock the system | autodoc | not tested | [Triangles](../06_graphics/compositing.md#triangles) |

## Warp3D Nova and OpenGL ES 2

| ID | Module, versions | Defect | Basis | State | Details |
|---|---|---|---|---|---|
| NV1 | Warp3DNova before 1.84, and 54.1 to 54.3, on an RX 570 or 580 | freezes and corrupted pictures | change log | repaired in 1.84 and 54.4 | [Limits and Versions](../07_3d/warp3d_nova.md#limits-and-versions) |
| NV2 | Warp3DNova 1.67 to 1.83 | several GPU freezes, on Southern Islands cards and from `switch` in shaders; 1.76 and 1.78 each brought a new error | change log | repaired step by step | [Warp3D Nova](../16_updates/enhancer_software.md#warp3d-nova) |
| NV3 | Warp3DNova before 1.71 | `W3DN_BestModeID()` returns an 8-bit mode | change log | repaired; check the depth yourself | [Finding a GPU](../07_3d/warp3d_nova.md#finding-a-gpu-and-creating-a-context) |
| NV4 | Warp3DNova before 54.9 to 54.12 | textures missing or damaged, because the library did not wait for the end of a DMA transfer | change log | repaired | [Warp3D Nova](../16_updates/enhancer_software.md#warp3d-nova) |
| NV5 | Warp3DNova 54.7, 54.13 | each brought a new error: Southern Islands unusable, vertex tests failed | change log | repaired in 54.8 and 54.14 | the same |
| NV6 | ogles2.library 2.x together with Warp3DNova 54.x | wrong graphics; among other things wrong output of `glDrawElements` with 8- or 16-bit indices | change log | take ogles2 3.2 or newer | [3D Parts of Different Releases](../16_updates/enhancer_software.md#3d-parts-of-different-releases) |
| NV7 | ogles2.library 2.0, 2.4, 2.8 | geometry in wrong places (2.0), wrong letters and textures from missing flushes | change log | repaired in 2.2, 2.4, 2.8 | [ogles2.library](../16_updates/enhancer_software.md#ogles2library) |
| NV8 | ogles2.library before 2.6 | closed dos.library when it was removed from memory; the system became unstable | change log | repaired in 2.6 | the same |

The version numbers of Nova run in two parallel lines, 1.x and 54.x. Do not compare them as one row of numbers: [Limits and Versions](../07_3d/warp3d_nova.md#limits-and-versions) shows the test.[^nova]

## Warp3D and MiniGL

| ID | Module, versions | Defect | Basis | State | Details |
|---|---|---|---|---|---|
| W1 | W3D_R200.library 53.30 | the default blend function is overwritten with zero when a context is created; programs that rely on the default come out white or washed out | code, and a test on the emulated card | open | [The Trusted Default](../07_3d/warp3d.md#1-the-trusted-default-blending-without-a-blend-function) |
| W2 | W3D_R200.library 53.30 | `W3D_SetTexEnv()` followed by `W3D_DrawElements()` draws the plain vertex color, and every call reports success | test | open | [Separate and Interleaved Arrays](../07_3d/warp3d.md#separate-and-interleaved-arrays) |
| M1 | MiniGL, inline color functions | integer colors are converted wrongly: a signed byte is divided by 255, and the divisor for 32-bit values lacks a digit | code (the SDK header) | open in SDK 54.25 | [Colors Given as Integers](../07_3d/minigl.md#colors-given-as-integers) |
| M2 | MiniGL, `glLockArraysEXT()` | the configuration header itself calls the implementation "buggy and incomplete"; 2.23 corrected a part | the SDK header | partly open | [The Buggy Extension](../07_3d/minigl.md#4-the-buggy-extension-trusting-the-compiled-vertex-arrays) |

## Sound

| ID | Module, versions | Defect | Basis | State | Details |
|---|---|---|---|---|---|
| S1 | sound.datatype 53.7 together with wav.datatype 54.14 | WAV files no longer open after FE Update 2 was installed over Enhancer Software 2.2: the newer class asks for a method that the older superclass lacks | code, and one disk in this state | repaired by one file | [WAV Files Fail After FE Update 2](../16_updates/enhancer_software.md#wav-files-fail-after-fe-update-2-cause-and-repair) |
| S2 | AHI settings | not a defect: the settings name a mode of a card that is not installed, the open fails and the system stays silent | test | – | [Units Are Presets](../09_devices/ahi_audio.md#units-are-presets) |
| S3 | AHI, unit 0 | not a defect: a player that keeps unit 0 open blocks every low-level program | see the article | – | [The Hoarded Unit](../09_devices/ahi_audio.md#4-the-hoarded-unit) |

No defect of `ahi.device` or of a sound driver itself is documented in this base.[^sound] The sound hardware of each machine and sound over HDMI are not covered here either.

## Not Known

- Whether D1 strikes on a real card, and how often. It was read in the code.
- Every row with the basis "change log": the statement is the author's; neither the error nor the repair was reproduced here.
- Defects of va.library, Warp2D and the video decoding of RadeonRX.chip: not examined.

## References

- The linked articles, each with its own sources
- Readme files of Enhancer Software 1.x to 2.2 for the rows marked "change log", as cited in [Enhancer Software](../16_updates/enhancer_software.md)

## See Also

- [Known Defects](known_defects.md)
- [Diagnosing Hangs](diagnosing_hangs.md)
- [Regressions](../16_updates/regressions.md)
- [Radeon HD and RX Drivers](../06_graphics/radeon_hd_and_rx_drivers.md)
- [3D Overview](../07_3d/3d_overview.md)

[^basis]: The basis of each row is that of the linked article; this index adds no test of its own.
[^drivers]: D1 and the behavior of RadeonRX.chip 2.11: disassembly of the drivers, as described in [Radeon HD and RX Drivers](../06_graphics/radeon_hd_and_rx_drivers.md); the function of D1 was compared in RadeonHD.chip 0.65, 2.22, 3.6 and 3.7. D2 and D3: Readme files of Enhancer Software. G1 and G2: disassembly, see their entries.
[^nova]: Readme files of Warp3D Nova and ogles2.library in Enhancer Software, as listed version by version in [Enhancer Software](../16_updates/enhancer_software.md#warp3d-nova). W1 and W2: disassembly of W3D_R200.library 53.30 and tests on the emulated R200 card; no real card was tested. M1: the inline functions in the MiniGL headers of the SDK 54.25. M2: `mgl/config.h`.
[^sound]: S1: the method number was read in wav.datatype 54.14 and sound.datatype 53.7, and the same file was opened on two disks. S2: the preferences of the emulated X5000. S3: as described in [AHI Audio](../09_devices/ahi_audio.md); this index did not test it again.
