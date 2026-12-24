[← Home](../README.md) · [User Interface](README.md)

# ReAction Class Catalog — Gadgets, Images, Classes, Versions

<!-- type: reference -->

> **Applies to**: SDK 54.25, compared with the class files of an AmigaOS 4.1 FE system for the X5000

## Overview

This catalog lists the classes from which programs for AmigaOS 4 build their user interface: 39 classes on disk in `SYS:Classes/` and 18 inside `intuition.library`, each with its purpose, main attributes and version. A class is a type of object, such as a button, a list or a window; those on disk are together called ReAction. The definitions are in the SDK under `gadgets/`, `images/` and `classes/`. [ReAction Basics](reaction_basics.md) shows how to combine classes, [BOOPSI on PowerPC](boopsi_on_ppc.md) how to write one.

---

## Choosing a Class

| You need | Use |
|---|---|
| A click | `button.gadget`; several in a tool bar: `speedbar.gadget` |
| Yes or no | `checkbox.gadget` |
| One of a few choices | `chooser.gadget`, `radiobutton.gadget` |
| A line of text, a number | `string.gadget`, `integer.gadget` |
| Many lines of text | `texteditor.gadget` |
| A list, a table or a tree | `listbrowser.gadget` |
| A file, a font, a color, a display mode in a form | `getfile.gadget`, `getfont.gadget`, `getcolor.gadget`, `getscreenmode.gadget` |
| A value on a scale; progress | `slider.gadget`; `fuelgauge.gadget` |
| Several pages in one window | `clicktab.gadget` with `page.gadget` |
| An area for your own drawing | `space.gadget` |
| A date | `datebrowser.gadget` |
| A question or message | `requester.class` |

A class of your own is worth the work only if none of these fits.

### Reading the Tables

For `name.gadget` the header is `gadgets/name.h`, the autodoc `name_gc.doc`. Images: `images/name.h` and `name_ic.doc`. Other classes: `classes/name.h` and `name_cl.doc`.

"Version here" is the version of the class file with FE Update 1 for the X5000; for newer releases see [Module Versions](../15_references/module_versions.md). "In NDK 3.2" means that the development kit of AmigaOS 3.2 has a header for the same class; it says nothing about equal attributes.[^tables]

