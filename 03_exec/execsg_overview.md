[← Home](../README.md) · [Exec](README.md)

# ExecSG Overview — Kernel Layers, User Mode, What Is Protected

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (exec 53.x); differences in 54.x are marked

## Overview

ExecSG is the kernel of AmigaOS 4: the first part of the system that runs, and the part that every other one builds on. It hands out memory, decides which task runs next, carries messages and signals between tasks, opens libraries and takes the interrupts of the hardware. The name stands for "exec second generation", because the kernel of the older AmigaOS was called exec.

To a program the kernel looks like a library. It is named exec.library, and its functions are called through the pointer `IExec`, for example `IExec->AllocVecTags()` for a block of memory. The startup code of a C program sets this pointer before `main()` begins.

This article shows what the kernel consists of, with which rights its code runs, and what it protects. The last point surprises most newcomers. ExecSG uses the Memory Management Unit (MMU) of the processor, with a page table, read-only code and non-executable data. Yet it gives no program an address space of its own: programs, libraries, drivers and the kernel's own data share one, and most of it is writable for everybody.[^shared]

So a program that stores through a NULL pointer is stopped at once, while the same program can overwrite the jump table of exec.library and nothing stops it. When a task faults, the kernel suspends that task and the rest goes on. When a task writes to a valid but wrong address, the write goes through, whoever owns the memory.

In return, calling exec is cheap. Most of it runs in the context of the caller, in user mode, as an ordinary function call, with no system call to pay for.

You should be able to read C. Terms that this article only touches have articles of their own: [tasks](tasks_and_scheduling.md), [interfaces](libraries_and_interfaces.md) and [memory types](memory.md). The processor side, with user mode, supervisor mode and exceptions, is in [Exceptions and Privilege](../17_powerpc/exceptions_and_privilege.md).

---

## Basic Use

```c fragment
struct Task *me = IExec->FindTask(NULL);        /* who am I? */
uint32 bytes = IExec->AvailMem(MEMF_ANY);       /* free memory */

printf("task %s, %lu bytes free\n", me->tc_Node.ln_Name, (unsigned long)bytes);
```

These are two ordinary calls through `IExec`; nothing has to be opened first. The services of the kernel, with the function that you will meet first and the article that explains it:

| Service | First function | Article |
|---|---|---|
| Memory | `AllocVecTags()` | [Memory](memory.md) |
| Tasks and priorities | `CreateTaskTags()` | [Tasks and Scheduling](tasks_and_scheduling.md) |
| Signals, ports, messages | `Wait()`, `PutMsg()` | [Messages and Signals](messages_and_signals.md) |
| Locks | `MutexObtain()`, `ObtainSemaphore()` | [Synchronization](synchronization.md) |
| Libraries and interfaces | `OpenLibrary()`, `GetInterface()` | [Libraries and Interfaces](libraries_and_interfaces.md) |
| Devices | `OpenDevice()`, `DoIO()` | [Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md) |
| Interrupts, traps | `AddIntServer()` | [Interrupts and Exceptions](interrupts_and_exceptions.md) |
| Kernel objects of every kind | `AllocSysObjectTags()` | [Memory](memory.md) |

---

## From exec 3.x to ExecSG

AmigaOS 3.x had an exec.library too, written for the 68k processors. It did not use a Memory Management Unit. Tasks, signals and messages behave as they did there. The machinery behind them does not carry over, above all the jump tables with negative offsets and the habit of reading `ExecBase` directly.

| Area | exec in AmigaOS 3.x | ExecSG in OS 4 |
|---|---|---|
| Calls | jump table below the library base, base in `A6` | table of function pointers in an [interface](libraries_and_interfaces.md) |
| Memory | a list of memory regions, each with its free blocks | virtual areas, page allocator, slab caches |
| Memory type | hardware property (`MEMF_CHIP`, `MEMF_FAST`) | intended use (`MEMF_SHARED`, `MEMF_PRIVATE`, `MEMF_EXECUTABLE`) |
| Task private data | `struct Task` | `struct Task` plus a private extension that "must *NOT* be accessed" |
| Nesting counters | `IDNestCnt`, `TDNestCnt` in ExecBase | fields are marked `FieldIsObsolete` |
| CPU type | `AttnFlags` | `GetCPUInfoTags()` |
| Objects | `CreateMsgPort()`, `CreateIORequest()`, structures on the stack | `AllocSysObjectTags()` |
| Library creation | `MakeLibrary()` | `CreateLibraryTags()` |

