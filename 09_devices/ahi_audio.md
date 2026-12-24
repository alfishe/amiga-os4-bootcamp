[← Home](../README.md) · [Devices](README.md)

# Sound — AHI, audio.device and the Path to the Card

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 Final Edition with ahi.device 6.6 and audio.device 53.3, examined with an ES1370 PCI card in an emulated X5000

## Overview

Sound on AmigaOS 4 goes through **AHI**, the audio system behind `DEVS:ahi.device`. A program hands it samples, that is, numbers that describe a sound wave, in 8, 16 or 32 bits, mono or stereo, at any rate ([table of formats](sound_for_games.md#sample-formats)). A software mixer combines the sounds of all programs into one stream, a driver library in `DEVS:AHI/` copies the stream into a DMA (direct memory access) buffer, and the sound card plays it. This page shows how to play a stream or single notes, what happens on the way to the card, and why a program sometimes gets no sound.

The old Amiga had its own sound chip, Paula, with four channels, and programs used it through `audio.device` or directly. No machine designed for PowerPC has a Paula, and an X5000 has no built-in sound at all: a PCI or PCIe card has to provide it. AHI, written by Martin Blom and once an add-on for 3.x, became the system component that hides the differences between the cards. `audio.device` still opens on such a machine, but what answers is a program of 19 KB that acts like Paula in software and is itself a client of AHI; see [audio.device without Paula](#audiodevice-without-paula).

Two properties of AHI are worth knowing from the start:

- **`ahi.device` is a device *and* a library.** You can send it requests, which is the simple way for a stream, or call the 28 functions of its interface, which gives you channels and exact timing.
- **A card belongs to one client at a time.** Programs share it only if all of them use the same device unit. One player that never closes its unit can therefore silence a game.

You should know how a request is sent to a device: [The Device Model](device_model.md). What a game or a media player needs beyond this page, several sounds at once, the playback position, latency, sample formats and the sound hardware of each machine, is in [Sound for Games and Players](sound_for_games.md).

---

## Basic Use

This excerpt plays one buffer through unit 0, the default, and waits until it has been heard:

```c fragment
/* io is a struct AHIRequest from AllocSysObjectTags(ASOT_IOREQUEST, ...) */
io->ahir_Version = 6;                       /* before OpenDevice() */
if (IExec->OpenDevice(AHINAME, AHI_DEFAULT_UNIT, (struct IORequest *)io, 0) == 0) {
    io->ahir_Std.io_Command = CMD_WRITE;
    io->ahir_Std.io_Data    = samples;      /* 16-bit stereo, big-endian */
    io->ahir_Std.io_Length  = bytes;
    io->ahir_Std.io_Offset  = 0;
    io->ahir_Type           = AHIST_S16S;
    io->ahir_Frequency      = 44100;        /* AHI converts to the card's rate */
    io->ahir_Volume         = 0x10000;      /* 1.0 */
    io->ahir_Position       = 0x8000;       /* center */
    io->ahir_Link           = NULL;
    IExec->DoIO((struct IORequest *)io);    /* returns when it has been played */
    IExec->CloseDevice((struct IORequest *)io);
}
```

A stream longer than one buffer needs two requests that take turns, as in the [complete example](#complete-example-a-gapless-stream). `OpenDevice()` can fail on a machine with perfectly good sound, for example because another program holds the card. A program should then go on silently.

### Choosing an Interface

| Situation | Use |
|---|---|
| Play a file, a stream, a system sound | device, unit 0, two linked requests |
| Record | device, `CMD_READ` (not tested) |
| Several effects at once, not time-critical | device, unit 0, one more request per sound: [Several Sounds](sound_for_games.md#several-sounds-through-the-device-interface) |
| Game: music and effects together | **one** path for both, because a unit and a low-level client [exclude each other](#who-can-play-at-the-same-time): mix yourself and play one stream on unit 0, or send every sound as a request to unit 0; see [Which Architecture](sound_for_games.md#which-architecture) |
| Notes with exact timing, a tracker | low-level interface; the card is then yours alone |
| Low-level program that must share the card | low-level interface with a `device.audio` mode; not for latencies below 20 ms |
| Render to a file, faster than real time | low-level interface with a `filesave.audio` mode; opens a file requester |
| Port of an old Paula program | audio.device; see [below](#audiodevice-without-paula) |

---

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

Everything runs at the pace of the card. While it plays one half of a buffer, the software fills the other:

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
2. **The interrupt server** of the driver acknowledges the card and calls `Cause()`. It does no mixing, as the driver autodoc demands.
3. **A software interrupt** calls the client's `PlayerFunc`, then AHI's mixer. The mixer writes 16-bit or 32-bit big-endian frames.
4. **The driver converts** the frames for the card. PCI cards read little-endian samples, so the usual driver swaps bytes and then flushes the data cache, because samples that are still in a write-back cache may not reach the DMA engine.
5. **For a device unit**, the client is a process inside ahi.device, `ahi.device Unit Process`, with priority 50, above input.device at 20. It replies to finished requests and starts linked ones.

Step 3 decides what your hook may do. It runs on top of whatever task has just been interrupted, `idle.task` or an unrelated Shell, and not on the stack of the program that installed it. So the rules of interrupts apply: no `Wait()`, no memory allocation, no DOS. A few drivers mix in a task instead (`oxygenhd.audio` 4.1, priority 20), so do not rely on running above all tasks either.[^path]

---

## The Two Interfaces in Detail

### Device Interface: Streams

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

(Private fields omitted.) The structure is packed to 2 bytes and is 80 bytes long. `ahir_Version` is read during `OpenDevice()`: set it to 6 before the call to use 32-bit samples and a valid `io_Actual` after an abort. After the reply to a `CMD_WRITE` the fields that describe the sound no longer hold your values: fill them in again before you send the request a second time.[^write]

| Command | Effect | Scope |
|---|---|---|
| `CMD_WRITE` | play, mixed with everything else on the unit | this request |
| `CMD_READ` | record, converted to the wanted format and rate | this request |
| `CMD_STOP`, `CMD_START` | hold and release all writes; they nest | **all programs** |
| `CMD_FLUSH`, `CMD_RESET` | abort all requests; reset also rereads the prefs | **all programs** |
| `NSCMD_DEVICEQUERY` | lists the commands above | — |

`ahir_Link` makes gapless streams. A request that links to an earlier one starts when that one ends, on the exact sample. Two requests with one buffer each are enough.

### Low-Level Interface: Channels

With `AHI_NO_UNIT`, no unit is opened; the program gets the interface `main` from the device base and controls the mixer itself. It allocates a mode with `AHI_AllocAudio()`, loads up to 65535 sounds, and starts, retunes or pans channels at any time. A `PlayerFunc` hook is called at a fixed rate, which is how a music player keeps time.

For a player at 50 Hz, AHI computed a mixing rate of 48000 Hz, 960 frames per pass (48000 / 50), and a 7760-byte mix buffer of 32-bit stereo frames. The hook ran 50 times per second, with single intervals between 10 and 28 ms in the emulator.

---

## Who Can Play at the Same Time

With one card in the machine, only two of six combinations work. The rule behind the table belongs to AHI and its driver interface; the results were obtained with one driver, `sb128.audio`:[^share]

| First client | Second client | Result |
|---|---|---|
| unit 0 | unit 0 | both play, mixed |
| unit 0 | unit 1, same card | `OpenDevice()` fails with −1 |
| unit 0, open but silent | low-level, same card | `AHI_AllocAudio()` returns `NULL` |
| low-level | unit 0, same card | `OpenDevice()` fails with −1 |
| low-level | low-level, same card | `AHI_AllocAudio()` returns `NULL` |
| unit 0 | low-level, `device.audio` mode for unit 0 | both play, mixed |

The driver claims its card in `AHIsub_AllocAudio()` and refuses the next caller. ahi.device allocates a mode once **per unit** and shares it among all openers of the unit. Different units mean different allocations, and hence need different cards.

The table as a picture: one allocation reaches the card, and everybody who wants to be heard has to go through it.

```mermaid
flowchart TB
    P3["Low-level program with a<br/>device.audio mode of unit 0"] --> U0
    P1["Player: unit 0"] --> U0
    P2["audio.device: unit 0"] --> U0
    subgraph AHI["ahi.device"]
        U0["Unit 0: one allocated mode,<br/>shared by all openers, mixed"]
        U1["Unit 1, same card:<br/>a second allocation"]
        LL["Allocation of a low-level<br/>client with a hardware mode"]
    end
    U0 -->|"AHIsub_AllocAudio():<br/>card claimed"| CARD["The one sound card"]
    U1 -.->|"refused: OpenDevice() fails, -1"| CARD
    LL -.->|"refused: AHI_AllocAudio()<br/>returns NULL"| CARD
```

*Unit 0 holds the card here. If the low-level client had come first, unit 0 would be the one refused.*

So open unit 0 unless the user chose another one, close it when idle, and treat a failed open as a normal state. AHI does not free the card of a crashed program; the card stays claimed until the reboot.

### Volume and the Number of Channels

The two interfaces scale differently. The low-level mixer divides the amplitude by the number of *allocated* channels, even if only one of them plays, and even though the global scale mode in the prefs was `AHI_SCALE_FIXED_0_DB`. So `AHIA_Channels, 16` costs 24 dB: allocate what you need. The device interface does not have this effect. It scales by the number of openers and of active requests, and one writer on a unit with 16 channels came out at full level.[^volume]

---

## Modes, Drivers and Preferences

### AudioIDs

An **AudioID** names a mode, the way a ModeID names a screen mode. The upper 16 bits are the hardware family, assigned by the author of AHI. In the lower half, bits 12–15 select the board when several equal cards are present: the SDK tool `CloneAudioModes` turns `0x001E0002` into `0x001E1002` for a second card.

These drivers were on the system disk of an X5000. Those for southbridges have nothing to drive there. Note that a family does not prove which driver it is, because the CS4281 and the VIA driver share `0x0200` and differ in the mode number.[^drivers]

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

### How Sound Cards Are Detected

A file in `DEVS:AudioModes/` lists the modes of one driver. The first program that opens ahi.device triggers a scan; on a stock system that is the start-up sound of `S:Startup-Sequence`. AHI reads each mode file, opens the driver named in it, and adds the modes if the driver opens.

This is how sound cards are detected. A driver whose card is absent fails in its library initialization, and its modes never appear. A debug kernel shows it as a series of `No cards found! :-(` and `Library "via-ac97.audio" not found`, which look alarming and are normal. The driver autodoc says the opposite, that a driver should open even without its hardware. The shipped drivers do not follow it, and programs profit: what `AHI_NextAudioID()` returns is what can play.[^modes]

With one card installed, the database held the four `device.audio` modes, the `filesave.audio` modes, and a single hardware mode:

| Property | `0x00340002`, "SB128:HiFi 16 bit stereo++" |
|---|---|
| Output | 16 bits |
| Rates | 11, from 5500 to 48000 Hz |
| Channels | up to 128 |
| Full duplex, realtime | yes, yes |
| Record buffer | 1024 frames |

In mode names, "HiFi" means a mixer with 32-bit intermediate samples, and "++" free panning.

### Units Are Presets

A device unit is not a card but a *preset*: `ENV:Sys/ahi.prefs` maps each unit to an AudioID, a rate and a channel count. It is an IFF `PREF` file with one `AHIG` chunk (global) and one `AHIU` chunk per unit:

```c sdk=devices/ahi.h
struct AHIUnitPrefs
{
	UBYTE	ahiup_Unit;
	UBYTE   ahiup_Obsolete;                         /* Was ahiup_ScaleMode */
	UWORD	ahiup_Channels;
	ULONG	ahiup_AudioMode;
	ULONG	ahiup_Frequency;
```

Units 0 to 3 are for the device interface. The fifth entry, unit 255 (`AHI_NO_UNIT`), is the "music" unit: its mode is the answer to `AHI_DEFAULT_ID` in the low-level interface. On the examined system all five name the same card at 48000 Hz, the units with 16 channels and the music unit with 1.

AHI reads the file again when a unit is opened, so a changed file in `ENV:` works without a reboot. If the entry names a card that is not installed, the open fails and the system is silent, although the card and its driver are fine. **This is the first thing to check after changing a card.**[^prefs]

From the unit number to the card, with the two places where an open ends in silence:

```mermaid
flowchart TD
    SC["First open of ahi.device: for each file in DEVS:AudioModes<br/>open its driver, add the modes if the driver opens"] -.-> DB
    O["OpenDevice() of ahi.device, unit n"] --> PF["ENV:Sys/ahi.prefs, AHIU chunk of unit n:<br/>AudioID, rate, channels"]
    PF --> DB{"AudioID in the<br/>mode database?"}
    DB -- "no: card of the prefs<br/>is not installed" --> F1["Open fails"]
    DB -- yes --> AL{"Unit open<br/>already?"}
    AL -- yes --> SH["Share its mode:<br/>mixed with the others"]
    AL -- no --> CL{"Card claimed by another<br/>unit or a low-level client?"}
    CL -- yes --> F2["Open fails, -1"]
    CL -- no --> OKK["Driver claims the card,<br/>the unit plays"]
```

*The order of the first two questions is drawn as the text gives it. Whether AHI still looks into the file when the unit is open already was not examined.*

---

## Complete Example: A Gapless Stream

This program plays a 440 Hz tone through unit 0 with two linked requests. It is built with `-lauto`, which opens the interfaces of exec and dos.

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

With 100 ms buffers the first reply came after 120 ms, later ones every 88 to 106 ms, measured in the emulator. The 20 ms surplus is the period of the mixer.[^stream]

<img src="assets/ahi_two_linked_requests.svg" width="960" alt="Time chart of two requests and the program: while one request plays its 100 ms, the other is queued behind it with ahir_Link; the program wakes at each reply, renders the next buffer and sends it">

*While one request plays, the other waits behind it, linked by `ahir_Link`. The later replies are drawn at even distances; where the 20 ms lie, before the first buffer, is an assumption of the drawing.*

The program has almost the length of one buffer to render the next one. If it is later than that, no request is waiting when the playing one ends. We conclude that the stream then has a gap and that the late data plays in full afterwards; this was not tested. What that means for a player is in [When the Next Buffer Comes Late](sound_for_games.md#when-the-next-buffer-comes-late).

Aborting a one-second request after 200 ms returned `io_Error` −2 (`IOERR_ABORTED`) and `io_Actual` 8818 of 44100 bytes, which is 200 ms of 16-bit mono at 22050 Hz. That is the position after an abort; for the position of a stream that keeps running see [Playback Position](sound_for_games.md#playback-position).

The recorded tone had 446 Hz, not 440. The driver reports 48000 Hz, but the ES1370 derives its rate by an integer division, 1411200 / 29 = 48662 Hz, and that ratio is exactly the error. A mixing rate is what the driver *claims*, so synchronize video to the count of played frames and not to a computed rate; [Playback Position](sound_for_games.md#playback-position) shows how to count.

The `busy` flags are necessary. `WaitIO()` removes the request from the reply port, and a debug kernel fills the removed node with `0xCCCCCCCC`. A second `WaitIO()` on the same request removes it again and crashes. `CheckIO()` does not help, because it reports such a request as finished.

---

## Complete Example: Notes From a Player Hook

An arpeggio through the low-level interface. Its tempo comes from the audio hardware: 101 calls of the hook in 2 seconds.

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

The calls in short. `AHIA_Sounds, 1` reserves one entry in the table of sounds, and `AHI_LoadSound(0, ...)` registers the wave as sound 0. `AHI_Play()` takes a small program of tags: between `AHIP_BeginChannel, 0` and `AHIP_EndChannel, 0` stand the settings for channel 0, here sound 0 at a rate, volume and stereo position. The rate is in frames of the sample per second: the wave has 64 frames and holds one period, so `262 * sizeof(wave)` frames per second are a tone of 262 Hz. A sound started this way **repeats** until the channel gets another sound or `AHI_NOSOUND`, or until `AHIC_Play, FALSE` stops everything as here; to play it once, add `AHIP_LoopSound, AHI_NOSOUND`. `AHISF_IMM` in `AHI_SetFreq()` means "apply now" instead of "when the current sound has ended". The `SoundFunc` of the diagram above is a second, optional hook, which AHI calls when a sound has started on a channel. [Several Sounds Through the Low-Level Interface](sound_for_games.md#several-sounds-through-the-low-level-interface) has the table of all these elements and an example with two sounds.

---

## audio.device without Paula

AmigaOS for Classic Amigas has audio.device 53.2, which still programs Paula; see [Hardware Access on a Classic Amiga](../01_hardware/classic_hardware_access.md#sound). The Pegasos II, the Sam460ex and the X5000 have 53.3. It calls itself a "simple AHI wrapper" in its version string, a fact that the autodoc in the SDK does not mention; it still describes Paula.

The first open starts a process named `audio.device` with priority 32. It opens one AHI unit: the number in the environment variable `devs/audio/AHIunit`, or unit 0. Each of the four channels has two AHI requests, so that a second `CMD_WRITE` follows the first without a gap. The channels are panned hard, left, right, right, left, as on Paula, and `ioa_Volume` 0–64 is shifted to AHI's 0–`0x10000`.[^wrapper]

`ioa_Period` becomes a rate in hertz: the PAL clock constant 3546895 divided by the period. On an Amiga with custom chips the constant comes from the E clock of the machine. The wrapper even plays a period of 60, which Paula itself cannot do by DMA:

| Test | Measured in the emulator | Expected from the period |
|---|---|---|
| 8000 samples, period 443 | 983 ms | 999 ms |
| 8000 samples, period 124 | 277 ms | 280 ms |
| 8000 samples, period 60 | 140 ms | 135 ms |

Sample data may lie in any memory: `MEMF_CHIP` has no special meaning here. What cannot work is everything below the device: `ADKCON` modulation, audio interrupts through `SetIntVector()`, and writes to `0xDFF0A0`. A program that opens audio.device also occupies an AHI unit, with the consequences described in [Who Can Play at the Same Time](#who-can-play-at-the-same-time).

Code that wrote to Paula directly has to be rewritten for the low-level interface. The idioms map as follows:[^paula]

| With Paula | With AHI |
|---|---|
| period in `AUDxPER` | frequency in hertz for `AHI_SetFreq()`: 3546895 / period for PAL |
| signed 8-bit samples in chip memory | `AHIST_M8S` in any memory, registered with `AHI_LoadSound()` |
| four channels, fixed left, right, right, left | `AHIA_Channels, 4` and `AHI_SetVol()` with the positions 0, 0x10000, 0x10000, 0 |
| volume 0 to 64 in `AUDxVOL` | volume 0 to 0x10000: shift left by 10 |
| audio interrupt that sets the next sample | `SoundFunc` hook that calls `AHI_SetSound()` without `AHISF_IMM` |
| replay routine in the vertical blank or a CIA timer | `PlayerFunc` hook at `AHIA_PlayerFreq`, as in the [second example](#complete-example-notes-from-a-player-hook) |

---

## Best Practices

1. Set `ahir_Version` to 6 before `OpenDevice()`, and use a request of the full size.
2. Open unit 0 unless the user chose another one, and only while you play.
3. Treat a failed open as a normal state: go on without sound and try again later.
4. Give samples in big-endian order; the driver swaps bytes for the card.
5. For a stream use two requests linked by `ahir_Link`, and render the next buffer at once.
6. Allocate only the channels you need, see [Volume and the Number of Channels](#volume-and-the-number-of-channels).
7. Do not send `CMD_STOP`, `CMD_FLUSH` or `CMD_RESET`: they affect all programs.
8. Synchronize video to the frames that were played, not to a computed rate: [Playback Position](sound_for_games.md#playback-position).
9. To pause your own stream, stop sending or abort your requests: [Pause, Stop and Volume](sound_for_games.md#pause-stop-and-volume-of-your-own-stream).

---

## Pitfalls

### 1. The Short Request

```c fragment
/* Wrong twice: too small, and no version */
struct AHIRequest *io = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
    ASOIOR_Size, sizeof(struct IOStdReq), ASOIOR_ReplyPort, port, TAG_DONE);
IExec->OpenDevice(AHINAME, 0, (struct IORequest *)io, 0);

/* Right */
struct AHIRequest *io = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
    ASOIOR_Size, sizeof(struct AHIRequest), ASOIOR_ReplyPort, port, TAG_DONE);
io->ahir_Version = 6;
IExec->OpenDevice(AHINAME, 0, (struct IORequest *)io, 0);
```

The first request has no room for the fields after `ahir_Std`, and without `ahir_Version` the device does not know which version of the structure you use. Test `io` for NULL in both cases.

### 2. The Working Hook

```c fragment
static uint32 player(struct Hook *h, struct AHIAudioCtrl *ctrl, APTR msg)
{
    IDOS->Read(file, buffer, size);      /* wrong: interrupt context */
    return 0;
}
```

The hook runs in a software interrupt. `Read()` waits, and waiting in an interrupt hangs or crashes the machine. Let a process do the work, and only switch buffers in the hook:

```c fragment
static uint32 player(struct Hook *h, struct AHIAudioCtrl *ctrl, APTR msg)
{
    struct Player *p = h->h_Data;

    current ^= 1;                         /* switch to the buffer that is full */
    IExec->Signal(p->loader, p->refill);  /* the process reads the next one */
    return 0;
}
```

The fragment shows the division of work only. The call that makes a channel play the other buffer is in [A Stream on a Channel](sound_for_games.md#a-stream-on-a-channel).

### 3. The Fixed-Point Frequency

```c fragment
AHIA_PlayerFreq, 50,                      /* works, for old programs only */

AHIA_PlayerFreq,    50 << 16,             /* right: 16.16 fixed point */
AHIA_MinPlayerFreq, 50 << 16,
AHIA_MaxPlayerFreq, 50 << 16,
```

`AHIA_PlayerFreq` is a 16.16 fixed-point number, but values below `0x10000` are read as integers, for old programs. Always write `50 << 16`, and always give `AHIA_MinPlayerFreq` and `AHIA_MaxPlayerFreq` with it.[^freq]

### 4. The Hoarded Unit

A player that opens unit 0 at start and never closes it blocks every low-level program, even while it is silent. Open when playback begins, close when it ends.

### 5. The Buffer Changed Too Early

```c fragment
/* Wrong: the samples have not been played yet */
IExec->SendIO((struct IORequest *)io);
render(samples);
```

`CMD_WRITE` returns the request when the data has been *played*, not when it has been copied. Render into a second buffer, as the first example does.

---

## Compared With Other Systems

| | AmigaOS 4 | AmigaOS 3.x | Linux |
|---|---|---|---|
| Interface for a stream | `ahi.device`, `CMD_WRITE` | `audio.device`; AHI as an add-on | ALSA PCM, PulseAudio or PipeWire |
| Interface for notes and effects | functions of AHI | `audio.device`, or the registers of Paula | a library such as OpenAL |
| Who mixes | software inside `ahi.device`, in interrupt context | Paula, four channels in hardware | a sound server in user space, or `dmix` |
| Sharing the card | only within one unit | channels are allocated by priority | the sound server shares it |
| Choice of the card | unit in the AHI preferences | none for Paula; the same with AHI | card and device number, or the server's default |
| Sample memory | any | chip memory for Paula; any with AHI | any |

For a Linux programmer the first difference is the most important one.[^compare] `CMD_WRITE` is not `write()` on a PCM device: it does not return when the data is *copied*, but when it has been *played*. Do not touch the buffer until the reply. There is also no sound server, and no routing or resampling layer to configure beyond the unit prefs.

---

## FAQ

**There is no sound, though the card is installed. What do I check?** First the AHI preferences: they may still name an old card ([Units Are Presets](#units-are-presets)). Then whether another program holds the card.

**The debug log says `No cards found! :-(`. Is something broken?** No. Every driver whose card is absent says so, see [How Sound Cards Are Detected](#how-sound-cards-are-detected).

**Do old programs for Paula work?** Those that use `audio.device` do. Those that write to the chip registers or use its interrupts do not; only a Classic Amiga has the chip.

---

## References

- SDK 54.25: `devices/ahi.h`, `interfaces/ahi.h`, `libraries/ahi_sub.h`; `Documentation/AHI/ChangeLog`; `Examples/AHI`
- AutoDocs: `ahi.doc`, `ahi_sub.doc`; `audio.doc` (describes Paula)
- x5000-emu, `docs/audio.md` §1–§3.10; `research/ahi-drivers`

## See Also

- [Sound for Games and Players](sound_for_games.md)
- [Audio Drivers](../14_driver_development/audio_drivers.md)
- [The Device Model](device_model.md)
- [PCI Drivers](../14_driver_development/pci_drivers.md)
- [Driver Models by Device Class](../14_driver_development/driver_models.md)
- [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)
- [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md)
- [Module Versions](../15_references/module_versions.md)

[^path]: The rule for interrupt servers is in `ahi_sub.doc/AHIsub_Start`. Step 4 was read in CMI8738.audio 5.18 and sb128.audio 5.23, the task of `oxygenhd.audio` in its code (x5000-emu, `research/ahi-drivers`). The priority 50 is set with `NP_Priority` in ahi.device 6.6, .text+0x2398. The context of the hook was observed on the emulated X5000: `FindTask(NULL)` returned the interrupted task, and the stack pointer lay outside the program's stack.
[^drivers]: x5000-emu, `docs/audio.md` §1 and §3.10, from the driver files. `CloneAudioModes` is described in `Examples/AHI/Extras/CloneAudioModes/README` of the SDK.
[^modes]: Serial log and mode database of the emulated X5000, debug kernel 53.89. The advice that the drivers ignore is in `ahi_sub.doc`.
[^prefs]: Chunk structure from `devices/ahi.h`; the entries from the preferences of the emulated X5000. That the file is read at each open comes from x5000-emu, `docs/audio.md` §3.10.
[^write]: `devices/ahi.h` and `ahi.doc/CMD_WRITE`. Recording with `CMD_READ` was not tested, because the emulator had no input. The 20 ms of `device.audio` in the table of [Choosing an Interface](#choosing-an-interface) are from the SDK: `Documentation/AHI/ahidev.readme` says in a quoted half sentence that this driver "does not work with applications that require less than 20 ms latency", and `Documentation/AHI/ChangeLog` has the entry for it; the figures for the 50 Hz player from the emulated X5000.
[^share]: Tried with one emulated ES1370, ahi.device 6.6 and sb128.audio 5.23.
[^volume]: Peak of the mix buffer with 1, 2, 4, 8 and 16 allocated channels. The scaling of the device interface is described in `Documentation/AHI/ChangeLog`, entry of 2003-07-06.
[^stream]: Both examples were run on the emulated X5000 with exec 53.89; the recorded tone had no gaps. The time for rendering was not measured, and the gap after a late buffer is our conclusion. The explanation of the 446 Hz is inferred from the measured pitch and the clock formula of the chip.
[^wrapper]: Disassembly of audio.device 53.3, checked by running it on the emulated X5000. The table shows 8000 samples per test, timed in the emulator.
[^paula]: The clock constant and the volume shift are those that audio.device 53.3 uses (see the footnote on the wrapper); the hooks are described in `ahi.doc/AHI_AllocAudioA`, whose notes compare the `SoundFunc` with Paula's interrupts. The mapping was not run as a program.
[^freq]: Described in `ahi.doc/AHI_AllocAudioA`; `AHIA_MinPlayerFreq` in the same place.
[^compare]: AmigaOS 3.x: *Amiga ROM Kernel Reference Manual: Devices*, [channel allocation](http://amigadev.elowar.com/read/ADCD_2.1/Devices_Manual_guide/node0028.html) and [`CMD_WRITE`](http://amigadev.elowar.com/read/ADCD_2.1/Devices_Manual_guide/node0033.html) with the rule for chip memory; *Hardware Reference Manual*, [sound hardware](http://amigadev.elowar.com/read/ADCD_2.1/Hardware_Manual_guide/node00D7.html); [AHI 4.18 for the 68k](https://aminet.net/package/driver/audio/ahiusr_4.18) and its [autodoc](https://www.lysator.liu.se/ahi/v4-site/files/ahi/doc/ahi.html). Linux: [ALSA PCM interface](https://www.alsa-project.org/alsa-doc/alsa-lib/pcm.html), [PCM plug-ins](https://www.alsa-project.org/alsa-doc/alsa-lib/pcm_plugins.html) for `dmix` and card numbers, [PulseAudio](https://www.freedesktop.org/wiki/Software/PulseAudio/About/), [PipeWire](https://docs.pipewire.org/page_overview.html), [OpenAL 1.1 specification](https://www.openal.org/documentation/openal-1.1-specification.pdf).
