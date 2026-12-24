[← Home](../README.md) · [Diagnostics](README.md)

# Kernel Debug Output — Debug Buffer, Serial Port, Debug Kernel, DebugPrintF

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 Final Edition; numbers and command results from kernel 53.89, stock and debug version, on an emulated X5000

## Overview

The kernel of AmigaOS 4, its drivers and any program can write messages to a common log, the **debug output**. It contains what the drivers complained about at boot, the crash reports since then, and every message that a program sent with `IExec->DebugPrintF()`. It is the first place to look when something fails without an error on the screen, and the only one for code that runs before a window or a Shell exists.

You do not have to switch it on. The messages go to a buffer in memory, and the command `DumpDebugBuffer` prints it in a Shell. No serial cable is needed; it is an additional way out for a machine that no longer reacts.

How much you find there depends on the kernel. For one complete boot to the desktop, the normal kernel, here called the *stock* kernel, wrote 7.7 KB. The *debug kernel*, a second file on the same disk, wrote more than 700 KB for the same boot, with the name of each resident, task and interrupt server.

This guide shows how to read the log, how to get more into it, and how to find the interesting lines among thousands of others. [Reading Crash Logs](crash_logs.md) continues with the crash reports.

## Prerequisites

- `C:DumpDebugBuffer` and `C:KDebug`, both part of the system
- For the debug kernel: write access to `SYS:Kickstart/kicklayout`, and a second boot entry in case it does not start
- For output before the desktop: a serial connection to the first serial port of the board

## Steps

### Step 1: Read the Buffer

```sh
DumpDebugBuffer                     ; print to the shell window
DumpDebugBuffer FILE RAM:debug.log  ; save to a file
DumpDebugBuffer CLEAR               ; print and empty it
```

```mermaid
flowchart LR
    P["Program: DebugPrintF()"] --> O["Debug output of the kernel"]
    D["Drivers and libraries"] --> O
    R["Crash report"] --> O
    K["Kernel trace, filtered by debuglevel"] -->|"debug kernel only"| O
    O --> B["Memory buffer, 1 MiB, ring"]
    O -->|"console = serial"| S["First serial port"]
    B --> DD["DumpDebugBuffer"]
```

The buffer is a ring of 1 MiB. When it is full, the oldest text is overwritten: after 20,000 test lines it contained the last 17,772, and the first line was cut in the middle. It is filled **also while the serial console is active**, although the wiki says that `serial` sends the output to the port *instead of* the buffer.[^buffer]

### Step 2: Switch at Run Time

`KDebug` sends a command line to the kernel:

| Command | Effect | Stock kernel | Debug kernel |
|---|---|---|---|
| `KDebug debuglevel 5` | verbosity | accepted; the kernel has nothing to print | works |
| `KDebug console serial`, `console memory` | send new messages to the serial port too, or only to the buffer | works | works |
| `KDebug status` | prints the options | no output | works |
| `KDebug alignment warn`, `nowarn` | report corrected alignment faults | not tested | not tested |
| `KDebug pagestat 20` | list of pages with address, flags and age | not tested | works |
| `KDebug memorymap` | lists the used and free ranges of the address space; needs level 3 or higher | not tested | works; the lines begin with `[rmap_dump]` |

Do not wait for an answer in the Shell. It appears in the debug output:

```mermaid
sequenceDiagram
    participant S as Shell
    participant C as KDebug
    participant K as Kernel
    participant O as Debug output
    S->>C: KDebug status
    C->>K: the command line, as a message
    Note over C,K: first call: the debug port does not exist yet,<br/>a resident of the kernel starts
    K->>O: lines that begin with [cmd_status]
    C-->>S: return code 0, whatever happened
    S->>O: DumpDebugBuffer, or read the serial port
    O-->>S: the answer
```

```text
[cmd_status] Kernel options:
[cmd_status] DebugLevel=7
[cmd_status] WarnAboutAlignment=0
[cmd_status] CopyMem64=0
[cmd_status] MemoryMunge=0
```

