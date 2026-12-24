[← Home](../README.md) · [Toolchain](README.md)

# Shipping a Program — Archive, Release Checklist, OS4Depot, Installer

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE and its updates; the archive was unpacked with LhA 2.15 on the emulated X5000 (dos 53.158)

## Overview

This guide covers the last step of a project: turning the files that [Building Projects](building_projects.md) produced into something a user can download, unpack and start. AmigaOS has no package manager and no application bundle. A program is delivered as one archive in the LhA format that unpacks to one directory, called a **drawer** on the desktop, and the user drags that drawer to wherever programs are kept.

The archive is the easy part. The harder questions come before it: which release of AmigaOS to promise in the `README`, what a user's system may lack that yours has, and what to try before the upload. The answers are a table of library versions per release and a checklist.

You should have the project of [Building Projects](building_projects.md): a program with a version string and a stack request, its icon, and the `dist` target of the makefile.

```mermaid
flowchart TD
    B["make dist:<br/>program, README, icons, catalogs"] --> A["hello-1.2.lha:<br/>drawer hello/ and hello.info"]
    A --> U["Unpack on the test system"]
    U --> C{"Checklist passed on the oldest<br/>release named in the README?"}
    C -->|"no"| F["Fix, raise the revision,<br/>make dist again"]
    F --> B
    C -->|"yes"| K["Store the .debug file<br/>of this release"]
    K --> P["Upload: OS4Depot,<br/>own site"]
```

---

## Prerequisites

- The finished project of [Building Projects](building_projects.md)
- A running AmigaOS 4 to unpack and start the archive: [A System to Test On](test_system.md)

## Step 1: The Archive

Build the archive and look into it on the build machine first:

```sh
os4 make dist                         # check, then pack
os4 lha l build/hello-1.2.lha         # list the content
```

The archive has **one** drawer at the top, so that unpacking does not scatter files over the user's directory. It may be made on another system. LhA 2.15 on the Amiga unpacks what the container's `lha` packed, keeps the time stamps and sets the `rwed` bits:[^lha]

```text
> lha -q x RAM:h.lha RAM:u/
> list RAM:u all
Directory "RAM:u/hello" on Wednesday 23-Dec-26
hello                         68232 ----rwed Today     06:48:56
README                           10 ----rwed Today     06:48:56
```

In this test the target directory existed and was written with a `/` at the end. The archive of the test held the program and the `README` only. With the icons and a catalog, `make dist` packs this, as `lha l` shows in the container; this fuller archive was not unpacked on AmigaOS:[^distlist]

```text
hello/
hello/Catalogs/german/hello.catalog
hello/README
hello/hello
hello/hello.info
hello.info
```

The top of the archive therefore has **two** entries, the drawer `hello/` and the file `hello.info` beside it. That file is the icon of the drawer itself. An icon always lies next to the object it stands for, so the icon of a drawer cannot be inside it.

What belongs in the archive:

| File | Purpose |
|---|---|
| the program and its `.info` | |
| the drawer's own `.info`, one level up | without it Workbench does not show the drawer after unpacking |
| `README`, license | requirements: system version, newlib version, libraries to install |
| `Catalogs/<language>/<name>.catalog` | translations; the program finds them in `PROGDIR:Catalogs`. How to make them: [Making a Catalog](../11_libraries/making_catalogs.md) |
| libraries that are not part of the system | with their own version string; never replace a newer one |

The requirements line of the `README` states what you tested, in the words a user can compare with the system: the release name, and the one library version that the startup code enforces. For the project of this guide:

```text
Requires: AmigaOS 4.1 Final Edition Update 1 or later, with newlib.library
          53.36 or later. Nothing else to install.
Tested on: AmigaOne X5000, FE Update 1 and FE Update 2.
```

Which release to name is the subject of the next step.

## Step 2: Before You Release

### Which Release to Promise

Name the oldest release on which you tested, not the oldest on which the program might run. These are the versions that a release implies for the libraries an application usually touches:[^minimum]

