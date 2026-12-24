[← Home](../README.md) · [Libraries](README.md)

# Scripting — ARexx Ports and Python

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE; arexx.class 53.5, rexxsyslib.library 53.4, Python 2.5.6

ARexx is a language from 1987. Its interpreter is still 68k code that runs under [Petunia](../04_executables/petunia_68k.md), and in our emulator an empty loop in it was 20 to 90 times slower than in Python. It is still worth supporting because of its message port. Commands are **text**, so a caller needs no header, no interface and no knowledge of processors. A program with an ARexx port can be controlled by any script, by any other program, and by Python, which speaks the same protocol on AmigaOS 4.

Opening such a port is little work. **arexx.class** gives a native program a complete one, with a command table and argument templates, in about 20 lines. Python 2.5.6 belongs to the system, with modules for ARexx, requesters, catalogs and icons. Below that, rexxsyslib.library has all 16 functions of 3.x, the six from V45 included, and no new ones; `GetRexxBufferFromMsg()` of 3.2 is missing ([API Coverage](../15_references/os3_api_coverage.md)).[^classage]

---

## Prerequisites

| Component | Where | Check |
|---|---|---|
| ARexx server | `SYS:System/RexxMast`, started by the Startup-Sequence | public port `REXX` exists |
| ARexx commands | `C:rx`, `rxc`, `rxlib`, `rxset`, `WaitForPort`, native from OS 4 | `rx "say 1+1"` prints 2 |
| Scripts | `REXX:`, assigned to `S:ARexx` | |
| arexx.class | `CLASSES:arexx.class` | `Version arexx.class` |
| Python | `C:Python`, `SOBJS:libpython25.so`, assign `PYTHON:` | `python -c "print 1+1"` |

