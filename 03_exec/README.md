[← Home](../README.md)

# Exec

ExecSG kept the names of the old exec and little else. A request for "any memory" fails, returning 1 from an interrupt server changes nothing, and an innocent question about free memory can wait forever. These articles show what the kernel does behind each call, so that you can write programs that survive it and tell its bugs from yours.

If you are new to OS 4, begin with the overview and with interfaces, which every line of native code depends on.

| Article | What you find there |
|---|---|
| [ExecSG — What the Kernel Protects and What It Leaves Open](execsg_overview.md) | Which of your bugs the MMU catches, whose task runs your callback, and what a crashed task leaves behind. |
| [Libraries and Interfaces — Why `OpenLibrary()` Is Not Enough](libraries_and_interfaces.md) | How a native program gets from a library name to a callable function, and what goes wrong with interface names, versions and reference counts. |
| [Memory — Why `MEMF_ANY` Always Fails](memory.md) | Which memory type to ask for, what the tags really do, when a pool pays off, and how to replace the old flags. |
| [Memory System Internals — How 64 Bytes Can Cost a Page](memory_system_internals.md) | Follow an allocation down to the physical page, and learn why small blocks can be expensive and what happens when memory runs out. |
| [Virtual Memory and Pager — Pages, Windows and a Deadlock](virtual_memory_pager.md) | Read a page table entry, use memory that has no address yet, and avoid provoking the hang that freezes a Shell start. |
| [Tasks and Scheduling — Who Runs, for How Long, on Which Stack](tasks_and_scheduling.md) | Why a busy program can starve another, how large a stack must be, and how to end a worker task without a crash. |
| [System Processes — Who Runs, Who Started It, What Stops Without It](system_processes.md) | Look up a task name from a crash log: who created it, what it waits for, and what stops when it hangs. |
| [Messages and Signals — Ports, Ownership and Lost Wake-Ups](messages_and_signals.md) | Why a server sleeps with a message in its port, who owns a message when, and a server task that ends cleanly. |
| [Synchronization — Which Lock to Take and What It Costs](synchronization.md) | Whom a mutex, a semaphore, `Forbid()` and `Disable()` hold up, and how to avoid losing a wake-up or a lock. |
| [Kernel Locks and Deadlocks — When `AvailMem()` Never Returns](kernel_locks_and_deadlocks.md) | Two ways in which the kernel itself can hang your machine, how to recognize them, and what a program can do to avoid them. |
| [Interrupts and Exceptions — How Handlers Run and What They May Do](interrupts_and_exceptions.md) | Write an interrupt server, a soft interrupt or a trap handler, and know what is forbidden inside and which kernels break it. |
| [ExecBase and Structures — Sizes, Offsets and Live Values](execbase_and_structures.md) | Decode a crash log, a memory dump or a disassembly when all you have is an address and a few words of memory. |