| Release | newlib | exec | dos | intuition | window.class | layout.gadget |
|---|---|---|---|---|---|---|
| Final Edition, discs of 2014 | 53.30 | 53.70 | 53.157 | 54.10 | 54.1 | 54.2 |
| FE Update 1 from the archive | 53.30 | 53.89 | 53.158 | 54.26 | 54.7 | 54.2 |
| FE Update 1, X5000 disc | **53.36** | 53.89 | 53.158 | 54.26 | 54.7 | 54.2 |
| FE Update 2 with hotfix | 53.62 | 54.30 | 54.112 | 54.28 | 54.14 | 54.8 |
| FE Update 3 | 53.87 | 54.57 | 54.136 | 54.33 | 54.16 | 54.10 |

Three things follow for the project of this guide:

- The limit `MAX_NEWLIB := 53 36` of the makefile fits an X5000 as delivered. A Sam460ex, Pegasos II or Classic Amiga that was brought to FE Update 1 by the archive has newlib 53.30. To include them, set the limit to `53 30`.
- Menus made with `menuclass` need intuition V54, which every Final Edition has. Older releases, 4.1 Update 6 and before, need the old menus: [Menus, Requesters and Icons](../08_gui/menus_requesters_icons.md).
- A function with a mark such as V54.x in the autodoc needs a test of the revision at run time, whatever the README promises: [AmigaOS Versions](../00_overview/os_versions.md#asking-at-run-time). Attributes of the ReAction classes by version are in the [Class Catalog](../08_gui/reaction_class_catalog.md), all 50 main modules in the [Release Matrix](../16_updates/release_matrix.md).

How many users run which release is not known; no figures are published. Many X5000 systems also carry [Enhancer Software](../16_updates/enhancer_software.md), a third-party package with newer classes and drivers. A program that was only tested there may depend on it without your knowing.

### Checklist

Run through this list with the finished archive, not with the files of the build directory:

| Test | What it catches |
|---|---|
| Unpack the archive into an empty drawer on the test system; look at it in Workbench | missing drawer icon, files scattered at the top, lost protection bits |
| Start from the Shell, with and without arguments | argument handling, return code |
| Start by double click | use of `argv[0]`, output that opens a console window nobody asked for, stack size of the icon |
| Start with the stack defaults: enter `Stack 32768` in the Shell first, and use an icon without a stack size | a stack request that only your preferences satisfied |
| Remove or rename the `Catalogs` drawer | a program that needs its catalog instead of falling back to the built-in strings |
| Start a second copy while the first runs | two programs on one message port or one settings file; see [application.library](../08_gui/application_library.md) for a single instance |
| Let allocations fail: a memory-hungry program beside it, or a test hook in your own allocation wrapper | unchecked `NULL` results; nothing frees your memory for you |
| End it every way: close gadget, menu, Ctrl-C | libraries and memory left behind |
| The oldest release you name in the `README` | young newlib functions ([Building Projects](building_projects.md#step-4-check-the-required-newlib-version)), young system functions |
| A system without Enhancer Software | dependence on third-party classes or drivers |
| `Version` on the program in the archive | missing or wrong `$VER:` |

A developer without an Amiga cannot do the last three on hardware. Which systems can be set up in an emulator, with which edition of AmigaOS, is described in [A System to Test On](test_system.md); what an emulator cannot show, such as cache line size and a missing FPU, in [Hardware Platforms](../00_overview/hardware_platforms.md).

## Step 3: Publish

### OS4Depot

[OS4Depot](https://os4depot.net/) is the usual download site for AmigaOS 4 software. Its [submission page](https://os4depot.net/index.php?function=presubmit) offers three ways: a new file, a replacement for an existing file, and FTP, and warns that an upload by the wrong way is rejected. An upload needs a description file in addition to the archive. Its fields are shown by the upload form, which we did not go through, so the format is not described here.

### Installer

For one program, a drawer that the user can drag is enough, and that is what users expect. A package that must put files into several places has two tools on the system disk. The **Installation Utility** runs install scripts written in Python, with a module `installer` that builds the pages; the AmigaOS updates use it. It is documented in the [AmigaOS wiki](https://wiki.amigaos.net/wiki/Installation_Utility). `Utilities/Installer` is the older tool with its own script language, inherited from AmigaOS 3.x. The SDK does not describe that language; we found only an example script (`Examples/AHI`). Neither tool was tried here.

---

## Best Practices

1. Put one drawer and its icon at the top of the archive.
2. Name in the `README` the oldest release on which you tested, and the newlib version.
3. Test the unpacked archive, not the build directory.
4. Test both starts, from the Shell and by double click, with default stack settings.
5. Never replace a newer library on the user's system by the one in your archive.
6. Keep the `.debug` file of every published version.

## Pitfalls

### 1. "It Unpacked Fine Here": No Drawer Icon

```text
# Wrong: the drawer exists after unpacking, and Workbench does not show it.
hello/hello
hello/hello.info
# Right: the icon of the drawer lies beside the drawer.
hello/hello
hello/hello.info
hello.info
```

### 2. "Runs on Final Edition", Tested on One X5000

The X5000 disc of FE Update 1 has newlib 53.36, the other machines have 53.30 at the same release name. A program that needs 53.36 is refused there by the startup code. Promise a newlib version, and let the makefile enforce it.

### 3. Tested Only From the Shell

A Shell gives the program its own stack default, an `argv` and a console. Started by double click, the same program gets the stack size of its icon, a message in place of `argv`, and a console window of the C library as soon as it prints: [Started from Workbench](../08_gui/workbench_startup.md). Both starts belong to the checklist.

## Troubleshooting

| Symptom | Cause | Cure |
|---|---|---|
| The drawer does not appear in Workbench after unpacking | its icon is missing at the top of the archive | pack `hello.info` beside `hello/` |
| "requires newlib.library 53.xx" at the user | the release you named has an older newlib on that machine | table in Step 2; lower `MAX_NEWLIB` |
| The program crashes only when started from Workbench | stack: the Shell gave more | [How Much Stack?](building_projects.md#how-much-stack) |
| Texts appear in English although a catalog is shipped | the catalog is not in `Catalogs/<language>/` below the program | [Making a Catalog](../11_libraries/making_catalogs.md#step-6-place-and-test-the-catalog) |
| A window gadget looks or behaves differently at the user | ReAction classes of another version, or of Enhancer Software | test without the package; [Class Catalog](../08_gui/reaction_class_catalog.md) |

## Compared with Other Systems

| Task | AmigaOS 4 | Linux | Windows | macOS |
|---|---|---|---|---|
| Unit of delivery | `.lha` with one drawer | package | installer, store package | disk image with a bundle |
| Requirements | text in the `README`; newlib version checked by the startup code | dependencies in the package | launch conditions of the installer | minimum system in `Info.plist` |
| Central site | OS4Depot | distribution repository | Microsoft Store | App Store |
| Removal | the user deletes the drawer | package manager | uninstaller | the user deletes the bundle |

The sources for the other systems are those of [Building Projects](building_projects.md#compared-with-other-systems). Delivery as an LhA archive with icons is the custom of AmigaOS 3.x, unchanged.

---

## References

- Tests: `lha` of the container `walkero/amigagccondocker:os4-gcc11`, `LhA` 2.15 in the guest
- [OS4Depot](https://os4depot.net/), [submission](https://os4depot.net/index.php?function=presubmit)
- [AmigaOS wiki: Installation Utility](https://wiki.amigaos.net/wiki/Installation_Utility)
- [Release Matrix](../16_updates/release_matrix.md)

## See Also

- [Building Projects](building_projects.md)
- [A System to Test On](test_system.md)
- [Started from Workbench](../08_gui/workbench_startup.md)
- [Menus, Requesters and Icons](../08_gui/menus_requesters_icons.md)
- [AmigaOS Versions](../00_overview/os_versions.md)
- [Enhancer Software](../16_updates/enhancer_software.md)

[^lha]: Tried on the emulated X5000.
[^distlist]: The `dist` rule was run in the container with placeholder files; the names are those printed by `lha l`.
[^minimum]: Rows of the [Release Matrix](../16_updates/release_matrix.md#modules-by-release); a field that the matrix leaves unchanged is filled with the version of the release before. newlib 53.36 on the X5000 disc against 53.30 in the archive: [Final Edition and FE Update 1](../16_updates/final_edition_and_update1.md#newer-on-the-x5000-disc-not-in-the-archive).
