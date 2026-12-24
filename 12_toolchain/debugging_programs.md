[← Home](../README.md) · [Toolchain](README.md)

# Debugging Programs — Output, gdb, Guard Pages, Traps, Munging

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE (exec 53.89, debug kernel), GCC 11.5.0, SDK 54.25; tested on the emulated X5000 unless another machine is named

## Overview

This guide shows how to find errors in your own programs on AmigaOS 4: with messages from the program, with the crash report of the system, and with checks that stop a program at the moment of the error. It names what each tool can do and which one fits which problem.

AmigaOS 4 makes such a guide necessary, because the comfortable tools of other systems are missing. Take a function that writes one byte behind a 16-byte block. On Linux you start the program under AddressSanitizer or Valgrind and read the line number. On OS 4 neither exists. The byte lands in a neighboring block, perhaps one that belongs to another program, and the crash comes minutes later somewhere else. The debugger is GDB 6.3 from 2005, and when we tried it, it could stop a program once, but not step.

The way out is to make errors **stop at the place where they happen**. The system then prints a crash report with module, function and offset, and the cross compiler's `addr2line` turns that into a line. Three mechanisms do this on OS 4 without extra software:

- *guard pages*: a page of memory without access rights behind your block, set up through the `mmu` interface;
- *traps*: instructions that GCC inserts and that stop the program when a check fails;
- *munging*: a kernel option that fills new and freed memory with recognizable values.

All three end in the same place, a crash report or a handler of your own, and from there one command leads to the line:

```mermaid
flowchart TD
    subgraph P["Error in your program"]
        W["write behind<br/>a heap block"]
        UF["use after free"]
        U["overflow, bad index,<br/>bad shift"]
        O["write beyond an<br/>array on the stack"]
    end
    W -->|"guard page:<br/>no access rights"| DSI["DSI exception at<br/>the instruction"]
    UF -->|"munge: 0xDEADBEEF<br/>is used as a pointer"| DSI
    U -->|"trap instruction<br/>inserted by GCC"| PE["program exception,<br/>trap type 0x700"]
    O -->|"__stack_chk_fail"| PE
    DSI --> K{"Handler set with<br/>SetTaskTrap()?"}
    PE --> K
    K -->|"yes"| H["your handler: store<br/>the address, go on"]
    K -->|"no"| R["crash report in the debug output:<br/>module, function, offset"]
    H --> AL["addr2line on the<br/>unstripped file"]
    R --> AL
    AL --> SRC["source file and line"]
```

You should be able to build a program, see [Cross Compiling](cross_compiling.md). If you have a crash report in front of you already, start with [Crash Logs](../13_diagnostics/crash_logs.md).

---

## Prerequisites

- The compiler container, alias `os4`: [Cross Compiling](cross_compiling.md)
- The debug kernel, which prints far more than the release kernel, or at least access to the debug buffer: [Kernel Debug Output](../13_diagnostics/kernel_debug_output.md)
- [Crash Logs](../13_diagnostics/crash_logs.md): how to read a report
- A system to run the program on: [A System to Test On](test_system.md)

