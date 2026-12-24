[← Home](../README.md)

# Executables, Linking and 68k Code

ELF programs, shared objects, the PowerPC ABI, building libraries, running 68k code.

| File | Topic |
|---|---|
| [elf_executables.md](elf_executables.md) | ELF files and their sections, what `LoadSeg()` accepts, load-time relocation in seven steps, access rights, the seglist in memory in three layouts, where the stack size comes from (five requests, Workbench, `NewStackRunTags()`), `$STACK:`, HUNK files and scripts, a program that inspects itself |
| [program_start.md](program_start.md) | The start of a program from end to end: a Shell command in the Shell's own process, `Run` and `SystemTags()` with a new process, the Workbench start with its message, what a 68k start adds; for each of eight stations the process that runs it, the helpers it needs (`ramlib`, the disk driver task), the lock it takes, and what a start that blocks there looks like; a program that reports how it was started |
| [shared_objects.md](shared_objects.md) | Shared objects: when to use them instead of a library, `SObjs:`, search path, eager and lazy binding, `dlopen()` and `DLOpen()`, a plug-in example, missing symbols and objects |
| [ppc_abi.md](ppc_abi.md) | PowerPC ABI: registers, stack frame, arguments and results, variable arguments, interface calls, small data, base-relative code, type sizes, structures with a 68k layout and the alignment hazard, predefined macros, comparison with other ABIs |
| [writing_a_library.md](writing_a_library.md) | A complete library in one C file: when a library is the right choice, manager and main interface, init tags, building, testing, expunge, design choices, coming from a 3.x library (methods for register functions, data per opener, client headers written by hand, no A4), six typical errors with corrections, troubleshooting |
| [library_68k_jump_table.md](library_68k_jump_table.md) | Keeping the 68k jump table of a ported library: the table format of `CLT_Vector68K`, EmuTrap records and stubs in C that read `d0`, `a0` and `a6`, old offsets, `CLT_Legacy` and `CLT_NoLegacyIFace`, the complete `kbdemo.library` with two 68k functions, a test through `EmulateTags()`, devices, FDTrans |
| [petunia_68k.md](petunia_68k.md) | 68k emulation: interpreter and Petunia, what to do with an old program, EmuTrap stubs, a native callback that 68k code calls with `jsr`, `EmulateTags()`, `IsNative()` and hooks, how to judge the speed, what cannot work, the Compatibility list, comparison with Rosetta and Mac OS |
