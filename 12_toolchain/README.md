[← Home](../README.md)

# Toolchain

You do not need an Amiga to write for one: a container with GCC on your own computer is enough. What you do need to know is where this toolchain fails silently, from a C library newer than the user's to a processor option that computes wrong numbers. Start with Cross Compiling.

| Article | What you find there |
|---|---|
| [Cross Compiling](cross_compiling.md) | From an empty directory to a program that ran in a guest, and the options that compile but do not work |
| [C Runtimes](c_runtimes.md) | Whether to take newlib, clib2 or clib4, and why one call to a young function stops your program from starting |
| [Building Projects](building_projects.md) | A makefile that turns a program into a release: version string, stack, icon, archive, and a check for old systems |
| [Debugging Programs](debugging_programs.md) | How to catch overflows, freed memory and undefined behavior at the faulty line, without Valgrind and with a gdb that barely works |
| [What Is in the SDK](sdk_layout.md) | Where to find a header, tool or autodoc, which of two files with one name wins, and what each SDK changed |
