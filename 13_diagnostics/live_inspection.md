[← Home](../README.md) · [Diagnostics](README.md)

# Live Inspection — Looking Into a Guest From Outside

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE (exec 53.89) in QEMU, machine AmigaOne X5000 (e5500); the monitor and gdb parts apply to every QEMU machine

## Overview

When AmigaOS 4 runs in an emulator such as QEMU, the computer around it, the *host*, can look into the emulated machine, the *guest*, while it runs or hangs. The processor can be stopped between two instructions, the memory can be read, and no program in the guest has to cooperate. This guide shows how to do that with the monitor of QEMU, a Python script and the debugger gdb.

It helps most when the system hangs: the mouse pointer does not move, the Shell does not answer, and the serial log ends with a normal line. Every tool that runs *in* the system is useless then, because it needs the scheduler, the DOS and the console that may be the ones that hang.

From outside, one address is enough. ExecBase, the main structure of the kernel, leads to every task, its state, the signals it waits for, and its stack. Two sleeping tasks that wait for each other become visible in a minute. And the gdb of the host can stop in *your* program at a source line, which the native debugger does badly; see [Debugging Programs](../12_toolchain/debugging_programs.md).

The one difficulty is the address translation. Pointers in the lists are virtual, and QEMU's own commands know only the pages that the processor used recently, those in its TLB (translation lookaside buffer).

You should know what a task and a signal are ([Tasks and Scheduling](../03_exec/tasks_and_scheduling.md)). None of this works on a real board.

```mermaid
flowchart LR
    subgraph Host
        P["os4probe.py"] --> M["monitor socket"]
        G["gdb"] --> S["gdb stub, TCP"]
        R["os4run.py"] --> H["HTTP, port 8767"]
    end
    subgraph Guest
        M --> RAM["physical memory:<br/>ExecBase, page table"]
        S --> CPU["registers, breakpoints,<br/>virtual memory via TLB"]
        H --> A["Python agent:<br/>needs a working DOS"]
    end
```

---

## Outside or Inside

Each side sees what the other cannot:

| Question | From outside | From inside |
|---|---|---|
| System hangs | **yes** | no |
| Lists of exec | consistent, because everything stands still | need `Forbid()` or `Disable()` |
| Data of DOS, Intuition, graphics | only with knowledge of private structures | documented functions |
| Calling a function and watching the result | no | **yes** |
| Real hardware | no | yes |

For a hang on a real machine use the method in [Diagnosing Hangs](diagnosing_hangs.md), for a crash the [crash log](crash_logs.md).

---

## Prerequisites

- QEMU with a machine that runs AmigaOS 4. The public QEMU has `amigaone`, `pegasos1`, `pegasos2` and `sam460ex`; the examples here come from the `x5000` machine of a private project (x5000-emu).
- Start options for the two channels:

```sh
qemu-system-ppc64 ... \
    -monitor unix:monitor.sock,server=on,wait=off \
    -gdb tcp:127.0.0.1:1234
```

- Bind both to the local machine only. Whoever reaches them controls the guest, and the monitor can also write files on the host.
- Python 3 on the host, and `gdb` with support for PowerPC.

---

## Step 1: The Monitor

```sh
nc -U monitor.sock
```

| Command | Shows |
|---|---|
| `info status`, `stop`, `cont` | running or paused; pause; continue |
| `info registers`, `info cpus` | the current register set, the list of processors |
| `xp /4wx 0x4` | memory by **physical** address |
| `x /4wx 0x5D4C6E34` | memory by **virtual** address, if the page is in the TLB |
| `gva2gpa 0x5D4C6E34` | virtual to physical, with the same limit |
| `info tlb` | the entries of the TLB with rights |
| `info mtree -f` | which device answers at which physical address |
| `info pci`, `info qtree` | PCI devices, device tree of QEMU |
| `pmemsave ADDR SIZE "FILE"` | copies physical memory to a file on the host |
| `screendump FILE -f png` | the screen |

Be careful with `xp` on a device address. It is a real access, and reading some registers clears them.

`info registers` tells you where the processor was (shortened):

```text
NIP 0000000001808810   LR 0000000001808808 CTR 0000000001818c74 XER 0000000000000000 CPU#0
```

