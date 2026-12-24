[← Home](../README.md) · [Devices](README.md)

# Sound: AHI, audio.device and the Path to the Card

> **Type**: concept
> **Applies to**: AmigaOS 4.1 Final Edition; measured with ahi.device 6.6 and audio.device 53.3 on the emulated X5000 with an ES1370 PCI card

## Overview

On a classic Amiga, a program played sound by programming Paula: four DMA channels, 8-bit samples, chip memory, and `audio.device` as a thin allocator above them. No machine designed for PowerPC has a Paula, and an X5000 has no built-in sound at all: a PCI or PCIe card has to provide it. So sound on these machines is a software matter from end to end.

The system component is **AHI** (`DEVS:ahi.device`, by Martin Blom), once an add-on for 3.x. A program hands it samples in any format and rate. A software mixer combines them into one stream. A driver library in `DEVS:AHI/` copies the stream into a DMA (direct memory access) buffer, and the card's interrupt asks for more. `audio.device` still exists, but on these machines it is now a client of AHI: 19 KB of code that acts like Paula in software.

Two consequences surprise newcomers. First, `ahi.device` is a device *and* a library: the same base serves `CMD_WRITE` and has an interface with 28 functions. Second, a card belongs to **one** client at a time. Programs share it only if all of them use the same device unit.

## The Path of a Sample

```mermaid
flowchart TB
    OLD["Old program"] --> AD["audio.device 53.3, Paula in software"]
    AH["Shell or script"] --> HD["AUDIO: handler, 68k code"]
    P1["Player"] -->|"CMD_WRITE"| UNIT
    AD -->|"CMD_WRITE"| UNIT
    HD --> UNIT
    subgraph DEV["ahi.device"]
        UNIT["Unit 0 to 3, own process, priority 50"] --> CORE["Allocated audio mode and mixer"]
        LOW["IAHI functions, AHI_NO_UNIT"] --> CORE
        DB["Audio mode database"] -.-> CORE
    end
    P2["Game, tracker"] --> LOW
    CORE -->|"AHIsub_ calls and hooks"| DRV["DEVS:AHI/sb128.audio"]
    DRV -->|"little-endian DMA buffer"| CARD["Sound card"]
    CARD -->|"interrupt per half buffer"| DRV
```

One period of playback, in the order in which it happens:

```mermaid
sequenceDiagram
    participant C as Card
    participant I as Driver interrupt server
    participant S as Driver software interrupt
    participant M as AHI mixer hook
    participant A as Client
    C->>I: half buffer played, interrupt
    I->>C: acknowledge
    I->>S: Cause()
    S->>A: PlayerFunc hook
    A-->>S: AHI_SetFreq(), AHI_SetSound() ...
    S->>M: MixerFunc hook, BuffSamples frames
    M->>A: SoundFunc hook when a sound has begun
    M-->>S: big-endian mix buffer
    S->>S: convert to little-endian, flush data cache
    Note over C: the other half plays meanwhile
```

1. **The card plays half of a ring buffer** and raises its interrupt line.
2. **The interrupt server** of the driver acknowledges the card and calls `Cause()`. It does no mixing: the driver autodoc asks for exactly that `[AutoDoc ahi_sub.doc/AHIsub_Start]`.
3. **A software interrupt** calls the client's `PlayerFunc`, then AHI's mixer. The mixer writes 16-bit or 32-bit big-endian frames.
4. **The driver converts** the frames for the card. PCI cards read little-endian samples, so the usual driver swaps bytes and then flushes the data cache, because samples that are still in a write-back cache may not reach the DMA engine `[RE: x5000-emu, research/ahi-drivers, CMI8738 5.18 and sb128 5.23]`.
5. **For a device unit**, the client is the unit process of ahi.device. It replies to finished requests and starts linked ones. Its name is `ahi.device Unit Process`, and ahi.device creates it with `NP_Priority` 50 `[RE: ahi.device 6.6, .text+0x2398]`, above input.device at 20.

