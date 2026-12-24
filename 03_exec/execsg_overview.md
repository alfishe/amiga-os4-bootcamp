[← Home](../README.md) · [Exec](README.md)

# ExecSG — What the Kernel Protects and What It Leaves Open

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (exec 53.x); differences in 54.x are marked

A program on AmigaOS 4 can store through a NULL pointer and be stopped at once. The same program can overwrite the jump table of exec.library, and nothing stops it. Both statements are true on the same machine, and the difference between them is the best short description of the kernel.

ExecSG ("exec second generation") is the exec.library of AmigaOS 4. It runs with the Memory Management Unit (MMU) switched on, a page table, read-only code and non-executable data. It gives no program an address space of its own. Programs, libraries, drivers and the kernel's own data share one, and most of it is writable for everybody.[^shared]

That was a decision for compatibility. AmigaOS 3.x worked by passing pointers between tasks: messages, libraries, screens and I/O requests are shared structures, and a private address space would break every one of these contracts. So OS 4 kept the shared space and used the MMU for other things: virtual allocation, guard pages, write-protected code.

A developer lives with the result every day. When a task faults, the kernel suspends that task and the rest goes on. When a task writes to a valid but wrong address, the write goes through, whoever owns the memory. In return, calling exec is cheap: most of it runs in the context of the caller, in user mode, as an ordinary function call, with no system call to pay for.

---

## What Replaced What

Tasks, signals and messages behave as they did in 3.x. The machinery behind them does not carry over, above all the jump tables with negative offsets and the habit of reading `ExecBase` directly.

| Area | exec in AmigaOS 3.x | ExecSG in OS 4 |
|---|---|---|
| Calls | jump table below the library base, base in `A6` | table of function pointers in an [interface](libraries_and_interfaces.md) |
| Memory | one list of physical blocks per type | virtual areas, page allocator, slab caches |
| Memory type | hardware property (`MEMF_CHIP`, `MEMF_FAST`) | intended use (`MEMF_SHARED`, `MEMF_PRIVATE`, `MEMF_EXECUTABLE`) |
| Task private data | `struct Task` | `struct Task` plus a private extension that "must *NOT* be accessed" |
| Nesting counters | `IDNestCnt`, `TDNestCnt` in ExecBase | fields are marked `FieldIsObsolete` |
| CPU type | `AttnFlags` | `GetCPUInfoTags()` |
| Objects | `CreateMsgPort()`, `CreateIORequest()`, structures on the stack | `AllocSysObjectTags()` |
| Library creation | `MakeLibrary()` | `CreateLibraryTags()` |

The right column is what new code uses.[^replaced]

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

`SuperState()` asks for no permission, and any program can call it, as the example below does. User mode on OS 4 is a guard against accidents, not a security border.

### Who Runs My Code

The rule also works against you. A hook, a handler or a device function that you hand to the system runs in the context of whoever calls it. That is seldom your own task, and code that waits there stops more than your program.

<img src="assets/who_runs_my_code.svg" width="980" alt="Ten kinds of callbacks in three groups, interrupt context, a foreign task and your own task, each with the context it runs in, the processor mode, whether it may wait or call DOS, and what stands still if it blocks">

*Look at the last column before you write a hook: it says who stands still when your code blocks.*[^callbacks]

