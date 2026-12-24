[← Home](../README.md) · [User Interface](README.md)

# application.library — Registration, Messages, Preferences, Notifications

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE, application.library 53.12 and 53.30 (FE Update 2), interface version 2

## Overview

application.library is the part of AmigaOS 4 with which a program makes itself known to the system as an *application*. A program registers under a name and gets a number (the application ID), a message port and, on request, a loaded dictionary with its preferences. From then on others can list it, find it and send it standard messages: quit, come to front, open this document. The library also shows notifications, holds back the screen blanker, and gives the program an icon in the dock.

The library exists because AmigaOS knew tasks but no applications. How do you ask an Amiga program to quit? On AmigaOS 3.x you needed its ARexx port, or a guess which task should get a Ctrl-C. A program that wanted to run only once created a public message port with a name and a message format of its own. There was no common way for a game to hold back the screen blanker. Preferences were a file in a format of the program's own, text or binary. Each solution worked for one program only.

The library is new in AmigaOS 4. Its nearest relative in 3.x is Commodities Exchange, which lists and controls background tools but knows neither documents nor preferences. Using it is voluntary: a program that does not register runs as before.

You should know how a program waits for messages ([Messages and Signals](../03_exec/messages_and_signals.md)) and opens a library by hand ([Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)).

These are its jobs, next to what a 3.x program had to do for them:

| Task | 3.x solution | application.library |
|---|---|---|
| Single instance | Named port, private messages | `REGAPP_UniqueApplication`, `APPLIBMT_Unique` |
| Ask a program to quit | ARexx command, Ctrl-C to a guessed task | `APPLIBMT_Quit` |
| Preferences | Own file format, IFF or text | Dictionary, saved as XML |
| Short message without a click | `EasyRequest()`, which waits for a click | `Notify()` |
| Hold back the screen blanker | none common to all blankers | `APPATTR_AllowsBlanker` |
| Dynamic icon in the dock | none | Application docky |

The middle column holds for AmigaOS up to 3.2.[^old]

---

## Basic Use

```c fragment
/* Fragment: opening the library and the wait loop are in the complete example. */
struct MsgPort *port = NULL;
uint32 app = IApplication->RegisterApplication("KbDemo",
    REGAPP_URLIdentifier, "example.org",    /* makes the name unique */
    TAG_DONE);

if (app != 0) {
    IApplication->GetApplicationAttrs(app, APPATTR_Port, &port, TAG_DONE);
    /* ... wait for messages at "port" along with your other signals ... */
    IApplication->UnregisterApplication(app, TAG_DONE);
}
```

### When to Register, and When Not