The context of step 3 was measured. A `PlayerFunc` that recorded `FindTask(NULL)` saw whatever task had been interrupted (`idle.task`, or an unrelated Shell), and its stack pointer was outside the stack of the program that installed the hook `[Live: ahi.device 6.6, sb128.audio 5.23]`. Hooks therefore run in interrupt context and obey its rules: no `Wait()`, no memory allocation, no DOS. A few drivers mix in a task instead (`oxygenhd.audio` 4.1, priority 20), so a hook must not rely on running above all tasks either `[RE: x5000-emu, research/ahi-drivers/oxygenhd]`.

## Modes, Drivers and Preferences

### AudioIDs

An **AudioID** names a mode, the way a ModeID names a screen mode. The upper 16 bits are the hardware family, assigned by the author of AHI. In the lower half, bits 12–15 select the board when several equal cards are present: the SDK tool `CloneAudioModes` turns `0x001E0002` into `0x001E1002` for a second card `[SDK Examples/AHI/Extras/CloneAudioModes/README]`.

| Driver | Version | AudioID family | Hardware |
|---|---|---|---|
| `sb128.audio` | 5.23 | `0x0034` | Ensoniq ES1370, ES1371, Creative CT5880, Ectiva EV1938 |
| `CMI8738.audio` | 5.18 | `0x0035` | C-Media CMI8738 |
| `emu10kx.audio` | 6.7 | `0x001E` | Creative Sound Blaster Live!, Audigy |
| `Envy24.audio` | 5.3 | `0x0037` | ICEnsemble ICE1712 |
| `Envy24HT.audio` | 5.23 | `0x0036` | VIA VT1724 |
| `fm801.audio` | 5.4 | `0x0032` | Fortemedia FM801 |
| `solo_one.audio` | 5.4 | `0x0009` | ESS Solo-1 |
| `cs4281.audio` | 5.7 | `0x0200`, modes `0x0011`–`0x0014` | Cirrus Logic CS4281 |
| `via-ac97.audio` | 5.x | `0x0200`, modes from `0x0001` | VIA 686B southbridge (AmigaOne XE) |
| `oxygenhd.audio` | 4.1 | `0x0042` | C-Media CMI8788 |
| `hdaudio.audio` | 6.23 | `0x003E` | AMD SB600 southbridge (AmigaOne X1000) |
| `a1222.audio` | 6.3 | `0x0046` | the A1222 board; chip not identified here |
| `device.audio` | 6.2 | `0x0003` | none: plays through an AHI unit |
| `filesave.audio` | 6.5 | `0x0001` | none: writes a sound file |

*Drivers seen on an X5000 system disk `[RE: x5000-emu, docs/audio.md §1, §3.10]`. The southbridge drivers have nothing to drive in an X5000.*

An AudioID family is thus not proof of one driver: the CS4281 and the VIA driver share `0x0200` and differ in the mode number.

### The Mode Database

A file in `DEVS:AudioModes/` lists the modes of one driver. The first program that opens ahi.device triggers the scan; on a stock system that is the start-up sound of `S:Startup-Sequence`. AHI reads each mode file, opens the driver named in it, and adds the modes if the driver opens.

This is where hardware detection happens. A driver whose card is absent fails in its library initialization, and its modes never appear. The serial log shows it as a series of `No cards found! :-(` and `Library "via-ac97.audio" not found`, which look like errors and are not `[Live: debug kernel 53.89]`. The driver autodoc says the opposite, that a driver should open even without its hardware `[AutoDoc ahi_sub.doc]`. The shipped drivers do not follow it, and programs profit: what `AHI_NextAudioID()` returns is what can play.

On the test system the database held the four `device.audio` modes, the `filesave.audio` modes, and one hardware mode `[Live]`:

| Property | `0x00340002`, "SB128:HiFi 16 bit stereo++" |
|---|---|
| Output | 16 bits |
| Rates | 11, from 5500 to 48000 Hz |
| Channels | up to 128 |
| Full duplex, realtime | yes, yes |
| Record buffer | 1024 frames |

In mode names, "HiFi" means a mixer with 32-bit intermediate samples, and "++" free panning.

### Units and ahi.prefs