The right column is what new code uses.[^replaced]

The shared address space was kept for compatibility. Programs of 3.x work by passing pointers between tasks: messages, libraries, screens and I/O requests are shared structures, and a private address space would break every one of these contracts. So OS 4 kept the shared space and used the MMU for other things: virtual allocation, guard pages, write-protected code.

---

## The Layers Inside One File

The file `Kickstart/kernel` contains more than exec.library. Its debug version betrays the internal borders, because it starts each log line with the name of the function that wrote it.[^layers]

- `HAL_...` is the hardware abstraction layer: exception vectors, the interrupt controller, the decrementer, task contexts, and the instructions for caches and TLB (Translation Lookaside Buffer). `HAL_SetupMMU`, `HAL_InitInterruptController` and `HAL_InitTaskContext` all appear in the boot log.
- `_impl_...` is exec as programs know it: `_impl_AddTask`, `_impl_OpenLibrary`, `_impl_CreateLibrary`. These are the functions behind the `main` interface.
- `_mmu_...` implements the `mmu` interface: `MapMemory()`, `SetMemoryAttrs()` and friends.
- Below them are slab caches, the page allocator and the pagers. They have no public names; their entry points sit in the `main` interface as `Private...` vectors.

```mermaid
flowchart TB
    APP["Program, library or driver<br/>user mode"]
    subgraph IFACES["Interfaces exported by exec.library 53.89"]
        MAIN["main v1<br/>250 methods"]
        MMUI["mmu v1<br/>supervisor callers only"]
        DBG["debug v1"]
    end
    subgraph KERNEL["Kickstart/kernel"]
        IMPL["Tasks, signals, messages,<br/>semaphores, libraries"]
        MEM["VM areas, slab caches,<br/>item pools"]
        PAGE["Page allocator and pagers"]
        HAL["HAL: exceptions, contexts,<br/>decrementer, TLB, caches"]
    end
    HW["PowerPC core and interrupt controller"]
    APP --> MAIN
    APP --> DBG
    APP -.->|"after SuperState()"| MMUI
    MAIN --> IMPL
    MAIN --> MEM
    MMUI --> HAL
    IMPL --> HAL
    MEM --> PAGE --> HAL --> HW
```

The `main` interface grows with every generation of the kernel, and the header can be ahead of yours. SDK 54.25 declares 268 vectors; exec 53.89 provides 250 of them, 54.30 provides 262, and only 54.57 has all 268.[^vectors] A program that calls one of the last 18 on exec 53.89 jumps to whatever lies behind the table. The [Interface Catalog](../15_references/interface_catalog.md) lists them and shows the run-time check.

`Kickstart/kernel` is one of about fifty files. The other Kickstart modules, such as dos.library or the graphics drivers, are separate ELF files that the loader links into the same region: see [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md).

---

## Privilege: Where Exec Runs

PowerPC has two privilege levels. In user mode ("problem state") the processor refuses instructions that touch the MMU, the interrupt enable bit or most special registers. In supervisor mode everything is allowed.

A normal exec call does not change the level. Stop the machine in the middle of an exec function, and the program counter is inside the kernel while the Machine State Register still says user mode.[^msr] So `AllocVecTags()`, `Signal()` and `OpenLibrary()` run on the stack of the calling task, with its priority and with no rights beyond its own. For this to work, the kernel's structures must be writable from user mode, and they are. That is the price of cheap calls.

Supervisor mode is entered in two ways. One is an exception: an interrupt, a decrementer tick, a TLB miss, a page fault. The other is to ask. `SuperState()` switches the caller to supervisor mode and returns a value for `UserState()`; since V50 both modes share one stack, so the 3.x swap of stack pointers is gone. `Supervisor()` calls a single function in supervisor mode and passes it an `IExec` pointer.[^super]

The three cases side by side. Only in the second does the program not choose the moment:

```mermaid
sequenceDiagram
    participant P as Program, user mode
    participant X as exec function
    participant H as HAL, supervisor mode
    Note over P,X: 1. A normal call
    P->>X: IExec->AllocVecTags()
    Note over X: user mode, stack and priority of the caller
    X-->>P: result
    Note over P,H: 2. An exception: interrupt, decrementer tick, TLB miss, page fault
    P->>H: the processor switches to supervisor mode
    H-->>P: return from the exception, user mode again
    Note over P,X: 3. On request
    P->>X: SuperState()
    Note over P: supervisor mode, same stack
    P->>X: UserState(old)
    Note over P: user mode
```

