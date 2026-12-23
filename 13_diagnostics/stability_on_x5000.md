[← Home](../README.md) · [Diagnostics](README.md)

# Stability on the X5000 — Freeze, Crash or Reboot on a Real Board

> **Type**: guide
> **Applies to**: AmigaOne X5000 with AmigaOS 4.1 FE; kernels 53.89 and 54.30 were examined, 54.57 for K1, K2 and K7 only

## Overview

The pointer stops, the clock stops, and the screen shows a perfect picture of the last second. The usual reaction is the reset button, and with it goes the only evidence: the kernel's messages are in RAM, and the state of the locks is in RAM. After the reset, "it froze again" is all that is known.

Most freezes look alike from the chair. They have different causes, and a few minutes of preparation are enough to tell them apart: a serial cable, one word on the kernel command line, and a small program that reports every few seconds which parts of the system are still alive. The result is a text file that ends in one of a handful of ways, and each way points to a cause.

This guide is for the owner of a board. It describes how to set up the capture *before* the next freeze, how to read the end of the log, what can be checked without risk, and what to do about the known causes.

**What the statements here rest on.** No measurement on a real X5000 was available for this article. Three kinds of knowledge are kept apart:

| Marked as | Means |
|---|---|
| `[RE]` | read in the machine code. It is the same code on a real board |
| `[Live]` | seen in the emulated X5000. Symptoms should carry over; timing and frequency do not |
| `[Web]` | reported by owners of real boards. The link is under References |

---

## Prerequisites

- A second computer with a serial port or a USB adapter for RS-232, and a **null-modem** cable. An owner reads the X5000 this way `[Web: null-modem cable]`.
- A terminal program that can write everything to a file.
- The serial connector on the rear of the board. A developer of the system states that the rear DB9 connector is port 0 of `serial.device`, and that the second port is not connected to any header `[Web: serial port]`. Port 0 is the UART that the kernel uses for its messages `[RE]`.
- Ten minutes with a machine that works.

---

## Step 1: Connect the Console

1. Set the terminal to **115,200 baud, 8 data bits, no parity, 1 stop bit**, no flow control, and switch on logging to a file (x5000-emu, `docs/real-board-checklist.md` §1).
2. Switch the board on. The first lines come from U-Boot and appear before any picture, for example `U-Boot 2014.04 (Oct 17 2016 - 08:22:22)`.
3. If nothing appears, check the cable type first. The jumper J8 selects the port that U-Boot uses: shorted is the first port, open is the second (U-Boot source of the board, through x5000-emu, same section). AmigaOS does not read the jumper; it always writes to the first port `[RE]`.