| Program | Advice |
|---|---|
| Application with windows | Register; handle at least Quit, Unique, ToFront |
| Game, video player, presentation | Register; blanker and game mode |
| Background tool with a hot key | Commodity, that is a program that takes its key from the input stream through commodities.library and appears in the system's Commodities Exchange list ([Glossary](../00_overview/glossary.md), [Input Path](input_path.md)); registration in addition if it notifies |
| Shell command | No |
| Only preferences are wanted | `ReadPrefs()` and `WritePrefs()` without registration |
| Control by scripts with many commands | [ReAction arexx.class](reaction_class_catalog.md#other-classes-on-disk) |

---

## The Life of a Registered Program

```mermaid
sequenceDiagram
    participant A as Your program
    participant L as application.library
    participant F as ENV and ENVARC
    participant O as Other program or dock
    A->>L: RegisterApplication("KbDemo", tags)
    L->>F: read KbDemo.example.org.xml
    L-->>A: application ID, port, dictionary
    L->>O: APPLIBMT_AppRegister, if requested
    O->>L: FindApplication(), SendApplicationMsg()
    L->>A: copy of the message at your port
    A-->>L: ReplyMsg()
    A->>L: UnregisterApplication()
    L->>F: write the dictionary
    L->>O: APPLIBMT_AppUnregister, if requested
```

The register and unregister messages go only to programs that set `REGAPP_AppNotifications`.[^messages]

### Identifier and Application ID

The identifier is `<name>[_counter][.URLIdentifier]`. Register `KbDemo` with `example.org` twice, and you get `KbDemo.example.org` and `KbDemo_1.example.org`. The preferences file has the same name plus `.xml`. The application ID is a number that is not used again after the program ends.[^identity]

Registration is voluntary, so do not mistake `GetApplicationList()` for a task list. A freshly started system had six entries: two for the screen blanker, `RINGHIO` (the notification server), two docky programs and the dock.

### The Port Belongs to One Task

`APPATTR_Port` returns a message port with a signal bit of the task that registered. So register in the task that will wait for the messages, and never delete the port. `UnregisterApplication()` frees it.

### Messages Are Copies

`SendApplicationMsg()` copies the message and the string in it. The sender may reuse its memory at once; the receiver must reply, and must copy the string if it needs it after the reply. The result is TRUE if the message was delivered to the port, FALSE for an unknown ID. It does not mean that anybody read it.[^copies]

| Message | Meaning | Expected action |
|---|---|---|
| `APPLIBMT_Quit` | Quit; may ask to save | Leave the loop |
| `APPLIBMT_ForceQuit` | Quit without asking | Leave the loop |
| `APPLIBMT_Unique` | Someone started the program again | Come to front |
| `APPLIBMT_ToFront`, `APPLIBMT_Hide`, `APPLIBMT_Unhide` | Window control | Screen and window to front; iconify; open |
| `APPLIBMT_OpenDoc`, `APPLIBMT_PrintDoc` | `struct ApplicationOpenPrintDocMsg` with the file name | Open, print without questions |
| `APPLIBMT_NewBlankDoc`, `APPLIBMT_OpenPrefs` | A new document or the preferences are wanted | Open a blank document; open the preferences window |
| `APPLIBMT_ConfirmClose` | A notification was closed | Stop waiting for its answer |
| `APPLIBMT_CustomMsg` | Text by agreement (V53.2) | Your own |
| `APPLIBMT_GameModeEntered`, `APPLIBMT_GameModeLeft` | Do not disturb | No windows, no sounds |

Announce what you support with `REGAPP_HasPrefsWindow`, `REGAPP_HasIconifyFeature`, `REGAPP_CanCreateNewDocs` and `REGAPP_CanPrintDocs`. A dock can then offer the right menu.

---

## Complete Example: One Instance, Counted Starts

The program counts its starts, runs once only and ends on request. It opens the library by hand, because the interface version matters.

```c
#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/application.h>
#include <libraries/application.h>
#include <stdio.h>

struct Library *ApplicationBase;
struct ApplicationIFace *IApplication;
struct PrefsObjectsIFace *IPrefsObjects;

static BOOL open_library(void)
{
    ApplicationBase = IExec->OpenLibrary("application.library", 53);
    if (ApplicationBase == NULL) return FALSE;
    /* Version 2 is the one that matches the present header. */
    IApplication = (struct ApplicationIFace *)
        IExec->GetInterface(ApplicationBase, "application", 2, NULL);
    IPrefsObjects = (struct PrefsObjectsIFace *)
        IExec->GetInterface(ApplicationBase, "prefsobjects", 2, NULL);
    return IApplication != NULL && IPrefsObjects != NULL;
}

static void close_library(void)
{
    IExec->DropInterface((struct Interface *)IPrefsObjects);
    IExec->DropInterface((struct Interface *)IApplication);
    IExec->CloseLibrary(ApplicationBase);
}

/* Counts the starts in the preferences dictionary of the application. */
static int32 count_start(uint32 app)
{
    PrefsObject *dict = NULL;
    int32 runs;

    if (!IApplication->GetApplicationAttrs(app, APPATTR_MainPrefsDict, &dict, TAG_DONE)
        || dict == NULL) return 0;
    runs = IPrefsObjects->DictGetIntegerForKey(dict, "Runs", 0) + 1;
    IPrefsObjects->DictSetObjectForKey(dict,        /* takes over the new number */
        IPrefsObjects->PrefsNumber(NULL, NULL, ALPONUM_AllocSetLong, runs, TAG_DONE),
        "Runs");
    return runs;
}

static void run(uint32 app, struct MsgPort *port)
{
    BOOL done = FALSE;

    while (!done) {
        struct ApplicationMsg *msg;
        uint32 got = IExec->Wait((1UL << port->mp_SigBit) | SIGBREAKF_CTRL_C);

        if (got & SIGBREAKF_CTRL_C) done = TRUE;
        while ((msg = (struct ApplicationMsg *)IExec->GetMsg(port)) != NULL) {
            printf("message %lu\n", msg->type);
            switch (msg->type) {
            case APPLIBMT_Quit:
            case APPLIBMT_ForceQuit:
                done = TRUE;
                break;
            case APPLIBMT_Unique:       /* second start: show the running one */
            case APPLIBMT_ToFront:
                IApplication->Notify(app, APPNOTIFY_Title, "KbDemo",
                    APPNOTIFY_Text, "Already running", TAG_DONE);
                break;
            }
            IExec->ReplyMsg((struct Message *)msg);
        }
    }
}

int main(void)
{
    int rc = RETURN_FAIL;

    if (open_library()) {
        uint32 app = IApplication->RegisterApplication("KbDemo",
            REGAPP_URLIdentifier, "example.org",
            REGAPP_UniqueApplication, TRUE,
            REGAPP_NoIcon, TRUE,
            REGAPP_LoadPrefs, TRUE, REGAPP_SavePrefs, TRUE,
            REGAPP_Description, "Knowledge base example", TAG_DONE);

        if (app == 0) {
            printf("not registered: already running?\n");
            rc = RETURN_WARN;
        } else {
            struct MsgPort *port = NULL;

            printf("start number %ld\n", count_start(app));
            if (IApplication->GetApplicationAttrs(app, APPATTR_Port, &port, TAG_DONE)
                && port != NULL) {
                run(app, port);
                rc = RETURN_OK;
            }
            IApplication->UnregisterApplication(app, TAG_DONE); /* saves, frees the port */
        }
    }
    close_library();
    return rc;
}
```

In the run below, a second process first tried to register the same unique name and then sent `APPLIBMT_Quit`. After that the program was started again:[^example]

```text
start number 1
message 105
message 100
start number 2
message 100
```

The second registration returned 0. Message 105 is `APPLIBMT_Unique`, 100 is `APPLIBMT_Quit`. Afterwards the file `KbDemo.example.org.xml` with the value 2 was in `ENV:` **and** in `ENVARC:`: `REGAPP_SavePrefs` stores permanently.

The first two messages of that run:

```mermaid
sequenceDiagram
    participant A as KbDemo, running
    participant L as application.library
    participant B as Second process
    A->>L: RegisterApplication("KbDemo", REGAPP_UniqueApplication)
    L-->>A: application ID
    B->>L: RegisterApplication("KbDemo", REGAPP_UniqueApplication)
    L->>A: APPLIBMT_Unique (105) at the port
    L-->>B: 0, not registered
    A->>A: Notify() with the text Already running, ReplyMsg()
    B->>L: FindApplication(), SendApplicationMsg(APPLIBMT_Quit)
    L->>A: copy of APPLIBMT_Quit (100)
    A->>A: ReplyMsg(), leaves the loop
    A->>L: UnregisterApplication(): the dictionary is saved
```

*The library does the work of the named port of 3.x: the second start learns that it is the second, and the first learns that somebody tried.*

A program with windows waits for both signals: the window's and the port's. With window.class, add the port bit to the mask of `WINDOW_SigMask` in the [event loop](reaction_basics.md#step-4-the-event-loop).

---

## Preferences Objects

The second interface, `prefsobjects`, provides typed values: string, number (integer, boolean, double), date, binary, array, dictionary. A dictionary is the root. It is written as XML:

```text
<pobjects version="1.0">
<dict>
	<key>Runs</key>
	<integer>8</integer>
	<key>Name</key>
	<string>a&lt;b &amp; ä</string>
</dict>
</pobjects>
```

The last letter was stored as the ISO-8859-1 byte `0xE4`, and the file is UTF-8.[^charset] Programs that run in another character set must convert before storing, or use the Unicode functions `ALPOSTR_AllocSetUniString` and `ALPOSTR_GetUniString`.

### Who Releases What

Objects are counted, and most mistakes happen at the moment when an object changes hands:

1. An allocating call gives an object with count 1. It belongs to you.
2. Adding it to an array or dictionary hands it over. Do not release it.
3. `ALPO_Retain` adds a reference, `ALPO_Release` removes one. At 0 the object is freed; a container releases its members.
4. `DictGetObjectForKey()` and the other getters return a **borrowed** object. It is valid as long as the container keeps it.
5. Setting a key again releases the old value and stores the new one.

The same rules as the life of one object:

```mermaid
stateDiagram-v2
    state "Yours, count 1" as Yours
    state "Owned by a container" as Held
    state "Container and you, count 2" as Both
    state "Freed" as Freed
    [*] --> Yours: allocating call
    Yours --> Held: add to an array, or set for a key
    Yours --> Freed: ALPO_Release
    Held --> Both: ALPO_Retain
    Both --> Held: ALPO_Release
    Held --> Freed: key set again, or the container is freed
    Both --> Yours: key set again, or the container is freed
    Freed --> [*]
```

*A getter returns a borrowed pointer and changes no state. Such a pointer is safe only while a container holds the object, and in the state "owned by a container" nothing else keeps it alive. If you need the object longer than the container keeps it, retain it.*

The exceptions are the arrays returned by `GetAppLibAttrs()`, such as `APPLIBATTR_LastUsedDocsArray`. They are copies that you must release.[^owner]

### Without Registration

`ReadPrefs()` and `WritePrefs()` work with a dictionary and a file name, for programs that want the format and nothing else. They return 0 for success, otherwise a set of error flags; a missing file gives `ALPOEF_FILEERROR` (0x8000). For such a call, unlike registration, `WRITEPREFS_WriteENVARC` is FALSE by default.[^plain]

Default values belong in the getters: `DictGetIntegerForKey(dict, "Width", 640)` returns 640 if the key is missing. So a new version of the program can add keys without a conversion.

---

## Notifications

`Notify()` (V53.2) shows a small window that disappears by itself. From 53.22 on it stays while there is no user input, so that an absent user misses nothing. The work is done by a server, registered as `RINGHIO`; the user chooses position, colors and sound in the Notifications preferences.[^notify]

| Tag | Meaning |
|---|---|
| `APPNOTIFY_Title`, `APPNOTIFY_Text` | Title of at most 31 characters, text |
| `APPNOTIFY_PubScreenName` | `"FRONT"` for the front screen; default is Workbench |
| `APPNOTIFY_ImageFile` | Full path of a picture |
| `APPNOTIFY_Update` | Replaces earlier notifications of this program |
| `APPNOTIFY_Pri` | 0 to 10. Above 8 the screen flashes, 10 stays until closed |
| `APPNOTIFY_BackMsg` | Text that comes back as `APPLIBMT_CustomMsg` on a double click |
| `APPNOTIFY_ConfirmClose` | Sends `APPLIBMT_ConfirmClose` when the window goes away |
| `APPNOTIFY_LogOnly` | Log entry without a window (V53.12) |

Check the result. A normal call returns 0 (`APPNOTIFY_OK_MSGQUEUED`), an unknown ID gives 60 (`APPNOTIFY_ERROR_APPNOTREGISTERED`), and while game mode is on you get 70 (`APPNOTIFY_ERROR_GAMEMODEACTIVE`). In game mode the message is refused, not delayed, so important information needs a second way.

```mermaid
sequenceDiagram
    participant A as Your program
    participant L as application.library
    participant R as Notification server, RINGHIO
    participant U as User
    A->>L: Notify(app, APPNOTIFY_Title, APPNOTIFY_Text, ...)
    alt game mode is on
        L-->>A: 70, refused and not kept for later
    else application ID unknown
        L-->>A: 60
    else normal
        L-->>A: 0, the message is queued
        R->>U: small window, disappears by itself
        opt APPNOTIFY_BackMsg was given
            U->>R: double click
            R->>A: APPLIBMT_CustomMsg with the text, at the application port
        end
        opt APPNOTIFY_ConfirmClose was given
            R->>A: APPLIBMT_ConfirmClose when the window goes away
        end
    end
```

*`Notify()` returns before anything is shown. What the user does comes back later as ordinary application messages, so a program that asked for them must keep reading its port.*

Scripts reach the same server through the ARexx port `RINGHIO` with the commands `REGISTERAPP`, `NOTIFY` and `UNREGISTERAPP`.

---

## Blanker and Game Mode

```c fragment
/* Fragment: app is the ID from RegisterApplication(). */
IApplication->SetApplicationAttrs(app, APPATTR_AllowsBlanker, FALSE,
                                       APPATTR_NeedsGameMode, TRUE, TAG_DONE);
/* full screen */
IApplication->SetApplicationAttrs(app, APPATTR_AllowsBlanker, TRUE,
                                       APPATTR_NeedsGameMode, FALSE, TAG_DONE);
```

While the attributes are set, `GetAppLibAttrs()` reports `APPLIBATTR_BlankerIsAllowed` FALSE and `APPLIBATTR_GameModeIsActive` TRUE. When a program unregisters without resetting them, the library ends game mode itself. Both are requests, and the blanker and other programs have to respect them.[^game]

**The documentation and the system differ here.** The autodoc says that game mode messages go to all applications. In practice only an application with `REGAPP_AppNotifications` TRUE receives them; two that were registered without it, one of them the program that switched the mode, received nothing. If your program should react, set `REGAPP_AppNotifications` and ignore the other notifications that come with it.

---

## Icon and Docky

`REGAPP_AppIconInfo` tells the dock what to show for a running program:

| `iconType` | Shown |
|---|---|
| `APPICONT_ProgramIcon` | The icon of the program file. Default; the library must know the path: pass `REGAPP_WBStartup`, `REGAPP_FileLock` or `REGAPP_FileName` |
| `APPICONT_CustomIcon` | A `struct DiskObject` of the program |
| `APPICONT_Docky` | A docky: an interface whose methods draw into the dock |
| `APPICONT_None` | Nothing |

The autodoc calls these constants `APPLIBIT_...`; the names in the header are the ones above.[^icon]

A **docky** is a plug-in for AmiDock. Stand-alone dockies are libraries that AmiDock opens; an application docky belongs to a running program and shows its state. AmiDock calls `DockyGet()` and `DockySet()` with one message type per call. The autodoc lists the order at start-up, but a docky must not depend on it and answers unknown types with FALSE. `DockyProcess()` follows at the rate that the docky asked for with `DOCKYGET_FrameDelay`. The SDK has a skeleton in `Examples/AmiDock/skeletondocky`.

A dock locks the icon while it shows it. `UnregisterApplication()` therefore **waits** until the lock is gone. With `UNREGAPP_WaitForUnlock` FALSE it returns FALSE while a lock exists, and the program is still registered. Free a custom icon or docky only after a TRUE result.

---

## Best Practices

1. Register with a URL identifier, so that two programs of one name do not collide.
2. Ask for version 2 of the interfaces.
3. Register in the task that waits for the messages.
4. Handle at least `APPLIBMT_Quit`, `APPLIBMT_ForceQuit`, `APPLIBMT_Unique` and `APPLIBMT_ToFront`.
5. Announce only what you support: `REGAPP_HasPrefsWindow` and its relatives let a dock offer the right menu.
6. Read preferences with a default value in the getter.
7. Check the result of `Notify()`, and have a second way for important information.
8. Reset blanker and game mode when the full screen ends.
9. Unregister on every way out, before you free an icon or docky.

---

## Pitfalls

### The Wrong Interface Version

Until 53.10, the tags had other values. Since 53.11 the library has two versions of both interfaces, and the present header fits only version 2.

```c fragment
/* Fragment: wrong. The header of today with the interface of yesterday. */
IApplication = (struct ApplicationIFace *)
    IExec->GetInterface(ApplicationBase, "application", 1, NULL);
```

```c fragment
/* Fragment: right. */
IApplication = (struct ApplicationIFace *)
    IExec->GetInterface(ApplicationBase, "application", 2, NULL);
```

The autodoc announces a requester and failing functions for this case. The library hands out either version without complaint, so the mistake shows only later. A program linked with `-lauto` from the SDK 54.25 gets version 2.[^version]

### BOOL Is 16 Bits

```c fragment
/* Fragment: wrong. The library writes a BOOL: only the upper half changes. */
uint32 active = 9;
IApplication->GetAppLibAttrs(APPLIBATTR_GameModeIsActive, &active, TAG_DONE);
```

The variable then contains `0x00010009`. Declare it as `BOOL`:[^bool]

```c fragment
/* Fragment: right. */
BOOL active = FALSE;
IApplication->GetAppLibAttrs(APPLIBATTR_GameModeIsActive, &active, TAG_DONE);
```

### Registering and Not Reading

A registered program that ignores its port cannot be closed by others, and unanswered messages pile up. If you need only `Notify()`, still empty the port from time to time and handle Quit.

### Forgetting to Unregister

```c fragment
/* Fragment: wrong. The entry stays in the list, with a port that nobody reads. */
if (got & SIGBREAKF_CTRL_C) return RETURN_OK;
```

```c fragment
/* Fragment: right. Leave the loop, and unregister on the common way out. */
if (got & SIGBREAKF_CTRL_C) done = TRUE;
```

The library does not see the end of a process. Half a second after a process had ended without unregistering, its entry was still there, and a message to that ID goes to a port without an owner. Another task can remove the entry with `UnregisterApplication()`.[^unreg] Unregister on every exit path, also after Ctrl-C.

### Changing the Dictionary Without SavePrefs

With `REGAPP_LoadPrefs` alone, changes are lost. `REGAPP_SavePrefs` writes at `UnregisterApplication()`. A crash before that loses them too; `APPATTR_FlushPrefs` writes at once, but only if saving is switched on.[^flush]

### SetAppLibAttrs() Is Global

It changes the lists of recent programs and documents of the whole system and writes them to `ENVARC:` immediately. The autodoc names the file `com.amiga.application_library.xml`; the system we examined has `Sys/application_lib.amiga.com.xml`. The autodoc also shows a first argument `dummy`, and the method in `interfaces/application.h` has none.[^global]

---

## Compared With Other Systems

| application.library | Linux desktop | Windows | macOS | Where the comparison ends |
|---|---|---|---|---|
| `RegisterApplication()` | well-known name on D-Bus | application user model ID | bundle identifier | made at run time, no file describes the program |
| `REGAPP_UniqueApplication` | `GApplication`, unique by its D-Bus name | named mutex | default for a bundle | must be requested |
| `APPLIBMT_Quit`, `APPLIBMT_OpenDoc` | `Open` of `org.freedesktop.Application`; the interface has no method to quit | `WM_CLOSE`, dynamic data exchange | Apple events | no reply data |
| `Notify()` | `org.freedesktop.Notifications` | toast notification | User Notifications | refused in game mode, not delivered later |
| Preferences dictionary | GSettings, dconf | registry | property list, `NSUserDefaults` | one XML file for each program |
| `APPATTR_AllowsBlanker` | screen saver inhibition on D-Bus | `SetThreadExecutionState()` keeps the display on, but does not stop a screen saver | power assertion | a request that others must respect |

On AmigaOS one library provides all of these services.[^others]

---

## References

- SDK 54.25: `libraries/application.h`, `interfaces/application.h`, `libraries/docky.h`
- SDK autodocs: `application.doc`, `docky.doc`, `screenblanker.doc`
- SDK examples: `Application/TestApp`, `Application/PrefsObjectsExample`, `AmiDock/skeletondocky`

## See Also

- [ReAction Basics](reaction_basics.md)
- [Menus, Requesters and Icons](menus_requesters_icons.md)
- [Intuition in AmigaOS 4](intuition_os4.md)
- [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)
- [Processes](../05_dos/processes.md)

[^messages]: Section `-messages-` of `application.doc`.
[^identity]: Names and list read on the emulated X5000. That IDs are not used again is stated in `application.doc/RegisterApplicationA`.
[^copies]: Tested with a custom message: the receiver saw another address than the sender's. The message types are from `libraries/application.h` and the section `-messages-` of `application.doc`.
[^example]: Run on the emulated X5000. This test and the others in this article gave the same results with 53.12 and 53.30.
[^charset]: File written by `UnregisterApplication()`, first two lines omitted. What the library does with a different default charset was not tested.
[^owner]: `application.doc/DictSetObjectForKey` and `application.doc/GetAppLibAttrsA`; the replacement of a value was also tested.
[^plain]: Defaults from `libraries/application.h`; the error for a missing file was tested.
[^notify]: `application.doc/NotifyA`, which also has the tags; the ARexx commands are in `application.doc`. The three results were produced on the emulated X5000.
[^game]: That they are requests is stated in `application.doc/RegisterApplicationA`. Attributes and messages were tested with 53.12 and 53.30.
[^icon]: `libraries/application.h` for the names, `docky.doc` for dockies. The refused unregistration was tested; no docky was written.
[^version]: Announced in the section `-IMPORTANT` of `application.doc`. On 53.12 and 53.30, versions 1 and 2 could be obtained and a version 3 could not; no call was made through version 1.
[^bool]: Tested on the emulated X5000.
[^unreg]: Tested on the emulated X5000. That a message then goes to a port without an owner is our conclusion.
[^flush]: Documented in `application.doc/SetApplicationAttrsA`.
[^global]: Documented in `application.doc/SetAppLibAttrsA`; the file name was read on the emulated X5000.
[^old]: [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2): `exec.doc` for named ports, `intuition.doc/EasyRequestArgs`, `iffparse.doc`, `rexxsyslib.doc`. None of its function lists has a call for notifications, for a dock or for holding back a blanker.
[^others]: Linux: freedesktop.org, [D-Bus](https://dbus.freedesktop.org/doc/dbus-specification.html), [application interface](https://specifications.freedesktop.org/desktop-entry-spec/latest/dbus.html), [notifications](https://specifications.freedesktop.org/notification-spec/latest/protocol.html), [idle inhibition](https://specifications.freedesktop.org/idle-inhibit-spec/latest/); GNOME, [`GApplication`](https://docs.gtk.org/gio/class.Application.html), [`GSettings`](https://docs.gtk.org/gio/class.Settings.html). Windows: Microsoft, [application IDs](https://learn.microsoft.com/en-us/windows/win32/shell/appids), [`CreateMutex()`](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-createmutexw), [`WM_CLOSE`](https://learn.microsoft.com/en-us/windows/win32/winmsg/wm-close), [dynamic data exchange](https://learn.microsoft.com/en-us/windows/win32/dataxchg/about-dynamic-data-exchange), [notifications](https://learn.microsoft.com/en-us/windows/apps/develop/notifications/app-notifications/), [registry](https://learn.microsoft.com/en-us/windows/win32/sysinfo/registry), [`SetThreadExecutionState()`](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-setthreadexecutionstate). macOS: Apple, [bundle identifier](https://developer.apple.com/documentation/bundleresources/information-property-list/cfbundleidentifier), [Launch Services](https://developer.apple.com/library/archive/documentation/Carbon/Conceptual/LaunchServicesConcepts/LSCConcepts/LSCConcepts.html), [Apple events](https://developer.apple.com/library/archive/documentation/AppleScript/Conceptual/AppleEvents/responding_aepg/responding_aepg.html), [User Notifications](https://developer.apple.com/documentation/usernotifications), [preferences](https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/UserDefaults/AboutPreferenceDomains/AboutPreferenceDomains.html), [power assertions](https://developer.apple.com/documentation/iokit/1557134-iopmassertioncreatewithname).
