[← Home](../README.md) · [Toolchain](README.md)

# Building Projects — Makefile, Version String, Stack, Icon, AltiVec File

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
- For the icon, and for the test of the archive: a running AmigaOS 4, on a machine or in an emulator. [A System to Test On](test_system.md) says which systems a developer can get and how a file reaches them

## Step 1: Layout

```text
hello/
  Makefile
  README
  src/main.c
  icons/hello.info      icon of the program, a binary file made once (Step 5)
  icons/drawer.info     icon of the drawer that the archive unpacks to
  catalogs/             optional: <language>/hello.catalog, built from the translations
  tools/newlib_version.py
  build/                generated, never under version control
```

A **drawer** is what Workbench calls a directory. The two `.info` files are kept in the repository like any other binary asset; nothing in the build creates them.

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
        IIntuition->DisplayBeep(NULL);      /* placeholder, see below */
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

**`argc` is 0 when the user started the program by a double click.** Then there is no argument string and no Shell window, and `argv` points to a message from Workbench with the icons that the user selected. This guide only keeps the two cases apart, and the beep stands for the real work. What the message contains, where output goes, and a program that reads its tool types in one case and its Shell arguments in the other, is the subject of [Started from Workbench](../08_gui/workbench_startup.md).

The number after **`$STACK:`** is a minimum in bytes. It is one of several requests, of which the largest wins. On one system this program got 8,388,600 bytes, because the preferences there ask for more than the cookie; on another it got 102,392. So test the stack need with the smallest configuration, not with your own.[^program] DOS remembers the cookie of a file, and a rebuilt program with the same name can run with the old value for a while: [ELF Executables](../04_executables/elf_executables.md#5-the-cookie-of-the-previous-program).

### How Much Stack?

The stack of a program has a fixed size from start to end; it does not grow. The size is the largest of these requests:[^stacksize]

| Request | Value when nobody changed it | Who sets it |
|---|---|---|
| minimum of the DOS preferences | 32,768 bytes (`MinProcStack_Default`) | the user, in the DOS preferences |
| default of the Shell | not read here; the command `Stack` without arguments prints it | the user, with `Stack 200000` |
| default of Workbench for an icon without a stack size | 4,096 bytes by the autodoc, so the DOS minimum decides | the user, in the Workbench preferences |
| stack size in the icon, `do_StackSize` | 0 in a default icon | you, or the user in the icon's information window |
| `$STACK:` cookie in the program | none | you |

So a program without a cookie may run with 32 KiB on one system and with 8 MB on the next. For a program that uses the C library, [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md#stacks) suggests 64 KiB or more. A measured figure for a ReAction program is not available here.

**One number is enough: the cookie.** The autodocs of `RunCommand()` and `CreateNewProc()` both count the cookie among the requests, and the larger value wins. A stack size in the icon that is not larger than the cookie therefore adds nothing; one that is smaller does no harm. Keep the icon value equal to the cookie or leave it at 0. That Workbench honors a cookie larger than the icon value follows from the autodoc; it was not tried here.

The line in Step 2 prints what the program *got*. To learn what it *uses*, fill the free part of the stack with a pattern at the start and look at the end how much of the pattern is gone:

```c
#include <dos/dos.h>
#include <proto/exec.h>
#include <stdio.h>
#include <string.h>

#define FILL 0xA5A5A5A5UL

static const char stack[] __attribute__((used)) = "$STACK: 100000";

/* Fill the unused part of the stack, from its lower bound to a safe
   distance below the caller's frame. Call it first in main(). */
static void stack_mark(void)
{
    struct Task *me = IExec->FindTask(NULL);
    uint32 *low = (uint32 *)me->tc_SPLower;
    uint32 *high = (uint32 *)((uint32)__builtin_frame_address(0) - 1024);

    while (low < high)
        *low++ = FILL;
}

/* Bytes between the upper bound and the lowest word that was overwritten. */
static uint32 stack_used(void)
{
    struct Task *me = IExec->FindTask(NULL);
    uint32 *low = (uint32 *)me->tc_SPLower;

    while (low < (uint32 *)me->tc_SPUpper && *low == FILL)
        low++;
    return (uint32)me->tc_SPUpper - (uint32)low;
}

static int work(int depth)              /* stands for the real program */
{
    char buffer[2000];

    memset(buffer, depth, sizeof(buffer));
    return depth == 0 ? buffer[0] : work(depth - 1) + buffer[1];
}

int main(void)
{
    struct Task *me = IExec->FindTask(NULL);

    stack_mark();
    printf("result %d\n", work(10));
    printf("stack: %lu bytes given, %lu used\n",
           (unsigned long)((uint32)me->tc_SPUpper - (uint32)me->tc_SPLower),
           (unsigned long)stack_used());
    return RETURN_OK;
}
```

This example compiles; it was not run. Two limits of the method: it sees only the process that calls it, so a worker process needs its own pair of calls, and a function that reserves a large array without writing to it leaves the pattern intact. Exercise every part of the program, take the largest figure, and request about twice as much.

An overflow of a process stack does not corrupt memory silently. Below the stack lie four inaccessible pages, and the crash report shows a data access just below the stack of the task; the debug kernel adds "Task hit stack guard page". [Crash Logs](../13_diagnostics/crash_logs.md#step-2-what-happened) has the table of fault addresses, [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md#stacks) the picture, and the case that slips through: a large array that jumps over the 16 KiB.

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
	cp icons/$(NAME).info build/dist/$(NAME)/
	cp icons/drawer.info build/dist/$(NAME).info
	if [ -d catalogs ]; then cp -R catalogs build/dist/$(NAME)/Catalogs; fi
	cd build/dist && lha c ../$(DIST).lha $(NAME) $(NAME).info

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
    CHK -->|"no"| LHA["build/hello-1.2.lha with the drawer<br/>hello/ and its icon hello.info"]
    ICO["icons/*.info and<br/>catalogs/, kept in<br/>the repository"] -->|"make dist copies them"| LHA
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

### Catalogs in the Makefile

A program with translations has two more kinds of generated file: the header with the string numbers, which the sources include, and one catalog per language. Both belong into the makefile, and `all` must depend on the catalogs, or `make dist` packs stale ones. With the description file `locale/hello.cd`, the header template `locale/strings_h.sd` and one translation `locale/<language>.ct` per language, add these lines in front of `.PHONY`:[^catrules]

```make
FLEXCAT   := flexcat
LANGUAGES := german
CATALOGS  := $(LANGUAGES:%=catalogs/%/$(NAME).catalog)

all: $(CATALOGS)
$(OBJ): src/$(NAME)_strings.h

src/$(NAME)_strings.h: locale/$(NAME).cd locale/strings_h.sd
	$(FLEXCAT) locale/$(NAME).cd $@=locale/strings_h.sd

catalogs/%/$(NAME).catalog: locale/%.ct locale/$(NAME).cd
	mkdir -p $(dir $@)
	$(FLEXCAT) locale/$(NAME).cd $< CATALOG $@
```

What the three kinds of file contain, and each `flexcat` command on its own, is in [Making a Catalog](../11_libraries/making_catalogs.md#step-5-the-makefile-rule).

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

Without an icon, Workbench shows the program only if the user selects "show all files". The icon is a file with the program's name plus `.info`. It holds the image, the type, the stack size for a start from Workbench, and the **tool types**.

Tool types are lines of text in the icon, by custom `KEY=value` or a bare `KEY`, that the user edits in the icon's information window. They are the options of a program that has no command line. Nearly all of them mean something only to the program itself, which reads them at the start. The two in the example below are common names and not system features: your program has to look for `PUBSCREEN` and open its window there, and `CX_PRIORITY` is read by programs that register as a commodity.

The file is normally drawn once, with an icon editor on the Amiga, and then kept in the repository as a binary file. Which editor the system disk carries and how it imports a picture is described with the icon formats in [Menus, Requesters and Icons](../08_gui/menus_requesters_icons.md). If you have no image yet, this program creates an icon from the default image of the system. With a second argument `DRAWER` it writes the icon of a drawer instead:

```c
#include <stdio.h>
#include <string.h>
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

    BOOL drawer = (argc == 3 && strcmp(argv[2], "DRAWER") == 0);

    if (argc != 2 && !drawer) {
        printf("usage: mkicon NAME [DRAWER]\n");
        return RETURN_FAIL;
    }
    /* The default image for tools or drawers; no icon file is read. */
    icon = IIcon->GetIconTags(NULL, ICONGETA_GetDefaultType, drawer ? WBDRAWER : WBTOOL,
                              ICONA_ErrorCode, &error, TAG_DONE);
    if (icon == NULL) {
        printf("no default icon, error %ld\n", error);
        return RETURN_ERROR;
    }
    STRPTR *old_types = icon->do_ToolTypes;
    if (!drawer) {
        icon->do_ToolTypes = tooltypes;
        icon->do_StackSize = 100000;    /* the same number as the $STACK: cookie */
    }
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

The variant for a drawer, `mkicon RAM:hello DRAWER`, compiles and was not run. Copy its result to `icons/drawer.info`, and the icon of the program to `icons/hello.info`.

**Getting the two files back to the build machine** is the one step that runs against the usual direction. `tools/os4run.py` of this repository carries a program into a guest and returns only what the program prints; it does not fetch files. Use one of the ways for whole files in [A System to Test On](test_system.md).

Your program reads the tool types of its own icon with `GetDiskObject()` and `FindToolType()`; the code is in [Started from Workbench](../08_gui/workbench_startup.md), whose [Step 6](../08_gui/workbench_startup.md#step-6-make-the-icons) also lists the kinds of icon file a release needs and where each one lies. Icon formats and scaling are described in [Menus, Requesters and Icons](../08_gui/menus_requesters_icons.md).

## Step 6: The Archive

Software for AmigaOS is distributed as an `.lha` archive that unpacks to **one drawer and its icon**. `make dist` builds it from the program, the `README`, the two icons and the catalogs:

```text
hello/
hello/Catalogs/german/hello.catalog
hello/README
hello/hello
hello/hello.info
hello.info
```

What each file is for, how the archive behaves when it is unpacked on the Amiga, which release to name in the `README`, what to test before publishing, and what is known about OS4Depot and installers, is the subject of [Shipping a Program](shipping_a_program.md).

---

## One File With AltiVec

A program for all machines must not contain AltiVec instructions outside the code that it calls after asking for the vector unit: an X5000, a Sam and an A1222 stop at the first one with an illegal instruction. The build therefore gives the vector option to **one source file** and to nothing else:

```make
# All files but one: no vector code anywhere.
build/%.o: src/%.c Makefile | build
	$(CC) $(CPPFLAGS) $(CFLAGS) -c -o $@ $<

# The file with the vector routines. This rule is more specific and wins.
build/mix_altivec.o: src/mix_altivec.c Makefile | build
	$(CC) $(CPPFLAGS) $(CFLAGS) -maltivec -c -o $@ $<
```

What the compiler of the image does with the options:[^altivec]

| Option | Effect in GCC 11.5.0 of the image |
|---|---|
| none | `<altivec.h>` stops with an error; no vector instruction at `-O2` or `-O3` |
| `-maltivec` | AltiVec on. It switches on `-mabi=altivec` and `-mvrsave` by itself, so the function saves and sets `VRSAVE` |
| `-maltivec -mabi=altivec` | the same object code as `-maltivec` alone; the second option is harmless and redundant |
| `-mcpu=7400`, `-mcpu=7450`, `-mcpu=G4` | include `-maltivec`, and tune for that core |
| `-maltivec` or such a `-mcpu` together with `-O3` | the compiler also turns **ordinary C loops** into vector code. At `-O2` it does not |
| `-mcpu=e5500 -maltivec` | error: "AltiVec not supported in this target" |
| `__attribute__((target("altivec")))` on one function | error: "target attribute or pragma changes AltiVec ABI". A separate file is the only way |

The fifth row is why the option must never reach the whole program: with `-O3` the vector instructions appear in functions that never mention a vector, also in code that runs before your test.

The linker joins such an object with ordinary ones without a message. The rest of the program selects the routine once, through a pointer:

```c fragment
uint32 unit = VECTORTYPE_NONE;
IExec->GetCPUInfoTags(GCIT_VectorUnit, &unit, TAG_DONE);
mix = (unit == VECTORTYPE_ALTIVEC) ? mix_altivec : mix_plain;
```

This is a fragment because it needs the second file; the complete pair is in [Floating Point and Vector Units](../17_powerpc/floating_point_and_vectors.md). Always keep the plain routine, and give vector data 16-byte alignment, which `malloc()` of newlib and clib2 does not promise: [C Runtimes](c_runtimes.md#differences-in-numbers). All of this was compiled and linked, not run.

## A Build for the Profiler

`-pg` works at build time with all three runtimes: the compiler inserts a call to `_mcount` at the start of every function. With newlib the program then links as it is. With clib2 and clib4 the link stops with "undefined reference to `_mcount`" until `-lprofile` is added.[^profile]

```sh
os4 ppc-amigaos-gcc -mcrt=newlib -O2 -pg -o prog_prof main.c
os4 ppc-amigaos-gcc -mcrt=clib4 -O2 -pg -o prog_prof main.c -lprofile
```

The linked code contains the name `gmon.out`, the file that `gprof` reads, and the profile libraries of clib2 and clib4 refer to `performancemonitor.resource`. Whether a run writes a usable `gmon.out` was **not tested here**, and the resource has an open defect on the X5000 with kernel 54.57, [K13](../13_diagnostics/known_defects.md#k13-performancemonitorresource). If it does not work on your system, measure by hand with the time base, as [Performance](../17_powerpc/performance.md) shows.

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
6. Put one drawer and its icon at the top of the archive, and name the requirements in the `README`.
7. Unpack and start the finished archive on a clean system before you publish it; go through the [checklist](shipping_a_program.md#checklist).
8. Measure the stack use and put the request into the `$STACK:` cookie.
9. Give `-maltivec` to single files only.
10. For a program with a window, register with application.library, so that the system can ask it to quit or to come to the front: [application.library](../08_gui/application_library.md).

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

The stack that your system gives can hide a request that is too small, because the largest of several requests wins. Print `tc_SPUpper - tc_SPLower` as in Step 2, measure the use as in [How Much Stack?](#how-much-stack), and test on a system with default preferences, from the Shell and from Workbench.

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
| Program starts from the shell, not from Workbench | no icon, or the code uses `argv[0]` although `argc` is 0 | test `argc` first: [Started from Workbench](../08_gui/workbench_startup.md) |
| The program crashes only when started from Workbench, with a data access just below its stack | the Shell gave more stack than the icon and the DOS minimum do | a `$STACK:` cookie with the measured need: [How Much Stack?](#how-much-stack) |
| The drawer does not appear in Workbench after unpacking | its icon is missing at the top of the archive | `icons/drawer.info`, packed as `hello.info` beside `hello/` |
| Illegal instruction on an X5000 or Sam, fine on a G4 | AltiVec code outside the selected routine | [One File With AltiVec](#one-file-with-altivec) |
| `undefined reference to _mcount` | `-pg` with clib2 or clib4 | add `-lprofile` |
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
- SDK 54.25: `dos.doc/RunCommand`, `dos.doc/CreateNewProc`, `prefs/dos.h`, `workbench.doc/WorkbenchControlA`
- Tests: build in the container `walkero/amigagccondocker:os4-gcc11`, checks with `Version`, `LhA` 2.15 and icon.library 53.16 in the guest

## See Also

- [Cross Compiling](cross_compiling.md)
- [Shipping a Program](shipping_a_program.md)
- [A System to Test On](test_system.md)
- [C Runtimes](c_runtimes.md)
- [Debugging Programs](debugging_programs.md)
- [Porting Little-Endian Code and Assets](porting_little_endian_code.md)
- [Started from Workbench](../08_gui/workbench_startup.md)
- [Locale and Character Sets](../11_libraries/locale_and_charsets.md): catalogs
- [ELF Executables](../04_executables/elf_executables.md): `$STACK:` in detail
- [Menus, Requesters and Icons](../08_gui/menus_requesters_icons.md)
- [Shell and Scripts](../05_dos/shell_and_scripts.md)

[^program]: Built in the container and run on the emulated X5000; the second system had other preferences. The missing string was looked for in the finished file.
[^stacksize]: The list of requests: `dos.doc/RunCommand`; for a new process `dos.doc/CreateNewProc`, tag `NP_StackSize`, which also says that values below the DOS preferences are ignored. 32,768: `MinProcStack_Default` in `prefs/dos.h`. 4,096 and "programs without a valid stack size number": `workbench.doc/WorkbenchControlA`, `WBCTRLA_GetDefaultStackSize`. 0 in a default icon: `workbench.doc`. None of the defaults was read back from a running system.
[^altivec]: Tried with `ppc-amigaos-gcc` 11.5.0 of the image on a file that uses `vec_ld()`, `vec_add()` and `vec_st()`, on a function with vector arguments and on a plain C loop over `float` arrays: error messages, `-Q --help=target` for the implied options, and a comparison of the disassembled objects. The mixed link was done with a main program compiled without the option. Nothing of this was run on a machine.
[^profile]: Linked in the image with each runtime; `_mcount`, `profil` and `_gmonparam` are symbols of the results, the two names are strings in `clib2/lib/libprofile.a` and `clib4/lib/libprofile.a`.
[^make]: `Documentation/Tools/Make/README.AmigaOS` in the SDK.
[^catrules]: The two rules are those of the linked guide, where each command was run, with the paths of this project. In this form they were checked with a dry run of `make` in the image, which prints the commands in the expected order; the catalogs were not built from this makefile.
[^icon]: Created and read on the emulated X5000 with icon.library 53.16.
[^bumprev]: `Documentation/Tools/BumpRev/BumpRev.doc` in the SDK.
[^others]: Linux: Debian Policy on [versions](https://www.debian.org/doc/debian-policy/ch-controlfields.html) and [dependencies](https://www.debian.org/doc/debian-policy/ch-relationships.html), [desktop entries](https://specifications.freedesktop.org/desktop-entry-spec/latest-single/), [getrlimit(2)](https://man7.org/linux/man-pages/man2/getrlimit.2.html). Windows: [version](https://learn.microsoft.com/en-us/windows/win32/menurc/versioninfo-resource) and [icon resource](https://learn.microsoft.com/en-us/windows/win32/menurc/icon-resource), [shortcuts](https://learn.microsoft.com/en-us/windows/win32/shell/links), [stack size](https://learn.microsoft.com/en-us/windows/win32/procthread/thread-stack-size), [launch conditions](https://learn.microsoft.com/en-us/windows/win32/msi/launchcondition-table), [Microsoft Store](https://learn.microsoft.com/en-us/windows/apps/publish/). macOS: `Info.plist` keys for [version and icon](https://developer.apple.com/library/archive/documentation/General/Reference/InfoPlistKeyReference/Articles/CoreFoundationKeys.html) and [minimum system](https://developer.apple.com/library/archive/documentation/General/Reference/InfoPlistKeyReference/Articles/LaunchServicesKeys.html), [bundles](https://developer.apple.com/library/archive/documentation/CoreFoundation/Conceptual/CFBundles/BundleTypes/BundleTypes.html), [`ld`](https://keith.github.io/xcode-man-pages/ld.1.html) for the stack, [distribution](https://developer.apple.com/documentation/xcode/packaging-mac-software-for-distribution). AmigaOS 3.x: a package such as the [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2) is an LhA archive.
