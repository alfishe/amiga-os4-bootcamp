[← Home](../README.md) · [User Interface](README.md)

# Menus, Requesters and Icons — menuclass, requester.class, asl, icon.library

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; menu objects need intuition.library 54.6, which every Final Edition has. Behavior checked on intuition.library 54.26, requester.class 53.18, icon.library 53.16

## Overview

This article covers three things that nearly every program with a window needs. A **menu** is the list of commands that opens with the right mouse button. A **requester** is a small window that asks the user something and waits for the answer: a yes or no, a file name, a font. An **icon** is the picture that stands for a file on the Workbench, stored in a file with the extension `.info`. All three exist since the first AmigaOS, and AmigaOS 4 adds a more capable way for each.

For menus the successor is **menuclass** (V54), and it cures an old weakness. In a 3.x program, moving the menu item "Save" one line down silently breaks the event handler. Intuition reports a menu *number* that is computed from the position: menu 0, item 3, sub-item 31, where 31 means "none". Every inserted line changes the numbers of the lines below it. menuclass replaces positions by **IDs that the program chooses**. It also removes the other limits of `struct Menu`: 31 menus, 63 items, one level of sub-items, no way to hide an entry. The old structures still work, and most existing programs use them.[^limits]

Requesters and icons went the same way. The old calls stay, and next to them stands an object or a new format that can do more:

| Subject | As in 3.x | New in AmigaOS 4 |
|---|---|---|
| Menus | `struct Menu`, GadTools `CreateMenus()`, `SetMenuStrip()` | `menuclass`, context menus for windows and gadgets (V54) |
| Requesters | `EasyRequest()`, `AutoRequest()` | More `REQ_` attributes in requester.class: timeout, inactive opening, and images, which 3.2 has too |
| File, font, mode selection | asl.library with tags | `StayOnTop` tags (V53.34), charset and outline options for fonts (V50) |
| Icons | `struct DiskObject`, tool types, `GetIconTagList()` | True-color images with alpha (V51), scaling (V51), icon modules |

"V54" for menus means intuition.library 54.6 or newer. The discs of 4.1 Final Edition carry 54.10, so **every Final Edition system has menuclass**; 4.1 Update 6 and everything before it does not.[^v54]

You should know how a window is built and how its events are read, see [ReAction Basics](reaction_basics.md). The three parts below can be read on their own.

---

## Menus

### Basic Use

```c fragment
/* Fragment: M_OPEN and M_QUIT are your own numbers, not 0. */
struct TagItem tags[] = {
    { NM_Menu, (uint32)"Project" },
    { NM_Item, (uint32)"O|Open..." }, { MA_ID, M_OPEN },
    { NM_Item, (uint32)"Q|Quit" },    { MA_ID, M_QUIT },
    { TAG_DONE, 0 }
};
Object *strip = IIntuition->NewObject(NULL, "menuclass", MA_Type, T_ROOT, TAG_DONE);

if (strip != NULL && IIntuition->IDoMethod(strip, MM_NEWMENU, 0, tags)) {
    /* pass "strip" to the window with WINDOW_MenuStrip or WA_MenuStrip */
}
```