- **Interrupt context.** Interrupt servers, soft interrupts and trap handlers run in supervisor mode with interrupts off; servers have a stack of their own ([Interrupts and Exceptions](interrupts_and_exceptions.md)). A `PlayerFunc` of AHI, the audio system, is called from a soft interrupt of the sound driver, except by a few drivers that mix in a task ([AHI](../09_devices/ahi_audio.md#the-path-of-a-sample)).
- **input.device**, a task with priority 20 and not a process. It runs every input handler ([Input Path](../08_gui/input_path.md#the-handler-chain)) and the methods of a BOOPSI gadget (an object of Intuition's class system) at a click and, depending on the class, at a resize ([BOOPSI](../08_gui/boopsi_on_ppc.md#which-task-runs-your-method)). A method that waits there stops keyboard and mouse.
- **`dos_filedir_notify`**, a process with priority 5, with FE Update 3 priority 4 ([System Processes](system_processes.md#update-3)). It calls the hooks of `NRF_CALL_HOOK` and serves all programs, so a slow hook holds up everybody's notifications ([Examining Objects](../05_dos/examining_objects.md#which-method), [DOS Internals](../05_dos/dos_internals.md)).
- **The caller.** `BeginIO()` of a device runs in the task that sends the request, because exec passes the request directly to the device. That caller may be an interrupt, so queue the work and return ([Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md#waiting-in-beginio)). The functions of a vector-port file system run in the calling process, on its stack. Many callers can be inside at once, so these functions do take locks ([Handlers and File Systems](../05_dos/handlers_and_filesystems.md#way-2-vector-ports)).
- **Your own task.** Only a task exception runs there, in user mode and on your stack, but between any two instructions. Whether it may wait or call DOS is not documented; not tested here. Set a flag and return.

---

## What Is Protected and What Is Not

Rights are kept per 4 KiB page. There is one page table for the whole system, so a page has the same rights for every task; [Virtual Memory and Pager](virtual_memory_pager.md) describes the format. On the X5000 with exec 53.89 the map looks like this:[^rights]

| Memory | User mode may | Effect |
|---|---|---|
| Page 0 (NULL pointers) | nothing, and neither may supervisor code | a store to `0x0000000C` inside the kernel raised a DSI exception (data storage interrupt), "Page not found in hash table" |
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

Do not expect more from `MEMF_PRIVATE` than the table gives. Its autodoc promises memory that "will not be visible to any other address space", and `exec/memory.h` says "only _visible_ to the allocator task". Yet a private block comes from the same heap as a shared one, with the same page rights, in every version we looked at. The flag states an intention that a later kernel may enforce; [Memory](memory.md#why-private-memory-is-not-private) has the details.

The table of function pointers is a similar case. `SetMethod()` is the only supported way to change it, and `IFLF_PROTECTED` makes `SetMethod()` fail, but the flag does not write-protect the page.[^private]

### When a Task Crashes

1. The processor raises an exception and the kernel saves the context of the task.
2. If the task has installed a trap handler, it is called. Otherwise the default handler runs. The debug kernel logs `[HAL_DfltTrapHandler] *** Warning: Fatal exception in task ...`.
3. The task is suspended, not removed. The log line is `[HAL_SuspendTaskWithUpdate] Suspending 0x5996C640 with state=2, DAR=0x0000000C, at IP=0x01871F50`.
4. A process called `reaper.task` (the "Grim Reaper") reports the crash: registers, stack trace with module names, and disassembly.[^crash]

Everything the task held stays held. A semaphore obtained before the crash is never released, and tasks that need it wait forever. If the fault happened inside an exec call, the locks may be the kernel's own. We believe that this is why one crashed program sometimes freezes the desktop some seconds later.[^freeze]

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

## Using the Right Door

| Task | Use | Avoid |
|---|---|---|
| Find a library, port, task | `OpenLibrary()`, `FindPort()`, `FindTask()` | walking `SysBase` lists |
| Read the CPU type | `GetCPUInfoTags()` | `SysBase->AttnFlags`, reading processor registers |
| Protect data shared between your tasks | a mutex or `SignalSemaphore` | `Forbid()`: exec functions may break it by waiting, and it stops every other task |
| Generate code | `MEMF_EXECUTABLE` and `CacheClearE()` | executing from the heap |
| Access a PCI device | the PCI interface of expansion.library | the `mmu` interface; its autodoc calls the functions extremely dangerous |
| Patch a system function | `SetMethod()`, as a last resort | writing into the table |

---

## Pitfalls

### Treating User Mode as a Security Feature

Any task can enter supervisor mode with one call, and any task can write to ExecBase. Do not build a design on the idea that a program "cannot reach" another program's memory. Validate data that comes from another task as you would in a single process with many threads.

### Reading Private Kernel State

```c fragment
/* Wrong: obsolete fields, and the value is not what 3.x programmers expect. */
if (SysBase->TDNestCnt >= 0)
    in_forbid = TRUE;
```

The header marks these fields obsolete. Code that must know whether it runs under `Forbid()` has a design problem: pass the information as an argument instead. If you cannot avoid the question, `GetSystemInfoTags()` with `GSITAG_SchedulerState` answers it from V54.27 on.[^state]

### Assuming That a Released Kernel Equals the SDK

The headers belong to SDK 54.25, while an X5000 with FE Update 1 runs exec 53.89. Check `lib_Version` and `lib_Revision` before calling anything whose autodoc states a version above V50:

```c fragment
/* Excerpt: SysBase and IExec come from the startup code. */
if (LIB_IS_AT_LEAST((struct Library *)SysBase, 54, 27)) {
    /* GetSystemInfoTags() exists */
}
```

### Expecting a Clean State After a Crash

A suspended task keeps its memory, locks, windows and open files. During development, reboot after a crash inside a system call before trusting the next test result.

### Coming from Linux or Another POSIX System

There is no `fork()` with copied memory and no page table per process; a "process" is a task with DOS data attached. Exit does not free memory allocated with `AllocVecTags()`, and the system does not guarantee to clean up after you. Because there is no system call boundary, a bad pointer passed to exec crashes inside exec, in your task, possibly while your task holds a kernel lock.

---

## References

- SDK 54.25: `exec/interfaces.h`, `exec/execbase.h`, `exec/tasks.h`, `exec/memory.h`, `interfaces/exec.h`
- SDK 54.25 autodocs: `exec.doc` (`SuperState`, `Supervisor`, `GetCPUInfo`, `GetSystemInfo`, `AllocVecTagList`, `AllocSysObject`, `CreateLibrary`)
- x5000-emu, `docs/os4-internals.md` §1–2 (layers, address map), `docs/os4-defects.md` (kernel defects)

## See Also

- [Libraries and Interfaces](libraries_and_interfaces.md)
- [Memory](memory.md)
- [Virtual Memory and Pager](virtual_memory_pager.md)
- [Tasks and Scheduling](tasks_and_scheduling.md)
- [From Power-On to Workbench](../02_boot/boot_overview.md)
- [Interface Catalog](../15_references/interface_catalog.md)
- [Kernel and DOS History](../16_updates/kernel_dos_history.md), for what changed inside exec 54.x

[^shared]: Page table and page attributes read on the emulated X5000, exec 53.89.
[^replaced]: Headers `exec/interfaces.h`, `exec/memory.h`, `exec/tasks.h`, `exec/execbase.h`; autodocs `exec.doc/AllocVecTagList`, `GetCPUInfo`, `AllocSysObject`, `CreateLibrary`. The memory layers come from the disassembly of the 53.89 debug kernel and from the area list of a running system.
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
