[← Home](../README.md)

# Exec

ExecSG: the kernel, its interfaces, memory, tasks and synchronization.

| File | Topic |
|---|---|
| [execsg_overview.md](execsg_overview.md) | ExecSG at a glance: kernel layers and HAL, why exec calls run in user mode, which memory is protected and which is not, what happens to a crashed task |
| [libraries_and_interfaces.md](libraries_and_interfaces.md) | How native calls work: library base, ExtendedLibrary and interface objects, how `GetInterface()` matches names and versions, foreign interfaces for 68k libraries, reference counts, `SetMethod()` |
| [memory.md](memory.md) | `AllocVecTags()` and the three memory types that exist, what `TypeOfMem()` and `AvailMem()` really report, item and memory pools with relative cost, replacing 3.x flags, DMA buffers |
| [memory_system_internals.md](memory_system_internals.md) | What an allocation really does: VM areas, the 31 slab buckets, resource maps, page descriptors and lists, the buddy backend, why a small aligned block costs a page, what a freed block looks like, the order of events when memory runs out |
| [virtual_memory_pager.md](virtual_memory_pager.md) | Below the allocator: VM areas, page table format, the `mmu` interface, extended memory objects larger than the address space, paging, the lock-order deadlock of the page layer |
| [tasks_and_scheduling.md](tasks_and_scheduling.md) | Tasks versus processes, how the next task is chosen, the quantum (50 ms, shorter on the Sam460ex), live priorities, guarded and unguarded stacks, ending a worker task safely |
| [system_processes.md](system_processes.md) | Every task and process of a running system: who creates it, priority, stack, what it waits for, and which operations stop when it is suspended; differences between Update 1 and Update 2 |
| [messages_and_signals.md](messages_and_signals.md) | Signals as wake-ups without a count and ports as lists, what `Signal()`, `Wait()`, `PutMsg()` and `ReplyMsg()` do inside exec, message ownership, a server task with an orderly end, public ports |
| [synchronization.md](synchronization.md) | Mutex, `SignalSemaphore`, `Forbid()` and `Disable()`: what each one stops, relative cost, queueing and hand-over, the late wake-up after `MutexRelease()`, lock order, lost signals, writer starvation |
| [kernel_locks_and_deadlocks.md](kernel_locks_and_deadlocks.md) | The locks inside the kernel and their order, which exec calls share one semaphore, the pager deadlock and the alert under a lock step by step, how a hang looks from outside, how the repair works, unproven candidates for further hangs |
| [interrupts_and_exceptions.md](interrupts_and_exceptions.md) | From the interrupt line to a server, interrupt numbers, the simulated vertical blank, soft interrupts, trap handlers per task, task exceptions, what a handler may do |
| [execbase_and_structures.md](execbase_and_structures.md) | Offsets and sizes of ExecBase, Task, Process, Library, InterfaceData, Resident, ExceptionContext and the small structures, live values, 3.x layout compared, a checking program |
