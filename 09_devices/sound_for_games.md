[← Home](../README.md) · [Devices](README.md)

# Sound for Games and Players — Several Sounds, Position, Latency, Formats, Hardware

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 Final Edition with ahi.device 6.6. Rules are from the AHI documentation in SDK 54.25; figures are from one emulated ES1370 card with `sb128.audio` 5.23 and are marked as such. The two examples compile and were not run

## Overview

A game plays music and a dozen effects at once; a video player must know, to a few milliseconds, which sample the listener hears now. This page answers the questions that follow from that for AHI, the sound system of AmigaOS 4: how several sounds play together, which of the two interfaces of AHI to build on, how to find the playback position, where the delay comes from, which sample formats exist, and what sound hardware the machines have.

It builds on [Sound](ahi_audio.md), which explains the two interfaces, a gapless stream, and why only one client can hold a card. Read that first.

The short answer for most ports: **mix in your own code and feed one stream to unit 0**, or, if the effects are few and not time-critical, send each effect as a request of its own to unit 0 next to the music stream. Both keep the card shared with other programs. The low-level interface gives the exact timing of a tracker, and takes the card for itself.

---

## Which Architecture

[Sound](ahi_audio.md#who-can-play-at-the-same-time) shows that a device unit and a low-level client exclude each other on one card. So "music through the device, effects through the low-level interface" does not work. Choose one path for everything:

| Path | How | Cost | For |
|---|---|---|---|
| **Own mixer, one stream** | the program mixes music and effects into one buffer and plays it with two linked requests on unit 0 | the delay of an effect is the delay of the stream: up to two buffers plus the output path | ports whose engine has a mixer already (SDL, OpenAL-style code); players |
| **Many requests on unit 0** | one linked pair for the music, one more request per running effect | no control of the exact start; the number of sounds heard at once is the channel count of the unit in the user's preferences | a few effects next to music; system sounds |
| **Low-level interface** | channels, loaded sounds, a player hook | nobody else can play on the card meanwhile, and the open fails if somebody else already does | trackers, music with exact timing, emulators |
| Low-level with a `device.audio` mode | as above, but AHI plays the result through a unit | shares the card; according to the AHI readme not for programs that need less than 20 ms latency | a low-level program that must share |

```mermaid
flowchart TD
    A{"Does the engine<br/>mix by itself?"}
    A -- yes --> S["One stream to unit 0:<br/>two linked requests"]
    A -- no --> B{"Must effects start<br/>on an exact sample or beat?"}
    B -- no --> R["Requests on unit 0:<br/>a pair for music, one per effect"]
    B -- yes --> C{"May the program hold<br/>the card alone?"}
    C -- yes --> L["Low-level interface,<br/>hardware mode"]
    C -- no --> D["Low-level interface,<br/>device.audio mode"]
```

---

## Several Sounds Through the Device Interface

Every `CMD_WRITE` request that is not linked to another one starts by itself and is **mixed with everything else on the unit**. To play a second sound while the first still runs, make a copy of the request and send it. The requests need not have the same format or rate.[^multi]

How many are heard at once is set by the user: the channel count of the unit in the AHI preferences, 16 for each unit on the examined system. The AHI developer guide describes what happens beyond that number: the request with the lowest priority is muted, goes on playing silently, and becomes audible again when a channel is free. The priority is the field `io_Message.mn_Node.ln_Pri` of the request, set before it is sent; it cannot be changed while the sound plays. The guide suggests −70 to −50 for sound effects and −100 to −80 for background music, values taken over from audio.device. The muting was not tried here.

This program plays two tones that overlap for 300 ms. It is built with `-lauto`, which opens the interfaces of exec and dos.

```c
#include <devices/ahi.h>
#include <proto/exec.h>
#include <proto/dos.h>
#include <stdio.h>

#define RATE   22050
#define FRAMES (RATE / 2)                    /* 500 ms */

static int16 low[FRAMES], high[FRAMES];      /* 16 bit mono, big-endian = native */

static void square(int16 *out, int hz)
{
    for (int i = 0; i < FRAMES; i++)
        out[i] = (i * 2 * hz / RATE) & 1 ? 5000 : -5000;
}

static void play(struct AHIRequest *io, int16 *data, int8 pri, Fixed pan)
{
    io->ahir_Std.io_Message.mn_Node.ln_Pri = pri;   /* who is muted first */
    io->ahir_Std.io_Command = CMD_WRITE;
    io->ahir_Std.io_Data    = data;
    io->ahir_Std.io_Length  = FRAMES * sizeof(int16);
    io->ahir_Std.io_Offset  = 0;
    io->ahir_Type           = AHIST_M16S;
    io->ahir_Frequency      = RATE;
    io->ahir_Volume         = 0x10000;       /* 1.0 */
    io->ahir_Position       = pan;           /* 0 left, 0x8000 center, 0x10000 right */
    io->ahir_Link           = NULL;          /* not linked: starts by itself */
    IExec->SendIO((struct IORequest *)io);
}

int main(void)
{
    BOOL unit_open = FALSE;
    struct AHIRequest *io = NULL, *fx[2] = { NULL, NULL };
    struct MsgPort *port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);

    io = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
        ASOIOR_Size, sizeof(struct AHIRequest), ASOIOR_ReplyPort, port, TAG_DONE);
    if (port == NULL || io == NULL)
        goto out;
    io->ahir_Version = 6;
    if (IExec->OpenDevice(AHINAME, AHI_DEFAULT_UNIT, (struct IORequest *)io, 0))
    {
        printf("no sound\n");
        goto out;
    }
    unit_open = TRUE;
    for (int i = 0; i < 2; i++)              /* one request per sound that plays */
    {
        fx[i] = IExec->AllocSysObjectTags(ASOT_IOREQUEST, ASOIOR_Duplicate, io, TAG_DONE);
        if (fx[i] == NULL)
            goto out;
    }
    square(low, 220);
    square(high, 660);

    play(fx[0], low, -60, 0x4000);           /* starts now, half left */
    IDOS->Delay(10);                         /* 200 ms later ... */
    play(fx[1], high, -60, 0xC000);          /* ... the second one joins, half right */
    IExec->WaitIO((struct IORequest *)fx[0]);
    IExec->WaitIO((struct IORequest *)fx[1]);
    printf("errors %d and %d\n", fx[0]->ahir_Std.io_Error, fx[1]->ahir_Std.io_Error);
out:
    if (unit_open)
        IExec->CloseDevice((struct IORequest *)io);
    IExec->FreeSysObject(ASOT_IOREQUEST, fx[1]);
    IExec->FreeSysObject(ASOT_IOREQUEST, fx[0]);
    IExec->FreeSysObject(ASOT_IOREQUEST, io);
    IExec->FreeSysObject(ASOT_PORT, port);
    return 0;
}
```

A game keeps a small pool of such requests. A request is free again when its reply has been taken from the port; to cut a sound short, call `AbortIO()` and then `WaitIO()` on it. The reply is also how the program learns that an effect has ended.

---

## Several Sounds Through the Low-Level Interface

Here the program owns a fixed number of **channels** (`AHIA_Channels`) and a table of **sounds** (`AHIA_Sounds`). A sound is a sample that was registered with `AHI_LoadSound()` under a number; a channel plays one sound at a time, at its own rate, volume and stereo position. Sixteen effects at once need sixteen channels. Asking for more channels than the mode has makes `AHI_AllocAudio()` fail, and every allocated channel lowers the level of all of them, see [Volume and the Number of Channels](ahi_audio.md#volume-and-the-number-of-channels).

Three calls control a channel, `AHI_SetSound()`, `AHI_SetFreq()` and `AHI_SetVol()`; `AHI_Play()` combines them in one tag list. The rules that the first example of [Sound](ahi_audio.md#complete-example-notes-from-a-player-hook) uses without explaining them:[^lowlevel]

| Element | Meaning |
|---|---|
| `AHIP_BeginChannel, n` … `AHIP_EndChannel, 0` | bracket around the tags for channel `n`; one call may hold several brackets, and those channels start together |
| `AHIP_Sound`, `AHIP_Freq`, `AHIP_Vol`, `AHIP_Pan` | which sound, played at how many frames per second, how loud (0x10000 is 1.0) and where (0 left, 0x10000 right) |
| `AHIP_Offset`, `AHIP_Length` | a part of the sound, in frames; give both or neither. For `AHI_SetSound()` a length of 0 with offset 0 is the whole sound |
| `AHIP_LoopSound` and the other `AHIP_Loop…` tags | what the channel plays when the sound has ended; they default to the first set, so **a sound repeats** |
| `AHIP_LoopSound, AHI_NOSOUND` | play once, then silence |
| `AHISF_IMM`, flag of the three `Set` calls | apply now. Without it the change waits until the current sound has ended. Outside a hook it must be set; in a `SoundFunc` it must not be set |
| `AHI_SetSound(ch, AHI_NOSOUND, 0, 0, ctrl, AHISF_IMM)` | stop a channel now |
| `AHI_SetFreq(ch, 0, ctrl, AHISF_IMM)` | hold a channel; it goes on from the same place when the frequency is set again |
| `SoundFunc`, the hook of `AHIA_SoundFunc` | called for a channel each time a sound has started on it, the way a Paula interrupt came when the chip had taken over the next sample. It gets the channel number and may queue the next sound |
| `AHIA_PlayerFunc` | a hook called at a fixed rate; the only place where several `Set` calls are sure to take effect in the same mixing pass |

The frequency is in frames per second of the *sample*, which explains `262 * sizeof(wave)` in that example: the sample holds one period of the wave, so playing it 262 times per second gives a tone of 262 Hz.

The next program loads two samples and plays each once, overlapping, on two channels. The hook only counts its calls, because it runs in interrupt context.

```c
#include <devices/ahi.h>
#include <utility/hooks.h>
#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/ahi.h>
#include <stdio.h>

#define RATE   22050
#define FRAMES (RATE / 2)                    /* 500 ms */

struct Device   *AHIBase;
struct AHIIFace *IAHI;

static int16 low[FRAMES], high[FRAMES];
static volatile uint32 started[2];           /* calls of the hook per channel */

/* Interrupt context: no Wait(), no DOS, no printf(). */
static uint32 sound_begun(struct Hook *hook UNUSED, struct AHIAudioCtrl *ctrl UNUSED,
                          struct AHISoundMessage *msg)
{
    if (msg->ahism_Channel < 2)
        started[msg->ahism_Channel]++;
    return 0;
}

static void square(int16 *out, int hz)
{
    for (int i = 0; i < FRAMES; i++)
        out[i] = (i * 2 * hz / RATE) & 1 ? 5000 : -5000;
}

static void once(struct AHIAudioCtrl *ctrl, uint16 channel, uint16 sound, Fixed pan)
{
    IAHI->AHI_Play(ctrl,
        AHIP_BeginChannel, channel,
        AHIP_Freq,      RATE,
        AHIP_Vol,       0x10000,
        AHIP_Pan,       pan,
        AHIP_Sound,     sound,
        AHIP_LoopSound, AHI_NOSOUND,         /* after the sound: silence, no repeat */
        AHIP_EndChannel, 0,
        TAG_DONE);
}

int main(void)
{
    struct Hook hook = { .h_Entry = (HOOKFUNC)sound_begun };
    struct AHISampleInfo s0 = { AHIST_M16S, low, FRAMES }, s1 = { AHIST_M16S, high, FRAMES };
    struct AHIAudioCtrl *ctrl = NULL;
    BOOL open = FALSE;
    struct MsgPort *port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);
    struct AHIRequest *io = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
        ASOIOR_Size, sizeof(*io), ASOIOR_ReplyPort, port, TAG_DONE);

    if (port == NULL || io == NULL)
        goto out;
    io->ahir_Version = 6;
    if (IExec->OpenDevice(AHINAME, AHI_NO_UNIT, (struct IORequest *)io, 0))
        goto out;
    open = TRUE;
    AHIBase = io->ahir_Std.io_Device;
    IAHI = (struct AHIIFace *)IExec->GetInterface((struct Library *)AHIBase, "main", 1, NULL);
    if (IAHI == NULL)
        goto out;

    ctrl = IAHI->AHI_AllocAudio(
        AHIA_AudioID,   AHI_DEFAULT_ID,
        AHIA_MixFreq,   AHI_DEFAULT_FREQ,
        AHIA_Channels,  2,                   /* two sounds at once, not more */
        AHIA_Sounds,    2,
        AHIA_SoundFunc, &hook,
        TAG_DONE);
    if (ctrl == NULL)
    {
        printf("the card is in use, or there is none\n");
        goto out;
    }
    square(low, 220);
    square(high, 660);
    if (IAHI->AHI_LoadSound(0, AHIST_SAMPLE, &s0, ctrl) == AHIE_OK &&
        IAHI->AHI_LoadSound(1, AHIST_SAMPLE, &s1, ctrl) == AHIE_OK &&
        IAHI->AHI_ControlAudio(ctrl, AHIC_Play, TRUE, TAG_DONE) == AHIE_OK)
    {
        once(ctrl, 0, 0, 0x4000);
        IDOS->Delay(10);                     /* 200 ms later the second one joins */
        once(ctrl, 1, 1, 0xC000);
        IDOS->Delay(40);                     /* both have ended by now */
        IAHI->AHI_ControlAudio(ctrl, AHIC_Play, FALSE, TAG_DONE);
        printf("hook calls: channel 0 %lu, channel 1 %lu\n", started[0], started[1]);
    }
out:
    if (IAHI)
    {
        IAHI->AHI_FreeAudio(ctrl);           /* NULL is allowed; unloads the sounds */
        IExec->DropInterface((struct Interface *)IAHI);
    }
    if (open)
        IExec->CloseDevice((struct IORequest *)io);
    IExec->FreeSysObject(ASOT_IOREQUEST, io);
    IExec->FreeSysObject(ASOT_PORT, port);
    return 0;
}
```

A sample registered as `AHIST_SAMPLE` must not be changed until `AHI_UnloadSound()` or `AHI_FreeAudio()`, and its memory must not be swapped out. The program does not change its arrays; for sample memory that you allocate, ask for `MEMF_SHARED`, which is locked by default ([Paging](../03_exec/virtual_memory_pager.md#paging)). On the examined systems nothing is swapped out at all, because the pager is not started. How many times the hook is called for a sound that plays once, once for the sound or a second time for the silence after it, was not tried: the program prints the counts so that a run shows it.

### A Stream on a Channel

A channel can also play data that is produced while it runs, and this is what the "switch buffers in the hook" of [Sound](ahi_audio.md#2-the-working-hook) stands for. The SDK example `Examples/AHI/Low-level/DoubleBuffer` shows the scheme:[^dynamic]

1. Register **two** buffers as two sounds of the type `AHIST_DYNAMICSAMPLE`, the type for samples that change while they are loaded.
2. Start sound 0 on the channel.
3. In the `SoundFunc`, which is called when a sound has started, queue the *other* sound with `AHI_SetSound(channel, other, 0, 0, ctrl, 0)`: no `AHISF_IMM`, so it begins when the current one ends. Then signal the process.
4. The process refills the buffer that has just finished.

```c fragment
/* Fragment: the hook of a double-buffered channel; next is 0 or 1 */
static uint32 sound_begun(struct Hook *h, struct AHIAudioCtrl *ctrl, struct AHISoundMessage *m)
{
    struct Stream *s = h->h_Data;

    s->next ^= 1;
    IAHI->AHI_SetSound(m->ahism_Channel, s->next, 0, 0, ctrl, AHISF_NONE);  /* after this one */
    IExec->Signal(s->loader, s->refill);     /* the process fills the other buffer */
    return 0;
}
```

Each buffer must hold at least as many frames as the mode's `AHIDB_MaxPlaySamples` (read with `AHI_GetAudioAttrs()`), scaled by sample rate over mixing rate. The autodoc advises against this type where it can be avoided, because it costs more processor time than `AHIST_SAMPLE`. For a plain stream the device interface with two linked requests does the same with less code.

---

## Playback Position

**AHI has no call that reports the position of a running `CMD_WRITE` request.** `io_Actual` is filled in when the request comes back, complete or aborted. What the program has is the **reply**: each one says that all frames of that buffer were played. A video player builds its clock from that:[^position]

1. Count the frames of all requests that were replied to. This count is exact, and it is the clock of the sound card: it does not drift against what the listener hears.
2. Between two replies, add the time since the last reply, measured with `ReadEClock()` ([timer.device](timer_device.md#itimer-reading-the-clock-without-a-request)), times the sample rate, and never more than one buffer.
3. At the next reply, drop the estimate and continue from the count.

```c fragment
/* Fragment: frames heard so far; replied and last_reply are updated at each reply */
uint64 now   = eclock_now();                           /* ReadEClock(), as 64 bits */
uint64 extra = (now - last_reply) * RATE / eclock_rate;
if (extra > FRAMES) extra = FRAMES;                    /* never beyond the playing buffer */
uint64 heard = replied + extra;
```

The estimate is as good as the replies are regular. With 100 ms buffers on the emulated card they came every 88 to 106 ms, so single values are off by up to about 12 ms there; smaller buffers give more replies and a smaller error. The constant part of the delay, the path from the mixer to the loudspeaker, is not in the count; see the next section. No figure from real hardware is known to us.

The low-level interface has a direct way. The effect `AHIET_CHANNELINFO`, installed with `AHI_SetEffect()`, makes AHI call a hook with an array that holds, per channel, the offset in frames that the channel has reached. The structure is `struct AHIEffChannelInfo` in `devices/ahi.h`. The autodoc of SDK 54.25 has no entry for `AHI_SetEffect()`; the description is in the autodoc of AHI 4 on the author's site. How often the hook is called is not documented there, and it was not tried here.

---

## Latency

The delay between "the program decides to play" and "the listener hears it" has three parts, and the program controls only the first:[^latency]

| Part | Size | Who sets it |
|---|---|---|
| Waiting in the program's own queue | stream: what is still queued in front of the new data, up to two buffers. Separate request or channel: nothing | the program: buffer length |
| The mixing pass of AHI | a new sound is taken up at the next pass. On the examined unit a pass was about 20 ms: the first reply to a 100 ms buffer came after 120 ms | device interface: AHI and the unit's mode; no documented setting. Low-level interface: the pass follows `AHIA_PlayerFreq`, for example 50 Hz gave 960 frames at 48000 Hz |
| The buffer of the driver and the card | the driver fills one half of a ring buffer while the card plays the other; the sizes of `sb128.audio` were not examined | the driver |

For a mode that calls itself real-time (`AHIDB_Realtime`), the autodoc promises that a `Set` call made in the player hook takes effect within "about 10 ms". Of `device.audio` the AHI readme says only that the driver "does not work with applications that require less than 20 ms latency"; how much delay it adds was not measured. Nothing here was measured on real hardware.

What follows for a program:

- **An effect that must sound at once is not appended to a stream.** With 100 ms buffers a shot would be heard 100 to 200 ms late. Send it as a request of its own, or mix it into the *next* buffer of an own mixer with short buffers.
- **Music and video sound**: buffers of 50 to 100 ms. The delay does not matter, because the picture follows the sound position.
- **Own mixer for a game**: the buffer length is the latency you choose. 20 ms is one mixing pass of the examined unit; whether shorter buffers gain anything, and how short a buffer may be before it runs dry, was not measured. The buffer must be longer than the longest time your mixing thread can be kept from running, so give that thread a priority above the rest of the game and let it sleep between buffers ([Tasks and Scheduling](../03_exec/tasks_and_scheduling.md)).
- **A higher `AHIA_PlayerFreq`** shortens the pass of a low-level client. The autodoc asks that mixing rate divided by player frequency stays above 80 and fits in 16 bits.

### When the Next Buffer Comes Late

If the program has not sent the next request when the playing one ends, the output of this stream stops until the request arrives. What exactly is heard, and whether a request that is linked to an already finished one starts at once, was not tested; treat it as a gap. The late data is not skipped: it plays in full, later. A stream that had a gap is therefore behind a clock that kept running.

A program notices the condition by itself: the reply of the playing request arrives while the other request of the pair is not in flight. A player that takes its position from the count of played frames needs no repair, because the count stood still during the gap, and the picture waits with it. A player that follows a timer must drop sound or picture to catch up; that is one more reason to make the sound the master clock.

### Pause, Stop and Volume of Your Own Stream

`CMD_STOP` and `CMD_START` act on all programs that use the unit, so they are not a pause button. For one stream:

- **Pause, the simple way**: stop sending. The stream goes silent after what is queued, at most two buffers.
- **Pause at once**: abort both requests, the waiting one first, with `AbortIO()` and `WaitIO()`. With `ahir_Version` 6 the `io_Actual` of the aborted playing request says how many bytes of it were played; resume by sending the rest.
- **Volume and stereo position** are fields of each request. A new value takes effect with the next request that is sent, that is, one to two buffers later. For a quicker fade, scale the samples yourself or use shorter buffers. No documented way changes a request that is already queued.
- **Low-level interface**: `AHI_SetVol()` with `AHISF_IMM` changes a channel at once, and `AHI_SetFreq()` with 0 holds it.

---

## Sample Formats

The type of a sample, `ahir_Type` of a request or `ahisi_Type` of a loaded sound, is one of these constants of `devices/ahi.h`:[^formats]

| Type | Frame | Since |
|---|---|---|
| `AHIST_M8S` | one signed byte | V4 |
| `AHIST_S8S` | two signed bytes, left then right | V4 |
| `AHIST_M16S` | one signed 16-bit value | V4 |
| `AHIST_S16S` | two signed 16-bit values, left then right | V4 |
| `AHIST_M32S` | one signed 32-bit value | V6 |
| `AHIST_S32S` | two signed 32-bit values | V6 |
| `AHIST_L7_1` | eight signed 32-bit values | V6; plays only in a 7.1 mode and is not mixed down to stereo |

In the names, M is mono, S stereo, the number the bits per value, and the last S means signed. "V6" means that the request was opened with `ahir_Version` 6. `AHI_SampleFrameSize(type)` returns the bytes per frame.

What a decoder has to convert before it hands samples to AHI:

- **Byte order**: values are big-endian, the order of the processor. A WAV file is little-endian: swap 16-bit and 32-bit samples after loading.
- **Unsigned 8-bit**, the format of 8-bit WAV files: subtract 128. The type `AHIST_M8U` is marked obsolete in the header.
- **Floating point**: there is no float type. Convert to 16 or 32 bits.
- **5.1 and other layouts**: the only type with more than two channels is `AHIST_L7_1`. Mix down to stereo yourself.
- **Any sample rate** is accepted: AHI converts to the rate of the card.

---

## Sound Hardware by Machine

A program that uses unit 0 does not need to know the card: it gives 16-bit stereo at its own rate, and AHI converts. The table is for judging what users have:[^hardware]

| Machine | Sound on the board | AHI driver | Part of AmigaOS |
|---|---|---|---|
| AmigaOne X5000 | none | that of a PCI or PCIe card; see the [driver table](ahi_audio.md#audioids) | drivers for common PCI cards are on the system disk |
| AmigaOne X1000 | HD audio, 7.1 channels, S/PDIF | `hdaudio.audio` | no: from A-EON, later in Enhancer Software. The first machines came with a PCI sound card |
| AmigaOne A1222 | yes; chip not identified here | `a1222.audio` | no: Enhancer Software 2.2 |
| Sam460ex | ALC655 codec behind the SM502 | `sm502.audio` | yes, since 4.1 Update 5 |
| Sam460cr, Sam460LE | none | that of a card | — |
| Sam440ep | CS4281 with an ALC655 codec | `cs4281.audio` | yes |
| Pegasos II | AC97 of the VT8231, line out and optical S/PDIF | `via-ac97.audio` | yes |
| AmigaOne XE | AC97 of the VIA 686B | `via-ac97.audio` | yes |
| Classic Amiga with PowerPC card | Paula | `paula.audio` (68k code) | yes |

Rates, bit depths and channel counts per driver were examined for one case only: the ES1370 mode of `sb128.audio` has 16 bits, stereo, and 11 rates from 5500 to 48000 Hz. For every other driver they were not examined; a program reads them from the mode with `AHI_GetAudioAttrs()` (`AHIDB_Bits`, `AHIDB_Frequencies`, `AHIDB_MaxChannels`). Which PCI card X5000 owners most often use is not known to us.

**Sound over HDMI or DisplayPort of a Radeon card: plan without it.** No AHI driver on the examined system disks or in the examined Enhancer Software packages names a graphics card, and the reconstruction of RadeonRX.chip 2.11 shows that its start-up code switches the card's audio part off. RadeonHD.chip was not examined for this. This is our conclusion from files, not a statement of the vendors. USB sound cards have no driver in any examined package either; see [Isochronous Transfers and USB Sound](../16_updates/drivers_network_history.md#isochronous-transfers-and-usb-sound).

---

## AHI Rule or Property of One Driver

All measurements of this page and of [Sound](ahi_audio.md) come from one emulated card. What carries over to other cards:

| Statement | Comes from |
|---|---|
| One allocation per card; units share, low-level clients do not | AHI and the driver interface: the driver claims its card in `AHIsub_AllocAudio()`. A driver could allow more; the drivers read here do not |
| `CMD_WRITE` returns when played; linked requests are gapless | AHI, documented |
| Muting by priority beyond the channel count | AHI, documented; not tried |
| Level divided by the number of low-level channels | AHI (measured in the mix buffer, before the driver) |
| Mixing pass of about 20 ms on a unit | seen with this driver and mode; not documented |
| Replies every 88 to 106 ms for 100 ms buffers | emulated card; timing under emulation |
| 11 rates from 5500 to 48000 Hz, 16 bits | `sb128.audio` |
| 446 Hz instead of 440 Hz | the clock divider of the ES1370; other chips have other errors, or none |

---

## Best Practices

1. Choose one path for music and effects; a unit and a low-level client do not share a card.
2. Open unit 0, and go on without sound if the open fails.
3. Use one request per effect, from a small pool; set its priority before sending.
4. Make the sound position the master clock of a player: count the frames of replied requests.
5. Keep effects out of long stream buffers.
6. Convert little-endian and unsigned samples when loading, not in the mixer loop.
7. Allocate as many low-level channels as you play at once, and not more.
8. In a hook only count, switch and signal.

---

## Pitfalls

### 1. Music Here, Effects There

```c fragment
/* Wrong: the second open fails, or the first one did */
IExec->OpenDevice(AHINAME, AHI_DEFAULT_UNIT, (struct IORequest *)music, 0);
ctrl = IAHI->AHI_AllocAudio(AHIA_AudioID, AHI_DEFAULT_ID, /* ... */ TAG_DONE);   /* NULL */
```

The unit holds the card, so the low-level allocation for the same card returns `NULL`. Play the effects as requests on the same unit, or give the low-level client a `device.audio` mode.

### 2. The Effect at the End of the Queue

```c fragment
/* Wrong: the shot is heard when 200 ms of music have played */
shot->ahir_Link = music_playing;
IExec->SendIO((struct IORequest *)shot);

/* Right: not linked, starts at the next mixing pass */
shot->ahir_Link = NULL;
IExec->SendIO((struct IORequest *)shot);
```

`ahir_Link` means "after that request". It is for the next piece of one stream, not for a sound that should join now.

### 3. The Computed Clock

A player that shows frame `n` at `n / 25` seconds after the start, by a timer, drifts against the sound: the emulated ES1370 played 1.4 percent fast. Derive the time from the frames that were played.

### 4. The WAV File Played Raw

16-bit samples from a WAV file, handed over without swapping, give loud noise: every value has its bytes in the wrong order. 8-bit samples without the subtraction of 128 give a distorted sound with a click at each start and end.

### 5. The Loop That Was Not Asked For

```c fragment
/* Plays forever: the loop tags default to the sound itself */
IAHI->AHI_Play(ctrl, AHIP_BeginChannel, 0, AHIP_Freq, RATE, AHIP_Vol, 0x10000,
    AHIP_Pan, 0x8000, AHIP_Sound, 3, AHIP_EndChannel, 0, TAG_DONE);

/* Plays once */
IAHI->AHI_Play(ctrl, AHIP_BeginChannel, 0, AHIP_Freq, RATE, AHIP_Vol, 0x10000,
    AHIP_Pan, 0x8000, AHIP_Sound, 3, AHIP_LoopSound, AHI_NOSOUND,
    AHIP_EndChannel, 0, TAG_DONE);
```

---

## Compared With Other Systems

| Task | AHI | SDL 2 | OpenAL | ALSA |
|---|---|---|---|---|
| Several sounds | a request or a channel per sound | the program mixes in its callback, or SDL_mixer | a source per sound | the program or a sound server mixes |
| Position of a stream | count replies; `AHIET_CHANNELINFO` for channels | count the bytes the callback delivered | `AL_SAMPLE_OFFSET` of a source | `snd_pcm_delay()` |
| Latency setting | buffer length; player frequency | `samples` of the audio specification | set by the implementation | period and buffer size |
| Float samples, 5.1 | no; 7.1 only | yes | by extension | yes |

The model closest to the device interface is a queue of buffers per source, as in OpenAL; the difference is that AHI tells you when a buffer was *played* and nothing in between.[^compare]

---

## FAQ

**How many sounds can play at once?** Device interface: as many as the unit has channels in the user's preferences, 16 on the examined system; further requests are muted by priority. Low-level interface: as many as you allocated, up to `AHIDB_MaxChannels` of the mode, 128 for the examined mode.

**Can a second thread of my program send requests?** A request is replied to the port it names, and only the task that owns the port can wait on it. Give each thread that plays sound its own port and its own copies of the request; see [The Device Model](device_model.md).

**Which output rate should my mixer use?** Any; 44100 or 48000 Hz avoid needless conversion on most cards. AHI converts to the card's rate.

**What does SDL use?** See [SDL, GL4ES and Mesa](../07_3d/sdl_gl4es_mesa.md).

---

## References

- SDK 54.25: `devices/ahi.h`, `interfaces/ahi.h`; `Documentation/AHI/Docs/ahidev` (developer guide, chapters 5 and 6), `ahi.doc`, `Documentation/AHI/ChangeLog`; `Examples/AHI/Low-level/DoubleBuffer`
- [Autodoc of AHI 4](https://www.lysator.liu.se/ahi/v4-site/files/ahi/doc/ahi.html) on the author's site, for `AHI_SetSound()`, `AHI_SetFreq()` and `AHI_SetEffect()`, which have no entry in the autodoc of the SDK
- x5000-emu, `docs/audio.md`; `research/radeon-polaris`

## See Also

- [Sound](ahi_audio.md)
- [timer.device](timer_device.md)
- [Audio Drivers](../14_driver_development/audio_drivers.md)
- [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md)
- [Full Screen and Frame Loop](../06_graphics/fullscreen_and_frame_loop.md)
- [Input for Games](../08_gui/game_input.md)
- [Enhancer Software](../16_updates/enhancer_software.md)

[^multi]: AHI developer guide in the SDK (`Documentation/AHI/Docs/ahidev`), sections 6.3.3 "Playing multiple sounds at the same time" and 6.3.4 "Suggested precedences". That two openers of unit 0 are mixed was tried on the emulated X5000 ([Sound](ahi_audio.md#who-can-play-at-the-same-time)); two requests of one opener, and the muting, were not. The 16 channels are the preferences of that system.
[^lowlevel]: `ahi.doc/AHI_PlayA` and `AHI_AllocAudioA` (hooks); developer guide, sections 5.5.1 and 5.5.2, for looping by default, `AHISF_IMM`, stopping and holding a channel. `AHI_SetSound()` and `AHI_SetFreq()` have no entry in the `ahi.doc` of SDK 54.25; their flags and special values are from the [autodoc of AHI 4](https://www.lysator.liu.se/ahi/v4-site/files/ahi/doc/ahi.html). The rules for sample memory are in `ahi.doc/AHI_LoadSound`.
[^dynamic]: `Examples/AHI/Low-level/DoubleBuffer/DoubleBuffer.c` in the SDK, written for a 68k compiler; the fragment is our transcription to the interface calls and was not compiled as a program or run. `AHIDB_MaxPlaySamples` and the advice against the type: `ahi.doc/AHI_GetAudioAttrsA` and `AHI_LoadSound`.
[^position]: `ahi.doc/CMD_WRITE` documents `io_Actual` as a result only; no other field or command of the device reports a position. The interpolation is our proposal, built on the reply times measured in the emulator ([Sound](ahi_audio.md#complete-example-a-gapless-stream)); it was not run. `AHIET_CHANNELINFO`: `devices/ahi.h` and the [autodoc of AHI 4](https://www.lysator.liu.se/ahi/v4-site/files/ahi/doc/ahi.html), `AHI_SetEffect`.
[^latency]: The 120 ms and the 960 frames were measured on the emulated X5000 with sb128.audio 5.23. The promise for real-time modes is in `ahi.doc/AHI_GetAudioAttrsA`, the limits of the player frequency in `ahi.doc/AHI_AllocAudioA`, the 20 ms of `device.audio` in `Documentation/AHI/ahidev.readme` (the `ChangeLog` records the note as a "20 ms limit"). The behavior after a late buffer, and all advice on buffer lengths, are our conclusions; none was measured.
[^formats]: `devices/ahi.h`; versions from `ahi.doc/AHI_LoadSound` and the note of `ahi.doc/CMD_WRITE` that 32-bit samples need V6. The limits of `AHIST_L7_1` are in the BUGS part of `AHI_LoadSound`. Whether `CMD_WRITE` accepts `AHIST_L7_1` is not stated in the autodoc and was not tried.
[^hardware]: Boards: [AmigaOne X5000](../01_hardware/x5000/amigaone_x5000.md), [AmigaOne X1000](../01_hardware/x1000/amigaone_x1000.md), [Sam460ex](../01_hardware/sam460ex/sam460ex.md), [Pegasos II](../01_hardware/pegasos2/pegasos2.md), [Programming a Classic Amiga](../14_driver_development/machine_classic.md#sound); driver origins: [Enhancer Software](../16_updates/enhancer_software.md) and [Drivers and Network History](../16_updates/drivers_network_history.md). On the emulated Pegasos II the driver found the device and its codec did not answer, so nothing was played there. The mode data are from the emulated X5000. HDMI: driver lists of the examined system disks and of the Enhancer archives 1.3 to 2.2; x5000-emu, `research/radeon-polaris`, reading of the start-up code of RadeonRX.chip 2.11, not seen on a card.
[^compare]: SDL 2: [`SDL_AudioSpec`](https://wiki.libsdl.org/SDL2/SDL_AudioSpec). OpenAL: [OpenAL 1.1 specification](https://www.openal.org/documentation/openal-1.1-specification.pdf), sections on sources and buffer queues. ALSA: [PCM interface](https://www.alsa-project.org/alsa-doc/alsa-lib/pcm.html).
