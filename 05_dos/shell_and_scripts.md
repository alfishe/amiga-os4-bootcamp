[← Home](../README.md) · [DOS](README.md)

# Shell and Scripts — Redirection, Pipes, Variables, Failure

> **Type**: guide
> **Applies to**: AmigaOS 4.1 FE; tested with shell 53.15 on the emulated AmigaOne X5000; the main scripts also under FE Update 2 on the emulated X5000 and Pegasos II, with the same results. All tests ran scripts without a console window

## Overview

Put `Echo "$$"` into a script and start it. The script ends at this line. No message, return code 0, and the caller believes that everything was done `[Live]`. Adding a `.KEY` line does not help. The form that works is `<$$>`, with brackets **and** with a `.KEY` line, because then `Execute` replaces it before the shell sees the line. A `$$` in double quotes that reaches the shell stops the script.

The OS 4 shell looks like the one of 3.x and runs its scripts. It has gained what was missing most: pipes with `|`, a separate error stream, `LT`, `MATCHES` and `CONTAINS` in `IF`, a history with files, and a directory stack. What it did not gain is a new language. A script is still a list of lines that a very simple reader goes through, and nearly all surprises come from that.

This guide shows how to write a script that handles arguments and errors correctly. Programs that start shell commands are the subject of [Processes](processes.md).

## Prerequisites

- A shell window, or a program that calls `SystemTags()`.
- The version: `Echo $_ShellVersion`. The operators `LT` and `LE` need 53.8 `[AutoDoc: shell.doc/IF]`.
- A test directory in `RAM:`. Scripts with `Delete` belong there first.

## Which File Runs When

| File | Runs | Put in here |
|---|---|---|
| `S:Startup-Sequence` | once, at boot | nothing; updates replace it |
| `S:User-Startup` | once, called by the first | assigns, paths |
| `S:Network-Startup` | once, in the background | network |
| `S:Shell-Startup` | for every new shell window | aliases, prompt, local variables |

The boot part is described in [DOS Boot](../02_boot/dos_boot.md). `NewShell FROM file` uses another file than `S:Shell-Startup`; the variable `_ShellWindow` sets the window for all new shells `[AutoDoc: shell.doc/NEWSHELL]`.

A command given without a path is searched in this order: resident list, current directory, the directories of `Path`. On the test systems the path begins with the current directory, `RAM:` and `C:` `[Live]`. `RAM:` stands before `C:`, so a file `RAM:Copy` hides the real command.

## Step 1: Redirect Output and Errors

| Form | Effect |
|---|---|
| `>file` | output into a new file |
| `>>file` | append |
| `<file` | input from a file |
| `*>file` | **error output** into a file, new against 3.x |
| `*>NIL:` | drop error output |

```sh
Type RAM:nix >RAM:T/out *>RAM:T/err
```

`RAM:T/err` then contains `[Live]`:

```text
TYPE: Could not open input file "RAM:nix".
TYPE: object not found
```

A background command keeps the window open as long as it holds one of its streams. So both must go: `Run >NIL: *>NIL: command` `[AutoDoc: shell.doc/RUN]`.

Not every program uses the error stream. If none is set, error texts go to the normal output.

## Step 2: Connect Commands

`a | b` feeds the output of `a` into `b`. AmigaOS commands do not read their standard input by themselves; they want a file name. The name for the pipe is `IN:`.

```sh
List S: LFORMAT "%N" | Search IN: startup NONUM
Type S:User-Startup | Type IN: NUMBER
Type RAM:T/list | Sort IN: RAM:T/sorted
```

What worked and what did not `[Live]`:

| Command after the pipe | Result |
|---|---|
| `Type IN:`, `Search IN: text`, `Copy IN: file`, `Sort IN: file` | as expected |
| `Sort IN: OUT:` | return code 0, **output lost** |
| `Copy IN: OUT:`, `Echo x >OUT:` | return code 10; `Copy` reports 218, device not mounted |
| `CountLines IN:` | fails with error 212, object wrong type |
| `Echo x \| Echo y` | prints only `y`; `Echo` reads no input |

