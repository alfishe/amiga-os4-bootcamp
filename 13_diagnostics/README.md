[← Home](../README.md)

# Diagnostics and Reverse Engineering

Looking inside a running, hung or closed system.

| File | Topic |
|---|---|
| [crash_logs.md](crash_logs.md) | Reading a crash log line by line: exception type, registers, stack trace; from section and offset to the source line, statements of the report that are wrong, and a stack trace program |
| [kernel_debug_output.md](kernel_debug_output.md) | The debug buffer and the serial port, `DumpDebugBuffer`, `KDebug`, stock and debug kernel compared, anatomy of the log, `DebugPrintF()` |
| [known_defects.md](known_defects.md) | 36 defects of kernel, loader, DOS, file system, network, USB and graphics modules with version, evidence, relevance for real hardware, state and workaround |
| [live_inspection.md](live_inspection.md) | A guest seen from the host: QEMU monitor commands and their TLB limit, translating an address by hand, `os4probe.py`, a script for the stack of a sleeping task, source-level debugging with the host gdb, procedure for a hung system |
| [reverse_engineering_elf.md](reverse_engineering_elf.md) | Reading stripped programs and libraries: the interface call pattern, a script that names calls from the SDK headers, from the `Resident` structure to every method, names for addresses of a running system |
| [stability_on_x5000.md](stability_on_x5000.md) | For the owner of a real board: serial console, kernel options, a heartbeat program that shows which part still lives, how the log of each known cause ends, safe checks, workarounds, what to do before an update, what to collect |
