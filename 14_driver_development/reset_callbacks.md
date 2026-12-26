[← Home](../README.md) · [Driver Development](README.md)

# Reset and Reboot — Stopping a Card With AddResetCallback, What Runs at Which Kind of Restart

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 Final Edition, exec V50 and later. From the SDK 54.25 and from other articles of this base; no callback was installed and no restart was watched for this article

## Overview

A reset callback is a function of a driver that exec calls just before the machine restarts. It exists for one purpose: to make hardware quiet that would otherwise keep working through the restart.

The hardware in question is a card with DMA (direct memory access), which reads and writes main memory by itself. A network card that is receiving, or a sound card that is recording, has the address of a buffer in its registers. A warm restart does not switch the card off and does not reset it. So the card goes on writing to that address **while the new system loads into the same memory**. The result is a system that starts with a damaged kernel or a damaged disk cache, once in a while, and nobody suspects the sound card.

On Linux the driver's `shutdown()` function is called for this. On AmigaOS 4 the driver registers a callback with `IExec->AddResetCallback()`. The mechanism is small, and its limits matter more than its use: it runs at a restart by software and at no other end of the system. This guide shows the call, says what is known about when it runs, and what a driver has to do because the callback is not enough.

You should know how a driver reaches the registers of its card ([PCI Drivers](pci_drivers.md)), and what a `struct Interrupt` is ([Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md#basic-use)).

---

## The Shortest Example

```c fragment
/* Excerpt: q points to locked memory that holds the register pointer. */
struct Interrupt *cb = IExec->AllocSysObjectTags(ASOT_INTERRUPT,
    ASOINTR_Code, card_reset, ASOINTR_Data, q, TAG_DONE);
if (cb != NULL && IExec->AddResetCallback(cb)) {
    /* ... the driver works ... */
    IExec->RemResetCallback(cb);
}
```

The node is the one an interrupt server uses. Only the way it is called differs.

---

## The Calls

```c sdk=interfaces/exec.h
	BOOL APICALL (*AddResetCallback)(struct ExecIFace *Self, struct Interrupt * resetCallback);
	void APICALL (*RemResetCallback)(struct ExecIFace *Self, struct Interrupt * resetCallback);
```

The function that `is_Code` points to has the prototype of an interrupt server. The autodoc declares the second argument as `struct Library *`; it is the base of exec:

```c fragment
uint32 callback(struct ExceptionContext *ctx, struct ExecBase *sysBase, APTR is_Data);
```

| Question | Answer[^calls] |
|---|---|
| Since when | exec V50, that is, every AmigaOS 4 |
| Context | user mode, under `Forbid()`. Not an interrupt, although the node is a `struct Interrupt`. The autodoc does not say in which task; we conclude that it is the task that called `ColdReboot()`, so do not rely on it being your own |
| `ctx` | always 0 |
| May it wait? | No; this is our conclusion from the `Forbid()`, the autodoc does not state it. Under `Forbid()` a wait lets other tasks run in the middle of a restart. No DOS, no allocation, no `Delay()`, no `DoIO()` |
| What may it do? | write the registers that stop the card, and read one back so that the writes have arrived |
| Order among several callbacks | by `ln_Pri` of the node; the list is sorted when a callback is added |
| Return value | ignored |
| Result of `AddResetCallback()` | `FALSE` if the callback could not be added; then the driver runs without one |
| Removal | `RemResetCallback()`, before the code or the data of the callback goes away |
| Code | must be native PowerPC code |

Because the callback may run at any moment in the life of the driver, everything it touches must be valid from `AddResetCallback()` to `RemResetCallback()`: its code, the memory behind `is_Data`, and the mapping of the registers. Add it after the registers are mapped, and remove it before `FreeResourceRange()`.

---

## When It Runs

```mermaid
flowchart TB
    P["Program calls ColdReboot()<br/>or IceColdReboot()"] --> E["exec: Forbid(),<br/>walk the list by priority"]
    K["Ctrl-Amiga-Amiga,<br/>Ctrl-Alt-Alt"] --> KD["keyboard.device calls<br/>the same functions"]
    KD --> E
    E --> C["Each reset callback:<br/>stop the card"]
    C --> R["Kernel resets<br/>the machine"]
    PB["Power button"] --> PH["Kernel interrupt server<br/>switches the power line"]
    RB["Reset button, hang,<br/>power failure, crash<br/>of the driver"] --> N["No driver<br/>code runs"]
```

*The two paths at the top reach the callbacks. For the power button the picture shows the X5000; whether callbacks run there is not documented, and the path gives no sign of it.*

| Event | Are the callbacks called? | How we know |
|---|---|---|
| `IExec->ColdReboot()` from any program | yes | autodoc of `AddResetCallback()`: "Upon calling ColdReboot(), the system will walk through this list" |
| `IExec->IceColdReboot()` | yes | its autodoc: "Reset callbacks will also be called before reboot" |
| Ctrl-Amiga-Amiga, Ctrl-Alt-Alt | yes | our conclusion: the keyboard device calls these two functions ([The Path of Input](../08_gui/input_path.md)) |
| "Reboot" in the window of a crash | unknown | not documented; not tested here |
| Power button, power off by software | unknown, assume no | not documented. On the X5000 an interrupt server of the kernel switches the power line itself ([Reset, Power Off and the Disk LED](machine_x5000.md#reset-power-off-and-the-disk-led)) |
| Reset button, watchdog, a machine that hangs | no | no code of a driver runs |
| The driver's program ends or crashes | no | this is not a reset; see [Shut Down in Reverse](pci_drivers.md#step-7-shut-down-in-reverse) |

So the callback covers the restart that a user or a program asks for.[^when] Two duties follow from the rows that say "no" or "unknown":

1. **Make the card quiet when the driver starts**, before anything else: reset the chip, mask its interrupts, clear its DMA addresses. The driver cannot know how the last system ended, and after a reset button the card may still be running when the driver is loaded.
2. **Do not put work into the callback that must happen**, such as writing a cache to disk or parking a mechanism. It is a courtesy to the next system, not a shutdown notification. AmigaOS 4 has no call that tells a driver "the system goes down in an orderly way"; none is in the exec autodocs.

---

## Complete Example: A Callback for a Network Chip

The program installs a callback for a Realtek RTL8139, the chip of the [PCI guide](pci_drivers.md): it masks the interrupts of the chip and stops receiver and transmitter. It then waits for Ctrl-C and removes the callback. It compiles; it was not run.[^example]

```c
#include <dos/dos.h>
#include <exec/exec.h>
#include <exec/exectags.h>
#include <exec/interrupts.h>
#include <expansion/pci.h>
#include <proto/exec.h>
#include <proto/expansion.h>
#include <stdio.h>

#define R_CR   0x37     /* 8 bit: receive and transmit enable */
#define R_IMR  0x3C     /* 16 bit: interrupt mask */

struct Quiet            /* all the callback needs, in locked memory */
{
    volatile uint8 *reg;
};

/* Runs in user mode under Forbid(). Stores to the card, nothing else. */
static uint32 card_reset(struct ExceptionContext *ctx, struct ExecBase *sysBase, APTR data)
{
    struct Quiet *q = data;
    (void)ctx; (void)sysBase;
    *(volatile uint16 *)(q->reg + R_IMR) = 0;   /* zero needs no byte swap */
    __asm__ volatile ("eieio");
    q->reg[R_CR] = 0;                           /* receiver and transmitter off */
    __asm__ volatile ("eieio");
    (void)q->reg[R_CR];                         /* the writes have arrived */
    return 0;
}

static void run(struct PCIDevice *dev)
{
    struct PCIResourceRange *mem = dev->GetResourceRange(1);
    struct Quiet *q = IExec->AllocVecTags(sizeof(*q),
        AVT_Type, MEMF_SHARED, AVT_ClearWithValue, 0, TAG_DONE);
    struct Interrupt *cb = NULL;

    if (mem != NULL && (mem->Flags & PCI_RANGE_MEMORY) && q != NULL)
        cb = IExec->AllocSysObjectTags(ASOT_INTERRUPT,
            ASOINTR_Code, card_reset, ASOINTR_Data, q, TAG_DONE);
    if (cb != NULL)
    {
        q->reg = (volatile uint8 *)mem->BaseAddress;
        cb->is_Node.ln_Name = (STRPTR)"rtl8139 example reset";
        cb->is_Node.ln_Pri  = 0;
        if (IExec->AddResetCallback(cb))
        {
            printf("callback installed, Ctrl-C removes it\n");
            IExec->Wait(SIGBREAKF_CTRL_C);      /* the driver would work here */
            IExec->RemResetCallback(cb);
        }
        IExec->FreeSysObject(ASOT_INTERRUPT, cb);
    }
    IExec->FreeVec(q);
    if (mem != NULL)
        dev->FreeResourceRange(mem);
}

int main(void)
{
    struct Library *ExpansionBase = IExec->OpenLibrary("expansion.library", 53);
    struct PCIIFace *IPCI = NULL;

    if (ExpansionBase != NULL)
        IPCI = (struct PCIIFace *)IExec->GetInterface(ExpansionBase, "pci", 1, NULL);
    if (IPCI != NULL)
    {
        struct PCIDevice *dev = IPCI->FindDeviceTags(FDT_VendorID, 0x10EC,
            FDT_DeviceID, 0x8139, FDT_Index, 0, TAG_DONE);
        if (dev != NULL && dev->Lock(PCI_LOCK_EXCLUSIVE))
        {
            uint16 cmd = dev->ReadConfigWord(PCI_COMMAND);
            dev->WriteConfigWord(PCI_COMMAND, cmd | PCI_COMMAND_MEMORY);
            run(dev);
            dev->WriteConfigWord(PCI_COMMAND, cmd);
            dev->Unlock();
        }
        if (dev != NULL)
            IPCI->FreeDevice(dev);
        IExec->DropInterface((struct Interface *)IPCI);
    }
    if (ExpansionBase != NULL)
        IExec->CloseLibrary(ExpansionBase);
    return 0;
}
```

The structure behind `is_Data` is allocated with `MEMF_SHARED`, which is locked in memory, although the callback is no interrupt: a page fault under `Forbid()` would be a wait.

In a module the two calls belong where the card is taken and released: `AddResetCallback()` after the unit task has mapped the registers, `RemResetCallback()` before it gives them back. A library without a task, such as an AHI driver, adds the callback in its init function and removes it in its expunge function.

---

## Best Practices

1. Install a reset callback in every driver whose card does DMA or raises interrupts.
2. Keep the callback to register writes and one read back.
3. Give it locked memory for its data, and no pointer into memory that the driver frees while the callback is installed.
4. Remove it in every path that ends the driver, also the error paths.
5. Reset the card when the driver starts, as if no callback had ever run.
6. Check the result of `AddResetCallback()`, and go on without the callback if it fails.

---

## Pitfalls

### 1. The Callback That Outlives Its Code

```c fragment
/* Wrong: excerpt. The program ends, the node stays in the list. */
IExec->AddResetCallback(cb);
return 0;
```

```c fragment
/* Right: excerpt. */
IExec->AddResetCallback(cb);
/* ... */
IExec->RemResetCallback(cb);
IExec->FreeSysObject(ASOT_INTERRUPT, cb);
```

Nothing happens until the next restart. Then exec jumps to an address in freed memory, in the middle of `ColdReboot()`, and the restart hangs or crashes instead of happening.

### 2. The Thorough Callback

```c fragment
/* Wrong: excerpt. Every one of these can wait. */
static uint32 card_reset(struct ExceptionContext *ctx, struct ExecBase *sysBase, APTR data)
{
    IDOS->Delay(5);                     /* waits */
    IExec->ObtainSemaphore(&unit->lock);/* waits if somebody holds it */
    IExec->DoIO(request);               /* waits */
    return 0;
}
```

The callback runs under `Forbid()`, which a wait breaks: other tasks run, among them the one that holds the semaphore, while exec is halfway through a restart. If the chip needs time to stop, write the stop bit and return. The restart itself takes longer than the chip.

### 3. The Callback as the Only Protection

A driver that relies on the callback to stop DMA leaves the card running after a reset button, a hang, and, as far as anything is documented, the power button. On a machine whose power button only restarts the board logic that is memory corruption at the next start. The reset of the chip at driver start is the protection; the callback only shortens the dangerous time.

---

## Compared With Other Systems

| Task[^cmp] | AmigaOS 4 | AmigaOS 3.x | Linux |
|---|---|---|---|
| Be told about a restart | `AddResetCallback()` | `KBD_ADDRESETHANDLER` of keyboard.device, for the keyboard reset only | `shutdown()` of the driver |
| Context of the call | user mode, `Forbid()` | not stated in the autodoc | the kernel, in the context of the restart |
| May it take time? | no | yes: the handler reports with `KBD_RESETHANDLERDONE`; the keyboard resets after "several seconds" in any case | yes |
| Called at power-off | not documented | no: only for a reset from the keyboard | yes |

A 3.x driver that used the keyboard reset handler to gain time, for example to finish a disk write, cannot do that with a reset callback: nothing in its autodoc lets it delay the restart. The SDK of AmigaOS 4 still defines the three keyboard commands in `devices/keyboard.h` and describes them in `keyboard.doc` with the text of 3.x, which names two keyboard models of the 1980s. Whether `keyboard.device` 53.x calls such handlers at all is not documented; not tested here. Do not build on them.

---

## What Is Not Known

- Whether the callbacks run when the user chooses "Reboot" in the crash window, at a power-off by software, or at the power button, on any machine.
- In which task the callbacks run, and whether a callback may rely on any state of its own task.
- Whether `keyboard.device` of AmigaOS 4 still honors `KBD_ADDRESETHANDLER`.
- Whether the list is walked from the highest priority down, as exec lists are sorted, or the other way; the autodoc says only "in order of priority".
- What happens when a callback crashes.
- Which drivers of the system install one. The driver modules were not searched for the call.

---

## References

- SDK 54.25: `interfaces/exec.h`, `exec/interrupts.h`; `exec.doc`: `AddResetCallback`, `RemResetCallback`, `ColdReboot`, `IceColdReboot`
- NDK 3.2, `keyboard.doc`: `KBD_ADDRESETHANDLER`, `KBD_RESETHANDLERDONE`
- Linux, [PCI drivers](https://docs.kernel.org/PCI/pci.html): the `shutdown` member of `struct pci_driver`

## See Also

- [PCI Drivers](pci_drivers.md): reaching the registers, and the orderly end of a driver
- [Driver Models](driver_models.md): which module a driver is
- [Audio Drivers](audio_drivers.md): a card that records needs the callback most
- [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md): the node type that the callback shares with servers
- [Programming the AmigaOne X5000](machine_x5000.md#reset-power-off-and-the-disk-led): what the kernel does to reset the board and to switch it off
- [The Path of Input](../08_gui/input_path.md): where the keyboard reset is detected

[^calls]: `exec.doc/AddResetCallback`: the prototype of the function, "ctx is always 0", "always called in user mode (contrary to \"normal\" interrupt calling) and during a Forbid()", "The return value is ignored", "insertion into the list is by priority", and that the code must be native. `exec.doc/RemResetCallback`. The entry of `ColdReboot` is still the text of AmigaOS 3 and does not mention callbacks. That a wait breaks `Forbid()`: `exec.doc/Forbid`.
[^when]: `exec.doc/IceColdReboot`. The keyboard: `keyboard.device.kmod` imports `ColdReboot` and `IceColdReboot` ([Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)), and [The Path of Input](../08_gui/input_path.md) describes the test of the key combinations. The power button of the X5000: [Programming the AmigaOne X5000](machine_x5000.md#reset-power-off-and-the-disk-led), from the kernel code. None of the events was triggered with a callback installed.
[^example]: Register offsets as in [PCI Drivers](pci_drivers.md), from the QEMU model of the RTL8139. Compiled by the gate of this base; never started.
[^cmp]: 3.x: `keyboard.doc/KBD_ADDRESETHANDLER` and `KBD_RESETHANDLERDONE` of the [NDK 3.2](https://aminet.net/dev/misc/NDK3.2.lha); the SDK 54.25 carries the same entries and `devices/keyboard.h` the command numbers. Linux: [PCI drivers](https://docs.kernel.org/PCI/pci.html).