Nor does the return code help. `KDebug` returns 0 in every case, also for a command that does not exist; the debug kernel then logs `[kdebug_handlemsg] Unknown kernel debug command`. Its first call prints "Kernel debug port not found, initializing..." and starts a resident of the kernel. That is normal.[^kdebug]

### Step 3: Choose a Level

The debug level says how much the debug kernel tells about its own work:

| Level | Output |
|---|---|
| 0 | none |
| 5 | moderate; all warnings are at 5 or below |
| 10 | a lot |
| 15 | faults detected inside kernel functions |
| 20 | entry and exit of functions |

In practice, level 5 is right for a driver that does not come up, and at level 7 the debug kernel names each resident, library, task and interrupt server.

<img src="assets/debug_level_and_volume.svg" width="980" alt="Scale of the debug level from 0 to 20 with the output named for 0, 5, 7, 10, 15 and 20; above it the messages that no level filters; below, to scale, the 1 MiB ring buffer, more than 700 KB for one boot of the debug kernel at level 7, and 7.7 KB for the stock kernel">

*The level is a filter for one author only, the debug kernel. The lower part shows the price: one boot at level 7 fills more than two thirds of the buffer, and the stock kernel less than a hundredth.*

The level filters only the kernel's own trace. **`DebugPrintF()` is not filtered**: a message printed at level 0 appears like all others, on both kernels. If your program should be silent, it must decide that itself, for instance with `IDebug->GetDebugLevel()`.[^level]

### Step 4: Use the Debug Kernel

`Kickstart/kernel.debug` lies next to `Kickstart/kernel`, and the kicklayout already names it in a comment:

```text
;MODULE Kickstart/kernel.debug
MODULE Kickstart/kernel
```

1. Copy the whole configuration, from `LABEL` to the empty line, under a second label, so that the old one stays selectable. [Kicklayout and loader](../02_boot/kicklayout_and_loader.md) explains the file.
2. In the copy, activate the first line and comment out the second.
3. Set the firmware variable `os4_commandline`, for example to `serial debuglevel=5`. See [Firmware and amigaboot](../02_boot/firmware_and_amigaboot.md).

The debug kernel is slower, not only because of the printing: it also contains assertions and checks that the stock kernel lacks. And it changes the timing, so a deadlock that never showed itself on one kernel can appear on the other.[^timing]

Without `serial` the debug output before the desktop is not lost; it is in the buffer, up to 1 MiB. You need the serial port if the system does not get as far as a Shell.

### Step 5: Read the Log

One log, several authors. The format tells who is speaking:

| Example | Author |
|---|---|
| `[_impl_AddTask] Adding Task 0x5F9E32B0, P50x0 Ethernet (0x5F57D0B4)` | debug kernel; the name in brackets is the C function |
| `[HAL_mpic_Init] Hardware reports 195 interrupt sources` | the same, hardware layer |
| `[EHCI] *usbbase=FE210100` | a driver with its own prefix |
| `[strap] Handover to dos for "ADH0"` | a resident of the boot process |
| `fdmain.c/29 Task "exec.task" [fdmain_init()] =>enter` | a USB driver: file, line, task, function |
| `0000: 00 FF FF FF FF FF FF 00 49 14 34 12 ...` | hex dump of the monitor data by the graphics driver |

