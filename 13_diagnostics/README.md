[← Home](../README.md)

# Diagnostics and Reverse Engineering

The machine freezes, and the log ends with a perfectly normal line. Or a crash report blames a library that you did not write. These guides show how to get from such a moment to a line of code, whose code it is, and what to do if the fault lies in AmigaOS itself.

| Article | What you find there |
|---|---|
| [Reading Crash Logs](crash_logs.md) | How to turn the addresses of a crash report into a source line, and which statements of the report are wrong |
| [Diagnosing Hangs](diagnosing_hangs.md) | A small heartbeat program and a decision tree that tell you which part of a frozen system is still alive |
| [Kernel Debug Output](kernel_debug_output.md) | How to read the log that every system keeps, get more into it, and print to it from your own code |
| [Known Defects](known_defects.md) | 38 faults of the system itself, how to recognize each of them, and how to work around it |
| [Looking Inside a Running System](live_inspection.md) | How to list tasks, read stacks and set breakpoints in an emulated machine that no longer answers |
| [Reverse Engineering ELF Files](reverse_engineering_elf.md) | How to give names to the anonymous calls in a stripped program, library or Kickstart module |
