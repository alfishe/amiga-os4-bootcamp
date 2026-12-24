[← Home](../README.md) · [Exec](README.md)

# ExecSG Overview — Kernel Layers, User Mode, What Is Protected

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE (exec 53.x); differences in 54.x are marked

## Overview

A program on AmigaOS 4 can store through a NULL pointer and be stopped at once. The same program can overwrite the jump table of exec.library, and nothing stops it. Both statements are true on the same machine, and the difference between them is the best short description of the kernel.

ExecSG ("exec second generation") is the exec.library of AmigaOS 4. It has the Memory Management Unit (MMU) switched on, a page table, read-only code and non-executable data. What it does not have is a private address space per program. All programs, libraries, drivers and the kernel's own data live in one address space, and most of that space is writable for everybody `[Live]` (page table and attributes, exec 53.89). AmigaOS 3.x worked by passing pointers between tasks: messages, libraries, screens and I/O requests are shared structures. A private address space would break every one of these contracts, so OS 4 kept the shared space and used the MMU for other things: virtual allocation, guard pages, write-protected code.

Consequences for a developer:

- **A crash is contained, a wild write is not.** The kernel suspends the task that faults. A store to a valid but wrong address goes through, whoever owns the memory.
- **Calling exec is cheap.** Most of exec runs in the context of the caller, in user mode, as an ordinary function call. There is no system call to pay for.
- **Most 3.x concepts survive, most 3.x mechanisms do not.** Tasks, signals and messages behave as before. Jump tables with negative offsets and direct access to `ExecBase` lists do not carry over.

---

## What Replaced What

| Area | exec in AmigaOS 3.x | ExecSG in OS 4 | Evidence |
|---|---|---|---|
| Calls | jump table below the library base, base in `A6` | table of function pointers in an [interface](libraries_and_interfaces.md) | `[SDK]` `exec/interfaces.h` |
| Memory | one list of physical blocks per type | virtual areas, page allocator, slab caches | `[RE]` exec 53.89 debug kernel, names below; `[Live]` area list |
| Memory type | hardware property (`MEMF_CHIP`, `MEMF_FAST`) | intended use (`MEMF_SHARED`, `MEMF_PRIVATE`, `MEMF_EXECUTABLE`) | `[AutoDoc]` `exec.doc/AllocVecTagList` |
| Task private data | `struct Task` | `struct Task` plus a private extension that "must *NOT* be accessed" | `[SDK]` `exec/tasks.h` |
| Nesting counters | `IDNestCnt`, `TDNestCnt` in ExecBase | fields are marked `FieldIsObsolete` | `[SDK]` `exec/execbase.h` |
| CPU type | `AttnFlags` | `GetCPUInfoTags()` | `[AutoDoc]` `exec.doc/GetCPUInfo` |
| Objects | `CreateMsgPort()`, `CreateIORequest()`, structures on the stack | `AllocSysObjectTags()` | `[AutoDoc]` `exec.doc/AllocSysObject` |
| Library creation | `MakeLibrary()` | `CreateLibraryTags()` | `[AutoDoc]` `exec.doc/CreateLibrary` |

---

## The Layers

The file `Kickstart/kernel` contains more than exec.library. The debug version of the kernel prefixes its log lines with function names, and those prefixes show the internal borders `[Live]` (serial log at debug level 7):

- `HAL_...` is the hardware abstraction layer: exception vectors, the interrupt controller, the decrementer, task contexts, cache and TLB (Translation Lookaside Buffer) instructions. `HAL_SetupMMU`, `HAL_InitInterruptController` and `HAL_InitTaskContext` all appear in the boot log.
- `_impl_...` is exec as programs know it: `_impl_AddTask`, `_impl_OpenLibrary`, `_impl_CreateLibrary`. These are the functions behind the `main` interface.
- `_mmu_...` implements the `mmu` interface: `MapMemory()`, `SetMemoryAttrs()` and friends.
- Below them are layers without public names: slab caches, the page allocator and the pagers. Their entry points sit in the `main` interface as `Private...` vectors `[RE]` exec 53.89, `kernel.debug`; x5000-emu, `docs/os4-internals.md` §2.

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

