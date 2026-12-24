[← Home](../README.md)

# DOS

dos.library V5x, file systems, processes and the shell.

| File | Topic |
|---|---|
| [dos_overview.md](dos_overview.md) | Paths, volumes, assigns and locks, open modes and appending, reading text lines, standard streams; what changed since 3.x: old and new function sets, 64-bit fallbacks, truth values, `IoErr()` and error texts, buffered versus direct I/O with measurements, objects and buffer sizes, safe replacement of a file, versions and their functions |
| [examining_objects.md](examining_objects.md) | `ExamineObjectTags()` and the fields of `ExamineData`, directory contexts and what a scan really does, field masks, `ExNext()` against `ExamineDir()`, file dates, hard and soft links, path functions, multi-assigns, the pattern characters and a `MatchFirst()` loop, summing up a directory tree |
| [file_notification.md](file_notification.md) | `StartNotify()`: how changes reach a program, which events trigger, signal against message against hook with code for each, watching one file, `NotifyVar()` for `ENV:` variables |
| [processes.md](processes.md) | Task, process and shell process, `CreateNewProcTags()` and its defaults, the start function, order of events at process end, death messages against other handshakes, `NP_Child`, a worker pool |
| [starting_programs.md](starting_programs.md) | `SystemTags()`: the plain call and its three results, synchronous against background with stream ownership, capturing the output of a command in a file or through `PIPE:`, stopping a command by PID, `ReadArgs()` templates and the type of each result slot, return codes |
| [shell_and_scripts.md](shell_and_scripts.md) | A first script, startup files, `*>` and pipes with `IN:`, script arguments, variables, comparisons, return codes of real commands, nested scripts, a tested copy script, new commands since 3.x, comparison with POSIX shells, troubleshooting |
| [dos_internals.md](dos_internals.md) | Which function to use on which version, the server processes inside dos.library, the DosList lock and what it stops, half-second change signals, order of process cleanup, why `WaitForChildExit()` can return at once or hang, how `AsyncIO()` works, points where one process blocks the system |
| [handlers_and_filesystems.md](handlers_and_filesystems.md) | What a handler is and what a file system is, how DOS finds and starts one, packets versus vector ports with measured cost, the private port of SFS, choosing between them, FileSysBox, orderly shutdown, a complete stream handler |
| [filesystem_catalog.md](filesystem_catalog.md) | Which file system for which disk; FFS, SFS, NGFS, FAT, NTFS, CDFS, RAM and stream handlers: versions, DOS types, measured limits for names, comments, file sizes and links |
| [ngfs.md](ngfs.md) | NGFileSystem: rules for safe use, when to take it, layout on disk, how a write reaches the disk 1.5 s later, what the journal protects and what not, states after a power cut, `FlushVolume()` without a flush, NGFCheck |
