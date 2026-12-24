[← Home](../README.md) · [User Interface](README.md)

# Workbench Start — WBStartup message, tool types, icons, project icons

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE; SDK 54.25. The examples compile and were not run. What the startup code does was read from the link libraries of clib2 and clib4; that of newlib lies in newlib.library and was not examined

## Overview

**Workbench** is the desktop of AmigaOS: the program that shows disks, directories ("drawers") and files as icons. A user starts a program there by a double click on its icon. This guide shows what such a program receives instead of a command line, how it reads its options from the icon, and how you make the icon files that a program needs to be started this way.

A program started by double click gets **no arguments as text**. `main()` is called with `argc == 0`. In place of the argument string there is a message from Workbench, `struct WBStartup`, with a list of the icons the user selected: the program itself first, then every file that was selected with it. Each entry is a directory and a name, not a path.

The options that a Shell user types after the command name come, for a Workbench user, from the icon. An icon is a second file beside the program, `name.info`, and it stores lines of text called **tool types**, such as `PUBSCREEN=Workbench`. The user edits them in the Information window of the icon, and the program reads them at its start with icon.library.

So a program that wants to be usable both ways has **two front doors**: `ReadArgs()` or `argv` for the Shell, the message and tool types for Workbench. A graphical program is normally started the second way, and a program that looks at `argv[0]` without testing `argc` crashes there on its first line.

