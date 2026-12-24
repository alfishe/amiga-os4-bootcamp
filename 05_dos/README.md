[← Home](../README.md)

# DOS

dos.library V5x, file systems, processes and the shell.

| File | Topic |
|---|---|
| [dos_overview.md](dos_overview.md) | What changed since 3.x: old and new function sets, 64-bit fallbacks, truth values and `IoErr()`, buffered versus direct I/O with measurements, objects and buffer sizes, safe replacement of a file, versions and their functions |
| [examining_objects.md](examining_objects.md) | `ExamineObjectTags()` and the fields of `ExamineData`, directory contexts and what a scan really does, field masks, `ExNext()` against `ExamineDir()`, hard and soft links, path functions, multi-assigns, summing up a directory tree |
| [file_notification.md](file_notification.md) | `StartNotify()`: how changes reach a program, which events trigger, signal against message against hook, watching one file, `NotifyVar()` for `ENV:` variables |
| [processes.md](processes.md) | Task, process and shell process, `CreateNewProcTags()` and its defaults, order of events at process end, death messages against other handshakes, `NP_Child`, a worker pool, `SystemTags()` results and stream ownership, stopping a program by PID |
| [shell_and_scripts.md](shell_and_scripts.md) | A first script, startup files, `*>` and pipes with `IN:`, script arguments, variables, comparisons, return codes of real commands, nested scripts, a tested copy script, new commands since 3.x, comparison with POSIX shells, troubleshooting |
| [dos_internals.md](dos_internals.md) | Which function to use on which version, the server processes inside dos.library, the DosList lock and what it stops, half-second change signals, order of process cleanup, why `WaitForChildExit()` can return at once or hang, how `AsyncIO()` works, points where one process blocks the system |
| [handlers_and_filesystems.md](handlers_and_filesystems.md) | What a handler is and what a file system is, how DOS finds and starts one, packets versus vector ports with measured cost, the private port of SFS, choosing between them, FileSysBox, orderly shutdown, a complete stream handler |
| [filesystem_catalog.md](filesystem_catalog.md) | Which file system for which disk; FFS, SFS, NGFS, FAT, NTFS, CDFS, RAM and stream handlers: versions, DOS types, measured limits for names, comments, file sizes and links |
| [ngfs.md](ngfs.md) | NGFileSystem: rules for safe use, when to take it, layout on disk, how a write reaches the disk 1.5 s later, what the journal protects and what not, states after a power cut, `FlushVolume()` without a flush, NGFCheck |
