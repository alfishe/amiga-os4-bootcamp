[← Home](../README.md)

# Executables, Linking and 68k Code

ELF programs, shared objects, the PowerPC ABI, building libraries, running 68k code.

| File | Topic |
|---|---|
| [elf_executables.md](elf_executables.md) | ELF files and their sections, what `LoadSeg()` accepts, load-time relocation in seven steps, access rights, the seglist in memory in three layouts, `$STACK:`, HUNK files and scripts, a program that inspects itself |
| [shared_objects.md](shared_objects.md) | Shared objects: when to use them instead of a library, `SObjs:`, search path, eager and lazy binding, `dlopen()` and `DLOpen()`, a plug-in example, missing symbols and objects |
| [ppc_abi.md](ppc_abi.md) | PowerPC ABI: registers, stack frame, arguments and results, variable arguments, interface calls, small data, base-relative code, type sizes, predefined macros, comparison with other ABIs |
| [writing_a_library.md](writing_a_library.md) | A complete library in one C file: when a library is the right choice, manager and main interface, init tags, building, testing, expunge, design choices, six typical errors with corrections, troubleshooting |
| [petunia_68k.md](petunia_68k.md) | 68k emulation: interpreter and Petunia, what to do with an old program, EmuTrap stubs, `EmulateTags()`, `IsNative()` and hooks, what cannot work, the Compatibility list, comparison with Rosetta and Mac OS |