The system side of the same event, which process loads the file and where a start can block, is described in [Program Start](../04_executables/program_start.md#start-from-workbench).

## Prerequisites

- A program that compiles and runs from the Shell: [Cross Compiling](../12_toolchain/cross_compiling.md).
- Paths, locks and the current directory: [DOS Overview](../05_dos/dos_overview.md). A **lock** is a reference to a directory or file that keeps it from being deleted.
- For the terms of the desktop (drawer, icon, tool type): the [Glossary](../00_overview/glossary.md).

---

## Step 1: Tell the Two Starts Apart

```c fragment
/* Fragment: the first lines of main(). */
int main(int argc, char **argv)
{
    if (argc == 0) {
        struct WBStartup *wb = (struct WBStartup *)argv;    /* started from Workbench */
        /* read tool types, see step 3 */
    } else {
        /* started from a Shell: argv[0] is the command name */
    }
```

This is the convention of the C libraries: with `argc` 0, `argv` is not an array of strings but the pointer to the message. The SDK example `Examples/Application/TestApp/TestApp.c` and the header of clib2 use exactly this test.[^argc]

Before `main()` runs, the startup code of the C library has done three things that a program without a C library would have to do itself:

1. It saw that the process has no Shell structure (`pr_CLI` is zero), **waited for the message** at the message port of the process and took it from the port. DOS uses the same port for its own replies, so no DOS function may be called before that.
2. It opened standard input and output, for a Workbench start as a console window.
3. It keeps the message until the program ends and **replies to it as its last action**. The reply tells Workbench that the program is gone; Workbench then frees the argument list and may unload the code.[^startup]

You therefore never reply to the message yourself, and you never free anything in it. Leave `main()` by `return` or `exit()`, so that the startup code gets its turn.

The three C libraries of the SDK do not do this in the same place, and one of them could not be read:[^runtimes]

| | newlib | clib2 | clib4 |
|---|---|---|---|
| Where the code is | in newlib.library on the system disk; the program only passes `main` to it | linked into the program | in clib4.library |
| Takes the message | not examined | `WaitPort()` and `GetMsg()` at `pr_MsgPort` when `pr_CLI` is zero | not examined in detail |
| `main()` gets | `argc` 0 and the message, by the SDK example | `argc` 0 and the message; also `__WBenchMsg` | not examined |
| Current directory at `main()` | not examined | the directory of the program, `sm_ArgList[0].wa_Lock` | the same call is in the library |
| Console | a console window ([Start-up](../12_toolchain/c_runtimes.md#start-up)) | `CON:20/20/600/150/... Output/AUTO/CLOSE/WAIT`, or the string in `__stdio_window_specification` | the same default string is in the library |
| Reply | not examined | `Forbid()`, then `ReplyMsg()`, after everything else | `Forbid()`, then `ReplyMsg()` |

`AUTO` in the console name means that the window opens only at the first output or input, and `WAIT` that it stays until the user closes it. A clib2 program that prints nothing shows no console.

```mermaid
sequenceDiagram
    participant W as Workbench
    participant S as Startup code<br/>of the C library
    participant M as main()
    participant I as icon.library
    W->>S: struct WBStartup: the program and<br/>the selected icons, as lock and name
    S->>S: take the message, open the console
    S->>M: main(0, pointer to the message)
    M->>I: GetDiskObject() with the name of argument 0
    I-->>M: struct DiskObject with do_ToolTypes
    M->>I: FindToolType(), then FreeDiskObject()
    M->>M: the program's work, with the other arguments
    M-->>S: return
    S-->>W: ReplyMsg(), the last action
    W->>W: unlock the arguments
```

*Everything the program reads from the message, it reads between the fourth and the last arrow: the locks belong to Workbench and are gone after the reply.*

---

## Step 2: The Message

```c sdk=workbench/startup.h
struct WBStartup
{
    struct Message   sm_Message;    /* a standard message structure      */
    struct MsgPort * sm_Process;    /* the process descriptor for you    */
    BPTR             sm_Segment;    /* a descriptor for your code        */
    LONG             sm_NumArgs;    /* the number of elements in ArgList */
    char *           sm_ToolWindow; /* description of window             */
    struct WBArg *   sm_ArgList;    /* the arguments themselves          */
};

struct WBArg
{
    BPTR   wa_Lock; /* a lock descriptor              */
    STRPTR wa_Name; /* a string relative to that lock */
};
```

| Field | Meaning for the program |
|---|---|
| `sm_NumArgs` | number of entries in `sm_ArgList`, at least 1 |
| `sm_ArgList[0]` | **the program itself**: `wa_Lock` is a lock on its directory, `wa_Name` its file name |
| `sm_ArgList[1]` and following | the other icons, in the order in which the user selected them |
| `sm_ToolWindow` | reserved; nothing is passed in it |
| `sm_Process`, `sm_Segment` | the port of your process and your loaded code; of no use to an application |

An argument is a **pair**, a directory lock and a name relative to it, because the files can lie in different directories and on different disks. To open one, make its directory the current one and open the name, or join the two into a path as the example below does. For a drawer, a disk or the Trashcan the name is NULL or empty, and the lock is the directory itself; a lock can also be zero for an icon that stands for no file.[^args]

How several arguments come about:

| The user does | `sm_ArgList` |
|---|---|
| double click on the program | the program only |
| click on files, hold Shift, double click on the program | the program, then the files |
| double click on a data file whose icon names the program as its **default tool** | the program, then the data file |
| double click on a group of selected data files | the first default tool found in the order of selection, then the files |

Icons dropped on the window or on the icon of a program that **already runs** do not arrive this way. They come as messages of the same `WBArg` form to a port that the program registers; window.class does that with `WINDOW_AppPort` ([ReAction Basics](reaction_basics.md)), and [application.library](application_library.md) reports files opened through the program's entry in the dock.[^args]

### Current Directory, PROGDIR: and Output

| Question | Answer |
|---|---|
| Current directory | **Do not rely on it.** DOS creates a Workbench process without one: `pr_CurrentDir` is zero. Startup code "generally" sets it to one of the argument locks: clib2 and clib4 take the directory of the program; what newlib chooses is not documented, and not tested here. Set it yourself, or use complete names |
| `PROGDIR:` | works as from the Shell: it is the directory the program was loaded from. Use it for the program's own files, `PROGDIR:Catalogs/...`, `PROGDIR:data/...` |
| `printf()` | goes to a console window that the C library opens. With clib2 and clib4 it stays until the user closes it (`WAIT`); for newlib this was not tested here. A graphical program shows results in its window or a requester |
| Standard input | the same console; do not build a dialog on it |
| Stack | the size stored in the icon, see [Step 5](#step-5-stack-size-in-the-icon) |
| Return code of `main()` | Workbench shows nothing for it. Report errors yourself, with a requester |

If you change the current directory, **put the old one back before you return**, and never call `UnLock()` on a `wa_Lock` or on the lock that `SetCurrentDir()` returned: they are not yours.[^dirs]

---

## Step 3: Read the Tool Types

Tool types are an array of strings in the icon, `do_ToolTypes`, ended by NULL. Two functions of icon.library read them:

```c fragment
/* Fragment: icon is the struct DiskObject of the program's icon. */
STRPTR value = IIcon->FindToolType(icon->do_ToolTypes, "PUBSCREEN");

if (value != NULL) { /* PUBSCREEN=name: value points to "name" inside the icon */ }

value = IIcon->FindToolType(icon->do_ToolTypes, "MODE");
if (value != NULL && IIcon->MatchToolValue(value, "FAST")) { /* MODE=FAST or MODE=SAFE|FAST */ }
```

| Line in the icon | `FindToolType(types, "MODE")` | Note |
|---|---|---|
| `MODE=FAST` | `"FAST"` | the pointer leads into the icon: copy the text before `FreeDiskObject()` |
| `mode = fast` | `"fast"` | the name is found without regard to case, and blanks around `=` are allowed |
| `MODE=SAFE\|FAST` | `"SAFE\|FAST"` | `MatchToolValue()` tests one of several values, without regard to case |
| `VERBOSE` | for `"VERBOSE"`: an empty string, not NULL | a switch: present or absent |
| `(MODE=FAST)` | NULL | in parentheses by custom: switched off, but visible to the user as an offer |
| no such line | NULL | use your default |

A line can have up to 128 bytes. Three names belong to Workbench and are not for your own use: `TOOLPRI=n` sets the priority of the started program, and `STARTPRI=n` and `DONOTWAIT` control programs in the `WBStartup` drawer, which Workbench starts when the system comes up ([From Startup to Workbench](../02_boot/startup_to_workbench.md)).[^tooltypes]

`GetDiskObject(name)` loads `name.info`; pass the name **without** `.info`. For the icon of the program, make the lock of argument 0 the current directory and pass its name. The result is NULL when the program has no icon file, which is normal after a start through a default tool or `OpenWorkbenchObject()`: fall back to your defaults.

Data files can carry tool types too. A program that receives `sm_ArgList[1]` may read the icon of that file in the same way and let its lines override those of its own icon. This is a custom, not a mechanism: nothing does it for you.

---

## Step 4: The Complete Program

The program accepts the same three options from both sides. From the Shell: `wbdemo FILE... PUBSCREEN name FAST VERBOSE`. From Workbench: tool types `PUBSCREEN=name`, `MODE=FAST`, `VERBOSE` in its icon, and files by Shift and double click. Link it with `-lauto`, which opens icon.library; the status is "compiles; not run".

`ReadArgs()` and its templates are explained in [Starting Programs](../05_dos/starting_programs.md#reading-your-own-arguments-readargs).

```c
#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/icon.h>
#include <workbench/startup.h>
#include <workbench/workbench.h>
#include <stdio.h>

struct Options {
    char pubscreen[64];
    BOOL fast, verbose;
};

static void show(const struct Options *o, CONST_STRPTR how)
{
    printf("started from %s: screen \"%s\", fast %d, verbose %d\n",
           how, o->pubscreen, (int)o->fast, (int)o->verbose);
}

/* Workbench: options from the icon, files from the message. */
static int from_workbench(struct WBStartup *wb, struct Options *o)
{
    struct WBArg *self = &wb->sm_ArgList[0];
    BPTR old_dir = IDOS->SetCurrentDir(self->wa_Lock);  /* the program's directory */
    struct DiskObject *icon = IIcon->GetDiskObject(self->wa_Name);

    if (icon != NULL) {                 /* NULL: no icon file, keep the defaults */
        STRPTR v = IIcon->FindToolType(icon->do_ToolTypes, "PUBSCREEN");

        if (v != NULL) snprintf(o->pubscreen, sizeof(o->pubscreen), "%s", v);
        v = IIcon->FindToolType(icon->do_ToolTypes, "MODE");
        o->fast = v != NULL && IIcon->MatchToolValue(v, "FAST");
        o->verbose = IIcon->FindToolType(icon->do_ToolTypes, "VERBOSE") != NULL;
        IIcon->FreeDiskObject(icon);    /* v is invalid from here on */
    }
    show(o, "Workbench");

    for (int32 i = 1; i < wb->sm_NumArgs; i++) {
        struct WBArg *arg = &wb->sm_ArgList[i];
        char path[1024];

        if (arg->wa_Lock == ZERO
            || !IDOS->NameFromLock(arg->wa_Lock, path, sizeof(path)))
            continue;                   /* an icon without a place in a file system */
        if (arg->wa_Name != NULL && arg->wa_Name[0] != '\0') {
            if (IDOS->AddPart(path, arg->wa_Name, sizeof(path)))
                printf("file: %s\n", path);
        } else {
            printf("drawer or disk: %s\n", path);
        }
    }
    IDOS->SetCurrentDir(old_dir);       /* put it back; never UnLock() either one */
    return RETURN_OK;
}

/* Shell: the same options by ReadArgs(). */
static int from_shell(struct Options *o)
{
    enum { A_FILES, A_PUBSCREEN, A_FAST, A_VERBOSE, A_COUNT };
    int32 args[A_COUNT] = { 0 };
    struct RDArgs *rd = IDOS->ReadArgs("FILES/M,PUBSCREEN/K,FAST/S,VERBOSE/S", args, NULL);

    if (rd == NULL) {
        IDOS->PrintFault(IDOS->IoErr(), "wbdemo");
        return RETURN_ERROR;
    }
    if (args[A_PUBSCREEN] != 0)
        snprintf(o->pubscreen, sizeof(o->pubscreen), "%s", (STRPTR)args[A_PUBSCREEN]);
    o->fast = args[A_FAST] != 0;
    o->verbose = args[A_VERBOSE] != 0;
    show(o, "the Shell");
    if (args[A_FILES] != 0)             /* /M: an array of strings, ended by NULL */
        for (STRPTR *name = (STRPTR *)args[A_FILES]; *name != NULL; name++)
            printf("file: %s\n", *name);
    IDOS->FreeArgs(rd);
    return RETURN_OK;
}

int main(int argc, char **argv)
{
    struct Options options = { "Workbench", FALSE, FALSE };

    if (argc == 0)
        return from_workbench((struct WBStartup *)argv, &options);
    return from_shell(&options);
}
```

Worth copying:

- **One structure of options, two functions that fill it.** The rest of the program does not know how it was started.
- The value of a tool type is copied before the icon is freed.
- A missing icon and a missing tool type both end in the default, without a message.
- The Shell part never touches `argv`; `ReadArgs()` reads the argument line itself.

To try it, the program needs an icon: [Step 6](#step-6-make-the-icons).

---

## Step 5: Stack Size in the Icon

A Shell gives a program at least the stack that the user set there with `Stack`. Workbench takes the number from the icon, the field "Stack" of the Information window, `do_StackSize` in the structure. If it is 0 or not valid, Workbench uses its own default, which the autodoc gives as 4096 bytes. When the program is started through the default tool of a data file, the stack size of **the data file's icon** is used, by the wiki.[^stack]

The `$STACK:` cookie in the program file and the minimum of the DOS preferences are meant to apply on top, so that the largest request wins; [ELF Executables](../04_executables/elf_executables.md#stack-size-where-the-number-comes-from) gives the rule and says that it was not checked for a start from an icon. So do three things:

1. Put the `$STACK:` cookie into the program ([Building Projects](../12_toolchain/building_projects.md#how-much-stack)).
2. Write the same number into the icon of the program, and into the project icons your program creates.
3. If the need is large, check the real size at the start and move the work to a stack of your own ([the excerpt in ELF Executables](../04_executables/elf_executables.md#stack-size-where-the-number-comes-from)).

---

## Step 6: Make the Icons

A release needs up to three kinds of icon file:

| Icon | Type | File | Without it |
|---|---|---|---|
| of the program | `WBTOOL` | `program.info` beside the program | Workbench shows the program only with "Show all files" |
| of the program's drawer | `WBDRAWER` | `drawer.info` **beside** the drawer, one level up | the drawer is invisible in its parent window |
| of a data file ("project") | `WBPROJECT`, with a default tool | `file.info` beside the file | a double click on the file does not start your program, unless the system has a default icon for the file type that names it |

### From the System's Default Images

The shortest way needs no drawing. `GetIconTags(NULL, ICONGETA_GetDefaultType, type, ...)` returns the default image of the system for a type, and `PutIconTags()` writes it under your name. The program `mkicon` in [Building Projects](../12_toolchain/building_projects.md#step-5-the-icon) does this for the program and, with the argument `DRAWER`, for the drawer.

### Project Icons for Your Documents

When your program saves a document, it can write an icon for it that leads back to the program:

```c fragment
/* Fragment: after "name" was saved. tool is the path of this program, see below. */
struct DiskObject *icon = IIcon->GetIconTags(NULL,
    ICONGETA_GetDefaultType, WBPROJECT, TAG_DONE);

if (icon != NULL) {
    STRPTR old_tool = icon->do_DefaultTool;

    icon->do_DefaultTool = tool;
    icon->do_StackSize   = 100000;              /* this icon's size counts, see step 5 */
    icon->do_CurrentX = icon->do_CurrentY = NO_ICON_POSITION;
    IIcon->PutIconTags(name, icon, ICONPUTA_NotifyWorkbench, TRUE, TAG_DONE);
    icon->do_DefaultTool = old_tool;            /* the library frees its own string */
    IIcon->FreeDiskObject(icon);
}
```

Do not overwrite an icon that exists: the user may have changed its image or its tool types. Test with `GetDiskObject(name)` first.

The default tool is a path or a plain name. Workbench looks for a plain name along the search path of the Shell, so a plain name works only for a program installed in such a directory. For a program that lives in a drawer of its own, store the full path: `NameFromLock()` on `IDOS->GetProgramDir()`, then `AddPart()` with the program's name. If the default tool cannot be found, the user gets no error message for it.[^project]

A system with file type recognition can also start your program for files **without** an icon file: workbench.library 53.41 and later reads a default icon chosen by the type of the file and runs the default tool named there. How such default icons and file types are installed is not described in the SDK; not examined here.[^project]

### From Your Own Picture

Two ways lead from a picture to an icon, and the SDK and the wiki document neither completely.

**The icon editor.** The system disk carries `IconEdit`. The manual on the wiki describes its menus: "Images > Load > Image" loads a picture through datatypes, "Type" chooses Disk, Drawer, Tool, Project or Garbage, and "Project > Save As" writes the `.info` file. It names no limits of size or color depth. Be aware that the `IconEdit` on the 4.1 Final Edition discs we looked at is a 68k program of version 40.3, dated 1993, older than the palette format (V44) and the true-color format (V51) of icons; whether it does what the manual describes, and what it writes, was not tested here. Third-party icon editors exist; none was examined.[^iconedit]

**icon.library.** The library itself can take pixels. Set the image format of an icon to `IDFMT_DIRECTMAPPED`, give it width, height and a block of ARGB pixels with `IconControl()`, and save it. The pixels come from any picture file through [DataTypes](../11_libraries/datatypes.md). This program does it; it follows the autodoc, compiles, and was **not run**, so check its first result in Workbench before you rely on it:

```c
#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/icon.h>
#include <proto/datatypes.h>
#include <proto/intuition.h>
#include <datatypes/datatypes.h>
#include <datatypes/datatypesclass.h>
#include <datatypes/pictureclass.h>
#include <workbench/icon.h>
#include <workbench/workbench.h>
#include <stdio.h>

/* pic2icon PICTURE NAME: writes NAME.info, a tool icon with the picture as image. */
int main(int argc, char **argv)
{
    struct BitMapHeader *bmh = NULL;
    struct DiskObject *icon = NULL;
    uint8 *pixels = NULL;
    int rc = RETURN_ERROR;
    int32 error = 0;
    Object *pic;

    if (argc != 3) {
        printf("usage: pic2icon PICTURE NAME\n");
        return RETURN_FAIL;
    }
    pic = IDataTypes->NewDTObject(argv[1],
        DTA_SourceType, DTST_FILE, DTA_GroupID, GID_PICTURE,
        PDTA_DestMode, PMODE_V43, PDTA_Remap, FALSE, TAG_DONE);
    if (pic == NULL) {
        IDOS->PrintFault(IDOS->IoErr(), argv[1]);
        return RETURN_ERROR;
    }
    IDataTypes->GetDTAttrs(pic, PDTA_BitMapHeader, &bmh, TAG_DONE);
    /* 1 to 256 is the range the autodoc gives for the image size. */
    if (bmh != NULL && bmh->bmh_Width >= 1 && bmh->bmh_Width <= 256
        && bmh->bmh_Height >= 1 && bmh->bmh_Height <= 256) {
        uint32 w = bmh->bmh_Width, h = bmh->bmh_Height;

        pixels = IExec->AllocVecTags(w * h * 4, AVT_Type, MEMF_PRIVATE, TAG_DONE);
        icon = IIcon->GetIconTags(NULL, ICONGETA_GetDefaultType, WBTOOL, TAG_DONE);
        if (pixels != NULL && icon != NULL
            && IIntuition->IDoMethod(pic, PDTM_READPIXELARRAY, pixels,
                                     PBPAFMT_ARGB, w * 4, 0, 0, w, h) != 0
            /* The format first: it resets the image. Five tags must be processed. */
            && IIcon->IconControl(icon,
                   ICONCTRLA_SetImageDataFormat, IDFMT_DIRECTMAPPED,
                   ICONCTRLA_SetWidth, w, ICONCTRLA_SetHeight, h,
                   ICONCTRLA_SetImageData1, pixels,
                   ICONCTRLA_SetImageData2, NULL,       /* no second image */
                   TAG_DONE) == 5) {
            icon->do_CurrentX = icon->do_CurrentY = NO_ICON_POSITION;
            if (IIcon->PutIconTags(argv[2], icon, ICONA_ErrorCode, &error, TAG_DONE)
                && error == 0) {
                printf("%s.info written, %lu x %lu\n", argv[2], w, h);
                rc = RETURN_OK;
            }
        }
    } else {
        printf("%s: the picture must have 1 to 256 pixels per side\n", argv[1]);
    }
    if (rc != RETURN_OK && error != 0) IDOS->PrintFault(error, argv[2]);
    if (icon != NULL) IIcon->FreeDiskObject(icon);  /* before the pixels: it points to them */
    IExec->FreeVec(pixels);
    IDataTypes->DisposeDTObject(pic);
    return rc;
}
```

Link it with `-lauto`. Three points are open because the program was not run: the autodoc states the range 1 to 256 for the palette format and gives none for true color; it does not say whether the default image that the icon started with is still written beside the new one; and it does not say which size Workbench users expect. The icons of the examined system disk are the measure: look at one with `IconControl()` before you choose a size ([Icons](menus_requesters_icons.md#icons)).[^pic]

A PNG file renamed to `.info` is **not** an icon for AmigaOS 4: icon.library refuses it ([PNG Icons and Icon Modules](menus_requesters_icons.md#png-icons-and-icon-modules)).

---

## Best Practices

1. Test `argc == 0` before the first use of `argv`.
2. Fill one options structure from tool types or from `ReadArgs()`, and keep the rest of the program unaware of the difference.
3. Treat a missing icon and a missing tool type as "use the default".
4. Copy tool type values before `FreeDiskObject()`.
5. Restore the current directory before you return, and never unlock a lock from the message.
6. Use `PROGDIR:` for the program's own files, not the current directory.
7. Report errors in a requester: a Workbench user sees no return code.
8. Write the stack size into the cookie and into every icon that can start the program.
9. Ship the icon of the program and the icon of its drawer; write project icons with a full path as default tool, and do not replace existing ones.
10. Test the start by double click, with and without selected files, before a release: [Shipping a Program](../12_toolchain/shipping_a_program.md).

---

## Pitfalls

### 1. Using argv Without Testing argc

```c fragment
/* Fragment: wrong. From Workbench argv is a message, and argv[0] is its first field. */
printf("usage: %s FILE\n", argv[0]);
```

```c fragment
/* Fragment: right. */
if (argc == 0) { /* Workbench: the name is sm_ArgList[0].wa_Name */ }
else           printf("usage: %s FILE\n", argv[0]);
```

The program works for its author, who starts it from the Shell, and fails for every user.

### 2. Opening wa_Name as a Path

```c fragment
/* Fragment: wrong. The name is relative to wa_Lock, not to the current directory. */
BPTR file = IDOS->Open(wb->sm_ArgList[1].wa_Name, MODE_OLDFILE);
```

```c fragment
/* Fragment: right. */
BPTR old  = IDOS->SetCurrentDir(wb->sm_ArgList[1].wa_Lock);
BPTR file = IDOS->Open(wb->sm_ArgList[1].wa_Name, MODE_OLDFILE);

IDOS->SetCurrentDir(old);
```

The wrong form even works in tests, as long as the file lies in the drawer that happens to be current.

### 3. Keeping Pointers Into the Icon or the Message

`FindToolType()` returns a pointer into the icon, and `wa_Name` and `wa_Lock` belong to Workbench. The first is invalid after `FreeDiskObject()`, the others after the end of the program. A child process that outlives `main()` must get copies: a duplicated lock (`DupLock()`) and a copied string.

### 4. A Program Without a C Library

A program with its own `_start()` and no startup code must do the hand-over itself: wait at `pr_MsgPort` and take the message before the first call into DOS, and reply as the last action. If it does not take the message, DOS finds a foreign message at its port; if it does not reply, Workbench never releases the program's arguments and code. The complete skeleton is in the SDK header `dos/startup.h`, and [Porting 3.x Sources](../12_toolchain/porting_3x_sources.md) shows it for sources that bring their own startup code.

### 5. Starting Such a Program Yourself

Loading a program with `LoadSeg()` and running it in a new process without a Shell structure makes its startup code wait for a Workbench message that nobody sends. Use `SystemTags()`, or `OpenWorkbenchObject()` when the program should believe in a double click: [Starting Programs](../05_dos/starting_programs.md).

---

## Troubleshooting

| Symptom | Cause | Remedy |
|---|---|---|
| Crash at the first line when started by double click | `argv[0]` used with `argc` 0 | pitfall 1 |
| The program does not appear in its drawer | no `.info` file beside it | make the icon, or choose "Show all files" in Workbench |
| Options from the icon are ignored | tool type in parentheses; name misspelled; icon of another file read | print `do_ToolTypes` once |
| "Please insert volume PROGDIR" | the program runs without a program directory, for example as a resident command | test `IDOS->GetProgramDir()` for zero first |
| The file from the second argument is "not found" | `wa_Name` opened without its lock | pitfall 2 |
| The program crashes from Workbench only, deep in its work | stack of the icon smaller than the Shell's | [Step 5](#step-5-stack-size-in-the-icon) |
| A console window appears although the program has a GUI | something prints to `stdout` | remove the output |
| A double click on a document starts nothing | default tool not found; Workbench reports no error | full path in `do_DefaultTool` |

---

## Compared with Other Systems

| System | A double click on a program gives it | Options without a command line | Program for a data file |
|---|---|---|---|
| AmigaOS 4 | a message with locks and names, `argc` 0 | tool types in the icon file | default tool in the icon of the file, or in a default icon for the type |
| AmigaOS 3.x | the same message; the protocol is unchanged | the same | the same, without true-color icons |
| Linux desktops | an ordinary `argv`, built from the `Exec` line of a `.desktop` file | the `Exec` line, configuration files | MIME type and `.desktop` files |
| Windows | an ordinary command line | shortcut (`.lnk`) with arguments, registry | file association with a command line containing `"%1"` |
| macOS | launch by the system; documents arrive as open events to the application delegate | preferences | document types declared in the bundle |

The Amiga way is the only one of these where the association is a property of **each data file**, stored beside it, and where the files arrive as directory references instead of path strings. The first makes a document open in the program that wrote it even when another one handles the same format; the second is why a name must never be opened without its lock.[^others]

---

## References

- SDK 54.25: `workbench/startup.h`, `workbench/workbench.h`, `workbench/icon.h`, `dos/startup.h`
- SDK autodocs: `icon.doc` (`FindToolType`, `MatchToolValue`, `GetDiskObject`, `GetIconTagList`, `IconControlA`, `PutIconTagList`), `workbench.doc` (`OpenWorkbenchObjectA`, `WorkbenchControlA`), `dos.doc` (`GetDeviceProcFlags`)
- SDK example: `Examples/Application/TestApp/TestApp.c`
- AmigaOS Documentation Wiki: [Workbench Library](https://wiki.amigaos.net/wiki/Workbench_Library), [Icon Library](https://wiki.amigaos.net/wiki/Icon_Library), [AmigaOS Manual: Utilities](https://wiki.amigaos.net/wiki/AmigaOS_Manual:_Utilities)

## See Also

- [Program Start](../04_executables/program_start.md)
- [Starting Programs](../05_dos/starting_programs.md)
- [Menus, Requesters and Icons](menus_requesters_icons.md)
- [application.library](application_library.md)
- [Building Projects](../12_toolchain/building_projects.md)
- [Shipping a Program](../12_toolchain/shipping_a_program.md)
- [C Runtimes](../12_toolchain/c_runtimes.md)

[^runtimes]: Disassembly of the link libraries in the compiler image `walkero/amigagccondocker:os4-gcc11`. clib2: `stdlib_main.o` (test of `pr_CLI`, `WaitPort()`, `GetMsg()`, at the end `Forbid()` and `ReplyMsg()`) and `stdio_file_init.o` (`SetCurrentDir()` with the first lock of `sm_ArgList`, the console string; a non-NULL `sm_ToolWindow` would be opened in its place) of `clib2/lib/libc.a`; the variables are described in `clib2/include/dos.h`. clib4: `_main` and `wb_file_init` of `clib4.library.debug`, where the same calls and the same string are found; the order of its steps was not followed. newlib: `newlib/lib/crtbegin.o` opens newlib.library and calls into it, and the library is not in the image. `AUTO` and `WAIT`: `con-handler.doc`. None of the three was started from an icon for this article.
[^argc]: `Examples/Application/TestApp/TestApp.c` in the SDK calls `wbmain((struct WBStartup *)argv)` when `argc == 0`; `clib2/include/dos.h` recommends the same test; the wiki page Workbench Library states the convention in general. A start of a newlib program by double click was not made for this article.
[^startup]: The rules and a complete `_start()` are in `dos/startup.h` ("Mandatory Caveats"). The console window of newlib: [C Runtimes](../12_toolchain/c_runtimes.md#start-up). That Workbench frees the arguments after the reply: wiki, Workbench Library; the Workbench side was not traced on AmigaOS 4.
[^args]: Structure and comments: `workbench/startup.h`. Meaning of the entries, the order of selection, the choice of the default tool, the NULL name for drawers and disks, `sm_ToolWindow` as reserved, and the `WBArg` form of application messages: wiki, [Workbench Library](https://wiki.amigaos.net/wiki/Workbench_Library). The tags `WBOPENA_ArgLock` and `WBOPENA_ArgName` in `workbench.doc/OpenWorkbenchObjectA` build the same list.
[^dirs]: `dos.doc/GetDeviceProcFlags`: the program directory "is supplied to programs that are started by both workbench and the shell", the current directory lock "will be ZERO for workbench started programs", and the advice to test `GetProgramDir()`. "Generally be set to one of the wa_Locks", the rule to restore the directory and never to unlock: wiki, Workbench Library.
[^tooltypes]: `icon.doc/FindToolType` and `icon.doc/MatchToolValue` with their examples, also for the blanks (icon.library V44 and later). The autodoc example finds `"FILETYPE"` with the name `"filetype"`; the wiki page Icon Library calls tool types case-sensitive, so write them in capitals as everybody does. The empty string for a bare name follows from "a pointer to the part of the string after typeName" and is our reading. 128 bytes and the three reserved names: wiki, [Icon Library](https://wiki.amigaos.net/wiki/Icon_Library). The parentheses are a custom of Workbench users; the functions simply do not find such a name.
[^stack]: `workbench.doc/WorkbenchControlA`, `WBCTRLA_GetDefaultStackSize`: "The default stack size is 4096 bytes". The stack size of the project icon: wiki, Icon Library, `do_StackSize`. Not checked on a running system.
[^project]: `workbench.doc/OpenWorkbenchObjectA`, NOTES and BUGS: the search along the Shell path, "if the project icon's default tool cannot be found, you will not see any error message", and the default icon by file type from 53.41. `ICONPUTA_NotifyWorkbench`: `icon.doc/PutIconTagList`. The fragment was not run.
[^iconedit]: Menus: wiki, [AmigaOS Manual: Utilities](https://wiki.amigaos.net/wiki/AmigaOS_Manual:_Utilities), which names no version of the program. Version 40.3 of 24.8.93: read from the files of the Final Edition discs for the [Release Matrix](../16_updates/release_matrix.md); that it is a 68k file: [68k Code and Petunia](../04_executables/petunia_68k.md#where-is-68k-code-still-used).
[^pic]: `icon.doc/IconControlA`: `ICONCTRLA_SetImageDataFormat` (V51) resets the image and wants "an array of ARGB longwords" for the direct-mapped format; `ICONCTRLA_SetWidth` and `ICONCTRLA_SetHeight` "must be in the range [1..256]" and are described for the palette format; the library does not copy the image data, so they must stay valid as long as the icon. Reading the pixels: [DataTypes](../11_libraries/datatypes.md#way-1-read-the-pixels).
[^others]: AmigaOS 3.x: [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2), `workbench/startup.h` and `icon.doc`. Linux: freedesktop.org, [Desktop Entry Specification, the Exec key](https://specifications.freedesktop.org/desktop-entry-spec/latest/exec-variables.html). Windows: Microsoft, [verbs and file associations](https://learn.microsoft.com/en-us/windows/win32/shell/fa-verbs). macOS: Apple, [`application(_:open:)`](https://developer.apple.com/documentation/appkit/nsapplicationdelegate/application(_:open:)) and [`CFBundleDocumentTypes`](https://developer.apple.com/documentation/bundleresources/information-property-list/cfbundledocumenttypes).