**Unplug what sends.** U-Boot also accepts input from the port. A terminal that sends characters during the start can stop the countdown or choose a menu entry; see [Firmware and amigaboot](../02_boot/firmware_and_amigaboot.md#pitfalls).

## Step 2: Switch On the Kernel Output

The kernel writes to the port only if its command line contains `serial`. From a Shell:

```sh
NVGetVar os4_commandline
NVSetVar os4_commandline "serial"
```

Write down the old value first. `NVSetVar` writes to the boot card at once, and without a value it **deletes** the variable (`NVSetVar.doc` on the system disk). To try the option for one start only, use the U-Boot command line:

```sh
printenv os4_commandline
setenv os4_commandline serial
boota
```

Without `saveenv` the setting is gone after the next reset.

| Command line | Kernel | Use |
|---|---|---|
| `serial` | stock | **start here.** Little output, normal speed, complete crash reports |
| `serial debuglevel=5` | `kernel.debug` | a start that stops; a driver that does not come up |
| `serial debuglevel=7` | `kernel.debug` | the same with every task and module; slow, hundreds of kilobytes per boot |
| `serial munge debuglevel=1` | `kernel.debug` | suspected use of freed memory. The update instructions give this line for beta tests `[Web: U-Boot update]` |

How to add the debug kernel as a *second* boot entry, and what its lines mean, is in [Kernel Debug Output](kernel_debug_output.md).

**The debug kernel changes the timing.** A user in a thread about X5000 boot freezes wrote in 2022 that his disappeared with it `[Web: white screen]`. That does not make it a cure, but it is a finding: a fault that depends on timing is more likely a race than a defective part `[Inferred]`. Note it.

## Step 3: Start a Heartbeat

The pager deadlock prints nothing. A silent log therefore says nothing by itself. The program below makes silence meaningful. It writes one line every five seconds with three facts:

- it can still write: processor, timer interrupt and scheduler work;
- **input**: whether Intuition's clock still advances. input.device drives it, so it stops when input.device is blocked;
- **memory**: whether the lock that every allocation needs is free. See [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md).

It reads two public counters and allocates 64 bytes per beat. `IExec` and `IIntuition` come from the startup code (`-lauto`).

```c
/* Reports over the debug output that the machine is alive, and which parts.
   Usage: Run >NIL: heartbeat [number of beats, default: until Ctrl-C]
   Port and request are allocated before the loop. The loop does not wait
   for the memory lock, for DOS or for a window. */
#include <stdio.h>
#include <stdlib.h>

#include <devices/timer.h>
#include <dos/dos.h>
#include <exec/exec.h>
#include <exec/execbase.h>
#include <exec/exectags.h>
#include <intuition/intuitionbase.h>
#include <proto/exec.h>
#include <proto/intuition.h>

#define PERIOD 5                        /* seconds between two beats */

int main(int argc, char **argv)
{
    uint32 beats = argc > 1 ? (uint32)strtoul(argv[1], NULL, 10) : 0;
    uint32 n = 0, busy = 0, lastDisp = 0, lastInput = 0, signals = 0;
    struct MsgPort *port;
    struct TimeRequest *req = NULL;
    BOOL open = FALSE;
    int rc = 20;

    port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);
    if (port != NULL)
        req = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
            ASOIOR_ReplyPort, port,
            ASOIOR_Size,      sizeof(struct TimeRequest),
            TAG_DONE);
    if (req != NULL)
        open = IExec->OpenDevice(TIMERNAME, UNIT_VBLANK,
                                 (struct IORequest *)req, 0) == 0;
    if (open) {
        uint32 mask = 1UL << port->mp_SigBit;

        rc = 0;
        IExec->SetTaskPri(IExec->FindTask(NULL), 5);
        IExec->DebugPrintF("[heartbeat] start, exec %lu.%lu\n",
            (uint32)SysBase->lib_Version, (uint32)SysBase->lib_Revision);

        lastDisp = ((struct ExecBase *)SysBase)->DispCount;
        while (beats == 0 || n < beats) {
            struct IntuitionBase *ib = (struct IntuitionBase *)IntuitionBase;
            uint32 disp, input;
            APTR p;

            req->Request.io_Command = TR_ADDREQUEST;
            req->Time.Seconds = PERIOD;
            req->Time.Microseconds = 0;
            IExec->SendIO((struct IORequest *)req);
            signals = IExec->Wait(mask | SIGBREAKF_CTRL_C);
            if (signals & SIGBREAKF_CTRL_C) {
                IExec->AbortIO((struct IORequest *)req);
                IExec->WaitIO((struct IORequest *)req);
                break;
            }
            IExec->WaitIO((struct IORequest *)req);

            /* NULL at once if another task holds the memory lock. FreeVec()
               has no such option: Forbid() keeps others from taking the
               lock between the two calls. */
            IExec->Forbid();
            p = IExec->AllocVecTags(64, AVT_Type, MEMF_PRIVATE,
                AVT_Wait, FALSE, AVT_NoExpunge, TRUE, TAG_DONE);
            if (p != NULL) {
                IExec->FreeVec(p);
                busy = 0;
            } else {
                busy++;
            }
            IExec->Permit();

            disp = ((struct ExecBase *)SysBase)->DispCount;
            input = ib->Seconds * 1000 + ib->Micros / 1000;
            IExec->DebugPrintF("[heartbeat] %lu: %lu task switches, input %s, memory %s (%lu)\n",
                ++n, disp - lastDisp,
                input != lastInput ? "alive" : "STOPPED",
                busy ? "BUSY" : "free", busy);
            lastDisp = disp;
            lastInput = input;
        }
        IExec->DebugPrintF("[heartbeat] end\n");
        IExec->CloseDevice((struct IORequest *)req);
    }
    if (req != NULL)
        IExec->FreeSysObject(ASOT_IOREQUEST, req);
    if (port != NULL)
        IExec->FreeSysObject(ASOT_PORT, port);
    return rc;
}
```

The program was run in the emulator with both kernels, and the indicators were tested one by one `[Live]` exec 54.30, the disturbed cases with a period of one second. Normal operation, called with the argument 1:

```text
[heartbeat] start, exec 54.30
[heartbeat] 1: 2684 task switches, input alive, memory free (0)
[heartbeat] end
```

While a test program held `LockIBase()` for three seconds:

```text
[heartbeat] 2: 537 task switches, input STOPPED, memory free (0)
[heartbeat] 3: 528 task switches, input alive, memory free (0)
```

While another program allocated and freed 1 MiB without a pause, on a healthy system:

```text
[heartbeat] 1: 101 task switches, input alive, memory BUSY (1)
[heartbeat] 2: 98 task switches, input alive, memory BUSY (2)
```

The first line after the start always says `input alive`, because there is nothing to compare with.

**A few BUSY lines are normal under load.** Only a counter that grows for a minute while the screen stands still is a finding. The behavior during a real pager deadlock was not tested; in the deadlocks that were inspected, the memory lock was held `[Live]`, so BUSY is expected `[Inferred]`. Two gaps remain. The two tasks of a deadlock can come from `NewStackRun()` without the memory lock; it then reads `free` until a third task gets stuck with it. And if the 64 bytes need a new slab at that moment, the heartbeat itself waits for the page layer and falls silent `[Inferred]` from the code.

Start it at the end of `S:User-Startup`:

```sh
Run >NIL: C:heartbeat
```

---

## Step 4: Read the End of the Log

```mermaid
flowchart TB
    S["The machine stopped"] --> Q1{"Does the heartbeat<br/>still arrive?"}
    Q1 -->|"no"| R0{"Last lines?"}
    Q1 -->|"yes"| Q2{"memory BUSY<br/>for a minute?"}
    R0 -->|"U-Boot banner"| REB["Reboot:<br/>case E"]
    R0 -->|"nothing special"| DEAD["Kernel or hardware<br/>stopped: case D"]
    Q2 -->|"yes"| Q3{"Report cut off after<br/>'Registers pointing<br/>to code:'?"}
    Q3 -->|"yes"| K2["Alert under<br/>a lock: case B"]
    Q3 -->|"no"| K1["Pager deadlock<br/>likely: case A"]
    Q2 -->|"no"| Q4{"A crash report<br/>in the log?"}
    Q4 -->|"yes"| CR["Crash of a system<br/>task: case C"]
    Q4 -->|"no"| GUI["input STOPPED: a GUI<br/>lock: case F"]
```

### Case A: Nothing, and Memory BUSY

The log has no error at all. The heartbeat goes on, `memory BUSY` counts up, and `input STOPPED` follows sooner or later. The keyboard and the mouse seem dead, which looks like a USB fault. This matches the deadlock in the page layer of the kernel, [K1](known_defects.md#k1-deadlock-in-the-pager). It is in the code of 53.89, 54.30 and 54.57 `[RE]`.

Typical moments in the emulator: the start of the desktop, the first command in a new Shell, a program that starts several processes `[Live]`.

### Case B: A Report That Breaks Off

```text
Kernel command line: serial

Registers pointing to code:
```

A program freed a wrong address, and the kernel stopped it while it held the memory lock: [K2](known_defects.md#k2-alert-with-the-memory-lock-held) `[RE]` `[Live]`. Here the program is at fault for the free, and the kernel for the freeze. The lines before the end name the task. The examined system disk had one trigger that is easy to check: a program whose shared object is missing, [L1](known_defects.md#l1-missing-shared-object).

### Case C: A Complete Report

With the debug kernel, a crash is announced like this `[Live]`:

```text
[HAL_DfltTrapHandler] *** Warning: Fatal exception in task 0x6FF3A540 (input.device, etask = 0xEFFF4240) at ip 0x0181DAA4
[HAL_Alert] ALERT! 0x80000003
[HAL_SuspendTaskWithUpdate] Suspending 0x6FF3A540 with state=2, DAR=0x00000000, at IP=0x0181DAA4, LR=0x019EE1B4
```

These three lines come from the debug kernel; the stock kernel does not contain them `[RE]` 54.30. There, look for the line `Crashed process:` and the report that follows. If the task is your program, the machine normally goes on. If it is `input.device`, a file system or a USB task, the machine is as good as frozen, although nothing is deadlocked. Take the **first** report in the log. Later ones are often consequences. [Reading Crash Logs](crash_logs.md) explains the rest.

### Case D: The Heartbeat Stops Too

Now nothing runs any more. Known software causes are few: code that runs with interrupts off, or an interrupt that is never acknowledged `[Inferred]`. A single task in an endless loop does *not* give this picture unless its priority is above 5. The known kernel deadlocks normally do not either; the exception is a heartbeat that gets caught itself, see step 3. If freezes of case A and case D alternate on one machine, think of that first. Otherwise suspect drivers and cards first, then memory, cooling and power supply.

### Case E: The U-Boot Banner Appears Again

The machine was reset. AmigaOS resets the board by setting a GPIO line `[RE]`, for example after "Reboot" in the crash window. The kernel uses the processor's watchdog, but the log shows its control register as 0xCC140000 `[Live]`, both kernels. The two bits that select a reset are zero in this value, so the watchdog does not restart the board by itself `[Inferred]` from the register layout of the e5500.

A reboot without a report and without a request is therefore *not* explained by any known defect of the system. It fits power, temperature or a defective module better `[Inferred]`. Compare the text before the banner with other cases: several reboots at the same point speak for software, at random points for hardware.

### Case F: Input Stopped, Memory Free

**A dead Ctrl-Amiga-Amiga does not prove a dead kernel.** The USB keyboard driver evaluates the reset only after input.device has taken the keys. With input.device stalled for 11 s, the reset came when the stall ended `[Live, emulated]`. The article [Input Path](../08_gui/input_path.md#telling-the-cases-apart) has a table that tells the cases apart, and a check with the Num Lock light that nobody has tried on a board yet.

Something holds a lock of the graphical system, or input.device waits for a program. Programs without windows go on: a serial Shell would still answer. One proven way to get there is [I1](known_defects.md#i1-nested-lockscreen). A second place with a suspicious lock order between Intuition and the layer functions is listed as an unproven candidate in [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md#outside-the-kernel).

---

## Step 5: Look Into the Frozen Machine

In cases C and F the system still runs. A Shell on the serial port can then answer questions. **It must be open before the freeze**, because afterwards nobody can type the command: put the line at the end of `S:User-Startup`. An owner of an X1000 used this to read the debug buffer of a frozen machine `[Web: unstable X5000]`:

```sh
NewShell AUX:
```

On the X5000 the kernel messages and unit 0 share one connector, so both appear mixed. For this reason use it instead of a verbose log, not in addition. It was not tested for this article. In cases A and B it cannot help, because every command that is loaded needs memory.

Useful commands: `Status` (which processes exist), `DumpDebugBuffer`, `Version FULL kernel`. Then restart; a system in this state should not write to disks any longer.

---

## Safe Checks

All of these only read.

| Check | How | What it tells |
|---|---|---|
| Versions | `Version FULL kernel`, `Version FULL dos.library`; the first answers for example `kernel 54.30 (01/01/2021)` `[Live]` | which entries of [Known Defects](known_defects.md) apply |
| Boot options | `NVGetVar os4_commandline` | whether `serial` is active |
| Memory seen by U-Boot | the `DRAM:` lines of the serial log | module names, size, interleaving. The message `failed to read SPD from address 81` appears in logs of a board with one module that ran `[Web: U-Boot logs]` |
| Cards seen by U-Boot | the `PCIe1:`, `PCIe2:` lines | a card that is missing here does not exist for AmigaOS |
| Chip revision | `CPU0:` line; `P5020, Version: 2.0, (0x82200020)` in published logs | same as the emulated machine |
| Same hardware, other system | Linux or MorphOS for some hours of load | freezes there too: hardware. Clean there: AmigaOS or a driver, though not a proof |

In U-Boot, `printenv` and `md` (memory display) are harmless. **Do not use `mm`, `mw` or `nm`**, which write, and do not use `saveenv` with values that you have not tested.

A list of register values that would help the emulator project is in x5000-emu, `docs/real-board-checklist.md`. It has nothing to do with stability.

---

## Complete Example: One Week of Observation

1. Day 1: connect the console, set `serial`, start the terminal log, install the heartbeat. Reboot once and check that `[heartbeat] start` arrives. Save this good log for comparison.
2. Work normally. Write down **every** start, not only the bad ones: a rate needs both numbers.
3. At a freeze, do not press anything for two minutes. The heartbeat needs that time to give a clear answer.
4. Write down: time, what was on the screen, whether the pointer moved, whether sound went on, lights of keyboard and disk.
5. Copy the last 200 lines of the log to a file. Then reset.
6. Assign a case from step 4.
7. After a week, change **one** thing: a card out, another file system, a start without `WBStartup`, the other kernel. Count again.

A table in this form is worth more than any description:

```text
 kernel   change              starts  frozen  case
 54.30    none                   20       3   A A F
 54.30    network card out       20       1   A
```

(Invented numbers, to show the form.) With rates like these, 20 starts are not enough to prove an improvement: three against one is well within chance.

---

## What to Do About It

| Case | Workaround | Basis |
|---|---|---|
| A | Start fewer things at the same time: remove programs from `WBStartup` or give them a start delay; do not run scripts with many short commands while the desktop is loading | the deadlock needs two tasks that map and unmap at once `[RE]` |
| A | Own programs: allocate once, keep worker tasks | [What a Program Can Do](../03_exec/kernel_locks_and_deadlocks.md#what-a-program-can-do) |
| B | Find the program that makes the bad free, update or remove it; install missing shared objects | [Shared Objects](../04_executables/shared_objects.md) |
| C | Update the module that crashed; test without the program that ran at that moment | the report names both |
| D, E | Remove cards one at a time, test the memory modules one at a time, check fans and power supply | exclusion |
| all | Decide about the current update | see [Before You Install an Update](#before-you-install-an-update) |

**Update 3.** Hyperion released Update 3 for AmigaOS 4.1 FE on 18 October 2025, with new kernels for the X5000 and "upgraded cache handling and DMA operation" `[Web: Update 3]`. Its kernel, 54.57, still contains K1 and K2 `[RE]`, and the debug kernel hung once in the emulator with a lock circle of the K1 family `[Live, emulated]`; see [Known Defects](known_defects.md#k1-deadlock-in-the-pager). It repairs other things, listed in [FE Update 3](../16_updates/update3.md), and is a reasonable step for a machine whose kernel is 54.28. The heartbeat then tells whether case A still occurs.

**Patched kernels.** For 54.57 there is none. For 53.89 and 54.30 there is a patch that removes K1 and K2 (x5000-emu, `docs/os4-pager-deadlock.md`). It was tested **in the emulator only**, never on a real board. Whoever tries it does an experiment: only as a second entry in the kicklayout, with the original kernel untouched, with the serial console connected, and with a backup of the disks.

**Network cards at boot.** In a forum thread of 2020 to 2022, several users report freezes between the boot picture and the desktop, one of them "about 1/20" of the cold boots, another by feeling one in ten. These are estimates, not counts. The first case in the thread was a loose SATA cable; the machine booted after it was seated again `[Web: white screen]`. That is a cheap check. One had no more hangs for some days after changing from a network card to the onboard port; another one had freezes with the onboard port, too `[Web: white screen]`. For these later reports no cause was found. The description would also fit case A, because the network start-up launches several processes, but nobody published a state of the locks `[Inferred]`.

---

## Before You Install an Update

1. **Know what the update can cure.** The two known causes of a complete freeze, [K1](known_defects.md#k1-deadlock-in-the-pager) and [K2](known_defects.md#k2-alert-with-the-memory-lock-held), are still in the kernel of FE Update 3 (54.57) `[RE]`. The same holds for [K7](known_defects.md#k7-extended-memory-when-no-page-is-left), the full `RAM:` disk. If your log shows case A or B, the update is no cure.
2. **Check the kernel version.** `Version FULL kernel` must not say 54.28: a failed `MutexAttempt()` in this version can stop task switching. Install the hotfix (54.30) or FE Update 3. FE Update 3 requires FE Update 2 **with** the hotfix; its installer checks this `[RE]`.
3. **Clean `DEVS:USB/fdclasses` before FE Update 3.** `usbsys.device` 53.31 reads every file there, and a long line, as in many icons, crashes the USB stack at each start ([U1](known_defects.md#u1-long-lines-in-usb-driver-descriptions)). Keyboard and mouse then run with simple drivers, and drivers from disk are missing. List the icons:

   ```sh
   List DEVS:USB/fdclasses PAT #?.info
   ```

   Move third-party `.info` files out of this drawer, and look again after each installation of a USB driver. Keep it so until a `usbsys.device` newer than 53.31 is shown to be repaired.
4. **Keep a way back.** Copy the old Kickstart modules to a drawer of their own and keep them as a [second configuration](../02_boot/kicklayout_and_loader.md#a-second-configuration). Change kernel, elf.library and the other modules together, not one by one: kernels from 54.48 on need an elf.library 54.x (change log of FE Update 3).
5. **Wait before the reset.** When the installer has finished, let the disk rest for **two seconds** before you reset or switch off, and do the same after every important write. NGFileSystem writes 1.5 s after the last change, and no command makes it write earlier ([F6](known_defects.md#f6-ngfs-loses-changes-at-dismount)) `[Live, emulated]`.
6. **Count before and after.** Note the number of starts and freezes with the old system first. Otherwise nobody can say later whether the update changed anything.

**What is known only from the emulator:**

| Statement | Basis | On a board |
|---|---|---|
| K1, K2, K7 are in 54.57 | code, and one hang of each kind | the code is the same; how often it strikes is not known |
| the USB stack crashes on a long line | code, and every start that was examined | expected, because nothing in it depends on the hardware `[Inferred]` |
| `hid.usbfd` 53.23 crashes without `nonvolatile.library` | code, and one start | **not expected**: a board has the memory chip that the library needs ([U2](known_defects.md#u2-hidusbfd-without-nonvolatilelibrary)) `[Inferred]` |
| NGFS loses changes at a dismount within 1.5 s | code, and test runs with dos 53.158 | expected; a drive with its own write cache may need longer `[Inferred]` |
| DMA in graphics.library 54.256 and `CopyMem()` | code only; the emulator has no DMA controller | not tested by anybody here. In `CopyMem()` it is off by default. In graphics.library it can be switched off with `GCTRL_SetUseDMA`, see [Graphics and GUI History](../16_updates/graphics_gui_history.md#the-dma-path-of-graphicslibrary-54256) |
| the installer of FE Update 3 | script was read, not run | – |

---

## What to Collect for a Report

- Case, count of starts and freezes, and what changed between the series.
- The complete serial log from the U-Boot banner to the end, as text. Remove serial numbers, network addresses and e-mail addresses first: U-Boot prints board data and `printenv` prints the MAC addresses.
- `Version FULL` of kernel, graphics.library and of the module in the report.
- Cards, memory modules, file system of the boot partition.
- For case C: the crash log, and the exact build of your program.

---

## Troubleshooting

### The Log Is Empty After U-Boot

`serial` is missing, or amigaboot started another configuration than you changed. The variable belongs to the firmware and applies to all kicklayout entries.

### The Log Contains Garbage

Wrong speed, or `serial.device` changed it. A program that opens unit 0 and sets another baud rate also changes the kernel's output, since both use the same UART `[Inferred]`.

### The Heartbeat Line Is Missing, the Rest Is There

`Run` could not find the program, or User-Startup stopped earlier. Start it by hand and look for `[heartbeat] start`.

### "input STOPPED" Although I Can Type

Intuition's time advances with the events of input.device. If no program is blocked and the message repeats, the assumption behind the indicator does not hold on your system. Report it; the test was made with 54.30 only.

### The Freeze Went Away With the Cable

Printing changes the timing. Compare counts with the same setting before you believe it. `KDebug console memory` turns the serial output off at run time.

---

## Pitfalls

### "The USB Driver Is Broken, the Mouse Is Dead"

In all inspected deadlocks the USB tasks were healthy and slept as usual. input.device waited `[Live]`. Another mouse or port changes nothing but the timing.

### "It Hangs Under the Emulator, So It Will Hang Here"

And the reverse. The code is the same, the timing is not. The rates in this knowledge base (for example 8 of 12) are emulator rates. Do not use them to judge a board.

### "I Changed Four Things and It Is Better"

Then you know nothing about any of them. Change one, count, write down.

### "Reset Quickly, the Disk May Suffer"

Two minutes for the heartbeat cost nothing. If the file system still runs, they give it the 1.5 s that it needs to write its cache; if it does not, a quick reset saves nothing either `[Inferred]`.

### What Linux Users Get Wrong

There is no Magic SysRq key, no hung-task warning, and no `journalctl -b -1`. The debug buffer lives in RAM and was not checked to survive a reset. What the second computer did not record is lost.

---

## Unknown or Not Tested

- How often K1 and K2 strike on a real board.
- FE Update 3 on a real board: kernel, USB stack and DMA.
- The heartbeat during a real deadlock, and on real hardware.
- Whether defective memory modules cause a typical picture on this board.

---

## References

- x5000-emu, `docs/real-board-checklist.md` §1 (console), `docs/x5000-peripherals.md` §3 (UARTs), `docs/os4-pager-deadlock.md`, `docs/os4-defects.md` §2
- Boot logs of the kernels 53.89, 54.30 and 54.57 in the emulated X5000 `[Live]`
- FE Update 3 archive: `install.py`, ChangeLog, `usbsys.device` 53.31, kernel 54.57 `[RE]`
- Serial port: [Hyperion forum, "Serial Port"](https://forum.hyperion-entertainment.com/viewtopic.php?p=43956), posts of 2018
- Null-modem cable: [Hyperion forum, U-Boot variables](https://forum.hyperion-entertainment.com/viewtopic.php?p=54707), December 2021
- Unstable X5000: [Hyperion forum](https://forum.hyperion-entertainment.com/viewtopic.php?p=46857), 2018 to 2019
- White screen: [Hyperion forum, "New X5000 boots to white screen"](https://forum.hyperion-entertainment.com/viewtopic.php?t=4542), October 2020 to November 2022
- U-Boot update: [AmigaOne X5000 Update U-Boot, wiki.amiga.org](https://wiki.amiga.org/index.php/AmigaOne_X5000_Update_Uboot)
- Update 3: [Hyperion Entertainment, 18 October 2025](https://hyperion-entertainment.com/index.php/news/36-amigaos-4x/325-update-3-for-amigaos-41-final-edition-available)
- U-Boot logs: public posts of X5000 owners, collected in x5000-emu, `testdata/evidence/real-uboot-logs`

## See Also

- [Known Defects](known_defects.md)
- [Regressions](../16_updates/regressions.md): what each update broke or repaired
- [Kernel Debug Output](kernel_debug_output.md)
- [Reading Crash Logs](crash_logs.md)
- [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md)
- [AmigaOne X5000](../01_hardware/amigaone_x5000.md)