Two kinds of names in the SDK need care. Some headers belong to [classes that do not exist](#classes-that-do-not-behave-like-the-others), and some attributes compile and then do nothing, because the class on the user's disk is [older than the SDK](#attributes-newer-than-the-installed-classes).

---

## Gadgets on Disk

All are direct subclasses of `gadgetclass`. Open them with `gadgets/<name>`.

| Class | Purpose | Main attributes | Version here | In NDK 3.2 |
|---|---|---|---|---|
| `button.gadget` | Push, toggle and read-only button; text, number, image or color patch | `BUTTON_PushButton`, `BUTTON_Integer`, `BUTTON_RenderImage`, `BUTTON_BackgroundPen` | 53.21 | yes |
| `checkbox.gadget` | On/off box with text | `CHECKBOX_Checked`, `CHECKBOX_TextPlace` | 53.9 | yes |
| `chooser.gadget` | One of a few entries: pop-up (cycle) or drop-down | `CHOOSER_LabelArray`, `CHOOSER_Labels`, `CHOOSER_Selected`, `CHOOSER_DropDown` | 53.21 | yes |
| `clicktab.gadget` | Row of tabs, optionally with its pages and close buttons | `CLICKTAB_Labels`, `CLICKTAB_Current`, `CLICKTAB_PageGroup` | 53.44 | yes |
| `colorwheel.gadget` | Hue and saturation wheel | `WHEEL_Screen`, `WHEEL_Hue`, `WHEEL_Saturation`, `WHEEL_GradientSlider` | 53.7 | yes |
| `datebrowser.gadget` | Month calendar | `DATEBROWSER_Day`, `DATEBROWSER_Month`, `DATEBROWSER_Year`, `DATEBROWSER_MultiSelect` | 53.7 | yes |
| `diffview.gadget` | Two text versions side by side | `DIFFVIEW_DiffObject`, `DIFFVIEW_VertScroller`, `DIFFVIEW_CurrentLine` | 53.14 | no |
| `fuelgauge.gadget` | Progress bar | `FUELGAUGE_Min`, `FUELGAUGE_Max`, `FUELGAUGE_Level`, `FUELGAUGE_Percent` | 53.8 | yes |
| `getcolor.gadget` | Button that opens a color requester | `GETCOLOR_Color`, `GETCOLOR_Screen` | 53.10 | yes |
| `getfile.gadget` | Field and button for a file or drawer | `GETFILE_FullFile`, `GETFILE_DrawersOnly`, `GETFILE_DoSaveMode`, `GETFILE_Pattern` | 53.12 | yes |
| `getfont.gadget` | Field and button for a font | `GETFONT_TextAttr`, `GETFONT_FixedWidthOnly`, `GETFONT_CharSet` | 53.9 | yes |
| `getscreenmode.gadget` | Field and button for a display mode | `GETSCREENMODE_DisplayID`, `GETSCREENMODE_MinDepth` | 53.8 | yes |
| `gradientslider.gadget` | Slider on a color gradient, partner of the color wheel | `GRAD_MaxVal`, `GRAD_CurVal`, `GRAD_PenArray` | 53.6 | yes |
| `integer.gadget` | Number field with limits and arrows | `INTEGER_Number`, `INTEGER_Minimum`, `INTEGER_Maximum`, `INTEGER_Arrows` | 53.12 | yes |
| `layout.gadget` | Places other gadgets and images | `LAYOUT_Orientation`, `LAYOUT_AddChild`, `CHILD_WeightedWidth`, `LAYOUT_DeferLayout` | 54.2 | yes |
| `listbrowser.gadget` | List, table or tree; editing, checkboxes, sorting | `LISTBROWSER_Labels`, `LISTBROWSER_ColumnInfo`, `LISTBROWSER_SelectedNode`, `LISTBROWSER_Hierarchical` | 53.62 | yes |
| `palette.gadget` | Choice of one palette pen | `PALETTE_Color`, `PALETTE_NumColors` | 53.6 | yes |
| `partition.gadget` | Map of disk partitions that can be moved and resized | `PARTITION_PartitionList`, `PARTITION_First`, `PARTITION_Last` | 53.5 | no |
| `radiobutton.gadget` | Group of buttons, one active | `RADIOBUTTON_Labels`, `RADIOBUTTON_LabelArray`, `RADIOBUTTON_Selected` | 53.9 | yes |
| `scroller.gadget` | Scroll bar | `SCROLLER_Top`, `SCROLLER_Visible`, `SCROLLER_Total`, `SCROLLER_Orientation` | 53.14 | yes |
| `sketchboard.gadget` | Small bitmap editor, as in icon and pointer editors | `SGA_BitMap`, `SGA_Tool`, `SGA_Scale`, `SGA_ShowGrid` | 53.5 | yes |
| `slider.gadget` | Choice of a value on a scale | `SLIDER_Min`, `SLIDER_Max`, `SLIDER_Level`, `SLIDER_LevelFormat` | 53.15 | yes |
| `space.gadget` | Empty area for your own drawing, or a spring in a layout | `SPACE_MinWidth`, `SPACE_RenderHook`, `SPACE_RenderBox`, `SPACE_AreaBox` | 53.6 | yes |
| `speedbar.gadget` | Tool bar | `SPEEDBAR_Buttons`, `SPEEDBAR_Orientation`, `SPEEDBAR_ButtonType` | 53.12 | yes |
| `string.gadget` | One line of text with clipboard, marking and context menu | `STRINGA_TextVal`, `STRINGA_MaxChars`, `STRINGA_MinVisible`, `STRINGA_HookType` | 53.20 | yes |
| `tapedeck.gadget` | Transport buttons for sound and animation | `TDECK_Mode`, `TDECK_Paused`, `TDECK_Tape` | 53.3 | yes |
| `texteditor.gadget` | Text of many lines: styles, undo, clipboard | `GA_TEXTEDITOR_Contents`, `GA_TEXTEDITOR_ReadOnly`, `GA_TEXTEDITOR_HasChanged`, `GA_TEXTEDITOR_VertScroller` | 53.24 | yes |
| `virtual.gadget` | Scrollable view on a group larger than the window | `VIRTUALA_Contents`, `VIRTUALA_Scroller`, `VIRTUALA_InputScroll` | 53.6 | yes |

### Classes That Do Not Behave Like the Others

**page.gadget** has an autodoc, but no file. It is inside layout.gadget: open that one, then use the public name `page.gadget`. Its attributes, such as `PAGE_Add` and `PAGE_Current`, are in `gadgets/layout.h`.[^page]

**partition.gadget** and **diffview.gadget** do not have their file name as public ID, so `NewObject(NULL, "<name>.gadget", ...)` returns NULL although the class is open. Use the class pointer that `OpenClass()` gives you. The IDs are `partitiongclass` and `diffviewgclass`, the second only in newer versions: 53.16 (FE Update 2) has it, 53.14 has no ID at all.[^ids]

**listview.gadget** has a header (`gadgets/listview.h`), but no autodoc, no interface header and no file. The macro header also contains `StatusObject` for a status bar class that does not exist here. Do not use either.

**colorwheel.gadget** needs `WHEEL_Screen`; without it you get no object. Every other gadget of the table can be created with an empty tag list.

From AmigaOS 3.2, tabs.gadget and listview.gadget have no counterpart. Use clicktab.gadget and listbrowser.gadget.

### Result Code of a Gadget

`WM_HANDLEINPUT` returns a 16-bit code with `WMHI_GADGETUP`. Documented codes: slider: level; scroller: top; integer: number; listbrowser: selected index. The code is signed and cut to 16 bits. Read the attribute with `GetAttr()` when values above 32,767 are possible.[^code]

---

## Images on Disk

All are direct subclasses of `imageclass`. Open them with `images/<name>`.

| Class | Purpose | Main attributes | Version here | In NDK 3.2 |
|---|---|---|---|---|
| `bevel.image` | Frame, group box, separator | `BEVEL_Style`, `BEVEL_Label` | 53.6 | yes |
| `bitmap.image` | Picture from a file or a bitmap, with alpha and states | `BITMAP_SourceFile`, `BITMAP_Screen`, `BITMAP_Masking`, `BITMAP_HasAlpha` | 53.9 | yes |
| `drawlist.image` | Vector picture from lines and areas | `DRAWLIST_Directives`, `DRAWLIST_RefWidth`, `DRAWLIST_RefHeight` | 53.3 | yes |
| `filler.image` | Area with a color gradient or picture | `FILLER_TopLeftColor`, `FILLER_BottomRightColor`, `FILLER_ImageFilename` | 53.4 | no |
| `glyph.image` | Standard symbols: arrows, check mark, folder | `GLYPH_Glyph` | 53.3 | yes |
| `label.image` | Text and images as one label, with shortcut mark | `LABEL_Text`, `LABEL_Image`, `LABEL_SoftStyle` | 53.13 | yes |
| `penmap.image` | Picture from an array of color numbers | `PENMAP_RenderData`, `PENMAP_Palette`, `PENMAP_Screen` | 53.5 | yes |

bitmap.image and penmap.image give no object from an empty tag list; they need their source. NDK 3.2 also has led.image, which AmigaOS 4 lacks.

---

## Other Classes on Disk

All are direct subclasses of `rootclass`. Open them without a directory name.

| Class | Purpose | Main attributes | Version here | In NDK 3.2 |
|---|---|---|---|---|
| `arexx.class` | ARexx port with a command table | `AREXX_HostName`, `AREXX_Commands`, `AREXX_SigMask` | 53.5 | yes |
| `popupmenu.class` | Pop-up menu before V54; for new code see menuclass | `PMA_MenuHandler`, `PMA_AddItem`, `PMIA_Title` | 53.2 | no |
| `requester.class` | Message, question, text or number input, progress | `REQ_Type`, `REQ_BodyText`, `REQ_GadgetText`, `REQ_TimeOutSecs` | 53.18 | yes |
| `window.class` | Window with layout, iconify, menus, help texts | `WINDOW_Layout`, `WINDOW_SigMask`, `WINDOW_AppPort`, `WINDOW_MenuStrip` | 54.7 | yes |

arexx.class gives no object from an empty tag list. popupmenu.class contains a second public class, `popupmenuitem.class`, for the entries.

### Where the Use of These Classes Is Described

This catalog lists attributes; the use of the two classes that every program needs is in the guides:

| Question | Answer in |
|---|---|
| Event loop of window.class: `WINDOW_SigMask`, `WM_HANDLEINPUT`, the `WMHI_` events | [ReAction Basics, step 4](reaction_basics.md#step-4-the-event-loop) |
| Menus of a window: `WINDOW_MenuStrip` with a menuclass tree. `WINDOW_NewMenu` takes the `struct NewMenu` array of GadTools and is the way for systems before intuition.library 54.6 | [Menus](menus_requesters_icons.md#menus) |
| Command table and event method of arexx.class | [Scripting](../11_libraries/scripting_arexx_python.md#step-2-the-command-table) |
| Waiting for the window and the ARexx port at once | [A Complete ReAction Application](reaction_application.md#step-3-the-loop) |

---

## Classes Built into Intuition

These need no `OpenClass()`: `NewObject(NULL, "<name>", ...)` always finds the class. The object can still be refused when a required tag is missing, as with `scrollergclass` and an empty tag list.[^builtin]

| Class | Based on | Purpose | Autodoc |
|---|---|---|---|
| `rootclass` | — | Base of all objects | `root_cl.doc` |
| `gadgetclass` | `rootclass` | Base of all gadgets | `gadget_gc.doc` |
| `buttongclass` | `gadgetclass` | Button from an image | `ibutton_gc.doc` |
| `frbuttonclass` | `buttongclass` | Button with frame and text | `frbutton_gc.doc` |
| `propgclass` | `gadgetclass` | Proportional gadget | `prop_gc.doc` |
| `scrollergclass` | `gadgetclass` | Scroll bar with arrows, for window borders | `iscroller_gc.doc` |
| `strgclass` | `gadgetclass` | Text field | `istring_gc.doc` |
| `groupgclass` | `gadgetclass` | Group with fixed positions | `group_gc.doc` |
| `imageclass` | `rootclass` | Base of all images | `image_ic.doc` |
| `frameiclass` | `imageclass` | Frame | `frame_ic.doc` |
| `fillrectclass` | `imageclass` | Filled rectangle | `fillrect_ic.doc` |
| `itexticlass` | `imageclass` | `struct IntuiText` as an image | `itext_ic.doc` |
| `sysiclass` | `imageclass` | System symbols in the style of the screen | `sys_ic.doc` |
| `gaugeiclass` | `imageclass` | Progress bar as an image | `gauge_ic.doc` |
| `icclass` | `rootclass` | Forwards attribute changes | `ic_cl.doc` |
| `modelclass` | `icclass` | Forwards to several targets | `model_cl.doc` |
| `pointerclass` | `rootclass` | Mouse pointer, true color since V52 | `pointer_cl.doc` |
| `menuclass` | `rootclass` | Menus, V54. See [Menus](menus_requesters_icons.md) | `menu_cl.doc` |

All tables so far, drawn as one tree:

<img src="assets/boopsi_class_tree.svg" width="960" alt="Class tree from rootclass: 18 classes built into Intuition; of the classes on disk, 28 are subclasses of gadgetclass, 7 of imageclass and 4 of rootclass">

*What you can subclass, and from where: the classes in intuition.library and those on disk hang on the same root.*

The names `scrollergclass`, `gaugeiclass` and `menuclass` do not occur in the headers of the NDK 3.2. datatypes.library adds `datatypesclass`, a subclass of `gadgetclass`; the data types are subclasses of it.

---

## What V50 and Later Added

The headers mark new attributes with a version. This is the extract for classes that exist in 3.x too. AmigaOS 3.2 has since adopted most of these names, so a match by name with the NDK 3.2 does not tell which system had them first.[^added]

| Class | Added attributes |
|---|---|
| window | V50: `WINDOW_NewMenu`, `WINDOW_IconNoDispose`, `WINDOW_Qualifier`. V51: `WINDOW_VertProp`, `WINDOW_HorizProp` public. V54: `WINDOW_MenuAddress`, `WINDOW_MenuType`, `WINDOW_MenuContext`. V54.15: `WINDOW_CopyTitle` |
| requester | V50: `REQ_Image`, `REQ_VarArgs`, `REQ_EvenButtons`, `REQ_WrapBorder`. V51.5: `REQ_TimeOutSecs`. V51.8: `REQ_Inactive`. V53.16: `REQ_StayOnTop` |
| button | V51: `BUTTON_HorizAlignment`, `BUTTON_VertAlignment`, `BUTTON_EraseBackground` |
| chooser | V51: colors for single entries; `CHOOSER_AutoFit` is obsolete since then. V52.5: `CHOOSER_SelectedNode` |
| clicktab | V52.6: flag image. V53.1: `CLICKTAB_EvenSize`. V53.10: help text per tab. V53.23: `CLICKTAB_AutoTabNumbering`. V53.29: close buttons |
| getfile | V53.2: `GETFILE_FilterHook`. V53.10: `GETFILE_InitialShowVolumes` |
| getfont | V50: `GETFONT_CharSet`, `GETFONT_ScalableOnly`, `GETFONT_OTagOnly`, `GETFONT_SampleText` |
| layout | V51: `LAYOUT_CharSet`. V53: `LM_ADDCHILD` and relatives. V53.22: `PAGE_NoDispose` |
| listbrowser | V52.11: `LISTBROWSER_MakeNodeVisible`. V53.17: sorting by title click (`LBCIA_Sortable`, `LBCIA_CompareHook`, `LISTBROWSER_SortColumn`). V53.18: `LISTBROWSER_Striping` |
| slider | V50: a value display (`SLIDER_LevelFormat`, `SLIDER_LevelPlace`, `SLIDER_LevelHook`) |
| speedbar | V50: text on buttons. V53: spacers, separators, help texts |
| string | V50: `STRINGA_MarkActive`. V53.18: `STRINGA_MinVal`, `STRINGA_MaxVal` |
| texteditor | V52: `GA_TEXTEDITOR_TabToSpaces`. V53.12: `GA_TEXTEDITOR_Transparent`. V53.29: undo limits |
| bitmap | V51: pictures for the disabled state. V53: alpha channel |

### Attributes Newer Than the Installed Classes

The SDK is newer than most systems. These names compile, but the class on disk can be older than the version in the comment. Bold: too old.[^newer]

| Attribute | Needs | FE Update 1 | FE Update 2 | FE Update 3 |
|---|---|---|---|---|
| `LBCIA_SoftStyle`, `LBCIA_HorizJustify` | 53.68, 53.69 | **listbrowser 53.62** | 53.74 | 53.81 |
| `GA_TEXTEDITOR_MaxUndoLevels`, `GA_TEXTEDITOR_MaxUndoSize`, `GM_TEXTEDITOR_ReplaceAll` | 53.29, 53.30 | **texteditor 53.24** | **53.28** | 53.32 |
| `CLICKTAB_ChooserFlagImage` | 53.49 | **clicktab 53.44** | 53.50 | 53.51 |
| `SBNA_ButtonID` | 53.13 | **speedbar 53.12** | 53.14 | not in the update: as before |
| `PAGE_CurrentObject` | 54.9 | **layout 54.2** | **54.8** | 54.10 |
| `WINDOW_CopyTitle` | 54.15 | **window 54.7** | **54.14** | 54.16 |

Nothing fails visibly on the older classes. Objects are created with `GA_TEXTEDITOR_MaxUndoLevels` and `CLICKTAB_ChooserFlagImage`, and only `GetAttr()` returns 0 for the two attributes. Check the version of the class library before you depend on one of these.

---

## Installed but Not in the SDK

You may find these class files on a disk, but the SDK has neither header nor autodoc. An application should not rely on them. Most are not parts of AmigaOS: they came with the third-party package [Enhancer Software](../16_updates/enhancer_software.md) and are missing on a system without it.[^origin]

| Class | Version | Origin |
|---|---|---|
| `listviewer.gadget`, `optionbutton.gadget`, `progressbar.gadget`, `mediadeck.gadget`, `infodata.gadget` | 53.14, 53.1, 53.12, 53.8, 1.4 | Enhancer Software |
| `sliderbar.gadget`, `select.gadget`, `tickbox.gadget`, `anim.gadget`, `clock.gadget` | 53.21, 53.6, 53.14, 53.1, 53.1 | Enhancer Software |
| `time.gadget`, `datesheet.gadget`, `piechart.gadget` | 1.14, 1.9, 52.5 | Enhancer Software |
| `shared.image`, `infowindow.class` | 2.1, 53.11 | Enhancer Software; `infowindow.class` is a subclass of `window.class` |
| `thumblist.gadget` | 53.14 | Enhancer Software; the Final Edition disc has 53.8 |
| `center.gadget`, `table.image` | 53.3, 53.7 | on the Final Edition disc |

`AnimObject` in `reaction/reaction_macros.h` refers to `anim.gadget`, but the class itself has no header.

---

## Program: Check the Classes of a System

This program prints version, public ID and superclass. It links with `-lauto`.

```c
#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/intuition.h>
#include <intuition/classes.h>
#include <stdio.h>

int main(int argc, char **argv)
{
    int rc = RETURN_OK;

    for (int i = 1; i < argc; i++) {            /* e.g. gadgets/slider.gadget */
        Class *cl = NULL;
        struct ClassLibrary *lib = IIntuition->OpenClass(argv[i], 0, &cl);

        if (lib == NULL) {
            printf("%s: not available\n", argv[i]);
            rc = RETURN_WARN;
            continue;
        }
        printf("%s: %d.%d, ID %s, based on %s\n", argv[i],
            lib->cl_Lib.lib_Version, lib->cl_Lib.lib_Revision,
            cl->cl_ID != NULL ? (CONST_STRPTR)cl->cl_ID : "none",
            cl->cl_Super != NULL && cl->cl_Super->cl_ID != NULL
                ? (CONST_STRPTR)cl->cl_Super->cl_ID : "none");
        IIntuition->CloseClass(lib);
    }
    return rc;
}
```

For four names it prints:[^program]

```text
gadgets/slider.gadget: 53.15, ID slider.gadget, based on gadgetclass
gadgets/diffview.gadget: 53.14, ID none, based on gadgetclass
gadgets/partition.gadget: 53.5, ID partitiongclass, based on gadgetclass
gadgets/page.gadget: not available
```

---

## References

- SDK 54.25: `gadgets/`, `images/`, `classes/`, `reaction/reaction_macros.h`, `intuition/classusr.h`
- SDK autodocs: `*_gc.doc`, `*_ic.doc`, `*_cl.doc`
- NDK 3.2 R4: headers, for the comparison by name

## See Also

- [ReAction Basics](reaction_basics.md)
- [A Complete ReAction Application](reaction_application.md)
- [BOOPSI on PowerPC](boopsi_on_ppc.md)
- [Menus, Requesters and Icons](menus_requesters_icons.md)
- [Module Versions](../15_references/module_versions.md)
- [AmigaOS 3 API Coverage](../15_references/os3_api_coverage.md)

[^tables]: Last column: header files of [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2). The rest was generated by a script from the headers, the autodocs and the version strings of the class files; the purpose column was written by hand. The superclasses and the behavior with an empty tag list were checked with `OpenClass()` and `NewObject()` on the emulated X5000.
[^page]: Autodoc `page_gc.doc`. `OpenClass("gadgets/page.gadget")` fails.
[^ids]: `cl_ID` read after `OpenClass()`; `NewObject()` accepts `diffviewgclass` with 53.16 and returned NULL with 53.14. Both IDs are in the class diagram in section `--boopsi--` of `intuition.doc`.
[^code]: `slider_gc.doc`, `scroller_gc.doc`, `integer_gc.doc` and `listbrowser_gc.doc`.
[^builtin]: List of public classes of intuition.library 54.26 on the emulated X5000; bases and purposes from the autodocs named in the table.
[^added]: Version comments in `gadgets/*.h`, `images/*.h` and `classes/*.h`.
[^newer]: SDK comments compared with the class files of the systems; for Update 3 with the version strings in the update archive. The behavior of the older classes was tested with FE Update 1.
[^origin]: Versions from the files in `SYS:Classes` of the system with FE Update 1; origin from the file lists of the packages.
[^program]: Run on the emulated X5000 with FE Update 1.