`OUT:` was tested without a console window. Whether it works with one was not tested. Use a file, or leave the output name out.

The return code of a pipe is that of the last command. With `NoSuchCmd | Type IN:` the code was 0; with `Type file | NoSuchCmd` it was 10 `[Live]`. An error on the left side is lost. Where it matters, use a temporary file and two lines.

The variables `_pchar` and `_mchar` set the characters for pipes and for merging outputs `[AutoDoc: shell.doc]`. In tests with `_mchar` set to `||` one of the two outputs was missing; do not rely on it.

## Step 3: Take Arguments

```sh
.KEY from/A,to/A,pat,quiet/S
.DEF pat "#?"
.BRA {
.KET }
```

- `.KEY` is a template as for `ReadArgs()`: `/A` required, `/K` with keyword, `/S` switch, `/N` number, `/M` many. It must be the first line.
- `<name>` in the text is replaced before the line runs. `.BRA` and `.KET` change the brackets. Do this always: `<` and `>` are also redirections.
- `.DEF` gives a default.
- `<$$>` is the shell number, for names of temporary files. It needs the `.KEY` line and the brackets; the variable `$Process` holds the same number and needs neither `[AutoDoc: shell.doc/EXECUTE]` `[Live]`.
- Without them, `"$$"`, `"a $$ b"` and `"<$$>"` in double quotes ended the script silently; `"$$x"` did not, but printed `0`. The same happened in a command string given to `SystemTags()`, so this is the shell, not `Execute`. Outside quotes `Echo $$` printed `$$`. Write `*$$` for the text itself `[Live]`.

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

With the S protection bit, set by `Protect file ADD S`, the script starts by its name, without `Execute`.

## Step 4: Use Variables

| | Local | Global |
|---|---|---|
| Set, read, remove | `Set`, `Get`, `UnSet` | `SetEnv`, `GetEnv`, `UnSetEnv` |
| Valid | this shell and its children | all programs |
| Survives a reboot | no | with `SetEnv SAVE` |
| Same name | **wins** | hidden |

`$name` or `${name}` inserts the value. An undefined variable is not empty: the text `$name` stays `[Live]`. Therefore set a variable before you test it, or ask with `If SET name`.

Backticks insert the output of a command; line ends become spaces: ``Set files `List S: LFORMAT %N` `` `[Live]`. Calculation goes the same way: ``Set n `Eval $n + 1` ``.

Useful variables that the shell sets: `RC`, `Result2`, `Process`, `_RunTime`, `_ShellVersion`, `_LastCommand` `[AutoDoc: shell.doc]`.

The escape character is `*`: `*"` a quote, `*N` a new line, `*$` a dollar sign, `**` the asterisk. Single quotes have no meaning: `Echo '$n'` printed the quotes and the value `[Live]`.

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

`[Live]`. More conditions:

| Condition | True if |
|---|---|
| `"a" EQ "b"` | equal, case ignored; `CASE` changes this |
| `GT`, `GE`, `LT`, `LE` | as a string, or with `VAL` as a number |
| `name MATCHES "#?.txt"` | the pattern fits |
| `text CONTAINS part` | part of the string |
| `EXISTS path NOREQ` | the object exists; `NOREQ` prevents the requester for a missing volume |
| `SET name` | the variable exists |
| `WARN`, `ERROR`, `FAIL` | the last return code is at least 5, 10, 20 |

Put both sides in quotes. An empty value without quotes makes the line incomplete. A text without a condition (`If test`) has unpredictable results, and `If` with nothing at all is always false `[shell.doc of the installed system]`; the second case was confirmed `[Live]`.

