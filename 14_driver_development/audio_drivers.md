[← Home](../README.md) · [Driver Development](README.md)

# AHI Audio Driver — Contract, Playback Loop, Mode File

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 Final Edition, ahi.device 6.6; the example was built with GCC 11.5.0 and run on an emulated X5000

## Overview

A sound card makes sound by reading numbers from a piece of memory and turning them into a voltage. A sound driver keeps that memory filled, always a little ahead of the card. On AmigaOS 4 such a driver is not a device but a library, `DEVS:AHI/<name>.audio`, that the sound system [AHI](../09_devices/ahi_audio.md) opens. This guide shows how to write one.

The job is smaller than it sounds, because AHI already does the hard parts: units, queues, format conversion, mixing. The driver repeats one step some 50 to 100 times per second. It lets AHI fill half of a buffer while the card plays the other half, so that the sound has no gap.

What makes it difficult is finding errors. An error in a sound driver is audible and rarely visible. A loop that is one period late clicks. One that runs in the wrong context deadlocks with the player, and a lost interrupt stops the sound forever. If you do not have the card yet, you hear nothing at all.

So begin with a driver that needs no card. `kbnull.audio`, the example of this guide, has everything a real one has, but a task that sleeps for the length of each half buffer stands in for the chip. It can be loaded on every machine, and it proves the library, the mode file and the playback loop before the first register is touched. The last sections show what to replace.

### When You Need This, and When Not

