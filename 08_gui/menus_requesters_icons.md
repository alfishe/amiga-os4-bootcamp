[← Home](../README.md) · [User Interface](README.md)

# Menus, Requesters and Icons — menuclass, requester.class, asl, icon.library

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE; menu objects from V54. Measured on intuition.library 54.26, requester.class 53.18, icon.library 53.16

## Overview

In a 3.x program, moving the menu item "Save" one line down silently breaks the event handler. Intuition reports a menu *number* that is computed from the position: menu 0, item 3, sub-item 31. Every inserted line changes the numbers of the lines below it.

menuclass (V54) replaces positions by **IDs that the program chooses**. It also removes the other limits of `struct Menu`: 31 menus, 63 items, one level of sub-items, no way to hide an entry `[SDK intuition/intuition.h: MENUNUM(), ITEMNUM(), SUBNUM()]`. The old structures still work, and most existing programs use them.

The same pattern repeats for the two other subjects of this page. The old way stays, the new way is an object:

| Subject | Full equivalent of 3.x | New in AmigaOS 4 |
|---|---|---|
| Menus | `struct Menu`, GadTools `CreateMenus()`, `SetMenuStrip()` | `menuclass`, context menus for windows and gadgets (V54) |
| Requesters | `EasyRequest()`, `AutoRequest()` | More `REQ_` attributes in requester.class: images, timeout, inactive opening |
| File, font, mode selection | asl.library with tags | `StayOnTop` tags (V53.34), charset and outline options for fonts (V50) |
| Icons | `struct DiskObject`, tool types, `GetIconTagList()` | True-color images with alpha (V51), scaling (V51), icon modules |

`[AutoDoc menu_cl.doc, requester_cl.doc, asl.doc, icon.doc]`

---

## Menus

### Mechanism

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

1. A menu is a tree of objects of one class. `MA_Type` is `T_ROOT`, `T_MENU` or `T_ITEM`. Depth and number of items are not limited.
2. The root goes to the window: `WINDOW_MenuStrip` with window.class, `WA_MenuStrip` with Intuition.
3. The user can pick several items before the menu closes. One event therefore stands for a **chain** of selections. `MM_NEXTSELECT` walks through it.
4. Changing an attribute works while the menu is attached. For nearly all operations the class synchronizes with Intuition and computes the layout again; `ClearMenuStrip()` before each change is no longer needed `[AutoDoc menu_cl.doc]`.

### Building the tree

`MM_NEWMENU` builds a tree from one tag list. `NM_Menu` and `NM_Item` start an entry, and the `MA_` tags after it belong to that entry. `NM_SubItems` with `SI_BEGIN` and `SI_END` encloses a deeper level. The result is 0 after an error in the structure, for example an `SI_END` too many `[Live]`.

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

`[SDK intuition/menuclass.h]` `[AutoDoc menu_cl.doc]`

`MA_MX` still uses positions. Moving an item in a mutual-exclusion group means changing the masks.

`MM_SETSTATE` and `MM_GETSTATE` address items by ID and combine `MS_CHECKED` and `MS_DISABLED`. `MM_FINDID` gives the object for all other changes.

### Context menus

A context menu is a tree with exactly one menu. There are two ways to attach it:

- `WA_ContextMenuHook` for a window. The hook is called when the menu is about to open. It sets `Menu`, or NULL for the normal strip, and optionally `Context`, a value that comes back with the event.
- `GA_ContextMenu` for a gadget (V54).

A menu event tells its origin in a tag list: `IMTAG_MenuType` and `IMTAG_MenuContext`. window.class copies them to `WINDOW_MenuType`, `WINDOW_MenuContext` and `WINDOW_MenuAddress` `[SDK intuition/intuition.h, classes/window.h]`.

A user who presses the right button over the window no longer sees the normal menu if the hook always returns one. Return NULL where nothing specific exists.

---

## Requesters

### Which one