Loops are made with `Lab` and `Skip name BACK`. A counting loop with `Eval` ran as expected `[Live]`. `ForEach` is an external command for lists and counted loops. **Always give `STEP`**: `ForEach i FROM 1 TO 3 STEP 1 COM "Echo n$i"` works in 53.3 and 53.4 `[Live]`. Without `STEP` the command reads the missing number through a null pointer and crashes, in both versions `[Live]`; the cause was read in 53.4 `[RE]` ([F2](../13_diagnostics/known_defects.md#f2-foreach)).

## Step 6: Handle Errors

The default limit is 10: a command that returns 10 or more ends the script. `FailAt 21` lets the script continue after any normal error, so that `If ERROR` can be reached at all. The rules that matter:

1. **Test directly after the command.** Each command sets `RC`, also `Set` and `Echo`.
2. **Know the code of the command.** `Copy` returned only 5 when it could not write a file, but 20 for a missing source or a target volume that does not exist; `Delete` 5 for a missing file, an unknown command 10 `[Live]`. After `Copy`, test for `WARN`, which covers both, not for `ERROR`.
3. **`Quit` ends everything.** `Execute` does not start a second shell; the inner script runs in the same one. A `Quit 5` in the inner script also ended the outer script, with code 5. This was the same for a script started through its S bit `[Live]`. An error above the limit does the same.
4. Because it is the same shell, variables set by the inner script are visible afterward `[Live]`.

An inner script that may fail or quit on its own needs its own shell. `Run` provides one, but does not wait. A program can use `SystemTags()`.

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

Started as `Execute backup S: RAM:T/bk PAT "#?p"`, where a directory with the name of the first file already existed in the target `[Live]`:

```text
Shell-Startup 292
user-startup 709
Network-Startup Dir
some files were not copied
```

The return code was 10. Without the obstacle all three files were listed and the code was 0.

Why it is written this way:

- `bad` is set inside the generated script and read outside. That works only because both run in one shell.
- The test follows every single `Copy`. One test after `Execute` would see only the last file.
- `*N` inside `LFORMAT` creates several lines per file.
- The inner script never calls `Quit`, so the temporary file is always deleted.
- A file name that contains `"` or `*` still breaks the generated lines.

## New Commands Against 3.x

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
| `WaitForPort` | wait for the message port of a program |

`[AutoDoc: shell.doc]`, and the command documentation of the test system. The comparison is with the 3.1 command set. Several of these existed in 3.5 and 3.9 already.

### Is It a Full Equivalent of 3.x?

For scripts nearly: `Execute`, `.KEY`, `Skip`, `If` and resident commands behave as before. Three points differ. `*>` and `|` have a meaning now; the variable `OldRedirect` set to `ON` turns the new redirection off for `Run`, `Pipe` and `Alias`. Stack values from old scripts, such as `Stack 8192`, are below the OS 4 minimum; DOS raises them. And `CPU` has options that mean something only for 68k processors.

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

### For Users of a POSIX Shell

- There is no `&&`, `;` starts a comment, and there are no functions.
- Single quotes do not quote; the backslash is an ordinary character.
- Patterns are `#?`, not `*`, and the *command* expands them, not the shell.
- `$RC` corresponds to `$?`, and `FailAt` to `set -e`, but it is on by default.
- The current directory is not `.` but `""`; the parent is `/`.

## What Is Not Known

- Whether `OUT:` works in a shell with a window.
- Why the shell stops at a quoted `$$`.
- The exact limits of line length; not tested.

## References

- SDK 54.25: `shell.doc`, `dos.doc` (`System`, `RunCommand`, `ReadArgs`)
- Documentation of the test system for `List`, `Sort`, `CountLines`, `ForEach`, `WBRun`, `WaitForPort`
- Guest runs of all scripts shown, shell 53.15 `[Live]`

## See Also

- [Processes](processes.md)
- [dos.library Overview](dos_overview.md)
- [DOS Boot](../02_boot/dos_boot.md)
- [Handlers and File Systems](handlers_and_filesystems.md)