| Situation | What to do |
|---|---|
| A card without an AHI driver | write one, as described here |
| A card for which a driver is [in the list](../09_devices/ahi_audio.md#audioids) | nothing, or a mode file for a second card |
| A program wants to play sound | use AHI as a client, see [Sound](../09_devices/ahi_audio.md) |
| Send sound to a file or to another AHI unit | the drivers `filesave.audio` and `device.audio` do this |

---

## Prerequisites

- [Writing a Library](../04_executables/writing_a_library.md): resident tag, `CreateLibrary()` tags, the `__library` interface
- [PCI Drivers](pci_drivers.md): finding a card, interrupts, DMA (direct memory access)
- The SDK header `libraries/ahi_sub.h` and the autodoc `ahi_sub.doc`

---

## The Contract

The library's `main` interface is a `struct AHIsubIFace`. Every method gets a `struct AHIAudioCtrlDrv`, the state of one allocated audio mode. These are the fields that a mixing driver needs:

```c sdk=libraries/ahi_sub.h
struct AHIAudioCtrlDrv
{
	struct Hook *ahiac_PlayerFunc;		/* AHIA_PlayerFunc		*/
	ULONG	     ahiac_MixFreq;		/* AHIA_MixFreq			*/
	APTR	     ahiac_DriverData;		/* Unused. Store whatever you want here. */
	struct Hook *ahiac_MixerFunc;		/* Mixing routine Hook		*/
	struct Hook *ahiac_SamplerFunc;		/* Sampler routine Hook		*/
	ULONG	     ahiac_BuffSamples;		/* Samples to mix this pass.	*/
	ULONG	     ahiac_MaxBuffSamples;	/* Max. samples to mix each pass. */
	ULONG	     ahiac_BuffSize;		/* Buffer size ahiac_MixerFunc needs. */
	ULONG	     ahiac_BuffType;		/* Buffer format (V2)		*/
	struct Hook *ahiac_PreTimerFunc;        /* A Hook wrapper for ahiac_PreTimer (V6) */
	struct Hook *ahiac_PostTimerFunc;       /* A Hook wrapper for ahiac_PostTimer (V6) */
```

When you read the table, notice the two clean-up methods, `AHIsub_Stop()` and `AHIsub_FreeAudio()`. AHI calls them also after a failure, so they must cope with a driver that has never really started.[^contract]

| Method | Called when | Duty |
|---|---|---|
| `AHIsub_AllocAudio()` | a client allocates a mode | claim the card, round `ahiac_MixFreq`, return capability flags |
| `AHIsub_Start()` | play or record begins | allocate buffers, start the loop |
| `AHIsub_Update()` | player rate or hooks changed | reread the fields; may come from an interrupt |
| `AHIsub_Stop()` | playback ends, **also after a failed or missing Start** | stop the loop, free buffers |
| `AHIsub_FreeAudio()` | the mode is freed, **also after a failed AllocAudio** | release the card |
| `AHIsub_Disable()`, `AHIsub_Enable()` | around changes to the mixer state; they nest | keep the loop from running |
| `AHIsub_GetAttr()` | a program asks for properties | answer or return the default |
| `AHIsub_HardwareControl()` | volume, input, output | set or query; may come from an interrupt |
| `AHIsub_SetVol()` and five more | a channel changes | return `AHIS_UNKNOWN` so that AHI mixes |

### Who Calls Whom

The methods are one half of the contract. The other half runs in the opposite direction: once playback has started, it is the driver that calls AHI and the client, through hooks, from a context that the driver provides.

```mermaid
flowchart TB
    subgraph APP["Client"]
        P["Program that plays<br/>through AHI"]
    end
    subgraph SYS["ahi.device"]
        A["Units, mode database,<br/>mixer, timing"]
    end
    subgraph DRV["Driver library in DEVS:AHI"]
        M["main interface:<br/>AHIsub_ methods"]
        IS["Interrupt server:<br/>acknowledge, Cause()"]
        SI["Software interrupt:<br/>the playback loop"]
        BUF["Buffer with two halves,<br/>which the card reads by DMA"]
    end
    CARD["Sound card"]
    P -->|"allocates a mode,<br/>plays, stops"| A
    A -->|"AllocAudio, Start, Update,<br/>Stop, FreeAudio, GetAttr"| M
    M -->|"starts and stops"| CARD
    CARD -->|"interrupt at the<br/>end of a half"| IS
    IS --> SI
    SI -->|"ahiac_PlayerFunc"| P
    SI -->|"ahiac_PreTimerFunc, ahiac_MixerFunc,<br/>ahiac_PostTimerFunc"| A
    SI -->|"converted samples"| BUF
```

*The upper arrows are calls into the driver, in the task of whoever uses AHI. The arrows that leave the software interrupt are calls out of the driver: code of AHI and of the client then runs in the driver's interrupt.*

For one client the calls come in this order:

```mermaid
sequenceDiagram
    participant P as Client
    participant A as ahi.device
    participant D as Driver
    participant C as Card
    Note over A,D: a mode file names the driver
    A->>D: opens the library: the init function looks for the card
    P->>A: allocates a mode
    A->>D: AHIsub_AllocAudio()
    D-->>A: capability flags, ahiac_MixFreq rounded
    P->>A: play
    A->>D: AHIsub_Start(AHISF_PLAY)
    D->>C: silence in both halves, DMA on
    loop once per period
        C->>D: interrupt at the end of a half
        D->>P: player hook
        D->>A: mixer hook
        D->>C: the other half is filled
    end
    P->>A: stop, free the mode
    A->>D: AHIsub_Stop(AHISF_PLAY)
    D->>C: DMA off
    A->>D: AHIsub_FreeAudio()
```

What the table says about the two clean-up methods gives one audio mode more states than "free" and "playing". The driver has to survive every arrow:

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Free
    Free --> Owned: AllocAudio succeeds
    Free --> Refused: AllocAudio returns AHISF_ERROR
    Refused --> Free: FreeAudio, although nothing was allocated
    Owned --> Playing: Start succeeds
    Owned --> HalfBuilt: Start fails in the middle
    HalfBuilt --> Owned: Stop
    Playing --> Owned: Stop
    Owned --> Free: FreeAudio
```

*Two more calls change no state and must do no harm: a `Stop` in "Owned", without a `Start` before it, and a second `Start` in "Playing". "Refused" is the client that came while another one had the card.*

### Capability Flags: Who Mixes, Who Keeps Time

The flags returned by `AHIsub_AllocAudio()` choose the division of labor:

| Flags | Who mixes | Who keeps time | For |
|---|---|---|---|
| `AHISF_MIXING \| AHISF_TIMING` | AHI | the length of each buffer | cards that play blocks of any length: the normal case |
| `AHISF_MIXING` | AHI | the driver, from its own timer | cards with a fixed block length |
| neither | the card | the driver | cards with hardware channels |

Add `AHISF_KNOWSTEREO` and `AHISF_KNOWHIFI` if the loop can read stereo and 32-bit buffers, `AHISF_CANRECORD` for an input, and `AHISF_KNOWMULTICHANNEL` for 7.1. The CMI8738 and SB128 drivers shipped with the system return 62: both mixing flags, stereo, HiFi and record. If the mixing rate is not in their rate table they return 30, without record.[^shipped]

With `AHISF_TIMING`, the block length *is* the clock. For a 100 Hz player at 44100 Hz, AHI sets `ahiac_BuffSamples` to 441 and expects the driver to play exactly 441 frames per pass. A driver that rounds this number changes the tempo of the music.

---

## The Playback Loop

The buffer has two halves. `AHIsub_Start()` begins with silence in both and switches DMA on. From then on the card plays one half while the software fills the other. The interrupt at the end of a half swaps the roles, until `AHIsub_Stop()` ends the loop in either of them.

<img src="assets/playback_halves.svg" width="980" alt="In each period of 10 ms the card plays one half while a software interrupt fills the other; the fill has to end before the next card interrupt, or the card plays old samples and the listener hears a click">

*A 100 Hz player at 44100 Hz. Each fill has one period of 10 ms, and what is not ready by then is heard as a click. The length of the fills is not to scale.*

The software interrupt runs once per period:

1. Call `ahiac_PlayerFunc`. It may change notes and even `ahiac_BuffSamples`, so read the length *after* it.
2. Call `ahiac_PreTimerFunc`. If it returns `TRUE`, the CPU budget from the preferences is used up: skip the mixer and play silence.
3. Call `ahiac_MixerFunc` with the mix buffer as the message.
4. Convert to the format of the card, flush the data cache.
5. Call `ahiac_PostTimerFunc`.

Steps 2 and 5 are optional. The order is that of the autodoc; the shipped CMI8738 and SB128 drivers call the pre-timer hook before the player hook.[^loop]

Call the hooks with `IUtility->CallHookPkt()`, never through `h_Entry`: a hook may belong to a 68k program, and only `CallHookPkt()` finds out and starts the emulator.

### Mix in a Software Interrupt, Not in a Task

The loop could also run in a task with a priority above every player, but then the hooks of the application run in a task that can be interrupted by the application itself. `oxygenhd.audio` 4.1 mixes in a task with priority 20. A player whose own task has the same priority got the processor in the middle of its own `SoundFunc`, between a `Signal()` and the store after it, and playback stalled after 1 to 7 seconds. One step more priority for the driver task cured it.

A software interrupt always runs above tasks, and `Disable()` is enough to exclude it. The CMI8738 and SB128 drivers work this way.[^shipped]

---

## Step 1: The Driver

```c
#include <exec/exec.h>
#include <exec/exectags.h>
#include <exec/interfaces.h>
#include <exec/resident.h>
#include <exec/interrupts.h>
#include <devices/ahi.h>
#include <devices/timer.h>
#include <dos/dos.h>
#include <libraries/ahi_sub.h>
#include <utility/hooks.h>
#include <interfaces/ahi_sub.h>
#include <interfaces/exec.h>
#include <interfaces/timer.h>
#include <interfaces/utility.h>

#define DRVNAME  "kbnull.audio"
#define VERSION  6               /* the V6 timer hooks are used, see ahi_sub.doc */
#define REVISION 1
#define VSTRING  DRVNAME " 6.1 (22.12.2026)"

static const uint32 rates[] = { 32000, 44100, 48000 };
#define NRATES (sizeof(rates) / sizeof(rates[0]))

struct DrvBase
{
    struct Library          lib;          /* must be first */
    BPTR                    segList;
    struct ExecIFace       *IExec;
    struct Library         *UtilityBase;
    struct UtilityIFace    *IUtility;
    struct AHIAudioCtrlDrv *owner;        /* who has the card, or NULL */
};

struct Playback                           /* lives from AHIsub_Start to AHIsub_Stop */
{
    struct DrvBase         *base;
    struct AHIAudioCtrlDrv *ctrl;
    struct Interrupt       *softint;
    APTR                    mixbuf;       /* AHI mixes into this, big-endian */
    uint8                  *dma[2];       /* the card would read these, little-endian */
    uint32                  frames[2];    /* sample frames in each half */
    volatile uint32         playing;      /* half that the "card" plays now */
    volatile BOOL           quit;
    struct Task * volatile  chip;
    struct Task            *waiter;
    uint32                  blocks;
    uint32                  peak;
};

int32 _start(STRPTR args UNUSED, int32 len UNUSED, struct ExecBase *sys UNUSED)
{
    return RETURN_FAIL;
}

/* ---- the playback loop ---- */

static uint32 call(struct Playback *p, struct Hook *hook, APTR message)
{
    return hook ? p->base->IUtility->CallHookPkt(hook, p->ctrl, message) : 0;
}

static void put(struct Playback *p, uint8 **out, int16 sample)
{
    uint32 level = sample < 0 ? -(int32)sample : sample;

    if (level > p->peak)
        p->peak = level;
    *(*out)++ = (uint8)sample;            /* low byte first: PCI cards are little-endian */
    *(*out)++ = (uint8)(sample >> 8);
}

/* Runs as a software interrupt each time the card has begun a new half. */
static void play_softint(int32 unused UNUSED, struct ExecBase *sys UNUSED, APTR data)
{
    struct Playback *p = data;
    struct AHIAudioCtrlDrv *ctrl = p->ctrl;
    uint32 half = p->playing ^ 1;
    uint8 *out = p->dma[half];

    if (p->quit)
        return;

    call(p, ctrl->ahiac_PlayerFunc, NULL);
    BOOL skip = call(p, ctrl->ahiac_PreTimerFunc, NULL) != 0;
    if (!skip)
        call(p, ctrl->ahiac_MixerFunc, p->mixbuf);

    uint32 n = ctrl->ahiac_BuffSamples;   /* may have changed: read it after the player */
    const int32 *s32 = p->mixbuf;
    const int16 *s16 = p->mixbuf;

    for (uint32 i = 0; i < n; i++)
    {
        int16 l = 0, r = 0;

        if (!skip)
            switch (ctrl->ahiac_BuffType)
            {
                case AHIST_S32S: l = *s32++ >> 16; r = *s32++ >> 16; break;
                case AHIST_M32S: l = r = *s32++ >> 16;               break;
                case AHIST_S16S: l = *s16++;       r = *s16++;       break;
                case AHIST_M16S: l = r = *s16++;                     break;
            }
        put(p, &out, l);
        put(p, &out, r);
    }
    p->frames[half] = n;
    /* a real driver flushes the data cache for this half here */
    call(p, ctrl->ahiac_PostTimerFunc, NULL);
    p->blocks++;
}

/* Stands in for the card: "plays" a half for as long as it lasts, then interrupts. */
static void chip_task(struct Playback *p)
{
    struct ExecIFace *IExec = p->base->IExec;
    struct MsgPort *port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);
    struct TimeRequest *tr = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
        ASOIOR_Size, sizeof(*tr), ASOIOR_ReplyPort, port, TAG_DONE);

    /* WAITUNTIL follows changes of the clock: good enough for a simulation */
    if (tr && IExec->OpenDevice("timer.device", UNIT_WAITUNTIL, (struct IORequest *)tr, 0) == 0)
    {
        struct TimerIFace *ITimer = (struct TimerIFace *)
            IExec->GetInterface((struct Library *)tr->Request.io_Device, "main", 1, NULL);

        if (ITimer)
        {
            struct TimeVal next;

            ITimer->GetSysTime(&next);
            while (!p->quit)
            {
                uint64 us = (uint64)p->frames[p->playing] * 1000000 / p->ctrl->ahiac_MixFreq;
                struct TimeVal len = { us / 1000000, us % 1000000 };

                IExec->Cause(p->softint);                 /* fill the other half */
                ITimer->AddTime(&next, &len);
                tr->Request.io_Command = TR_ADDREQUEST;
                tr->Time = next;
                IExec->DoIO((struct IORequest *)tr);      /* this half plays */
                p->playing ^= 1;                          /* the card goes on by itself */
            }
            IExec->DropInterface((struct Interface *)ITimer);
        }
        IExec->CloseDevice((struct IORequest *)tr);
    }
    IExec->FreeSysObject(ASOT_IOREQUEST, tr);
    IExec->FreeSysObject(ASOT_PORT, port);
    IExec->Forbid();                                      /* ends with the task */
    p->chip = NULL;
    if (p->waiter)
        IExec->Signal(p->waiter, SIGF_SINGLE);
}

