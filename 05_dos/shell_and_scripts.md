[← Home](../README.md) · [DOS](README.md)

# Shell and Scripts — Redirection, Pipes, Variables, Failure

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE, shell 53.15; the main scripts give the same results under FE Update 2

## Overview

The *shell* is the command line of AmigaOS: a window in which you type the name of a program, and the program runs and prints its output there. A *script* is a text file with such lines, which the shell carries out one after the other. AmigaOS itself starts this way, with the script `S:Startup-Sequence`, and installers, build jobs and small helpers use scripts too.

The OS 4 shell looks like the one of 3.x and runs its scripts. Compared with 3.1 it has gained what was missing most: pipes with `|`, a separate error stream, `LT`, `MATCHES` and `CONTAINS` in `IF`, a history with files, and a directory stack. What it did not gain is a new language. A script is still a list of lines that a very simple reader goes through, and nearly all surprises come from that.

Here is one of them. Put `Echo "$$"` into a script and start it. The script ends at this line. There is no message, the return code is 0, and the caller believes that everything was done.[^dollar] [Step 3](#step-3-take-arguments) shows the forms that work.

This guide leads in six steps to a script that takes arguments, copies files, survives errors and reports them honestly. Commands are not case-sensitive. To start shell commands from a program, see [Processes](processes.md); what volumes and assigns are is explained in the [dos.library Overview](dos_overview.md).

---

## Prerequisites

- A shell window, or a program that calls `SystemTags()`.
- The version: `Echo $_ShellVersion`. The operators `LT` and `LE` need 53.8.
- A test directory in `RAM:`. Scripts with `Delete` belong there first.

---

## A First Script

Create the file `RAM:hello` with these lines:

```sh
.KEY name
; a line that starts with a semicolon is a comment
If "<name>" EQ ""
  Echo "Hello, whoever you are"
Else
  Echo "Hello, <name>"
EndIf
```

Start it with `Execute RAM:hello Anna`. `.KEY` declares one argument, `Execute` puts its value where `<name>` stands, and the shell runs the result line by line. The steps below explain each part.

---

## Which File Runs When

| File | Runs | Put in here |
|---|---|---|
| `S:Startup-Sequence` | once, at boot | nothing; updates replace it |
| `S:User-Startup` | once, called by the first | assigns, paths |
| `S:Network-Startup` | once, in the background | network |
| `S:Shell-Startup` | for every new shell window | aliases, prompt, local variables |

[DOS Boot](../02_boot/dos_boot.md) describes the boot part. `NewShell FROM file` uses another file than `S:Shell-Startup`; the variable `_ShellWindow` sets the window for all new shells.

A command given without a path is searched in this order: resident list, current directory, the directories of `Path`. On the examined systems the path begins with the current directory, `RAM:` and `C:`. Because `RAM:` stands before `C:`, a file `RAM:Copy` hides the real command.[^path]

From the name to the code that runs:

```mermaid
flowchart TD
    A["Command name without a path"] --> R{"On the resident list?"}
    R -->|"yes"| RES["The resident command runs"]
    R -->|"no"| CD{"File of that name in<br/>the current directory?"}
    CD -->|"no"| PA{"In a directory of Path?<br/>searched in order,<br/>RAM: before C:"}
    PA -->|"no"| NF["Unknown command:<br/>return code 10"]
    CD -->|"yes"| SB{"S protection<br/>bit set?"}
    PA -->|"yes, the first hit"| SB
    SB -->|"yes"| SCR["Read as a script,<br/>in the same shell"]
    SB -->|"no"| LS["Loaded as a program"]
```

*Nothing in this flow compares versions or dates. The first place that has the name wins, which is how a forgotten `RAM:Copy` replaces the real command.* How a program file is loaded is in [ELF Executables](../04_executables/elf_executables.md#who-loads-what), and the S bit is explained [below](#starting-a-script-by-its-name).

---

## Step 1: Redirect Output and Errors

| Form | Effect |
|---|---|
| `>file` | output into a new file |
| `>>file` | append |
| `<file` | input from a file |
| `*>file` | **error output** into a file, new against 3.1 |
| `*>NIL:` | drop error output |

```sh
Type RAM:nix >RAM:T/out *>RAM:T/err
```

`RAM:T/err` then contains:

```text
TYPE: Could not open input file "RAM:nix".
TYPE: object not found
```

A background command keeps the window open as long as it holds one of its streams, so both must go: `Run >NIL: *>NIL: command`. Not every program uses the error stream. If none is set, error texts go to the normal output.

---

## Step 2: Connect Commands

`a | b` feeds the output of `a` into `b`. AmigaOS commands do not read their standard input by themselves; they want a file name. The name for the pipe is `IN:`.

```sh
List S: LFORMAT "%N" | Search IN: startup NONUM
Type S:User-Startup | Type IN: NUMBER
Type RAM:T/list | Sort IN: RAM:T/sorted
```

There is an `OUT:` as well, and it is a trap. What works and what does not:[^pipes]

| Command after the pipe | Result |
|---|---|
| `Type IN:`, `Search IN: text`, `Copy IN: file`, `Sort IN: file` | as expected |
| `Sort IN: OUT:` | return code 0, **output lost** |
| `Copy IN: OUT:`, `Echo x >OUT:` | return code 10; `Copy` reports 218, device not mounted |
| `CountLines IN:` | fails with error 212, object wrong type |
| `Echo x \| Echo y` | prints only `y`; `Echo` reads no input |

Use a file for the output, or leave the output name out.

The return code of a pipe is that of the last command. With `NoSuchCmd | Type IN:` the code was 0; with `Type file | NoSuchCmd` it was 10. An error on the left side is lost. Where it matters, use a temporary file and two lines.

The variables `_pchar` and `_mchar` set the characters for pipes and for merging outputs. Do not rely on the second: with `_mchar` set to `||`, one of the two outputs was missing.

---

## Step 3: Take Arguments

```sh
.KEY from/A,to/A,pat,quiet/S
.DEF pat "#?"
.BRA {
.KET }
```

`.KEY` must be the first line. It is a template as for `ReadArgs()`: `/A` required, `/K` with keyword, `/S` switch, `/N` number, `/M` many. `.DEF` gives a default. `<name>` in the text is replaced before the line runs, and because `<` and `>` are also redirections, always change the brackets with `.BRA` and `.KET`.

```mermaid
flowchart LR
    F["script file"] --> K{".KEY line<br/>present?"}
    K -->|"yes"| S["Execute replaces names in brackets,<br/>result goes to a temporary script"]
    K -->|"no"| R["lines are read as they are,<br/>nothing is replaced"]
    S --> V["shell reads a line, replaces<br/>variables and backticks"]
    R --> V
    V --> C["command runs"]
    C --> T{"return code at or<br/>above FailAt?"}
    T -->|"no"| V
    T -->|"yes"| X["whole script ends"]
```

Substitution is pure text. An argument with a space falls apart unless you write `"{from}"` in quotes, everywhere.

### The Shell Number for Temporary Files

For the names of temporary files you want the shell number. `<$$>` inserts it, but needs the brackets **and** the `.KEY` line, because then `Execute` replaces it before the shell sees the line. Adding a `.KEY` line without the brackets does not help. The variable `$Process` holds the same number and needs neither. Whatever you do, keep a bare `$$` out of double quotes: `"$$"`, `"a $$ b"` and, without a `.KEY` line, `"<$$>"` end the script silently, while `"$$x"` does not, but prints `0`. Outside quotes `Echo $$` prints `$$`. The shell itself does this, not `Execute`, because the same happens in a command string given to `SystemTags()`. Write `*$$` for the text itself.

### Starting a Script by Its Name

With the S protection bit, set by `Protect file ADD S`, the script starts by its name, without `Execute`.

---

## Step 4: Use Variables

| | Local | Global |
|---|---|---|
| Set, read, remove | `Set`, `Get`, `UnSet` | `SetEnv`, `GetEnv`, `UnSetEnv` |
| Valid | this shell and its children | all programs |
| Survives a reboot | no | with `SetEnv SAVE` |
| Same name | **wins** | hidden |

`$name` or `${name}` inserts the value. An undefined variable is not empty: the text `$name` stays. Therefore set a variable before you test it, or ask with `If SET name`.

Backticks insert the output of a command; line ends become spaces: ``Set files `List S: LFORMAT %N` ``. Calculation goes the same way: ``Set n `Eval $n + 1` ``.

The shell sets some variables for you: `RC`, `Result2`, `Process`, `_RunTime`, `_ShellVersion`, `_LastCommand`.

The escape character is `*`: `*"` a quote, `*N` a new line, `*$` a dollar sign, `**` the asterisk. Single quotes have no meaning: `Echo '$n'` prints the quotes and the value.[^vars]

---

## Step 5: Compare

`If` compares **strings** unless you add `VAL`:

```sh
Set v 5
If $v GT 10
  Echo "true, because the character 5 is greater than 1"
EndIf
If $v GT 10 VAL
  Echo "not printed"
EndIf
```

More conditions:

| Condition | True if |
|---|---|
| `"a" EQ "b"` | equal, case ignored; `CASE` changes this |
| `GT`, `GE`, `LT`, `LE` | as a string, or with `VAL` as a number |
| `name MATCHES "#?.txt"` | the pattern fits |
| `text CONTAINS part` | part of the string |
| `EXISTS path NOREQ` | the object exists; `NOREQ` prevents the requester for a missing volume |
| `SET name` | the variable exists |
| `WARN`, `ERROR`, `FAIL` | the last return code is at least 5, 10, 20 |

Put both sides in quotes. An empty value without quotes makes the line incomplete. A text without a condition (`If test`) has unpredictable results, and `If` with nothing at all is always false.[^if]

### Loops

Loops are made with `Lab` and `Skip name BACK`; a counting loop with `Eval` works. `ForEach` is an external command for lists and counted loops. **Always give `STEP`**: `ForEach i FROM 1 TO 3 STEP 1 COM "Echo n$i"` works, but without `STEP` the command reads the missing number through a null pointer and crashes, in 53.3 as in 53.4 ([F2](../13_diagnostics/known_defects.md#f2-foreach)).[^foreach]

---

## Step 6: Handle Errors

The default limit is 10: a command that returns 10 or more ends the script. `FailAt 21` lets the script continue after any normal error, so that `If ERROR` can be reached at all.

**Test directly after the command.** Each command sets `RC`, also `Set` and `Echo`.

**Know the code of the command.** `Copy` returns only 5 when it cannot write a file, but 20 for a missing source or a target volume that does not exist. `Delete` returns 5 for a missing file, an unknown command 10. After `Copy`, test for `WARN`, which covers both, not for `ERROR`.

**`Quit` ends everything.** `Execute` does not start a second shell; the inner script runs in the same one. A `Quit 5` in the inner script also ends the outer script, with code 5, even if the inner one was started through its S bit. An error above the limit does the same. The good side of sharing one shell is that variables set by the inner script are visible afterward.[^errors]

An inner script that may fail or quit on its own needs its own shell. `Run` provides one, but does not wait. A program can use `SystemTags()`.

---

## Complete Example: Copy and Report

The script copies files of one directory by pattern, continues after errors, and returns 10 if any file failed. It uses the classic technique for loops over files: `List LFORMAT` writes a second script.

```sh
.KEY from/A,to/A,pat,quiet/S
.DEF pat "#?"
.BRA {
.KET }
; Copy the matching files of one directory, continue after errors.
FailAt 21
If NOT EXISTS "{from}" NOREQ
  Echo "source {from} not found"
  Quit 10
EndIf
If NOT EXISTS "{to}" NOREQ
  MakeDir "{to}"
  If ERROR
    Quit 20
  EndIf
EndIf

Set list T:backup.{$$}
Set bad 0
; Copy reports a file that it could not write with 5, so test for WARN.
List >$list "{from}" PAT "{pat}" FILES LFORMAT "Copy *"%P%N*" *"{to}*" CLONE QUIET*NIf WARN*NSet bad 10*NEndIf"
Execute $list
Delete $list QUIET

If "{quiet}" EQ ""
  List "{to}" LFORMAT "%N %L"
EndIf
If $bad GT 0 VAL
  Echo "some files were not copied"
EndIf
Quit $bad
```

Started as `Execute backup S: RAM:T/bk PAT "#?p"`, where a directory with the name of the first file already stands in the way in the target, it prints:

```text
Shell-Startup 292
user-startup 709
Network-Startup Dir
some files were not copied
```

The return code is 10. Without the obstacle all three files are listed and the code is 0.

The trick with `bad`, set inside the generated script and read outside, works only because both run in one shell. For the same reason the inner script never calls `Quit`, or the temporary file would stay behind. `*N` inside `LFORMAT` creates several lines per file, so that the test follows every single `Copy`; one test after `Execute` would see only the last file. One weakness remains: a file name that contains `"` or `*` still breaks the generated lines.

---

## New Commands Since 3.x

The comparison is with the 3.1 command set. Later releases of 3.x have some of these too, for example `PushCD`, `PopCD` and `SwapCD`.[^commands]

| Command | Purpose |
|---|---|
| `History` | show, save, load the command history |
| `PushCD`, `PopCD`, `SwapCD` | stack of up to 100 directories |
| `Recorder` | copy everything in the shell window into a file |
| `Tee` | copy the data in a pipe to the console |
| `Path FROM`, `TO`, `HEAD` | search path from and to a file, insert at the front |
| `SetEnv SAVE`, `UnSetEnv DELETE` | variables including the stored copy |
| `ForEach`, `CountLines`, `Uptime`, `MD5Sum`, `Clip` | external, in `C:` |
| `WBRun`, `WBInfo` | start a program as from the Workbench, open the information window |
| `WaitForPort TIMEOUT` | wait for the message port of a program with a time limit of your own; the command itself is older |

---

## When to Use a Script, and When Not

| Task | Use |
|---|---|
| assigns, paths and programs at the start of the system | `S:User-Startup` |
| a fixed series of commands with a few conditions | a script |
| the same action for many files | a script with `List LFORMAT`, as above |
| parsing text, calculating, talking to programs | ARexx or Python, see [ARexx and Python](../11_libraries/scripting_arexx_python.md) |
| file names from strangers, with any character in them | a program or Python; substitution in scripts is pure text |
| exact error codes, many small files, a user interface | a program with [dos.library](dos_overview.md) |

---

## Best Practices

1. Put `.KEY` into the first line, and change the brackets with `.BRA {` and `.KET }`.
2. Write every argument and variable in quotes: `"{from}"`, `"$name"`.
3. Set `FailAt 21` if you want to handle errors yourself, and test directly after the command.
4. Know the return code of the command; after `Copy` test for `WARN`.
5. Use `NOREQ` with `EXISTS`, so that no requester stops the script.
6. Add `VAL` to compare numbers.
7. Give `STEP` to `ForEach`.
8. Name temporary files with `{$$}` in `T:`, and delete them at the end.
9. Do not use `Quit` in a script that another one calls with `Execute`.
10. Test scripts with `Delete` in `RAM:` first.

---

## Pitfalls

### 1. The Silent End: `$$` in Quotes

```sh
; WRONG: the script ends here with code 0
Echo "$$"

; RIGHT
Echo "$Process"
```

The details stand under [The Shell Number for Temporary Files](#the-shell-number-for-temporary-files).

### 2. The Late Question: Testing After Another Command

```sh
; WRONG: tests the return code of Echo
Copy "{from}" "{to}"
Echo "copied"
If WARN

; RIGHT
Copy "{from}" "{to}"
If WARN
```

**Why it fails**: each command sets `RC`, also `Set` and `Echo`.

### 3. The Alphabetical Number: Comparing Without `VAL`

```sh
; WRONG: true for n = 5, because "5" stands after "1"
If $n GT 10

; RIGHT
If $n GT 10 VAL
```

### 4. The Broken Argument: Substitution Without Quotes

```sh
; WRONG: with the argument "My Files" this becomes two words
Copy {from} RAM:

; RIGHT
Copy "{from}" RAM:
```

### 5. The Quitting Guest: `Quit` in an Inner Script

```sh
; WRONG in a script that is called with Execute: the caller ends too
If ERROR
  Quit 10
EndIf

; RIGHT: tell the caller through a variable, and jump to the end
If ERROR
  Set failed 1
  Skip done
EndIf
; ...
Lab done
```

**Why it fails**: both scripts run in the same shell, see [Step 6](#step-6-handle-errors).

---

## Troubleshooting

| Symptom | Cause | Cure |
|---|---|---|
| Script ends silently, code 0 | `$$` inside double quotes reached the shell | `$Process`, or `<$$>` together with `.KEY dummy` |
| Script ends in the middle | code 10 with the default limit | `FailAt 21` and a test |
| Outer script does not continue | inner script used `Quit` | jump to a label at the end instead |
| `If ERROR` never true | the command returned 5, or another command stands between | `If WARN`, directly after |
| `$name` appears in the output | variable undefined | `If SET name` |
| Number comparison wrong | `VAL` missing | add it |
| Command hangs without a window | requester for a missing volume | `NOREQ`; in programs `SetProcWindow(-1)` |
| Wrong version of a command runs | resident list, or `RAM:` in the path | `Which command`, `Resident` |

---

## Compared With Other Shells

Old scripts of 3.x run nearly unchanged: `Execute`, `.KEY`, `Skip`, `If` and resident commands behave as before. Three points differ. `*>` and `|` have a meaning now, as in 3.x since dos.library 45; the variable `OldRedirect` set to `ON` turns redirection off for the commands `Run`, `Pipe` and `Alias` and forbids the redirection of the error stream. Stack values from old scripts, such as `Stack 8192`, are below the OS 4 minimum; DOS raises them. And `CPU` has options that mean something only for 68k processors.

| AmigaOS shell | POSIX shell | Where the comparison ends[^others] |
|---|---|---|
| `$RC` | `$?` | set by every command, also by `Echo` |
| `FailAt` | `set -e` | on by default, with the limit 10 |
| `a \| b` with `IN:` | `a \| b` | commands read the pipe only if you name `IN:` |
| `*>file` | `2>file` | |
| `` `command` `` | `` `command` `` | line ends become spaces |
| `Set`, `SetEnv` | variable, `export` | a global variable is seen by all programs at once |
| `#?` | `*` | the *command* expands the pattern, not the shell |
| `*` | `\` | the escape character; the backslash is an ordinary character |
| `;` | `#` | starts a comment; it does not separate commands |
| `""` | `.` | the current directory |
| `/` | `..` | the parent directory |

There is no `&&`, there are no functions, and single quotes do not quote.

---

## FAQ

**Where do I put my own assigns?** Into `S:User-Startup`. Updates replace `S:Startup-Sequence`.

**How do I see which file a command name starts?** `Which command`. The order is the resident list, the current directory, then the path.

**How do I run a command in the background?** `Run >NIL: *>NIL: command`; see [Step 1](#step-1-redirect-output-and-errors).

**Why does a variable keep its value after the script?** `Execute` runs the script in your shell, not in a new one. Remove it with `UnSet`.

---

## What Is Not Known

Whether `OUT:` works in a shell with a window. Why the shell stops at a quoted `$$`. The exact limits of line length; not tested.

---

## References

- SDK 54.25: `shell.doc`, `dos.doc` (`System`, `RunCommand`, `ReadArgs`)
- Documentation of the installed system for `List`, `Sort`, `CountLines`, `ForEach`, `WBRun`, `WaitForPort`

## See Also

- [Processes](processes.md)
- [dos.library Overview](dos_overview.md)
- [DOS Boot](../02_boot/dos_boot.md)
- [Handlers and File Systems](handlers_and_filesystems.md)

[^dollar]: Tried with shell 53.15 on the emulated AmigaOne X5000; `<$$>` is documented in `shell.doc/EXECUTE`. All scripts here were run there, the main ones also under FE Update 2 on the emulated X5000 and Pegasos II. All tests ran without a console window.
[^path]: The path of our installations. `NewShell` and `_ShellWindow`: `shell.doc/NEWSHELL`. `LT` and `LE`: `shell.doc/IF`.
[^pipes]: Observed without a console window; `OUT:` was not tested with one. Redirection of `Run`: `shell.doc/RUN`; `_pchar` and `_mchar`: `shell.doc`.
[^vars]: List of variables from `shell.doc`; undefined variables, backticks and single quotes were tried.
[^if]: `shell.doc` as installed with the system. The last case, `If` without anything, was confirmed.
[^foreach]: Run in both versions; the cause of the crash was read in the disassembly of 53.4.
[^errors]: Return codes and the behavior of `Quit` observed on the running system.
[^commands]: OS 4: `shell.doc` and the command documentation installed with the system. 3.1: [AmigaOS 3.1 Command Reference](https://www.jaruzel.com/amiga/amiga-os-command-reference-help/). Later 3.x: [*Rom Kernel Reference Manual: DOS*, Thomas Richter](https://ftp.fau.de/aminet/docs/misc/rkrm-dos.pdf). The old `WaitForPort` without a time limit: [NewWait4Port](https://se.aminet.net/util/rexx/NewWait4Port.readme).
[^others]: POSIX: [Shell Command Language](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html). `*>` and `|` in 3.x: [*Rom Kernel Reference Manual: DOS*, Thomas Richter](https://ftp.fau.de/aminet/docs/misc/rkrm-dos.pdf), sections 15.1.1 and 15.1.2.