A device unit is not a card but a *preset*: `ENV:Sys/ahi.prefs` maps each unit to an AudioID, a rate and a channel count. It is an IFF `PREF` file with one `AHIG` chunk (global) and one `AHIU` chunk per unit `[SDK devices/ahi.h]`:

```c sdk=devices/ahi.h
struct AHIUnitPrefs
{
	UBYTE	ahiup_Unit;
	UBYTE   ahiup_Obsolete;                         /* Was ahiup_ScaleMode */
	UWORD	ahiup_Channels;
	ULONG	ahiup_AudioMode;
	ULONG	ahiup_Frequency;
```

Units 0 to 3 are for the device interface. The fifth entry, unit 255 (`AHI_NO_UNIT`), is the "music" unit: its mode is the answer to `AHI_DEFAULT_ID` in the low-level interface. On the test system all five name the same card at 48000 Hz, the units with 16 channels and the music unit with 1 `[Live]`.

AHI reads the file again when a unit is opened, so a changed file in `ENV:` works without a reboot `[RE: x5000-emu, docs/audio.md §3.10]`. If the entry names a card that is not installed, the open fails and the system is silent, although the card and its driver are fine. This is the first thing to check after changing a card.

## Two Interfaces

### Device: Streams

A request is a `struct AHIRequest`, an extended `IOStdReq`:

```c sdk=devices/ahi.h
struct AHIRequest
{
	struct	IOStdReq	 ahir_Std;		/* Standard IO request */
	UWORD			 ahir_Version;		/* Needed version */
	ULONG			 ahir_Type;		/* Sample format */
	ULONG			 ahir_Frequency;	/* Sample/Record frequency */
	Fixed			 ahir_Volume;		/* Sample volume */
	Fixed			 ahir_Position;		/* Stereo position */
	struct AHIRequest 	*ahir_Link;		/* For double buffering */
};
```

(Private fields omitted.) The structure is packed to 2 bytes and is 80 bytes long. `ahir_Version` is read during `OpenDevice()`: set it to 6 before the call to use 32-bit samples and a valid `io_Actual` after an abort `[AutoDoc ahi.doc/CMD_WRITE]`.

| Command | Effect | Scope |
|---|---|---|
| `CMD_WRITE` | play, mixed with everything else on the unit | this request |
| `CMD_READ` | record, converted to the wanted format and rate | this request |
| `CMD_STOP`, `CMD_START` | hold and release all writes; they nest | **all programs** |
| `CMD_FLUSH`, `CMD_RESET` | abort all requests; reset also rereads the prefs | **all programs** |
| `NSCMD_DEVICEQUERY` | lists the commands above | — |

`ahir_Link` makes gapless streams. A request that links to an earlier one starts when that one ends, on the exact sample. Two requests with one buffer each are enough.

### Library: Channels

With `AHI_NO_UNIT`, no unit is opened; the program gets the interface `main` from the device base and controls the mixer itself: allocate a mode with `AHI_AllocAudio()`, load up to 65535 sounds, and start, retune or pan channels at any time. A `PlayerFunc` hook is called at a fixed rate, which is how a music player keeps time. This is the interface for games and trackers.

The values that AHI computed for a 50 Hz player are typical `[Live]`: mixing rate 48000 Hz, 960 frames per pass (48000 / 50), and a 7760-byte mix buffer of 32-bit stereo frames. The hook ran 50 times per second, with single intervals between 10 and 28 ms (emulated).

### When to Use Which

