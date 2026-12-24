[← Home](../README.md)

# PowerPC

Most of the time the processor is the compiler's business. It becomes yours when a crash report shows a register dump, when a device reads old bytes from memory you have just written, or when a loop runs at a seventh of its speed. These articles are for those moments. They also show how the kernel deals with nine cores that share most instructions and differ in almost everything around them.

If you are new to the processor, begin with the short introduction, [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md); calling conventions are in [PowerPC ABI](../04_executables/ppc_abi.md).

| Article | What you find there |
|---|---|
| [Instruction Set — Reading Disassembly, Writing Inline Assembly](instruction_set.md) | How to read a disassembled kernel function line by line, and how to write inline assembly that GCC cannot misunderstand. |
| [Cores Compared — Pipelines, Latencies, Caches and Kernels](cores_compared.md) | What an addition, a cache miss or a wrong branch costs on each core that runs OS 4, and which kernel serves it. |
| [Exceptions and Privilege — What Happens Between a Crash and Its Report](exceptions_and_privilege.md) | What the numbers in a crash report mean, and how a program gets into supervisor mode by failing on purpose. |
| [Memory Management Unit — How an Address Finds Its Page](mmu.md) | Why code in ordinary heap memory cannot run, and who finds the page of an address on each kind of machine. |
| [Memory Order and Atomic Operations — Shared Counters, Barriers, Device Registers](memory_model_and_atomics.md) | Which barrier a driver needs, how to count safely from two tasks, and why `Forbid()` orders nothing. |
| [Caches and DMA — Generated Code and Buffers for Devices](caches_and_dma.md) | How to run generated code and share buffers with a device without losing data, on every machine. |
| [Floating Point and Vectors — FPU, AltiVec and SPE on Every Machine](floating_point_and_vectors.md) | What the FPU, AltiVec and the A1222 do to your results, and how to choose the right code at run time. |
| [Performance — Measuring, Compiler Options, Loops and Memory](performance.md) | How to measure a loop on real hardware, find what it waits for, and pick compiler options that help. |
