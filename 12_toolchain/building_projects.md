[← Home](../README.md) · [Toolchain](README.md)

# Building Projects — Makefile, Version String, Stack, Icon, Archive

<!-- type: guide -->

> **Applies to**: SDK 54.25, GCC 11.5.0 in the Docker image, GNU make or CMake; checked on AmigaOS 4.1 FE (dos 53.158, icon.library 53.16), emulated X5000

## Overview

This guide turns a program that compiles into one that other people can install. The result is a small project with a makefile that builds the program, checks it, and packs it into an archive, together with everything that users of AmigaOS expect: a version string, a stack request, an icon.

AmigaOS has no manifest file and no package manager in which a developer declares such things. The declarations are small conventions: two strings inside the program, a second file with the ending `.info` for the icon, and an LhA archive with a certain directory layout.

Each convention has another reader, and none of them is the compiler:

```mermaid
flowchart LR
    subgraph F["What you ship"]
        P["hello<br/>the program"]
        I["hello.info<br/>the icon"]
        A["hello-1.2.lha<br/>one directory at the top"]
    end
    P -->|"$VER: string"| V["Version command,<br/>installers"]
    P -->|"$STACK: string"| D["DOS, when the<br/>program is started"]
    P -->|"section .__newlib_version"| S["startup code: is the installed<br/>newlib.library new enough?"]
    I -->|"image, tool types,<br/>stack size"| W["Workbench"]
    A -->|"unpacked by the user"| L["LhA on the Amiga"]
```

Leave them out, and no compiler message tells you. The `Version` command finds nothing in the program. Started from Workbench it has no icon, and `main()` receives `argc` 0. It needs a newer `newlib.library` than the user has, and says so only after the download. The project below has a check that stops a release that would not start on 4.1 FE.

You should be able to compile a single file, see [Cross Compiling](cross_compiling.md), and know the basics of makefiles.

### Which Build System?

