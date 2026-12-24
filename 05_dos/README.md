[← Home](../README.md)

# DOS

Port a 3.x program to OS 4, and its old DOS calls may return a file name that was cut without an error, or a size that stops at 4 GiB. Beside them stands a new set of functions, for 64-bit files, file systems that run inside your own process, and children whose death DOS reports to you.

Start with the overview if you port a program. If something hangs or a file has vanished, go straight to the two articles that look inside.

| Article | What you find there |
|---|---|
| [dos.library Overview](dos_overview.md) | Which old calls return wrong answers, which function really runs, and how to replace a file without losing it. |
| [Examining Objects](examining_objects.md) | How to scan directories, survive links that lead in circles, and hear about changes without polling. |
| [Processes](processes.md) | How to start threads and programs, get their results, and end them without freezing the machine. |
| [Shell and Scripts](shell_and_scripts.md) | How to write scripts that take arguments, notice errors and report them, with the traps of pipes and quoting. |
| [Inside dos.library](dos_internals.md) | Why volumes appear late, programs take six seconds to close, and one stopped process can block all others. |
| [Handlers and File Systems](handlers_and_filesystems.md) | How a name finds its file system, what a call costs, and how to write a DOS device in one program. |
| [File System Catalog](filesystem_catalog.md) | What FFS, SFS, NGFS and FAT can hold, where they cut or fail, and which editions include them. |
| [NGFileSystem and Its Journal](ngfs.md) | What NGFS writes and when, what a power cut leaves behind, and how to dismount without losing data. |
