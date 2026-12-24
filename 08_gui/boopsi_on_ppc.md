[← Home](../README.md) · [User Interface](README.md)

# BOOPSI on PowerPC — Your Gadget Runs in Another Task

<!-- type: concept -->

> **Applies to**: AmigaOS 4.0 (V50) to 4.1 FE; behavior checked on intuition.library 54.26 and layout.gadget 54.2

A gadget class written for 3.x often compiles for AmigaOS 4 after a few changes and then crashes at the first object. The cause is almost always the dispatcher. On the 68k it received its arguments in registers `A0`, `A2` and `A1`, in an order that compilers hid behind macros. On the PowerPC it is an ordinary C function, and the order is class, object, message.[^dispatcher]

Once that is fixed, a second trap waits, as old as BOOPSI itself. **Your methods do not all run in your program's task.** When the user resizes a window or clicks, Intuition calls the class from the task of input.device, and a `printf()` there is no longer harmless. [Below](#which-task-runs-your-method) is a measured list of which methods run where.

---

## What Stayed and What Moved

BOOPSI (Basic Object Oriented Programming System for Intuition) itself did not change: classes, methods, attributes, `struct IClass`. What changed is how code reaches it. The helper functions of amiga.lib became methods of the Intuition interface, disk classes are opened with a function made for them, and there are new methods for redrawing without flicker.[^moved]

| Topic | AmigaOS 3.x | AmigaOS 4 |
|---|---|---|
| Classes, inheritance, `NewObject()`, `SetGadgetAttrs()` | V36, V39 | The same |
| Dispatcher | Registers `A0`, `A2`, `A1` | `uint32 f(Class *, Object *, Msg)` |
| `DoMethod()`, `DoSuperMethod()`, `CoerceMethod()`, `SetSuperAttrs()` | Functions of amiga.lib | `IIntuition->IDoMethod()`, `IDoSuperMethod()`, `ICoerceMethod()`, `ISetSuperAttrs()` (V50) |
| Loading a class | `OpenLibrary()` and `XYZ_GetClass()` | `OpenClass()`, `CloseClass()` (V50) |
| Redrawing after an attribute change | `ObtainGIRPort()`, build a `gpRender` message, `ReleaseGIRPort()` | `DoRender()` (V50) |
| Refresh without flicker | erase, then draw | `GM_EXTENT` (V51), `IM_EXTENT` |
| Wheel, help text, menu of a gadget | none | `GM_HANDLESCROLL` (V52), `GM_QUERY` (V53), `GM_MENUPICK` (V54) |

---

## How a Method Is Called

```mermaid
sequenceDiagram
    participant P as Program
    participant I as Intuition
    participant C as Class dispatcher
    participant S as Superclass
    P->>I: SetGadgetAttrs(gadget, window, tags)
    I->>I: build GadgetInfo, arbitration
    I->>C: OM_SET with ops_GInfo
    C->>S: IDoSuperMethodA()
    S-->>C: result
    C->>I: DoRender(object, ginfo)
    I->>C: GM_RENDER with RastPort
    C-->>I: gadget is drawn
    I-->>C: DoRender() returns
    C-->>I: result of OM_SET
    I-->>P: result
```

1. A class is a `struct IClass` that starts with a `struct Hook`, the dispatcher.
2. Each object remembers its class in the 12 bytes **before** the object pointer (`struct _Object`). Hence a gadget object is a valid `struct Gadget *`.
3. The method number selects the case. What the class does not know goes to the superclass, unchanged, and the result of the superclass is returned.
4. `INST_DATA(cl, o)` adds the offset of your data, which lies behind the data of all superclasses. For a direct subclass of gadgetclass it was 112 bytes, for one of imageclass 20.

<img src="assets/boopsi_object_memory.svg" width="960" alt="Memory of two objects: a 12-byte header with the class pointer lies before the object pointer; the data of the superclasses begin at offset 0, the own data of a gadget class at offset 112 and of an image class at offset 20">

*The object pointer points past the header, so the class pointer lies before it. Take the offset of your data from `INST_DATA()`, never as a constant.*[^memory]

