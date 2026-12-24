[← Home](../README.md)

# PowerPC

The processor from the point of view of somebody who writes or reads code for AmigaOS 4: instructions, memory order, caches, address translation, exceptions, number formats, cores and speed. The short introduction is [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md); calling conventions are in [PowerPC ABI](../04_executables/ppc_abi.md).

| File | Topic |
|---|---|
| [exceptions_and_privilege.md](exceptions_and_privilege.md) | What an exception is, reading a privileged register, trap types in a crash report, user and supervisor mode, the MSR, vectors and IVORs of the seven kernels, the path of an exception through the HAL, critical, debug and machine check levels, instructions that the kernel emulates, how `SuperState()` works |
| [memory_model_and_atomics.md](memory_model_and_atomics.md) | Which tool when: atomic operation, lock or barrier; lost updates, weak ordering, `sync`, `lwsync`, `eieio` and `isync`, reservations with `lwarx`/`stwcx.`, which barriers the kernels use in locks and device access, byte order, an atomic counter that was run, comparison with Linux and C11 |
| [caches_and_dma.md](caches_and_dma.md) | Which call for generated code and which for DMA, line sizes, cache instructions, `CacheClearE()` flag by flag on seven kernels and a defect in three of them, coherency of DMA per machine, `StartDMA()` and `EndDMA()` from inside |
| [cores_compared.md](cores_compared.md) | Look-up tables for 603e, 604e, 750, 74xx, 440EP, 460EX, PA6T, e500v2 and e5500 with sources: properties a program must ask for, which kernel file serves which core and machine, pipelines, branch prediction, latencies in cycles and nanoseconds, caches, address translation |
| [mmu.md](mmu.md) | What an MMU does and which exec function answers which question; hash table, BAT and software-TLB machines compared, the segment rule for executable memory, TLB0 and TLB1 of the X5000, its miss handler, the way from a TLB miss to the pager, memory attributes of a program |
| [instruction_set.md](instruction_set.md) | A first listing explained, instruction formats, registers and condition fields, the mnemonics that OS 4 modules consist of (counted), `Enqueue()` of exec read line by line, inline assembly with correct constraints and what each mistake costs |
| [floating_point_and_vectors.md](floating_point_and_vectors.md) | Which unit for which data, which machine has FPU, AltiVec or SPE; rounding, NaN, fused operations as measured; lazy FPU in the kernel and its undefined start state; `VRSAVE`; the FPU emulation bridge of the A1222; run-time choice |
| [performance.md](performance.md) | Where to start and when not to optimize; measuring with the time base and `performancemonitor.resource` (which kernels have it, what it really counts), GCC options checked by their output, dependency chains, branches, TLB, prefetch, store-load collisions, typical antipatterns, what emulation cannot show |