**What you see after a crash on a normal system.** A window named Grim Reaper appears. It can save the report as a text file ("More...", then "Write Crash Log"). The kernel writes a report of its own into the debug buffer in memory, which the command `DumpDebugBuffer` prints in a Shell, and to the serial port if that is switched on. This guide calls the two together "the debug output". The debug kernel is optional: it adds detail, and only [step 4](#step-4-munging-freed-and-uninitialized-memory) needs it. [Crash Logs](../13_diagnostics/crash_logs.md#step-1-get-the-log) shows both reports side by side.

## Which Tool for Which Problem

| Problem | First tool | Step |
|---|---|---|
| Wrong result, program runs on | `DebugPrintF()` | 2 |
| Crash with a report | `addr2line` | 1 |
| Write or read behind a heap block | guard page | 3 |
| Use after free, uninitialized memory | kernel option `munge` | 4 |
| Integer overflow, bad array index, bad shift | GCC traps | 5 |
| Buffer overflow on the stack | `-fstack-protector-all` | 6 |
| Look at variables at one place | `gdb` | 7 |
| Program or system hangs | from outside: [Inspecting a Live System](../13_diagnostics/live_inspection.md) | – |

When you do not know yet which row is yours, the order of the questions matters: first what the system already tells you, then the memory, then the arithmetic.

```mermaid
flowchart TD
    A{"What do you see?"}
    A -->|"a crash with a report"| B["addr2line on the<br/>unstripped file: step 1"]
    B --> C{"Is the crashing line<br/>also the cause?"}
    C -->|"yes"| FIX["correct it"]
    C -->|"no: the memory was<br/>damaged before"| D{"Which memory?"}
    D -->|"a heap block<br/>you suspect"| G["guard page: step 3"]
    D -->|"freed or never<br/>initialized"| M["boot with munge: step 4"]
    D -->|"an array on<br/>the stack"| S["-fstack-protector-all:<br/>step 6"]
    A -->|"a wrong result,<br/>the program runs on"| E["DebugPrintF(): step 2"]
    E --> F{"Arithmetic, index<br/>or shift suspected?"}
    F -->|"yes"| T["GCC traps: step 5"]
    F -->|"no, one place<br/>to look at"| GDB["gdb, one stop: step 7"]
    A -->|"a hang"| L["look from outside:<br/>Inspecting a Live System"]
```

Steps 5 and 6 end in a program exception, and the X5000 kernels 54.28, 54.30 and 54.57 do not handle that correctly; see the warning in [step 5](#step-5-undefined-behavior-as-a-trap).

---

## Step 1: Build for Debugging

```sh
os4 ppc-amigaos-gcc -mcrt=newlib -O1 -gdwarf-2 -Wall -Wextra -o prog.debug prog.c -lauto
```

`-g` does not change the code, only the file, and `strip` makes the small version with the same addresses. Run the **unstripped** file while you develop. The crash report then contains function names, as in `main()+0x220`. `-O0` keeps all variables in memory; `-O1` finds more warnings. Release and debug builds should differ only in what you test for.

From a report line you get to the source line with `addr2line`. The line of a report that names the failing instruction looks like this one, from the crash in [step 3](#step-3-guard-pages-against-buffer-overflows):

```text
ip : RAM:guard:main()+0x220 (section 1 @ 0x6FC)
```

`ip` is the instruction pointer. The number at the end, 0x6FC, is the place of the instruction, counted from the start of the code section `.text`. `addr2line` wants an address as the linker assigned it, so add the start of `.text` in your file, and 4 more, because the report counts 4 bytes too few for `ip`:

```sh
os4 ppc-amigaos-objdump -h prog.debug | grep .text       # start, for example 010000b4
os4 ppc-amigaos-addr2line -f -e prog.debug 0x10007b4     # 0x010000b4 + 0x6FC + 4
```

Kernels 54.x count differently where the line says "section 0", and return addresses in the stack trace need no 4. Both cases are in [Crash Logs, Step 4](../13_diagnostics/crash_logs.md#step-4-where-module-section-offset).

## Step 2: Print

The simplest tool is a line of output at the right place:

```c fragment
IExec->DebugPrintF("[myprog] block %p, size %lu\n", block, size);
```

`IExec->DebugPrintF()` writes to the kernel's debug output. It works in drivers, before DOS and after a crash of the console, and its text appears in the right order between the kernel's own messages. Details, levels and how to read the buffer: [Kernel Debug Output](../13_diagnostics/kernel_debug_output.md).

Its formatting is not that of the C library, and two of the differences bite:[^format]

| Format | Result |
|---|---|
| `%lu`, `%ld`, `%08lx`, `%-5ld`, `%s`, `%.3s`, `%c`, `%p`, `%5.2f` | as in C; `%x` prints capital letters |
| `%+ld`, `%#lx` | **prints `ld` or `lx` and skips no argument**, so every following value belongs to the wrong format, and a later `%s` crashed the program |
| `%lld` directly after the format string | correct |
| `%lld` after one or three 32-bit values | **wrong**, and wrong for all that follows |

The cause of the last line is alignment. The variable arguments lie on the stack, and GCC starts a 64-bit value at a multiple of 8, with 4 unused bytes before it if necessary. The function apparently does not skip them. Print a 64-bit value as two 32-bit halves.

`printf()` has another weakness: it goes through a buffer. If the program crashes, the last lines are missing, and the search starts at the wrong place. Use `fflush(stdout)` after each line or `setvbuf(stdout, NULL, _IONBF, 0)`.

Two old helpers you may read about: `libdebug.a` (`-ldebug`) still has `kprintf()` and its relatives from 3.x, which new code does not need. **Sashimi** catches debug output and shows it in a window; OS4Depot has version 2.1 of 2008, which we have not tested. The command `DumpDebugBuffer` of the system reads the same messages from the buffer.

---

## Step 3: Guard Pages Against Buffer Overflows

The MMU checks each access, but only per page of 4096 bytes. The trick: place the block so that it **ends** at a page boundary, and take away all rights from the page behind it. The first byte too far is a DSI (data storage interrupt), an exception at the instruction that did it.

```c
#include <stdio.h>
#include <string.h>

#include <exec/exectags.h>
#include <exec/memory.h>
#include <proto/exec.h>

#define PAGE 4096UL

struct Guarded {
    uint8 *base;        /* start of the real allocation */
    uint8 *guard;       /* the closed page */
    uint32 attrs;       /* its original attributes */
};

static struct MMUIFace *immu;

static void set_attrs(APTR page, uint32 attrs)
{
    APTR old = IExec->SuperState();         /* page rights need supervisor mode */
    immu->SetMemoryAttrs(page, PAGE, attrs);
    if (old != NULL)
        IExec->UserState(old);
}

static APTR guarded_alloc(struct Guarded *g, uint32 size)
{
    uint32 body = (size + PAGE - 1) & ~(PAGE - 1);

    g->base = IExec->AllocVecTags(body + PAGE, AVT_Type, MEMF_PRIVATE,
                                  AVT_Alignment, PAGE, AVT_Lock, TRUE,
                                  AVT_ClearWithValue, 0, TAG_DONE);
    if (g->base == NULL)
        return NULL;
    g->guard = g->base + body;
    APTR old = IExec->SuperState();
    g->attrs = immu->GetMemoryAttrs(g->guard, 0);
    if (old != NULL)
        IExec->UserState(old);
    set_attrs(g->guard, (g->attrs & ~MEMATTRF_RW_MASK) | MEMATTRF_SUPER_RW);
    return g->guard - ((size + 7) & ~7UL);  /* 8-byte alignment */
}

static void guarded_free(struct Guarded *g)
{
    set_attrs(g->guard, g->attrs);          /* before the memory goes back! */
    IExec->FreeVec(g->base);
}

int main(int argc, char **argv)
{
    struct Guarded g;
    int rc = 20;

    immu = (struct MMUIFace *)
        IExec->GetInterface((struct Library *)SysBase, "mmu", 1, NULL);
    if (immu == NULL)
        return rc;

    char *text = guarded_alloc(&g, 16);
    if (text != NULL) {
        strcpy(text, "15 characters..");    /* 16 bytes with the 0: fits */
        printf("%s\n", text);
        fflush(stdout);
        if (argc > 1)
            strcpy(text, "16 characters...");       /* stops here */
        guarded_free(&g);
        rc = 0;
    }
    IExec->DropInterface((struct Interface *)immu);
    return rc;
}
```

Run without an argument, the program prints its text and ends normally. With an argument, the second `strcpy()` writes one byte too many. The debug kernel reports, shortened:[^guard]

```text
[HAL_SuspendTaskWithUpdate] Suspending 0x5C964040 with state=2, DAR=0x60857000, at IP=0x7FBD87D4, LR=0x7FBD8734
Trap type: DSI exception
ip : RAM:guard:main()+0x220 (section 1 @ 0x6FC)
>7FBD87D4: 993F1000   stb               r9,4096(r31)

Page information:
Page 0xEF954630:
Virtual Address: 0x60857000
Physical Address: 0x178ED000
Lock count: 1
Flags (0x102): (Swappable) (Mapped)
Protection bits (0x0): (super state only)
Page is assigned to VMArea primary heap
```

`addr2line` with 0x10007b4 answers `guard.c:66`, the line of the second `strcpy()`. The report also names the reason: the page is mapped, but "super state only".

<img src="assets/guard_page_layout.svg" width="900" alt="A 16-byte block fills the end of a page, so its 17th byte is the first byte of the closed guard page and raises a DSI; behind a 9-byte block 7 bytes stay unprotected">

*DAR, the fault address, is the first byte of the guard page, 0x60857000. The body is the page before it, from 0x60856000 to 0x60856FFF, and the 16 bytes begin at 0x60856FF0. A block of 9 bytes begins at the same place, and the 7 bytes behind it are not protected.*

`SetMemoryAttrs()` needs supervisor mode, therefore the pair `SuperState()` / `UserState()`; keep that section as short as shown. `AVT_Lock` keeps the pager from moving the page away. **Restore the attributes before `FreeVec()`**, because the page goes back to the system, and the next owner would crash.

The method has limits. An overflow into the up to 7 bytes behind a block whose size is not a multiple of 8 is not found. To find writes **before** a block, put the closed page in front. And each block costs at least two pages, so use it for the suspected blocks, not for every allocation. Attributes of memory are described in [Virtual Memory and the Pager](../03_exec/virtual_memory_pager.md).

A handler set with `SetTaskTrap(TRAPNUM_DATA_SEGMENT_VIOLATION, ...)` can catch the access instead of ending the program; see [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md).

## Step 4: Munging: Freed and Uninitialized Memory

A freed block keeps most of its content, and a program that uses it after `FreeVec()` works until the day it does not. With the option `munge` on its command line, the kernel fills memory when it is allocated and when it is freed. The same program on the same system, booted once without and once with the option, had written 0x12345678 to longword 10 before the release:[^munge]

| Block, longword 10 | without `munge` | with `munge` |
|---|---|---|
| `AllocVecTags()`, new | 0x64696F77, old data | **0xABADCAFE** |
| `AllocVecTags()` with `AVT_ClearWithValue, 0` | 0 | 0 |
| after `FreeVec()` | 0x12345678 | **0xDEADBEEF** |
| newlib `malloc()`, new | 0 in this run, 0xFFFFEEFF in another: old data | **0xABADCAFE** |
| after newlib `free()` | 0x12345678 | **0x12345678** |

**`free()` is not covered.** newlib takes large pieces from the system and manages the small blocks itself; the kernel never sees the release. To find a use after `free()`, replace `malloc()` by `AllocVecTags()` for the test, for example with a macro.

Look at the middle of a block, not at its start: the first longword of a freed block holds a link of the free list and not the pattern. In a crash report, 0xDEADBEEF in a register or as the base of the fault address means "used after free", 0xABADCAFE means "never initialized".

The boot log confirms the option:

```text
[ColdStart] Kernel commandline: serial debuglevel=5 munge
[mem_enable_munge] *** Warning: Memory munging enabled for malloc/free emulation
```

How the command line is set depends on the machine's boot menu or firmware. See [Firmware and Amigaboot](../02_boot/firmware_and_amigaboot.md).

## Step 5: Undefined Behavior as a Trap

The usual sanitizer needs a runtime library that does not exist for OS 4. GCC can do without: with `-fsanitize-undefined-trap-on-error` it places a `trap` instruction behind each check. An uncaught trap ends in a crash report with trap type 0x700.

**Not on an X5000 with FE Update 2 or 3.** The X5000 kernels 54.28 and 54.30 jump to address 0 at a `trap` and never call the handler; with 54.57 the task dies when the handler returns: [K8 and K9](../13_diagnostics/known_defects.md#k8-program-exceptions-jump-to-address-0). With 54.28 and 54.30 the crash report shows `ip` 0 instead of the place of the trap, and the program below does not work with any of the three. It ran with 53.89 on the X5000 and with 54.30 on the emulated Pegasos II.

The program installs a handler that writes down the address and continues, so that one run shows all errors:

```c
#include <stdio.h>
#include <stdlib.h>

#include <exec/exec.h>
#include <exec/interrupts.h>
#include <proto/exec.h>

#define MAX_HITS 32

static volatile uint32 hits;
static volatile uint32 where[MAX_HITS];

static ULONG trap_handler(struct ExceptionContext *ctx,
                          struct ExecBase *sysbase, APTR data)
{
    if (hits < MAX_HITS)
        where[hits] = ctx->ip;      /* interrupts are off: only store */
    hits++;
    ctx->ip += 4;                   /* continue behind the trap instruction */
    return 1;
}

static void report(void)
{
    uint32 n = hits < MAX_HITS ? hits : MAX_HITS;

    IExec->SetTaskTrap(TRAPNUM_TRAP, NULL, NULL);
    for (uint32 i = 0; i < n; i++)
        IExec->DebugPrintF("[ub] trap at report + 0x%lx\n",
                           where[i] - (uint32)&report);
    printf("%lu trap(s), see the debug output\n", hits);
}

static int add(int a, int b)
{
    return a + b;
}

static int element(int index)
{
    static const int table[4] = { 1, 2, 3, 4 };
    return table[index];
}

int main(int argc, char **argv)
{
    if (!IExec->SetTaskTrap(TRAPNUM_TRAP, trap_handler, NULL))
        return 20;
    atexit(report);

    printf("sum %d\n", add(0x7fffffff, argc));
    printf("element %d\n", element(argc + 3));
    printf("shift %d\n", 1 << (argc + 31));
    return 0;
}
```

```sh
os4 ppc-amigaos-gcc -O1 -gdwarf-2 -fsanitize=undefined \
    -fsanitize-undefined-trap-on-error -o ubtrap.debug ubtrap.c
```

Started without an argument, it prints:

```text
sum -2147483648
element 0
shift 0
4 trap(s), see the debug output
```

In the debug output:

```text
[ub] trap at report + 0x278
[ub] trap at report + 0x294
[ub] trap at report + 0x2D4
[ub] trap at report + 0x328
```

Add the numbers to the link address of `report`:

```sh
os4 sh -c 'base=0x$(ppc-amigaos-nm ubtrap.debug | sed -n "s/ t report$//p")
ppc-amigaos-addr2line -f -e ubtrap.debug $(printf "0x%x " $((base+0x278)) $((base+0x2D4)))'
```

All four addresses lead to the right lines: the addition, the array access (two checks in one line) and the shift.

The handler has the rules of an interrupt handler: it may only store. The method is good for test runs of code without other traps; remove the option for the release, because each check costs time.

## Step 6: Stack Overflows

`-fstack-protector-all` puts a known value between the local variables and the return address and checks it before each return. A `strcpy()` into an 8-byte array that was too small ended in `__stack_chk_fail`, with a program exception (0x700), and the stack trace of the report still named the guilty function. That was with exec 53.89; for newer X5000 kernels see the warning in step 5.

This finds writes **beyond an array** on the stack. A stack that is too *small* is another problem: [Stack Size: Where the Number Comes From](../04_executables/elf_executables.md#stack-size-where-the-number-comes-from) describes `$STACK:` and the other ways to get a larger one.

---

## Step 7: gdb

The SDK 53.30 contains `gdb` 6.3 for AmigaOS (build 20050719). The SDKs from 53.24 to 54.25 contain the same file, byte for byte. The cross-compiler image does not have it: it is in the installer archive of the SDK from [Hyperion's download page](https://www.hyperion-entertainment.com/index.php/downloads?view=files&parent=30), in the directory `C`, so after an installation on the Amiga it is `SDK:C/gdb`. Whether the installer offers to install less than the whole SDK was not checked. Build with **stabs**, not DWARF:

```sh
os4 ppc-amigaos-gcc -gstabs -O0 -o prog t.c
```

A session with the commands in a file, for a program that calls `square(1)`, `square(2)`, `square(3)`:

```text
> gdb -nx -batch -x RAM:cmds RAM:prog
Breakpoint 1 at 0x7f379520: file t.c, line 3.

Breakpoint 1, square (x=1) at t.c:3
3	int square(int x){ int r=x*x; g=r; return r; }
```

After the first stop, little else worked:[^gdb]

| Command | Result |
|---|---|
| `break`, `run` to the first breakpoint | works |
| `backtrace`, `info registers`, `info locals`, `print` at the breakpoint | work; internal messages such as `trad_frame_...` appear between the lines |
| `continue` to the next hit of the same breakpoint | **the program ran to its end**, two hits were missed |
| `stepi`, `next`, `finish` | the same |
| DWARF-2 information | wrong values: `square (x=1369570568)` instead of `x=1` |
| a program that crashes | **endless loop**: the kernel called the debugger hook again and again for the same exception, the session never ended |

We do not know the reason. It can lie in gdb, in the kernel or in the emulated processor, so a real machine may behave differently. For daily work under emulation, one stop with a look at the variables is what remains.

Give gdb **relative source paths**. The debug information contains the path from the build, and a file compiled as `/x/t.c` made gdb ask the user to insert a volume named `x:`. Compile with relative names, or with `-fdebug-prefix-map=/work=.`.

A stopped program can also be handed to gdb from the crash window; see [Crash Logs](../13_diagnostics/crash_logs.md).

The alternative under emulation is the gdb on the **host**, connected to QEMU. It sees the whole machine and not one process, and it can step: [Inspecting a Live System](../13_diagnostics/live_inspection.md).

---

## Memory Checking in the C Libraries

The C libraries of the SDK offer almost no help here. **clib2** has the variables and functions `__never_free`, `__get_mem_stats()` and the macro `__MEM_DEBUG`, which replaces `malloc()` by a version with file and line. The headers say that the library must have been built for it, and the one in the SDK was not: linking fails with undefined `__malloc` and `__free`.[^clib2] **newlib** has no such option in its headers.

A small wrapper of your own is quickly written and works with every runtime: macros that pass `__FILE__` and `__LINE__` to functions which keep a list of blocks, and a report at the end. What is still in the list is a leak. Remember that leaks of `AllocVecTags()` are permanent on OS 4, those of `malloc()` are not: [C Runtimes](c_runtimes.md#start-up).

## Best Practices

1. Run the unstripped program while you develop.
2. Compile with `-Wall -Wextra`, and correct the warnings before you search for anything else.
3. Give every debug line a prefix with the name of your program.
4. Test with `munge` from the first day, not only when something breaks.
5. Put a guard page behind the one block that you suspect.
6. Save the crash report before you restart.
7. Restart after a crash or a memory error before you trust the next test.
8. Remove guard pages, traps and debug output from the release.

---

## Pitfalls

### 1. "printf() Shows Where It Crashed": Lost Output

```c fragment
/* Wrong: the line is still in the buffer when the program crashes. */
printf("before parse()\n");
parse(data);
/* Right. */
IExec->DebugPrintF("[myprog] before parse()\n");
parse(data);
```

### 2. "DebugPrintF() Is printf()": 64-Bit Values

```c fragment
/* Wrong: the 64-bit value after a 32-bit one is read from the wrong place. */
IExec->DebugPrintF("%lu %lld\n", index, offset);
/* Right: two halves. */
IExec->DebugPrintF("%lu 0x%08lx%08lx\n", index,
                   (uint32)(offset >> 32), (uint32)offset);
```

### 3. "Free the Guarded Block Like Any Other"

```c fragment
/* Wrong: the closed page goes back to the system, and the next owner crashes. */
IExec->FreeVec(g.base);
/* Right: open the page first. */
set_attrs(g.guard, g.attrs);
IExec->FreeVec(g.base);
```

### 4. "No Crash, so It Is Correct"

One address space holds the memory of all programs, so a wrong address often hits something valid. The damage can be in another program, and a clean run of yours proves little. Test with the mechanisms of steps 3 to 6, which turn a silent error into a loud one.

---

## Troubleshooting

| Symptom | Cause | Cure |
|---|---|---|
| No function names in the report | program was stripped | run the unstripped file, or use the offset |
| `addr2line` prints `??:0` | wrong file, or the load address was used | file of the same build; address = `.text` start + offset |
| Report points to a library, not to you | the library got a bad pointer | first line of the stack trace with your module |
| Crash disappears with `DebugPrintF()` | race, or stack layout changed | guard pages, `-fstack-protector-all`; look at shared data |
| Crash far from the cause | overwritten memory | steps 3 and 4 |
| Guest hangs after a gdb session | exception loop, see above | restart; do not run crashing programs under gdb |
| Window "Please insert volume" while debugging | build path in the debug information | `-fdebug-prefix-map` |

## Compared with Other Systems

| Purpose | AmigaOS 4 | Linux | Windows |
|---|---|---|---|
| Write behind a heap block | guard page by hand | AddressSanitizer, Valgrind | PageHeap, AddressSanitizer |
| Use after free | `munge` | AddressSanitizer, Valgrind | AddressSanitizer |
| Undefined behavior | `-fsanitize=undefined` with traps | the same with full messages | a few checks of the compiler, `/RTC` |
| Debugger | gdb 6.3, one stop; host gdb under QEMU | current gdb, lldb | Visual Studio, WinDbg |
| After a crash | report in the debug output, task suspended | core file | dump file, if switched on |
| Log of the system | `DebugPrintF()`, debug buffer | `printk()`, `dmesg` | `OutputDebugString()` |

The guard page of step 3 is the idea of PageHeap, made by hand.[^others] The comparison ends at the shared address space: a write that jumps over the guard page can hit another program here.

What a Linux programmer should know in addition: a crashed program does not end. It stays suspended, with its memory, locks and windows. There is no core file either: the report in the debug output is all there is, so save it before the restart.

## References

- SDK 54.25: `exec.doc` (`DebugPrintF`, `SetTaskTrap`, `MMU/SetMemoryAttrs`), `exec/memory.h`, `exec/interrupts.h`, `clib2/include/dos.h`, `Documentation/Debugger`
- SDK 53.30: `C/gdb`
- GCC 11.5.0: options `-fsanitize-undefined-trap-on-error`, `-fstack-protector-all`
- [Sashimi on OS4Depot](https://os4depot.net/index.php?function=search&tool=simple&f_fields=sashimi)
- [Debug Kernel, wiki.amigaos.net](https://wiki.amigaos.net/wiki/Debug_Kernel)

## See Also

- [Crash Logs](../13_diagnostics/crash_logs.md)
- [Kernel Debug Output](../13_diagnostics/kernel_debug_output.md)
- [Inspecting a Live System](../13_diagnostics/live_inspection.md)
- [Reverse Engineering ELF Files](../13_diagnostics/reverse_engineering_elf.md)
- [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md): trap handlers
- [C Runtimes](c_runtimes.md)

[^format]: Tested with exec 53.89. The place of 64-bit arguments was read in the output of GCC; that `DebugPrintF()` ignores the gap is our conclusion from the wrong values.
[^guard]: exec 53.89, emulated X5000. The addresses of the blocks are computed from the fault address and `guarded_alloc()`.
[^munge]: Debug kernel 53.89. The release kernel 53.89 contains the option too, see [Kernel Cold Start](../02_boot/kernel_coldstart.md), but was not tested.
[^gdb]: gdb 6.3, exec 53.89, emulated X5000. The files of the SDKs were compared byte by byte.
[^clib2]: `clib2/include/dos.h` and `stdlib.h` in the SDK, and an attempt to link.
[^others]: Linux: [AddressSanitizer](https://clang.llvm.org/docs/AddressSanitizer.html), [UndefinedBehaviorSanitizer](https://clang.llvm.org/docs/UndefinedBehaviorSanitizer.html), [Memcheck of Valgrind](https://valgrind.org/docs/manual/mc-manual.html), [GDB](https://www.sourceware.org/gdb/), [LLDB](https://lldb.llvm.org/), [core(5)](https://man7.org/linux/man-pages/man5/core.5.html), [dmesg(1)](https://man7.org/linux/man-pages/man1/dmesg.1.html), [printk](https://docs.kernel.org/core-api/printk-basics.html). Windows: [PageHeap](https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/gflags-and-pageheap), [AddressSanitizer](https://learn.microsoft.com/en-us/cpp/sanitizers/asan), [`/RTC`](https://learn.microsoft.com/en-us/cpp/build/reference/rtc-run-time-error-checks), [Visual Studio debugger](https://learn.microsoft.com/en-us/visualstudio/debugger/what-is-debugging), [WinDbg](https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/), [dumps](https://learn.microsoft.com/en-us/windows/win32/wer/collecting-user-mode-dumps), [OutputDebugString](https://learn.microsoft.com/en-us/windows/win32/api/debugapi/nf-debugapi-outputdebugstringw).
