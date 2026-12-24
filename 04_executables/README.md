[← Home](../README.md)

# Executables, Linking and 68k Code

An AmigaOS 4 program is an ELF file that claims to live at address 0x01000000, and the system moves it somewhere else every time. Next to it, old 68k programs run without anybody starting an emulator. These articles follow a program from the file to its first instruction, and show how to build the other kind of file that the system loads: a library.

| Article | What you find there |
|---|---|
| [ELF Executables](elf_executables.md) | What happens between `LoadSeg()` and `main()`, why `strip -R` ruins a program, and what a seglist looks like now |
| [Shared Objects](shared_objects.md) | Why a `.so` file is loaded once per program, how symbols are found, and when a library is the better choice |
| [PowerPC ABI](ppc_abi.md) | Which register holds what in a call, a stack frame or a crash log, and how methods with variable arguments differ |
| [Writing a Library](writing_a_library.md) | A complete library in one C file, with the build, a test of its whole life, and the mistakes that crash it |
| [68k Code and Petunia](petunia_68k.md) | How 68k code runs inside the native system, how to call it from yours, and which old programs cannot work |