/* ---- AHIsub_ functions ---- */

static uint32 nearest(uint32 freq)        /* index of the closest rate */
{
    uint32 i = 0;

    while (i + 1 < NRATES && freq * 2 > rates[i] + rates[i + 1])
        i++;
    return i;
}

static struct DrvBase *base_of(struct AHIsubIFace *Self)
{
    return (struct DrvBase *)Self->Data.LibBase;
}

static uint32 drv_AllocAudio(struct AHIsubIFace *Self, struct TagItem *tags UNUSED,
                             struct AHIAudioCtrlDrv *ctrl)
{
    struct DrvBase *base = base_of(Self);
    struct ExecIFace *IExec = base->IExec;
    BOOL mine = FALSE;

    ctrl->ahiac_DriverData = NULL;
    IExec->Forbid();
    if (base->owner == NULL)
    {
        base->owner = ctrl;
        mine = TRUE;
    }
    IExec->Permit();
    if (!mine)
        return AHISF_ERROR;               /* one client at a time: there is one DAC */

    ctrl->ahiac_MixFreq = rates[nearest(ctrl->ahiac_MixFreq)];
    return AHISF_MIXING | AHISF_TIMING | AHISF_KNOWSTEREO | AHISF_KNOWHIFI;
}

static void drv_FreeAudio(struct AHIsubIFace *Self, struct AHIAudioCtrlDrv *ctrl)
{
    struct DrvBase *base = base_of(Self);

    if (base->owner == ctrl)              /* also called after a failed AllocAudio */
        base->owner = NULL;
}