The stages of a boot and the lines that mark them are listed in [Boot overview](../02_boot/boot_overview.md#how-far-did-it-get-reading-the-serial-log). When you look for a crash or a driver, search for these beginnings:

| Line begins with | Says |
|---|---|
| `[_impl_InitResident] Initializing ...`, then `... initialized` | a module starts, and has finished. If the second line is missing, this is where it hangs |
| `[_impl_AddTask] Adding Task` | address, name and entry point of a new task |
| `[_impl_AddIntServer] Adding interrupt server` | code address and virtual interrupt number |
| `[_impl_OpenLibrary] Library "..." not found` | a failed open |
| `[HAL_DfltTrapHandler] *** Warning: Fatal exception in task` | a crash; the report follows |
| `*** Error:`, `*** Warning:` after the function name | the kernel complains about an argument or a damaged list |

**Remove the noise first.** In a log of 9,688 lines from boot to an idle desktop, 7,100 were `[_impl_SetTaskPri]`, because the desktop raises and lowers task priorities all the time:

```sh
tr -d '\r' < debug.log | grep -a -v '_impl_SetTaskPri' | less
```

`-a` is needed because the log contains an escape sequence and `grep` may take it for a binary file. You can also ignore `Library "dos.library" not found` and `"petunia.library" not found`, which appear dozens of times before DOS runs.

**Lines are mixed.** Tasks interrupt each other, also in the middle of a line:

```text
[_impl_SetTaskPri] [_impl_SetTaskPri] Changing Clock priority to 1 (by Task compose.task)
[_impl_SetTaskPri] Changing Clock priority to 0 (by Task Clock)
Changing Workbench priority to -120 (by Task Background CLI)
```

The third line belongs to the first prefix of the first line. A search for the complete text of a message can miss it, so print a message of your own with one call, not in pieces.[^log]

### Step 6: Print from Your Own Code

```c fragment
IExec->DebugPrintF("[mydriver] unit %lu: status 0x%08lX\n", unit, status);
```

This works in a driver, in an interrupt, and before DOS exists, where `printf()` does not. Start each message with a prefix that can be searched, and use the `l` size prefix for 32-bit values, as in the SDK examples.

The format is not that of `printf()`. In exec 53.89 the flags `+` and `#` are not supported: `%+ld` prints `ld` and consumes no argument, so all later values shift and a following `%s` can crash. `%lld` prints a wrong value after an odd number of 32-bit arguments. See [Debugging Programs](../12_toolchain/debugging_programs.md).

Messages cost time, and how much depends on the output device. At 115,200 baud, 80 characters take 7 ms, which is why the autodoc warns about the use in interrupts. Remove the messages from released software. The buffer belongs to everybody.

A program can also be told when something new was logged: `IDebug->StartDebugOutputNotifyTags()` with `SDONA_Task` and `SDONA_SignalMask` sends a signal at each output (V53.72). The autodoc text calls the tags `RDONA_...`; the names in `exec/debug.h` are the right ones.[^print]

## Complete Example: What Did This Command Log?

The program writes a mark into the debug output, runs a command, and prints what came after the mark. It is useful with a driver test, or for a command whose errors only the kernel sees.

```c
/* Copy the newest kernel messages of a crash or test into the shell window:
   mark the log, run a command, print what was logged since the mark. */
#include <dos/dos.h>
#include <dos/dostags.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define DUMP "T:logsince.txt"

static char *read_log(uint32 *size)
{
    char *buffer = NULL;
    int64 length;
    BPTR file;

    *size = 0;
    if (IDOS->SystemTags("C:DumpDebugBuffer >NIL: FILE " DUMP, TAG_DONE) != 0)
        return NULL;
    file = IDOS->Open(DUMP, MODE_OLDFILE);
    if (file) {
        length = IDOS->GetFileSize(file);
        if (length > 0 && (buffer = malloc((size_t)length + 1)) != NULL) {
            *size = IDOS->Read(file, buffer, (uint32)length) == length ? (uint32)length : 0;
            buffer[*size] = '\0';
        }
        IDOS->Close(file);
    }
    IDOS->Delete(DUMP);
    return buffer;
}

int main(int argc, char **argv)
{
    char mark[80], command[512] = "";
    char *log, *line, *found = NULL;
    uint32 size;
    int i;

    for (i = 1; i < argc; i++) {
        strlcat(command, argv[i], sizeof command);
        strlcat(command, " ", sizeof command);
    }
    if (!command[0]) {
        printf("usage: logsince <command>\n");
        return RETURN_WARN;
    }
    snprintf(mark, sizeof mark, "[logsince] mark %p", (void *)IExec->FindTask(NULL));
    IExec->DebugPrintF("%s\n", mark);
    printf("return code %ld\n", IDOS->SystemTags(command, TAG_DONE));

    log = read_log(&size);
    if (!log) {
        printf("no debug buffer\n");
        return RETURN_ERROR;
    }
    for (line = log; (line = strstr(line, mark)) != NULL; line++)
        found = line;                    /* the last one is ours */
    printf("%lu bytes in the buffer\n%s", size, found ? found : "the mark was overwritten\n");
    free(log);
    return RETURN_OK;
}
```

With the debug kernel at level 7, `logsince C:KDebug status` printed, among the lines about the new Shell process:

```text
return code 0
112557 bytes in the buffer
[logsince] mark 0x5c4e8940
...
[cmd_status] Kernel options:
[cmd_status] DebugLevel=7
```

With the stock kernel only the mark appeared, because `status` prints nothing there.

## When to Use What

| Situation | Kernel | Level | Output |
|---|---|---|---|
| Development of a normal program | stock | – | buffer |
| A program crashes | stock; the crash report is complete | – | buffer, or the Grim Reaper window |
| A driver or resident does not start | debug | 5 to 7 | serial, or the buffer if the desktop comes up |
| Suspected use of freed memory | debug, with `munge` | 5 | buffer |
| The machine freezes | stock first, because it keeps the normal timing; then debug | –; 5 to 7 | serial: the buffer cannot be read any more. Method: [Diagnosing Hangs](diagnosing_hangs.md) |
| Measuring speed | stock | – | none |

The stock kernel is enough more often than one would think, because it too writes the complete crash report.[^stock]

## Best Practices

1. Begin with the stock kernel and the buffer; take the debug kernel only for a question that they do not answer.
2. Empty the buffer with `CLEAR` right before a test, or set a mark as the example does.
3. Start every message of your own with a prefix that can be searched, such as `[mydriver]`.
4. Print a message with one call.
5. Convert addresses to module and offset before you compare two logs.
6. Keep the log of a good boot for comparison.
7. Remove your messages, or make them depend on a setting, before you release the software.

## Troubleshooting

### Nothing Arrives on the Serial Port

Either the word `serial` is missing in `os4_commandline`, or somebody switched with `KDebug console memory`. If garbage arrives, check the speed: U-Boot sets 115,200 baud on the X5000. The autodoc of `Alert()` still speaks of 9,600 baud and a ROM debugger; that text describes the classic Amiga.

### The Log Ends in the Middle of the Boot

The last line names the module only roughly. If it is `Initializing ...`, this module has not returned. But a module may have started a task, and the task may be the one that hangs. Compare with the log of a good boot, line by line, after removing the addresses.

### Addresses Differ from the Last Log

Kickstart modules are placed one behind the other. Another kernel, or a module more or less, moves all that follow. Convert to module and offset first; see [Reading crash logs](crash_logs.md).

### `DumpDebugBuffer` Shows Only the Last Minutes

The debug kernel at level 7 fills 1 MiB quickly: a boot alone needs about 0.7 MiB. Lower the level after the part of interest, or empty the buffer with `CLEAR` right before the test.

## Pitfalls

### Leaving the Debug Kernel on a User's Machine

It works, but it is slower, and an assertion can stop a program that the stock kernel would let run on. For normal use go back to the first entry of the kicklayout.

### Debugging a Race with Messages

A message on the serial port takes milliseconds and moves everything in time. If a fault disappears as soon as you print, use `KDebug console memory`, or write the values into an array and print them afterwards.

### Printing a Message in Pieces

```c fragment
/* Wrong: another task can print between the two calls. */
IExec->DebugPrintF("[mydriver] unit %lu: ", unit);
IExec->DebugPrintF("status 0x%08lX\n", status);

/* Right: one message, one call. */
IExec->DebugPrintF("[mydriver] unit %lu: status 0x%08lX\n", unit, status);
```

### Using All Formats of printf()

```c fragment
/* Wrong: "+" is not supported, so name is printed from the wrong argument. */
IExec->DebugPrintF("[mydriver] offset %+ld in %s\n", offset, name);

/* Right. */
IExec->DebugPrintF("[mydriver] offset %ld in %s\n", offset, name);
```

[Step 6](#step-6-print-from-your-own-code) lists the differences.

## Compared with Other Systems

| AmigaOS 4[^complog] | AmigaOS 3.x | Linux | Where the comparison ends |
|---|---|---|---|
| `IExec->DebugPrintF()` | `KPrintF()` of `debug.lib`, to the serial port | `printk()` | ordinary programs may call it, too |
| debug buffer, `DumpDebugBuffer` | none before 3.2; there the ROM module SysLog collects the text in `RAM:syslog` | kernel log, `dmesg` | the text has no levels and no time stamps |
| `KDebug debuglevel` | – | `loglevel`, dynamic debug | the level is a filter at the source: what was not printed cannot be made visible later |
| `serial` on the kernel command line | – | `console=ttyS0` | the buffer is filled as well |

## References

- `Documentation/kernel/Tools/KDebug.doc` and `DumpDebugBuffer.readme` on the AmigaOS 4.1 system disk
- `exec.doc/DebugPrintF`, `exec.doc/debug/GetDebugLevel`, `exec.doc/debug/StartDebugOutputNotify`; SDK `exec/debug.h`
- x5000-emu, `docs/debugging-boot.md` §4–5 (switches, line formats), `docs/os4-pager-deadlock.md` §7
- [Debug Kernel, wiki.amigaos.net](https://wiki.amigaos.net/wiki/Debug_Kernel)

## See Also

- [Reading crash logs](crash_logs.md)
- [Known defects](known_defects.md)
- [Kernel cold start](../02_boot/kernel_coldstart.md): the kernel options in detail
- [Boot overview](../02_boot/boot_overview.md): milestones

[^buffer]: Options from the template `FILE,CLEAR/S` in `DumpDebugBuffer.readme`; the size and the parallel output were measured with kernel 53.89. The other statement: [wiki.amigaos.net](https://wiki.amigaos.net/wiki/Debug_Kernel).
[^kdebug]: Commands from `KDebug.doc`, results from trying them on both kernels 53.89.
[^level]: The scale is defined in `exec.doc/debug/GetDebugLevel`. The behavior of `DebugPrintF()` was tested on both kernels.
[^timing]: x5000-emu, `docs/os4-pager-deadlock.md` §7.
[^log]: Boot logs of the debug kernel 53.89 with `debuglevel=7`; line formats also in x5000-emu, `docs/debugging-boot.md` §5.
[^print]: `exec.doc/DebugPrintF` and `exec.doc/debug/StartDebugOutputNotify`; format errors and the notification were tested with exec 53.89. The 7 ms are calculated with 10 bits per character.
[^stock]: Seen in a run of x5000-emu, `docs/os4-defects.md` §2.5.
[^complog]: 3.x: `debug_lib.doc` and `syslog.doc` of the [NDK 3.2](https://aminet.net/dev/misc/NDK3.2.lha); SysLog runs only after the choice of "Debug" in the boot menu. Linux: [`printk-basics.rst`](https://github.com/torvalds/linux/blob/master/Documentation/core-api/printk-basics.rst), [dmesg(1)](https://man7.org/linux/man-pages/man1/dmesg.1.html), [`kernel-parameters.txt`](https://github.com/torvalds/linux/blob/master/Documentation/admin-guide/kernel-parameters.txt), [`dynamic-debug-howto.rst`](https://github.com/torvalds/linux/blob/master/Documentation/admin-guide/dynamic-debug-howto.rst), [`serial-console.rst`](https://github.com/torvalds/linux/blob/master/Documentation/admin-guide/serial-console.rst).