| Situation | Use |
|---|---|
| A new program of a few files | the makefile of this guide |
| A project that must also build on the Amiga | the same makefile with `gmake`, see [Native Make](#native-make) |
| A program for several systems that uses CMake already | the [toolchain file](#cmake) |
| Ported Unix software | its own `configure`, see [Porting Software With configure](#porting-software-with-configure) |
| Version numbers shared with old Amiga sources | [BumpRev](#bumprev), or its macro names |

---

## Prerequisites

- The compiler container and the alias `os4` from [Cross Compiling](cross_compiling.md)
- For the icon: an AmigaOS 4 system or a guest

## Step 1: Layout

```text
hello/
  Makefile
  README
  src/main.c
  tools/newlib_version.py
  build/            generated, never under version control
```

## Step 2: The Program

```c
#include <proto/dos.h>
#include <proto/exec.h>
#include <proto/intuition.h>
#include <stdio.h>

/* Normally set by the makefile */
#ifndef VERSION
#define VERSION  1
#define REVISION 2
#define DATE     "22.12.2026"
#endif

#define STR2(x) #x
#define STR(x)  STR2(x)

/* Read by the command Version and by installers */
static const char verstag[] __attribute__((used)) =
    "$VER: hello " STR(VERSION) "." STR(REVISION) " (" DATE ")";

/* Read when the program is started: minimum stack in bytes */
static const char stack[] __attribute__((used)) = "$STACK: 100000";

int main(int argc, char **argv)
{
    struct Task *me = IExec->FindTask(NULL);
    uint32 size = (uint32)me->tc_SPUpper - (uint32)me->tc_SPLower;

    if (argc == 0) {            /* started from Workbench: argv is a WBStartup */
        IIntuition->DisplayBeep(NULL);
        return RETURN_OK;
    }
    printf("%s, %d argument(s), stack %lu bytes\n", argv[0], argc - 1, size);
    return RETURN_OK;
}
```

The **version string** has a fixed form: `$VER:`, a space, the name, a space, `version.revision`, a space, the date as `(day.month.year)`. Then the `Version` command finds it:

```text
> version file RAM:hello
hello 1.2
> version file RAM:hello full
hello 1.2 (23/12/2026)
```

Version and revision are two whole numbers, not a decimal fraction: 1.10 is newer than 1.9.

No code refers to the string, and that is why it carries **`__attribute__((used))`**. GCC drops unused `static` data when it optimizes. Built with `-O1` and without the attribute, the program no longer contained `$VER:`.

The number after **`$STACK:`** is a minimum in bytes. It is one of several requests, of which the largest wins. On one system this program got 8,388,600 bytes, because the preferences there ask for more than the cookie; on another it got 102,392. So test the stack need with the smallest configuration, not with your own.[^program] DOS remembers the cookie of a file, and a rebuilt program with the same name can run with the old value for a while: [ELF Executables](../04_executables/elf_executables.md#5-the-cookie-of-the-previous-program).

## Step 3: The Makefile

```make
NAME     := hello
VERSION  := 1
REVISION := 2
DATE     := $(shell date +%-d.%-m.%Y)

CROSS    ?= ppc-amigaos-
CC       := $(CROSS)gcc
STRIP    := $(CROSS)strip
OBJDUMP  := $(CROSS)objdump

CRT      := newlib
CPPFLAGS := -DVERSION=$(VERSION) -DREVISION=$(REVISION) -DDATE='"$(DATE)"'
CFLAGS   := -mcrt=$(CRT) -O2 -gdwarf-2 -Wall -Wextra -MMD -MP
LDFLAGS  := -mcrt=$(CRT)
LDLIBS   := -lauto

SRC      := $(wildcard src/*.c)
OBJ      := $(SRC:src/%.c=build/%.o)
DIST     := $(NAME)-$(VERSION).$(REVISION)

all: build/$(NAME)

build/$(NAME): build/$(NAME).debug
	$(STRIP) -o $@ $<

build/$(NAME).debug: $(OBJ)
	$(CC) $(LDFLAGS) -o $@ $^ $(LDLIBS)

build/%.o: src/%.c Makefile | build
	$(CC) $(CPPFLAGS) $(CFLAGS) -c -o $@ $<

build:
	mkdir -p $@

# Highest newlib.library version that the program demands, e.g. 53.36
MAX_NEWLIB := 53 36
check: build/$(NAME)
	@$(OBJDUMP) -s -j .__newlib_version $< | tools/newlib_version.py $(MAX_NEWLIB)

dist: all check
	rm -rf build/dist && mkdir -p build/dist/$(NAME)
	cp build/$(NAME) README build/dist/$(NAME)/
	cd build/dist && lha c ../$(DIST).lha $(NAME)

clean:
	rm -rf build

.PHONY: all check dist clean
-include $(OBJ:.o=.d)
```

Build in the container:

```sh
os4 make            # program, with a .debug file beside it
os4 make dist       # check and archive
```

The targets form one chain of files. The dotted arrows are the parts that are easy to forget: the makefile as a prerequisite, and the file with symbols that stays with you:

```mermaid
flowchart TD
    SRC["src/*.c"] -->|"gcc -c with -mcrt=newlib,<br/>-DVERSION, -DREVISION<br/>and -DDATE"| OBJ["build/*.o and<br/>build/*.d (dependencies)"]
    MK["Makefile"] -.->|"prerequisite: a new number<br/>rebuilds the objects"| OBJ
    OBJ -->|"gcc links, -mcrt=newlib"| DBG["build/hello.debug<br/>with symbols"]
    RT["chosen by -mcrt:<br/>startup code and<br/>libc.a of newlib"] --> DBG
    AUTO["-lauto: constructors<br/>that open libraries<br/>before main()"] --> DBG
    DBG -->|"strip"| EXE["build/hello<br/>same addresses,<br/>no symbols"]
    DBG -.->|"keep for every release"| KEEP["your store of .debug files"]
    EXE -->|"make check: objdump and<br/>tools/newlib_version.py"| CHK{"needs a newlib.library<br/>above MAX_NEWLIB?"}
    CHK -->|"yes"| STOP["make dist stops"]
    CHK -->|"no"| LHA["build/hello-1.2.lha<br/>with hello/hello and<br/>hello/README"]
```

`make all` ends at `build/hello`; only `make dist` runs the check and packs the archive. What the startup code and the stubs of `libc.a` do is described in [C Runtimes](c_runtimes.md#start-up).

Reasons for the less obvious lines:

| Line | Reason |
|---|---|
| `CROSS ?= ppc-amigaos-` | `make CROSS=` uses the native compiler. `CC` itself is preset in the container, therefore `:=` and not `?=` |
| `-mcrt=$(CRT)` twice | headers and link libraries must belong to the same runtime: [C Runtimes](c_runtimes.md#pitfalls) |
| `.debug` first, `strip` second | the user gets the small file, you keep the one with symbols. Both have the same addresses, so a crash report can be decoded: [Crash Logs](../13_diagnostics/crash_logs.md) |
| `-MMD -MP` and `-include` | a changed header rebuilds the files that use it |
| `Makefile` as prerequisite of the objects | a new version number rebuilds the string |
| `$(LDLIBS)` at the end | static libraries come after the objects that need them |

**Keep the `.debug` file of every release.** Without it the addresses in a user's crash report cannot be decoded. It is the counterpart of the archive, not a build product to delete.

`DATE` makes each day's build different. For identical builds from identical sources, take the date of the last commit instead of `date`.

### Native Make

The SDK has two builds of GNU make 3.81: `make` runs commands in the AmigaDOS shell, `gmake` in a Unix-like shell (abc-shell). The makefile above uses `mkdir -p`, `cp` and `rm -rf`, so it needs `gmake`. We have not tried it on the Amiga.[^make]

## Step 4: Check the Required newlib Version

`tools/newlib_version.py` reads the list described in [C Runtimes](c_runtimes.md#a-version-for-every-function):

```python
#!/usr/bin/env python3
"""Read 'objdump -s -j .__newlib_version' from stdin, fail above MAJOR MINOR."""
import re
import sys

limit = tuple(map(int, sys.argv[1:3]))
words = [int(w, 16) for line in sys.stdin
         for w in re.findall(r'\b[0-9a-f]{8}\b', line[:44])]
need = max((w >> 16, w & 0xffff) for w in words)
print('needs newlib.library %d.%d' % need)
sys.exit(need > limit)
```

```text
needs newlib.library 52.20
```

If somebody adds a call to `clock_gettime()`, `make dist` stops, because 53.44 is above 53.36. Without this check the user finds out.

A similar check is worth having for the instruction set. The command in [Cross Compiling](cross_compiling.md#which-processor) counts 64-bit instructions; every number but 0 should stop the release.

## Step 5: The Icon

Without an icon, Workbench shows the program only if the user selects "show all files". The icon is a file with the program's name plus `.info`. It holds the image, the type, the stack size for a start from Workbench, and the **tool types**, strings that serve as options.

The file is normally drawn once, with an icon editor on the Amiga, and then kept in the repository as a binary file. If you have no image yet, this program creates one from the default image:

```c
#include <stdio.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <proto/icon.h>
#include <workbench/icon.h>
#include <workbench/workbench.h>

int main(int argc, char **argv)
{
    static STRPTR tooltypes[] = { "(CX_PRIORITY=0)", "PUBSCREEN=Workbench", NULL };
    struct DiskObject *icon;
    int32 error = 0;

    if (argc != 2) {
        printf("usage: mkicon PROGRAM\n");
        return RETURN_FAIL;
    }
    /* The default image for tools; no icon file is read. */
    icon = IIcon->GetIconTags(NULL, ICONGETA_GetDefaultType, WBTOOL,
                              ICONA_ErrorCode, &error, TAG_DONE);
    if (icon == NULL) {
        printf("no default icon, error %ld\n", error);
        return RETURN_ERROR;
    }
    STRPTR *old_types = icon->do_ToolTypes;
    icon->do_ToolTypes = tooltypes;
    icon->do_StackSize = 100000;
    icon->do_CurrentX = icon->do_CurrentY = NO_ICON_POSITION;

    BOOL ok = IIcon->PutIconTags(argv[1], icon, ICONA_ErrorCode, &error, TAG_DONE);
    icon->do_ToolTypes = old_types;     /* the library frees its own list */
    IIcon->FreeDiskObject(icon);
    if (!ok) {
        printf("cannot write icon, error %ld\n", error);
        return RETURN_ERROR;
    }
    printf("%s.info written\n", argv[1]);
    return RETURN_OK;
}
```

Link it with `-lauto`. Read back with `GetDiskObject()`, the result is:[^icon]

```text
RAM:hello.info written
type 3 stack 100000 x -2147483648
tt (CX_PRIORITY=0)
tt PUBSCREEN=Workbench
```

`-2147483648` is `NO_ICON_POSITION`: Workbench chooses the place. A developer's icon with fixed coordinates lands on top of others on the user's disk. A tool type in parentheses is switched off by convention, and shows the user that the option exists. `ICONA_ErrorCode` is a pointer to a 32-bit variable and gets a DOS error code.

Your program reads the tool types of its own icon with `GetDiskObject()` and `FindToolType()`, using `WBStartup->sm_ArgList[0]`. Icon formats and scaling are described in [Menus, Requesters and Icons](../08_gui/menus_requesters_icons.md).

## Step 6: The Archive

Software for AmigaOS is distributed as an `.lha` archive with **one** directory at the top, so that unpacking does not scatter files over the user's directory. The archive may be made on another system. LhA 2.15 on the Amiga unpacks what the container's `lha` packed, keeps the time stamps and sets the `rwed` bits:[^lha]

```text
> lha -q x RAM:h.lha RAM:u/
> list RAM:u all
Directory "RAM:u/hello" on Wednesday 23-Dec-26
hello                         68232 ----rwed Today     06:48:56
README                           10 ----rwed Today     06:48:56
```

In this test the target directory existed and was written with a `/` at the end.

What belongs in it:

| File | Purpose |
|---|---|
| the program and its `.info` | |
| the directory's own `.info`, one level up | without it Workbench does not show the drawer after unpacking |
| `README`, license | requirements: system version, newlib version, libraries to install |
| `Catalogs/<language>/<name>.catalog` | translations, made with `CatComp` or `flexcat` |
| libraries that are not part of the system | with their own version string; never replace a newer one |

The archives of [OS4Depot](https://os4depot.net/) need an additional description file. We did not check its format.

A package with several components can use `Utilities/Installer`, which the system disk carries. Its script language is not described in the SDK, where we found only an example script (`Examples/AHI`). For one program, a directory that the user can drag is enough.

---

## CMake

The generic toolchain mechanism of CMake works without a special module. Save as `os4.cmake`:

```cmake
set(CMAKE_SYSTEM_NAME Generic)
set(CMAKE_SYSTEM_PROCESSOR powerpc)
set(CMAKE_C_COMPILER ppc-amigaos-gcc)
set(CMAKE_CXX_COMPILER ppc-amigaos-g++)
set(CMAKE_C_FLAGS_INIT "-mcrt=newlib")
set(CMAKE_CXX_FLAGS_INIT "-mcrt=newlib")
set(CMAKE_EXE_LINKER_FLAGS_INIT "-mcrt=newlib -athread=native")
set(CMAKE_FIND_ROOT_PATH $ENV{SDK_PATH}/newlib
    $ENV{SDK_PATH}/local/newlib $ENV{SDK_PATH}/local/common)
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
```

```sh
os4 cmake -B build -DCMAKE_TOOLCHAIN_FILE=os4.cmake -DCMAKE_BUILD_TYPE=Release
os4 cmake --build build
```

In a project with one C and one C++ file, compiler detection and linking worked, and `find_package(ZLIB)` found `local/newlib/lib/libz.a`, version 1.3.2. The root paths are what keeps CMake from finding the Linux libraries of the container. `Generic` means "no operating system", so a project that tests for `UNIX` or `AMIGA` needs help: set the variable `AMIGA` in the toolchain file if its scripts use it.

---

## BumpRev

The SDK's own tool for version numbers is `BumpRev`. `bumprev 1 hello` increments the revision in `hello_rev.rev` and writes `hello_rev.h`, with the same data for assembly language in `hello_rev.i` and `hello_rev.s`. The C header defines these macros:[^bumprev]

| Macro | Content |
|---|---|
| `VERSION`, `REVISION` | numbers |
| `DATE` | date as a string |
| `VERS` | name and version as a string |
| `VSTRING` | the string for a library's `lib_IdString` |
| `VERSTAG` | the string with `$VER:` |

It is an Amiga program and not in the container. The makefile variables above replace it. Many SDK examples use these macro names, so keep them if you share code.

---

## Porting Software With configure

`CC` and the other variables are preset in the container, but `configure` also needs to know that it is cross compiling. Without `--host` it stops with `cannot run C compiled programs. If you meant to cross compile, use '--host'`. With it, a small script made by autoconf ran to the end:

```sh
os4 sh -c './configure --host=ppc-amigaos --prefix=/work/out && make'
```

**A function that `configure` finds can be missing at run time.** The test for `strtoimax()` answers `yes`, because the stub links; the program then demands newlib.library 53.73. Set `ac_cv_func_strtoimax=no` or check the result as in Step 4. Tests that must run a program are skipped, and the script guesses, so give it known answers as `ac_cv_...` variables.

Other things to look at: old `config.sub` files may not know the system name. File names in Unix form need `-lunix`, or a change in the program. And `configure` finds no `fork()` in newlib, for which there is no replacement of equal meaning.

---

## Best Practices

1. Set version, revision and date in one place, the makefile.
2. Mark `$VER:` and `$STACK:` strings with `__attribute__((used))`.
3. Archive the `.debug` file with each release.
4. Let the release target fail if the program needs a newer newlib than you promise.
5. Save icons without a position.
6. Put one directory at the top of the archive, and name the requirements in the `README`.
7. Unpack and start the finished archive on a clean system before you publish it.

---

## Pitfalls

### 1. "The String Is in the Source, so It Is in the Program"

```c fragment
/* Wrong: nobody refers to it, so the optimizer removes it. */
static const char verstag[] = "$VER: hello 1.2 (22.12.2026)";
/* Right. */
static const char verstag[] __attribute__((used)) = "$VER: hello 1.2 (22.12.2026)";
```

### 2. "argv[0] Is Always There": Start from Workbench

```c fragment
/* Wrong: from Workbench argc is 0, and argv points to a WBStartup. */
printf("%s started\n", argv[0]);
/* Right. */
if (argc != 0)
    printf("%s started\n", argv[0]);
```

### 3. "My Stack Is Large Enough": Tested with Your Own Preferences

The stack that your system gives can hide a request that is too small, because the largest of several requests wins. Print `tc_SPUpper - tc_SPLower` as in Step 2, and test on a system with default preferences, from the Shell and from Workbench.

### 4. "1.10 Is Older Than 1.9": Version as a Decimal Number

```c fragment
/* Wrong. */
if (atof("1.10") > atof("1.9"))
/* Right: compare version first, then revision, as whole numbers. */
if (version > 1 || (version == 1 && revision > 9))
```

---

## Troubleshooting

| Symptom | Cause | Cure |
|---|---|---|
| `Version` finds no version | string removed by the optimizer, or no `$VER:` with the exact spelling | `__attribute__((used))`; check with `strings program \| grep VER` |
| Program starts from the shell, not from Workbench | no icon, or the code uses `argv[0]` although `argc` is 0 | test `argc` first |
| Workbench asks for a stack or the program crashes only there | stack size of the icon is smaller than the need | `do_StackSize` and `$STACK:` |
| Old version string after a new build | object file not rebuilt | objects depend on the makefile, as above |
| `make` on the Amiga: unknown command `mkdir -p` | AmigaDOS shell | `gmake` |
| "requires newlib.library 53.xx" at the user | young C function | Step 4 |
| Crash report cannot be decoded | `.debug` file of that release is missing | archive it with each release |
| A library is found by `configure` but does not link | path of the container's Linux was used | `PKG_CONFIG_LIBDIR`, see [Cross Compiling](cross_compiling.md#libraries) |

## Compared with Other Systems

| Task | AmigaOS 4 | Linux | Windows | macOS |
|---|---|---|---|---|
| Version of a program | `$VER:` string in the file | package database | version resource | `Info.plist` |
| Icon and start options | `NAME.info` | `.desktop` file | resource, shortcut | bundle |
| Stack size | `$STACK:` cookie, icon | `ulimit`, grows by itself | header of the file | header of the file |
| Requirements | checked by the startup code or by you; written in the `README` | package dependencies | installer | `Info.plist` |
| Distribution | `.lha` with one drawer | package, repository | installer, store | disk image, store |

Version strings, icons and LhA archives come from AmigaOS 3.x and look the same there.[^others] The newlib check is new, because the C library was normally linked into the program before.

---

## References

- SDK 54.25: `Documentation/Tools/BumpRev`, `Documentation/Tools/Make`, `Documentation/AutoDocs/icon.doc`, `workbench/workbench.h`, `Examples/`
- Tests: build in the container `walkero/amigagccondocker:os4-gcc11`, checks with `Version`, `LhA` 2.15 and icon.library 53.16 in the guest
- [OS4Depot](https://os4depot.net/)

## See Also

- [Cross Compiling](cross_compiling.md)
- [C Runtimes](c_runtimes.md)
- [Debugging Programs](debugging_programs.md)
- [ELF Executables](../04_executables/elf_executables.md): `$STACK:` in detail
- [Menus, Requesters and Icons](../08_gui/menus_requesters_icons.md)
- [Shell and Scripts](../05_dos/shell_and_scripts.md)

[^program]: Built in the container and run on the emulated X5000; the second system had other preferences. The missing string was looked for in the finished file.
[^make]: `Documentation/Tools/Make/README.AmigaOS` in the SDK.
[^icon]: Created and read on the emulated X5000 with icon.library 53.16.
[^lha]: Tried on the emulated X5000.
[^bumprev]: `Documentation/Tools/BumpRev/BumpRev.doc` in the SDK.
[^others]: Linux: Debian Policy on [versions](https://www.debian.org/doc/debian-policy/ch-controlfields.html) and [dependencies](https://www.debian.org/doc/debian-policy/ch-relationships.html), [desktop entries](https://specifications.freedesktop.org/desktop-entry-spec/latest-single/), [getrlimit(2)](https://man7.org/linux/man-pages/man2/getrlimit.2.html). Windows: [version](https://learn.microsoft.com/en-us/windows/win32/menurc/versioninfo-resource) and [icon resource](https://learn.microsoft.com/en-us/windows/win32/menurc/icon-resource), [shortcuts](https://learn.microsoft.com/en-us/windows/win32/shell/links), [stack size](https://learn.microsoft.com/en-us/windows/win32/procthread/thread-stack-size), [launch conditions](https://learn.microsoft.com/en-us/windows/win32/msi/launchcondition-table), [Microsoft Store](https://learn.microsoft.com/en-us/windows/apps/publish/). macOS: `Info.plist` keys for [version and icon](https://developer.apple.com/library/archive/documentation/General/Reference/InfoPlistKeyReference/Articles/CoreFoundationKeys.html) and [minimum system](https://developer.apple.com/library/archive/documentation/General/Reference/InfoPlistKeyReference/Articles/LaunchServicesKeys.html), [bundles](https://developer.apple.com/library/archive/documentation/CoreFoundation/Conceptual/CFBundles/BundleTypes/BundleTypes.html), [`ld`](https://keith.github.io/xcode-man-pages/ld.1.html) for the stack, [distribution](https://developer.apple.com/documentation/xcode/packaging-mac-software-for-distribution). AmigaOS 3.x: a package such as the [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2) is an LhA archive.
