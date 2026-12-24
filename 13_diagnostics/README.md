[← Home](../README.md)

# Diagnostics and Reverse Engineering

What to do when a program crashes, the system hangs, or a module has no source code. Begin with the first article after a crash, with the second after a freeze.

| File | Topic |
|---|---|
| [crash_logs.md](crash_logs.md) | Reading a crash log line by line: exception type, registers, stack trace; from section and offset to the source line, statements of the report that are wrong, a short way for your own programs, and a stack trace program |
| [diagnosing_hangs.md](diagnosing_hangs.md) | Which part of a hung system still runs: recording the debug output, a heartbeat program for scheduler, input and memory lock, six classes of hangs with the last lines of the log, where to look next, best practices, what the updates changed |
| [kernel_debug_output.md](kernel_debug_output.md) | The debug buffer and the serial port, `DumpDebugBuffer`, `KDebug`, stock and debug kernel compared, anatomy of the log, `DebugPrintF()` and its format errors, which kernel and level to use when |
| [known_defects.md](known_defects.md) | 38 defects of kernel, loader, DOS, file system, network, USB and graphics modules with version, evidence, relevance for real hardware, state and workaround; an index by symptom |
| [live_inspection.md](live_inspection.md) | A guest seen from the host: outside or inside, QEMU monitor commands and their TLB limit, translating an address by hand, `os4probe.py`, a script for the stack of a sleeping task, source-level debugging with the host gdb, procedure for a hung system |
| [reverse_engineering_elf.md](reverse_engineering_elf.md) | Reading stripped programs and libraries: when it is worth it, the interface call pattern, a script that names calls from the SDK headers, from the `Resident` structure to every method, names for addresses of a running system |