`SuperState()` asks for no permission, and any program can call it, as the example below does. User mode on OS 4 is a guard against accidents, not a security border.

### Who Runs My Code

The rule also works against you. A hook (a structure with a function pointer that you give to the system as a callback, see the [Glossary](../00_overview/glossary.md)), a handler or a device function that you hand to the system runs in the context of whoever calls it. That is seldom your own task, and code that waits there stops more than your program.

That rule is all a first reader needs from this section. The picture and the list below are a reference for the day you write one of these callbacks; each entry links the article that introduces the term.

<img src="assets/who_runs_my_code.svg" width="980" alt="Ten kinds of callbacks in three groups, interrupt context, a foreign task and your own task, each with the context it runs in, the processor mode, whether it may wait or call DOS, and what stands still if it blocks">

*Look at the last column before you write a hook: it says who stands still when your code blocks.*[^callbacks]

- **Interrupt context.** Interrupt servers, soft interrupts and trap handlers run in supervisor mode with interrupts off; servers have a stack of their own ([Interrupts and Exceptions](interrupts_and_exceptions.md)). A `PlayerFunc` of AHI, the audio system, is called from a soft interrupt of the sound driver, except by a few drivers that mix in a task ([AHI](../09_devices/ahi_audio.md#the-path-of-a-sample)).
- **input.device**, a task with priority 20 and not a process. It runs every input handler ([Input Path](../08_gui/input_path.md#the-handler-chain)) and the methods of a BOOPSI gadget (an object of Intuition's class system) at a click and, depending on the class, at a resize ([BOOPSI](../08_gui/boopsi_on_ppc.md#which-task-runs-your-method)). A method that waits there stops keyboard and mouse.
- **`dos_filedir_notify`**, a process with priority 5, with FE Update 3 priority 4 ([System Processes](system_processes.md#update-3)). It calls the hooks of `NRF_CALL_HOOK` and serves all programs, so a slow hook holds up everybody's notifications ([File Notification](../05_dos/file_notification.md#signal-message-or-hook), [DOS Internals](../05_dos/dos_internals.md)).
- **The caller.** `BeginIO()` of a device runs in the task that sends the request, because exec passes the request directly to the device. That caller may be an interrupt, so queue the work and return ([Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md#1-waiting-in-beginio)). The functions of a vector-port file system run in the calling process, on its stack. Many callers can be inside at once, so these functions do take locks ([Handlers and File Systems](../05_dos/handlers_and_filesystems.md#way-2-vector-ports)).
- **Your own task.** Only a task exception runs there, in user mode and on your stack, but between any two instructions. Whether it may wait or call DOS is not documented; not tested here. Set a flag and return.

---

## What Is Protected and What Is Not

Rights are kept per 4 KiB page. There is one page table for the whole system, so a page has the same rights for every task; [Virtual Memory and Pager](virtual_memory_pager.md) describes the format. On the X5000 with exec 53.89 the map looks like this:[^rights]

| Memory | User mode may | Effect |
|---|---|---|
| Page 0 (NULL pointers) | nothing, and neither may supervisor code | a store to `0x0000000C` inside the kernel raised a DSI exception (data storage interrupt), "Page not found in hash table". The X5000 has no hash table; the kernel keeps the wording of the older processors, see [MMU](../17_powerpc/mmu.md#the-page-table-and-the-miss-handler) |
| Kernel and Kickstart code, `0x018xxxxx` | read, execute | the kernel text cannot be patched by a stray store. The page table says read-only; the execute right comes from fixed 4 MiB TLB entries |
| Kernel data with ExecBase, `0x022xxxxx` | **read, write** | a wild store can corrupt any system list. The Kickstart constants from `0x02000000` on are writable too, although their page table entries say read-only: see [Kernel Cold Start](../02_boot/kernel_coldstart.md#3-mmu-code-is-protected-data-is-not) |
| The `IExec` function table | **read, write** | a wild store can redirect a system call |
| The page table, `0x01000000` | nothing on this machine; read on some others | only supervisor code changes mappings |
| Program code, `0x7xxxxxxx` | read, execute | self-modifying code fails |
| Program constants (`.rodata`) | read | writing to a string literal faults |
| Heap, all tasks | **read, write** | no protection between programs |
| Heap, execution | not allowed | generated code needs `MEMF_EXECUTABLE` |
| Lowest pages below a process stack | nothing | an overflow is caught; see [Tasks and Scheduling](tasks_and_scheduling.md) for the exceptions |

Whether a program can read the page table depends on the machine. On the X5000 with exec 53.89 and 54.30 the table entry (0x07) would allow it, but a TLB1 entry for the supervisor only covers the range, and the read raises a DSI exception. 54.57 opens that entry for reading. On the Pegasos II, the Sam460ex and Classic a program could read the table; see [MMU](../17_powerpc/mmu.md#tlb1-what-is-mapped-for-good).

Do not expect more from `MEMF_PRIVATE` than the table gives. Its autodoc (the function reference of the SDK, see [SDK Layout](../12_toolchain/sdk_layout.md#documentation)) promises memory that "will not be visible to any other address space", and `exec/memory.h` says "only _visible_ to the allocator task". Yet a private block comes from the same heap as a shared one, with the same page rights, in every version we looked at. The flag states an intention that a later kernel may enforce; [Memory](memory.md#why-private-memory-is-not-private) has the details.

The table of function pointers is a similar case. `SetMethod()` is the only supported way to change it, and `IFLF_PROTECTED` makes `SetMethod()` fail, but the flag does not write-protect the page.[^private]

### When a Task Crashes

1. The processor raises an exception and the kernel saves the context of the task.
2. If the task has installed a trap handler, it is called. Otherwise the default handler runs. The debug kernel logs `[HAL_DfltTrapHandler] *** Warning: Fatal exception in task ...`.
3. The task is suspended, not removed. The log line is `[HAL_SuspendTaskWithUpdate] Suspending 0x5996C640 with state=2, DAR=0x0000000C, at IP=0x01871F50`.
4. A process called `reaper.task` (the "Grim Reaper") reports the crash: registers, stack trace with module names, and disassembly.[^crash]

Everything the task held stays held: memory, locks, windows and open files. A semaphore obtained before the crash is never released, and tasks that need it wait forever. If the fault happened inside an exec call, the locks may be the kernel's own. We believe that this is why one crashed program sometimes freezes the desktop some seconds later.[^freeze]

---

## Complete Example: Ask the Kernel What It Protects

The program prints the CPU, the exec version, and the page rights of six addresses. `GetMemoryAttrs()` needs supervisor mode, so the call is wrapped in `SuperState()`. `IExec` is set up by the C startup code.

```c
#include <stdio.h>

#include <exec/exec.h>
#include <exec/exectags.h>
#include <proto/exec.h>

static const char constant[] = "read-only data";
static int variable = 1;

static uint32 page_attrs(struct MMUIFace *IMMU, CONST_APTR address)
{
    APTR old = IExec->SuperState();
    uint32 attrs = IMMU->GetMemoryAttrs((APTR)address, 0);

    if (old != NULL)            /* NULL: we were in supervisor mode already */
        IExec->UserState(old);
    return attrs;
}

static void show(struct MMUIFace *IMMU, const char *what, CONST_APTR address)
{
    uint32 attrs = page_attrs(IMMU, address);
    const char *rights;

    if (attrs & MEMATTRF_NOT_MAPPED)    /* the other bits mean nothing then */
        rights = "not in the page table";
    else switch (attrs & MEMATTRF_RW_MASK) {
    case MEMATTRF_SUPER_RW:         rights = "user none";       break;
    case MEMATTRF_SUPER_RW_USER_RO: rights = "user read";       break;
    case MEMATTRF_SUPER_RW_USER_RW: rights = "user read/write"; break;
    default:                        rights = "all read-only";   break;
    }
    printf("%-18s %p  0x%03lx  %s%s\n", what, address, (unsigned long)attrs,
           rights, (attrs & MEMATTRF_EXECUTE) ? ", execute" : "");
}

int main(void)
{
    struct Library *ExecLib = (struct Library *)SysBase;
    struct MMUIFace *IMMU;
    CONST_STRPTR model = NULL;
    APTR block;

    IExec->GetCPUInfoTags(GCIT_ModelString, &model, TAG_DONE);
    printf("CPU %s, exec %u.%u\n", model != NULL ? model : "unknown",
           ExecLib->lib_Version, ExecLib->lib_Revision);

    IMMU = (struct MMUIFace *)IExec->GetInterface(ExecLib, "mmu", 1, NULL);
    if (IMMU == NULL)
        return 20;

    block = IExec->AllocVecTags(4096, AVT_Type, MEMF_PRIVATE, TAG_DONE);

    show(IMMU, "ExecBase", SysBase);
    show(IMMU, "IExec table", IExec);
    show(IMMU, "function main()", (CONST_APTR)main);
    show(IMMU, "constant", constant);
    show(IMMU, "variable", &variable);
    if (block != NULL)
        show(IMMU, "private block", block);

    IExec->FreeVec(block);
    IExec->DropInterface((struct Interface *)IMMU);
    return 0;
}
```

On the emulated X5000 it prints:

```text
CPU Freescale P50XX (E5500 core), exec 53.89
ExecBase           0x22e7cb2  0x080  user read/write
IExec table        0x21828d4  0x080  user read/write
function main()    0x7fbd963c  0x2c0  all read-only, execute
constant           0x57230124  0x0c0  all read-only
variable           0x5c8fb670  0x080  user read/write
private block      0x58612000  0x080  user read/write
```

The interesting lines are the first two: the kernel's root structure and its jump table are as writable as the program's own variable.

Be careful with the answer for addresses that have no page table entry. exec 53.89 returns 0 for them and does not set `MEMATTRF_NOT_MAPPED`, so the program would print "user none" ([Virtual Memory and Pager](virtual_memory_pager.md#the-mmu-interface)). Newer versions do set the flag, and it says less than its name. On the Sam460ex with exec 54.30 the first two lines read `0x400`, `MEMATTRF_NOT_MAPPED`, although a program can read both addresses. "Not mapped" means "not in the page table", not "not accessible".[^example]

---

## Which Way to Use for Which Task

| You want to | Use | Avoid |
|---|---|---|
| Find a library, port, task | `OpenLibrary()`, `FindPort()`, `FindTask()` | walking `SysBase` lists |
| Read the CPU type | `GetCPUInfoTags()` | `SysBase->AttnFlags`, reading processor registers |
| Protect data shared between your tasks | a mutex or `SignalSemaphore` | `Forbid()`: exec functions may break it by waiting, and it stops every other task |
| Generate code | `MEMF_EXECUTABLE` and `CacheClearE()` | executing from the heap |
| Access a PCI device | the PCI interface of expansion.library | the `mmu` interface; its autodoc calls the functions extremely dangerous |
| Patch a system function | first a notification or hook, see [Patching System Functions](patching_system_functions.md#what-replaces-a-setfunction-patch); `SetMethod()` as a last resort | writing into the table |

---

## Best Practices

1. Use functions, never the fields of ExecBase or the lists behind them.
2. Compare the version of the kernel with the version in the autodoc before you call anything newer than V50.
3. Create system objects with `AllocSysObjectTags()`.
4. Check every pointer and every size that comes from another task.
5. Ask in which context your callback runs before you wait or call DOS in it.
6. Stay in user mode. Enter supervisor mode only in drivers and diagnostic tools, and leave it at once.
7. Restart the machine after a crash inside a system call before you trust the next test.

---

## Pitfalls

### 1. Treating User Mode as a Security Border

```c fragment
/* Wrong: "only my own tasks can reach this port, so the message is good." */
memcpy(buffer, msg->data, msg->length);
```

Any task can enter supervisor mode with one call, and any task can write to ExecBase. Do not build a design on the idea that a program "cannot reach" another program's memory. Validate data that comes from another task as you would in a single process with many threads:

```c fragment
/* Right: my own structure, but I still check what it says. */
if (msg->data != NULL && msg->length <= sizeof(buffer))
    memcpy(buffer, msg->data, msg->length);
```

### 2. Reading Private Kernel State

```c fragment
/* Wrong: obsolete fields, and the value is not what 3.x programmers expect. */
if (((struct ExecBase *)SysBase)->TDNestCnt >= 0)
    in_forbid = TRUE;
```

The header marks these fields obsolete. Code that must know whether it runs under `Forbid()` has a design problem: pass the information as an argument instead. The right way is a parameter, `static void refill(struct Pool *pool, BOOL may_wait)`. If you cannot avoid the question, `GetSystemInfoTags()` with `GSITAG_SchedulerState` answers it from V54.27 on.[^state]

### 3. Assuming That the Kernel Is as New as the SDK

```c fragment
/* Wrong on exec 53.89: the header knows the method, the kernel does not. */
IExec->GetSystemInfoTags(TAG_DONE);
```

The headers belong to SDK 54.25, while an X5000 with FE Update 1 runs exec 53.89. Check `lib_Version` and `lib_Revision` before calling anything whose autodoc states a version above V50:

```c fragment
/* Excerpt: SysBase and IExec come from the startup code. */
if (LIB_IS_AT_LEAST((struct Library *)SysBase, 54, 27)) {
    /* GetSystemInfoTags() exists */
}
```

### 4. Expecting a Process as on Linux

There is no `fork()` with copied memory and no page table per process; a "process" is a task with DOS data attached. Exit does not free memory allocated with `AllocVecTags()`, and the system does not guarantee to clean up after you. Because there is no system call boundary, a bad pointer passed to exec crashes inside exec, in your task, possibly while your task holds a kernel lock.

---

## Compared with Other Systems

| System | Address space | How a program calls the kernel | A bad pointer in one program |
|---|---|---|---|
| **AmigaOS 4** | one for all, with page rights | function call through an interface, in user mode | faults if the page forbids the access; otherwise damages others |
| AmigaOS 3.x | one for all, physical, no protection | jump table below the base in `A6` | damages others, or the system |
| MorphOS | one for all Amiga programs | jump table below the library base | can damage others |
| AROS | – | jump table below the library base | can damage others |
| Mac OS 9 | one for all, cooperative multitasking | shared libraries for PowerPC code, trap instructions for 68k code | can damage others |
| Linux, Windows NT, macOS | one per process | system call with a change of privilege | ends that process only |

A dash means that we found no public statement.[^others]

| In ExecSG | You may know it as | Where the comparison ends |
|---|---|---|
| all programs in one address space | the threads of one process | the threads here come from different programs, and nobody ends them together |
| `IExec` | the vDSO of Linux, kernel functions that run in user mode | nearly all of exec works this way, and its data are writable |
| HAL | the hardware abstraction layer of Windows NT | linked into the kernel file, not a module of its own |
| `reaper.task` | crash reporter, `systemd-coredump` | the crashed task is still there and can be continued |

What the design gains and what it costs:

| Gain | Cost |
|---|---|
| Messages carry pointers, nothing is copied between programs | a wrong pointer reaches every program |
| No change of privilege for most calls | the structures of the kernel must be writable for everybody |
| Old programs with shared structures still work | memory protection for each program cannot be added without breaking them |

---

## FAQ

**Does AmigaOS 4 have memory protection?** In part. Code, constants, page 0 and guard pages are protected; the data of programs and of the kernel are not. See [What Is Protected and What Is Not](#what-is-protected-and-what-is-not).

**Does exec use a second processor core?** exec 53.89 does not. For the 54.x kernels we do not know, see [Multiple Cores](tasks_and_scheduling.md#multiple-cores).

**Where does `IExec` come from?** The startup code of the C library takes it from ExecBase, which a program receives at its start. See [Where the First Pointer Comes From](libraries_and_interfaces.md#where-the-first-pointer-comes-from).

---

## References

- SDK 54.25: `exec/interfaces.h`, `exec/execbase.h`, `exec/tasks.h`, `exec/memory.h`, `interfaces/exec.h`
- SDK 54.25 autodocs: `exec.doc` (`SuperState`, `Supervisor`, `GetCPUInfo`, `GetSystemInfo`, `AllocVecTagList`, `AllocSysObject`, `CreateLibrary`)
- x5000-emu, `docs/os4-internals.md` §1–2 (layers, address map), `docs/os4-defects.md` (kernel defects)

## See Also

- [Libraries and Interfaces](libraries_and_interfaces.md)
- [Lists and Nodes](lists_and_nodes.md)
- [Patching System Functions](patching_system_functions.md)
- [Memory](memory.md)
- [Virtual Memory and Pager](virtual_memory_pager.md)
- [Tasks and Scheduling](tasks_and_scheduling.md)
- [From Power-On to Workbench](../02_boot/boot_overview.md)
- [Interface Catalog](../15_references/interface_catalog.md)
- [Kernel and DOS History](../16_updates/kernel_dos_history.md), for what changed inside exec 54.x

[^shared]: Page table and page attributes read on the emulated X5000, exec 53.89.
[^replaced]: Headers `exec/interfaces.h`, `exec/memory.h`, `exec/tasks.h`, `exec/execbase.h`; autodocs `exec.doc/AllocVecTagList`, `GetCPUInfo`, `AllocSysObject`, `CreateLibrary`. The memory layers come from the disassembly of the 53.89 debug kernel and from the area list of a running system. The column for 3.x: [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2), the headers of the same names and `exec.doc`, and the ROM Kernel Reference Manual on [memory](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node02A6.html).
[^layers]: Serial log of the 53.89 debug kernel at debug level 7; the `Private...` vectors from the disassembly of `kernel.debug` 53.89 and x5000-emu, `docs/os4-internals.md` §2.
[^vectors]: Counted in `interfaces/exec.h` and measured from the interface size on the running systems.
[^msr]: The register read `0x0002F030`, with the problem-state bit set. Emulated X5000 stopped inside exec functions, exec 53.89.
[^super]: `exec.doc/SuperState` and `exec.doc/Supervisor`.
[^callbacks]: Compiled from the articles linked in the list, which name machines and versions. Supervisor or user mode was measured for interrupt code and for the task exception; that all other callbacks in a task run in user mode is our conclusion. For `BeginIO()` see `exec.doc/BeginIO`, for vector ports `dos.dospackets.doc`; the drivers that mix in a task and the chain of input handlers were read in disassemblies.
[^rights]: Measured with `GetMemoryAttrs()` and by reading the page table on the emulated X5000, debug kernel 53.89. The fixed TLB entries: x5000-emu, `docs/os4-internals.md` §2.1. The opened entry of 54.57 was read in the disassembly. On the emulated Pegasos II, Sam460ex and Classic only the right to execute and the access to a few fixed addresses were tested; their page tables differ, see [MMU](../17_powerpc/mmu.md).
[^private]: `exec.doc/AllocVecTagList` and `exec/memory.h`; private and shared blocks compared on exec 53.89, 54.30 and 54.57. `IFLF_PROTECTED`: disassembly of exec 53.89, and the attributes of the page.
[^crash]: Log lines of the 53.89 debug kernel after a provoked crash.
[^freeze]: Our conclusion from the shared structures and from the lock analysis in x5000-emu, `docs/os4-defects.md`.
[^example]: Run on the emulated X5000 with exec 53.89 and 54.30, and with 54.30 on the emulated Pegasos II (same rights) and Sam460ex.
[^state]: Header `exec/execbase.h`, autodoc `exec.doc/GetSystemInfo`.
[^others]: AmigaOS 3.x: ROM Kernel Reference Manual on [missing memory protection](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node000C.html) and [library calls](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node0290.html). MorphOS: [developer manual](https://archive.org/download/morphos-3.17/morphos-3.17.iso/Docs%2FMorphOS-dev.pdf), where all Amiga programs run inside one task of the microkernel, and [`exec/libraries.h`](https://morphos-team.net/sdk/includes/exec/libraries.html); that a bad pointer damages others there is our conclusion from the first. AROS: [`libcall.h`](https://github.com/aros-development-team/AROS/blob/master/compiler/arossupport/include/libcall.h) and the [developer documentation](https://en.wikibooks.org/wiki/Aros/Developer/Docs), which names memory protection as a wish; we found no statement about its address spaces. Mac OS 9: [address space](https://developer.apple.com/library/archive/documentation/Carbon/Conceptual/Multitasking_MultiproServ/02concepts/concepts.html), [comparison with Mac OS X](https://developer.apple.com/library/archive/documentation/Darwin/Conceptual/KernelProgramming/Architecture/Architecture.html) and [PowerPC system software](https://developer.apple.com/legacy/library/documentation/mac/pdf/PPC_System_Software/Intro_to_PowerPC.pdf). macOS: [user-kernel boundary](https://developer.apple.com/library/archive/documentation/Darwin/Conceptual/KernelProgramming/boundaries/boundaries.html). Linux: [syscall(2)](https://man7.org/linux/man-pages/man2/syscall.2.html), [vdso(7)](https://man7.org/linux/man-pages/man7/vdso.7.html), [signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html), [systemd-coredump(8)](https://man7.org/linux/man-pages/man8/systemd-coredump.8.html). Windows: [user mode and kernel mode](https://learn.microsoft.com/en-us/windows-hardware/drivers/gettingstarted/user-mode-and-kernel-mode) and [HAL](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/windows-kernel-mode-hal-library).
