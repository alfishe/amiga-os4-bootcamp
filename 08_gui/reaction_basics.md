[← Home](../README.md) · [User Interface](README.md)

# ReAction Basics — A Resizable Form, Step by Step

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE; classes V53 and newer

## Overview

ReAction is the toolkit of AmigaOS 4 for graphical user interfaces: buttons, text fields, lists, menus and the windows that contain them. You describe what belongs next to or below what, and ReAction computes positions and sizes. This guide builds one window with a form and a list, step by step, up to a complete program.

The computed positions are the reason to use it. A form made with plain Intuition or GadTools gadgets (a gadget is a control such as a button) has fixed coordinates. It breaks as soon as the user selects a larger font or drags the size gadget, unless the program computes every coordinate again. ReAction removes the coordinates. The program builds a tree of objects; the tree computes its minimum size, places its members and redraws them.

ReAction is not a layer above Intuition, the window system. It is a set of [BOOPSI classes](boopsi_on_ppc.md) on disk (BOOPSI: Basic Object Oriented Programming System for Intuition), and a button from it works in a normal window too. Two classes do the special work. **window.class** owns the Intuition window: it opens and closes it, reads its messages and gives you one number per event. **layout.gadget** owns other gadgets: it asks each for its limits and distributes the space.

The classes came with AmigaOS 3.5 and 3.9, and nearly all their functions still exist ([API coverage](../15_references/os3_api_coverage.md)). Source code moves over with interface calls and a new way to open classes. New in AmigaOS 4 are the methods to change a layout in an open window, `GA_HintInfo`, `WM_SNAPSHOT` and several classes; the [class catalog](reaction_class_catalog.md) lists them.

### When to Use ReAction, and When Not

It is the normal choice for a window with controls in it. Something else fits better in these cases:

