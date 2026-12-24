[← Home](../README.md) · [User Interface](README.md)

# A Complete ReAction Application — Window, Menu, ARexx Port and Catalog in One Event Loop

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE; window.class and arexx.class V53, intuition.library 54.6 for the menu, locale.library V50

## Overview

A finished program for the desktop has more than a window. It has a menu, it can be controlled by scripts, and it speaks the language of its user. On AmigaOS 4 these are four separate parts: a window object of [ReAction](reaction_basics.md), a menu tree of [menuclass](menus_requesters_icons.md), an ARexx port of [arexx.class](../11_libraries/scripting_arexx_python.md) and a [catalog](../11_libraries/locale_and_charsets.md) of locale.library. Each of the four articles shows its part alone, with a loop of its own.

This guide puts them into **one program with one loop**. Three questions come up only when the parts meet, and the guide answers them:

- **Who waits for what?** The window and the ARexx port each have a signal. The program waits for both in one `Wait()` and serves the object whose signal arrived.
- **Where does an action live?** A click, a menu item and an ARexx command that mean the same thing call the same function. Then a script can do what the user can.
- **In which order does it end?** The texts of gadgets and menu belong to the catalog, and the open window uses the menu. So the window goes first and the catalog last.

The example is a counter with two buttons. It is small on purpose: everything that is not about joining the parts is left out. Read [ReAction Basics](reaction_basics.md) first; this page explains nothing about layouts.

---

## Prerequisites