If Python ends with a message about `libz.so.1`, see [Known Defects L2](../13_diagnostics/known_defects.md#l2-libzso1-is-missing).

---

## How a Command Travels

```mermaid
sequenceDiagram
    participant P as Program with arexx.class
    participant R as RexxMast, port REXX
    participant S as Script process
    P->>R: RexxMsg macro.rexx (AM_EXECUTE)
    R->>S: starts a process for the script
    S->>P: RexxMsg ADD 5 to port KBCOUNT
    P->>P: AM_HANDLEEVENT: ReadArgs, ac_Func()
    P-->>S: reply with rm_Result1, rm_Result2
    S->>S: RC and RESULT are set, next line
    S-->>P: reply to the first message: AREXX_ReplyHook
```

A `struct RexxMsg` is an Exec message with 16 argument slots, an action code and two results. What the second result means depends on the first, and this causes most errors:

| Case | `rm_Result1` | `rm_Result2` | In the script |
|---|---|---|---|
| success, a result was requested | 0 | **pointer** to an argument string, or 0 | `RC` = 0, `RESULT` set |
| success, no result requested | 0 | 0 | `RC` = 0 |
| error | severity 5, 10, 20 | **number** of the error | `RC` = severity, `RESULT` not set |

A script requests results only after `options results`. Without this line `RESULT` keeps its own name as value, as every ARexx variable that was never set.

The script waits until you reply. A program that does not look at its port, because it is computing or because a requester is open, stops every script that talks to it.

---

## Step 1: Choose Names

The **port** has the name of the program in capitals; arexx.class converts it. Without `AREXX_NoSlot` the class appends a number: `MYPROG.1`, `MYPROG.2`. This is right for programs that can run several times. With `AREXX_NoSlot, TRUE` the second instance gets `RXERR_PORT_ALREADY_EXISTS` (3).

**Commands** are in capitals, a verb first. Every program should know `QUIT`, `VERSION` and `HELP`; this is a convention, the class does not provide them. Their **templates** are those of a Shell command, see `ReadArgs()`. `/N` gives a pointer to an `int32`, `/S` a truth value, `/F` the rest of the line.[^names]

## Step 2: The Command Table

```c sdk=classes/arexx.h
struct ARexxCmd
{
    CONST_STRPTR ac_Name;        /* Command name */
    uint16       ac_ID;          /* Unique ID */
    VOID (*ac_Func)(struct ARexxCmd *, struct RexxMsg *);

    CONST_STRPTR ac_ArgTemplate; /* DOS-style argument template */
    uint32       ac_Flags;       /* Unused, make NULL */
    uint32      *ac_ArgList;     /* Result of ReadArgs() */
    int32        ac_RC;          /* Primary result */
    int32        ac_RC2;         /* Secondary result */
    STRPTR       ac_Result;      /* RESULT variable */
};
```

(The excerpt leaves out a comment of the header.) The class **writes** into the table: the last four fields are filled before and read after the call of your function. Therefore the table must not be `const`. The comment about registers A0 and A1 in the header is from the 68k version; a native function gets normal C arguments, as the example shows.

`ac_Result` must point to memory that is still valid after your function returns, so a local array is wrong. It need not live longer than the reply, because the class seems to copy the string.[^copy]

The second argument of your function, the `struct RexxMsg *`, may be NULL. Test it before you use it, for example to set variables.

## Step 3: The Event Loop

`AREXX_SigMask` gives a signal mask. Add it to your `Wait()` and call `AM_HANDLEEVENT` when it arrives. In a ReAction program it is one more bit next to `WINDOW_SigMask`; see [window.class and events](../08_gui/reaction_class_catalog.md).

---

## Complete Example: A Host That Runs a Macro

The program opens the port `KBCOUNT`, writes a small script to `RAM:` and starts it. The script then sends commands back to the program. A real program would let the user choose the script. Interfaces come from `-lauto`; arexx.class is opened by hand.

```c
#include <stdio.h>

#include <classes/arexx.h>
#include <dos/dos.h>
#include <intuition/classes.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <proto/intuition.h>
#include <proto/utility.h>
#include <rexx/errors.h>
#include <rexx/storage.h>
#include <utility/hooks.h>

#define SCRIPT "RAM:kbcount_test.rexx"

static const char script[] =
    "/* The comment in the first line is required */\n"
    "options results\n"
    "address 'KBCOUNT'\n"
    "'ADD 5'\n"
    "'ADD 7 TWICE'\n"
    "say 'sum is' result\n"
    "'ADD much'\n"
    "say 'wrong argument: rc' rc\n"
    "'NOSUCH'\n"
    "say 'unknown command: rc' rc\n"
    "exit 3\n";

enum { CMD_ADD = 1, CMD_QUIT };

static int32 counter;
static BOOL running = TRUE;
static TEXT result[16];                 /* must live until the reply is sent */

static void cmd_add(struct ARexxCmd *cmd, struct RexxMsg *msg)
{
    int32 value = *(int32 *)cmd->ac_ArgList[0];     /* /N gives a pointer */

    (void)msg;
    counter += cmd->ac_ArgList[1] ? 2 * value : value;
    IUtility->SNPrintf(result, sizeof(result), "%ld", counter);
    cmd->ac_Result = result;
}

static void cmd_quit(struct ARexxCmd *cmd, struct RexxMsg *msg)
{
    (void)cmd;
    (void)msg;
    running = FALSE;
}

static struct ARexxCmd commands[] = {
    { "ADD",  CMD_ADD,  cmd_add,  "VALUE/A/N,TWICE/S", 0, NULL, 0, 0, NULL },
    { "QUIT", CMD_QUIT, cmd_quit, NULL,                0, NULL, 0, 0, NULL },
    { NULL,   0,        NULL,     NULL,                0, NULL, 0, 0, NULL }
};

/* Called when a message that we have sent comes back.  This can also be an
   unknown command of the macro, which the class has passed on to REXX. */
static uint32 reply(struct Hook *hook, APTR object, APTR message)
{
    struct RexxMsg *rm = message;
    CONST_STRPTR what = rm->rm_Args[0];

    (void)hook;
    (void)object;
    if (IUtility->Stricmp(what, SCRIPT) != 0) {
        printf("passed on: \"%s\", rc %ld, rc2 %ld\n", what,
               rm->rm_Result1, rm->rm_Result2);
        return 0;
    }
    if (rm->rm_Result1 == 0)            /* now rc2 is a string or NULL */
        printf("macro finished, result \"%s\"\n",
               rm->rm_Result2 ? (STRPTR)rm->rm_Result2 : "");
    else
        printf("macro failed: rc %ld, error %ld\n",
               rm->rm_Result1, rm->rm_Result2);
    running = FALSE;
    return 0;
}

static BOOL write_script(void)
{
    BPTR f = IDOS->Open(SCRIPT, MODE_NEWFILE);

    if (f == ZERO)
        return FALSE;
    IDOS->Write(f, script, sizeof(script) - 1);
    return IDOS->Close(f) != 0;
}

int main(void)
{
    struct Hook reply_hook = { .h_Entry = reply };
    struct ClassLibrary *base;
    uint32 error = 0, mask = 0, got;
    STRPTR name = NULL;
    Object *port;

    base = (struct ClassLibrary *)IExec->OpenLibrary("arexx.class", 53);
    if (base == NULL)
        return RETURN_FAIL;
    port = IIntuition->NewObject(NULL, "arexx.class",
        AREXX_HostName,  "KBCOUNT",
        AREXX_NoSlot,    TRUE,          /* exactly this name, or fail */
        AREXX_Commands,  commands,
        AREXX_ReplyHook, &reply_hook,
        AREXX_ErrorCode, &error,
        TAG_DONE);
    if (port == NULL) {
        printf("no port, reason %lu\n", error);     /* 3: name is in use */
        IExec->CloseLibrary((struct Library *)base);
        return RETURN_FAIL;
    }
    IIntuition->GetAttrs(port, AREXX_SigMask, &mask,
                         AREXX_HostName, &name, TAG_DONE);
    printf("port %s is open\n", name);

    if (write_script()) {
        int32 rc = 0, rc2 = 0;

        /* No port name: the ARexx server.  ZERO: no output channel of our own */
        IIntuition->IDoMethod(port, AM_EXECUTE, SCRIPT, NULL,
                              &rc, &rc2, NULL, ZERO);
        if (rc != 0) {
            printf("macro not started: rc %ld, rc2 %ld\n", rc, rc2);
            running = FALSE;
        }
    } else {
        printf("cannot write %s\n", SCRIPT);
        running = FALSE;                /* no reply will ever come */
    }
    while (running) {
        got = IExec->Wait(mask | SIGBREAKF_CTRL_C);
        if (got & mask)
            IIntuition->IDoMethod(port, AM_HANDLEEVENT);
        if (got & SIGBREAKF_CTRL_C)
            running = FALSE;
    }
    printf("counter %ld\n", counter);
    IIntuition->DisposeObject(port);
    IExec->CloseLibrary((struct Library *)base);
    IDOS->Delete(SCRIPT);
    return RETURN_OK;
}
```

The script writes directly to the console, so its lines come first:[^example]

```text
sum is 19
wrong argument: rc 10
unknown command: rc 20
port KBCOUNT is open
passed on: "NOSUCH", rc 5, rc2 1
macro finished, result "3"
counter 19
```

`ADD much` never reached `cmd_add()`. The class called `ReadArgs()`, which refused, and replied with 10.

`NOSUCH` is not in the table. The class replied with 20 **and** sent the word to the ARexx server, which looked for a script of that name. This is the mechanism that makes macros look like commands. Its answer, 5 with error 1 ("program not found"), arrives in the hook.

**The order of the last replies is not fixed.** In a second run the macro ended before the answer for `NOSUCH`. So look into `rm_Args[0]` to see what a reply belongs to. If the macro ends first, the program ends while the other answer is still on its way. We expect `DisposeObject()` to wait for it, as it did for a running macro (see [Unknown or Not Tested](#unknown-or-not-tested)).

`exit 3` arrives as the *string* `"3"` with severity 0. So a script cannot report a failure with `exit 10`; the host would get the result `"10"`. `rx` behaves in the same way: for a script with `exit 10` it returned 0 to the Shell. The host must read the string, or the script must report by a command.

---

## Without the Class: rexxsyslib.library

For one script and one answer, `LaunchRexxScript()` with your own port is shorter:

```c fragment
struct RexxMsg *rm = IRexxSys->LaunchRexxScript("RAM:test.rexx one two", port,
                                                NULL, ZERO, ZERO);
if (rm != NULL) {
    IExec->WaitPort(port);
    rm = (struct RexxMsg *)IExec->GetMsg(port);
    /* rm->rm_Result1: severity, rm->rm_Result2: error number */
    IRexxSys->FreeRexxMsg(rm);
}
```

This function does **not** request a result string. A script with `return b a`, which returns text, therefore ended with severity 10 and error 47, "Arithmetic conversion error": without the flag `RXFF_RESULT` only a number may be returned. For a string, build the message with `CreateRexxMsg()`, `FillRexxMsg()` and `rm_Action = RXCOMM | RXFF_RESULT`, and send it to the port `REXX`. The library itself has a 68k part and a native part, `rexxsyslib.l.main` 53.3; a native program sees only the interface.[^launch]

---

## Python

`python script.py` starts Python 2.5.6 of 2014. It is a complete port for its time: `os`, `socket`, `threading`, `urllib2`, `xml.dom.minidom`, `zlib` and `hashlib` can be imported. Not present are `json`, `ssl`, `sqlite3`, `ctypes`, `curses` and `Tkinter`; the first two came with Python 2.6 anyway. In exchange there are modules for the Amiga:[^python]

| Module | Content | Note |
|---|---|---|
| `amiga` | the base of `os`, plus `getcpu()`, `getmachine()`, `getports()`, `waitforport()` | `getcpu()` gave "Freescale P50XX (E5500 core)" |
| `arexx` | `dorexx()`, `Port`, `Msg` | client and host |
| `asl` | `FileRequest()`, `MessageBox()` | both wait for the user |
| `catalog` | `OpenCatalog()`, `GetString()` | the keyword is `language`; the document says `languagename`, which raises `TypeError` |
| `icon` | `DiskObject` with `tooltypes`, `deftool`, `stacksize`, `PutIcon()` | |

### Python as a Client

`dorexx(port, command, scope)` returns three values, severity, error and result:

| Call | Return value |
|---|---|
| `dorexx('REXX', 'return 3*4')` | `(0, None, '12')` |
| `dorexx('WORKBENCH', 'GETATTR APPLICATION.SCREEN')` | `(0, None, 'Workbench')` |
| `dorexx('WORKBENCH', 'NOSUCH')` | `(10, 209, None)` |
| `dorexx('NOPORT', 'X')` | exception `LookupError` |

The first call shows a useful trick: the port `REXX` runs any line of ARexx, so Python can use function libraries that exist only for ARexx.

With a dictionary as the third argument, a host can set variables. Stems become nested dictionaries:

```python
import arexx
d = {}
arexx.dorexx('WORKBENCH', 'GETATTR WINDOWS STEM W', d)
print d      # {'W': {'COUNT': '1', '0': 'root', 'ACTIVE': '', 'LASTACTIVE': ''}}
```

### Python as a Host

This host stores values for other programs, and the ARexx script below it uses them:

```python
# kbhost.py - an ARexx host with a small command set
import arexx
import sys

port = arexx.Port('KBPY')
if port.name != 'KBPY':                 # the name was in use: now KBPY.1
    port.close()
    sys.exit(10)

store = {}
running = True
while running:
    port.wait(10 * 1000000)             # microseconds, 0 waits forever
    msg = port.getmsg()
    if msg is None:                     # timeout
        break
    words = msg.msg.split(None, 2)
    command = words and words[0].upper() or ''
    if command == 'SET' and len(words) == 3:
        store[words[1]] = words[2]
        msg.reply()
    elif command == 'GET' and len(words) == 2:
        if words[1] in store:
            msg.reply(store[words[1]])
        else:
            msg.error(5)
    elif command == 'QUIT':
        running = False
        msg.reply()
    else:
        msg.error(20)
port.close()
```

```rexx
/* client */
options results
address command 'WaitForPort KBPY'
address 'KBPY'
'SET color light blue'
'GET color'
say 'get' rc result
'GET size'
say 'missing' rc
'QUIT'
```

```text
get 0 light blue
  9 *-* 'GET size';
+++ Command returned 10
missing 10
```

The two lines in the middle are from ARexx itself. It reported the command because of the severity 10, and the script went on. (The number 9 is from the tested script, which had two more `say` lines.)

**`msg.error(n)` loses its argument.** `error(5)` and `error(20)` both arrived as severity 10 with error 0. If the caller must know the reason, use `reply()` with a text such as `ERROR not found`. Note also that `Port('KBPY')` does not fail if the name exists. It becomes `KBPY.1`, so check `port.name`. The time for `wait()` is in microseconds.

### What Does Not Work

**`subprocess`** can be imported, but `call()` and `Popen()` end with `IOError: [Errno 78] Function not implemented`, because `fcntl()` has no such command. Use `os.popen(command).read()`, which works. `os.system()` works too and returns the DOS return code itself, 20 for a failed `List`, not the shifted value of Unix.

`os.path.join('RAM:', 'a', 'b')` gives `RAM:a/b` correctly. A component that starts with `/` is **not** absolute as on Unix; on AmigaOS it means the parent directory.

This Python is from 2014 at the latest and has no TLS module. Do not read untrusted data from the network with it.

---

## ARexx or Python

| Task | Choice |
|---|---|
| Connect two programs with ports | ARexx: `address` changes the partner in one line |
| Macro inside your program | ARexx: started by `AM_EXECUTE`, finds the port by itself |
| Process files, text, XML, network | Python |
| Speed | Python: 100,000 empty loops in 0.02 s; ARexx 1.6 s in six runs, 0.36 s in an earlier one (emulated) |
| Precise decimal arithmetic | ARexx: `numeric digits` |
| Must run without the user's preparation | both are on the system disk |

A new program should offer an **ARexx port** in either case, because both languages reach it.[^speed]

---

## Troubleshooting

| Symptom | Cause | Solution |
|---|---|---|
| `rx file` returns 5 and prints nothing | the first line is not a comment | start with `/* ... */` |
| `RESULT` is the word RESULT | no `options results` | add it |
| Error 13, "Host environment not found" | program not started, or its port has a number | `WaitForPort`, or `show('P')` for the list |
| The script stops at a command forever | the host does not reply | the host must call `AM_HANDLEEVENT`; never open a modal requester in a command function |
| Commands arrive in capitals or changed | ARexx evaluates words that are not in quotes | put quotes around commands |
| `RC` 20 for a correct command | name is not in the table, or the table has no NULL end | check `ac_Name` |
| A port remains after a crash | nobody removed it | the next `AddPort` with this name gets a number or fails; restart |

### A Script Is Not a Shell Command

`rx` passes one line to ARexx, and quotes have a meaning there:[^rx]

| Command | Result |
|---|---|
| `rx "RAM:my script.rexx"` | the script runs |
| `rx "RAM:my script.rexx" one two` | the script does not run, no message, return code 0 |
| `rx "RAM Disk:plain.rexx" one` | error 41, "Invalid expression", return code 10 |
| `rx RAM:plain.rexx one` | the script runs and gets `one` |

So a name in quotes works only without arguments. Use names without spaces for macros that take arguments.

---

## Unknown or Not Tested

What happens when a macro sends a command to a program that is already in `DisposeObject()`? With a macro that only waited two seconds, `DisposeObject()` blocked until the macro had ended, and the reply hook was not called. End your macros first, or wait for the hook.

The requesters of the module `asl` need a user and were not tried. Whether native ARexx function libraries (with an interface instead of an offset) are possible is open. The function `ADDLIB()` takes an offset, `-30`, which is a jump table entry; locale.library still provides one for this purpose.[^open]

## References

- SDK 54.25: `classes/arexx.h`, `rexx/storage.h`, `rexx/errors.h`, `Examples/GUI/ARexx`, `Examples/Python`
- SDK 54.25 autodocs: `arexx_cl.doc`, `rexxsyslib.doc`
- `SYS:Documentation/Python/AmigaPython.txt` on the system disk

## See Also

- [Petunia and 68k programs](../04_executables/petunia_68k.md)
- [application.library](../08_gui/application_library.md): messages between programs without ARexx
- [ReAction classes](../08_gui/reaction_class_catalog.md)
- [Locale and Character Sets](locale_and_charsets.md)

[^classage]: The autodoc of arexx.class still mentions V40, so the class is older than AmigaOS 4; here it is always present and native. Unless a footnote says otherwise, results are from the emulated X5000.
[^names]: `arexx_cl.doc`, also for the NULL message in step 2.
[^copy]: Our conclusion: a reply needs an argument string, and the SDK example returns constants.
[^example]: Run on the emulated X5000, and with arexx.class 53.6 on the emulated Pegasos II. That `exit 10` reaches a host as a string is concluded from `exit 3`; the return code of `rx` was observed.
[^launch]: Script and library version tried on the emulated X5000.
[^python]: Imports and calls tried on the emulated X5000. The modules are described in `SYS:Documentation/Python/AmigaPython.txt`.
[^speed]: Loops timed on the emulated X5000. The advice about untrusted data above is ours.
[^rx]: Each line was typed in a Shell on the emulated X5000.
[^open]: `DisposeObject()` was tried with arexx.class 53.5. The jump table entry: `locale.doc`.
