[← Home](../README.md)

# Executables, Linking and 68k Code

ELF programs, shared objects, the PowerPC ABI, building libraries, running 68k code.

| File | Topic |
|---|---|
| [elf_executables.md](elf_executables.md) | ELF files, load-time relocation, the seglist in memory, HUNK files and scripts |
| [shared_objects.md](shared_objects.md) | Shared objects: `SObjs:`, `dlopen()`, binding and search path, differences from libraries |
| [ppc_abi.md](ppc_abi.md) | PowerPC ABI: registers, stack frame, variable arguments, small data, base-relative code, type sizes |
| [writing_a_library.md](writing_a_library.md) | A complete library: manager and main interface, init tags, building, testing, expunge |
| [petunia_68k.md](petunia_68k.md) | 68k emulation: interpreter and Petunia, `EmulateTags()`, EmuTrap stubs, what cannot work |