static void drv_Disable(struct AHIsubIFace *Self, struct AHIAudioCtrlDrv *ctrl UNUSED)
{
    base_of(Self)->IExec->Disable();
}

static void drv_Enable(struct AHIsubIFace *Self, struct AHIAudioCtrlDrv *ctrl UNUSED)
{
    base_of(Self)->IExec->Enable();
}

static uint32 drv_Stop(struct AHIsubIFace *Self, uint32 flags, struct AHIAudioCtrlDrv *ctrl)
{
    struct ExecIFace *IExec = base_of(Self)->IExec;
    struct Playback *p = ctrl->ahiac_DriverData;

    if (!(flags & AHISF_PLAY) || p == NULL)
        return 0;

    IExec->SetSignal(0, SIGF_SINGLE);
    p->waiter = IExec->FindTask(NULL);
    p->quit = TRUE;
    while (p->chip != NULL)
        IExec->Wait(SIGF_SINGLE);
    if (p->blocks)
        IExec->DebugPrintF("[kbnull] %lu blocks, peak %lu\n", p->blocks, p->peak);

    IExec->FreeSysObject(ASOT_INTERRUPT, p->softint);
    IExec->FreeVec(p->mixbuf);
    IExec->FreeVec(p->dma[0]);
    IExec->FreeVec(p);
    ctrl->ahiac_DriverData = NULL;
    return 0;
}

static uint32 drv_Start(struct AHIsubIFace *Self, uint32 flags, struct AHIAudioCtrlDrv *ctrl)
{
    struct DrvBase *base = base_of(Self);
    struct ExecIFace *IExec = base->IExec;

    drv_Stop(Self, flags, ctrl);          /* Start may be called twice without a Stop */
    if (!(flags & AHISF_PLAY))
        return AHIE_OK;

    struct Playback *p = IExec->AllocVecTags(sizeof(*p), AVT_Type, MEMF_SHARED,
        AVT_Lock, TRUE, AVT_ClearWithValue, 0, TAG_DONE);
    if (p == NULL)
        return AHIE_NOMEM;
    ctrl->ahiac_DriverData = p;           /* from here on AHIsub_Stop cleans up */
    p->base = base;
    p->ctrl = ctrl;

    uint32 half = ctrl->ahiac_MaxBuffSamples * 4;         /* 16 bit stereo */
    p->mixbuf = IExec->AllocVecTags(ctrl->ahiac_BuffSize, AVT_Type, MEMF_SHARED,
        AVT_Lock, TRUE, AVT_Alignment, 64, TAG_DONE);
    p->dma[0] = IExec->AllocVecTags(half * 2, AVT_Type, MEMF_SHARED, AVT_Lock, TRUE,
        AVT_Contiguous, TRUE, AVT_Alignment, 64, AVT_ClearWithValue, 0, TAG_DONE);
    p->softint = IExec->AllocSysObjectTags(ASOT_INTERRUPT,
        ASOINTR_Code, play_softint, ASOINTR_Data, p, ASOINTR_SoftInt, TRUE,
        ASOINTR_Name, DRVNAME, TAG_DONE);
    if (!p->mixbuf || !p->dma[0] || !p->softint)
        return AHIE_NOMEM;
    p->dma[1] = p->dma[0] + half;
    p->frames[0] = p->frames[1] = ctrl->ahiac_BuffSamples;  /* begin with silence */

    IExec->Forbid();                      /* p->chip is set before the task runs */
    p->chip = IExec->CreateTaskTags(DRVNAME " chip", 100, chip_task, 16384,
                                    AT_Param1, p, TAG_DONE);
    IExec->Permit();
    return p->chip ? AHIE_OK : AHIE_UNKNOWN;
}

static uint32 drv_Update(struct AHIsubIFace *Self UNUSED, uint32 flags UNUSED,
                         struct AHIAudioCtrlDrv *ctrl UNUSED)
{
    return 0;                             /* the loop reads the fields every time */
}

/* SetVol, SetFreq, SetSound, SetEffect, LoadSound, UnloadSound: "AHI, do it yourself".
 * One function fits all six slots, because it ignores its arguments. */
static uint32 drv_Unknown(struct AHIsubIFace *Self UNUSED)
{
    return AHIS_UNKNOWN;
}