| Situation | Use |
|---|---|
| Play a file, a stream, a system sound | device, unit 0, two linked requests |
| Record | device, `CMD_READ` (not tested here: the emulator had no input) |
| Notes and effects with exact timing | low-level interface |
| Low-level program that must share the card | low-level interface with a `device.audio` mode; not for latencies below 20 ms `[SDK Documentation/AHI/ChangeLog]` |
| Render to a file, faster than real time | low-level interface with a `filesave.audio` mode; opens a file requester |
| Port of an old Paula program | audio.device; see [below](#audiodevice-without-paula) |

## Who Can Play at the Same Time

| First client | Second client | Result |
|---|---|---|
| unit 0 | unit 0 | both play, mixed |
| unit 0 | unit 1, same card | `OpenDevice()` fails with −1 |
| unit 0, open but silent | low-level, same card | `AHI_AllocAudio()` returns `NULL` |
| low-level | unit 0, same card | `OpenDevice()` fails with −1 |
| low-level | low-level, same card | `AHI_AllocAudio()` returns `NULL` |
| unit 0 | low-level, `device.audio` mode for unit 0 | both play, mixed |

*Measured with one ES1370 `[Live: ahi.device 6.6, sb128.audio 5.23]`.*

The reason is in the driver contract. The driver claims its card in `AHIsub_AllocAudio()` and refuses the next caller. ahi.device allocates a mode once **per unit** and shares it among all openers of the unit. Different units mean different allocations, hence different cards.

So the rule for applications: open unit 0 unless the user chose another one, close it when idle, and treat a failed open as a normal state. AHI does not free the card of a crashed program: the card stayed claimed until the reboot `[Live]`.

### Volume

The two interfaces scale differently. In a measurement with 1, 2, 4, 8 and 16 allocated channels but only one playing, the low-level mixer divided the amplitude by the number of *allocated* channels, although the global scale mode in the prefs was `AHI_SCALE_FIXED_0_DB` `[Live, peak of the mix buffer]`. So `AHIA_Channels, 16` costs 24 dB: allocate what you need. The device interface does not have this effect. It scales by the number of openers and of active requests `[SDK Documentation/AHI/ChangeLog, 2003-07-06]`, and one writer on a unit with 16 channels came out at full level.

## Example: a Gapless Stream

This program plays a 440 Hz tone through unit 0 with two linked requests. It was run on the emulated X5000; the recorded output had the tone without gaps. It is built with `-lauto`, which opens the interfaces of exec and dos.

```c
#include <devices/ahi.h>
#include <proto/exec.h>
#include <proto/dos.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

#define RATE   44100
#define FRAMES 4410                          /* 100 ms per buffer */
#define TONE   440.0

static int16 pcm[2][FRAMES * 2];             /* 16 bit stereo, big-endian = native */
static uint32 position;

static void render(int16 *out)
{
    for (int i = 0; i < FRAMES; i++, position++)
    {
        int16 v = (int16)(6000.0 * sin(2.0 * M_PI * TONE * position / RATE));
        *out++ = v;
        *out++ = v;
    }
}

static void start(struct AHIRequest *io, int16 *data, struct AHIRequest *after)
{
    render(data);
    io->ahir_Std.io_Message.mn_Node.ln_Pri = 0;
    io->ahir_Std.io_Command = CMD_WRITE;
    io->ahir_Std.io_Data    = data;
    io->ahir_Std.io_Length  = FRAMES * 4;
    io->ahir_Std.io_Offset  = 0;
    io->ahir_Type           = AHIST_S16S;
    io->ahir_Frequency      = RATE;
    io->ahir_Volume         = 0x10000;       /* 1.0 */
    io->ahir_Position       = 0x8000;        /* center */
    io->ahir_Link           = after;         /* begin when this one has ended */
    IExec->SendIO((struct IORequest *)io);
}

int main(int argc, char **argv)
{
    int buffers = argc > 1 ? atoi(argv[1]) : 20;
    int rc = RETURN_FAIL, unit_open = FALSE;
    BOOL busy[2] = { TRUE, TRUE };           /* sent and not yet waited for */
    struct AHIRequest *io[2] = { NULL, NULL };
    struct MsgPort *port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);

    io[0] = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
        ASOIOR_Size, sizeof(struct AHIRequest), ASOIOR_ReplyPort, port, TAG_DONE);
    if (port == NULL || io[0] == NULL)
        goto out;
    io[0]->ahir_Version = 6;                 /* must be set before OpenDevice() */
    if (IExec->OpenDevice(AHINAME, AHI_DEFAULT_UNIT, (struct IORequest *)io[0], 0))
    {
        printf("no sound: no card, no mode in the prefs, or the card is in use\n");
        goto out;
    }
    unit_open = TRUE;
    io[1] = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
        ASOIOR_Duplicate, io[0], TAG_DONE);
    if (io[1] == NULL)
        goto out;

    start(io[0], pcm[0], NULL);
    start(io[1], pcm[1], io[0]);
    rc = RETURN_OK;
    for (int n = 0; n < buffers; n++)
    {
        struct AHIRequest *done = io[n & 1], *playing = io[~n & 1];

        IExec->WaitIO((struct IORequest *)done);
        busy[n & 1] = FALSE;
        if (done->ahir_Std.io_Error)
        {
            printf("error %d after %lu bytes\n", done->ahir_Std.io_Error,
                   done->ahir_Std.io_Actual);
            rc = RETURN_ERROR;
            break;
        }
        if (IDOS->CheckSignal(SIGBREAKF_CTRL_C))
            break;
        start(done, pcm[n & 1], playing);
        busy[n & 1] = TRUE;
    }
    for (int i = 0; i < 2; i++)              /* nothing may be in flight at CloseDevice() */
    {
        if (!busy[i])
            continue;                        /* a second WaitIO() would crash */
        if (!IExec->CheckIO((struct IORequest *)io[i]))
            IExec->AbortIO((struct IORequest *)io[i]);
        IExec->WaitIO((struct IORequest *)io[i]);
    }
    printf("played %lu frames\n", position);
out:
    if (unit_open)
        IExec->CloseDevice((struct IORequest *)io[0]);
    IExec->FreeSysObject(ASOT_IOREQUEST, io[1]);
    IExec->FreeSysObject(ASOT_IOREQUEST, io[0]);
    IExec->FreeSysObject(ASOT_PORT, port);
    return rc;
}
```

Timing on the same system with 100 ms buffers `[Live, emulated]`: the first reply came after 120 ms, later ones every 88 to 106 ms. The 20 ms surplus is the period of the mixer.

<img src="assets/ahi_two_linked_requests.svg" width="960" alt="Time chart of two requests and the program: while one request plays its 100 ms, the other is queued behind it with ahir_Link; the program wakes at each reply, renders the next buffer and sends it">

*Order from the program above, first reply and buffer length from the emulated X5000 `[Live, emulated]`; ahi.device 6.6. The later replies are drawn at even distances. That the 20 ms lie before the first buffer is an assumption of the drawing, and the time for rendering was not measured.*

The program has almost the length of one buffer to render the next one. If it is later than that, no request is waiting when the playing one ends, and the stream has a gap `[Inferred]`.

Aborting a one-second request after 200 ms returned `io_Error` −2 (`IOERR_ABORTED`) and `io_Actual` 8818 of 44100 bytes, which is 200 ms of 16-bit mono at 22050 Hz: a player can compute its position from it.

The recorded tone had 446 Hz, not 440. The driver reports 48000 Hz, but the ES1370 derives its rate by an integer division, 1411200 / 29 = 48662 Hz, and that ratio is exactly the error `[Inferred]` from the measured pitch and the chip's clock formula. A mixing rate is what the driver *claims*; synchronize video to the count of played frames, not to a computed rate.

The `busy` flags are not decoration. `WaitIO()` removes the request from the reply port, and on the test system the removed node is filled with `0xCCCCCCCC`. A second `WaitIO()` on the same request removes it again and crashes `[Live: exec 53.89, debug kernel]`. `CheckIO()` does not help, because it reports such a request as finished.

## Example: Notes from a Player Hook

The low-level interface, with an arpeggio whose tempo comes from the audio hardware. It was run too: 101 calls in 2 seconds.

```c
#include <devices/ahi.h>
#include <utility/hooks.h>
#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/ahi.h>
#include <stdio.h>

struct Device   *AHIBase;
struct AHIIFace *IAHI;

static BYTE wave[64];
static volatile uint32 ticks;

/* Called by the driver's loop in interrupt context: no Wait(), no DOS, no printf(). */
static uint32 player(struct Hook *hook UNUSED, struct AHIAudioCtrl *ctrl, APTR msg UNUSED)
{
    static const uint16 note[4] = { 262, 330, 392, 523 };

    if (ticks % 10 == 0)
        IAHI->AHI_SetFreq(0, note[ticks / 10 % 4] * sizeof(wave), ctrl, AHISF_IMM);
    ticks++;
    return 0;
}

int main(void)
{
    struct Hook hook = { .h_Entry = (HOOKFUNC)player };
    struct AHISampleInfo sample = { AHIST_M8S, wave, sizeof(wave) };
    struct AHIAudioCtrl *ctrl = NULL;
    char mode[64] = "?";
    LONG freq = 0;
    BOOL open = FALSE;
    struct MsgPort *port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);
    struct AHIRequest *io = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
        ASOIOR_Size, sizeof(*io), ASOIOR_ReplyPort, port, TAG_DONE);

    if (io == NULL)
        goto out;
    io->ahir_Version = 6;
    if (IExec->OpenDevice(AHINAME, AHI_NO_UNIT, (struct IORequest *)io, 0))
        goto out;
    open = TRUE;
    AHIBase = io->ahir_Std.io_Device;        /* the device base is also a library base */
    IAHI = (struct AHIIFace *)IExec->GetInterface((struct Library *)AHIBase, "main", 1, NULL);
    if (IAHI == NULL)
        goto out;

    ctrl = IAHI->AHI_AllocAudio(
        AHIA_AudioID,       AHI_DEFAULT_ID,
        AHIA_MixFreq,       AHI_DEFAULT_FREQ,
        AHIA_Channels,      1,
        AHIA_Sounds,        1,
        AHIA_PlayerFunc,    &hook,
        AHIA_PlayerFreq,    50 << 16,        /* Fixed: 16.16 */
        AHIA_MinPlayerFreq, 50 << 16,
        AHIA_MaxPlayerFreq, 50 << 16,
        TAG_DONE);
    if (ctrl == NULL)
    {
        printf("the card is in use, or there is none\n");
        goto out;
    }
    for (uint32 i = 0; i < sizeof(wave); i++)
        wave[i] = i < sizeof(wave) / 2 ? 40 : -40;
    IAHI->AHI_GetAudioAttrs(AHI_INVALID_ID, ctrl, AHIDB_BufferLen, sizeof(mode),
                            AHIDB_Name, mode, TAG_DONE);
    IAHI->AHI_ControlAudio(ctrl, AHIC_MixFreq_Query, &freq, TAG_DONE);
    printf("%s at %ld Hz\n", mode, freq);

    if (IAHI->AHI_LoadSound(0, AHIST_SAMPLE, &sample, ctrl) == AHIE_OK &&
        IAHI->AHI_ControlAudio(ctrl, AHIC_Play, TRUE, TAG_DONE) == AHIE_OK)
    {
        IAHI->AHI_Play(ctrl, AHIP_BeginChannel, 0,
            AHIP_Freq, 262 * sizeof(wave), AHIP_Vol, 0x8000, AHIP_Pan, 0x8000,
            AHIP_Sound, 0, AHIP_EndChannel, 0, TAG_DONE);   /* loops until told otherwise */
        IDOS->Delay(2 * TICKS_PER_SECOND);
        IAHI->AHI_ControlAudio(ctrl, AHIC_Play, FALSE, TAG_DONE);
        printf("%lu player calls\n", ticks);
    }
out:
    if (IAHI)
    {
        IAHI->AHI_FreeAudio(ctrl);           /* NULL is allowed */
        IExec->DropInterface((struct Interface *)IAHI);
    }
    if (open)
        IExec->CloseDevice((struct IORequest *)io);
    IExec->FreeSysObject(ASOT_IOREQUEST, io);
    IExec->FreeSysObject(ASOT_PORT, port);
    return 0;
}
```

## audio.device without Paula

AmigaOS for Classic Amigas has audio.device 53.2, which still programs Paula; see [Classic Amigas](../01_hardware/classic_powerpc.md). The Pegasos II, the Sam460ex and the X5000 have 53.3. This section is about that one. Version 53.3 calls itself a "simple AHI wrapper" in its version string. The autodoc in the SDK does not mention that; it still describes Paula. What the program inside does `[RE: audio.device 53.3]`, checked by running it `[Live]`:

- The first open starts a process named `audio.device` with priority 32. It opens one AHI unit: the number in the environment variable `devs/audio/AHIunit`, or unit 0.
- Each of the four channels has two AHI requests, so that a second `CMD_WRITE` follows the first without a gap.
- `ioa_Period` becomes a rate in hertz: the PAL clock constant 3546895 divided by the period. On an Amiga with custom chips the constant comes from the E clock of the machine.
- Channels are panned hard: left, right, right, left, as on Paula.
- `ioa_Volume` 0–64 is shifted to AHI's 0–`0x10000`.

| Test | Measured | Expected from the period |
|---|---|---|
| 8000 samples, period 443 | 983 ms | 999 ms |
| 8000 samples, period 124 | 277 ms | 280 ms |
| 8000 samples, period 60 | 140 ms | 135 ms |

*`[Live, emulated]`. Paula itself cannot play period 60 by DMA; the wrapper can.*

Sample data may lie in any memory: `MEMF_CHIP` has no special meaning here. What cannot work is everything below the device: `ADKCON` modulation, audio interrupts through `SetIntVector()`, and writes to `0xDFF0A0`. A program that opens audio.device also occupies an AHI unit, with the consequences described in [Who Can Play at the Same Time](#who-can-play-at-the-same-time).

## Pitfalls

### Opening the Device without a Version

```c fragment
struct AHIRequest *io = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
    ASOIOR_Size, sizeof(struct IOStdReq), ASOIOR_ReplyPort, port, TAG_DONE);
IExec->OpenDevice(AHINAME, 0, (struct IORequest *)io, 0);
```

Wrong twice (hence a fragment): the request is too small for the fields after `ahir_Std`, and `ahir_Version` is not set. Use `sizeof(struct AHIRequest)` and `ahir_Version = 6` before `OpenDevice()`.

### Doing Real Work in a Hook

```c fragment
static uint32 player(struct Hook *h, struct AHIAudioCtrl *ctrl, APTR msg)
{
    IDOS->Read(file, buffer, size);      /* wrong: interrupt context */
    return 0;
}
```

The hook runs in a software interrupt. `Read()` waits, and waiting in an interrupt hangs or crashes the machine. Signal a process and let it fill a buffer that the hook only switches to.

### Assuming that 0x10000 Is a Frequency of 65536

`AHIA_PlayerFreq` is a 16.16 fixed-point number, but values below `0x10000` are read as integers, for old programs `[AutoDoc ahi.doc/AHI_AllocAudioA]`. Always write `50 << 16`, and always give `AHIA_MinPlayerFreq` and `AHIA_MaxPlayerFreq` with it.

### Keeping the Unit Open

A player that opens unit 0 at start and never closes it blocks every low-level program, even while it is silent. Open when playback begins, close when it ends.

### For a Linux Programmer

`CMD_WRITE` is not `write()` on a PCM device: it does not return when the data is *copied*, but when it has been *played*. Do not touch the buffer until the reply. There is also no sound server: mixing is done inside the device, in interrupt context, and there is no routing or resampling layer to configure beyond the unit prefs.

## References

- SDK 54.25: `devices/ahi.h`, `interfaces/ahi.h`, `libraries/ahi_sub.h`; `Documentation/AHI/ChangeLog`; `Examples/AHI`
- AutoDocs: `ahi.doc`, `ahi_sub.doc`; `audio.doc` (describes Paula)
- x5000-emu, `docs/audio.md` §1–§3.10; `research/ahi-drivers`
- Live measurements: AmigaOS 4.1 FE on the emulated X5000, exec 53.89, ahi.device 6.6, sb128.audio 5.23, audio.device 53.3

## See Also

- [PCI Drivers](../14_driver_development/pci_drivers.md)
- [Driver Models by Device Class](../14_driver_development/driver_models.md)
- [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)
- [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md)
- [Module Versions](../15_references/module_versions.md)
