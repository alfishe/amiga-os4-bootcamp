[← Home](../README.md) · [Libraries](README.md)

# DataTypes — Loading Files by Content, Pixels and Alpha, Sound

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; picture.datatype 53.7 and 53.10 behave differently, and sound depends on whether the classes come from AmigaOS or from Enhancer Software

## Overview

*Datatypes* let a program load a picture, a sound or another file without knowing its format. The program names the file, datatypes.library looks at the content, finds the matching decoder, and returns an object that every program uses in the same way. If the user installs a decoder for a new format, all programs that use datatypes can read it, without an update.

The idea is from AmigaOS 3.0. Before it, each paint program and each viewer brought its own loaders. The interface has stayed the same: all 15 functions of 3.1 and all 8 of 3.5/3.9 exist under their names, and 8 methods are new ([API Coverage](../15_references/os3_api_coverage.md)). What OS 4 added is in the decoders, for example alpha (V52.3) and samples of 16 and 32 bits (V53.2).

Datatypes are the right tool when a program shall open any format for which the user has installed a decoder. For full control over one format link its library instead.

Two things spoil the result for a modern program, so know them before you start. The first is an old default. Without further tags a true-color picture becomes a *planar* bitmap with 8 planes, the 256-color format of the 1990s; `PDTA_DestMode, PMODE_V43` changes that.