static int32 drv_GetAttr(struct AHIsubIFace *Self UNUSED, uint32 attr, int32 arg, int32 def,
                         struct TagItem *tags UNUSED, struct AHIAudioCtrlDrv *ctrl UNUSED)
{
    switch (attr)
    {
        case AHIDB_Bits:            return 16;
        case AHIDB_Frequencies:     return NRATES;
        case AHIDB_Frequency:       return rates[arg];
        case AHIDB_Index:           return nearest(arg);
        case AHIDB_Author:          return (int32)"Knowledge base example";
        case AHIDB_Copyright:       return (int32)"Public Domain";
        case AHIDB_Version:         return (int32)VSTRING "\r\n";
        case AHIDB_Annotation:      return (int32)"Plays into nothing";
        case AHIDB_Record:          return FALSE;
        case AHIDB_FullDuplex:      return FALSE;
        case AHIDB_Realtime:        return TRUE;
        case AHIDB_MinOutputVolume: return 0x10000;
        case AHIDB_MaxOutputVolume: return 0x10000;
        case AHIDB_Outputs:         return 1;
        case AHIDB_Output:          return (int32)"Nowhere";
        default:                    return def;
    }
}

static int32 drv_HardwareControl(struct AHIsubIFace *Self UNUSED, uint32 attr, int32 arg UNUSED,
                                 struct AHIAudioCtrlDrv *ctrl UNUSED)
{
    return attr == AHIC_OutputVolume_Query ? 0x10000 : FALSE;
}

/* ---- library management ---- */

static uint32 iface_Obtain(struct Interface *Self)  { return ++Self->Data.RefCount; }
static uint32 iface_Release(struct Interface *Self) { return --Self->Data.RefCount; }

static struct Library *lib_Open(struct LibraryManagerInterface *Self, uint32 version UNUSED)
{
    struct Library *lib = Self->Data.LibBase;
    struct ExecIFace *IExec = ((struct DrvBase *)lib)->IExec;

    IExec->Forbid();
    lib->lib_OpenCnt++;
    lib->lib_Flags &= ~LIBF_DELEXP;
    IExec->Permit();
    return lib;
}

static APTR lib_Expunge(struct LibraryManagerInterface *Self)
{
    struct DrvBase *base = (struct DrvBase *)Self->Data.LibBase;
    struct ExecIFace *IExec = base->IExec;

    if (base->lib.lib_OpenCnt > 0)
    {
        base->lib.lib_Flags |= LIBF_DELEXP;
        return NULL;
    }
    APTR seglist = (APTR)base->segList;
    IExec->Remove(&base->lib.lib_Node);
    IExec->DropInterface((struct Interface *)base->IUtility);
    IExec->CloseLibrary(base->UtilityBase);
    IExec->DeleteLibrary(&base->lib);
    return seglist;
}

static APTR lib_Close(struct LibraryManagerInterface *Self)
{
    struct Library *lib = Self->Data.LibBase;
    struct ExecIFace *IExec = ((struct DrvBase *)lib)->IExec;
    APTR seglist = NULL;

    IExec->Forbid();        /* nobody may open between the test and the expunge */
    if (--lib->lib_OpenCnt == 0 && (lib->lib_Flags & LIBF_DELEXP))
        seglist = lib_Expunge(Self);
    IExec->Permit();
    return seglist;
}

static struct Library *lib_Init(struct Library *lib, APTR seglist, struct Interface *exec)
{
    struct DrvBase *base = (struct DrvBase *)lib;
    struct ExecIFace *IExec = (struct ExecIFace *)exec;

    lib->lib_Node.ln_Type = NT_LIBRARY;
    lib->lib_Node.ln_Name = (STRPTR)DRVNAME;
    lib->lib_Flags        = LIBF_SUMUSED | LIBF_CHANGED;
    lib->lib_Version      = VERSION;
    lib->lib_Revision     = REVISION;
    lib->lib_IdString     = (APTR)VSTRING;

    base->segList     = (BPTR)seglist;
    base->IExec       = IExec;
    base->owner       = NULL;
    base->UtilityBase = IExec->OpenLibrary("utility.library", 50);
    base->IUtility    = (struct UtilityIFace *)
        IExec->GetInterface(base->UtilityBase, "main", 1, NULL);
    /* a real driver looks for its PCI card here */
    if (base->IUtility == NULL)
    {
        IExec->CloseLibrary(base->UtilityBase);
        IExec->DeleteLibrary(lib);
        return NULL;
    }
    return lib;
}

static const APTR manager_vectors[] =
{
    iface_Obtain, iface_Release, NULL, NULL,
    lib_Open, lib_Close, lib_Expunge, NULL,
    (APTR)-1
};

static const struct TagItem manager_tags[] =
{
    { MIT_Name,        (uint32)"__library" },
    { MIT_VectorTable, (uint32)manager_vectors },
    { MIT_Version,     1 },
    { TAG_DONE,        0 }
};

static const APTR main_vectors[] =        /* the order of struct AHIsubIFace */
{
    iface_Obtain, iface_Release, NULL, NULL,
    drv_AllocAudio, drv_FreeAudio, drv_Disable, drv_Enable,
    drv_Start, drv_Update, drv_Stop,
    drv_Unknown, drv_Unknown, drv_Unknown, drv_Unknown, drv_Unknown, drv_Unknown,
    drv_GetAttr, drv_HardwareControl,
    (APTR)-1
};

static const struct TagItem main_tags[] =
{
    { MIT_Name,        (uint32)"main" },
    { MIT_VectorTable, (uint32)main_vectors },
    { MIT_Version,     1 },
    { TAG_DONE,        0 }
};

static const struct TagItem *const interfaces[] = { manager_tags, main_tags, NULL };

static const struct TagItem lib_tags[] =
{
    { CLT_DataSize,      sizeof(struct DrvBase) },
    { CLT_InitFunc,      (uint32)lib_Init },
    { CLT_Interfaces,    (uint32)interfaces },
    { CLT_NoLegacyIFace, TRUE },
    { TAG_DONE,          0 }
};

