[← Home](../README.md) · [Exec](README.md)

# Patching System Functions — SetMethod, What Replaces a SetFunction() Patch

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE (exec 53.x and 54.x)

## Overview

A *patch* replaces a function of the system by one of your own, so that every program that calls the function reaches your code first. On AmigaOS 3.x this was done with `SetFunction()`, which exchanged one entry of a library's jump table, and a whole class of tools lived on it: file monitors, window managers, commodities that changed how the system behaves.

On AmigaOS 4 the jump table still exists, but only 68k programs call through it. Native programs call through [interfaces](libraries_and_interfaces.md), and the call that exchanges one pointer of an interface is `SetMethod()`. Its autodoc says: "THIS FUNCTION IS DANGEROUS. Don't use it. It's main purpose is to provide ways for debuggers to hook into interfaces."

So a patch author has two questions. The first is whether the patch is needed at all: for most purposes of the old patches, OS 4 has a documented notification or hook, and the [table below](#what-replaces-a-setfunction-patch) lists them. The second, if nothing else will do, is how to use `SetMethod()` with the least damage. This guide answers both.

You should know what an interface is and how a method is called; [Libraries and Interfaces](libraries_and_interfaces.md) explains it, and its section [SetMethod(): Replacing a Function](libraries_and_interfaces.md#setmethod-replacing-a-function) shows what the call does inside exec and which parts of the system use it themselves.

---

## What Replaces a SetFunction() Patch

Find the purpose of your old patch in the left column. Where the right column says "nothing documented", `SetMethod()` is the only way that remains, with the risks described below.

| What the 3.x patch was for | Typical patched function | What OS 4 offers | Where |
|---|---|---|---|
| Learn that a file or directory changed | `Write()`, `Close()`, `Rename()`, `DeleteFile()` | DOS notification with `StartNotify()`: a signal, a message or a hook per file or directory | [File Notification](../05_dos/file_notification.md) |
| Learn that an environment variable changed | `SetVar()` | `NotifyVar()` (V50) | [File Notification](../05_dos/file_notification.md#variables-in-env) |
| Learn that a window or screen opens or closes | `OpenWindowTagList()`, `OpenScreenTagList()`, `CloseWindow()` | `StartScreenNotifyTags()` (V50): window and screen opened, about to close, closed, depth changed | [Intuition in OS 4](../08_gui/intuition_os4.md#watching-screens-and-windows) |
| A hotkey, or reading, changing and swallowing input events | functions of input.device or Intuition | commodities.library for hotkeys, an input handler for everything else | [Input Path](../08_gui/input_path.md#when-to-use-what) |
| Keep requesters of your own process from appearing | `EasyRequestArgs()`, `AutoRequest()` | `SetProcWindow()` | [dos.library](../05_dos/dos_overview.md#requesters-block-the-caller) |
| React when memory runs short | `AllocMem()` | `AddMemHandler()` | [Memory](memory.md#from-request-to-address) |
| Do something before a reset | `ColdReboot()` | `AddResetCallback()` (V50) | [Reset and Reboot](../14_driver_development/reset_callbacks.md) |
| See which libraries and devices programs open, and what fails | `OpenLibrary()`, `OpenDevice()`, `Open()`, `Lock()` | for a developer: the log of the debug kernel, which prints a line for each `OpenLibrary()` that **fails**; successful opens are not logged. For one program, the debug hook of the next row. For a tool that must show every open to a user: nothing documented | [Kernel Debug Output](../13_diagnostics/kernel_debug_output.md) |
| Follow one program: its exceptions, library opens, new tasks | several | the debug hook of a task, `IDebug->AddDebugHook(task, hook)`: one hook per task, inherited by the tasks it creates. The autodoc describes the messages `DBHMT_EXCEPTION`, `DBHMT_REMTASK`, `DBHMT_OPENLIB` and `DBHMT_CLOSELIB`; `DBHMT_ADDTASK` and two for shared objects are in the header only. We did not use it | `exec.doc`, entry `debug/AddDebugHook`; `exec/exectags.h` |
| **Change** what a function does for all programs: other default tags for every window, another file for every `Open()`, a replaced requester | any | nothing documented. `SetMethod()`, and accept the risk | below |

The last row is the honest one. The notifications tell you that something happened; none of them lets you alter the arguments or the result of somebody else's call. A tool that must do that has no supported way on OS 4.[^table]

---

## Basic Use

`SetMethod()` is a method of `IExec`:

```c sdk=interfaces/exec.h
	APTR APICALL (*SetMethod)(struct ExecIFace *Self, struct Interface * interface, LONG funcOffset, CONST_APTR newFunc);
```

| Argument | Meaning |
|---|---|
| `interface` | the interface to change, for example `(struct Interface *)IUtility`. All programs share this object, so the change is global |
| `funcOffset` | the offset of the method in bytes from the start of the interface: `offsetof(struct UtilityIFace, GetUniqueID)` |
| `newFunc` | your function. It must have the full prototype of the method, **with `Self` as an explicit first argument** |
| result | the old pointer, which you call from your function and need to remove the patch. `NULL` means that the interface has the flag `IFLF_PROTECTED`, or that the slot was empty |

```c fragment
/* Excerpt: install, with the old pointer kept for the replacement */
static uint32 (*old_GetUniqueID)(struct UtilityIFace *Self);

static uint32 new_GetUniqueID(struct UtilityIFace *Self)
{
    return old_GetUniqueID(Self);          /* pass on, unchanged */
}

old_GetUniqueID = IExec->SetMethod((struct Interface *)IUtility,
    offsetof(struct UtilityIFace, GetUniqueID), new_GetUniqueID);
```

In a header the method is declared `APICALL`, and the compiler passes the interface as a hidden first argument at each call. A replacement is an ordinary C function, so it names that argument itself; pass the `Self` you received on to the old function, not your own global pointer.

---

## Rules for the Replacement Function

Your function runs in the context of **every caller**: on its stack, at its priority, as a task or a process, possibly inside `Forbid()`, and for some methods from an interrupt. Everything follows from that.

1. **Call the old pointer**, with the arguments you received. Somebody else may have patched the method before you; the old pointer is their function, and the system's own patches are in the chain too: `ramlib` holds eight methods of `IExec`, `C:SetPatch` four.
2. **Use little stack.** A plain task may have a few kilobytes left.
3. **Do not wait and do not call dos.library** unless the method you replace is itself one that only processes call and that may wait.
4. **Be reentrant.** Several tasks can be inside your function at the same moment, and your function can be entered again from a call that it makes. A patch on `AllocVecTagList()` that allocates memory calls itself.
5. **Do not touch the arguments' meaning for callers that are not yours** unless that is the whole purpose; a tag that you add to every window also reaches the windows of the system.
6. **Patch both slots if the method has two forms.** The tag list form and the varargs form (`AllocVecTagList()` and `AllocVecTags()`) are separate entries of the interface. In the SDK headers the varargs form is a real slot, not a macro, and a program calls the one it was written with. A replacement for the varargs slot must be declared `VARARGS68K`, because callers pass the variable arguments of a method as a linear array ([Interface Calls](../04_executables/ppc_abi.md#interface-calls)); the simplest body fetches the address of that array with `va_startlinear()` and `va_getlinearva()` and calls the old tag list function ([Variable Arguments](../04_executables/ppc_abi.md#variable-arguments)).

---

## Removing a Patch

Removal is the hard part, for two reasons that `SetMethod()` cannot solve.

**Somebody patched after you.** If another program has replaced the same method since, the slot holds its function and its "old pointer" is yours. Writing your old pointer back would cut that program out of the chain, and it would keep calling your function after you are gone. So look at the slot first: only if it still holds your function may you restore. Otherwise your function must stay in memory and pass every call through, forever.

**Somebody is inside.** A task that was preempted in your function, or that waits in a call your function made, returns into your code. After the slot is restored no new caller arrives, but the old ones must leave before your code is unloaded. A counter of callers that are inside tells you when the last one has left the body of the function. It cannot cover the last instructions after the counter is decremented, so add a delay, and understand that this makes the window small, not zero.

A patch on a method that can wait for a long time, such as `Wait()` or `WaitPort()`, can therefore practically never be removed. The usual answer of patch tools on every Amiga system is to stay in memory until the next reset.[^remove]

---

## Complete Example: Count the Calls of One Method

The program replaces `IUtility->GetUniqueID()`, a small function without side effects on other programs, counts the calls of all programs for ten seconds, and removes itself by the rules above. `IExec`, `IDOS` and `IUtility` come from the newlib startup code.

```c
#include <stddef.h>
#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/utility.h>

typedef uint32 (*UniqueIDFunc)(struct UtilityIFace *Self);

static UniqueIDFunc     old_func;     /* the function we replaced */
static volatile uint32  calls;        /* calls seen, by all programs */
static volatile int32   inside;       /* callers that are in new_func() now */

/* Runs in the context of every caller: little stack, no waiting, no DOS */
static uint32 new_func(struct UtilityIFace *Self)
{
    uint32 id;

    __sync_fetch_and_add(&inside, 1);
    __sync_fetch_and_add(&calls, 1);

    id = old_func(Self);              /* Self as received, not our IUtility */

    __sync_fetch_and_sub(&inside, 1);
    return id;
}

int main(void)
{
    struct Interface *iface  = (struct Interface *)IUtility;
    const int32       offset = offsetof(struct UtilityIFace, GetUniqueID);
    BOOL              restored = FALSE;

    /* Install. Forbid() so that old_func is set before the first caller comes */
    IExec->Forbid();
    old_func = (UniqueIDFunc)IExec->SetMethod(iface, offset, new_func);
    if (old_func == NULL)
    {
        /* Empty slot or IFLF_PROTECTED. If the slot was empty and has been
           changed all the same, put the NULL back. */
        if (IUtility->GetUniqueID == new_func)
            IExec->SetMethod(iface, offset, NULL);
        IExec->Permit();
        IDOS->Printf("the method cannot be replaced\n");
        return RETURN_FAIL;
    }
    IExec->Permit();

    IUtility->GetUniqueID();          /* one call of our own, to see something */
    IDOS->Delay(10 * TICKS_PER_SECOND);

    /* Remove: only if nobody has patched the method after us */
    IExec->Forbid();
    if (IUtility->GetUniqueID == new_func)
    {
        IExec->SetMethod(iface, offset, old_func);
        restored = TRUE;
    }
    IExec->Permit();

    IDOS->Printf("GetUniqueID() was called %lu times\n", calls);

    if (!restored)
    {
        /* Our code must stay: wait for a break that we never act on.
           A real tool would detach its code from the program instead. */
        IDOS->Printf("another patch is installed above this one; staying\n");
        for (;;)
            IExec->Wait(SIGBREAKF_CTRL_F);
    }

    /* Let callers leave that entered before the restore */
    while (inside > 0)
        IDOS->Delay(5);
    IDOS->Delay(TICKS_PER_SECOND);    /* the last instructions after the counter */

    return RETURN_OK;
}
```

Compiles; not run. Three points of the example are choices, not rules of the system:

- The comparison `IUtility->GetUniqueID == new_func` reads the slot directly. That is how a program can see who is first in the chain; nobody can see the rest of the chain.
- The `Forbid()` around the installation closes the gap between the exchange of the pointer and the assignment to `old_func`. `SetMethod()` itself exchanges the pointer under `Forbid()`.
- The endless `Wait()` keeps the code in memory in the simplest way. It also keeps the Shell occupied; a tool for users would load its patch code into memory that is never freed and let the program end.

---

## 68k Callers and the Jump Table

A 3.x patch author asks: to see **all** callers of a function, must I patch the jump table with `SetFunction()` and the interface with `SetMethod()`, and do 68k callers then run my code twice?

What the examined code says: a 68k program calls through the jump table below the library base. For a native library the entry leads to a stub that takes the arguments from the 68k registers, fetches the `main` interface from the structure behind the base and **jumps through the method pointer of that interface** ([68k Code and Petunia](../04_executables/petunia_68k.md#from-68k-to-native-the-emutrap) shows such a stub of elf.library). The pointer is read at each call. From this follows, as our conclusion and not as a tested fact:

| You patch | Native callers | 68k callers |
|---|---|---|
| the interface, `SetMethod()` | reach your function | reach it too, through the stub |
| the jump table, `SetFunction()` | do not see it | reach your function |
| both | once | twice: first the jump table patch, then, when it calls the old vector, the interface patch |

So `SetMethod()` alone should cover both worlds for a library built this way, and patching both is the way to count every 68k call twice. We did not run this, and the stubs are code of each library: a library is free to implement a 68k entry without going through its interface. Test it for the function you care about. A function that exists only in the interface has no 68k callers at all.[^both]

A `SetFunction()` patch still has a use: it sees **only** the 68k callers, which is the way to tell the two apart. What the new entry must be on OS 4 is not documented: `exec.doc/SetFunction` still has its 3.x text and does not say whether a native function is accepted. Not tested here. An address that 68k code can always jump to is 68k code or an EmuTrap record, see [Native Code That 68k Code Calls Directly](../04_executables/petunia_68k.md#native-code-that-68k-code-calls-directly).

---

## When to Use SetMethod(), and When Not

| Situation | Use |
|---|---|
| You want to know that something happened | the notification or hook from the [table](#what-replaces-a-setfunction-patch) |
| A debugging tool on your own machine: count, log or trace calls | `SetMethod()` |
| A tool for users that must change system behavior | `SetMethod()`, after you made sure that nothing documented does it; stay installed until the reset |
| Change the behavior of your **own** program only | not a patch: call your own function |
| A function called from interrupts (`Signal()`, `Cause()`, `PutMsg()`) | avoid; your code would run in interrupt context too, see [Interrupts and Exceptions](interrupts_and_exceptions.md#writing-an-interrupt-server) |
| An interface with `IFLF_PROTECTED` | not possible with `SetMethod()`: it returns `NULL`. Do not write into the table yourself |
| A private interface, cloned per caller (`IFLF_PRIVATE`) | a patch of one clone reaches only the caller that owns it |

---

## Best Practices

1. Look for a notification first.
2. Give the replacement the exact prototype of the method, with `Self` first.
3. Always call the old pointer, with the `Self` you received.
4. Keep the replacement short, reentrant and free of waiting.
5. Install under `Forbid()`, so that the old pointer is stored before the first call.
6. Before removing, compare the slot with your function; if it differs, stay.
7. Do not unload the code while a caller can be inside; if in doubt, never unload.
8. Patch the tag list form and the varargs form together.

---

## Pitfalls

### 1. The Missing Self

```c fragment
/* Wrong: the prototype of the 3.x function, without the interface */
static uint32 new_GetUniqueID(void)
{
    return old_GetUniqueID();
}
```

It compiles with a cast and seems to work for a method without arguments. For any other method every argument is shifted by one register: the caller's `Self` arrives where the function expects its first argument. And the old function is called without the interface it needs to find its library base.

```c fragment
/* Right */
static uint32 new_GetUniqueID(struct UtilityIFace *Self)
{
    return old_GetUniqueID(Self);
}
```

### 2. The Blind Restore

```c fragment
/* Wrong: puts our old pointer back, whoever is in the slot now */
IExec->SetMethod(iface, offset, old_func);
```

If another program patched the method in the meantime, it is now cut out, and it still holds a pointer to your function, which you are about to unload. Compare first, as the complete example does.

### 3. The Patch That Calls Itself

```c fragment
/* Wrong: a replacement for AllocVecTagList() that allocates */
static APTR new_AllocVecTagList(struct ExecIFace *Self, uint32 size,
                                const struct TagItem *tags)
{
    APTR log = IExec->AllocVecTagList(64, NULL);    /* enters this function again */
    /* ... */
    return old_AllocVecTagList(Self, size, tags);
}
```

The call goes through the interface, finds the patch and enters it again, until the stack of the caller is used up. For your own needs call the old pointer, `old_AllocVecTagList(Self, 64, NULL)`, or avoid the service that you patch. The same happens one level down: a replacement that calls a function which in turn uses the patched method.

---

## Compared with Other Systems

| System | Way to intercept a system function | Scope | Supported? |
|---|---|---|---|
| **AmigaOS 4** | `SetMethod()` on an interface | all programs | exists, "don't use it" |
| AmigaOS 3.x | `SetFunction()` on the jump table | all programs | yes, and common |
| Linux | `LD_PRELOAD` for library functions; ptrace, seccomp or eBPF for system calls | one process tree, or the system with privileges | yes |
| Windows | import table patching, detours; `SetWindowsHookEx()` for input and window events | one process, or by injection | hooks yes, patching tolerated |

On the other systems an interception is normally limited to one process, because each process has its own copy of the tables. On AmigaOS all programs share one interface object, so there is no patch "for my program only".[^others]

---

## References

- SDK 54.25: `interfaces/exec.h`, `exec/interfaces.h`, `exec/exectags.h`
- SDK 54.25 autodocs: `exec.doc` (`SetMethod`, `SetFunction`, `AddMemHandler`, `AddResetCallback`), `dos.doc` (`NotifyVar`, `StartNotify`)

## See Also

- [Libraries and Interfaces](libraries_and_interfaces.md)
- [68k Code and Petunia](../04_executables/petunia_68k.md)
- [File Notification](../05_dos/file_notification.md)
- [Intuition in OS 4](../08_gui/intuition_os4.md)
- [Input Path](../08_gui/input_path.md)
- [AmigaOS 4 for 3.x Programmers](../00_overview/os4_for_3x_programmers.md)

[^table]: Each row names the article that holds the details and its sources. The debug hook: `exec.doc`, entry `debug/AddDebugHook`, which documents four message types and the inheritance; `AddDebugHook` in `struct DebugIFace` of `interfaces/exec.h`; all seven `DBHMT_` values in `exec/exectags.h`. The debug kernel logs failed opens only: its lines `[_impl_OpenLibrary] Library "..." not found` in the boot logs of exec 53.89, 54.30 and 54.57 are the only ones of that function. That no documented call alters another program's arguments is our conclusion from the autodocs of the calls in the table.
[^remove]: Our reasoning from what `SetMethod()` does (one pointer exchanged under `Forbid()`, see [Libraries and Interfaces](libraries_and_interfaces.md#setmethod-replacing-a-function)); `exec.doc/SetMethod` gives no advice on removal. No removal was run here.
[^both]: The stub of elf.library 53.27 and the chain from the jump table to the interface are documented in [68k Code and Petunia](../04_executables/petunia_68k.md#from-68k-to-native-the-emutrap). The table is our conclusion from that code; no patch was installed on a running system for this article.
[^others]: AmigaOS 3.x: [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2), `exec.doc/SetFunction`. Linux: [ld.so(8)](https://man7.org/linux/man-pages/man8/ld.so.8.html), [ptrace(2)](https://man7.org/linux/man-pages/man2/ptrace.2.html), [seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html). Windows: [SetWindowsHookEx](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setwindowshookexw).