The second concerns transparency. A program that opens a PNG file with an alpha channel, takes the finished bitmap from the object and draws it, can get black corners where the picture is transparent. The file is right, the decoder is right, and `PDTA_AlphaChannel` says TRUE. But the bitmap comes out of the *layout* step, which prepares the picture for a screen, and layout may already have blended it with a background. Read the pixels one step earlier, and the alpha channel is [safe](#way-1-read-the-pixels).

The objects are built with BOOPSI, the object system of intuition.library, which is explained in [BOOPSI on PowerPC](../08_gui/boopsi_on_ppc.md). To load a picture, you only need to know that an object has attributes and methods.

---

## Basic Use

```c fragment
struct BitMapHeader *bmh = NULL;
Object *o = IDataTypes->NewDTObject("picture.png",
    DTA_SourceType, DTST_FILE,
    DTA_GroupID,    GID_PICTURE,        /* accept pictures only */
    PDTA_DestMode,  PMODE_V43,          /* true color, not 8 planes */
    TAG_DONE);

if (o != NULL) {                        /* NULL: the reason is in IoErr() */
    IDataTypes->GetDTAttrs(o, PDTA_BitMapHeader, &bmh, TAG_DONE);
    if (bmh != NULL)
        printf("%u x %u\n", bmh->bmh_Width, bmh->bmh_Height);
    /* ... read the pixels, or show the object in a window ... */
    IDataTypes->DisposeDTObject(o);
}
```

It is an excerpt. [Example 1](#example-1-any-picture-file-as-an-argb-bitmap) is a complete program that returns the picture as a bitmap.

### When to Use Datatypes, and When Not

| Situation | Choice |
|---|---|
| Show any file of the user in a window | datatype object as a gadget |
| Pictures for compositing or textures | `PDTM_READPIXELARRAY`, as in example 1 |
| Images of a ReAction window | `bitmap.image`, which uses datatypes itself |
| One known format, control over errors and metadata | libpng, libjpeg and similar |
| Very large pictures | a decoder of your own: the object holds all pixels, and your process waits |
| Files from an untrusted source | the decoder runs in your address space with your rights; no isolation |

---

## The Parts

```mermaid
flowchart TB
    F["File, clipboard or memory block"] --> L["datatypes.library: compares with the descriptors"]
    D["DEVS:DataTypes/PNG, JPEG, ...: descriptors"] -->|"AddDataTypes at boot"| L
    L -->|"base name png"| C["datatypes/png.datatype: decoder class"]
    C -->|"superclass"| P["picture.datatype: pixels, scaling, layout, saving"]
    P -->|"superclass"| B["datatypesclass"]
    B -->|"superclass"| G["gadgetclass of Intuition"]
    P --> A["Your program: read pixels, or add the object to a window"]
```

A **descriptor** says how to recognize a format and which class handles it. The files in `DEVS:DataTypes` are loaded by `C:AddDataTypes` in the `Startup-Sequence`.

A **class** is a shared library with one job: return a class for BOOPSI. Its `main` interface has the single method `ObtainEngine()`. Above the decoder classes stand the **group classes** (`picture`, `sound`, `text`, `animation`), each the common superclass of a kind of data, which do everything that is not decoding.

Follow the chain upwards from `png.datatype` and you pass `picture.datatype` and `datatypesclass` and arrive at `gadgetclass`. For sound it is `wav.datatype`, `sound.datatype`, `datatypesclass` and so on. Every loaded picture **is a gadget**.[^chain]

---

## How a File Is Recognized

The descriptor is a file in the Interchange File Format (IFF) of type `DTYP`. Its chunk `DTHD` holds this header:

```c sdk=datatypes/datatypes.h
struct DataTypeHeader
{
    STRPTR  dth_Name;     /* Descriptive name of the data type */
    STRPTR  dth_BaseName; /* Base name of the data type */
    STRPTR  dth_Pattern;  /* Match pattern for file name. */
    WORD *  dth_Mask;     /* Comparision mask */
    ULONG   dth_GroupID;  /* Group that the DataType is in */
    ULONG   dth_ID;       /* ID for DataType (same as IFF FORM type) */
    WORD    dth_MaskLen;  /* Length of comparision mask */
    WORD    dth_Pad;      /* Unused at present (must be 0) */
    UWORD   dth_Flags;    /* Flags */
    UWORD   dth_Priority; /* Priority */
};
```

1. The library determines the basic type: binary, ASCII, IFF, or other (directories).
2. It tries the descriptors in this order: with a function and nothing else, with a function and a mask or pattern, without a function. Within a group the higher priority and then the longer mask come first. The mask covers the first 64 bytes at most.
3. If nothing matches, one of the built-in types is the answer: `ascii`, `binary`, `iff` or `directory`.

```mermaid
flowchart TD
    F["File, clipboard or memory block"] --> B["Basic type: binary, ASCII, IFF or other"]
    B --> G1["Group 1: descriptors with a function and nothing else"]
    G1 -->|"none matches"| G2["Group 2: descriptors with a function and a mask or pattern"]
    G2 -->|"none matches"| G3["Group 3: descriptors without a function"]
    G3 -->|"none matches"| BI["Built-in type:<br/>ascii, binary, iff or directory"]
    G1 -->|"match"| T["Type, for example PNG:<br/>group pict, base name png"]
    G2 -->|"match"| T
    G3 -->|"match"| T
    T --> C["Class datatypes/png.datatype"]
```

*Inside each of the three groups the descriptor with the higher priority is asked first, then the one with the longer mask.*

A system has around twenty types, for example these:[^recognition]

| Type | Group | Pattern | Mask | Own code |
|---|---|---|---|---|
| PNG | `pict` | `#?` | 8 bytes, the PNG signature | no |
| JPEG | `pict` | `#?` | none | yes, 4664 bytes ELF |
| WAVE | `soun` | `#?` | 12 bytes | no |
| AmigaOS Icon | `pict` | `#?.info` | none | no |
| MOD | `soun` | `#?.(mod\|s3m\|xm\|it)` | none | no |
| HTML | `docu` | `#?` | none | yes, **68k HUNK code** |

The content decides for most formats, so a PNG file without `.png` is recognized. Icons and modules are recognized by name only. The list depends on what the user has installed, so a program should not promise a fixed set of formats.

The last column is about code inside the descriptor. If a mask is not enough, the chunk `DTCD` holds a complete executable, called with a `struct DTHookContext`. Seven of the 18 descriptors on our system have one, and the one for HTML is still in the 68k HUNK format. Both processors work. For native code the context has additional fields: opened interfaces (V50) and `dthc_ExData` (V54), and `dthc_FIB` is deprecated.

---

## From File to Pixels

`NewDTObject()` runs all of this in your process, with your priority, and returns when the picture is decoded:

1. Recognition, or a check of the group you demand with `DTA_GroupID`.
2. `OpenLibrary()` for the class. This can be the slow part: in the emulator the first JPEG took 33 ms, including the load of a 167 KB library, and a 125 × 125 PNG, whose class was in memory, 2 to 4 ms.
3. `OM_NEW` of the decoder: fill in the `BitMapHeader`, set the colors, send lines with `PDTM_WRITEPIXELARRAY`.

After that the pixels are inside the object in the format of the file. Now there are two ways out, and only one of them is safe for alpha:

```mermaid
flowchart TD
    N["NewDTObject()<br/>with PDTA_DestMode, PMODE_V43"] --> R["recognition, check of the group"]
    R --> O["OpenLibrary() of the class"]
    O --> D["OM_NEW: the decoder sends its lines"]
    D --> X["pixels in the object,<br/>alpha intact"]
    X -->|"way 1"| P["PDTM_READPIXELARRAY"]
    P --> A["your own ARGB buffer,<br/>alpha intact"]
    A --> C["bitmap for CompositeTags(),<br/>texture, own drawing"]
    X -->|"way 2"| L["layout: GM_LAYOUT<br/>or DTM_PROCLAYOUT"]
    L --> B["PDTA_DestBitMap: may already be blended,<br/>depends on version and screen"]
    B --> W["DrawDTObject(), or<br/>gadget in a window"]
```

### Way 1: Read the Pixels

`PDTM_READPIXELARRAY` copies a rectangle in the format you ask for: `PBPAFMT_RGB`, `PBPAFMT_RGBA`, `PBPAFMT_ARGB`, `PBPAFMT_LUT8`, `PBPAFMT_GREY8`. No layout, no screen and no window are needed, and **alpha is intact**. Set `PDTA_DestMode, PMODE_V43`; the autodoc requires it for this method, although version 53.7 also answers without it. This is the way for textures, compositing, icons and every program with its own drawing.[^readpixel]

### Way 2: Layout

`GM_LAYOUT`, or `DTM_PROCLAYOUT` in your own process, makes a bitmap for the screen, available as `PDTA_DestBitMap`. This happens automatically when the object is in a window. Two pixels of a transparent PNG show what it does in picture.datatype 53.7:[^layout]

| Pixel of the test picture | corner, transparent | edge, almost opaque |
|---|---|---|
| in the file, `PDTM_READPIXELARRAY` with ARGB | `00000000` | `F9F3B3B3` |
| `PDTA_DestBitMap` after `DTM_PROCLAYOUT` | `FF000000` | `FFEDAEAE` |
| `DrawDTObject()` into a blue window | `FF000000` | `FFEDAEAE` |
| object as a gadget in a window | `FFCFCFCF` | `FFF2B4B4` |

In a window the background is the window color, here gray `CFCFCF`, and not what was drawn in the window before. Outside a window it is black. In both cases the result is opaque, and the alpha channel cannot be recovered from it.

picture.datatype 53.10 behaves differently, and the pixel format of the screen decides:

| System, format of the screen | `PDTA_DestBitMap` without `PDTA_Screen` | with `PDTA_Screen` |
|---|---|---|
| X5000, 32-bit ARGB | alpha intact | alpha intact |
| Pegasos II, 24-bit | ARGB bitmap, alpha intact | 24-bit bitmap, blended with black |
| Sam460ex, 16-bit | not a true-color bitmap, no usable pixels | 16-bit bitmap, blended with black |

As a gadget in a window, the picture stood on the gray of the window on the X5000, and on black on the other two. With an ARGB screen, `DrawDTObject()` in this version even wrote the pixel `00000000` into the window instead of blending it.

<img src="assets/transparent_pixel_layout.svg" width="900" alt="Swatches of one transparent corner pixel. Version 53.7: transparent in the file, opaque black in the bitmap of the layout and after DrawDTObject(), opaque gray in a gadget. Version 53.10: alpha intact on the X5000, blended with black on the Pegasos II and the Sam460ex when PDTA_Screen is given, no usable pixels on the Sam460ex without it">

*One transparent pixel, and what becomes of it by version, screen and way. Only the pixel read from the object is the same everywhere.*

A program that needs alpha must not depend on any of this: read the pixels.

### The Default `PMODE_V42`

`PDTA_DestMode` decides what layout may produce, and the default is `PMODE_V42`. For the same 32-bit PNG that means:[^destmode]

| `PDTA_DestMode` | Bitmap after layout | Reported depth of the object | Layout time, emulated |
|---|---|---|---|
| `PMODE_V42`, default | planar, 8 planes | 8 | 5.7 ms |
| `PMODE_V43` | 32-bit ARGB | 32 | 0.6 to 2.0 ms |

Set `PMODE_V43` in every new program. It only promises that you do not look at the memory layout of the bitmap.

---

## Example 1: Any Picture File as an ARGB Bitmap

`load_argb()` returns a bitmap with alpha, ready for [`CompositeTags()`](../06_graphics/compositing.md). The libraries are opened by `-lauto`.

```c
#include <stdio.h>

#include <datatypes/datatypes.h>
#include <datatypes/datatypesclass.h>
#include <datatypes/pictureclass.h>
#include <dos/dos.h>
#include <graphics/blitattr.h>
#include <graphics/gfx.h>
#include <proto/datatypes.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <proto/graphics.h>
#include <proto/intuition.h>

/* Load any picture file into an ARGB bitmap that keeps its alpha channel.
   NULL on failure, reason in IoErr().  Release with FreeBitMap(). */
static struct BitMap *load_argb(CONST_STRPTR name, uint32 *width,
                                uint32 *height, uint32 *has_alpha)
{
    struct BitMapHeader *bmh = NULL;
    struct BitMap *bm = NULL;
    uint32 *pixels = NULL;
    int32 err = ERROR_NO_FREE_STORE;
    Object *o;

    o = IDataTypes->NewDTObject((APTR)name,
        DTA_SourceType, DTST_FILE,
        DTA_GroupID,    GID_PICTURE,    /* refuse text, sound, ... */
        PDTA_DestMode,  PMODE_V43,      /* required by PDTM_READPIXELARRAY */
        PDTA_Remap,     FALSE,
        TAG_DONE);
    if (o == NULL)
        return NULL;                    /* IoErr() is set */

    *has_alpha = FALSE;
    IDataTypes->GetDTAttrs(o, PDTA_BitMapHeader, &bmh,
                           PDTA_AlphaChannel, has_alpha, TAG_DONE);
    /* The last test keeps w * h * 4 inside 32 bits: both sizes come from the file */
    if (bmh != NULL && bmh->bmh_Width != 0 && bmh->bmh_Height != 0 &&
        bmh->bmh_Height <= 0x7FFFFFFF / 4 / bmh->bmh_Width) {
        uint32 w = bmh->bmh_Width, h = bmh->bmh_Height;

        pixels = IExec->AllocVecTags(w * h * 4, AVT_Type, MEMF_PRIVATE, TAG_DONE);
        bm = IGraphics->AllocBitMapTags(w, h, 32,
            BMATags_PixelFormat, PIXF_A8R8G8B8, TAG_DONE);
        if (pixels != NULL && bm != NULL) {
            err = DTERROR_INVALID_DATA;
            if (IIntuition->IDoMethod(o, PDTM_READPIXELARRAY, pixels,
                                      PBPAFMT_ARGB, w * 4, 0, 0, w, h) != 0
                && IGraphics->BltBitMapTags(
                       BLITA_SrcType,        BLITT_ARGB32,
                       BLITA_Source,         pixels,
                       BLITA_SrcBytesPerRow, w * 4,
                       BLITA_Dest,           bm,
                       BLITA_Width,          w,
                       BLITA_Height,         h,
                       TAG_DONE) == -1) {
                err = 0;
                *width = w;
                *height = h;
            }
        }
    }
    IExec->FreeVec(pixels);
    IDataTypes->DisposeDTObject(o);
    if (err != 0) {
        IGraphics->FreeBitMap(bm);
        IDOS->SetIoErr(err);
        return NULL;
    }
    return bm;
}

int main(int argc, char **argv)
{
    const char *name = argc > 1 ? argv[1] : "SYS:MUI/Demos/boing.png";
    uint32 w = 0, h = 0, alpha = 0, pixel = 0;
    struct RastPort rp;
    struct BitMap *bm = load_argb(name, &w, &h, &alpha);

    if (bm == NULL) {
        IDOS->PrintFault(IDOS->IoErr(), name);
        return RETURN_FAIL;
    }
    IGraphics->InitRastPort(&rp);
    rp.BitMap = bm;
    IGraphics->ReadPixelArray(&rp, w / 2, 0, (uint8 *)&pixel, 0, 0, 4,
                              PIXF_A8R8G8B8, 1, 1);
    printf("%lu x %lu, alpha %s, top center 0x%08lx\n",
           w, h, alpha ? "yes" : "no", pixel);
    IGraphics->FreeBitMap(bm);
    return RETURN_OK;
}
```

Called with a PNG and with a JPEG, it prints:[^example1]

```text
125 x 125, alpha yes, top center 0xf9f3b3b3
32 x 32, alpha no, top center 0xffe0e7ed
```

For pictures without alpha the class sets the alpha byte to 0xFF. With `S:Startup-Sequence` as argument `NewDTObject()` fails with `IoErr()` 212, `ERROR_OBJECT_WRONG_TYPE`. Without `DTA_GroupID` it would have returned a text object, and the first picture attribute would have read nonsense.

---

## Memory Source, Scaling, Saving

**A download needs no file.** `DTA_SourceType, DTST_MEMORY` with `DTA_SourceAddress` and `DTA_SourceSize` decodes a block of memory. A PNG block could be freed as soon as `NewDTObject()` had returned. A class that loads later, such as a streaming sound, may need the data longer.[^services]

**Scaling** comes free as well. `PDTM_SCALE` changes the pixels in the object, the header and the alpha channel follow, and `PDTA_ScaleQuality, 1` selects the better algorithm. The autodoc allows it only before the first layout.

**Saving** goes through `SaveDTObject()`: with `DTWM_IFF` it writes ILBM, with `DTWM_RAW` the format of the class, if it can write. A PNG with alpha came back with the same pixels both ways, 14 KB as PNG and 50 KB as ILBM. Whether other programs read alpha from the 32-bit ILBM was not tested.

`PDTM_OBTAINPIXELARRAY` promises direct access to the pixels. It is marked V54, and picture.datatype 53.7 and 53.10 return 0, so `PDTM_READPIXELARRAY` remains necessary as a fallback.

One thing you do not get is a check of the file. A PNG cut in half gave a valid object and no error. Datatypes tell you that a file was recognized, not that it is complete.

---

## The Object as a Gadget

`AddDTObject()` puts the object into a window. Layout then runs outside your process, and the object reports with `IDCMP_IDCMPUPDATE` messages if you set `ICA_TARGET, ICTARGET_IDCMP`. For a picture they arrive in this order:[^gadget]

| Message | Tags | Meaning |
|---|---|---|
| 1 | `DTA_Busy` 1 | layout starts, show a busy pointer |
| 2 | `DTA_Data` 0 | old data is invalid |
| 3 | `DTA_NominalVert`, `DTA_NominalHoriz`, `DTA_ErrorLevel`, `DTA_ErrorNumber`, `DTA_Title` | size and result |
| 4 | `DTA_Data`, positions and totals for scrollers, `DTA_Sync` 1, `DTA_Busy` 0 | finished |

At `DTA_Sync` call `RefreshDTObject()`. Without that call nothing appears. Remove the object with `RemoveDTObject()`, which waits for a running layout, before `DisposeDTObject()`.

```mermaid
sequenceDiagram
    participant P as Program
    participant D as datatypes.library
    participant O as Object, layout outside your process
    participant W as UserPort of the window
    P->>D: AddDTObject(window, ...), object has ICA_TARGET ICTARGET_IDCMP
    D->>O: layout starts
    O->>W: message 1: DTA_Busy 1
    O->>W: message 2: DTA_Data 0
    O->>W: message 3: size, error level and number, title
    O->>W: message 4: DTA_Data, DTA_Sync 1, DTA_Busy 0
    P->>W: GetMsg(): sees DTA_Sync
    P->>D: RefreshDTObject(): now the picture appears
    P->>D: RemoveDTObject(): waits for a running layout
    P->>D: DisposeDTObject()
```

---

## Sound

To **play** a sound object, send it `DTM_TRIGGER` with `STM_PLAY` and `STM_STOP`; `SDTA_SignalTask` together with `SDTA_SignalBitMask` tells the end. The class uses AHI if it is available. We have not tested playback. For the layers below see [AHI Audio](../09_devices/ahi_audio.md).

To **get the samples** is harder. It is only possible for classes that load the whole sound; classes that stream have no sample to give. The wav.datatype of AmigaOS loads, the one of [Enhancer Software](../16_updates/enhancer_software.md) streams, and a program finds one or the other under the same name.[^soundplay]

The classes of **AmigaOS** give you the samples. Two numbers beside them are easily misread:[^aossound]

| Source | `SDTA_SampleLength` | `SDTA_SamplesPerSec` | Samples |
|---|---|---|---|
| 8SVX, 8000 samples, 11,025 Hz | 8000 | 11025 | `SDTA_Sample` |
| WAV, 8 bit mono, 8000 samples, 22,050 Hz | 8000 | 22050 | `SDTA_Sample`, converted to signed |
| WAV, 16 bit mono, 40,000 samples, 44,100 Hz | **80000** | **28603** | `SDTA_Sample`, converted to big-endian |
| WAV, 16 bit stereo, 20,000 samples per channel, 44,100 Hz | **40000** | **28603** | `SDTA_LeftSample`, `SDTA_RightSample`; `SDTA_Sample` is NULL |

`SDTA_SampleLength` is a number of **bytes** for one channel, as the autodoc says, so divide it by 2 for a 16-bit sound. The rate stops at 28,603 Hz. By the autodoc sound.datatype limits it, because the Amiga sound chip does not reliably play faster than 28,000 Hz; the exact value fits the clock of that chip, 3,546,895 Hz, divided by the period 124. The field `vh_SamplesPerSec` of `SDTA_VoiceHeader` has the right rate for the WAV sounds, for example 44,100. `SDTA_ReplayPeriod` was wrong for all four, for example 0.34 s instead of 0.73 s for the 8SVX file.

With the classes of **Enhancer Software** the duration is right, and nearly everything else about a WAV file is not:

| Source | `SDTA_SampleLength` | `SDTA_SamplesPerSec` | `SDTA_ReplayPeriod` | `SDTA_Sample` |
|---|---|---|---|---|
| 8SVX, 8000 samples, 11,025 Hz | 7999 | 11025 | 0.73 s | the samples |
| WAV, 8 bit mono, 8000 samples, 22,050 Hz | **0** | **11025** | 0.36 s | a pointer to **other data** |
| WAV, 16 bit mono, 40,000 samples, 44,100 Hz | **0** | **11025** | 0.91 s | a pointer to **other data** |

The autodoc promises that a class that streams returns NULL for the sample pointers and correct values for length and rate. `wav.datatype` 54.4 does neither. Mixing the two families is worse: with the later wav.datatype 54.14 above the sound.datatype 53.7 of FE Update 2, `NewDTObject()` fails for WAV files with `IoErr()` 236; with sound.datatype 54.14 it works.

Therefore check `SDTA_SampleLength` first, and if it is 0, do not touch `SDTA_Sample`. A program that needs exact WAV samples should read the file itself.

---

## Writing Your Own Class

A decoder for a new format is a small class, because `picture.datatype` or another group class does everything but the decoding. You can develop it inside a program with `DTA_Class` (V45.3) and turn it into a library later. The steps, a complete decoder and the way to install it are in [Writing a DataTypes Class](datatypes_class.md).

---

## Best Practices

1. Demand the group with `DTA_GroupID`, so that a text file is refused and not treated as a picture.
2. Set `PDTA_DestMode, PMODE_V43` in every program.
3. Read pixels with `PDTM_READPIXELARRAY` if alpha matters; do not use the bitmap of the layout.
4. Pass initialized `uint32` variables to `GetDTAttrs()`.
5. Check the size in the header before you allocate; it comes from the file.
6. Load in a process of its own if the window must stay responsive: `NewDTObject()` decodes in yours.
7. Release with `DisposeDTObject()`, and remove the object from its window first.
8. For sound samples test `SDTA_SampleLength` before you touch `SDTA_Sample`.

---

## Pitfalls and Antipatterns

### 1. The Used-Up Alpha: Bitmap Instead of Pixels

```c fragment
/* Wrong for compositing: alpha is already used up */
IDataTypes->DoDTMethod(o, NULL, NULL, DTM_PROCLAYOUT, NULL, TRUE);
IDataTypes->GetDTAttrs(o, PDTA_DestBitMap, &bm, TAG_DONE);
```

Read the pixels, as in example 1.

### 2. The Eight Planes: Missing `PDTA_DestMode`

The picture has few colors and is slow, because you got the 8 planes of [the default `PMODE_V42`](#the-default-pmode_v42).

### 3. The Short Variable: Attributes Written Over the Stack

```c fragment
uint16 rate;                            /* wrong, although the document says uint16 */
IDataTypes->GetDTAttrs(o, SDTA_SamplesPerSec, &rate, TAG_DONE);
```

`OM_GET` stores 32 bits. The short variable gets the upper half, 0, and its neighbor on the stack is destroyed. Always pass `uint32` and initialize it: an unknown attribute leaves it untouched, and the return value of `GetDTAttrs()` counts the known ones.[^short]

### 4. The Wrong Dispose: `DisposeObject()`

```c fragment
IIntuition->DisposeObject(o);           /* wrong */
IDataTypes->DisposeDTObject(o);         /* right */
```

A datatype object holds a class library and a source handle. Only `DisposeDTObject()` releases them.

### 5. The Hidden Requester: Loading in a Background Job

Recognition and classes use DOS. A name on an unknown volume opens a requester and blocks the program. Set `IDOS->SetProcWindow((APTR)-1)` first if nobody can answer.

---

## Compared with Other Systems

| Subject[^alpha3x] | AmigaOS 4 | AmigaOS 3.x | Linux | Windows | macOS | Where the comparison ends |
|---|---|---|---|---|---|---|
| Recognize a file | descriptors in `DEVS:DataTypes` | the same | libmagic, shared MIME database | file name extension | uniform type identifiers | here the content decides for most formats |
| Load any picture | `NewDTObject()` | the same | gdk-pixbuf with loader modules | Windows Imaging Component | Image I/O | the object here can also display itself |
| Add a format for all programs | [class library and descriptor](datatypes_class.md) | the same | loader module | codec | not compared | a class runs inside the program that loads the file |
| Alpha channel | since V52.3 | since picture.datatype 47.9 of 3.2 | yes | yes | yes | may be lost in the layout, see above |

Linux rebuilds its MIME database with `update-mime-database` after a change. The step here is `AddDataTypes`: the descriptors are a global list in memory, and a change of the files alone has no effect.

---

## Unknown or Not Tested

Besides playback, we have not looked at `text.datatype`, `animation.datatype` and multi-picture files (`PDTA_WhichPicture`). Picture classes later than 53.10 may handle alpha differently again, and so may PNG or WAV classes of other versions.

---

## References

- SDK 54.25: `datatypes/datatypes.h`, `datatypes/datatypesclass.h`, `datatypes/pictureclass.h`, `datatypes/soundclass.h`, `interfaces/dtclass.h`
- SDK 54.25 autodocs: `datatypes.doc`, `picture_dtc.doc`, `sound_dtc.doc`

## See Also

- [Writing a DataTypes Class](datatypes_class.md)
- [Bitmaps and RastPorts](../06_graphics/bitmaps_and_rastports.md)
- [Compositing](../06_graphics/compositing.md)
- [AHI Audio](../09_devices/ahi_audio.md)
- [Writing a Library](../04_executables/writing_a_library.md)
- [utility.library](utility_library.md)

[^chain]: The chain was read on the emulated X5000 by following `cl_Super` from `ObtainEngine()`; above `gadgetclass` is `rootclass`. The interface: `interfaces/dtclass.h`. Library: datatypes.library 54.6.
[^recognition]: Order and mask: `datatypes.doc/ObtainDataTypeA`. The types were listed on the emulated X5000 with FE Update 1: 18 from files and the four built-in ones. Fresh installations of Update 2 on the Pegasos II and Sam460ex have 17, without HTML, MOD and icons. Six of the seven pieces of code are ELF. Fields of the context: `datatypes/datatypes.h`.
[^readpixel]: `picture_dtc.doc`; the call without the tag was tried on the emulated X5000.
[^layout]: 53.7 was measured on the emulated X5000; the test had filled the window with blue before. 53.10, of FE Update 2, was measured on the emulated X5000, Pegasos II and Sam460ex.
[^destmode]: Default: `picture_dtc.doc`. The values are from picture.datatype 53.7 on the emulated X5000, so the times are not those of a real machine. The default is the same in 53.10.
[^example1]: Run on the emulated X5000. The times under "From File to Pixels" are from the same system.
[^services]: Memory, scaling, saving and the damaged file were tried on the emulated X5000 with picture.datatype 53.7. After a layout `PDTM_SCALE` also returned TRUE, and the pixel data had the new size.
[^gadget]: Messages recorded for the test picture on the emulated X5000.
[^soundplay]: `sound_dtc.doc` for the methods and AHI; which class streams was measured, see the two tables.
[^aossound]: Meaning of the length and limit of the rate: `sound_dtc.doc`; that the limit is the clock divided by 124 is our conclusion. Small sounds in memory, without playing. AmigaOS: sound.datatype 53.7 and wav.datatype 53.5 on the emulated Pegasos II and Sam460ex; other installations have sound.datatype 53.6. Enhancer Software: sound.datatype 54.6 and wav.datatype 54.4 on the emulated X5000.
[^alpha3x]: 3.x: `picture_dtc.doc` (`PDTA_AlphaChannel`) and `datatypes.doc` of the [NDK 3.2](https://aminet.net/dev/misc/NDK3.2.lha). Linux: [libmagic(3)](https://man7.org/linux/man-pages/man3/libmagic.3.html), [shared MIME database](https://specifications.freedesktop.org/shared-mime-info/latest-single/), [gdk-pixbuf](https://docs.gtk.org/gdk-pixbuf/struct.PixbufModule.html). Windows: [file types](https://learn.microsoft.com/en-us/windows/win32/shell/fa-file-types), [Windows Imaging Component](https://learn.microsoft.com/en-us/windows/win32/wic/-wic-about-windows-imaging-codec). macOS: [uniform type identifiers](https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/understanding_utis/understand_utis_conc/understand_utis_conc.html), [Image I/O](https://developer.apple.com/documentation/imageio).
[^short]: On the emulated X5000 `SDTA_SamplesPerSec` overwrote a full `uint32`.
