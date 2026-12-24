[← Home](../README.md) · [Libraries](README.md)

# Writing a DataTypes Class — Decoder, OM_NEW, Descriptor, Installation

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE; the example needs picture.datatype V53

## Overview

A *datatypes class* teaches the system a file format. It reads the file, says how large the picture is, and hands over the pixels. After that every program that loads pictures through [DataTypes](datatypes.md) can open the new format, although neither the program nor its author has ever heard of it.

You write such a class when you have a format of your own, or one for which AmigaOS has no decoder. If only one program needs the format, a private class inside that program is enough and nothing has to be installed. If the program does not use datatypes at all, an ordinary loader function is simpler.

A decoder class is small, because it is derived from a *group class* that does the rest. For pictures this is `picture.datatype`: reading pixels, scaling, saving as ILBM and display in a window come from there without a line of your code.

This guide first shows the steps inside the class, then a complete decoder in a program, and at the end what is missing to make it public. You should know [how a file becomes an object](datatypes.md#from-file-to-pixels) and what a class and a method are in [BOOPSI](../08_gui/boopsi_on_ppc.md).

---

## Prerequisites

- The SDK or a cross compiler, see [Cross Compiling](../12_toolchain/cross_compiling.md)
- `picture.datatype` 53 or later in `SYS:Classes/DataTypes`
- A description of the file format, and some damaged files for the test
- For the public version: [Writing a Library](../04_executables/writing_a_library.md)

---

## Private or Public Class

| | Private class | Public class |
|---|---|---|
| Lives in | your program | a library in `Classes:DataTypes` |
| Chosen by | the tag `DTA_Class` (V45.3) | the descriptor in `DEVS:DataTypes` |
| Available to | your program only | all programs |
| Good for | development, a format of one program | a format that users exchange |
| Installation | none | library, descriptor, `AddDataTypes` |

---

## Steps: What `OM_NEW` Has to Do

The core of the class is the method `OM_NEW`, which creates an object. All other methods go to the superclass.[^newclass]

1. Call the superclass. It opens the source and stores the handle in `DTA_Handle`.
2. Check `DTA_SourceType`. `DTST_RAM` asks for an empty object. For `DTST_FILE` the handle is a DOS file handle. `DTST_MEMORY` arrives as `DTST_FILE` as well, so do not try to reopen the file by name. For `DTST_CLIPBOARD` it is an IFF handle.
3. Fill in the `BitMapHeader` of the superclass. `bmh_Masking = mskHasAlpha` announces alpha.
4. Set the nominal size, a name and `PDTA_SourceMode, PMODE_V43`, all before the first pixel.
5. Send the pixels.
6. On an error dispose of the object, set `IoErr()`, return NULL.

The same six steps with the parties involved. The numbers are those of the list:

```mermaid
sequenceDiagram
    participant P as Program
    participant D as datatypes.library
    participant C as Your class
    participant S as picture.datatype and above
    participant F as Source
    P->>D: NewDTObject()
    D->>C: OM_NEW
    C->>S: 1. IDoSuperMethodA()
    S->>F: opens the source
    S-->>C: object, handle in DTA_Handle
    C->>S: 2. GetDTAttrs(DTA_SourceType, DTA_Handle)
    C->>F: reads and checks the header of the file
    C->>S: 3. fill in the BitMapHeader
    C->>S: 4. SetDTAttrs(): nominal size, name, PDTA_SourceMode
    loop 5. each line
        C->>F: Read()
        C->>S: PDTM_WRITEPIXELARRAY
    end
    alt all lines sent
        C-->>D: object
    else 6. error
        C->>S: ICoerceMethod(OM_DISPOSE), IoErr() saved before and set again
        C-->>D: 0
    end
    D-->>P: object, or NULL with IoErr()
```

*Your class talks to the source only to read. Opening it, keeping the pixels and everything after `OM_NEW` belong to the superclass.*

---

## Complete Example: A Decoder Inside a Program

`DTA_Class` (V45.3) lets a program use a private class without installing anything. This is the best way to develop a decoder. The program defines a trivial format, writes a test file and a damaged one to `RAM:`, and loads both.

```c
#include <stdio.h>

#include <datatypes/datatypes.h>
#include <datatypes/datatypesclass.h>
#include <datatypes/pictureclass.h>
#include <dos/dos.h>
#include <intuition/classes.h>
#include <proto/datatypes.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <proto/intuition.h>

/* File format: "RAWA", uint32 width, uint32 height, ARGB pixels, big-endian */
#define RAWA_ID   0x52415741
#define TEST_FILE "RAM:test.rawa"

struct RawaHeader {
    uint32 id, width, height;
};

static BOOL read_picture(Object *o, BPTR file)
{
    struct RawaHeader rh;
    struct BitMapHeader *bmh = NULL;
    uint32 *line, y;
    BOOL ok = TRUE;

    if (IDOS->Read(file, &rh, sizeof(rh)) != sizeof(rh) || rh.id != RAWA_ID) {
        IDOS->SetIoErr(ERROR_OBJECT_WRONG_TYPE);
        return FALSE;
    }
    /* Never trust a file: bmh_Width and bmh_Height have 16 bits */
    if (rh.width == 0 || rh.width > 16384 || rh.height == 0 || rh.height > 16384) {
        IDOS->SetIoErr(DTERROR_INVALID_DATA);
        return FALSE;
    }
    IDataTypes->GetDTAttrs(o, PDTA_BitMapHeader, &bmh, TAG_DONE);
    line = IExec->AllocVecTags(rh.width * 4, AVT_Type, MEMF_SHARED, TAG_DONE);
    if (bmh == NULL || line == NULL) {
        IExec->FreeVec(line);
        IDOS->SetIoErr(ERROR_NO_FREE_STORE);
        return FALSE;
    }
    bmh->bmh_Width   = bmh->bmh_PageWidth  = rh.width;
    bmh->bmh_Height  = bmh->bmh_PageHeight = rh.height;
    bmh->bmh_Depth   = 32;
    bmh->bmh_Masking = mskHasAlpha;     /* makes PDTA_AlphaChannel TRUE */
    IDataTypes->SetDTAttrs(o, NULL, NULL,
        DTA_NominalHoriz, rh.width,
        DTA_NominalVert,  rh.height,
        DTA_ObjName,      "RAWA test picture",
        PDTA_SourceMode,  PMODE_V43,    /* this class sends pixel arrays */
        TAG_DONE);

    for (y = 0; y < rh.height && ok; y++) {
        if (IDOS->Read(file, line, rh.width * 4) != (int32)(rh.width * 4)) {
            IDOS->SetIoErr(DTERROR_NOT_ENOUGH_DATA);
            ok = FALSE;
        } else {
            ok = IIntuition->IDoMethod(o, PDTM_WRITEPIXELARRAY, line,
                                       PBPAFMT_ARGB, rh.width * 4,
                                       0, y, rh.width, 1) != 0;
        }
    }
    IExec->FreeVec(line);
    return ok;
}

static uint32 dispatcher(Class *cl, Object *o, Msg msg)
{
    if (msg->MethodID == OM_NEW) {
        uint32 type = DTST_FILE;
        BPTR file = ZERO;

        o = (Object *)IIntuition->IDoSuperMethodA(cl, o, msg);
        if (o == NULL)
            return 0;
        IDataTypes->GetDTAttrs(o, DTA_SourceType, &type, DTA_Handle, &file, TAG_DONE);
        if (type == DTST_RAM)
            return (uint32)o;           /* an empty object was asked for */
        if (type != DTST_FILE || file == ZERO || !read_picture(o, file)) {
            int32 err = IDOS->IoErr();  /* the next call may change it */
            IIntuition->ICoerceMethod(cl, o, OM_DISPOSE);
            IDOS->SetIoErr(err);
            return 0;
        }
        return (uint32)o;
    }
    return IIntuition->IDoSuperMethodA(cl, o, msg);
}

static BOOL write_test_file(uint32 lines)
{
    struct RawaHeader rh = { RAWA_ID, 64, 32 };
    uint32 line[64], i;
    BPTR f = IDOS->Open(TEST_FILE, MODE_NEWFILE);

    if (f == ZERO)
        return FALSE;
    for (i = 0; i < 64; i++)
        line[i] = (i * 4) << 24 | 0x00FF8000;   /* alpha rises to the right */
    IDOS->Write(f, &rh, sizeof(rh));
    for (i = 0; i < lines; i++)
        IDOS->Write(f, line, sizeof(line));
    return IDOS->Close(f) != 0;
}

int main(void)
{
    struct Library *super = IExec->OpenLibrary("datatypes/picture.datatype", 53);
    Class *cl = NULL;
    uint32 lines;

    if (super != NULL)
        cl = IIntuition->MakeClass(NULL, PICTUREDTCLASS, NULL, 0, 0);
    if (cl == NULL) {
        printf("no picture.datatype\n");
        IExec->CloseLibrary(super);
        return RETURN_FAIL;
    }
    cl->cl_Dispatcher.h_Entry = (HOOKFUNC)dispatcher;

    for (lines = 32; lines >= 16; lines -= 16) {    /* 16: a damaged file */
        Object *o;

        write_test_file(lines);
        o = IDataTypes->NewDTObject(TEST_FILE,
            DTA_Class,     cl,
            PDTA_DestMode, PMODE_V43,   /* required by PDTM_READPIXELARRAY */
            TAG_DONE);
        if (o != NULL) {
            struct BitMapHeader *bmh = NULL;
            uint32 alpha = 0, pixel[2] = { 0, 0 };

            IDataTypes->GetDTAttrs(o, PDTA_BitMapHeader, &bmh,
                                   PDTA_AlphaChannel, &alpha, TAG_DONE);
            IIntuition->IDoMethod(o, PDTM_READPIXELARRAY, pixel, PBPAFMT_ARGB,
                                  8, 40, 10, 2, 1);
            printf("%u x %u, alpha %lu, pixel 40,10 = 0x%08lx\n",
                   bmh->bmh_Width, bmh->bmh_Height, alpha, pixel[0]);
            printf("save as ILBM: %lu\n",
                   IDataTypes->SaveDTObject(o, NULL, NULL, "RAM:test.ilbm",
                                            DTWM_IFF, FALSE, TAG_DONE));
            IDataTypes->DisposeDTObject(o);
        } else {
            printf("%lu lines: error %ld\n", lines, IDOS->IoErr());
        }
    }
    IDOS->Delete(TEST_FILE);
    IDOS->Delete("RAM:test.ilbm");
    IIntuition->FreeClass(cl);
    IExec->CloseLibrary(super);
    return RETURN_OK;
}
```

It prints:

```text
64 x 32, alpha 1, pixel 40,10 = 0xa0ff8000
save as ILBM: 1
16 lines: error 2007
```

The class contains no code for reading pixels or for saving; `picture.datatype` did both.

---

## From Private to Public

To let all programs use the format, you add a library, a descriptor and its activation. The following is taken from the headers and the installed classes; we have not built it.[^public]

The library `Classes:DataTypes/rawa.datatype` opens `datatypes/picture.datatype`, calls `MakeClass("rawa.datatype", PICTUREDTCLASS, …)` and `AddClass()` at the start, and exports this `main` interface:

```c sdk=interfaces/dtclass.h
struct DTClassIFace
{
	struct InterfaceData Data;

	ULONG APICALL (*Obtain)(struct DTClassIFace *Self);
	ULONG APICALL (*Release)(struct DTClassIFace *Self);
	void APICALL (*Expunge)(struct DTClassIFace *Self);
	struct Interface * APICALL (*Clone)(struct DTClassIFace *Self);
	Class * APICALL (*ObtainEngine)(struct DTClassIFace *Self);
};
```

[Writing a Library](../04_executables/writing_a_library.md) has the complete frame. The library must refuse to be removed while `FreeClass()` fails, because objects still exist.

The descriptor `DEVS:DataTypes/RAWA` has the group `pict`, the base name `rawa`, and the mask `R`, `A`, `W`, `A`. The mask is an array of 16-bit words, one per byte of the file; −1 stands for any value. `AddDataTypes REFRESH` or a restart makes it known.

```mermaid
flowchart TB
    subgraph I["Installed by you"]
        DESC["DEVS:DataTypes/RAWA<br/>descriptor: group pict,<br/>base name rawa, mask R A W A"]
        LIB["Classes:DataTypes/rawa.datatype<br/>library with ObtainEngine()"]
    end
    DESC -->|"AddDataTypes REFRESH,<br/>or a restart"| LIST["List of descriptors<br/>in datatypes.library"]
    PRG["Any program:<br/>NewDTObject(file)"] --> LIST
    LIST -->|"the mask matches:<br/>base name rawa"| OPEN["OpenLibrary() of<br/>datatypes/rawa.datatype"]
    OPEN --> LIB
    LIB -->|"when it is loaded"| SUP["opens datatypes/picture.datatype,<br/>MakeClass(), AddClass()"]
    LIB -->|"ObtainEngine()"| CL["Class: OM_NEW<br/>of your dispatcher"]
```

*The descriptor and the library never refer to each other by a path. The base name in the descriptor is the only link.*

---

## Best Practices

1. Develop the decoder as a private class, and build the library when it works.
2. Check every number from the file before you use it as a size.
3. Fill in the header and the attributes before you send the first pixel.
4. Send lines, not the whole picture; one line of memory is enough.
5. Save `IoErr()` before you dispose of a failed object.
6. Answer `DTST_RAM` with an empty object.
7. Test with a truncated file, a file of another type and a block of memory as source.

---

## Pitfalls and Antipatterns

### 1. The Trusting Decoder: Sizes Taken From the File

```c fragment
line = IExec->AllocVecTags(rh.width * 4, AVT_Type, MEMF_SHARED, TAG_DONE);  /* wrong: any width */

if (rh.width == 0 || rh.width > 16384) {         /* right: test first */
    IDOS->SetIoErr(DTERROR_INVALID_DATA);
    return FALSE;
}
```

The product can overflow 32 bits, and the block is then much smaller than the line. The decoder runs in the address space of the program that opened the file, so a damaged file can damage that program. `bmh_Width` and `bmh_Height` have only 16 bits as well.

### 2. The Second Open: Using the File Name

```c fragment
file = IDOS->Open(name, MODE_OLDFILE);                          /* wrong */
IDataTypes->GetDTAttrs(o, DTA_Handle, &file, TAG_DONE);         /* right */
```

The superclass has opened the source already. If it is a block of memory, there is no file with that name.

### 3. The Lost Reason: `IoErr()` After the Disposal

```c fragment
IIntuition->ICoerceMethod(cl, o, OM_DISPOSE);   /* wrong: may change IoErr() */
return 0;

err = IDOS->IoErr();                            /* right */
IIntuition->ICoerceMethod(cl, o, OM_DISPOSE);
IDOS->SetIoErr(err);
return 0;
```

The program that called `NewDTObject()` sees only NULL and `IoErr()`. Without the second one the user reads a wrong message.

### 4. The Silent Success: Missing Data Accepted

```c fragment
IDOS->Read(file, line, rh.width * 4);           /* wrong: the result is ignored */

if (IDOS->Read(file, line, rh.width * 4) != (int32)(rh.width * 4))      /* right */
    IDOS->SetIoErr(DTERROR_NOT_ENOUGH_DATA);    /* and give up, as in the example */
```

The old contents of the line would be sent as pixels, and the picture looks complete. The [PNG class accepts a file cut in half](datatypes.md#memory-source-scaling-saving), so users do meet such objects.

---

## Porting a Class From AmigaOS 3.x

| Subject | AmigaOS 3.x | AmigaOS 4 |
|---|---|---|
| Entry of the library | `ObtainEngine()`, the first vector of the library, at offset -30 | `ObtainEngine()` of the interface `main` |
| Pixels | planar bitmap in `PDTA_BitMap`; from picture.datatype V43 on also pixel arrays | pixel arrays with `PDTM_WRITEPIXELARRAY`; the planar bitmap still works for old classes |
| Descriptor | `DTYP` file | the same; its recognition function may stay 68k code |

So the source needs a new library frame, and the dispatcher can stay largely as it is. The library must be built as an ELF library with interfaces.[^port]

---

## References

- SDK 54.25: `datatypes/datatypes.h`, `datatypes/datatypesclass.h`, `datatypes/pictureclass.h`, `interfaces/dtclass.h`
- SDK 54.25 autodocs: `datatypes.doc`, `picture_dtc.doc`

## See Also

- [DataTypes](datatypes.md): loading files, recognition, layout
- [Writing a Library](../04_executables/writing_a_library.md): the frame around a public class
- [BOOPSI on PowerPC](../08_gui/boopsi_on_ppc.md): dispatchers, methods, attributes

[^newclass]: The handle for `DTST_MEMORY`: `datatypes.doc/NewDTObjectA`. The example was run on the emulated X5000.
[^public]: `interfaces/dtclass.h`, `datatypes/datatypes.h` and `datatypes.doc`.
[^port]: 3.x: `dtclass_lib.fd`, `datatypes/datatypes.h` and `picture_dtc.doc` of the [NDK 3.2](https://aminet.net/dev/misc/NDK3.2.lha). AmigaOS 4: `interfaces/dtclass.h` for the interface; 68k code in descriptors was found on an installed system, see [DataTypes](datatypes.md#how-a-file-is-recognized); bitmaps and pixel arrays: `picture_dtc.doc`.
