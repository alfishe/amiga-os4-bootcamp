[← Home](../README.md) · [Toolchain](README.md)

# Cross Compiling — From a Modern Computer to an OS 4 Program

<!-- type: guide -->

> **Applies to**: GCC 11.5.0 for `ppc-amigaos` in a Docker image, SDK 54.25; results run on AmigaOS 4.1 FE (exec 53.89, newlib.library 53.36), emulated X5000

## Overview

A *cross compiler* runs on one computer and writes programs for another. The one described here runs on macOS, Linux or Windows and produces programs for AmigaOS 4 on PowerPC. This guide starts with an empty directory and ends with a program that has run on an AmigaOS system.

You can also compile on the Amiga itself, with the native compilers of the SDK (Software Development Kit). That works, but it takes away what a developer is used to: a fast compiler, an editor with code completion, version control, automatic tests. The cross compiler gives that back, and it comes ready to use in a Docker image, so there is nothing to build or configure.

It also removes a safety net. A native compiler runs on the machine it compiles for, so a program that needs a missing library or an unsupported instruction fails at once, in front of its author. A cross compiler never notices. Two of its traps are especially quiet: the option `-mcpu=e5500`, whose code computes wrong numbers, and C++ programs that link but do not start because the installed C library is too old.

You need basic knowledge of C and of a command line. What the SDK contains is in [SDK Layout](sdk_layout.md); makefiles and packages are in [Building Projects](building_projects.md).

### Cross or Native?

| Situation | Better |
|---|---|
| Daily work, large projects, automatic builds and tests | cross compiler |
| Many configurations or compiler versions side by side | cross compiler, one image for each |
| No other computer, or a small change on the Amiga itself | native SDK |
| Interface descriptions (`idltool`), text catalogs (`CatComp`), the native `gdb` | native SDK; the image lacks them |
| A `configure` script that must run test programs | native, or answer the tests by hand: [Building Projects](building_projects.md) |

---

## Prerequisites

- Docker, or a program compatible with it, and about 9 GB of disk space. The image is 8.3 GB in size and exists for x86-64 and for ARM.
- For running: an AmigaOS 4 machine, or a guest under QEMU with network access to the host.

### The Compiler Image

`walkero/amigagccondocker:os4-gcc11` contains GCC 11.5.0 with C, C++ and Objective-C, binutils 2.40, the SDK, and `make`, `cmake`, `meson`, `ninja`, `autoconf`, `pkg-config`, `lha`, `flexcat` and Python 3. It does not contain `gdb`, `idltool`, `CatComp`, `BumpRev` or `scons`.[^image]

| Item | Value |
|---|---|
| Programs | `ppc-amigaos-gcc`, `-g++`, `-ld`, `-ar`, `-strip`, `-objdump`, `-readelf`, `-nm`, `-addr2line` |
| Compiler root | `/opt/ppc-amigaos` |
| SDK | `/opt/ppc-amigaos/ppc-amigaos/SDK`, also in the variable `SDK_PATH` |
| Working directory | `/opt/code` |
| Preset variables | `CC`, `CXX`, `AS`, `LD`, `AR` point to the cross tools |