The number of methods matters. The SDK 54.25 header declares 268 vectors for the main interface. exec 53.89 provides 250, 54.30 provides 262, 54.57 all 268 `[Live]` `[SDK]` `interfaces/exec.h`. A program that calls one of the last 18 on an older system jumps to whatever lies behind the table. The [Interface Catalog](../15_references/interface_catalog.md) lists them and shows the run-time check.

`Kickstart/kernel` is one of about fifty files. The other Kickstart modules, such as dos.library or the graphics drivers, are separate ELF files that the loader links into the same region. How they get there is described in [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md).

---

## Privilege: Where Exec Runs

PowerPC has two privilege levels. In user mode ("problem state") the processor refuses instructions that touch the MMU, the interrupt enable bit or most special registers. In supervisor mode everything is allowed.

A normal exec call does not change the level. With the guest stopped inside exec functions, the Machine State Register reads `0x0002F030`, with the problem-state bit set, while the program counter is inside the kernel text `[Live]` exec 53.89. `AllocVecTags()`, `Signal()` and `OpenLibrary()` therefore run:

1. on the stack of the calling task;
2. with the priority of the calling task;
3. with the rights of the calling task, plus nothing.

Kernel structures must be writable from user mode for this to work, and they are. That is the price of cheap calls.

Supervisor mode is entered in two ways:

- **By an exception**: an interrupt, a decrementer tick, a TLB miss, a page fault.
- **On request**: `SuperState()` switches the caller to supervisor mode and returns a value for `UserState()`. Since V50 both modes share one stack; the 3.x swap of stack pointers is gone `[AutoDoc]` `exec.doc/SuperState`. `Supervisor()` calls one function in supervisor mode and passes it an `IExec` pointer `[AutoDoc]` `exec.doc/Supervisor`.

`SuperState()` asks for no permission. Any program can call it `[Live]` (the example below does). User mode on OS 4 is a guard against accidents, not a security border.

### Who Runs My Code

"In the context of the caller" has a reverse side: code that you hand to the system runs in the context of whoever calls it. That is seldom your own task, and code that waits there stops more than your program.

<img src="assets/who_runs_my_code.svg" width="980" alt="Ten kinds of callbacks in three groups, interrupt context, a foreign task and your own task, each with the context it runs in, the processor mode, whether it may wait or call DOS, and what stands still if it blocks">

*Compiled from the articles named below; machines and versions are given there. The mode "user" is `[Inferred]` for all code that runs in a task and was measured only for the task exception.*