| You need | Where |
|---|---|
| A ReAction window with an event loop | [ReAction Basics](reaction_basics.md) |
| Menu objects and the chain of selections | [Menus](menus_requesters_icons.md#menus) |
| The command table of arexx.class | [Scripting](../11_libraries/scripting_arexx_python.md#step-2-the-command-table) |
| `OpenCatalog()`; how a catalog is made | [Locale](../11_libraries/locale_and_charsets.md#catalogs); [Making a Catalog](../11_libraries/making_catalogs.md) |

---

## The Parts and Their Signals

```mermaid
flowchart TB
    subgraph S["Sources of events"]
        U["User: click, menu, key"]
        X["Script: ADD 5 to port COUNTER"]
        C["Shell: Ctrl-C"]
    end
    U -->|"signal of WINDOW_SigMask"| W["Wait(window | arexx | Ctrl-C)"]
    X -->|"signal of AREXX_SigMask"| W
    C -->|"SIGBREAKF_CTRL_C"| W
    W --> HW["WM_HANDLEINPUT until WMHI_LASTMSG:<br/>WMHI_GADGETUP, WMHI_MENUPICK"]
    W --> HR["AM_HANDLEEVENT:<br/>calls the command function"]
    HW --> A["do_add(), do_reset(), running = FALSE"]
    HR --> A
    A --> D["show(): new text in the window"]
```

*Three sources, one `Wait()`, and one set of functions that do the work.*

Both objects run their code in the task that calls them: `WM_HANDLEINPUT` and `AM_HANDLEEVENT` return when they are done, and a command function is an ordinary function call inside `AM_HANDLEEVENT`. It may therefore change gadgets just as the code after a click may. No lock is needed between the two halves, because they never run at the same time.[^context]

The two masks differ in one point. `WINDOW_SigMask` changes when the window is iconified, so read it before every `Wait()`. The ARexx port exists from `NewObject()` to `DisposeObject()`; the program reads `AREXX_SigMask` once.[^masks]

---

## Step 1: Texts From the Catalog

Every text that the user sees has a number and a built-in English version. The two lists come from a header that a tool makes from the catalog description `counter.cd`; [Making a Catalog](../11_libraries/making_catalogs.md) shows this file, the tool and the German translation. The program below contains the header as a block of `#define` lines, so that it is one file.

One macro hides the call:

```c fragment
/* Fragment: catalog is the result of OpenCatalog() and may be NULL. */
#define TXT(id) ILocale->GetCatalogStr(catalog, id, id##_STR)
```

Three rules follow from the way labels are written:

- **The underscore belongs to the text.** `"_Add"` becomes `"_Addieren"` in German, and the translator chooses the key. Nothing checks that two labels of a window use different keys; a translator must test the window.
- **The menu shortcut belongs to the text too.** In `"A|Add"` the part before the bar is the key that is pressed together with the right Amiga key. The German file has `"Z|Zurücksetzen"` for `"R|Reset"`.
- **Texts are fetched at run time.** A static array such as the `kinds[]` of a chooser cannot hold them. Fill the array after `OpenCatalog()`.

The catalog pointer is a global variable. It is opened before the first object and closed after the last one, because the strings of `GetCatalogStr()` lie inside the catalog.

## Step 2: One Function per Action

```c fragment
/* Fragment: the complete program is below. */
static void do_add(int32 n) { counter += n; show(); }

case GID_ADD: do_add(1); break;                     /* gadget      */
case MID_ADD: do_add(1); break;                     /* menu item   */
do_add(*(int32 *)cmd->ac_ArgList[0]);               /* ARexx: ADD 5 */
```

The command function adds only what the protocol needs: it reads the arguments and sets the result.

## Step 3: The Loop

```c fragment
/* Fragment: the body of the loop in the complete program. */
IIntuition->GetAttr(WINDOW_SigMask, win_obj, &win_mask);
got = IExec->Wait(win_mask | rexx_mask | SIGBREAKF_CTRL_C);
if (got & rexx_mask) IIntuition->IDoMethod(rexx, AM_HANDLEEVENT);
if (got & win_mask) window_events();
if (got & SIGBREAKF_CTRL_C) running = FALSE;
```

Test every bit, not only the first one that matches: several signals can arrive together. `window_events()` is the inner loop of [ReAction Basics](reaction_basics.md#step-4-the-event-loop) with one more case, `WMHI_MENUPICK`.

## Step 4: The Order at the End

```mermaid
flowchart TB
    W["1. DisposeObject(win_obj):<br/>closes the window, frees layout and gadgets"] --> M["2. DisposeObject(menu):<br/>no window uses it any more"]
    M --> R["3. DisposeObject(rexx):<br/>removes the port COUNTER"]
    R --> P["4. FreeSysObject(app_port)"]
    P --> C["5. CloseCatalog(catalog):<br/>no label points into it any more"]
    C --> K["6. CloseClass() in reverse order"]
```

*Each line frees something that the lines above it still referred to.*

The window object does not own the menu, so the program disposes both, the window first.[^order] The ARexx object may go before or after the window; it has no reference to it. What matters is that it goes while its command functions can still run: `DisposeObject()` of the port waited for a running macro when we tried it, as [Scripting](../11_libraries/scripting_arexx_python.md#unknown-or-not-tested) reports.

---

## The Complete Program

Build it with `ppc-amigaos-gcc -mcrt=newlib -O2 -Wall -o counter counter.c -lauto`. The startup code and `-lauto` open exec, DOS, Intuition, utility and locale; the four classes are opened by hand. The program compiles; **it was not run**.

```c
/* counter.c - window, menu, ARexx port and catalog in one event loop */
#include <classes/arexx.h>
#include <classes/window.h>
#include <dos/dos.h>
#include <gadgets/button.h>
#include <gadgets/layout.h>
#include <intuition/menuclass.h>
#include <libraries/locale.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <proto/intuition.h>
#include <proto/locale.h>
#include <proto/utility.h>
#include <rexx/storage.h>

/* In a project this block is "counter_strings.h", made from counter.cd. */
#define MSG_WINDOW_TITLE 1
#define MSG_VALUE_FMT 2
#define MSG_ADD_GAD 3
#define MSG_RESET_GAD 4
#define MSG_MENU_PROJECT 10
#define MSG_MENU_ADD 11
#define MSG_MENU_RESET 12
#define MSG_MENU_QUIT 13
#define MSG_WINDOW_TITLE_STR "Counter"
#define MSG_VALUE_FMT_STR "Value: %ld"
#define MSG_ADD_GAD_STR "_Add"
#define MSG_RESET_GAD_STR "_Reset"
#define MSG_MENU_PROJECT_STR "Project"
#define MSG_MENU_ADD_STR "A|Add"
#define MSG_MENU_RESET_STR "R|Reset"
#define MSG_MENU_QUIT_STR "Q|Quit"

#define TXT(id) ILocale->GetCatalogStr(catalog, id, id##_STR)

enum { GID_ADD = 1, GID_RESET };
enum { MID_ADD = 1, MID_RESET, MID_QUIT };              /* 0 is NO_MENU_ID */
enum { C_WINDOW, C_LAYOUT, C_BUTTON, C_AREXX, C_COUNT };

static const CONST_STRPTR class_names[C_COUNT] = {
    "window.class", "gadgets/layout.gadget", "gadgets/button.gadget", "arexx.class"
};
static struct ClassLibrary *libs[C_COUNT];
static Class *cls[C_COUNT];

static struct Catalog *catalog;         /* NULL: the built-in texts are used */
static Object *win_obj, *display, *menu, *rexx;
static struct Window *win;              /* NULL while iconified */
static int32 counter;
static BOOL running = TRUE;
static TEXT value_text[64];             /* shown by the gadget: must stay */
static TEXT result[16];                 /* ARexx result: must stay until the reply */

/* ---- the actions: gadgets, menu items and commands all end here ---- */

static void show(void)
{
    IUtility->SNPrintf(value_text, sizeof(value_text), TXT(MSG_VALUE_FMT), counter);
    IIntuition->RefreshSetGadgetAttrs((struct Gadget *)display, win, NULL,
        GA_Text, value_text, TAG_DONE);         /* win may be NULL */
}

static void do_add(int32 n) { counter += n; show(); }
static void do_reset(void)  { counter = 0;  show(); }

/* ---- ARexx: read the arguments, call the action, set the result ---- */

static void answer(struct ARexxCmd *cmd)
{
    IUtility->SNPrintf(result, sizeof(result), "%ld", counter);
    cmd->ac_Result = result;
}

static void rx_add(struct ARexxCmd *cmd, struct RexxMsg *msg)
{
    (void)msg;
    do_add(*(int32 *)cmd->ac_ArgList[0]);       /* /A/N: pointer, never NULL */
    answer(cmd);
}

static void rx_reset(struct ARexxCmd *cmd, struct RexxMsg *msg)
{
    (void)msg;
    do_reset();
    answer(cmd);
}

static void rx_get(struct ARexxCmd *cmd, struct RexxMsg *msg)
{
    (void)msg;
    answer(cmd);
}

static void rx_quit(struct ARexxCmd *cmd, struct RexxMsg *msg)
{
    (void)cmd;
    (void)msg;
    running = FALSE;                            /* the loop ends after the reply */
}

static void rx_help(struct ARexxCmd *cmd, struct RexxMsg *msg)
{
    (void)msg;
    cmd->ac_Result = (STRPTR)"ADD VALUE/A/N, RESET, GET, QUIT, HELP";
}

static struct ARexxCmd commands[] = {           /* not const: the class writes */
    { "ADD",   1, rx_add,   "VALUE/A/N", 0, NULL, 0, 0, NULL },
    { "RESET", 2, rx_reset, NULL,        0, NULL, 0, 0, NULL },
    { "GET",   3, rx_get,   NULL,        0, NULL, 0, 0, NULL },
    { "QUIT",  4, rx_quit,  NULL,        0, NULL, 0, 0, NULL },
    { "HELP",  5, rx_help,  NULL,        0, NULL, 0, 0, NULL },
    { NULL,    0, NULL,     NULL,        0, NULL, 0, 0, NULL }
};

/* ---- construction ---- */

static BOOL open_classes(void)
{
    for (int i = 0; i < C_COUNT; i++) {
        libs[i] = IIntuition->OpenClass(class_names[i], 53, &cls[i]);
        if (libs[i] == NULL) {
            if (IDOS->Output() != ZERO)
                IDOS->Printf("no %s V53\n", class_names[i]);
            return FALSE;
        }
    }
    return TRUE;
}

static void close_classes(void)
{
    for (int i = C_COUNT - 1; i >= 0; i--)
        IIntuition->CloseClass(libs[i]);        /* NULL is allowed */
}

static Object *item(CONST_STRPTR text, uint32 id)
{
    return IIntuition->NewObject(NULL, "menuclass",
        MA_Type, T_ITEM, MA_Label, text, MA_ID, id, TAG_DONE);
}

/* menuclass is part of intuition.library from 54.6. */
static Object *build_menu(void)
{
    return IIntuition->NewObject(NULL, "menuclass", MA_Type, T_ROOT,
        MA_AddChild, IIntuition->NewObject(NULL, "menuclass",
            MA_Type, T_MENU, MA_Label, TXT(MSG_MENU_PROJECT),
            MA_AddChild, item(TXT(MSG_MENU_ADD),   MID_ADD),
            MA_AddChild, item(TXT(MSG_MENU_RESET), MID_RESET),
            MA_AddChild, item(TXT(MSG_MENU_QUIT),  MID_QUIT),
            TAG_DONE),
        TAG_DONE);
}

static Object *button(uint32 id, CONST_STRPTR text)
{
    return IIntuition->NewObject(cls[C_BUTTON], NULL,
        GA_ID, id, GA_Text, text, GA_RelVerify, TRUE, TAG_DONE);
}

static BOOL build_window(struct MsgPort *app_port)
{
    Object *root;

    IUtility->SNPrintf(value_text, sizeof(value_text), TXT(MSG_VALUE_FMT), counter);
    root = IIntuition->NewObject(cls[C_LAYOUT], NULL,
        LAYOUT_Orientation, LAYOUT_ORIENT_VERT,
        LAYOUT_SpaceOuter, TRUE, LAYOUT_DeferLayout, TRUE,
        LAYOUT_AddChild, display = IIntuition->NewObject(cls[C_BUTTON], NULL,
            GA_ReadOnly, TRUE, GA_Text, value_text, TAG_DONE),
        LAYOUT_AddChild, IIntuition->NewObject(cls[C_LAYOUT], NULL,
            LAYOUT_EvenSize, TRUE,
            LAYOUT_AddChild, button(GID_ADD,   TXT(MSG_ADD_GAD)),
            LAYOUT_AddChild, button(GID_RESET, TXT(MSG_RESET_GAD)),
            TAG_DONE),
        CHILD_WeightedHeight, 0,
        TAG_DONE);
    if (root == NULL)                           /* a NULL child: nothing is left */
        return FALSE;
    win_obj = IIntuition->NewObject(cls[C_WINDOW], NULL,
        WA_Title, TXT(MSG_WINDOW_TITLE), WA_Activate, TRUE,
        WA_CloseGadget, TRUE, WA_DragBar, TRUE, WA_DepthGadget, TRUE,
        WA_SizeGadget, TRUE, WA_IDCMP, IDCMP_GADGETUP | IDCMP_MENUPICK,
        WINDOW_AppPort, app_port, WINDOW_IconifyGadget, TRUE,
        WINDOW_Position, WPOS_CENTERSCREEN,
        WINDOW_MenuStrip, menu,                 /* NULL: a window without menu */
        WINDOW_Layout, root, TAG_DONE);
    if (win_obj == NULL)
        IIntuition->DisposeObject(root);        /* still ours in this case */
    return win_obj != NULL;
}

/* ---- events ---- */

static void menu_events(void)
{
    uint32 id = NO_MENU_ID;

    /* One event can carry several selections. */
    while ((id = IIntuition->IDoMethod(menu, MM_NEXTSELECT, 0, id)) != NO_MENU_ID) {
        switch (id) {
        case MID_ADD:   do_add(1);       break;
        case MID_RESET: do_reset();      break;
        case MID_QUIT:  running = FALSE; break;
        }
    }
}

static void window_events(void)
{
    uint32 event;
    int16 code;

    while ((event = IIntuition->IDoMethod(win_obj, WM_HANDLEINPUT, &code))
           != WMHI_LASTMSG) {
        switch (event & WMHI_CLASSMASK) {
        case WMHI_CLOSEWINDOW:
            running = FALSE;
            break;
        case WMHI_GADGETUP:
            if ((event & WMHI_GADGETMASK) == GID_ADD) do_add(1);
            if ((event & WMHI_GADGETMASK) == GID_RESET) do_reset();
            break;
        case WMHI_MENUPICK:
            if (menu != NULL) menu_events();
            break;
        case WMHI_ICONIFY:
            if (IIntuition->IDoMethod(win_obj, WM_ICONIFY)) win = NULL;
            break;
        case WMHI_UNICONIFY:
            win = (struct Window *)IIntuition->IDoMethod(win_obj, WM_OPEN);
            if (win == NULL) running = FALSE;
            break;
        }
    }
}

static void event_loop(void)
{
    uint32 win_mask, rexx_mask = 0, got;

    IIntuition->GetAttr(AREXX_SigMask, rexx, &rexx_mask);       /* once */
    while (running) {
        win_mask = 0;
        IIntuition->GetAttr(WINDOW_SigMask, win_obj, &win_mask); /* each time */
        got = IExec->Wait(win_mask | rexx_mask | SIGBREAKF_CTRL_C);
        if (got & rexx_mask)
            IIntuition->IDoMethod(rexx, AM_HANDLEEVENT);        /* may call rx_...() */
        if (got & win_mask)
            window_events();
        if (got & SIGBREAKF_CTRL_C)
            running = FALSE;
    }
}

int main(void)
{
    struct MsgPort *app_port = NULL;
    uint32 error = 0;
    int rc = RETURN_FAIL;

    /* First the catalog: every label below comes from it. */
    catalog = ILocale->OpenCatalog(NULL, "counter.catalog",
        OC_BuiltInLanguage, "english", TAG_DONE);       /* NULL is normal */

    if (open_classes()) {
        app_port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);
        if (LIB_IS_AT_LEAST(IntuitionBase, 54, 6))
            menu = build_menu();                /* older system: no menu */
        rexx = IIntuition->NewObject(cls[C_AREXX], NULL,
            AREXX_HostName, "COUNTER",          /* port COUNTER.1, COUNTER.2, ... */
            AREXX_Commands, commands,
            AREXX_ErrorCode, &error,
            TAG_DONE);
        if (app_port != NULL && rexx != NULL && build_window(app_port)) {
            win = (struct Window *)IIntuition->IDoMethod(win_obj, WM_OPEN);
            if (win != NULL) {
                event_loop();
                rc = RETURN_OK;
            }
        } else if (rexx == NULL && IDOS->Output() != ZERO) {
            IDOS->Printf("no ARexx port, reason %lu\n", error);
        }
        IIntuition->DisposeObject(win_obj);     /* 1. window, layout, gadgets */
        IIntuition->DisposeObject(menu);        /* 2. the menu tree */
        IIntuition->DisposeObject(rexx);        /* 3. the port */
        IExec->FreeSysObject(ASOT_PORT, app_port);  /* 4. */
    }
    ILocale->CloseCatalog(catalog);             /* 5. after the last label */
    close_classes();                            /* 6. */
    return rc;
}
```

What to expect, by the documents: the port is called `COUNTER.1` for the first instance, because the program does not set `AREXX_NoSlot`. A script then controls it like this:

```rexx
/* add.rexx: needs a running counter */
options results
address 'COUNTER.1'
'ADD 5'
say 'value is' result
'HELP'
say result
```

Things worth copying from the program:

- **A NULL catalog, a NULL menu and a NULL window pointer are normal states**, and no code tests for them where the system accepts NULL: `GetCatalogStr()`, `WINDOW_MenuStrip`, `RefreshSetGadgetAttrs()`, `DisposeObject()`, `CloseCatalog()`.
- **`show()` works while the window is iconified.** A script may send `ADD` at any time; the gadget takes the new text, and the window shows it when it opens again.
- **`running` is set, never acted on at once.** `rx_quit()` returns first, so that the class can reply to the script; the loop ends afterwards.
- **Messages for the Shell are guarded.** A program that was started from Workbench has no Shell behind it; [Workbench Start](workbench_startup.md) describes that kind of start and the icon it needs.

---

## Testing the Translation

1. Make `Catalogs/german/counter.catalog` next to the program, as [Making a Catalog](../11_libraries/making_catalogs.md) shows.
2. For a test without changing the preferences, add `OC_Language, "german",` to the `OpenCatalog()` call. Remove it afterwards: the user's settings decide.
3. Check the window title, both buttons with their underlined keys, the menu with its shortcuts, and the width of the window: `_Zurücksetzen` is twice as long as `_Reset`, and the layout must take it without a change in the program.

---

## Best Practices

1. Open the catalog first and close it last.
2. Read `WINDOW_SigMask` before every `Wait()`, and test every signal bit after it.
3. Let gadget, menu item and ARexx command call the same function.
4. Keep the result string of a command and the text of a gadget in memory that stays.
5. Dispose in the order window, menu, ARexx object; then free the ports and close the catalog.
6. Never open a requester that waits for the user from a command function; a script has nobody to click.
7. Offer `QUIT` and `HELP`, and one command for every menu item.

---

## Pitfalls

### 1. The Deaf Window: Waiting for One Mask Only

```c fragment
/* Wrong: while the program waits here, no ARexx command is answered,
   and every script that talks to it stops. */
IExec->Wait(win_mask | SIGBREAKF_CTRL_C);

/* Right */
IExec->Wait(win_mask | rexx_mask | SIGBREAKF_CTRL_C);
```

The same happens inside a modal requester or a long computation: the script waits until the program is back in its loop.

### 2. The Early Goodbye: Catalog Closed Before the Window

```c fragment
/* Wrong: the title, the buttons and the menu still point into the catalog. */
ILocale->CloseCatalog(catalog);
IIntuition->DisposeObject(win_obj);
```

The pointers from `GetCatalogStr()` are invalid after `CloseCatalog()`, and the objects still hold them. With English settings there is no catalog and the texts are the built-in ones, so the mistake can stay unnoticed until a user with a translation runs the program.

### 3. The Stale Mask: `WINDOW_SigMask` Read Once

After iconifying, the window port is gone and its signal bit can be given to something else. A loop that keeps the old mask either never wakes up for the window or wakes up for a stranger. [ReAction Basics](reaction_basics.md#step-4-the-event-loop) has the two values that were read.

---

## Troubleshooting

| Symptom | Cause | Solution |
|---|---|---|
| Script: error 13, "Host environment not found" | the port has a slot number | address `COUNTER.1`, or set `AREXX_NoSlot` and handle the second instance |
| The script hangs at a command | the program is not in its loop | no modal requester and no long work in the task of the window |
| Texts stay English | no catalog found, which is not an error | check `PROGDIR:Catalogs/<language>/counter.catalog` and the language name; see [How `OpenCatalog()` Works](../11_libraries/locale_and_charsets.md#how-opencatalog-works) |
| A menu item is never reported | it has no `MA_ID`, or `IDCMP_MENUPICK` is missing in `WA_IDCMP` | set both |
| No menu at all | intuition.library older than 54.6 | intended; for older systems see [Menus](menus_requesters_icons.md) |

---

## Compared With Other Systems

| Subject[^compare] | AmigaOS 4 | Qt | GTK | Win32 | Where the comparison ends |
|---|---|---|---|---|---|
| Several event sources in one loop | signal bits combined in `Wait()` | the event loop of `QCoreApplication`; sockets through `QSocketNotifier` | `GMainLoop` with sources | `MsgWaitForMultipleObjects()` | here the loop is yours, and each source is one bit of 32 |
| One action for menu, button and script | a function that all three call | `QAction` | `GAction` | command ID in `WM_COMMAND` | no action object; nothing disables menu item and button together |
| Translated texts | numbers into a catalog | `tr()` and `.qm` files | gettext | string resources | texts are fetched one by one, at run time |

---

## References

- SDK 54.25: `classes/window.h`, `classes/arexx.h`, `intuition/menuclass.h`, `libraries/locale.h`, `exec/libraries.h` (`LIB_IS_AT_LEAST`)
- SDK autodocs: `window_cl.doc`, `arexx_cl.doc`, `locale.doc`
- SDK examples: `GUI/ARexx/ARexxExample.c` (window and ARexx port in one loop), `GUI/MenuClass/MenuClassLocalize.c` (menu labels as catalog numbers through `MA_StringHook`)
- [UI Style Guide: ARexx](https://wiki.amigaos.net/wiki/UI_Style_Guide_ARexx)

## See Also

- [ReAction Basics](reaction_basics.md)
- [Menus, Requesters and Icons](menus_requesters_icons.md)
- [Scripting](../11_libraries/scripting_arexx_python.md)
- [Locale and Character Sets](../11_libraries/locale_and_charsets.md)
- [Making a Catalog](../11_libraries/making_catalogs.md)
- [Workbench Start](workbench_startup.md)
- [application.library](application_library.md): the next step for a program with windows
- [Shipping a Program](../12_toolchain/shipping_a_program.md)

[^context]: `arexx_cl.doc`, datasheet: methods and callbacks run in the context of the calling task. For window.class see [BOOPSI on PowerPC](boopsi_on_ppc.md#which-task-runs-your-method).
[^masks]: `WINDOW_SigMask`: read on the emulated X5000, see [ReAction Basics](reaction_basics.md#step-4-the-event-loop). `AREXX_SigMask`: our conclusion from `arexx_cl.doc`, where `OM_NEW` sets up the port and `OM_DISPOSE` closes it; the SDK example `GUI/ARexx/ARexxExample.c` reads the mask once, before its loop.
[^order]: The order window before menu was run with the example of [Menus, Requesters and Icons](menus_requesters_icons.md#disposing-the-menu-first). The version 54.6 is the one that the SDK example `GUI/MenuClass/MenuClass.c` asks for.
[^compare]: Qt: [`QSocketNotifier`](https://doc.qt.io/qt-6/qsocketnotifier.html), [`QAction`](https://doc.qt.io/qt-6/qaction.html), [`tr()`](https://doc.qt.io/qt-6/i18n-source-translation.html). GTK: [main loop](https://docs.gtk.org/glib/main-loop.html), [`GAction`](https://docs.gtk.org/gio/iface.Action.html), [gettext(3)](https://man7.org/linux/man-pages/man3/gettext.3.html). Win32: [`MsgWaitForMultipleObjects()`](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-msgwaitformultipleobjects), [`WM_COMMAND`](https://learn.microsoft.com/en-us/windows/win32/menurc/wm-command), [string resources](https://learn.microsoft.com/en-us/windows/win32/menurc/stringtable-resource).