```c sdk=intuition/classes.h
typedef struct IClass
{
    struct Hook    cl_Dispatcher;    /* Class dispatcher */
    ULONG          cl_Reserved;      /* Must be 0  */
    struct IClass *cl_Super;         /* Pointer to superclass */
    ClassID        cl_ID;            /* Class ID */

    UWORD          cl_InstOffset;    /* Offset of instance data */
    UWORD          cl_InstSize;      /* Size of instance data */

    ULONG          cl_UserData;      /* Class global data */
    ULONG          cl_SubclassCount; /* Number of subclasses */
    ULONG          cl_ObjectCount;   /* Number of objects */
    ULONG          cl_Flags;

} Class;
```

The BOOPSI structures use 2-byte packing, a heritage of the 68k: `sizeof(struct GadgetInfo)` is 58, `sizeof(Class)` is 52. Include the SDK headers. Copying the declarations without their `#pragma pack(2)` gives wrong offsets, without a warning.

### Never Call h_Entry Yourself

`h_Entry` may point to PowerPC or to 68k code; `CallHookPkt()` and the `IDoMethod()` family find out which. The classes built into Intuition still show a **68k-callable** address there, the same for all of them, and keep the native function in `h_SubEntry`. A disk class such as button.gadget has a native `h_Entry`.[^entry]