Then handle `WMHI_MENUPICK` in the event loop, as `menu_event()` in the [complete example](#example) does.

In a label such as `"O|Open..."` the letter before the bar is the keyboard shortcut. The user presses it together with the **right Amiga key**, the key to the right of the space bar; on a PC keyboard that is the right Windows key ([Raw Key Codes](game_input.md#raw-key-codes)).

Which kind of menu to use:

| Program | Menu |
|---|---|
| Runs on 4.1 Final Edition and later (intuition.library 54.6) | menuclass |
| Must also run on 4.1 Update 6 or older, or shares its source with 3.x | `struct Menu` made from a `struct NewMenu` array: [Menus Before V54](#menus-before-v54-struct-newmenu) |
| Commands for the thing under the pointer | context menu, in addition to the menu strip |

### From the Right Button to Your Action

```mermaid
flowchart TD
    RMB["Right mouse button"] --> HOOK{"WA_ContextMenuHook set?"}
    HOOK -->|"yes, returns a menu"| CTX["Context menu under the pointer"]
    HOOK -->|"no, or returns NULL"| STRIP["Menu strip of the window"]
    CTX --> PICK["IDCMP_MENUPICK with tag list"]
    STRIP --> PICK
    PICK --> TREE["WINDOW_MenuAddress: which tree"]
    TREE --> NEXT["MM_NEXTSELECT, starting with NO_MENU_ID"]
    NEXT -->|"ID"| ACT["Your action"]
    ACT --> NEXT
    NEXT -->|"NO_MENU_ID"| END["Finished"]
```

A menu is a tree of objects of one class. `MA_Type` is `T_ROOT`, `T_MENU` or `T_ITEM`, and depth and number of items are not limited. The root goes to the window: `WINDOW_MenuStrip` with window.class, `WA_MenuStrip` with Intuition.

The user can pick several items before the menu closes. One event therefore stands for a **chain** of selections, and `MM_NEXTSELECT` walks through it.

Changing an attribute works while the menu is attached. For nearly all operations the class synchronizes with Intuition and computes the layout again, so `ClearMenuStrip()` before each change is no longer needed.[^menu]

### Building the Tree

`MM_NEWMENU` builds a tree from one tag list. `NM_Menu` and `NM_Item` start an entry, and the `MA_` tags after it belong to that entry. `NM_SubItems` with `SI_BEGIN` and `SI_END` encloses a deeper level. The result is 0 after an error in the structure, for example an `SI_END` too many.

The two tag lists of the [complete example](#example) give these two trees:

```mermaid
flowchart LR
    R["T_ROOT: the menu strip"] --> P["T_MENU Project"]
    R --> V["T_MENU View"]
    P --> O["T_ITEM Open..., ID 1"]
    P --> S["separator"]
    P --> A["T_ITEM About..., ID 5"]
    P --> Q["T_ITEM Quit, ID 6"]
    V --> G["T_ITEM Grid, ID 2, MA_Toggle"]
    V --> Z["T_ITEM Size, no ID"]
    Z --> SM["T_ITEM Small, ID 3, MA_MX"]
    Z --> LG["T_ITEM Large, ID 4, MA_MX"]
    C["T_ROOT: the context menu"] --> CV["T_MENU Canvas"]
    CV --> CC["T_ITEM Clear, ID 7"]
    CV --> CF["T_ITEM Fill, ID 8"]
```

*An item with sub-items is an item like any other with children of its own. The IDs do not depend on the place in the tree, so one handler serves both trees.*

| Attribute | Meaning |
|---|---|
| `MA_ID` | Your number. **0 is `NO_MENU_ID`**: an item without an ID is never reported |
| Label `"S\|Save"` | Shortcut and text. A longer shortcut, `"Ctrl z\|Undo"`, is only displayed |
| `MA_Toggle` | Item with a check mark |
| `MA_MX` | Bit mask of the items to switch off, by position in the panel |
| `MA_Selected`, `MA_Disabled`, `MA_Hidden` | State. All can change at run time |
| `MA_Image` | Picture; disposed with the item unless `MA_FreeImage` is FALSE |
| `MA_PickHook` | Function for the item, called by `MM_HANDLEPICK` |
| `MA_StringHook`, `MA_Catalog`, `MA_MinStringID`, `MA_MaxStringID` | Labels as catalog numbers |
| `MA_CharSet` | Character set of the label |

One place still counts positions: `MA_MX`. Moving an item in a mutual-exclusion group means changing the masks.

`MM_SETSTATE` and `MM_GETSTATE` address items by ID and combine `MS_CHECKED` and `MS_DISABLED`. `MM_SETSTATE` takes two masks, which bits to change and their new values. `MM_FINDID` gives the object for all other changes.

```c fragment
/* Fragment: "Save" is available only while a document is loaded. The 0 is a reserved argument. */
IIntuition->IDoMethod(strip, MM_SETSTATE, 0, M_SAVE,
                      MS_DISABLED,                      /* change this bit ... */
                      loaded ? 0 : MS_DISABLED);        /* ... to this value */
```

### Localized Labels

The simple way is to fetch each label from the catalog and put the string into the tag list: `{ NM_Item, (uint32)GetCatalogStr(...) }`. Shortcut and bar are part of the text, `"O|Open..."` in English and whatever the translator chooses in the catalog, so the shortcut is translated with the label. The tag list can then no longer be a static table; fill it at run time. [A Complete ReAction Application](reaction_application.md#step-1-texts-from-the-catalog) does exactly this, and [Making a Catalog](../11_libraries/making_catalogs.md) shows how the catalog comes about.

The other way keeps the table static. Pass the catalog **number** in place of the string, tell the root with `MA_MinStringID` and `MA_MaxStringID` which values are numbers, and set `MA_StringHook`. The class calls the hook with a `struct MenuStringMessage` that carries the number and the `MA_Catalog` you set; the hook returns the string. Without a hook such a label shows as "????". We did not try this way.[^strings]

In both ways the strings lie inside the catalog: **dispose the menu before `CloseCatalog()`**.

### Menus Before V54: struct NewMenu

The old menus work unchanged. A program from 3.x keeps its `struct NewMenu` array, `CreateMenus()`, `LayoutMenus()` and `SetMenuStrip()` and needs only the interface prefix, `IGadTools->` and `IIntuition->`; all 19 functions of gadtools.library exist ([API coverage](../15_references/os3_api_coverage.md)). With window.class it is shorter still: pass the array with `WINDOW_NewMenu` (V50), and the class creates the menu, lays it out and attaches it at each `WM_OPEN`.[^newmenu]

What changes is the event. `result & WMHI_MENUMASK` is a menu **number**, a position. `ItemAddress()` turns it into the item, the macro `GTMENUITEM_USERDATA()` reads the value you stored in `nm_UserData`, and `NextSelect` in the item leads to the next selection of the chain. This program runs on any AmigaOS 4; it compiles and was not run. Link it with `-lauto`.

```c
#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/intuition.h>
#include <classes/window.h>
#include <gadgets/layout.h>
#include <libraries/gadtools.h>
#include <stdio.h>

enum { M_OPEN = 1, M_GRID, M_QUIT };

/* Must stay valid as long as the window object: static, not on the stack. */
static struct NewMenu menus[] = {
    { NM_TITLE, "Project", NULL, 0, 0, NULL },
    { NM_ITEM,  "Open...", "O",  0, 0, (APTR)M_OPEN },
    { NM_ITEM,  NM_BARLABEL, NULL, 0, 0, NULL },
    { NM_ITEM,  "Quit",    "Q",  0, 0, (APTR)M_QUIT },
    { NM_TITLE, "View",    NULL, 0, 0, NULL },
    { NM_ITEM,  "Grid",    "G",  CHECKIT | MENUTOGGLE, 0, (APTR)M_GRID },
    { NM_END,   NULL,      NULL, 0, 0, NULL }
};

int main(void)
{
    struct ClassLibrary *window_base, *layout_base;
    Class *window_cl = NULL, *layout_cl = NULL;
    Object *win_obj = NULL;
    struct Window *win = NULL;
    BOOL running;

    window_base = IIntuition->OpenClass("window.class", 50, &window_cl);
    layout_base = IIntuition->OpenClass("gadgets/layout.gadget", 50, &layout_cl);
    if (window_base != NULL && layout_base != NULL) {
        Object *root = IIntuition->NewObject(layout_cl, NULL, TAG_DONE);

        if (root != NULL) {
            win_obj = IIntuition->NewObject(window_cl, NULL,
                WA_Title, "Old menus", WA_Activate, TRUE, WA_CloseGadget, TRUE,
                WA_DragBar, TRUE, WA_DepthGadget, TRUE,
                WA_InnerWidth, 240, WA_InnerHeight, 120,
                WA_IDCMP, IDCMP_MENUPICK, WINDOW_Position, WPOS_CENTERSCREEN,
                WINDOW_NewMenu, menus, WINDOW_Layout, root, TAG_DONE);
            if (win_obj == NULL) IIntuition->DisposeObject(root);
        }
    }
    if (win_obj != NULL) win = (struct Window *)IIntuition->IDoMethod(win_obj, WM_OPEN);
    running = win != NULL;
    while (running) {
        uint32 mask = 0, result;
        int16 code;

        IIntuition->GetAttr(WINDOW_SigMask, win_obj, &mask);
        if (IExec->Wait(mask | SIGBREAKF_CTRL_C) & SIGBREAKF_CTRL_C) break;
        while ((result = IIntuition->IDoMethod(win_obj, WM_HANDLEINPUT, &code))
               != WMHI_LASTMSG) {
            if ((result & WMHI_CLASSMASK) == WMHI_CLOSEWINDOW) running = FALSE;
            if ((result & WMHI_CLASSMASK) != WMHI_MENUPICK) continue;

            uint16 number = result & WMHI_MENUMASK;     /* a position, not an ID */

            while (number != MENUNULL) {                /* the chain of selections */
                struct MenuItem *item = IIntuition->ItemAddress(win->MenuStrip, number);

                if (item == NULL) break;
                switch ((uint32)GTMENUITEM_USERDATA(item)) {
                case M_OPEN: printf("open\n"); break;
                case M_GRID: printf("grid is %s\n", item->Flags & CHECKED ? "on" : "off"); break;
                case M_QUIT: running = FALSE; break;
                }
                number = item->NextSelect;
            }
        }
    }
    IIntuition->DisposeObject(win_obj);     /* frees the menu that the class made */
    IIntuition->CloseClass(layout_base);
    IIntuition->CloseClass(window_base);
    return win != NULL ? RETURN_OK : RETURN_FAIL;
}
```

A program that serves both kinds tests once, `LIB_IS_AT_LEAST(IntuitionBase, 54, 6)` from `exec/libraries.h`, and then passes either `WINDOW_MenuStrip` with a menuclass tree or `WINDOW_NewMenu`; the two event handlers must not be mixed, see [the pitfall](#mixing-the-two-kinds-of-menu). Localized `NewMenu` labels are filled into the array at run time, and `WINDOW_CharSet` (V51.11) tells the class their character set.

### Context Menus

A context menu is a tree with exactly one menu. For a gadget, attach it with `GA_ContextMenu` (V54). For a window, set `WA_ContextMenuHook`. A **hook** is a structure with a pointer to a function of yours that the system calls back with three arguments: the hook, an object and a message. [utility.library](../11_libraries/utility_library.md#hooks) describes it. This hook is called when the menu is about to open. It sets `Menu`, or NULL for the normal strip, and optionally `Context`, a value that comes back with the event.

A menu event tells its origin in a tag list: `IMTAG_MenuType` and `IMTAG_MenuContext`. window.class copies them to `WINDOW_MenuType`, `WINDOW_MenuContext` and `WINDOW_MenuAddress`.[^context]

A user who presses the right button over the window no longer sees the normal menu if the hook always returns one. Return NULL where nothing specific exists.

---

## Requesters

The call that opens a requester returns only when the user has answered, so your program does nothing else meanwhile. Use it for decisions; for mere information there is a quieter way.

### Which Requester to Use

| Need | Use |
|---|---|
| A message in a program without classes | `IIntuition->EasyRequest()` |
| Message, question, password, number | requester.class |
| File, drawer, volume | asl.library, or getfile.gadget inside a form |
| Font, display mode | asl.library, or getfont.gadget, getscreenmode.gadget |
| Information without a decision | [Notification](application_library.md#notifications), not a requester |
| A DOS error with Retry | `IDOS->ErrorReport()` |

### requester.class

Create an object with `REQ_Type`, then send `RM_OPENREQ`. The call returns when the user has answered.[^requester]

| Type | Result |
|---|---|
| `REQTYPE_INFO` | Button number: 1, 2, 3, ... and **0 for the last one** |
| `REQTYPE_STRING`, `REQTYPE_INTEGER` | TRUE or FALSE. The text is in `REQS_Buffer`, the number in `REQI_Number` |
| all | -1 after `REQ_TimeOutSecs`, or after an event from the mask given with `REQ_IDCMP_Ptr`, of which currently only `IDCMP_DISKINSERTED` is supported; 0 also when it could not open |

With a single button, OK is the last one: the result is 0, the same value as for "could not be opened". Do not take it for a refusal.

Useful attributes since V50 are `REQ_Image` (`REQIMAGE_INFO`, `REQIMAGE_WARNING`, `REQIMAGE_ERROR`, `REQIMAGE_QUESTION`, `REQIMAGE_INSERTDISK` or an own image) and `REQS_Invisible` for password input. `REQ_Inactive` (V51.8) opens the requester without taking the activation. Use it for one that the user does not expect; otherwise the next key press answers it.

The body text understands escape sequences for bold, italic and centering. The digit codes for pens must not be written as `"\33"` followed by a digit, because C reads up to three octal digits.

### asl.library

The functions are those of 3.x, all from V36: `AllocAslRequest()`, `AslRequest()`, `FreeAslRequest()`. The three functions for file requesters only, `AllocFileRequest()`, `RequestFile()` and `FreeFileRequest()`, have the prefix `OBSOLETE_` now ([API coverage](../15_references/os3_api_coverage.md)). Read `fr_Drawer` and `fr_File`, join them with `IDOS->AddPart()`, and do not write to them.

A requester that slips behind its window makes a program look dead. Two tags prevent this. `ASLFR_SleepWindow` blocks the parent window while the requester is open, and `ASLFR_StayOnTop` (V53.34) keeps the requester in front. With the first alone, the user can push the requester behind the blocked parent and sees a program that does not react.[^asl]

---

## Example

A window with a menu, a sub-menu with exclusive items, a context menu and a requester. Links with `-lauto`.

```c
#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/intuition.h>
#include <classes/requester.h>
#include <classes/window.h>
#include <gadgets/layout.h>
#include <gadgets/space.h>
#include <intuition/menuclass.h>
#include <stdio.h>

enum { M_OPEN = 1, M_GRID, M_SMALL, M_LARGE, M_ABOUT, M_QUIT, C_CLEAR, C_FILL };

static struct ClassLibrary *libs[4];
static Class *window_cl, *layout_cl, *space_cl, *requester_cl;

static BOOL open_classes(void)
{
    libs[0] = IIntuition->OpenClass("window.class", 53, &window_cl);
    libs[1] = IIntuition->OpenClass("gadgets/layout.gadget", 53, &layout_cl);
    libs[2] = IIntuition->OpenClass("gadgets/space.gadget", 53, &space_cl);
    libs[3] = IIntuition->OpenClass("requester.class", 53, &requester_cl);
    return libs[0] != NULL && libs[1] != NULL && libs[2] != NULL && libs[3] != NULL;
}

static Object *build_menu(void)
{
    struct TagItem tags[] = {
        { NM_Menu, (uint32)"Project" },
        { NM_Item, (uint32)"O|Open..." },   { MA_ID, M_OPEN },
        { NM_Item, (uint32)ML_SEPARATOR },
        { NM_Item, (uint32)"B|About..." },  { MA_ID, M_ABOUT },
        { NM_Item, (uint32)"Q|Quit" },      { MA_ID, M_QUIT },
        { NM_Menu, (uint32)"View" },
        { NM_Item, (uint32)"G|Grid" },      { MA_ID, M_GRID }, { MA_Toggle, TRUE },
        { NM_Item, (uint32)"Size" },
        { NM_SubItems, SI_BEGIN },
        { NM_Item, (uint32)"Small" },       { MA_ID, M_SMALL }, { MA_MX, ~1UL },
                                            { MA_Selected, TRUE },
        { NM_Item, (uint32)"Large" },       { MA_ID, M_LARGE }, { MA_MX, ~2UL },
        { NM_SubItems, SI_END },
        { TAG_DONE, 0 }
    };
    Object *strip = IIntuition->NewObject(NULL, "menuclass", MA_Type, T_ROOT, TAG_DONE);

    if (strip != NULL && !IIntuition->IDoMethod(strip, MM_NEWMENU, 0, tags)) {
        IIntuition->DisposeObject(strip);
        strip = NULL;
    }
    return strip;
}

static Object *build_context_menu(void)
{
    struct TagItem tags[] = {
        { NM_Menu, (uint32)"Canvas" },      /* a context menu has exactly one menu */
        { NM_Item, (uint32)"Clear" }, { MA_ID, C_CLEAR },
        { NM_Item, (uint32)"Fill" },  { MA_ID, C_FILL },
        { TAG_DONE, 0 }
    };
    Object *strip = IIntuition->NewObject(NULL, "menuclass", MA_Type, T_ROOT, TAG_DONE);

    if (strip != NULL && !IIntuition->IDoMethod(strip, MM_NEWMENU, 0, tags)) {
        IIntuition->DisposeObject(strip);
        strip = NULL;
    }
    return strip;
}

/* Called by Intuition before menus open. It must be short and must not wait. */
static uint32 context_hook(struct Hook *hook, struct Window *win,
                           struct ContextMenuMsg *msg)
{
    (void)win;                              /* not needed here */
    if (msg->State == CM_QUERY) {
        msg->Menu = hook->h_Data;           /* NULL would show the normal menu */
        msg->Context = NULL;
    }
    return 0;
}

static void about(Object *win_obj, struct Window *win)
{
    Object *req = IIntuition->NewObject(requester_cl, NULL,
        REQ_Type, REQTYPE_INFO, REQ_Image, REQIMAGE_INFO,
        REQ_TitleText, "About", REQ_BodyText, "Menu example",
        REQ_GadgetText, "_OK", REQ_TimeOutSecs, 30, TAG_DONE);

    if (req == NULL) return;
    IIntuition->SetAttrs(win_obj, WA_BusyPointer, TRUE, TAG_DONE);
    /* One button: OK is "the last one" and gives 0, as does a requester that
       could not open; -1 is the timeout. Do not test this result for success. */
    printf("requester: %ld\n",
        (int32)IIntuition->IDoMethod(req, RM_OPENREQ, NULL, win, NULL));
    IIntuition->SetAttrs(win_obj, WA_BusyPointer, FALSE, TAG_DONE);
    IIntuition->DisposeObject(req);
}

/* FALSE means quit. */
static BOOL menu_event(Object *win_obj, struct Window *win)
{
    Object *strip = NULL;
    uint32 id = NO_MENU_ID;
    BOOL running = TRUE;

    IIntuition->GetAttr(WINDOW_MenuAddress, win_obj, (uint32 *)&strip);
    if (strip == NULL) return TRUE;
    while ((id = IIntuition->IDoMethod(strip, MM_NEXTSELECT, 0, id)) != NO_MENU_ID) {
        printf("menu ID %lu\n", id);
        switch (id) {
        case M_GRID:
            printf("grid is %s\n", IIntuition->IDoMethod(strip, MM_GETSTATE, 0, id)
                                       & MS_CHECKED ? "on" : "off");
            break;
        case M_ABOUT: about(win_obj, win); break;
        case M_QUIT:  running = FALSE;     break;
        }
    }
    return running;
}

int main(void)
{
    struct Hook hook = { .h_Entry = (HOOKFUNC)context_hook };   /* h_Data is set below */
    Object *menu = NULL, *context = NULL, *root, *win_obj = NULL;
    int rc = RETURN_FAIL;

    if (open_classes() && (menu = build_menu()) != NULL
        && (context = build_context_menu()) != NULL) {
        hook.h_Data = context;
        root = IIntuition->NewObject(layout_cl, NULL,
            LAYOUT_DeferLayout, TRUE,
            LAYOUT_AddChild, IIntuition->NewObject(space_cl, NULL,
                SPACE_MinWidth, 240, SPACE_MinHeight, 120, TAG_DONE),
            TAG_DONE);
        if (root != NULL) {
            win_obj = IIntuition->NewObject(window_cl, NULL,
                WA_Title, "Menus", WA_Activate, TRUE, WA_CloseGadget, TRUE,
                WA_DragBar, TRUE, WA_DepthGadget, TRUE, WA_SizeGadget, TRUE,
                WA_IDCMP, IDCMP_MENUPICK, WINDOW_Position, WPOS_CENTERSCREEN,
                WA_ContextMenuHook, &hook, WINDOW_MenuStrip, menu,
                WINDOW_Layout, root, TAG_DONE);
            if (win_obj == NULL) IIntuition->DisposeObject(root);
        }
    }
    if (win_obj != NULL) {
        struct Window *win = (struct Window *)IIntuition->IDoMethod(win_obj, WM_OPEN);
        BOOL running = win != NULL;

        if (running) rc = RETURN_OK;
        while (running) {
            uint32 mask = 0, result;
            int16 code;

            IIntuition->GetAttr(WINDOW_SigMask, win_obj, &mask);
            if (IExec->Wait(mask | SIGBREAKF_CTRL_C) & SIGBREAKF_CTRL_C) break;
            while ((result = IIntuition->IDoMethod(win_obj, WM_HANDLEINPUT, &code))
                   != WMHI_LASTMSG) {
                switch (result & WMHI_CLASSMASK) {
                case WMHI_CLOSEWINDOW: running = FALSE; break;
                case WMHI_MENUPICK:
                    if (!menu_event(win_obj, win)) running = FALSE;
                    break;
                }
            }
        }
        IIntuition->DisposeObject(win_obj);     /* the window goes first */
    }
    IIntuition->DisposeObject(context);         /* menus are not owned by it */
    IIntuition->DisposeObject(menu);
    for (int i = 3; i >= 0; i--) IIntuition->CloseClass(libs[i]);
    return rc;
}
```

Start it from a Shell, where its output appears. Press Right Amiga + G twice, + O, choose Fill in the context menu, press Right Amiga + B with Return in the requester, then Right Amiga + Q:[^example]

```text
menu ID 2
grid is on
menu ID 2
grid is off
menu ID 1
menu ID 8
menu ID 5
requester: 0
menu ID 6
```

The same handler processes both menus, because the IDs differ and `WINDOW_MenuAddress` names the tree. `requester: 0` is the click on OK, not an error.

---

## Icons

### Structure and Image Formats

The interface of 3.5 is complete: `GetIconTagList()`, `DrawIconState()`, `LayoutIcon()`, `IconControl()`, `PutIconTagList()`. `struct DiskObject` holds type, position, default tool and tool types as before. Tool types are read with `FindToolType()` and `MatchToolValue()`. The image is no longer in the structure in a form that you may interpret: ask `IconControl()`.

| Image format | `ICONCTRLA_GetImageDataFormat` | Origin |
|---|---|---|
| Planar | `IDFMT_BITMAPPED` | 1.x |
| Palette | `IDFMT_PALETTEMAPPED` | V44, also NewIcons |
| True color with alpha | `IDFMT_DIRECTMAPPED` | V51 |

True-color icons are still native `.info` files. A normal `DiskObject` comes first, then an IFF `FORM ICON`; the 32-bit images are in `ARGB` chunks, which hold a 10-byte prefix and then what looks like a zlib stream. Most icons of a current system are of this kind: of 1,729 files on one system disk, 1,510 have `ARGB` chunks, 64 only palette images, 12 are NewIcons and 143 are planar.[^formats]

### Making and Editing Icons

The user changes the tool types and the default tool of an icon in its **Information** window, which the item "Information" of the Workbench menu "Icons" opens for the selected icon; the window also shows the stack size. The image is drawn with an icon editor: the system disk carries `IconEdit`, which by its manual loads a picture through datatypes and saves it as an icon of the chosen type. A program can do both without an editor, because icon.library accepts tool types as an array of strings and an image as a block of ARGB pixels.

[Workbench Start](workbench_startup.md#step-6-make-the-icons) has the details: what is known about `IconEdit` on the examined discs, a program that turns a picture file into an icon, the icon of a drawer, and icons for your documents. How a program reads its tool types is described [there](workbench_startup.md#step-3-read-the-tool-types) too.[^editing]

### PNG Icons and Icon Modules

Some other Amiga systems and icon collections use PNG files with the extension `.info`. icon.library does not load them: `GetIconTagList()` returns NULL with error 212, `ERROR_OBJECT_WRONG_TYPE`, for one PNG image as well as for two in a row, the form called "dual PNG".[^png]

Other formats need an **icon module**, a library in `LIBS:IconModules` that icon.library opens at system start (V51.15). The system we examined has none, and we did not look for a PNG module from a third party. So ship native icons with your program.

`ICONGETA_FileFormat` returns the format name; for native files it is `"Amiga"`.

### Size

Icons can have any size, and the user can choose a display size. With `ICONGETA_Width`, `ICONGETA_Height` and `ICONGETA_ForceScaling`, the library scales while loading; ~0 for one side keeps the proportions. A 64 × 64 icon requested with width 24 comes back as 24 × 24.

Scaling at load time **replaces** the original image. If you change a tool type and save this icon, the small version goes to disk. For display only, scale in `DrawIconState()` with `ICONDRAWA_Width` and `ICONDRAWA_Height`.[^scale]

### Default Icons

If you set `ICONGETA_FailIfUnavailable` to FALSE, you get a default icon for a file without its own. `ICONGETA_IsDefaultIcon` tells the difference. Do not save such an icon back by accident. If the file itself does not exist, the result is still NULL, with error 205.

With the two sections before, a call of `GetIconTagList()` can end in six ways:[^outcomes]

```mermaid
flowchart TD
    G["GetIconTagList(name, tags)"] --> I{"name.info exists?"}
    I -->|"yes"| P{"Format of the file"}
    P -->|"PNG"| E212["NULL, IoErr() 212"]
    P -->|"native"| S{"ICONGETA_Width or ICONGETA_Height<br/>with ICONGETA_ForceScaling?"}
    S -->|"no"| OK["icon with its original image:<br/>may be changed and saved"]
    S -->|"yes"| SC["icon with the scaled image only:<br/>do not save"]
    I -->|"no"| F{"ICONGETA_FailIfUnavailable"}
    F -->|"TRUE, the default"| NUL["NULL"]
    F -->|"FALSE"| X{"File or drawer<br/>name exists?"}
    X -->|"no"| E205["NULL, IoErr() 205"]
    X -->|"yes"| DEF["default icon, ICONGETA_IsDefaultIcon<br/>reports TRUE: do not save"]
```

---

## Best Practices

1. Give every menu item an ID other than 0, and never compute with positions.
2. Walk the whole chain of selections for each `WMHI_MENUPICK`.
3. Let the context menu hook choose a prepared menu, and return NULL where you have none.
4. Dispose the window object before its menus.
5. Open a requester that the user does not expect with `REQ_Inactive`.
6. Use a notification instead of a requester if there is nothing to decide.
7. Combine `ASLFR_SleepWindow` with `ASLFR_StayOnTop`.
8. Ship native `.info` icons, not PNG files.
9. Scale icons when you draw them; save only an icon that was loaded unscaled.

---

## Pitfalls

### Handling Only the First Selection

```c fragment
/* Fragment: wrong. Reads one ID and loses the rest of the chain. */
case WMHI_MENUPICK:
    handle(IIntuition->IDoMethod(strip, MM_NEXTSELECT, 0, NO_MENU_ID));
    break;
```

```c fragment
/* Fragment: right. */
uint32 id = NO_MENU_ID;

while ((id = IIntuition->IDoMethod(strip, MM_NEXTSELECT, 0, id)) != NO_MENU_ID)
    handle(id);
```

The complete example has this loop in `menu_event()`. It must also survive that an action disposes or replaces the menu: leave the loop then.

### Mixing the Two Kinds of Menu

`ItemAddress()`, `ITEMNUM()` and `result & WMHI_MENUMASK` belong to `struct Menu`. With a menuclass tree they mean nothing. A program that must also run before V54 needs the old menus: test the version of intuition.library, and create menuclass objects only from 54.6, the version the SDK example asks for. [Menus Before V54](#menus-before-v54-struct-newmenu) shows the old kind and the test.

### Disposing the Menu First

```c fragment
/* Fragment: wrong. The open window still uses the menu. */
IIntuition->DisposeObject(menu);
IIntuition->DisposeObject(win_obj);
```

window.class does not own the menu objects. While the window is open, Intuition uses them. Dispose the window object first, as in the example. The same holds for the hook and the context menu.

### Work in the Context Menu Hook

Intuition calls the hook while it is opening the menus, and input processing very probably waits for the result. Choose a prepared menu there. Do not build trees, load images or call DOS.[^hook]

### Planar Icons and IconControl()

For a planar icon, `ICONCTRLA_GetWidth` fails, and `IconControl()` stops at this first tag: it reports 0 processed tags, and all following variables keep their old values.[^planar] Initialize them, compare the returned count with the number of tags, and use `do_Gadget.Width` as the fallback:

```c fragment
/* Fragment: right. One tag is requested, so one must have been processed. */
uint32 width = 0;

if (IIcon->IconControl(icon, ICONCTRLA_GetWidth, &width, TAG_DONE) != 1)
    width = icon->do_Gadget.Width;
```

### A Requester Nobody Sees

A DOS call on a missing volume opens a requester on the default public screen. In a program with its own screen this looks like a freeze. Set the window with `IDOS->SetProcWindow()`, or -1 to suppress it:

```c fragment
/* Fragment: requesters of DOS open on the screen of "win" now. */
APTR old = IDOS->SetProcWindow(win);
/* ... DOS calls ... */
IDOS->SetProcWindow(old);           /* before the window closes */
```

### What a 3.x Programmer Will Get Wrong

- Calling `LayoutMenus()` or `ResetMenuStrip()` for menuclass trees: not needed.
- Expecting 4-color icons to be the normal case, or reading `GadgetRender` as `struct Image`. With `ICONGETA_UseFriendBitMap` it is a BOOPSI object.

---

## Compared With Other Systems

| Subject | AmigaOS 4 | AmigaOS 3.x | Windows | GTK and Qt |
|---|---|---|---|---|
| Item is identified by | ID that the program chooses | position | command ID | action object |
| Several items in one go | yes, a chain of selections | yes | no, one `WM_COMMAND` for each choice | no, one action for each choice |
| Position of the menus | top of the screen, right mouse button | the same | in the window | in the window; Qt on macOS uses the system-wide menu bar |
| Context menu | menuclass tree from a hook or `GA_ContextMenu` | none in the system | `TrackPopupMenu()` | `GtkPopoverMenu`, `QMenu` |
| Message requester | `requester.class` | the same class, `EasyRequest()` | `MessageBox()`, `TaskDialog()` | `GtkAlertDialog`, `QMessageBox` |
| Icon of a file | `.info` file next to it | the same | inside the program, or by file type | icon theme, by file type |

The closest relative of a menuclass item is a Windows menu command with its ID. There each choice arrives as a message of its own, so the chain of selections is what programmers from other systems forget.[^others]

---

## References

- SDK 54.25: `intuition/menuclass.h`, `intuition/intuition.h`, `classes/requester.h`, `classes/window.h`, `libraries/asl.h`, `libraries/gadtools.h`, `workbench/icon.h`
- SDK autodocs: `menu_cl.doc`, `window_cl.doc`, `gadtools.doc`, `requester_cl.doc`, `asl.doc`, `icon.doc`, `iconmodule.doc`, `intuition.doc` (`WA_ContextMenuHook`)
- SDK examples: `GUI/MenuClass/MenuClass.c`, `GUI/ContextMenus/`

## See Also

- [ReAction Basics](reaction_basics.md)
- [ReAction Class Catalog](reaction_class_catalog.md)
- [Intuition in AmigaOS 4](intuition_os4.md)
- [application.library](application_library.md)
- [Workbench Start](workbench_startup.md)
- [A Complete ReAction Application](reaction_application.md)
- [Locale and Character Sets](../11_libraries/locale_and_charsets.md)
- [Processes](../05_dos/processes.md)

[^limits]: The limits follow from `MENUNUM()`, `ITEMNUM()` and `SUBNUM()` in `intuition/intuition.h`. The table is from `menu_cl.doc`, `requester_cl.doc`, `asl.doc` and `icon.doc`, compared with the files of the same names in the [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2).
[^menu]: `intuition/menuclass.h` and `menu_cl.doc`, also for the attributes below. The error with `SI_END` was tested.
[^context]: `intuition/intuition.h` and `classes/window.h`.
[^requester]: Results, attributes and escape sequences: `requester_cl.doc`.
[^asl]: Documented in `asl.doc`.
[^example]: Run on the emulated X5000 with injected keys and mouse events.
[^formats]: Formats from `workbench/icon.h`. The chunk was read in `Prefs.info` of the system, where the bytes 78 9C stand at offset 10 of the chunk data. The files were counted on the system disk of the emulated X5000.
[^png]: Tried with icon.library 53.16 and 54.6. Icon modules are described in `iconmodule.doc`.
[^scale]: Documented in `icon.doc/GetIconTagList`, as is `ICONGETA_UseFriendBitMap`; the scaled size and the error 205 were tested.
[^hook]: That input processing waits is our conclusion from the place of the call.
[^planar]: Tested with icon.library 53.16.
[^others]: AmigaOS 3.x: [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2), `intuition.doc`, `requester_cl.doc`, `icon.doc`; it marks the pop-up menu tags of window.class as "OS4ONLY". Windows: Microsoft, [menus](https://learn.microsoft.com/en-us/windows/win32/menurc/about-menus), [`WM_COMMAND`](https://learn.microsoft.com/en-us/windows/win32/menurc/wm-command), [`TrackPopupMenu()`](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-trackpopupmenu), [`MessageBox()`](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-messagebox), [`TaskDialog()`](https://learn.microsoft.com/en-us/windows/win32/api/commctrl/nf-commctrl-taskdialog), [icon of a file type](https://learn.microsoft.com/en-us/windows/win32/shell/how-to-assign-a-custom-icon-to-a-file-type). GTK: [actions](https://docs.gtk.org/gtk4/actions.html), [`GtkPopoverMenu`](https://docs.gtk.org/gtk4/class.PopoverMenu.html), [`GtkPopoverMenuBar`](https://docs.gtk.org/gtk4/class.PopoverMenuBar.html), [`GtkAlertDialog`](https://docs.gtk.org/gtk4/class.AlertDialog.html), [icon of a content type](https://docs.gtk.org/gio/func.content_type_get_icon.html). Qt: [`QAction`](https://doc.qt.io/qt-6/qaction.html), [`QMenu`](https://doc.qt.io/qt-6/qmenu.html), [`QMenuBar`](https://doc.qt.io/qt-6/qmenubar.html), [`QMessageBox`](https://doc.qt.io/qt-6/qmessagebox.html), [`QFileIconProvider`](https://doc.qt.io/qt-6/qfileiconprovider.html).
[^outcomes]: The default of `ICONGETA_FailIfUnavailable` is in `icon.doc/GetIconTagList`, as is the rule that a requested size is ignored for such an icon without `ICONGETA_ForceScaling`; the other branches are the results described in the sections on PNG icons, size and default icons.
[^v54]: `Examples/GUI/MenuClass/MenuClass.c` in the SDK opens intuition.library 54.6. Versions per release: [OS Versions](../00_overview/os_versions.md), where the Final Edition discs have intuition 54.10; the last release before it is 4.1 Update 6.
[^strings]: `menu_cl.doc`, attributes `MA_Label`, `MA_StringHook`, `MA_Catalog`, `MA_MinStringID` and `MA_MaxStringID`; `struct MenuStringMessage` in `intuition/menuclass.h`.
[^newmenu]: `window_cl.doc`: `WINDOW_NewMenu` ("the NewMenu array must be persistent because it will be referenced every time the window opens"), `WINDOW_CharSet`, and the masks of the result of `WM_HANDLEINPUT`; `classes/window.h` marks `WINDOW_NewMenu` V50. `struct NewMenu` and `GTMENUITEM_USERDATA()`: `libraries/gadtools.h`. The count of functions: [API coverage](../15_references/os3_api_coverage.md).
[^editing]: `IconEdit`: wiki, [AmigaOS Manual: Utilities](https://wiki.amigaos.net/wiki/AmigaOS_Manual:_Utilities). The Information window: wiki, [AmigaOS Manual: Workbench Using](https://wiki.amigaos.net/wiki/AmigaOS_Manual:_Workbench_Using). Image data: `icon.doc/IconControlA`.