| Situation | Choice |
|---|---|
| One question, a file, a font | [Requesters](menus_requesters_icons.md) |
| Source shared with AmigaOS 3.1 | GadTools still works: all 19 functions of 3.1 exist ([API coverage](../15_references/os3_api_coverage.md)), as do the ASL requesters and `struct Menu` menus. No layout, no new widgets |
| Canvas with a few controls | ReAction window with a space.gadget as the drawing area |
| Source uses MUI | MUI (Magic User Interface) is a separate toolkit that the system ships. The SDK has headers, autodocs (`AutoDocs/MUI`) and examples (`Examples/MUI`) for it. This base does not describe it; what a porter needs is in [Sources That Use MUI](../12_toolchain/porting_3x_sources.md#sources-that-use-mui) |
| A widget that no class offers | Your own [BOOPSI class](boopsi_on_ppc.md) inside a layout |

## Prerequisites

- A program that compiles and opens libraries; see [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)
- The SDK. The classes themselves belong to the system (`SYS:Classes/`)
- Tag lists (arrays of name and value, ended by `TAG_DONE`), and signals with `Wait()`; see [Messages and Signals](../03_exec/messages_and_signals.md)

Everything in ReAction is an *object* of a *class*, and a handful of calls of intuition.library handle all of them. [BOOPSI on PowerPC](boopsi_on_ppc.md) explains the system behind them; for this guide five verbs are enough:

| Verb | Call | Example |
|---|---|---|
| Create an object from a class, with a tag list of *attributes* | `NewObject(class, NULL, tags)` | a button with `GA_Text` and `GA_ID` |
| Read an attribute | `GetAttr(attribute, object, &value)`, `GetAttrs(object, tags)` | the text of a string gadget |
| Change an attribute | `SetAttrs()`; for a gadget in an open window `SetGadgetAttrs()` or `RefreshSetGadgetAttrs()` | disable a button |
| Send a *method*, a numbered request with arguments | `IDoMethod(object, METHOD_ID, arguments...)` | `WM_OPEN` opens the window |
| Free the object and what it owns | `DisposeObject(object)` | the window object with all gadgets |

---

## Step 1: Open the Classes

`NewObject(NULL, "button.gadget", ...)` finds a class only when its file is loaded. A name that is not loaded gives a NULL object, nothing more. Load with `OpenClass()` (V50):

```c fragment
/* Fragment: one class; the complete program is in step 6. */
Class *button_class;
struct ClassLibrary *lib =
    IIntuition->OpenClass("gadgets/button.gadget", 53, &button_class);
```

| Kind | Name for `OpenClass()` |
|---|---|
| Gadgets | `gadgets/<name>.gadget` |
| Images | `images/<name>.image` |
| Others | `<name>.class` without a directory |

The result is a library base. It is NULL if the file is missing, the usual reason on a user's system, or if its version is lower than the one you asked for. For classes with functions of their own, such as listbrowser.gadget, get the interface from it with `GetInterface()`.

Two older ways still appear in examples. Linking with `-lauto` opens every class whose base or interface the program mentions. `IWindow->WINDOW_GetClass()` and its relatives return the class pointer, but the autodocs mark these functions as deprecated.[^open]

---

## Step 2: Build the Tree

This is the form that the complete program in step 6 builds:

```mermaid
flowchart TD
    W["window.class"] --> R["layout: vertical, root"]
    R --> F["layout: vertical, weight 0"]
    R --> L["listbrowser, weight 100"]
    R --> B["layout: horizontal, weight 0"]
    F --> N["string + label"]
    F --> P["integer + label"]
    F --> K["chooser + label"]
    B --> A["button Add"]
    B --> D["button Remove"]
```

A layout has one direction. The default is horizontal; set `LAYOUT_Orientation` for a column. Nest layouts for everything else. Two buttons in a column look like this:

```c fragment
/* Fragment: layout_class and button_class come from OpenClass(). */
Object *root = IIntuition->NewObject(layout_class, NULL,
    LAYOUT_Orientation, LAYOUT_ORIENT_VERT,
    LAYOUT_AddChild, IIntuition->NewObject(button_class, NULL,
        GA_ID, 1, GA_Text, "_Open", GA_RelVerify, TRUE, TAG_DONE),
    LAYOUT_AddChild, IIntuition->NewObject(button_class, NULL,
        GA_ID, 2, GA_Text, "_Close", GA_RelVerify, TRUE, TAG_DONE),
    CHILD_WeightedHeight, 0,            /* belongs to the child before it */
    TAG_DONE);
```

`GA_RelVerify` makes the button report a click, `GA_ID` is the number that you get back, and the underscore marks the key that presses the button.

`LAYOUT_AddChild` is followed by `CHILD_` tags for that child:

| Tag | Meaning |
|---|---|
| `CHILD_WeightedWidth`, `CHILD_WeightedHeight` | Share of the extra space, default 100. **0 means: stay at the minimum** |
| `CHILD_MinWidth`, `CHILD_MaxHeight`, ... | Limits in pixels. They tie the form to one font size: avoid them |
| `CHILD_Label` | A label.image in front of the child. The labels of one layout are aligned as a column |
| `CHILD_NominalSize` | Use the preferred size of the child instead of the smallest |

### How the Size Is Computed

1. Before the window opens, the root asks each child for its minimum and maximum with the method `GM_DOMAIN`.
2. A layout adds the values in its direction and takes the largest across it. Spacing and labels are added.
3. window.class sets the limits of the window from the result.
4. At each resize, space above the minimum goes to the children by weight.

The questions go down the tree and the answers come back up; at a resize only sizes go down:

```mermaid
sequenceDiagram
    participant W as window.class
    participant R as Root layout
    participant C as Each child, gadget or layout
    Note over W,C: before the window opens
    W->>R: asks for the limits of the form
    R->>C: GM_DOMAIN: minimum and maximum?
    C-->>R: its limits, a nested layout asks its own children first
    R->>R: add along the direction, largest across, plus spacing and labels
    R-->>W: limits of the whole form
    W->>W: set the limits of the window
    Note over W,C: the user resizes the window
    W->>R: new size
    R->>R: share the space above the minimum by weight
    R->>C: new position and size
```

Two buttons in a column show the effect. The second has weight 0. The window opens at its minimum, both buttons 22 lines high. Make it 100 lines higher, and the first button takes all of them:

<img src="assets/layout_weights_extra_space.svg" width="860" alt="Two windows with two buttons each: at the minimum size both buttons are 22 lines high; with 100 more lines the button with weight 100 is 122 lines high and the button with weight 0 is still 22">

*The window opened with 64 × 105 pixels and was made 100 pixels wider as well.*[^weights]

So one member of every resizable form needs a weight that can absorb space: a list, a text editor, or an empty space.gadget. If all have weight 0, the space collects at the edge.

### A NULL Child Makes the Whole Layout Fail

`NewObject()` calls are usually nested. A NULL for `LAYOUT_AddChild` makes the whole layout fail: its result is NULL, and the other children in the tag list, before and after the NULL, are disposed. Do not use or free their pointers after that. All you see is that the form did not open. While developing, create doubtful objects in separate statements and check them.[^null]

---

## Step 3: Create the Window Object

window.class takes the `WA_` tags of `OpenWindowTags()` and its own `WINDOW_` tags. The object exists without a window: `WM_OPEN` opens it, `WM_CLOSE` closes it, and the gadgets with their contents survive. So does the size: a window that has been enlarged, closed and opened again comes back as large as it was.

| Tag | Reason |
|---|---|
| `WA_IDCMP` | At least `IDCMP_GADGETUP`. Add `IDCMP_EXTENDEDMOUSE` for the wheel |
| `WINDOW_Layout` | The root layout |
| `WINDOW_Position` | `WPOS_CENTERSCREEN`, `WPOS_CENTERMOUSE`, ... |
| `WINDOW_AppPort`, `WINDOW_IconifyGadget` | Iconify button. An iconified window is an icon on the Workbench screen, and Workbench reports the double-click on that icon as a message to this port, which the program creates and frees. Without the port the class cannot iconify |
| `WINDOW_GadgetHelp` | Shows the `GA_HintInfo` texts of the gadgets |
| `WINDOW_UniqueID` | Name for `WM_SNAPSHOT` and `WM_RESTORE`, which store position and size (V53.51) |
| `WINDOW_SharedPort` | One message port for several windows |
| `WINDOW_CopyTitle` | Copies `WA_Title`; must stand before it in the list (V54.15) |

Two traps in the names. `WA_Width` means the inner width here, as `WA_InnerWidth` does. And the gadget numbers 0xFFFB to 0xFFFE are reserved; count yours from 1.[^window]

---

## Step 4: The Event Loop

`WM_HANDLEINPUT` reads the port, lets the layout work and returns one event as a number: the class in the upper 16 bits, the gadget ID or key in the lower. Call it until it returns `WMHI_LASTMSG`. Its argument is the address of an `int16`, which receives the `Code` of the message; for a gadget event that is the [result code of the gadget](reaction_class_catalog.md#result-code-of-a-gadget), such as the selected line of a chooser.

```mermaid
flowchart TD
    M["GetAttr(WINDOW_SigMask):<br/>ask again in every round"] --> W["Wait(mask | SIGBREAKF_CTRL_C)"]
    W --> H["WM_HANDLEINPUT"]
    H --> Q{"Result"}
    Q -->|"an event"| S["by result & WMHI_CLASSMASK:<br/>GADGETUP: act on the GA_ID<br/>ICONIFY: WM_ICONIFY<br/>UNICONIFY: WM_OPEN<br/>CLOSEWINDOW: done = TRUE"]
    S --> H
    Q -->|"WMHI_LASTMSG"| D{"Close noted?"}
    D -->|"no"| M
    D -->|"yes"| X["leave the loop"]
```

*The loop of the [complete program](#step-6-the-complete-program). The inner loop empties the port, the outer one sleeps.*

A program that also has a network connection must wait for both in this one place: [Sockets in an Event Loop](../10_networking/sockets_in_event_loops.md) shows how.

| Event | Program does |
|---|---|
| `WMHI_GADGETUP` | `result & WMHI_GADGETMASK` is the `GA_ID` |
| `WMHI_CLOSEWINDOW` | Leaves the loop. The window is still open |
| `WMHI_ICONIFY` | Calls `WM_ICONIFY`, sets its window pointer to NULL |
| `WMHI_UNICONIFY` | Calls `WM_OPEN`, stores the new pointer |
| `WMHI_JUMPSCREEN` | Moves to another screen: close, set the screen, open |
| `WMHI_MENUPICK` | Walks through the selected menu items; needs `IDCMP_MENUPICK` in `WA_IDCMP`. See [Menus](menus_requesters_icons.md#menus) |
| `WMHI_RAWKEY` | The lower 16 bits are the raw key code; needs `IDCMP_RAWKEY` |
| `WMHI_VANILLAKEY` | The lower 16 bits are the character; needs `IDCMP_VANILLAKEY` |

The program of this guide uses the first four. window.class reports more events, among them mouse buttons and movement, and `window_cl.doc/WM_HANDLEINPUT` lists them all.

The window object outlives its window, and the program's window pointer is valid in only one of three states:

```mermaid
stateDiagram-v2
    state "Object only: window pointer NULL" as Closed
    state "Window open: pointer valid, mask 0x60000000" as Open
    state "Iconified: pointer NULL, mask 0x40000000" as Icon
    [*] --> Closed: NewObject
    Closed --> Open: WM_OPEN
    Open --> Closed: WM_CLOSE
    Open --> Icon: WMHI_ICONIFY, program calls WM_ICONIFY
    Icon --> Open: WMHI_UNICONIFY, program calls WM_OPEN
    Closed --> [*]: DisposeObject
```

*The mask is `WINDOW_SigMask` of a window with an AppPort. `DisposeObject()` also works in the other two states: it closes an open window, as the program below does at its end.*[^mask]

**Call `WM_HANDLEINPUT` whenever the signal arrives**, also when you expect no event. With `LAYOUT_DeferLayout` the redraw after a resize happens inside this call; [BOOPSI on PowerPC](boopsi_on_ppc.md#which-task-runs-your-method) shows which task does what.

**Read `WINDOW_SigMask` again in each round.** While the window is open, the mask has two signals: window port and AppPort. After iconifying, the window port is gone, and its signal may be given to something else.

**Identify the gadget by its ID.** If you look at the IDCMP message in a hook, `IAddress` is the root layout, not the button.

---

## Step 5: Read and Change Gadgets

Read with `GetAttr()` or `GetAttrs()`. Before reading, no "accept" step is needed; the string gadget returns its present text.

To change something visible, use `RefreshSetGadgetAttrs()` with the **window pointer**. With NULL for the window, the attribute changes and the screen does not.

A list in a listbrowser is an exec `List` that belongs to you. Detach it, change it, attach it:

1. `LISTBROWSER_Labels, ~0`
2. `AddTail()`, `Remove()`, `FreeListBrowserNode()`
3. `LISTBROWSER_Labels, &list` with refresh

Between 1 and 3 the gadget cannot draw. For long computations build new nodes first and detach only for the insertion.

### Adding Members to an Open Window

`LAYOUT_AddChild` with `SetGadgetAttrs()` on an open window can deadlock. The autodoc says so and offers methods instead (V53):[^addchild]

```c fragment
/* Fragment: root, win_obj, win and new_button come from the program. */
IIntuition->IDoMethod(root, LM_ADDCHILD, win, new_button, NULL);
IIntuition->IDoMethod(win_obj, WM_RETHINK);
```

You need both calls. `LM_ADDCHILD` alone changes no size and no limit; `WM_RETHINK` then computes new limits and enlarges the window if the new member needs it. The way back is not symmetrical. After `LM_REMOVECHILD` and `WM_RETHINK` the minimum shrinks, but the window stays as large as it is. `LM_REMOVECHILD` also disposes the object, so forget its pointer.

---

## Step 6: The Complete Program

A list of network services. Build it with:

```sh
ppc-amigaos-gcc -mcrt=newlib -O2 -Wall -o services services.c -lauto
```

The startup code of the C library opens exec and DOS, and `-lauto` opens Intuition, because the program uses `IIntuition` and does not define it. Only the classes are opened by hand.

Start the program from a Shell: it prints a line for each added row, and Ctrl-C in that Shell ends it. For a start by double-click it needs an icon and gets no arguments; [Workbench Start](workbench_startup.md) describes that case.

```c
#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/intuition.h>
#include <proto/listbrowser.h>
#include <classes/window.h>
#include <gadgets/button.h>
#include <gadgets/chooser.h>
#include <gadgets/integer.h>
#include <gadgets/layout.h>
#include <gadgets/listbrowser.h>
#include <gadgets/string.h>
#include <images/label.h>
#include <stdio.h>

enum { GID_NAME = 1, GID_PORT, GID_KIND, GID_LIST, GID_ADD, GID_REMOVE };
enum { C_WINDOW, C_LAYOUT, C_BUTTON, C_STRING, C_INTEGER, C_CHOOSER, C_LIST, C_LABEL, C_COUNT };

static const CONST_STRPTR class_names[C_COUNT] = {
    "window.class", "gadgets/layout.gadget", "gadgets/button.gadget",
    "gadgets/string.gadget", "gadgets/integer.gadget", "gadgets/chooser.gadget",
    "gadgets/listbrowser.gadget", "images/label.image"
};
static struct ClassLibrary *libs[C_COUNT];
static Class *cls[C_COUNT];

struct ListBrowserIFace *IListBrowser;          /* for the node functions */

static STRPTR kinds[] = { "TCP", "UDP", NULL };
static struct List rows;
static struct ColumnInfo *columns;
static Object *win_obj, *name, *number, *kind, *list, *remove_button;
static struct Window *win;

static BOOL open_classes(void)
{
    for (int i = 0; i < C_COUNT; i++) {
        libs[i] = IIntuition->OpenClass(class_names[i], 53, &cls[i]);
        if (libs[i] == NULL) {
            printf("no %s V53\n", class_names[i]);
            return FALSE;
        }
    }
    IListBrowser = (struct ListBrowserIFace *)IExec->GetInterface(
        (struct Library *)libs[C_LIST], "main", 1, NULL);
    return IListBrowser != NULL;
}

static void close_classes(void)
{
    IExec->DropInterface((struct Interface *)IListBrowser);
    for (int i = C_COUNT - 1; i >= 0; i--) IIntuition->CloseClass(libs[i]);
}

static Object *label(CONST_STRPTR text)
{
    return IIntuition->NewObject(cls[C_LABEL], NULL, LABEL_Text, text, TAG_DONE);
}

static Object *button(uint32 id, CONST_STRPTR text, BOOL disabled)
{
    return IIntuition->NewObject(cls[C_BUTTON], NULL,
        GA_ID, id, GA_Text, text, GA_RelVerify, TRUE, GA_TabCycle, TRUE,
        GA_Disabled, disabled, TAG_DONE);
}

static BOOL build(struct MsgPort *app_port)
{
    Object *fields, *buttons, *root;

    fields = IIntuition->NewObject(cls[C_LAYOUT], NULL,
        LAYOUT_Orientation, LAYOUT_ORIENT_VERT,
        LAYOUT_AddChild, name = IIntuition->NewObject(cls[C_STRING], NULL,
            GA_ID, GID_NAME, GA_RelVerify, TRUE, GA_TabCycle, TRUE,
            STRINGA_MaxChars, 40, STRINGA_MinVisible, 16,
            GA_HintInfo, "Name of the service", TAG_DONE),
        CHILD_Label, label("_Name"),
        LAYOUT_AddChild, number = IIntuition->NewObject(cls[C_INTEGER], NULL,
            GA_ID, GID_PORT, GA_RelVerify, TRUE, GA_TabCycle, TRUE,
            INTEGER_Minimum, 1, INTEGER_Maximum, 65535, INTEGER_Number, 80,
            TAG_DONE),
        CHILD_Label, label("_Port"),
        LAYOUT_AddChild, kind = IIntuition->NewObject(cls[C_CHOOSER], NULL,
            GA_ID, GID_KIND, GA_RelVerify, TRUE, GA_TabCycle, TRUE,
            CHOOSER_LabelArray, kinds, TAG_DONE),
        CHILD_Label, label("_Kind"),
        TAG_DONE);

    buttons = IIntuition->NewObject(cls[C_LAYOUT], NULL,
        LAYOUT_EvenSize, TRUE,
        LAYOUT_AddChild, button(GID_ADD, "_Add", FALSE),
        LAYOUT_AddChild, remove_button = button(GID_REMOVE, "_Remove", TRUE),
        TAG_DONE);

    root = IIntuition->NewObject(cls[C_LAYOUT], NULL,
        LAYOUT_Orientation, LAYOUT_ORIENT_VERT,
        LAYOUT_SpaceOuter, TRUE, LAYOUT_DeferLayout, TRUE,
        LAYOUT_AddChild, fields, CHILD_WeightedHeight, 0,
        LAYOUT_AddChild, list = IIntuition->NewObject(cls[C_LIST], NULL,
            GA_ID, GID_LIST, GA_RelVerify, TRUE, GA_TabCycle, TRUE,
            LISTBROWSER_Labels, &rows, LISTBROWSER_ColumnInfo, columns,
            LISTBROWSER_ColumnTitles, TRUE, LISTBROWSER_ShowSelected, TRUE,
            LISTBROWSER_MinVisible, 4, TAG_DONE),
        LAYOUT_AddChild, buttons, CHILD_WeightedHeight, 0,
        TAG_DONE);

    if (!fields || !buttons || !name || !number || !kind || !list
        || !remove_button || !root) {
        /* A layout that fails has already disposed its other children, so
         * nothing is left: root is NULL as soon as one member is NULL. */
        IIntuition->DisposeObject(root);
        return FALSE;
    }
    win_obj = IIntuition->NewObject(cls[C_WINDOW], NULL,
        WA_Title, "Services", WA_Activate, TRUE,
        WA_CloseGadget, TRUE, WA_DragBar, TRUE, WA_DepthGadget, TRUE,
        WA_SizeGadget, TRUE, WA_IDCMP, IDCMP_GADGETUP | IDCMP_EXTENDEDMOUSE,
        WINDOW_BuiltInScroll, TRUE, WINDOW_GadgetHelp, TRUE,
        WINDOW_AppPort, app_port, WINDOW_IconifyGadget, TRUE,
        WINDOW_Position, WPOS_CENTERSCREEN,
        WINDOW_Layout, root, TAG_DONE);
    if (win_obj == NULL) IIntuition->DisposeObject(root);  /* not freed by window.class */
    return win_obj != NULL;
}

/* The list must be detached while its nodes change. */
static void detach(void)
{
    IIntuition->SetGadgetAttrs((struct Gadget *)list, win, NULL,
        LISTBROWSER_Labels, ~0, TAG_DONE);
}

static void attach(void)
{
    struct Node *selected = NULL;

    IIntuition->RefreshSetGadgetAttrs((struct Gadget *)list, win, NULL,
        LISTBROWSER_Labels, &rows, TAG_DONE);
    IIntuition->GetAttr(LISTBROWSER_SelectedNode, list, (uint32 *)&selected);
    IIntuition->RefreshSetGadgetAttrs((struct Gadget *)remove_button, win, NULL,
        GA_Disabled, selected == NULL, TAG_DONE);
}

static void add_row(void)
{
    STRPTR text = NULL;
    uint32 port = 0, type = 0;
    struct Node *node;

    IIntuition->GetAttrs(name, STRINGA_TextVal, &text, TAG_DONE);
    IIntuition->GetAttrs(number, INTEGER_Number, &port, TAG_DONE);
    IIntuition->GetAttrs(kind, CHOOSER_Selected, &type, TAG_DONE);
    if (text == NULL || text[0] == '\0') {
        IIntuition->IDoMethod(win_obj, WM_ACTIVATEGADGET, name);
        return;
    }
    node = IListBrowser->AllocListBrowserNode(3,
        LBNA_Column, 0, LBNCA_CopyText, TRUE, LBNCA_Text, text,
        LBNA_Column, 1, LBNCA_CopyInteger, TRUE, LBNCA_Integer, &port,
        LBNA_Column, 2, LBNCA_Text, kinds[type & 1], TAG_DONE);
    if (node == NULL) return;
    printf("add %s %lu %s\n", text, port, kinds[type & 1]);
    detach();
    IExec->AddTail(&rows, node);
    attach();
}

static void remove_row(void)
{
    struct Node *node = NULL;

    IIntuition->GetAttr(LISTBROWSER_SelectedNode, list, (uint32 *)&node);
    if (node == NULL) return;
    detach();
    IExec->Remove(node);
    IListBrowser->FreeListBrowserNode(node);
    attach();
}

static void gadget(uint32 id)
{
    switch (id) {
    case GID_ADD:    add_row();    break;
    case GID_REMOVE: remove_row(); break;
    case GID_LIST:
        IIntuition->RefreshSetGadgetAttrs((struct Gadget *)remove_button, win,
            NULL, GA_Disabled, FALSE, TAG_DONE);
        break;
    }
}

static void event_loop(void)
{
    BOOL done = FALSE;

    while (!done) {
        uint32 mask = 0, result, got;
        int16 code;

        /* Ask every time: the signal changes when the window is iconified. */
        IIntuition->GetAttr(WINDOW_SigMask, win_obj, &mask);
        got = IExec->Wait(mask | SIGBREAKF_CTRL_C);
        if (got & SIGBREAKF_CTRL_C) break;

        while ((result = IIntuition->IDoMethod(win_obj, WM_HANDLEINPUT, &code))
               != WMHI_LASTMSG) {
            switch (result & WMHI_CLASSMASK) {
            case WMHI_CLOSEWINDOW:
                done = TRUE;
                break;
            case WMHI_GADGETUP:
                gadget(result & WMHI_GADGETMASK);
                break;
            case WMHI_ICONIFY:
                if (IIntuition->IDoMethod(win_obj, WM_ICONIFY)) win = NULL;
                break;
            case WMHI_UNICONIFY:
                win = (struct Window *)IIntuition->IDoMethod(win_obj, WM_OPEN);
                if (win == NULL) done = TRUE;
                break;
            }
        }
    }
}

int main(void)
{
    struct MsgPort *app_port = NULL;
    int rc = RETURN_FAIL;

    IExec->NewList(&rows);
    if (open_classes()) {
        app_port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);
        columns = IListBrowser->AllocLBColumnInfo(3,
            LBCIA_Column, 0, LBCIA_Title, "Name", LBCIA_Weight, 60,
            LBCIA_Column, 1, LBCIA_Title, "Port", LBCIA_Weight, 20,
            LBCIA_Column, 2, LBCIA_Title, "Kind", LBCIA_Weight, 20, TAG_DONE);
        if (app_port != NULL && columns != NULL && build(app_port)) {
            win = (struct Window *)IIntuition->IDoMethod(win_obj, WM_OPEN);
            if (win != NULL) {
                event_loop();
                rc = RETURN_OK;
            }
            IIntuition->DisposeObject(win_obj);     /* closes, frees all objects */
        }
        /* Not owned by the gadget: */
        IListBrowser->FreeListBrowserList(&rows);
        if (columns != NULL) IListBrowser->FreeLBColumnInfo(columns);
        IExec->FreeSysObject(ASOT_PORT, app_port);
    }
    close_classes();
    return rc;
}
```

Try it like this:[^program]

1. The window opens at its minimum size. Click into the name field, type `abc`, click on Add. The program prints `add abc 80 TCP`.
2. Enlarge the window. The list grows, and the name field keeps its height.
3. Click on the row: Remove becomes active. Click on Remove: the list is empty and the button disabled again.
4. Leave the mouse alone: `n` activates the name field, a text and Return leave it, and `a` presses Add. The underscore in the label and button texts is all that this needs.
5. Click on the iconify button: `win` is NULL now. Ctrl-C ends the program from the iconified state.

Five tags of the program were not named in the steps. All can be left out without breaking it:[^extratags]

| Tag | Effect |
|---|---|
| `WINDOW_BuiltInScroll` | The mouse wheel scrolls the list without code of yours (V52) |
| `GA_TabCycle` | The gadget takes part when the user moves through the form with Tab and Shift-Tab |
| `LAYOUT_SpaceOuter` | Leaves space between the border of the layout and its members |
| `LAYOUT_EvenSize` | Gives all members the minimum size of the largest, here two buttons of equal width |
| `LISTBROWSER_ShowSelected` | Keeps the clicked row highlighted |

The next step for this program, a menu, an ARexx port and translated texts served by the same loop, is [A Complete ReAction Application](reaction_application.md).

---

## Best Practices

1. Open every class with `OpenClass()` and report the name of the one that fails.
2. Give at least one member of a resizable form a weight above 0.
3. Leave pixel limits away; let the classes compute the size from the font.
4. Give every gadget that reports events a `GA_ID`, counted from 1.
5. Read `WINDOW_SigMask` before each `Wait()`, and call `WM_HANDLEINPUT` until `WMHI_LASTMSG`.
6. Keep the window pointer current: NULL after iconify and close, new after `WM_OPEN`.
7. Pass the window pointer when you change a visible gadget.
8. Detach a list before you change it.
9. Read the fields when you need the values, not at each event.
10. Dispose only the window object, then free lists and column information.

---

## Pitfalls

### The Form Opens on Your System Only

```c fragment
/* Fragment: wrong. Nobody learns which class is missing, and 54 is not needed. */
lib = IIntuition->OpenClass("gadgets/button.gadget", 54, &button_class);
if (lib == NULL) return RETURN_FAIL;
```

A class failed to open, and all you get is a NULL window object. Report the class name, as `open_classes()` in the complete program does, and do not ask for a higher version than you need.

### SetGadgetAttrs() With a Stale Window Pointer

```c fragment
/* Fragment: wrong. After WM_ICONIFY the window does not exist. */
IIntuition->IDoMethod(win_obj, WM_ICONIFY);
IIntuition->RefreshSetGadgetAttrs((struct Gadget *)list, win, NULL,
    LISTBROWSER_Labels, &rows, TAG_DONE);
```

Set `win` to NULL when the window closes. The same call with NULL is correct for a closed window:

```c fragment
/* Fragment: right. */
if (IIntuition->IDoMethod(win_obj, WM_ICONIFY)) win = NULL;
IIntuition->RefreshSetGadgetAttrs((struct Gadget *)list, win, NULL,
    LISTBROWSER_Labels, &rows, TAG_DONE);
```

### Disposing Twice

```c fragment
/* Fragment: wrong. The window object has already freed the layout. */
IIntuition->DisposeObject(win_obj);
IIntuition->DisposeObject(root);
```

The window object owns the layout, the layout owns its children. `DisposeObject(win_obj)` frees them all. Only when `NewObject()` for the window itself fails do you still own the root layout: window.class gives up before it reads `WINDOW_Layout`.[^dispose] Lists, column information and icons stay with the program unless the autodoc says otherwise. The listbrowser example frees its rows **after** the object, because the gadget refers to them.

```mermaid
flowchart TB
    subgraph D["Freed by DisposeObject(win_obj)"]
        W["window object<br/>and its open window"] --> R["root layout"]
        R --> C["child layouts, gadgets,<br/>label images"]
    end
    subgraph P["Freed by the program, afterwards"]
        L["rows of the list:<br/>FreeListBrowserList()"]
        K["column information:<br/>FreeLBColumnInfo()"]
        A["AppPort: FreeSysObject()"]
        X["classes: CloseClass()"]
    end
    C -.->|"listbrowser refers to"| L
    C -.->|"listbrowser refers to"| K
    W -.->|"WINDOW_AppPort"| A
```

*Who frees what in the complete program. The dotted arrows are references without ownership, and they give the order: the object first, then what it referred to.*

### No GADGETUP After the Tab Key

If the user leaves a string gadget with Tab, no `IDCMP_GADGETUP` arrives for it. A program that copies each field when its event arrives misses such changes. Read all fields when you need them, as `add_row()` does. If you need the event itself, take the notification of layout.gadget (`IDCMP_IDCMPUPDATE` or a model object): it carries `GA_ID`, `LAYOUT_RelVerify`, `LAYOUT_RelCode` and, for Tab, `LAYOUT_TabVerify` TRUE.[^tab]

### Blocking the Loop

While your code works for a second, the window can be resized, but its contents are not adapted, and buttons collect clicks. Move long work to a [process](../05_dos/processes.md), or set `WA_BusyPointer`, which in window.class also blocks input.

### What a 3.x Programmer Will Get Wrong

- `DoMethod()` from amiga.lib: the call is `IIntuition->IDoMethod()`. `amiga_lib.doc` still describes the old functions; new code does not need them.
- `WINDOW_HintInfo` arrays: replaced by `GA_HintInfo` in the gadget.
- `LAYOUT_LabelImage`: exists, has no effect.

---

## Compared With Other Toolkits

| ReAction | GadTools (3.x) | Qt | GTK | HTML and CSS |
|---|---|---|---|---|
| layout.gadget | none, fixed coordinates | `QHBoxLayout`, `QVBoxLayout` | `GtkBox` | flex container |
| `CHILD_WeightedWidth`, `CHILD_WeightedHeight` | none | stretch factor | `hexpand`, `vexpand`: yes or no, no weight | `flex-grow` |
| window.class | `OpenWindowTags()` | `QWidget` as a window | `GtkWindow` | the page |
| `WM_HANDLEINPUT` in your own loop | `GT_GetIMsg()` in your own loop | `exec()` runs the loop | `g_application_run()` runs the loop | the browser runs the loop |
| `GA_ID` in the event | gadget ID | signal and slot | signal and callback | event listener |

The layout is what the systems have in common; the events are not.[^others] In ReAction there are no signals and slots between widgets, no main loop object and no automatic thread hand-over. The loop is yours, and events are numbers. Call methods only from the task that opened the window: window.class runs its code in the caller's task and documents no locking.

---

## References

- SDK 54.25: `classes/window.h`, `gadgets/layout.h`, `gadgets/listbrowser.h`, `gadgets/chooser.h`, `intuition/classes.h`
- SDK autodocs: `window_cl.doc`, `layout_gc.doc`, `listbrowser_gc.doc`, `chooser_gc.doc`, `button_gc.doc`, `intuition.doc` (`OpenClass`)
- SDK examples: `GUI/Window/Window.c`, `GUI/Layout/`

## See Also

- [A Complete ReAction Application](reaction_application.md)
- [Workbench Start](workbench_startup.md)
- [ReAction Class Catalog](reaction_class_catalog.md)
- [BOOPSI on PowerPC](boopsi_on_ppc.md)
- [Intuition in AmigaOS 4](intuition_os4.md)
- [Menus, Requesters and Icons](menus_requesters_icons.md)
- [application.library](application_library.md)

[^open]: Names, NULL results and versions were tried on the emulated X5000; the deprecation is in `button_gc.doc/BUTTON_GetClass`.
[^weights]: Emulated X5000, window.class 54.7, layout.gadget 54.2, button.gadget 53.21. The first button went from 22 to 122 lines, the second stayed at 22. With window.class 54.14 and layout.gadget 54.8 the weights, NULL children and `LM_ADDCHILD` behave the same, with other pixel sizes. The tags of the table are from `gadgets/layout.h` and `layout_gc.doc`.
[^null]: Tested with layout.gadget 54.2 by counting the objects of a private class.
[^window]: `classes/window.h` and `window_cl.doc`, which has both traps and the blocking by `WA_BusyPointer`.
[^mask]: Read on the emulated X5000 with window.class 54.7. The content of `IAddress` is documented in `layout_gc.doc`.
[^addchild]: Documented in `layout_gc.doc`. In our test on the emulated X5000 `WM_RETHINK` enlarged the window from 164 to 210 pixels, the width of the new button. After the removal the minimum went back to 64, and the window stayed at 210.
[^program]: These steps were run on the emulated X5000 with injected mouse and key events. The window opened with 284 × 267 pixels. Enlarged by 120 × 80, its list grew from 270 × 112 to 390 × 192, and the name field stayed at a height of 22.
[^dispose]: Disassembly of window.class 54.7, `OM_NEW` at 0x01001A20.
[^tab]: Documented in `layout_gc.doc`.
[^extratags]: `window_cl.doc`, `layout_gc.doc` and `listbrowser_gc.doc`, which describes `GA_TabCycle` and `LISTBROWSER_ShowSelected`.
[^others]: GadTools: [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2), `gadtools.doc`, `libraries/gadtools.h`. Qt: [layouts and stretch factors](https://doc.qt.io/qt-6/layout.html), [`QWidget`](https://doc.qt.io/qt-6/qwidget.html), [`exec()`](https://doc.qt.io/qt-6/qapplication.html), [signals and slots](https://doc.qt.io/qt-6/signalsandslots.html). GTK: [`GtkBox`](https://docs.gtk.org/gtk4/class.Box.html), [`hexpand`](https://docs.gtk.org/gtk4/property.Widget.hexpand.html), [`GtkWindow`](https://docs.gtk.org/gtk4/class.Window.html), [`g_application_run()`](https://docs.gtk.org/gio/method.Application.run.html), [signals](https://docs.gtk.org/gobject/signals.html). Web: [flexible box layout](https://drafts.csswg.org/css-flexbox-1/), [event loops](https://html.spec.whatwg.org/multipage/webappapis.html), [event listeners](https://dom.spec.whatwg.org/).