One dump says little. Take five, one second apart. If NIP is always in the same small range, you found either the idle loop, which is normal, or a busy loop. In the debug kernel 53.89 the idle task is at 0x0180880C to 0x01808810. For other addresses these rough ranges of the X5000 help: 0x018… to 0x01F… is Kickstart code, 0x02… Kickstart data, 0x5… to 0x6… heap and stacks, 0x7… programs and libraries from disk; the map is in [Address Map](../01_hardware/address_map.md).

### "Cannot access memory": The TLB Limit

`x` uses the translation that the emulated processor has at this moment, and the e5500 keeps only some hundred pages. A valid address can therefore be unreadable:

```text
(qemu) x /4wx 0x60857000
0000000060857000: Cannot access memory
```

The message does **not** mean that the address is invalid. It means that nobody used the page lately, and you have to look it up yourself.

### Translating by Hand

ExecSG on the X5000 keeps one flat table for all 2^20 pages at physical 0x01000000; the format is explained in [Virtual Memory and the Pager](../03_exec/virtual_memory_pager.md#the-page-table). For the address 0x5D4C6E34:

```text
entry = 0x01000000 + (0x5D4C6E34 >> 12) * 8 = 0x012EA630

(qemu) xp /2wx 0x12ea630
012ea630: 0x14a5e00f 0x00000000

word 0:  page 0x14A5E000, rights 0x0F (read and write)
word 1:  lowest bit 0 = valid; upper four bits 0 = address below 4 GiB
physical address = 0x14A5E000 + 0xE34 = 0x14A5EE34
```

<img src="assets/virtual_to_physical_walk.svg" width="800" alt="The digits 5D4C6 of the virtual address select a table entry that supplies the page 14A5E; the last three digits E34 pass unchanged into the physical address 14A5EE34">

*Only the first five digits are translated; the last three are the position inside the page and stay as they are.*

`gva2gpa` gave the same address while the page was in the TLB. The method is a property of this kernel and this machine. A Pegasos II or Sam460 has another MMU and another table: see [MMU](../17_powerpc/mmu.md).[^walk]

## Step 2: The Lists with os4probe.py

[os4probe.py](../tools/os4probe.py) does the translation for you: it stops the guest, copies the whole table once with `pmemsave`, reads the lists through it, and lets the guest run again.

```sh
python3 tools/os4probe.py monitor.sock tasks
python3 tools/os4probe.py monitor.sock interfaces
```

| Argument | List |
|---|---|
| `tasks` | the running task, `TaskReady`, `TaskWait`, with priority and state |
| `libraries`, `interfaces` | libraries with version and open count; the second with every interface and its size |
| `devices`, `resources`, `ports`, `semaphores` | the other public lists |
| `residents` | Kickstart modules in their order |
| `memory` | `MemList` |
| `all` | everything |

```text
ExecBase 022e7cb2  exec 53.89
== Tasks
6ffaa360  pri=-128 task     running   idle.task
5efcf480  pri=0    process  waiting   NotificationServer
6ff3a420  pri=1    task     waiting   compose.task
```

The way from nothing to a list of tasks is short. The guest has to stand still first, because lists change while somebody reads them, and a half-changed list leads to nonsense. The longword at physical address 4 is ExecBase. Each list head is at a fixed offset from it, for example `TaskWait` at 420 ([ExecBase and Structures](../03_exec/execbase_and_structures.md)), and from there the script follows `ln_Succ` until a node whose successor is 0. At the end it lets the guest continue, but only if it was running before.

**A task that is missing from the list is a finding.** `tasks` shows the running task, `TaskReady` and `TaskWait`, and a crashed or suspended task is in none of them ([Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md#hang-2-an-alert-under-a-lock)).

The script knows the X5000 only, because ExecBase at address 4 and the flat table are properties of its kernels. It reads the lists of exec 53.89, 54.30 and 54.57.[^probe] It cannot read device memory by virtual address, since it ignores the upper address bits in word 1 of the table. And it never writes: changing a list from outside while the kernel uses it would be a way to crash the guest. Remember that a stop of the guest is also a stop of its clock, which network connections and time measurements notice.

## Step 3: What Does a Task Wait For?

The class `Guest` of the script is a small library for your own questions. The picture shows the way that the program below takes through the memory of the guest, from the one fixed address to the return addresses on a stack:

<img src="assets/execbase_to_stack.svg" width="980" alt="Physical address 4 holds ExecBase; offset 420 of ExecBase is the list TaskWait; a task node has ln_Succ at 0, tc_SigWait at 22 and tc_SPReg at 54; the stack pointer leads to a frame whose first word points to the caller's frame, where offset 4 holds a return address">

*Four hops: address 4, a list head in ExecBase, the task, its stack. The numbers on the right are the two return addresses that the program prints for input.device.*[^hops]

This program prints the signals and the return addresses of a sleeping task:

```python
#!/usr/bin/env python3
"""taskstack.py SOCK NAME - signals and stack trace of a sleeping task."""
import os
import struct
import sys

sys.path.insert(0, os.environ.get('OS4_TOOLS', 'tools'))
import os4probe as probe


def backtrace(g, sp, low, high, limit=12):
    """Follow the back chain; the caller's frame holds the return address at +4."""
    while low <= sp < high and limit:
        nxt = g.u32(sp)
        if not sp < nxt < high:
            return
        yield g.u32(nxt + 4)
        sp, limit = nxt, limit - 1


def main():
    g = probe.Guest(sys.argv[1])            # stops the machine, reads the page table
    try:
        exec_base = struct.unpack('>I', g.raw(4, 4))[0]
        for queue in ('TaskReady', 'TaskWait'):
            for task, b in g.nodes(exec_base + probe.EB[queue], 92):
                if probe.name(g, b) != sys.argv[2]:
                    continue
                wait, recvd = struct.unpack_from('>II', b, 22)
                sp, low, high = struct.unpack_from('>III', b, 54)
                print('%08x %s, waits for %08x, received %08x, stack %d of %d used'
                      % (task, probe.STATE[b[15]], wait, recvd, high - sp, high - low))
                for lr in backtrace(g, sp, low, high):
                    print('   %08x' % lr)
    finally:
        g.close()                           # lets the machine run again


if __name__ == '__main__':
    main()
```

Every stack frame begins with a pointer to the frame above it. The return address of a function is not in its own frame but at offset 4 of its caller's frame; see [PowerPC ABI](../04_executables/ppc_abi.md). Output for two tasks:

```text
$ python3 taskstack.py monitor.sock input.device
6ff3a540 waiting, waits for 80000000, received 00000000, stack 304 of 65536 used
   019ca508
   01828fcc
$ python3 taskstack.py monitor.sock Workbench
60dc8ca0 waiting, waits for 80000000, received 00000100, stack 396 of 65528 used
   7fef6bc4
   7fef8ee0
   0197a908
   0186b268
   0186b2b0
   00000000
```

Begin with **`waits for`**, which is `tc_SigWait`. 0x80000000 is the highest allocated signal, usually a message port: the task is idle and waits for work. **0x00000010 alone** is `SIGF_SINGLE`: the task waits for a semaphore, a mutex or another short event and is in the middle of something.

The return addresses say in the middle of what. Those that begin with 0x018 or 0x019 lie in Kickstart modules, those with 0x7F in code from disk. Which module it is follows from the list of load addresses; [Reverse Engineering ELF Files](reverse_engineering_elf.md) shows how to get a name. The last frames of a process are always the same: the start code of DOS and exec.

If several tasks wait for 0x10, look for a circle. Each semaphore has an owner in `ss_Owner`, and that owner may be waiting itself. There is no list of all waiters outside the semaphore; the waiting task has a `SemaphoreRequest` on its stack. The complete case of one deadlock is in [Known Defects](known_defects.md).

## Step 4: gdb from the Host

The stub makes the host's gdb the debugger of the whole machine. Example program:

```c
#include <stdio.h>
#include <proto/dos.h>

static int total;

__attribute__((noinline)) int tick(int n)
{
    int square = n * n;
    total += square;
    return total;
}

int main(void)
{
    printf("tick is at %p, total at %p\n", tick, &total);
    fflush(stdout);
    for (int i = 1; i <= 60; i++) {
        IDOS->Delay(10);
        tick(i);
    }
    printf("total %d\n", total);
    return 0;
}
```

```sh
os4 ppc-amigaos-gcc -O1 -gdwarf-2 -fdebug-prefix-map=/work=. -o tick.debug tick.c
os4 ppc-amigaos-nm tick.debug | grep ' tick$'         # 01000500 T tick
```

The program prints `tick is at 0x7fbda520`. The loader has moved the code by 0x7FBDA520 − 0x01000500 = 0x7EBDA020. Tell gdb this number, while the program runs:

```text
$ gdb
(gdb) symbol-file tick.debug -o 0x7ebda020
(gdb) target remote 127.0.0.1:1234
(gdb) hbreak tick if n == 40
(gdb) continue

Thread 1 hit Breakpoint 1, tick (n=n@entry=40) at tick.c:9
9	    total += square;
(gdb) bt
#0  tick (n=n@entry=40) at tick.c:9
#1  0x000000007fbda59c in main () at tick.c:19
(gdb) delete
(gdb) detach
```

`next`, `stepi`, `info locals` and `x/5i $pc` worked too, and after `detach` the program ended with the correct result. All of it with DWARF information, which the native gdb misreads.[^gdb]

The order of the commands matters. Load the symbols before `target remote`, and do not set the architecture by hand: with `set architecture powerpc:common64` before it, gdb refused the 32-bit file with `Architecture of file not recognized`. The file tells gdb the byte order.

**One offset fits only the code.** The loader places data in another area, so `print total` gave a wrong number: gdb looked at the data address moved by the code's offset. Read the address from the program or from the instructions; `lis r9,...` / `lwz r10,...(r9)` contain the final address. The load address was the same in several runs here, but nothing guarantees it. Read it anew.

**A breakpoint is an address, not a program.** All programs share one address space, so a breakpoint in a library stops for every caller. Test the task: `ThisTask` in ExecBase, or a condition on an argument as above. While you look, the whole machine stands still, with clock, network and mouse. Delete the breakpoints before `detach`.

Memory outside the TLB cannot be read here either: `Cannot access memory at address 0x5d4c0000`. The page that the current instruction needs is there after `stepi`.

**Without a symbol file** the opposite rule holds. gdb assumed little-endian, showed `pc 0x8a59c0100000000`, and did not recognize its own breakpoint. Set both values first. Here the address is a return address of input.device from step 3:

```text
(gdb) set endian big
(gdb) set architecture powerpc:common64
(gdb) target remote 127.0.0.1:1234
(gdb) hbreak *0x019ca508
(gdb) continue
Thread 1 hit Breakpoint 1, 0x00000000019ca508 in ?? ()
```

## Step 5: Running Something Inside

If DOS still works, use the system itself. [os4run.py](../tools/os4run.py) compiles and starts a program in the guest and brings the output back; set-up in [Cross Compiling](../12_toolchain/cross_compiling.md#step-3-run-it-in-a-guest). [Outside or Inside](#outside-or-inside) says when this is the better way. A typical use of both: run a test program inside, then look from outside why it does not end.

---

## A Procedure for a Hung Guest

```mermaid
flowchart TB
    S["screendump"] --> Q1{"Requester or<br/>crash window?"}
    Q1 -->|"yes"| A1["It waits for an answer:<br/>not a hang"]
    Q1 -->|"no"| Q2{"Serial log ends with<br/>a crash report?"}
    Q2 -->|"yes"| A2["Read the report"]
    Q2 -->|"no"| Q3{"'info registers' five times:<br/>NIP in one loop<br/>outside idle?"}
    Q3 -->|"yes"| A3["A program or driver<br/>runs without end"]
    Q3 -->|"no"| Q4{"os4probe.py tasks:<br/>is a task missing?"}
    Q4 -->|"yes"| A4["It crashed or was suspended:<br/>the serial log names it"]
    Q4 -->|"no"| Q5{"taskstack.py: who<br/>waits for 0x10?"}
    Q5 -->|"one or more tasks"| A5["Follow ss_Owner from semaphore<br/>to semaphore: a circle<br/>is a deadlock"]
    Q5 -->|"nobody"| A6["The tasks wait for work:<br/>read their return addresses"]
```

The same as a list, with the commands:

1. `screendump`. A requester or crash window may simply wait for an answer.
2. The end of the serial log: a crash report? [Crash Logs](crash_logs.md).
3. `info registers`, five times. Always the same loop outside idle: a program or driver runs without end.
4. `os4probe.py ... tasks`. Look first for a task that is **missing**: a crashed or suspended task is in neither list, and the serial log names it.
5. `taskstack.py` for `input.device`, `Workbench` and your program. Who waits for 0x10?
6. Follow the owners of the semaphores.
7. Only now restart. Everything above is gone afterwards.

## Best Practices

1. Stop the guest before you read a list, and let it continue afterwards.
2. Write down the kernel version with every address.
3. Translate an address through the page table when a command cannot read it.
4. Take several samples of the registers, never one.
5. Read the load address of a program anew in each run.
6. Delete all breakpoints before `detach`.
7. Bind the monitor and the gdb stub to the local machine only.
8. Do not write into the guest unless you intend to restart it.

## Troubleshooting

| Symptom | Cause | Cure |
|---|---|---|
| `Cannot access memory` in monitor or gdb | page not in the TLB | translate with the table, use `xp`; or `os4probe.py` |
| `os4probe.py` waits at the start | the monitor socket serves one client at a time; it continues when the first one has left | close the other one |
| Guest stays frozen after an interrupted script | `cont` was never sent | `cont` in the monitor |
| gdb: `Architecture of file not recognized` | architecture was set before a 32-bit file was loaded | load the file first, set nothing |
| gdb: absurd addresses such as 0x8a59c0100000000 | no file loaded, wrong byte order | `set endian big`, `set architecture powerpc:common64` |
| Breakpoint never hits | wrong offset, or the program was loaded again at another address | print the address of a function, calculate again |
| Registers show the idle loop although a program hangs | the program sleeps | look at its stack, not at the processor |
| Names of tasks are "Background CLI" | program was started with `Run` or by a script | look at the return addresses instead |

## Compared with Linux

| Subject[^complive] | Linux | AmigaOS 4 |
|---|---|---|
| Page table | one for each process | one table and one address space; a pointer means the same in every task |
| States in `ps` | several kinds of waiting | a task that waits in `DoIO()` and one that waits for a message look the same; only the signal mask and the stack tell the difference |
| `info threads` in gdb | the threads of the program | the two processors, not the tasks |
| Breakpoint in a library | belongs to one process | stops for every caller |

## References

- [QEMU: Amiga NG machines](https://www.qemu.org/docs/master/system/ppc/amigang.html), [monitor](https://www.qemu.org/docs/master/system/monitor.html), [gdb](https://www.qemu.org/docs/master/system/gdb.html)
- x5000-emu, `docs/debugging-boot.md` §7, §8, §10.9; `docs/os4-internals.md` §2.2, §7
- SDK 54.25: `exec/execbase.h`, `exec/tasks.h`, `exec/semaphores.h`
- [os4probe.py](../tools/os4probe.py), [os4run.py](../tools/os4run.py), [description of the tools](../tools/README.md)

## See Also

- [Crash Logs](crash_logs.md)
- [Kernel Debug Output](kernel_debug_output.md)
- [Known Defects](known_defects.md): a deadlock found this way
- [Reverse Engineering ELF Files](reverse_engineering_elf.md)
- [ExecBase and Structures](../03_exec/execbase_and_structures.md)
- [Virtual Memory and the Pager](../03_exec/virtual_memory_pager.md)
- [Debugging Programs](../12_toolchain/debugging_programs.md)

[^walk]: Numbers from the emulated X5000 with exec 53.89; the meaning of the bits comes from the TLB miss handler of the kernel, see [The Page Table](../03_exec/virtual_memory_pager.md#the-page-table).
[^hops]: Offsets from `exec/execbase.h` and `exec/tasks.h` of the SDK, as `os4probe.py` uses them; the addresses are those of the outputs on this page, exec 53.89 on the emulated X5000.
[^gdb]: GDB 18.1 as built by Homebrew, on the emulated X5000. A conditional breakpoint in a script failed on a guest with two processor cores in an earlier test (x5000-emu, `docs/debugging-boot.md` §8.1); here it worked with two cores.
[^probe]: Emulated X5000 with exec 53.89; `os4probe.py` was also tried with 54.30 and 54.57.
[^complive]: Linux: [fork(2)](https://man7.org/linux/man-pages/man2/fork.2.html) for the page tables, [ps(1)](https://man7.org/linux/man-pages/man1/ps.1.html), [GDB, threads](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Threads.html), [mmap(2)](https://man7.org/linux/man-pages/man2/mmap.2.html) (`MAP_PRIVATE`) and a [note on breakpoints for all processes](https://lwn.net/Articles/469769/), which GDB does not have by itself.
