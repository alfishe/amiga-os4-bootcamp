[← Home](../README.md) · [DOS](README.md)

# File Notification — StartNotify, Signals, Messages, Hooks

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; described for dos.library 53.158. Differences of 54.112 are marked

## Overview

File notification lets a program sleep until a certain file or directory changes. It names a path, says how it wants to be told, and dos.library reports each change: a new version of a settings file, a finished download, a file that was deleted. Editors, preferences programs and file managers need it to show what is really on the disk.

Without it a program would have to look again and again whether the date of the file is different. This costs processor time and disk accesses, and it still notices the change late. With notification the program does nothing until a signal arrives.

The call is `IDOS->StartNotify()`, with a structure of the type `NotifyRequest`; `IDOS->EndNotify()` ends it. The path does not have to exist yet. A request for `RAM:nodir/sub/f` was accepted before any of the three existed, and it fired when the file was created.[^exist]

The report says *that* something has changed, and only one of the three methods says *what*. So the normal reaction is to examine the object again, as described in [Examining Objects](examining_objects.md). You should know [signals and messages](../03_exec/messages_and_signals.md).

---

## Basic Use

```c fragment
/* Excerpt: bit is a signal bit from AllocSignal(); needs error checks */
struct NotifyRequest *nr = IDOS->AllocDosObjectTags(DOS_NOTIFYREQUEST,
    ADO_NotifyName,         "PROGDIR:settings.txt",
    ADO_NotifyMethod,       NRF_SEND_SIGNAL,
    ADO_NotifyTask,         IExec->FindTask(NULL),
    ADO_NotifySignalNumber, bit,
    TAG_DONE);

if (IDOS->StartNotify(nr)) {
    IExec->Wait(1UL << bit);        /* sleeps until the file changes */
    IDOS->EndNotify(nr);
}
IDOS->FreeDosObject(DOS_NOTIFYREQUEST, nr);
```