The parts and their connections, for the set-up that this guide builds up to [Step 3](#step-3-run-it-in-a-guest):

```mermaid
flowchart TB
    subgraph H["Host: macOS, Linux or Windows"]
        SRC["project directory:<br/>sources, makefile, results"]
        subgraph C["Container walkero/amigagccondocker:os4-gcc11"]
            GCC["ppc-amigaos-gcc 11.5.0,<br/>binutils 2.40"]
            SDK["SDK in SDK_PATH: headers,<br/>C runtimes, ported libraries"]
            T["make, cmake,<br/>pkg-config, lha"]
        end
        RUN["tools/os4run.py serve<br/>HTTP, port 8767, local only"]
    end
    subgraph G["Target: AmigaOS 4 machine, or a guest under QEMU"]
        AG["agent: a Python loop<br/>in a shell"]
        P["your program"]
        NL["newlib.library of<br/>the installed system"]
    end
    SDK -->|"headers and libraries"| GCC
    T -->|"call"| GCC
    GCC <-->|"mounted with -v"| SRC
    SRC -->|"finished program"| RUN
    RUN -->|"next job, when the agent<br/>asks 10.0.2.2 for one"| AG
    AG -->|"starts"| P
    P -->|"opens at start"| NL
```

Nothing of the target is inside the container: the compiler sees the SDK, not the system the program will run on. The last arrow is where the two meet, at the first start.

The shortest way to a program, once Docker is installed:

```sh
docker run --rm -v "$PWD":/work -w /work walkero/amigagccondocker:os4-gcc11 \
    ppc-amigaos-gcc -O2 -Wall -o hello hello.c
```

Because `CC` is preset, a plain `make` or `./configure` inside the container already uses the cross compiler. That is convenient, and it is wrong for programs that must run *during* the build, such as code generators. Give those the host compiler explicitly.

An alternative, which we have not tried, is a compiler built from [adtools](https://github.com/adtools).

---

## Step 1: Compile

A program that says where it runs:

```c
#include <exec/exectags.h>
#include <exec/execbase.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <stdio.h>

static const char version[] __attribute__((used)) = "$VER: sysinfo 1.0 (22.12.2026)";

int main(void)
{
    CONST_STRPTR model = NULL;
    uint32 cache_line = 0;
    struct Library *exec = (struct Library *)SysBase;

    IExec->GetCPUInfoTags(GCIT_ModelString, &model,
                          GCIT_CacheLineSize, &cache_line, TAG_DONE);
    printf("CPU        %s, cache line %lu bytes\n",
           model ? model : "unknown", cache_line);
    printf("exec       %u.%u\n", exec->lib_Version, exec->lib_Revision);

    struct Library *dos = IExec->OpenLibrary("dos.library", 53);
    if (dos == NULL) {
        printf("dos.library 53 or newer is required\n");
        return RETURN_FAIL;
    }
    printf("dos        %u.%u\n", dos->lib_Version, dos->lib_Revision);
    IExec->CloseLibrary(dos);
    return RETURN_OK;
}
```

`IExec` and `SysBase` are not declared or opened here: `proto/exec.h` declares them, and the startup code of newlib sets them. Save it as `sysinfo.c` and compile it in the current directory:

```sh
alias os4='docker run --rm -v "$PWD":/work -w /work walkero/amigagccondocker:os4-gcc11'

os4 ppc-amigaos-gcc -O2 -gdwarf-2 -Wall -Wextra -o sysinfo.debug sysinfo.c
os4 ppc-amigaos-strip -o sysinfo sysinfo.debug
```

Keep `sysinfo.debug`. A crash log from the stripped program gives section and offset, and this file turns them into a line number; see [Crash Logs](../13_diagnostics/crash_logs.md).

On macOS, the files created in the container belong to you. On Linux they should belong to `root`, by the way Docker mounts directories, unless you add `--user "$(id -u):$(id -g)"`.

## Step 2: Check the Result

```sh
os4 ppc-amigaos-objdump -h sysinfo      # sections; .text must have the flag RELOC
os4 ppc-amigaos-readelf -p .rodata sysinfo.debug | grep VER
```

The first command reports `elf32-powerpc-amigaos`, type `EXEC`, linked at 0x01000000. The loader moves the program, with the relocations that the driver keeps by passing `-q` to the linker: [ELF Executables](../04_executables/elf_executables.md).

The file has about 67 KB, of which only 1.5 KB is code. The segments start at multiples of 64 KB in the file, and the C library is not in the program but in `newlib.library`. Size is therefore a poor measure for small programs. For a test program of 1.2 KB code, `-Os`, `--gc-sections` and `strip` changed the file size by less than 1%.

## Step 3: Run It in a Guest

The repository contains [os4run.py](../tools/os4run.py), which compiles a file, transfers it and returns the output. It needs a guest with user-mode networking (QEMU `-netdev user`), in which the host has the address 10.0.2.2. On the host:

```sh
python3 tools/os4run.py serve queue &     # HTTP server, port 8767, local only
```

Once in a shell of the guest:

```text
python -c "import urllib;exec(urllib.urlopen('http://10.0.2.2:8767/agent').read())"
```

After that, each run is one command on the host:

```sh
python3 tools/os4run.py run queue sysinfo.c      # compile and run
python3 tools/os4run.py run queue sysinfo        # run a finished binary
```

Who talks to whom during one run. The two halves of the tool never talk to each other; they meet in the queue directory:

```mermaid
sequenceDiagram
    participant R as os4run.py run,<br/>started by you
    participant Q as queue<br/>directory
    participant S as os4run.py<br/>serve
    participant A as agent in<br/>the guest
    participant P as program
    A->>S: GET /agent, once, from the<br/>line typed in the shell
    S-->>A: the code of the agent
    loop every second while idle
        A->>S: GET /next
        S-->>A: empty
    end
    Note over R: compiles sysinfo.c in the<br/>container, with -lauto
    R->>Q: program and<br/>job file
    A->>S: GET /next
    Q-->>S: oldest job file
    S-->>A: job number and arguments
    A->>S: GET /exe/number
    S-->>A: the program
    Note over A: writes it to RAM:,<br/>Protect rwed
    A->>P: start in the background,<br/>output to a file
    alt the program ends
        P-->>A: output file and<br/>an end marker
    else 20 seconds pass
        Note over A: takes what was<br/>written so far
    end
    A->>S: POST /out/number
    S->>Q: output file
    Q-->>R: found by polling,<br/>printed
```

The guest always asks and the host only answers, which is why user-mode networking is enough: no port of the guest has to be reachable.

And the program answers:[^run]

```text
CPU        Freescale P50XX (E5500 core), cache line 64 bytes
exec       53.89
dos        53.158
```

The program gets no input and has 20 seconds. If it crashes, the crash window waits on the guest's screen and the output is lost, except for what was flushed. How to look at a stuck guest is described in [Inspecting a Live System](../13_diagnostics/live_inspection.md).

There are other ways to transfer a file. We have used only the first:

| Way | Good for | Remark |
|---|---|---|
| HTTP from the host, as `os4run.py` does | tests in a loop | Python 2.5 is part of AmigaOS |
| an ISO image as a CD drive in QEMU | many files, read-only | |
| FTP or SMB to a real machine | hardware | needs software on the Amiga |

If the shell then says `file is not executable`, look at the **execute bit**. A file that was written byte by byte, as with the Python agent, can lack the protection bits, and `os4run.py` runs `Protect NAME rwed` for this reason. An archive packed with `lha` carries them.

---

## Options

The driver differs from GCC on Linux in a few options and defaults:[^options]

| Option | Meaning | Remark |
|---|---|---|
| `-mcrt=newlib` | C runtime; also `clib2`, `clib4` | default newlib. Give the same option when compiling **and** linking. [C Runtimes](c_runtimes.md) |
| `-lauto` | open libraries automatically | see [below](#libraries) |
| `-athread=native`, `single`, `pthread` | thread support for libgcc and libstdc++ | required for C++, see [below](#c) |
| `-use-dynld` | dynamic linking with `.so` files | default static. [Shared Objects](../04_executables/shared_objects.md) |
| `-mbaserel`, `-msdata` | data relative to a register | cannot be combined, the driver refuses it |
| `-gstabs`, `-gdwarf-2` | debug information | for the native `gdb` 6.3 and for `addr2line`: [Debugging Programs](debugging_programs.md) |
| `-fstack-protector-all` | detects buffer overflows on the stack | works; a detected overflow ends in a trap |
| `-Wl,-Map=FILE`, `-ffunction-sections` with `-Wl,--gc-sections` | map file, removal of unused functions | work |

Others are known to GCC and do not work in this toolchain:

| Option | Result |
|---|---|
| `-flto` | compiles, but linking fails: `plugin needed to handle lto object`, `undefined reference to 'main'` |
| `-fsanitize=address` | linking fails, the library `libasan` does not exist |
| `-fsanitize=undefined` | the same for `libubsan`; links with `-fsanitize-undefined-trap-on-error`: [Debugging Programs](debugging_programs.md) |
| `-mspe` | rejected; the A1222's SPE needs the older GCC 6 |

Predefined macros to test for: `__amigaos4__` for OS 4, `__PPC__` for the CPU, `__BIG_ENDIAN__` for the byte order. `__AMIGA__` and `AMIGA` are also defined, as on 68k. For the C runtime: `__NEWLIB__`, `__CLIB2__` or `__CLIB4__`, defined by its headers or the driver.

`long` has 32 bits. `uint32` is `unsigned long` in the SDK, therefore `printf()` needs `%lu`, not `%u`, although both have 32 bits.

### Which Processor

Leave out `-mcpu`. The default is code for a common 32-bit PowerPC that runs on all machines. The traps are the names of 64-bit processors:

| Option | Safe |
|---|---|
| none, or only `-mtune=...` | everywhere |
| `-mcpu=e500mc` | on the e5500 of the X5000 and similar cores only |
| `-mcpu=e5500`, `-mcpu=G5` | **never**: they emit 64-bit instructions, and exec 53.89 saves only 32 bits of each register |

A multiplication of two `long long` shows the difference. The same function, compiled with `-O2`:

```asm
# -mcpu=e500mc                      # -mcpu=e5500
mullw   r9,r3,r6                    sldi    r5,r5,32
mullw   r5,r5,r4                    clrldi  r6,r6,32
mulhwu  r3,r6,r4                    ...
mullw   r4,r6,r4                    mulld   r4,r6,r4
```

The right-hand version works until a task switch happens in the middle; then the upper halves are gone. Proof, measurements and the table of all options: [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md). To check an existing binary or a library of unknown origin, look for 64-bit instructions:

```sh
os4 sh -c "ppc-amigaos-objdump -d program | grep -cE '\b(ld|ldx|std|stdu|stdx|mulld|sldi|srdi|rldicl|clrldi|fcfid|fctidz)\b'"
```

Anything but 0 needs a look. Data in a code section can give a false match.

---

## Libraries

Three different things are called "library", and each is linked in another way:

| Kind | Link with | At run time |
|---|---|---|
| link library, `libz.a` | `-lz` | in your program |
| AmigaOS library, `intuition.library` | nothing, or `-lauto` | `OpenLibrary()` and `GetInterface()` |
| shared object, `libz.so` | `-use-dynld -lz` | loaded by `elf.library` |

Without `-lauto`, `IIntuition->...` leads to `undefined reference to 'IIntuition'`: `proto/intuition.h` declares the variable and nobody defines it. Either define and open it yourself, see [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md), or link with `-lauto`, which adds a constructor per missing name. The constructor asks for version 0 and aborts if the library is missing; the details are in the article on the [link libraries of the SDK](sdk_layout.md#link-libraries-of-the-system).

Third-party link libraries lie in `local/newlib/lib`, `local/clib2/lib` and `local/clib4/lib`, and `-mcrt` selects the directory. **The linker does not check that all parts were made for the same runtime.** It joined an object compiled with `-mcrt=clib2` and a clib4 program without any message. The result is a program whose parts disagree about structures such as `FILE` or `struct stat`.

`pkg-config` files are in `lib/pkgconfig` beside the libraries. Set the path so that it cannot find files of the container's Linux:

```sh
export PKG_CONFIG_LIBDIR=$SDK_PATH/local/newlib/lib/pkgconfig
```

The order on the command line counts, as with every static linker: a library comes after the objects that use it.

---

## C++

### Thread Model

The simplest C++ program with exceptions does not link:

```text
libgcc/unwind-sjlj.c:147: undefined reference to `__gthread_getspecific'
```

The runtime stores the exception state per thread, and the implementation has to be chosen:[^cpp]

| Option | Result in a program with exceptions and `std::vector` |
|---|---|
| none | does not link |
| `-athread=native` | links; exceptions and destructors ran correctly |
| `-athread=single` | links; ran correctly; only for programs with one process |
| `-athread=pthread` | did not link: `cannot find gthr-amigaos-pthread.o`, an object the image does not contain |

Exceptions are implemented with `setjmp`/`longjmp` ("sjlj"), not with tables. Functions with destructors or `try` therefore cost time on every call, also without an exception.

### The Library Version Trap

A C++ program that uses `std::string` and `std::iostream` links without a message and does not start:

```text
requires newlib.library 53.68 or newer!
```

That was on Final Edition Update 1, which has 53.36. FE Update 2 with 53.62 refused the program with the same message; only FE Update 3 has a newer one, 53.87. Each function of `libc.a` carries the version of `newlib.library` that introduced it, and the startup code compares the highest one with the installed library. libstdc++ uses wide-character functions that are younger than both. The mechanism and a table of functions are in [C Runtimes](c_runtimes.md#newlib).

Ways out:

1. Avoid `<iostream>`, `<locale>` and `<fstream>`; use `<cstdio>`. The program with exceptions, `std::vector` and `printf()` needs only version 52.20.
2. Link with `-mcrt=clib2`. The same program with streams then ran, with a file size of 1.5 MB, because clib2 is linked statically.
3. Require the newer newlib, and say so in the documentation of the program.

Programs with streams are also large: 13.4 MB before `strip`, 1.3 MB after it.

---

## Reproducible Builds

`os4-gcc11` is a moving tag. In the image we used, even the SDK's version file and the ports have [different dates](sdk_layout.md#mixed-dates). For a release, pin the image by its digest, which `docker image inspect --format '{{.RepoDigests}}'` shows:

```sh
docker run --rm -v "$PWD":/work -w /work \
    walkero/amigagccondocker@sha256:DIGEST make
```

In continuous integration the same line works on any runner with Docker. Add `--network none` if the build must not download anything; the compiler does not need the network.

---

## Best Practices

1. Leave out `-mcpu`; use `-mtune` if you want to favor one processor.
2. Compile with `-Wall -Wextra` and correct every message about formats.
3. Give the same `-mcrt` for compiling and for linking.
4. Keep the file with debug information of every version that leaves your computer.
5. Look at the required newlib version before you publish: [C Runtimes](c_runtimes.md#a-version-for-every-function).
6. Use `-athread=native` for every C++ program.
7. Run the result on the oldest system that you promise to support.
8. Pin the image by its digest for a release.

---

## Pitfalls

### 1. "The Compiler Knows My Processor": 64-Bit Code

```sh
# Wrong: works until a task switch cuts the upper halves of the registers.
os4 ppc-amigaos-gcc -O2 -mcpu=e5500 -o program program.c
# Right: runs everywhere, tuned for one core.
os4 ppc-amigaos-gcc -O2 -mtune=e5500 -o program program.c
```

The reason is in [Which Processor](#which-processor).

### 2. "It Links, so It Starts": Younger newlib

```sh
# Wrong for users with FE Update 1 or 2, if program.cc uses <iostream>.
os4 ppc-amigaos-g++ -athread=native -o program program.cc
# Right for them: the C library is in the program.
os4 ppc-amigaos-g++ -athread=native -mcrt=clib2 -o program program.cc
```

See [The Library Version Trap](#the-library-version-trap) for the other ways out.

### 3. "32 Bits Are 32 Bits": Formats for uint32

```c fragment
uint32 size = 4096;
printf("%u\n", size);           /* Wrong: a warning, uint32 is unsigned long. */
printf("%lu\n", size);          /* Right. */
```

The number is printed correctly in both cases today. The warning hides the real errors in a long list, for example a `%u` for a 64-bit value.

### 4. "make Builds My Generator Too": The Preset CC

```sh
# Wrong: gen is a PowerPC program and cannot run in the container.
$CC -o gen gen.c && ./gen > table.h
# Right.
gcc -o gen gen.c && ./gen > table.h
```

---

## Troubleshooting

| Symptom | Cause | Cure |
|---|---|---|
| `undefined reference to 'IIntuition'` | interface nobody opened | `-lauto`, or open it yourself |
| `undefined reference to '__gthread_...'` | C++ without a thread model | `-athread=native` when linking |
| `undefined reference to 'main'` with `-flto` | LTO is not supported | remove `-flto` |
| `format '%u' expects argument of type 'unsigned int'` | `uint32` is `unsigned long` | `%lu` |
| `requires newlib.library 53.xx or newer!` | a function younger than the installed library | see [The Library Version Trap](#the-library-version-trap) |
| `file is not executable` in the shell | protection bit `e` is missing | `Protect NAME +e` |
| wrong results, only sometimes, only on the X5000 | 64-bit instructions | do not use `-mcpu=e5500` |
| link library not found | installed for another runtime | look in `local/<runtime>/lib` |
| works on newer systems, crashes on 4.1 FE | method missing in the older interface | check `lib_Version`: [Interface Catalog](../15_references/interface_catalog.md) |

## Compared with Other Cross Toolchains

| | AmigaOS 4 | Linux on ARM or PowerPC | Android NDK | AmigaOS 3.x |
|---|---|---|---|---|
| Compiler | GCC with changes of the adtools project | GCC or Clang | Clang | GCC, vbcc |
| Headers and libraries | SDK, in the image | sysroot of the target | in the NDK | NDK of AmigaOS |
| Running without the hardware | QEMU with the whole system | QEMU user mode, one program | emulator with the whole system | UAE |
| Wrong library version | noticed at the start, or not at all | loader reports it | loader reports it | program tests it |

What a Linux programmer should know in addition:[^others]

- Nothing cleans up behind you. Memory, open files outside the C library, libraries and interfaces are not freed when the program ends.
- "It starts in my guest" is no proof for other machines. The emulated X5000 has an e5500 without AltiVec, so test AltiVec and cache-line code elsewhere.
- Paths have volume names. `/tmp/x` does not exist by default: [C Runtimes](c_runtimes.md).

---

## References

- GCC 11.5.0 (adtools build) and binutils 2.40: `-dumpspecs`, `--help=target`, disassembly of test programs
- SDK 54.25: `AmigaOS 4.1 SDK.pdf`, `exec/types.h`, `exec/exectags.h`, `newlib/lib/crtbegin.o`
- [AmigaGCConDocker](https://github.com/walkero-gr/AmigaGCConDocker)
- [adtools](https://github.com/adtools)

## See Also

- [SDK Layout](sdk_layout.md)
- [Building Projects](building_projects.md): makefiles and packages
- [C Runtimes](c_runtimes.md)
- [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md): instruction sets and safe options
- [ELF Executables](../04_executables/elf_executables.md)
- [Crash Logs](../13_diagnostics/crash_logs.md)

[^image]: Checked in the image. Tags for older compilers exist; we have not tested them.
[^run]: Emulated X5000 with FE Update 1.
[^options]: `-dumpspecs` and `--help=target` of the driver, and small test programs; the trap of the stack protector was seen on the emulated X5000. The type of `uint32`: `exec/types.h`. The code for the two processors is the output of the same compiler.
[^cpp]: Linked with the tools of the image and run on the emulated X5000, also for the section on the library version.
[^others]: Linux: [`--sysroot` of GCC](https://gcc.gnu.org/onlinedocs/gcc/Directory-Options.html), [cross compiling with Clang](https://clang.llvm.org/docs/CrossCompilation.html), [QEMU user mode](https://www.qemu.org/docs/master/user/main.html), [version check of glibc](https://github.com/bminor/glibc/blob/master/elf/dl-version.c). Android: [NDK](https://developer.android.com/ndk/guides/other_build_systems), [API levels](https://developer.android.com/ndk/guides/sdk-versions), [emulator](https://developer.android.com/studio/run/emulator). AmigaOS 3.x: [Amiga GCC](https://github.com/AmigaPorts/m68k-amigaos-gcc), [vbcc](http://www.compilers.de/vbcc.html), [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2) with `exec.doc/OpenLibrary` for the version test, [FS-UAE](https://fs-uae.net/).