static const struct Resident drv_res USED =
{
    RTC_MATCHWORD,
    (struct Resident *)&drv_res,
    (APTR)(&drv_res + 1),
    RTF_NATIVE | RTF_AUTOINIT,
    VERSION,
    NT_LIBRARY,
    0,
    DRVNAME,
    "\0$VER: " VSTRING "\r\n" + 7,
    (APTR)lib_tags
};
```

Failure needs no cleanup of its own. `drv_Start()` returns `AHIE_NOMEM` in the middle, because `AHIsub_Stop()` always follows. In return, `drv_Stop()` and `drv_FreeAudio()` must accept every half-built state. `Start` can also come twice without a `Stop` between, hence its first line.

`AHIsub_FreeAudio()` compares the owner, because it is also called for the client that was refused. Without the test, the loser would release the winner's card.

And note the two lengths: `MaxBuffSamples` is for the allocation, `BuffSamples` for the pass. The second changes when the player changes its rate.

---

## Step 2: The Mode File

AHI finds a driver only through a mode file, an IFF `FORM` of type `AHIM`:[^mode]

| Chunk | Content |
|---|---|
| `AUDN` | driver name without `.audio`, zero-terminated |
| `AUDD` | driver-specific data, optional |
| `AUDM` | a tag list for one mode, followed by its strings; one chunk per mode |

The tags are the `AHIDB_` tags that `AHI_GetAudioAttrs()` returns. Tags built on `AHI_TagBaseR` have bit 15 set, which means *relative*: `AHIDB_Name` holds the offset of the name from the start of the chunk. This program writes the file:

```c
#include <stdio.h>
#include <stddef.h>
#include <devices/ahi.h>
#include <libraries/ahi_sub.h>
#include <utility/tagitem.h>

/* Tag items with the 0x8000 bit in the tag (AHI_TagBaseR) hold an offset
 * from the start of the chunk instead of a pointer. */
struct Mode
{
    struct TagItem tags[6];
    uint32         end;                   /* TAG_DONE without ti_Data is enough */
    char           name[32];
};

static const struct Mode mode =
{
    {
        { AHIDB_AudioID, 0x7FFF0002 },
        { AHIDB_Volume,  TRUE },
        { AHIDB_Panning, TRUE },
        { AHIDB_Stereo,  TRUE },
        { AHIDB_HiFi,    TRUE },
        { AHIDB_Name,    offsetof(struct Mode, name) }
    },
    TAG_DONE,
    "KBNull:HiFi 16 bit stereo++"
};

static void chunk(FILE *f, uint32 id, const void *data, uint32 size)
{
    uint32 head[2] = { id, size };

    fwrite(head, sizeof(head), 1, f);
    fwrite(data, 1, size, f);
    if (size & 1)
        fputc(0, f);
}

int main(int argc, char **argv)
{
    static const char driver[] = "kbnull";        /* DEVS:AHI/kbnull.audio */
    uint32 form[3] = { ID_FORM, 0, ID_AHIM };
    FILE *f = argc == 2 ? fopen(argv[1], "wb") : NULL;

    if (f == NULL)
        return 10;
    fwrite(form, sizeof(form), 1, f);
    chunk(f, ID_AUDN, driver, sizeof(driver));
    chunk(f, ID_AUDM, &mode, sizeof(mode));       /* one AUDM chunk per mode */
    form[1] = ftell(f) - 8;
    rewind(f);
    fwrite(form, sizeof(form), 1, f);
    return fclose(f) == 0 ? 0 : 10;
}
```

The file that the program writes, byte by byte:

<img src="assets/mode_file_layout.svg" width="980" alt="A file of 120 bytes: the IFF header FORM AHIM in bytes 0 to 11, the chunk AUDN with the name kbnull from byte 12, the chunk AUDM from byte 28 with six tag items, an end tag at 84 and the name of the mode at 88; the value 52 of the tag AHIDB_Name is the distance from the chunk data at 36 to the name">

*The lower row enlarges the `AUDM` chunk. The arrow is the relative tag at work: 52 is not an address but a distance inside the chunk.*[^layout]

The upper 16 bits of an AudioID are assigned by the author of AHI. `0x7FFF` is a private choice for a test on your own machine; do not distribute it. We do not know how a new number is assigned today, and the AHI documents in the SDK do not say.

For a driver that you must ship anyway, our advice, which no document backs, is this: choose an upper half that no installed mode uses, and make it easy to change. List the families in use with `AHI_NextAudioID()` on every system you can reach and compare with the [table of shipped drivers](../09_devices/ahi_audio.md#audioids); the shipped families are small numbers, so a high value below `0x7FFF` is the least likely to collide. Name the number in the documentation of the driver. It lives only in the mode file, so a collision is repaired by a new mode file without touching the driver. Programs do not hard-code AudioIDs; users whose settings store the old number choose the mode again.

---

## Step 3: Build and Try

```sh
ppc-amigaos-gcc -mcrt=newlib -std=gnu99 -O2 -Wall -Wextra \
    -nostartfiles -o kbnull.audio kbnull.c