A [complete program](#complete-example-watch-one-file) follows below. Which method fits is shown under [Signal, Message or Hook](#signal-message-or-hook).

### The Flags

| Flag in `nr_Flags` | Tag of `AllocDosObjectTags()` | Meaning |
|---|---|---|
| `NRF_SEND_SIGNAL`, `NRF_SEND_MESSAGE`, `NRF_CALL_HOOK` | `ADO_NotifyMethod` | the method; exactly one of them |
| `NRF_WAIT_REPLY` | `ADO_NotifyWaitReply` | with messages: do not queue further ones while one is unanswered |
| `NRF_NOTIFY_INITIAL` | `ADO_NotifyInitial` | send one notification at the start |
| `NRF_DOS_NOTIFY_ONLY` | `ADO_DOSMethodOnly` | use the service of dos.library, even if the file system has its own (V52.33+) |

### The Name

The name is evaluated once, in `StartNotify()`, relative to the current directory of the caller. DOS resolves assigns at this moment and keeps the absolute path in `nr_FullName`; an assign that is changed later does not move the request. Trailing slashes are removed. The string and, with `NRF_CALL_HOOK`, the hook are not copied, so both must stay in memory until `EndNotify()`.[^name]

---

## How It Works

On 3.x this was the job of each file system. From 52.33 on, dos.library has a notification service of its own, the process `dos_filedir_notify`, which takes over when a file system refuses a request. This has become the normal case: `RAM:`, `ENV:` and SFS (SmartFilesystem) leave the work to DOS, with 54.112 NGFS (NGFileSystem) too, and only FFS (FastFileSystem) served requests itself; the [File System Catalog](filesystem_catalog.md) describes the three. The flag `NRF_DOS_NOTIFY_ONLY` in the request tells you who does it.[^notify]

The service sees changes that go through dos.library on this machine. A change by another computer on a network volume, or by a program that writes to the block device, must stay invisible to it; that is our conclusion from the way it works:

```mermaid
sequenceDiagram
    participant C as changing program
    participant D as dos.library
    participant N as dos_filedir_notify
    participant W as watching program
    W->>D: StartNotify()
    C->>D: Open(), Write()
    Note over D: no notification
    C->>D: Close() after a change
    D--)N: message about the change
    D-->>C: returns, the program goes on
    N->>N: compare with the names of all requests
    alt NRF_SEND_SIGNAL
        N--)W: signal
    else NRF_SEND_MESSAGE
        N--)W: message
        W-->>N: ReplyMsg()
    else NRF_CALL_HOOK
        N->>N: call the hook
        Note over N: the hook runs here.<br/>Until it returns,<br/>nobody else is notified
    end
```

---

## What Triggers a Notification

The same events trigger a request on the file and one on its directory:[^trigger]

| Event | Signal |
|---|---|
| `Open()` as new file, `Write()` | no |
| `Close()` after a change | **yes** |
| open and close without a change | no |
| comment, protection bits | yes |
| rename away, rename back, delete | yes |
| change in a subdirectory | no |

So a long download is reported once, at its end. The report itself is quick: the signal mostly came 0.25 to 0.3 ms after `Close()`, the call of a hook after 0.15 to 0.25 ms, in the emulator.

---

## Signal, Message or Hook

| Method | Good for | Mind |
|---|---|---|
| `NRF_SEND_SIGNAL` | a program with one event loop | several changes can become one signal; no information on what changed |
| `NRF_SEND_MESSAGE` | several requests at one port | reply to each message that you took from the port, before `EndNotify()`; that call replies to those still queued |
| `NRF_CALL_HOOK` | to learn name and kind of the change | runs in the process `dos_filedir_notify` or in that of the file system, not in yours |

### Receiving Messages

With `NRF_SEND_MESSAGE` the tag `ADO_NotifyPort` names a message port of your program. Each change arrives there as a `struct NotifyMessage`. Its field `nm_NReq` points back to the request that fired, so several requests can share one port, and `nr_UserData` of the request (tag `ADO_NotifyUserData`) is free for a number or pointer of your own:[^message]

```c sdk=dos/notify.h
struct NotifyMessage
{
    struct Message nm_ExecMessage;
    uint32         nm_Class;
    uint16         nm_Code;
    struct NotifyRequest * nm_NReq; /* Don't modify request while active ! */
```

```c fragment
/* Excerpt: port is a message port; the requests were made with
   ADO_NotifyMethod, NRF_SEND_MESSAGE and ADO_NotifyPort, port */
struct NotifyMessage *nm;

IExec->WaitPort(port);
while ((nm = (struct NotifyMessage *)IExec->GetMsg(port)) != NULL) {
    struct NotifyRequest *which = nm->nm_NReq;   /* the request that fired */
    IExec->ReplyMsg(&nm->nm_ExecMessage);        /* reply first, then work */
    reload(which->nr_Name, which->nr_UserData);  /* a function of your program */
}
```

The message does not say what happened to the object, only to which request. If your program reacts slowly, `ADO_NotifyWaitReply, TRUE` keeps DOS from queuing a second message for a request while the first is unanswered.

### Attaching a Hook

A *hook* is a `struct Hook` with a function pointer in `h_Entry` and a free word in `h_Data`; [utility.library](../11_libraries/utility_library.md) describes it. With `NRF_CALL_HOOK` the tag `ADO_NotifyHook` takes its address. The function gets the hook, a reserved pointer, and the message described below:

```c fragment
/* Excerpt. The function runs in a process of the system: copy and return */
static int32 changed(struct Hook *hook, APTR reserved, struct NotifyHookMsg *msg)
{
    struct MyState *state = hook->h_Data;        /* your own data */
    note_change(state, msg->nhm_Action, msg->nhm_Name);
    return 0;
}

static struct Hook hook = { .h_Entry = (HOOKFUNC)changed };   /* must outlive the request */

hook.h_Data = state;
nr = IDOS->AllocDosObjectTags(DOS_NOTIFYREQUEST,
    ADO_NotifyName,    "RAM:T",
    ADO_NotifyMethod,  NRF_CALL_HOOK,
    ADO_NotifyHook,    &hook,
    ADO_DOSMethodOnly, TRUE,                     /* hooks for files too, see below */
    TAG_DONE);
```

### What a Hook Reports

The hook gets a `struct NotifyHookMsg` with the size of the structure, the action and the name of the object, and should return 0:

```c sdk=dos/notify.h
struct NotifyHookMsg
{
    int32         nhm_Size;         /* Size of data structure */
    int32         nhm_Action;       /* What happened (see below) */
    CONST_STRPTR  nhm_Name;         /* The name of the object */
};
```

The actions are `NHM_ACTION_INITIAL` (−1), `NHM_ACTION_ADD` (0), `NHM_ACTION_CHANGE` (1) and `NHM_ACTION_DELETE` (2).

Only the hook tells you what happened, and it has its own idea of it. With a hook on a directory the calls were, in order:

```text
new file:       action 0 (add)     'new'
written again:  action 0 (add)     'new'
renamed:        action 2 (delete)  'new',   action 0 (add) 'new2'
comment:        action 1 (change)  'new2'
deleted:        action 2 (delete)  'new2'
```

Opening an existing file with `MODE_NEWFILE` reports "add", not "change". A program that counts files must check its own list. Versions of dos.library between 54.112 and 54.136 could also report wrong object names, see [Regressions](../16_updates/regressions.md).

The hook holds up the notification service for everybody. Copy the name into a message for your own process and return.

Not every file system that serves requests itself supports hooks, and some support them only for directories. With `ADO_DOSMethodOnly, TRUE`, dos.library serves the request, and hooks work for files and directories.[^hooks]

---

## Complete Example: Watch One File

The program reports the size of a file after each change, until Ctrl-C.

```c
#include <dos/dos.h>
#include <dos/dostags.h>
#include <dos/notify.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <stdio.h>

static void report(CONST_STRPTR name)
{
    struct ExamineData *ed = IDOS->ExamineObjectTags(
        EX_StringNameInput, name, TAG_DONE);

    if (ed != NULL) {
        printf("%s: %lld bytes\n", name, ed->FileSize);
        IDOS->FreeDosObject(DOS_EXAMINEDATA, ed);
    } else {
        printf("%s: gone, error %ld\n", name, IDOS->IoErr());
    }
    fflush(stdout);
}

int main(int argc, char **argv)
{
    CONST_STRPTR name = argc > 1 ? argv[1] : "RAM:T/watched";
    int    rc = RETURN_FAIL;
    int8   bit = IExec->AllocSignal(-1);

    if (bit == -1)
        return rc;

    struct NotifyRequest *nr = IDOS->AllocDosObjectTags(DOS_NOTIFYREQUEST,
        ADO_NotifyName,         name,
        ADO_NotifyMethod,       NRF_SEND_SIGNAL,
        ADO_NotifyTask,         IExec->FindTask(NULL),
        ADO_NotifySignalNumber, bit,
        TAG_DONE);

    if (nr != NULL) {
        if (IDOS->StartNotify(nr)) {
            uint32 got;
            printf("watching %s (%s)\n", nr->nr_FullName,
                   (nr->nr_Flags & NRF_DOS_NOTIFY_ONLY) ? "dos.library"
                                                        : "file system");
            fflush(stdout);
            do {
                got = IExec->Wait((1UL << bit) | SIGBREAKF_CTRL_C);
                if (got & (1UL << bit))
                    report(name);        /* one signal can stand for many changes */
            } while (!(got & SIGBREAKF_CTRL_C));
            IDOS->EndNotify(nr);
            rc = RETURN_OK;
        } else {
            IDOS->PrintFault(IDOS->IoErr(), name);
        }
        IDOS->FreeDosObject(DOS_NOTIFYREQUEST, nr);
    }
    IExec->FreeSignal(bit);
    return rc;
}
```

It links with `-lauto`. With a script that creates, extends and deletes the file, it prints:

```text
watching RAM:T/watched (dos.library)
RAM:T/watched: 6 bytes
RAM:T/watched: 12 bytes
RAM:T/watched: gone, error 205
```

---

## Variables in ENV:

Do not use `StartNotify()` for the variables in `ENV:` and `ENVARC:`. The autodoc warns that it may cease to work there, because the variables are to be moved from files into memory. Use `NotifyVar()`, which takes a hook and no request structure:

```c fragment
/* Excerpt: the hook is called as func(hook, userdata, name) */
static void var_changed(struct Hook *hook, APTR userdata, CONST_STRPTR name)
{
    IExec->Signal((struct Task *)hook->h_Data, SIGBREAKF_CTRL_F);   /* tell the owner */
}

static struct Hook var_hook = { .h_Entry = (HOOKFUNC)var_changed };

var_hook.h_Data = IExec->FindTask(NULL);
if (IDOS->NotifyVar("MyProgram/language", &var_hook, NV_ADD_NOTIFY, NULL)) {
    /* ... run ... */
    IDOS->NotifyVar(NULL, &var_hook, NV_REMOVE_NOTIFY_HOOK, NULL);   /* before the exit */
}
```

The name is that of the variable, without `ENV:`; the variable need not exist yet. End the notification before the program exits, in the process that started it, since the hook is code of your program. The constants are in `dos/var.h`.

The hook runs in the process that changes the variable. It reacts to `SetVar()`, `DeleteVar()` and the command `SetEnv`, but **not** to `Echo >ENV:name`, which is a file operation and bypasses the variable functions.[^notifyvar]

---

## When to Use Notification, and When Not

| Situation | Use |
|---|---|
| your own settings file, changed by a preferences program | notification on the file, method signal |
| a window that shows a directory | notification on the directory, then a new [scan](examining_objects.md) |
| a variable in `ENV:` | `NotifyVar()` |
| a 3.x program that patched `Open()` or `Close()` of dos.library with `SetFunction()` to see changes | notification on the directory with a hook; native programs do not pass through such a patch, see [What Replaces a SetFunction() Patch](../03_exec/patching_system_functions.md#what-replaces-a-setfunction-patch) |
| end of a process, or a new volume | `NotifyProcListChange()`, `NotifyDosListChange()`, see [Inside dos.library](dos_internals.md#change-signals-come-in-steps-of-half-a-second) |
| a whole directory tree | one request per directory; a request does not descend |
| progress of a growing file | not possible: only `Close()` is reported. Ask the writing program, or poll the size |
| changes made by another computer | do not rely on it; poll with a long interval |

---

## Best Practices

1. Start the notification first, then read the file.
2. After each signal examine the object again; one signal can stand for many changes.
3. Expect that the file is gone when you look.
4. Keep the request unchanged and in memory until `EndNotify()` has returned.
5. Reply to every message that you took from the port, before `EndNotify()`.
6. In a hook, copy the name and return at once.
7. Get the structure from `AllocDosObjectTags()`, since it may grow.

---

## Pitfalls

### 1. The Blind Moment: Notification Without a First Look

```c fragment
/* WRONG: excerpt. A change between the two lines is lost */
LoadSettings(name);
IDOS->StartNotify(nr);

/* RIGHT */
IDOS->StartNotify(nr);
LoadSettings(name);
```

**Why it fails**: a change between both steps is reported to nobody. Start first, then read, then wait. Or set `NRF_NOTIFY_INITIAL`.

### 2. The Living Request: Modifying a Request in Use

```c fragment
/* WRONG: excerpt */
nr->nr_Name = nextName;
IDOS->StartNotify(nr);

/* RIGHT: one request per name */
IDOS->EndNotify(nr);
IDOS->FreeDosObject(DOS_NOTIFYREQUEST, nr);
nr = IDOS->AllocDosObjectTags(DOS_NOTIFYREQUEST, ADO_NotifyName, nextName,
                              /* ... method, task, signal ... */ TAG_DONE);
```

**Why it fails**: DOS keeps the pointer, not a copy. The structure and your signal number must live until `EndNotify()`, so freeing it without this call is just as wrong.

### 3. The Hook That Works: Real Work in `NRF_CALL_HOOK`

```c fragment
/* WRONG: excerpt, in the hook */
ReloadEverything(name);

/* RIGHT: hand the work to your own process */
CopyName(message, name);
IExec->PutMsg(myPort, message);
```

**Why it fails**: the hook runs in `dos_filedir_notify`. Until it returns, no program gets a notification from dos.library. If the file system serves the request itself, the hook holds up the file system instead.

---

## Compared With Other Systems

| AmigaOS 4 | AmigaOS 3.x | Linux | Where the comparison ends[^others] |
|---|---|---|---|
| `StartNotify()` | the same call | `inotify_add_watch()` | both watch one path and do not descend into subdirectories |
| signal | the same | `dnotify`, the predecessor of `inotify`, sends a signal | no queue: several changes can become one signal |
| message | the same | event read from the descriptor | the message does not say what changed |
| hook | none | event with name and mask | runs in a process of the system |
| `dos_filedir_notify` | the job of each file system | the kernel | sees only changes that go through dos.library |

---

## FAQ

**Does it work on every volume?** On local volumes it should, because DOS takes over when the file system refuses. Do not expect it to show changes that other computers make on a network volume.

**Why do I get no signal while a file is being written?** The report comes with `Close()`, see [What Triggers a Notification](#what-triggers-a-notification).

**Why does a program that listens to an `ENV:` variable miss `Echo >ENV:name`?** It uses `NotifyVar()`, which sees only the variable functions, see [Variables in ENV:](#variables-in-env).

---

## What Is Not Known

How a particular network file system for OS 4 answers a notification request: the autodoc says that most of them do not support notification, and none was available for a test.

---

## References

- SDK 54.25: `dos/notify.h`, `dos/dostags.h`, `dos/var.h`
- AutoDocs: `dos.doc` (`StartNotify`, `EndNotify`, `NotifyVar`, `AllocDosObject`)

## See Also

- [Examining Objects](examining_objects.md)
- [Inside dos.library](dos_internals.md)
- [File System Catalog](filesystem_catalog.md)
- [utility.library](../11_libraries/utility_library.md)
- [Messages and Signals](../03_exec/messages_and_signals.md)
- [System Processes](../03_exec/system_processes.md)

[^exist]: Tried on the emulated AmigaOne X5000 with dos.library 53.158. All observations in this article come from that system; where 54.112 is named, that version was run too. The flags are described in `dos/notify.h`.
[^notify]: `dos.doc/StartNotify`, which calls the service "local file and directory notification". Who serves which file system was read from the flag on running systems. The diagram follows the disassembly of dos.library; a file system that serves requests itself, like FFS, does not take part in it.
[^trigger]: Measured on `RAM:` with the signal and the hook method.
[^notifyvar]: The call, its modes, the form of the hook function and the process that runs it: `dos.doc/NotifyVar`. The fragment was not run. The four ways to change a variable were tried.
[^message]: Tags from `dos/dostags.h` and `dos.doc/AllocDosObject`, the structure from `dos/notify.h`, the hook function and its three arguments from `dos.doc/StartNotify`. The two fragments were not run.
[^name]: `dos.doc/StartNotify` and `AllocDosObject`. That a later change of an assign has no effect follows from the absolute path; it was not tried.
[^hooks]: `dos.doc/StartNotify`, under `NRF_CALL_HOOK`.
[^others]: For 3.x: `StartNotify` in the [dos.library autodocs of 3.x](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node0138.html) and [`dos/notify.h`](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node0634.html), which knows only signal and message. For Linux: [inotify(7)](https://man7.org/linux/man-pages/man7/inotify.7.html), [inotify_add_watch(2)](https://man7.org/linux/man-pages/man2/inotify_add_watch.2.html) and, for `dnotify`, [F_NOTIFY(2const)](https://man7.org/linux/man-pages/man2/F_NOTIFY.2const.html).