- **Interrupt context.** Interrupt servers, soft interrupts and trap handlers run in supervisor mode with interrupts off `[Live]`; servers have a stack of their own ([Interrupts and Exceptions](interrupts_and_exceptions.md)). A `PlayerFunc` of AHI, the audio system, is called from a soft interrupt of the sound driver `[Live]`, except by a few drivers that mix in a task `[RE]` ([AHI](../09_devices/ahi_audio.md#the-path-of-a-sample)).
- **input.device**, a task with priority 20 and not a process. It runs every input handler `[RE]` ([Input Path](../08_gui/input_path.md#the-handler-chain)) and the methods of a BOOPSI gadget (an object of Intuition's class system) at a click and, depending on the class, at a resize `[Live]` ([BOOPSI](../08_gui/boopsi_on_ppc.md#which-task-runs-your-method)). A method that waits there stops keyboard and mouse.
- **`dos_filedir_notify`**, a process with priority 5, with FE Update 3 priority 4 ([System Processes](system_processes.md#update-3)). It calls the hooks of `NRF_CALL_HOOK` `[Live]` and serves all programs, so a slow hook holds up everybody's notifications ([Examining Objects](../05_dos/examining_objects.md#which-method), [DOS Internals](../05_dos/dos_internals.md)).
- **The caller.** `BeginIO()` of a device runs in the task that sends the request, because exec passes the request directly to the device `[AutoDoc]` `exec.doc/BeginIO`, and that may be an interrupt: queue the work and return ([Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md#waiting-in-beginio)). The functions of a vector-port file system run in the calling process, on its stack. Many callers can be inside at once, so these functions do take locks `[AutoDoc]` `dos.dospackets.doc` ([Handlers and File Systems](../05_dos/handlers_and_filesystems.md#way-2-vector-ports)).
- **Your own task.** Only a task exception runs there, in user mode and on your stack `[Live]`, but between any two instructions. Whether it may wait or call DOS is not documented; not tested here. Set a flag and return.

---

## What Is Protected and What Is Not

Rights are kept per 4 KiB page. There is one page table for the whole system, so a page has the same rights for every task `[Live]` `[RE]`; the format is described in [Virtual Memory and Pager](virtual_memory_pager.md). Measured with `GetMemoryAttrs()` and by reading the table `[Live]` exec 53.89, emulated X5000:

| Memory | User mode may | Effect |
|---|---|---|
| Page 0 (NULL pointers) | nothing, and neither may supervisor code | a store to `0x0000000C` inside the kernel raised a DSI exception (data storage interrupt), "Page not found in hash table" |
| Kernel and Kickstart code, `0x018xxxxx` | read, execute | the kernel text cannot be patched by a stray store. The page table says read-only; the execute right comes from fixed 4 MiB TLB entries (x5000-emu, `docs/os4-internals.md` §2.1) |
| Kernel data with ExecBase, `0x022xxxxx` | **read, write** | a wild store can corrupt any system list. The Kickstart constants from `0x02000000` on are writable too, although their page table entries say read-only: see [Kernel Cold Start](../02_boot/kernel_coldstart.md#3-mmu) |
| The `IExec` function table | **read, write** | a wild store can redirect a system call |
| The page table, `0x01000000` | nothing on the X5000 with 53.89 and 54.30; read on other machines | only supervisor code changes mappings. The table entry (0x07) would allow reading, but on the X5000 a TLB1 entry for the supervisor only covers the range, and a read by a program raises a DSI exception. 54.57 opens the entry for reading `[RE]`. On the Pegasos II, the Sam460ex and Classic a program could read the table `[Live]`; see [MMU](../17_powerpc/mmu.md#tlb1-what-is-mapped-for-good) |
| Program code, `0x7xxxxxxx` | read, execute | self-modifying code fails |
| Program constants (`.rodata`) | read | writing to a string literal faults |
| Heap, all tasks | **read, write** | no protection between programs |
| Heap, execution | not allowed | generated code needs `MEMF_EXECUTABLE` |
| Lowest pages below a process stack | nothing | an overflow is caught; see [Tasks and Scheduling](tasks_and_scheduling.md) for the exceptions |

Two entries contradict what the documentation leads one to expect.

- `MEMF_PRIVATE` is documented as memory that "will not be visible to any other address space" `[AutoDoc]` `exec.doc/AllocVecTagList`. `exec/memory.h` says "only _visible_ to the allocator task" `[SDK]`. In exec 53.89, 54.30 and 54.57 a private block comes from the same heap as a shared one, with the same page rights `[Live]`. The flag states an intention that a later kernel may enforce. [Memory](memory.md) has the measurement.
- The table of function pointers is writable, although `SetMethod()` is the only supported way to change it. `IFLF_PROTECTED` makes `SetMethod()` fail; it does not write-protect the page `[RE]` exec 53.89, `[Live]`.

### When a Task Crashes

1. The processor raises an exception and the kernel saves the context of the task.
2. If the task has installed a trap handler, it is called. Otherwise the default handler runs. The debug kernel logs `[HAL_DfltTrapHandler] *** Warning: Fatal exception in task ...` `[Live]`.
3. The task is suspended, not removed. The log line is `[HAL_SuspendTaskWithUpdate] Suspending 0x5996C640 with state=2, DAR=0x0000000C, at IP=0x01871F50` `[Live]`.
4. A process called `reaper.task` (the "Grim Reaper") reports the crash: registers, stack trace with module names, and disassembly `[Live]`.

Everything the task held stays held. A semaphore obtained before the crash is never released, and tasks that need it wait forever. If the fault happened inside an exec call, the locks may be the kernel's own. That is why one crashed program sometimes freezes the desktop some seconds later `[Inferred]` from the shared-structure design and from the lock analysis in x5000-emu, `docs/os4-defects.md`.

---

## Complete Example: Ask the Kernel What It Protects

The program prints the CPU, the exec version, and the page rights of six addresses. `GetMemoryAttrs()` needs supervisor mode, so the call is wrapped in `SuperState()`. `IExec` is set up by the C startup code. Built with the default startup files and run on the emulated X5000 `[Live]`.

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

```text
CPU Freescale P50XX (E5500 core), exec 53.89
ExecBase           0x22e7cb2  0x080  user read/write
IExec table        0x21828d4  0x080  user read/write
function main()    0x7fbd963c  0x2c0  all read-only, execute
constant           0x57230124  0x0c0  all read-only
variable           0x5c8fb670  0x080  user read/write
private block      0x58612000  0x080  user read/write
```

exec 53.89 does not set `MEMATTRF_NOT_MAPPED`. It returns 0 for an unmapped address, and the program would print that as "user none" ([Virtual Memory and Pager](virtual_memory_pager.md#the-mmu-interface)) `[Live]`. All six addresses above are mapped.

The interesting lines are the first two: the kernel's root structure and its jump table are as writable as the program's own variable.

exec 54.30 shows the same rights on the emulated X5000 and Pegasos II. On the emulated Sam460ex the first two lines read `0x400`, `MEMATTRF_NOT_MAPPED`: the kernel data have no page table entry there, although a program can read them `[Live]`. "Not mapped" from this function therefore means "not in the page table", not "not accessible".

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

### Treating user mode as a security feature

Any task can enter supervisor mode with one call, and any task can write to ExecBase. Do not build a design on the idea that a program "cannot reach" another program's memory. Validate data that comes from another task as you would in a single process with many threads.

### Reading private kernel state

```c fragment
/* Wrong: obsolete fields, and the value is not what 3.x programmers expect. */
if (SysBase->TDNestCnt >= 0)
    in_forbid = TRUE;
```

The header marks these fields obsolete `[SDK]` `exec/execbase.h`. Code that must know whether it runs under `Forbid()` has a design problem: pass the information as an argument instead. If you cannot avoid the question, `GetSystemInfoTags()` with `GSITAG_SchedulerState` answers it from V54.27 on `[AutoDoc]` `exec.doc/GetSystemInfo`. The snippet is a fragment because it would not be written in new code.

### Assuming that a released kernel equals the SDK

The headers belong to SDK 54.25; the X5000 system disk measured here has 53.89. Check `lib_Version` and `lib_Revision` before calling anything whose autodoc states a version above V50:

```c fragment
/* Excerpt: SysBase and IExec come from the startup code. */
if (LIB_IS_AT_LEAST((struct Library *)SysBase, 54, 27)) {
    /* GetSystemInfoTags() exists */
}
```

### Expecting a clean state after a crash

A suspended task keeps its memory, locks, windows and open files. During development, reboot after a crash inside a system call before trusting the next test result.

### Coming from Linux or another POSIX system

- There is no `fork()` with copied memory, and no per-process page table. A "process" is a task with DOS data attached.
- Exit does not free memory allocated with `AllocVecTags()`. The system is not guaranteed to clean up after you.
- There is no system call boundary, so a bad pointer passed to exec crashes inside exec, in your task, possibly while your task holds a kernel lock.

---

## Unknown or Not Tested

- Internals of exec 54.x were compared only at the marked places. For the changes see [Kernel and DOS History](../16_updates/kernel_dos_history.md).
- Rights were measured with debug kernels, in full on the emulated X5000. On the emulated Pegasos II, Sam460ex and Classic only the right to execute, the access to a few fixed addresses and, except on Classic, the output of the example above were tested. Their page tables differ: [MMU](../17_powerpc/mmu.md).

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
- [Boot Overview](../02_boot/boot_overview.md)
- [Interface Catalog](../15_references/interface_catalog.md)