ppc-amigaos-strip --strip-debug kbnull.audio
ppc-amigaos-gcc -mcrt=newlib -O2 -o mkmode mkmode.c -lauto
```

For a trial, leave the system disk alone. An assign can have a second directory, and `AddAudioModes` adds one mode file to the running database:

```text
MakeDir RAM:kbd RAM:kbd/AHI
Copy kbnull.audio RAM:kbd/AHI
mkmode RAM:kbd/KBNULL
Assign DEVS: RAM:kbd ADD
AddAudioModes RAM:kbd/KBNULL
```

A permanent driver goes to `DEVS:AHI/`, its mode file to `DEVS:AudioModes/`.

A client that allocates the mode with a 100 Hz player and plays for two seconds should see this:[^try]

| Check | Result |
|---|---|
| Mode `0x7FFF0002` in the database | present, with name, version and output name from the driver |
| Maximum channels | 128, although the driver does not answer that question: the default comes from AHI |
| `AHI_AllocAudio()`, 44100 Hz, 100 Hz player | succeeds |
| Second `AHI_AllocAudio()` | `NULL` |
| Player calls in 2 seconds | 200 |
| Blocks and peak in the serial log | `[kbnull] 201 blocks, peak 1500` |
| Memory flush after use | driver expunged and loaded again at the next open |

The peak checks the data path. The sound was a square wave of 12000. Half volume, center position and two allocated channels each halve it, which leaves 1500.

---

## Step 4: Put a Card Behind It

Four places change.

**Find the card** in `lib_Init()`: open expansion.library, call `FindDeviceTags()`, `Lock()` the card and switch on bus mastering. An AHI driver is a library without a task of its own, so it has no better place for the lock: it locks in the init function and unlocks in the expunge function. These two can run in different tasks, and the lock belongs to a task. Whether `Unlock()` from another task is accepted is not documented and was not tested here; the rule and its reason are in [PCI Drivers, step 2](pci_drivers.md#step-2-claim-it).

If there is no card, clean up and return `NULL`; AHI then leaves out the modes. This is what the shipped drivers do. The guidelines of the autodoc ask for the opposite: a driver should open even if its hardware is missing, and a failing init is only tolerated when a needed library cannot be opened. **Follow the shipped drivers.** That is our advice, not a documented rule. Its reasons: the behavior is the one that ahi.device 6.6 meets in every driver of the system, the absent card then shows as a harmless `Library "x.audio" not found` in the log, and a driver that opens without hardware has to refuse in `AHIsub_AllocAudio()` instead, a path that the shipped drivers never take, because without a card they are not in memory.

**Replace the task** by an interrupt server. Sound cards share interrupt lines, so the server must recognize its own card and return 0 otherwise. How to install it is in [PCI Drivers, step 5](pci_drivers.md#step-5-install-the-interrupt-server); what a server may call and touch is in [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md#writing-an-interrupt-server), and the interrupt numbers of the machines are in [Interrupts and Timers](../01_hardware/x5000/interrupts_and_timers.md). The register names here are placeholders:

```c fragment
static uint32 card_irq(struct ExceptionContext *ctx, struct ExecBase *sys, APTR data)
{
    struct Playback *p = data;
    uint32 status = read_status(p);

    if (!(status & PLAY_IRQ))
        return 0;                         /* another device on this line */
    acknowledge(p, PLAY_IRQ);
    p->playing = dma_position(p) >= p->half_bytes;    /* ask the card, do not toggle */
    p->base->IExec->Cause(p->softint);
    return 1;
}
```

Reading the position from the card is better than toggling a variable: after one lost interrupt a toggled variable stays wrong for the rest of the song.

**Give the card physical addresses.** The skeleton already allocates one locked, contiguous block, aligned to the 64-byte cache line of the X5000. Use `StartDMA()` and `GetDMAList()` for its physical address, and `EndDMA()` in `AHIsub_Stop()`. The registers take the address in little-endian byte order.

**Flush the cache** for the half that was just filled, before the card reaches it: `IExec->CacheClearE(p->dma[half], n * 4, CACRF_ClearD)`. Without it a card whose DMA does not snoop the data cache would play crackling remains of older buffers. Whether PCI DMA snoops on a real X5000 is unknown to us, and an emulator models no data cache, so a clean run there proves nothing.

### Recording

Allocate a second pair of halves for `AHISF_RECORD`. After each interrupt, convert the finished half to big-endian `AHIST_S16S`, whatever the card delivers, and call `ahiac_SamplerFunc` with a `struct AHIRecordMessage`. The buffer must stay untouched until the next call. Return `AHISF_CANRECORD` and answer `AHIDB_Record`, `AHIDB_FullDuplex` and `AHIDB_MaxRecordSamples`.

Start and stop both directions independently. `sb128.audio` 5.23 switches off all interrupts when one direction stops, which kills the other.

### Reset, Several Cards, Volume

- **Reset.** Stop the DMA of the card when the machine restarts. Otherwise the card goes on reading, or for recording *writing*, memory while the new system starts. The call for it is `AddResetCallback()`; its prototype, the context of the callback and an example are in [Stopping the Card at a Reboot](pci_drivers.md#stopping-the-card-at-a-reboot). Add the callback when the card is found and remove it in the expunge function.
- **Several cards.** Bits 12–15 of the AudioID are the board number. Read `AHIDB_AudioID` from the tag list in `AHIsub_AllocAudio()` and keep one owner per card.
- **Volume.** Answer the `AHIDB_Min…` and `AHIDB_Max…` pairs with `0x10000` for a fixed 1.0.

---

## Best Practices

1. Get library, mode file and loop to work without a card first.
2. Mix in a software interrupt, and only acknowledge and call `Cause()` in the interrupt server.
3. Read `ahiac_BuffSamples` after the player hook, and play exactly that many frames.
4. Allocate for `ahiac_MaxBuffSamples`, not for `ahiac_BuffSamples`.
5. Call hooks with `CallHookPkt()`, because they may be 68k code.
6. Make `AHIsub_Stop()` and `AHIsub_FreeAudio()` accept every half-built state.
7. Ask the card for its position instead of toggling a variable.
8. Report the rate that the card really has in `ahiac_MixFreq`.
9. Stop the DMA in a reset callback.

---

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| `Library "x.audio" not found` in the serial log | normal for an absent card; otherwise `lib_Init()` returned `NULL`, or the name in `AUDN` is wrong |
| The mode is missing, the driver opens | the mode file was not added: run `AddAudioModes`, or restart |
| The mode is listed, `AHI_AllocAudio()` fails | `AHISF_ERROR` returned: the owner was not cleared by an earlier client |
| Sound for one period, then silence | interrupt not acknowledged or not re-enabled |
| The machine freezes at the first sound | the card's interrupt is never acknowledged: the server does not recognize it, or loops on a status bit that it does not clear |
| Noise with the rhythm of the music | byte order: 16-bit samples not swapped |
| Clicks at the block rate | the wrong half is filled, or its length is not `ahiac_BuffSamples` |
| Tempo wrong, pitch right | the loop rounds `ahiac_BuffSamples` |
| Pitch wrong, tempo wrong | the card's real rate is not the `ahiac_MixFreq` that was reported |

---

## Pitfalls

### 1. Mixing in the Hardware Interrupt

```c fragment
/* Wrong, in the interrupt server */
call(p, ctrl->ahiac_MixerFunc, p->mixbuf);
/* Right */
IExec->Cause(p->softint);
```

The first version works on a fast machine with one channel. With 32 channels the mixer takes a good part of the period, and all other interrupts of the machine wait.

### 2. Freeing Buffers While the Loop Runs

```c fragment
p->quit = TRUE;
IExec->FreeVec(p->mixbuf);               /* wrong: the loop may be using it */

