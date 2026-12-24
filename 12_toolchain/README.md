[← Home](../README.md)

# Toolchain

SDK, compilers and C libraries.

| File | Topic |
|---|---|
| [sdk_layout.md](sdk_layout.md) | Where to find what; directories and versions of SDK 54.25, header families and which file wins when two have the same name, link libraries, autodocs and the methods without one, what third-party ports are included; how the SDK changed from 53.24 to 54.25, which old source SDK 53.30 breaks, and what the cross-compiler image adds to the official SDK |
| [cross_compiling.md](cross_compiling.md) | Cross or native compiler; the Docker compiler image from an empty directory to a program that ran in a guest; options that work and options that do not, processor options, kinds of libraries, C++ thread model and the newlib version trap |
| [c_runtimes.md](c_runtimes.md) | newlib, clib2 and clib4, which one to choose, compared by test: where the code lives, start-up, the newlib version that each function demands, Unix file names, shared `errno`, threads, what is freed at the end |
| [building_projects.md](building_projects.md) | A makefile with version string, stripped and debug files, a check of the required newlib version, icon made by program, LhA archive tested in the guest, CMake toolchain file, BumpRev, `configure` |
| [debugging_programs.md](debugging_programs.md) | Making errors stop where they happen: guard pages through the `mmu` interface, the kernel option `munge` measured, GCC undefined-behavior traps with a handler, stack protector; which tool fits which problem, which `DebugPrintF()` formats fail, and what gdb 6.3 can and cannot do |