| Need | Use |
|---|---|
| A message in a program without classes | `IIntuition->EasyRequest()` |
| Message, question, password, number | requester.class |
| File, drawer, volume | asl.library, or getfile.gadget inside a form |
| Font, display mode | asl.library, or getfont.gadget, getscreenmode.gadget |
| Information without a decision | [Notification](application_library.md#notifications), not a requester |
| A DOS error with Retry | `IDOS->ErrorReport()` |

### requester.class

Create an object with `REQ_Type`, then send `RM_OPENREQ`. The call returns when the user has answered.

| Type | Result |
|---|---|
| `REQTYPE_INFO` | Button number: 1, 2, 3, ... and **0 for the last one** |
| `REQTYPE_STRING`, `REQTYPE_INTEGER` | TRUE or FALSE. The text is in `REQS_Buffer`, the number in `REQI_Number` |
| all | -1 after `REQ_TimeOutSecs`, or after an event from the mask given with `REQ_IDCMP_Ptr`, of which currently only `IDCMP_DISKINSERTED` is supported; 0 also when it could not open |

`[AutoDoc requester_cl.doc]`

With a single button, OK is the last one: the result is 0, the same value as for "could not be opened". Do not take it for a refusal. Useful attributes since V50:

- `REQ_Image`: `REQIMAGE_INFO`, `REQIMAGE_WARNING`, `REQIMAGE_ERROR`, `REQIMAGE_QUESTION`, `REQIMAGE_INSERTDISK` or an own image.
- `REQ_Inactive` (V51.8): does not take the activation. Use it for a requester that the user does not expect; otherwise the next key press answers it.
- `REQS_Invisible`: password input.

The body text understands escape sequences for bold, italic and centering. The digit codes for pens must not be written as `"\33"` followed by a digit, because C reads up to three octal digits `[AutoDoc requester_cl.doc]`.

### asl.library

The functions are those of 3.x, all from V36: `AllocAslRequest()`, `AslRequest()`, `FreeAslRequest()`. The three functions for file requesters only, `AllocFileRequest()`, `RequestFile()` and `FreeFileRequest()`, have the prefix `OBSOLETE_` now ([API coverage](../15_references/os3_api_coverage.md)). Read `fr_Drawer` and `fr_File`, join them with `IDOS->AddPart()`, and do not write to them.

Two tags prevent the usual complaints:

- `ASLFR_SleepWindow` blocks the parent window while the requester is open.
- `ASLFR_StayOnTop` (V53.34) keeps the requester in front. Without it, the user can push it behind the blocked parent and sees a program that does not react `[AutoDoc asl.doc]`.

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
static uint32 context_hook(struct Hook *hook, struct Window *win UNUSED,
                           struct ContextMenuMsg *msg)
{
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
    struct Hook hook = { { NULL }, (HOOKFUNC)context_hook, NULL, NULL };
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

It was run with injected keys and mouse events: Right Amiga + G twice, + O, the entry Fill of the context menu, Right Amiga + B with Return in the requester, Right Amiga + Q `[Live]`.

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

The same handler processes both menus, because the IDs differ and `WINDOW_MenuAddress` names the tree.

---

## Icons

### The model

The interface of 3.5 is complete: `GetIconTagList()`, `DrawIconState()`, `LayoutIcon()`, `IconControl()`, `PutIconTagList()`. `struct DiskObject` holds type, position, default tool and tool types as before. Tool types are read with `FindToolType()` and `MatchToolValue()`. The image is no longer in the structure in a form that you may interpret: ask `IconControl()`.

| Image format | `ICONCTRLA_GetImageDataFormat` | Origin |
|---|---|---|
| Planar | `IDFMT_BITMAPPED` | 1.x |
| Palette | `IDFMT_PALETTEMAPPED` | V44, also NewIcons |
| True color with alpha | `IDFMT_DIRECTMAPPED` | V51 |

`[SDK workbench/icon.h]`

True-color icons are still native `.info` files. A normal `DiskObject` comes first, then an IFF `FORM ICON`; the 32-bit images are in `ARGB` chunks, which hold a 10-byte prefix and then what looks like a zlib stream `[RE: Prefs.info of the system, bytes 78 9C at offset 10 of the chunk data]`. Of 1,729 icon files on the examined system disk, 1,510 have `ARGB` chunks, 64 only palette images, 12 are NewIcons and 143 are planar. All are native files `[Live: file scan]`.

### PNG icons

Some other Amiga systems and icon collections use PNG files with the extension `.info`. icon.library 53.16 and 54.6 did not load a PNG file: `GetIconTagList()` returned NULL with error 212, `ERROR_OBJECT_WRONG_TYPE`. The result was the same for one PNG image and for two in a row, the form called "dual PNG" `[Live]`.

Other formats need an **icon module**, a library in `LIBS:IconModules` that icon.library opens at system start (V51.15) `[AutoDoc iconmodule.doc]`. The examined system has none `[Live]`. Whether a PNG module is available from a third party was not researched here. So ship native icons with your program.

`ICONGETA_FileFormat` returns the format name; for native files it is `"Amiga"` `[Live]`.

### Size

Icons can have any size, and the user can choose a display size. With `ICONGETA_Width`, `ICONGETA_Height` and `ICONGETA_ForceScaling`, the library scales while loading; ~0 for one side keeps the proportions. A 64 × 64 icon requested with width 24 came back as 24 × 24 `[Live]`.

Scaling at load time **replaces** the original image. If you change a tool type and save this icon, the small version goes to disk. For display only, scale in `DrawIconState()` with `ICONDRAWA_Width` and `ICONDRAWA_Height` `[AutoDoc icon.doc/GetIconTagList]`.

### Default icons

With `ICONGETA_FailIfUnavailable` FALSE you get a default icon for a file without its own. `ICONGETA_IsDefaultIcon` tells the difference. Do not save such an icon back by accident. If the file itself does not exist, the result is still NULL, with error 205 `[Live]`.

---

## Pitfalls

### Handling only the first selection

```c fragment
/* Fragment: wrong. Reads one ID and loses the rest of the chain. */
case WMHI_MENUPICK:
    handle(IIntuition->IDoMethod(strip, MM_NEXTSELECT, 0, NO_MENU_ID));
    break;
```

The loop in `menu_event()` is right. It must also survive that an action disposes or replaces the menu: leave the loop then.

### Mixing the two kinds of menu

`ItemAddress()`, `ITEMNUM()` and `result & WMHI_MENUMASK` belong to `struct Menu`. With a menuclass tree they mean nothing. A program that must also run before V54 needs the old menus: test the version of intuition.library, and create menuclass objects only from V54. The SDK example asks for 54.6.

### Disposing the menu first

window.class does not own the menu objects. While the window is open, Intuition uses them. Dispose the window object first, as in the example. The same holds for the hook and the context menu.

### Work in the context menu hook

Intuition calls the hook while it is opening the menus. Choose a prepared menu there. Do not build trees, load images or call DOS `[Inferred: input processing waits for the result]`.

### Planar icons and IconControl()

For a planar icon, `ICONCTRLA_GetWidth` failed, and `IconControl()` stopped at this first tag: it reported 0 processed tags, and all following variables kept their old values `[Live]`. Initialize them, compare the returned count with the number of tags, and use `do_Gadget.Width` as the fallback.

### A requester nobody sees

A DOS call on a missing volume opens a requester on the default public screen. In a program with its own screen this looks like a freeze. Set the window with `IDOS->SetProcWindow()`, or -1 to suppress it.

### What a 3.x programmer will get wrong

- Calling `LayoutMenus()` or `ResetMenuStrip()` for menuclass trees: not needed.
- Expecting 4-color icons to be the normal case, or reading `GadgetRender` as `struct Image`. With `ICONGETA_UseFriendBitMap` it is a BOOPSI object `[AutoDoc icon.doc/GetIconTagList]`.

---

## References

- SDK 54.25: `intuition/menuclass.h`, `intuition/intuition.h`, `classes/requester.h`, `classes/window.h`, `libraries/asl.h`, `workbench/icon.h`
- SDK autodocs: `menu_cl.doc`, `requester_cl.doc`, `asl.doc`, `icon.doc`, `iconmodule.doc`, `intuition.doc` (`WA_ContextMenuHook`)
- SDK examples: `GUI/MenuClass/MenuClass.c`, `GUI/ContextMenus/`

## See Also

- [ReAction Basics](reaction_basics.md)
- [ReAction Class Catalog](reaction_class_catalog.md)
- [Intuition in AmigaOS 4](intuition_os4.md)
- [application.library](application_library.md)
- [Processes](../05_dos/processes.md)