p->quit = TRUE;                          /* right */
while (p->chip != NULL)
    IExec->Wait(SIGF_SINGLE);
IExec->FreeVec(p->mixbuf);
```

First stop the source of interrupts, then remove the server, then free. The skeleton waits until its chip task has gone; a software interrupt runs to its end before any task continues, so none can be in the middle at that point.

### 3. The Rounded Block

```c fragment
n = (ctrl->ahiac_BuffSamples + 63) & ~63;    /* wrong: changes the tempo */
n = ctrl->ahiac_BuffSamples;                 /* right */
```

With `AHISF_TIMING` the length of the block is the clock of the player. If the card can play only blocks of a fixed length, leave out this flag and keep time with a timer of your own.

### 4. The Autodoc Taken Literally

`ahi_sub.doc` gives 68k registers (`A0`, `A2`) and CPU flags as results. On AmigaOS 4 the methods are ordinary C functions, and `ahiac_PreTimer` and `ahiac_PostTimer`, which expect values in registers, are replaced by the two hooks with `Func` in their names, new in V6.

---

## Compared With Other Systems

| | AHI on AmigaOS 4 | ALSA on Linux |
|---|---|---|
| Form of the driver | library with an interface | kernel module |
| Finding the card | the driver searches when it is opened | the kernel calls `probe()` |
| Format of the samples | that of the mixer; the driver converts | negotiated with `hw_params` |
| Position within a block | nobody asks | `pointer()` callback |
| A late buffer | nobody notices except the listener | detected and reported as an underrun |
| Mixing | AHI, in the context that the driver provides | in user space, or by the card |

AHI drivers for AmigaOS 3.x have the same functions, but they receive their arguments in 68k registers and are called through a jump table, see [pitfall 4](#4-the-autodoc-taken-literally).[^compare]

---

## FAQ

**Can I write the driver without documentation of the chip?** No. AHI hides the applications from you, not the hardware.

**Do I have to implement recording?** No. Leave out `AHISF_CANRECORD` and answer `AHIDB_Record` with FALSE, as the example does.

---

## References

- SDK 54.25: `libraries/ahi_sub.h`, `interfaces/ahi_sub.h`, `devices/ahi.h`; `Examples/AHI/Extras/CloneAudioModes`
- AutoDocs: `ahi_sub.doc`, `utility.doc/CallHookPkt`, `exec.doc/Cause`, `exec.doc/AddIntServer`, `exec.doc/StartDMA`
- x5000-emu, `research/ahi-drivers` (CMI8738 5.18, sb128 5.23, oxygenhd 4.1), `docs/audio.md`

## See Also

- [Sound — AHI, audio.device and the Path to the Card](../09_devices/ahi_audio.md)
- [PCI Drivers](pci_drivers.md)
- [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md): rules for the interrupt server and the software interrupt
- [Interrupts and Timers](../01_hardware/x5000/interrupts_and_timers.md): interrupt numbers of the machines
- [Driver Models](driver_models.md)
- [Writing a Library](../04_executables/writing_a_library.md)

[^contract]: `ahi_sub.doc`, with the structure from `libraries/ahi_sub.h` and the interface from `interfaces/ahi_sub.h`.
[^shipped]: Disassembly of CMI8738.audio 5.18, sb128.audio 5.23 and oxygenhd.audio 4.1, in x5000-emu, `research/ahi-drivers`. The defect of `sb128.audio` when recording and playing is from the same source.
[^loop]: `ahi_sub.doc/AHIsub_Start` and `utility.doc/CallHookPkt`; the order in the shipped drivers from their disassembly. How long a fill takes was not measured.
[^mode]: Chunks from `libraries/ahi_sub.h`, compared with a dump of `DEVS:AudioModes/SB128`.
[^layout]: Calculated from the program above for the SDK compiler: a `struct TagItem` has 8 bytes, so `sizeof(struct Mode)` is 84 and the name begins at offset 52. The file itself was not dumped; AHI showed the mode with its name, see step 3.
[^try]: Observed on the emulated X5000 with exec 53.89 and ahi.device 6.6, the block count in the serial log. The advice to open without hardware, which step 4 mentions, is in `ahi_sub.doc`, `--background--`; the crackling without a cache flush is our conclusion from the write-back cache.
[^compare]: Linux: [Writing an ALSA Driver](https://docs.kernel.org/sound/kernel-api/writing-an-alsa-driver.html) for `probe()`, `hw_params`, `pointer()` and cards with several playback substreams; [ALSA PCM interface](https://www.alsa-project.org/alsa-doc/alsa-lib/pcm.html) for the underrun; [`dmix`](https://www.alsa-project.org/alsa-doc/alsa-lib/pcm_plugins.html) for mixing in user space. AmigaOS 3.x: [autodoc of the AHI drivers](https://www.lysator.liu.se/ahi/v4-site/files/ahi/doc/ahi_sub.html).