With a built-in superclass, a call through a C function pointer would make the processor execute 68k code; see [Function Pointers From Both Worlds](../04_executables/petunia_68k.md#function-pointers-from-both-worlds).

### Two Ways to Call a Method

| Function | Passes a `GadgetInfo` | For |
|---|---|---|
| `IDoMethod()` | no | Objects that are not gadgets: windows, menus, models. Gadgets not in a window |
| `DoGadgetMethod()` | yes, and arbitrates with Intuition | Gadgets in an open window |

`DoGadgetMethod()` writes the pointer to the `GadgetInfo` into the message: into the **second** longword, or the third for `OM_NEW`, `OM_SET`, `OM_NOTIFY` and `OM_UPDATE`. A gadget method of your own must therefore reserve that place, or the call overwrites your first argument.[^domethod]

---

## Which Task Runs Your Method

A test class recorded the current task in each call, while its program opened a window, changed an attribute, called `SizeWindow()` and received a click:[^tasks]

| Event | Normal window | window.class, `LAYOUT_DeferLayout` TRUE | the same, FALSE |
|---|---|---|---|
| Open, refresh, set attribute | `OM_SET`, `GM_RENDER`: application | `GM_DOMAIN`, `GM_LAYOUT`, `GM_EXTENT`, `GM_RENDER`: application | the same: application |
| Resize | `GM_EXTENT`, `GM_RENDER`: **input.device** | `GM_LAYOUT`: **input.device**; `GM_EXTENT`, `GM_RENDER`: application, inside `WM_HANDLEINPUT` | `GM_LAYOUT`, `GM_EXTENT`, `GM_RENDER`: **input.device** |
| Click | `GM_HITTEST`, `GM_GOACTIVE`, `GM_HANDLEINPUT`, `GM_GOINACTIVE` and the redraws: **input.device** | the same: **input.device** | the same: **input.device** |

The diagram shows the two lower rows. Only one arrow leaves the task of input.device: with a deferred layout the drawing moves to the application, `GM_LAYOUT` does not.

```mermaid
flowchart LR
    subgraph ID["input.device task, priority 20"]
        R(["Window is resized"])
        N["GM_EXTENT, GM_RENDER"]
        F["GM_LAYOUT, GM_EXTENT,<br/>GM_RENDER"]
        D["GM_LAYOUT"]
        R -->|"normal window"| N
        R -->|"window.class,<br/>DeferLayout FALSE"| F
        R -->|"window.class,<br/>DeferLayout TRUE"| D
        C(["Gadget is clicked"]) --> H["GM_HITTEST"] --> A["GM_GOACTIVE,<br/>GM_HANDLEINPUT,<br/>GM_GOINACTIVE,<br/>with redraws"]
    end
    subgraph AP["Application task"]
        W["WM_HANDLEINPUT:<br/>GM_EXTENT, GM_RENDER"]
    end
    D -->|"drawing deferred"| W
```

The task of input.device has priority 20. While your method runs there, no mouse and no keyboard event is processed for the whole system.

The autodoc of layout.gadget says that deferring moves `GM_LAYOUT` to the application too. The measurement shows it in input.device. Follow the measurement: treat `GM_LAYOUT` as unsafe for DOS calls. Deferring works only in smart refresh windows (`WA_SmartRefresh`), and a program without window.class must handle the notifications `LAYOUT_RequestLayout` and `LAYOUT_RequestRefresh` itself.[^defer]

### What This Forbids

In `GM_LAYOUT`, `GM_RENDER` and all input methods there is no DOS, no `printf()`, no `Wait()` and no requester. input.device runs as a task, not as a process, so DOS calls and C library functions that rely on per-process data are not allowed there. Load pictures and fonts in `OM_NEW`.

A semaphore that your program holds during long work and that `GM_RENDER` wants stops the user interface. Copy the data that is needed for drawing into the instance. But remember that two tasks can now change the instance data: `SetGadgetAttrs()` arbitrates, writing into the instance from outside does not.

---

## Methods of a Gadget Class

| Method | Handle it when | Return |
|---|---|---|
| `OM_NEW` | always | the object from the superclass, or 0 after releasing everything |
| `OM_DISPOSE` | `OM_NEW` allocated something | result of the superclass, called **last** |
| `OM_SET`, `OM_UPDATE` | there are attributes | not 0 if the caller has to refresh |
| `OM_GET` | attributes can be read | 1 if known |
| `GM_DOMAIN` | the class is used in layouts | 1. Without it the layout has no minimum size to work with |
| `GM_RENDER` | always | — |
| `GM_EXTENT` | the drawing covers the whole box | `GMR_FULLHBOX` |
| `GM_HITTEST` | the shape is not a rectangle; gadgetclass itself answers `GMR_GADGETHIT` | `GMR_GADGETHIT` or 0 |
| `GM_GOACTIVE`, `GM_HANDLEINPUT`, `GM_GOINACTIVE` | the user can operate it | `GMR_MEACTIVE`, or `GMR_NOREUSE` with `GMR_VERIFY` |

`GM_EXTENT` (V51) tells Intuition which pixels the gadget will certainly redraw. Intuition then skips erasing them, and resizing does not flicker. The rule is strict: answer only if the object is of exactly your class, or if `GPEF_ALLOWSUPER` is set. A subclass might draw less than you promise.[^methods]

---

## Example: A Meter

A bar that shows a value from 0 to 100 and can be dragged. The class is private, so it needs no registered name. Links with `-lauto`.

```c
#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/graphics.h>
#include <proto/intuition.h>
#include <proto/utility.h>
#include <classes/window.h>
#include <devices/inputevent.h>
#include <gadgets/layout.h>
#include <intuition/cghooks.h>
#include <intuition/gadgetclass.h>
#include <intuition/icclass.h>
#include <stdio.h>

#define METER_Level (TAG_USER + 0x1234)     /* 0 to 100; private class, private tag */

struct Meter { int32 level; };              /* instance data */

static int32 clamp(int32 v) { return v < 0 ? 0 : v > 100 ? 100 : v; }

static void render(Class *cl, Object *o, struct gpRender *msg)
{
    struct Meter *m = INST_DATA(cl, o);
    struct Gadget *g = (struct Gadget *)o;
    struct RastPort *rp = msg->gpr_RPort;
    const UWORD *pens = msg->gpr_GInfo->gi_DrInfo->dri_Pens;
    int32 x2 = g->LeftEdge + g->Width - 1, y2 = g->TopEdge + g->Height - 1;
    int32 split = g->LeftEdge + m->level * g->Width / 100;

    IGraphics->SetDrMd(rp, JAM1);
    if (split > g->LeftEdge) {
        IGraphics->SetAPen(rp, pens[FILLPEN]);
        IGraphics->RectFill(rp, g->LeftEdge, g->TopEdge, split - 1, y2);
    }
    if (split <= x2) {
        IGraphics->SetAPen(rp, pens[BACKGROUNDPEN]);
        IGraphics->RectFill(rp, split, g->TopEdge, x2, y2);
    }
}

/* TRUE when the level changed. */
static BOOL set_level(Class *cl, Object *o, struct TagItem *tags)
{
    struct Meter *m = INST_DATA(cl, o);
    int32 old = m->level;

    m->level = clamp((int32)IUtility->GetTagData(METER_Level, old, tags));
    return m->level != old;
}

/* Runs in the task of input.device: no DOS, no printf(), no waiting. */
static uint32 input(Class *cl, Object *o, struct gpInput *msg)
{
    struct Meter *m = INST_DATA(cl, o);
    struct Gadget *g = (struct Gadget *)o;
    struct InputEvent *ev = msg->gpi_IEvent;
    int32 level = clamp(msg->gpi_Mouse.X * 100 / g->Width);
    BOOL up = ev != NULL && ev->ie_Class == IECLASS_RAWMOUSE && ev->ie_Code == SELECTUP;

    if (level != m->level) {
        struct TagItem tags[] = {
            { GA_ID, g->GadgetID }, { METER_Level, level }, { TAG_DONE, 0 } };

        m->level = level;
        IIntuition->DoRender(o, msg->gpi_GInfo, GREDRAW_UPDATE);
        IIntuition->IDoSuperMethod(cl, o, OM_NOTIFY, tags, msg->gpi_GInfo,
                                   up ? 0 : OPUF_INTERIM);
    }
    if (up) {
        *msg->gpi_Termination = level;          /* becomes the message code */
        return GMR_NOREUSE | GMR_VERIFY;
    }
    return GMR_MEACTIVE;
}

static uint32 meter_dispatcher(Class *cl, Object *o, Msg msg)
{
    switch (msg->MethodID) {
    case OM_NEW: {
        Object *obj = (Object *)IIntuition->IDoSuperMethodA(cl, o, msg);
        if (obj != NULL) {
            ((struct Meter *)INST_DATA(cl, obj))->level = 0;
            set_level(cl, obj, ((struct opSet *)msg)->ops_AttrList);
        }
        return (uint32)obj;
    }
    case OM_SET:
    case OM_UPDATE: {
        struct opSet *ops = (struct opSet *)msg;
        uint32 result = IIntuition->IDoSuperMethodA(cl, o, msg);

        if (set_level(cl, o, ops->ops_AttrList)) {
            if (ops->ops_GInfo != NULL && OCLASS(o) == cl)
                IIntuition->DoRender(o, ops->ops_GInfo, GREDRAW_UPDATE);
            else
                result = 1;                     /* the caller should refresh */
        }
        return result;
    }
    case OM_GET: {
        struct opGet *get = (struct opGet *)msg;
        if (get->opg_AttrID != METER_Level) break;
        *get->opg_Storage = ((struct Meter *)INST_DATA(cl, o))->level;
        return 1;
    }
    case GM_DOMAIN: {
        struct gpDomain *d = (struct gpDomain *)msg;
        BOOL max = d->gpd_Which == GDOMAIN_MAXIMUM;

        d->gpd_Domain.Left = d->gpd_Domain.Top = 0;
        d->gpd_Domain.Width = max ? 16383 : 100;
        d->gpd_Domain.Height = max ? 16383 : d->gpd_RPort->TxHeight + 6;
        return 1;
    }
    case GM_EXTENT:                 /* render() fills every pixel; a subclass may not */
        if (OCLASS(o) != cl && !(((struct gpExtent *)msg)->gpe_Flags & GPEF_ALLOWSUPER))
            return GMR_INVALID;
        return GMR_FULLHBOX;
    case GM_RENDER:
        render(cl, o, (struct gpRender *)msg);
        return 1;
    case GM_HITTEST:
        return GMR_GADGETHIT;
    case GM_GOACTIVE:
        if (((struct gpInput *)msg)->gpi_IEvent == NULL) return GMR_NOREUSE;
        return input(cl, o, (struct gpInput *)msg);
    case GM_HANDLEINPUT:
        return input(cl, o, (struct gpInput *)msg);
    }
    return IIntuition->IDoSuperMethodA(cl, o, msg);
}

int main(void)
{
    Class *meter_cl, *window_cl, *layout_cl;
    struct ClassLibrary *wlib = IIntuition->OpenClass("window.class", 53, &window_cl);
    struct ClassLibrary *llib = IIntuition->OpenClass("gadgets/layout.gadget", 53, &layout_cl);
    int rc = RETURN_FAIL;

    meter_cl = IIntuition->MakeClass(NULL, "gadgetclass", NULL, sizeof(struct Meter), 0);
    if (meter_cl != NULL) meter_cl->cl_Dispatcher.h_Entry = (HOOKFUNC)meter_dispatcher;

    if (wlib != NULL && llib != NULL && meter_cl != NULL) {
        Object *meter = IIntuition->NewObject(meter_cl, NULL,
            GA_ID, 1, GA_RelVerify, TRUE, METER_Level, 30, TAG_DONE);
        Object *root = meter == NULL ? NULL : IIntuition->NewObject(layout_cl, NULL,
            LAYOUT_SpaceOuter, TRUE, LAYOUT_DeferLayout, TRUE,
            LAYOUT_AddChild, meter, TAG_DONE);
        Object *win_obj = root == NULL ? NULL : IIntuition->NewObject(window_cl, NULL,
            WA_Title, "Meter", WA_CloseGadget, TRUE, WA_DragBar, TRUE,
            WA_SizeGadget, TRUE, WA_DepthGadget, TRUE, WA_Activate, TRUE,
            WA_IDCMP, IDCMP_GADGETUP, WINDOW_Position, WPOS_CENTERSCREEN,
            WINDOW_Layout, root, TAG_DONE);
        struct Window *win = win_obj == NULL ? NULL
            : (struct Window *)IIntuition->IDoMethod(win_obj, WM_OPEN);

        while (win != NULL) {
            uint32 mask = 0, result;
            int16 code;

            IIntuition->GetAttr(WINDOW_SigMask, win_obj, &mask);
            if (IExec->Wait(mask | SIGBREAKF_CTRL_C) & SIGBREAKF_CTRL_C) break;
            while ((result = IIntuition->IDoMethod(win_obj, WM_HANDLEINPUT, &code))
                   != WMHI_LASTMSG) {
                if ((result & WMHI_CLASSMASK) == WMHI_GADGETUP)
                    printf("level %d\n", code);
                if ((result & WMHI_CLASSMASK) == WMHI_CLOSEWINDOW) win = NULL;
            }
        }
        /* Closes the window, frees root and meter. Without a window object, root is
         * still ours, and the class cannot be freed while the meter exists. */
        IIntuition->DisposeObject(win_obj != NULL ? win_obj : root);
        rc = win_obj != NULL ? RETURN_OK : RETURN_FAIL;
    }
    if (meter_cl != NULL) IIntuition->FreeClass(meter_cl);  /* after all objects */
    IIntuition->CloseClass(llib);
    IIntuition->CloseClass(wlib);
    return rc;
}
```

The gadget opens at 100 × 22 pixels, the size from `GM_DOMAIN`, and grows with the window. Dragging to 80 percent of its width prints:[^example]

```text
level 80
```

The example leaves out the disabled state (`GFLG_DISABLED`, draw with `EmbossDisableRect()`), the keyboard (`GM_KEYTEST`, `GM_KEYGOACTIVE` and `GM_KEYGOINACTIVE`), and restoring the old value when the right mouse button cancels the drag.

---

## Private, Public, on Disk

| Form | Made with | Use |
|---|---|---|
| Private | `MakeClass(NULL, ...)`, create objects with the pointer | One program |
| Public | `MakeClass("name.gadget", ...)`, `AddClass()` | A class shared while the program runs. The name must be unique in the system |
| On disk | An AmigaOS library in `SYS:Classes/` whose base is `struct ClassLibrary` | Several programs, `OpenClass()` |

A class on disk is a library with the usual [life cycle and interface](../04_executables/writing_a_library.md). It fills `cl_Class` in its base, and `OpenClass()` returns the pointer from there. The SDK contains no example of a gadget class library; the closest is a datatype class in `Examples/AHI/Low-level/PTdatatype`.[^disk]

`FreeClass()` fails while objects or subclasses exist, but a public class disappears from the list even then. If it returns FALSE, the code must stay in memory.

### When to Write a Class

Often you do not need one:

| Situation | Better |
|---|---|
| Own picture, no input | space.gadget with `SPACE_RenderHook`, or draw into its box |
| Existing gadget with a small difference | Subclass of the disk class; get the class pointer from `OpenClass()` |
| New behavior in several places | Own class |
| Fast animation or video | No gadget: draw into the area of a space.gadget from your own loop |

---

## Pitfalls

### A 68k Dispatcher Declaration

```c fragment
/* Fragment: wrong. Hook order: object second, message third, but swapped here. */
static uint32 dispatcher(Class *cl, Msg msg, Object *o);
```

A normal hook function has the order hook, object, message. The dispatcher follows it: class, object, message. The cast to `HOOKFUNC` hides any mistake from the compiler.

### Drawing With the Wrong RastPort

`GadgetInfo` contains `gi_RastPort`, and the autodoc forbids drawing with it. In `GM_RENDER` use `gpr_RPort`. Elsewhere call `DoRender()`, which obtains the right one and calls your `GM_RENDER`. Applications use `RefreshGList()` instead.[^rastport]

### Building a Varargs Message

```c fragment
/* Fragment: wrong on PowerPC. The arguments are not in memory in this form. */
uint32 MyDoMethod(Object *o, uint32 method, ...)
{
    return IIntuition->IDoMethodA(o, (Msg)&method);
}
```

The 68k stub worked because all arguments were on the stack. On the PowerPC they are in registers. Use `IDoMethod()`, or declare the function with `VARARGS68K`; see [Variable Arguments](../04_executables/ppc_abi.md#variable-arguments).

### Pushing Pointers Through 16 Bits

`gpi_Termination` becomes the 16-bit `Code` of the message. Larger results need `OM_NOTIFY` or `GetAttr()`.

### Unknown Methods Treated as Errors

Classes receive methods that no header names. Our test class saw the numbers `0x54007`, `0x5400A` and `0x5400F` from layout.gadget. Pass everything unknown to the superclass. A dispatcher with `default: return 0` breaks with the next class version.

---

## References

- SDK 54.25: `intuition/classes.h`, `intuition/classusr.h`, `intuition/gadgetclass.h`, `intuition/imageclass.h`, `intuition/cghooks.h`, `interfaces/intuition.h`
- SDK autodocs: `intuition.doc` (section `--boopsi--`, `MakeClass`, `DoGadgetMethodA`, `DoRender`), `gadget_gc.doc`, `image_ic.doc`, `layout_gc.doc`
- SDK examples: `GUI/ContextMenus/ContextMenuGadget.c`, a small gadget class

## See Also

- [ReAction Basics](reaction_basics.md)
- [ReAction Class Catalog](reaction_class_catalog.md)
- [Intuition in AmigaOS 4](intuition_os4.md)
- [PowerPC ABI](../04_executables/ppc_abi.md)
- [68k Code and Petunia](../04_executables/petunia_68k.md)
- [Writing a Library](../04_executables/writing_a_library.md)

[^dispatcher]: The hook registers of the 68k are in `asl.doc`, the order of the arguments in the section `--boopsi--` of `intuition.doc`.
[^moved]: `intuition.doc`, `gadget_gc.doc` and `intuition/gadgetclass.h`.
[^memory]: Header from `intuition/classes.h`; the offsets are `cl_InstOffset` of direct subclasses of gadgetclass and imageclass, read with intuition.library 54.26 on the emulated X5000, like the sizes below.
[^entry]: Read from the class structures of the running system; `IsNative()` returned 0 for the address in the built-in classes.
[^domethod]: Documented in `intuition.doc/DoGadgetMethodA`.
[^tasks]: Emulated X5000, intuition.library 54.26, layout.gadget 54.2, window.class 54.7. The first two rows are the same with 54.28, 54.8 and 54.14.
[^defer]: `layout_gc.doc`. That input.device is a task was read from the task list.
[^methods]: `gadget_gc.doc`, for the rule its section `GM_EXTENT`. The answer of gadgetclass to `GM_HITTEST` was tested.
[^example]: Run on the emulated X5000 with injected events. The window was enlarged until the gadget had 300 × 62 pixels. `GetAttr()` returned 80 as well, and `SetGadgetAttrs()` with 65 redrew the bar.
[^disk]: `intuition/classes.h`; the rules for freeing are in `intuition.doc/FreeClass`.
[^rastport]: Documented in `gadget_gc.doc`.
