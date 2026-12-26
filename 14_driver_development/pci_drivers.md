[← Home](../README.md) · [Driver Development](README.md)

# PCI Drivers — Finding a Card, Registers, Interrupts, DMA

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 Final Edition; examples for an X5000 with an RTL8139 network card, exec 53.89. What differs in exec 54 is marked

## Overview

PCI is the bus through which graphics, sound, network and storage cards are connected to an AmigaOS 4 machine; PCI Express is its faster successor, and for the calls in this guide the two look the same. This guide shows how a program finds such a card, claims it, reads and writes its registers, receives its interrupts, and lets it move data to and from memory by itself (direct memory access, DMA). These steps are the core of every driver for a card, whatever the card does.

The system has already done the first part of the work. The bus is configured, the registers are mapped into memory, and a plain C pointer reaches them from user mode. An ordinary program can therefore read the registers of a card without any driver module, and that is also the best way to begin a driver.

The errors come later: a value that arrives byte-reversed, because PCI is little-endian and the PowerPC big-endian; an interrupt line shared with a sound card; a DMA buffer whose pointer means nothing to the card; and a card that keeps writing into memory after the program has ended. The guide goes through these points one by one.

Its example is one small program for a Realtek RTL8139, a network chip. The program sends an Ethernet frame in the chip's internal loopback mode, so no network is involved. The result can then be put into the shell of the right class: a [device](exec_device_skeleton.md) or one of the other [driver models](driver_models.md). How the addresses come about is explained in [PCI Express on the X5000](../01_hardware/x5000/pcie.md).

Before step 5 you should have read [Writing an Interrupt Server](../03_exec/interrupts_and_exceptions.md#writing-an-interrupt-server): it has the rules for code that runs in an interrupt, which this guide only applies. Everything here was tried on an X5000; what is known for the other machines is in [Drivers Across Machines](drivers_across_machines.md).

---

## The Shortest Example: Read One Register

```c fragment
/* IPCI is the "pci" interface of expansion.library */
struct PCIDevice *dev = IPCI->FindDeviceTags(FDT_VendorID, 0x10EC,
    FDT_DeviceID, 0x8139, FDT_Index, 0, TAG_DONE);
if (dev != NULL && dev->Lock(PCI_LOCK_EXCLUSIVE)) {
    struct PCIResourceRange *io = dev->GetResourceRange(0);      /* BAR 0 */
    if (io != NULL) {
        uint32 v = dev->InLong(io->BaseAddress + 0x40);          /* swaps the bytes */
        printf("register 0x40: 0x%08lX\n", v);
        dev->FreeResourceRange(io);
    }
    dev->Unlock();
}
if (dev != NULL)
    IPCI->FreeDevice(dev);
```

Find, lock, map, read, and give everything back in the reverse order. The steps below explain each call and add what a real driver needs.

### Program or Driver Module?

| Situation | Write |
|---|---|
| Only one application uses the card | the code in that application; no module is needed |
| You are developing or exploring a card | a program first: a restart takes a second and needs no reboot |
| Several programs share the card | an Exec device, see [Exec Device Skeleton](exec_device_skeleton.md) |
| The system should use the card for sound, network or storage | the module that its class expects, see [Driver Models](driver_models.md) |
| The card belongs to a class that the system already drives | nothing: use the API of the class |

---

## Prerequisites

- The SDK, for `expansion/pci.h` and the compiler
- The programming manual of the chip: AmigaOS has no generic code that knows a register
- A card that no other driver uses. `Lock()` protects only against drivers that lock, and not all do (see step 2)

---

## Steps

On the left, going down, is what a driver acquires. On the right, going up, is what it gives back. A dotted line joins each step to the one that undoes it.

```mermaid
flowchart TB
    R1["DropInterface, CloseLibrary"]
    R2["FreeDevice"]
    R3["Unlock"]
    R4["Restore PCI_COMMAND"]
    R5["FreeResourceRange"]
    R6["Mask, RemIntServer"]
    R7["Stop engine, read back,<br/>EndDMA"]
    R1 ~~~ R2 ~~~ R3 ~~~ R4 ~~~ R5 ~~~ R6 ~~~ R7 ~~~ RUN
    A1["OpenLibrary, GetInterface"] --> A2["FindDeviceTags"]
    A2 --> A3["Lock exclusive"]
    A3 --> A4["Save and set PCI_COMMAND"]
    A4 --> A5["GetResourceRange"]
    A5 --> A6["Reset and mask,<br/>AddIntServer, unmask"]
    A6 --> A7["StartDMA,<br/>start engine"]
    A7 --> RUN["Transfer"]
    RUN --> R7 --> R6 --> R5 --> R4 --> R3 --> R2 --> R1
    A1 -.- R1
    A2 -.- R2
    A3 -.- R3
    A4 -.- R4
    A5 -.- R5
    A6 -.- R6
    A7 -.- R7
```

*The order is that of the example below, in which each transfer has its own `StartDMA()` and `EndDMA()`. [Step 7](#step-7-shut-down-in-reverse) names the difference for an engine that runs all the time.*

### Step 1: Find the Card

`FindDeviceTags()` combines criteria: vendor and device ID, class with a mask, position, or a list of candidates. `FDT_Index` selects among several matches, starting with 0. Each success allocates a reference that `FreeDevice()` returns.[^find]

```c fragment
card.dev = IPCI->FindDeviceTags(FDT_VendorID, 0x10EC,
    FDT_DeviceID, 0x8139, FDT_Index, 0, TAG_DONE);
```

The returned pointer is an interface of its own: the methods for this one card are called on it, `card.dev->ReadConfigWord(...)`, and there is no separate handle.

To support a family of chips, use `FDT_CandidateList` with an array of vendor and device IDs. To support any card with a standard register set, such as a USB host controller, use `FDT_Class` *together with* `FDT_ClassMask`. The class is a 24-bit value 0x00BCSCIN (base class, subclass, programming interface), and the default mask 0x00FF0000 is applied to the class of the card, not to yours. A search for a full class code without a mask therefore finds nothing: `FDT_Class, 0x00060400` alone returned no device, and with the mask 0x00FFFF00 it returned both PCI bridges of the machine.

### Step 2: Claim It

`Lock(PCI_LOCK_EXCLUSIVE)` is required before a driver touches the card. The lock belongs to the task, with the rules of a signal semaphore. While one process holds the exclusive lock, `Lock(PCI_LOCK_SHARED)` in another process returns `FALSE`.[^lock]

The lock is only advisory, and the drivers of the system do not all use it. An exclusive lock on the Radeon and on the ES1370 succeeded while `ATIRadeon.chip` and `sb128.audio` were running with these cards. **A successful lock does not prove that a card is free.** Never write to a card of a class that the system drives.

**Where to lock.** A signal semaphore is released by the task that obtained it, so take and release the lock in one task:

| The code is | Lock and unlock in |
|---|---|
| a program | its own process, as in the example |
| a module with a task of its own, such as the unit task of a [device](exec_device_skeleton.md) | that task, when it starts and before it ends |
| a module without a task, for example an [AHI sub-driver](audio_drivers.md), whose functions run in the tasks of its callers | the init and the expunge function, for lack of another place |

The last row is what the audio guide prescribes, and it is the weak one: init and expunge can run in two different tasks. Whether the kernel accepts an `Unlock()` from a task that did not lock is not documented and was not tested here. If such a driver needs the lock to be released reliably, give it a small task that holds the lock for the life of the module.

### Step 3: Switch the Card On

The firmware enables decoding for most cards, but another driver may have changed the command register since. Set the bits you need and keep the old value for the end. Without `PCI_COMMAND_MASTER` the card cannot do DMA: the driver seems to work, and no descriptor is ever completed.

### Step 4: Reach the Registers

`GetResourceRange()` describes one Base Address Register (BAR). Its argument is the number of the BAR, not the number of the range: a 64-bit BAR takes two numbers.

| Range | `BaseAddress` is | Access |
|---|---|---|
| `PCI_RANGE_MEMORY` | a pointer | your own loads and stores |
| `PCI_RANGE_IO` | a port number | `dev->InLong(BaseAddress + offset)` and its relatives |

When the firmware gave a memory BAR no address, the range exists, but nothing is mapped there. Test this in the register itself before you use `BaseAddress`: `ReadConfigLong(PCI_BASE_ADDRESS_1) & PCI_BASE_ADDRESS_MEM_MASK` is 0 then.

The field `Physical` of the range is no substitute, because its meaning changed. On the X5000 with exec 53.89 it holds the bus address, and 0 means "not assigned". With 54.30 and 54.57 the kernel overwrites it with the CPU address. An unassigned BAR then gives a value other than 0 on the X5000, and the test passes by mistake.[^physical]

The I/O methods swap bytes. For memory there is no method, and the driver needs byte-reversed instructions. The example wraps them in inline functions with two additions. An `eieio` after an access keeps the order between accesses to device memory. A `sync` before a store makes sure that data written to RAM *before* it, for example a descriptor, is visible before the card is told to read it. A compiler does not know either requirement: `volatile` stops it from removing or reordering the accesses, and it does nothing about the CPU.

A register of one byte needs no swap, but it needs the same barriers. The example below writes its one-byte command register with a plain store, `c->reg[R_CR] = 0x0C`, and relies on the `wr32()` or `rd16()` that follows each time. Do not copy that: give a driver `rd8()` and `wr8()` built like the others.

### Step 5: Install the Interrupt Server

PCI interrupts are levels. If the card asserts its line and no server clears the reason, the CPU enters the interrupt again without end. This order protects against such a storm:

1. Reset the chip and mask all its interrupt sources.
2. Allocate a `struct Interrupt` with `ASOT_INTERRUPT`, so that it is in memory that can be used in interrupts.
3. `AddIntServer(dev->MapInterrupt(), irq)`. The first server on a line enables it in the interrupt controller; check the result.
4. Unmask the sources in the chip.

The server has three duties: decide whether its card interrupted, remove the reason, and hand over the work. What it may call (nothing that waits), that it must not use floating point, and how a task shares data with it, is in [Writing an Interrupt Server](../03_exec/interrupts_and_exceptions.md#writing-an-interrupt-server); the controller and the numbers behind `MapInterrupt()` are in [Interrupts and Timing on the X5000](x5000_interrupts_and_timing.md#rules-for-a-server).

```c fragment
static uint32 card_irq(struct ExceptionContext *ctx, struct ExecBase *sysBase, APTR data)
{
    struct Card *c = data;
    uint16 s = rd16(c->reg + R_ISR) & INT_USED;
    if (s == 0)
        return 0;                /* not ours */
    wr16(c->reg + R_ISR, s);     /* remove the reason */
    (void)rd16(c->reg + R_ISR);  /* wait until the write has arrived */
    c->status |= s;
    IExec->Signal(c->task, c->sigMask);
    return 1;
}
```

By the autodoc a non-zero result ends the chain. In fact exec 53.89, 54.30 and 54.57 ignore the value and call all servers, see [known defect K3](../13_diagnostics/known_defects.md#k3-interrupt-chains-do-not-stop). Follow the documented rule anyway. It is correct for a server that did its work, because if a second card also has a reason, the level stays active and the chain runs again. On a kernel that obeys the rule, returning non-zero without checking starves the other cards.[^server]

One interrupt on a line that two cards share, seen from our server:

```mermaid
sequenceDiagram
    participant C as Our card
    participant K as Kernel
    participant O as Server of<br/>the other card
    participant S as Our server
    participant T as Our task
    C->>K: asserts the line and holds it
    K->>O: call
    O->>O: reads its own status: nothing
    O-->>K: 0
    K->>S: call
    S->>C: read the status register: ours
    S->>C: write it: the reason is removed
    S->>C: read it again: the write has arrived
    C-->>K: releases the line
    S->>T: Signal()
    S-->>K: 1
    Note over K,S: the kernels examined call every server<br/>of the line, whatever each one returns
    K-->>T: the task runs after the interrupt
```

*If the two reads and the write in the middle are missing, the line stays asserted and the CPU enters the interrupt again at once, without end. The order of the two servers follows their priorities.*

`ln_Pri` sorts the servers on a line and `ln_Name` helps in debug output, so set both. The graphics driver uses 100, SATA and USB use 10. The example sets only the name and leaves the priority at 0, which is enough for a test program.

**Memory that the server touches** must never be paged out, because a server cannot wait for a page. The server's code qualifies: executable memory is locked by default. For its data, allocate with `AVT_Type, MEMF_SHARED`, which is locked by default too ([Memory](../03_exec/memory.md)). The example passes a `static struct Card` from the data segment of the program instead. Whether the data segment of a loaded program or module is locked is not documented; the example ran on the X5000, where nothing is paged out at all. On a Classic machine the pager works, so a driver for all machines allocates the structure.[^resident]

**Data shared with the task.** The server sets bits in `c->status`, and the task reads and clears them. The example clears the word without protection, and gets away with it only because it does so before a transfer is started, when its card has no interrupt pending. In a driver, every place where the task reads and changes such data is bracketed by `Disable()` and `Enable()`; the server itself needs nothing. AmigaOS runs all tasks and servers on one core, so there is no spinlock and none is needed. The pattern is [pitfall 2 of the interrupt article](../03_exec/interrupts_and_exceptions.md#2-the-lock-in-a-handler).

### Step 6: Prepare Memory for DMA

A card needs the bus address of a buffer. On the X5000 this equals the physical address, while your pointer is an effective address. For the other machines the equality is established only in emulators or not at all, see [the table below](#on-other-machines). `StartDMA()` locks the mapping, flushes the caches and returns how many physical pieces the buffer has. `GetDMAList()` fills in an array with address and length of each piece. `EndDMA()` ends the arrangement; from then on the CPU may read the result.

```mermaid
sequenceDiagram
    participant T as Task
    participant X as Exec
    participant C as Card
    participant I as Interrupt server
    T->>X: StartDMA(buffer, size, flags)
    X-->>T: number of segments
    T->>X: GetDMAList
    T->>C: bus address, length, start
    C->>C: reads or writes RAM
    C->>I: interrupt
    I->>T: Signal
    T->>C: stop the engine
    T->>X: EndDMA(buffer, size, flags)
    T->>T: read the buffer
```

Four rules from the autodocs are easy to miss:[^dma]

- The size passed to `EndDMA()` and `GetDMAList()` must be that of `StartDMA()`, not the number of bytes that arrived.
- `DMAF_ReadFromRAM` is for the direction from memory to the card. All flags given to `StartDMA()` must also be given to `EndDMA()`.
- A successful `StartDMA()` needs its `EndDMA()` even when no transfer took place. Add `DMAF_NoModify` in that case.
- A result of 0 means failure.

**How many segments?** On a freshly booted machine even an ordinary 1 MiB allocation had only one. That is a trap: a driver that ignores the count passes every test on a machine with free memory and corrupts data on a fragmented one. A card with scatter-gather descriptors should take as many entries as `StartDMA()` returns. For a card without them, allocate the buffer with `AVT_Contiguous` and `AVT_Lock`, and check that the count is 1.

<img src="assets/dma_list_pieces.svg" width="980" alt="Four pages that follow each other in the buffer lie in three separate pieces of physical memory, so the list has three entries; with AVT_Contiguous they are one piece and one entry">

*The buffer looks the same to your program in both cases; only the list tells you what the card will see. Schematic.*

**Which buffers?** For streaming data, map the caller's buffer for each request, as the example does. A **descriptor ring** is the other case, and every real network, storage or sound chip has one: a table in memory that the card and the driver both write for as long as the driver runs. A pair of calls for each access is not practical there. The recipe, the same on every machine:

1. Allocate the ring once with `MEMF_SHARED`, `AVT_Contiguous` and `AVT_Lock`, aligned to a cache line. Make each descriptor fill whole lines, so that the card and the driver never own parts of the same line.
2. Fill the ring with its start values, then call `StartDMA()` with `DMAF_ReadFromRAM` and `GetDMAList()` **once** and write the address into the card's ring register. The flag matters: with it the kernels write the cache lines of the range back to memory, and without it they prepare for a card that overwrites the range and, on the machines with 32-byte lines, drop the lines unwritten, your start values with them ([what the two calls do](../17_powerpc/caches_and_dma.md#what-startdma-and-enddma-do)). Keep the arrangement until the driver stops; then stop the engine and call `EndDMA()`. Holding it for hours is within the contract: the autodoc promises that the mapping does not change before `EndDMA()` and names no time limit.
3. In between, the caches are your job, because `StartDMA()` flushed them only once. Call `CacheClearE(..., CACRF_ClearD)` on a descriptor after you have written it and before you read one that the card may have written.

```c fragment
/* Excerpt: ring, entry, d, OWN and the register names stand for your chip. */
/* Once, when the unit goes online, after the ring has its start values.
   The result must be 1 segment; entry has room for one. */
n = IExec->StartDMA(ring, RINGBYTES, DMAF_ReadFromRAM);
if (n == 1) {
    IExec->GetDMAList(ring, RINGBYTES, DMAF_ReadFromRAM, &entry);
    wr32(c->reg + R_RINGBASE, (uint32)entry.PhysicalAddress);
} else if (n != 0) {                 /* in pieces: give it back, do not start */
    IExec->EndDMA(ring, RINGBYTES, DMAF_ReadFromRAM | DMAF_NoModify);
}

/* Hand descriptor d to the card: write it, flush it, then tell the card. */
d->addr = swap32(bufferBus);
d->ctrl = swap32(length | OWN);
IExec->CacheClearE(d, sizeof(*d), CACRF_ClearD);
wr32(c->reg + R_POLL, 1);

/* In the task, after the interrupt: drop the old copy, then look. */
IExec->CacheClearE(d, sizeof(*d), CACRF_ClearD);
done = (swap32(d->ctrl) & OWN) == 0;

/* When the unit goes offline: stop the engine first. */
IExec->EndDMA(ring, RINGBYTES, DMAF_ReadFromRAM);
```

`CACRF_ClearD` writes a modified line back before it drops it. So never write to a descriptor that the card owns: the flush before your next read would put your stale line over the card's result. The reasons, and the two alternatives (memory without cache, trust in coherent hardware), are in [Descriptors in Memory](../17_powerpc/caches_and_dma.md#descriptors-in-memory).

This recipe follows the autodocs and the cache code of the kernels. No driver with a ring was run for this guide, and an emulator could not have shown an error in step 3, because its memory is always coherent. Whether the X5000 keeps caches coherent with PCIe DMA by itself is not documented; the recipe does not depend on the answer.[^ring]

### Step 7: Shut Down in Reverse

A card that is still a running bus master writes into memory that by then belongs to somebody else. AmigaOS does not reset cards at the end of a program, so you have to.

Stop the card first, then take away what it uses: mask the interrupts in the chip, stop its DMA engine, read a register to push the writes out, `RemIntServer()`, `EndDMA()`, free the memory. This order is for a driver whose engine and buffers stay active until the end. If each transfer has its own `StartDMA()`, as in the example, `EndDMA()` has already been called before the interrupts are masked. In both cases the engine stops **before** `EndDMA()`.

Then give back the rest: `FreeResourceRange()`, the old value of the command register, `Unlock()`, `FreeDevice()`, `DropInterface()` and `CloseLibrary()`. After the command register has its old value, do not touch the card any more: memory decoding may be off again.

Step 7 covers the orderly end. A crash of the program skips it, and so does a reboot; for the reboot there is a hook.

---

## Stopping the Card at a Reboot

A warm restart does not switch the cards off. A bus master that was running goes on reading and writing memory while the new system loads into it. `IExec->AddResetCallback()` lets a driver stop its card first: the callback is a `struct Interrupt` whose function is called by `ColdReboot()`, in user mode and under `Forbid()`, and it must do nothing but write the registers that silence the card.[^reset]

The callback covers the restart that a user asks for, and nothing else: not the power button, not a crash, not the reset button. A driver must therefore also bring its card into a known state when it **starts**, as step 5 does with the reset of the chip. Prototype, context, the list of events and a complete program are in [Reset and Reboot](reset_callbacks.md).

---

## Complete Example: An Ethernet Frame in Loopback

```c
#include <exec/exec.h>
#include <exec/exectags.h>
#include <expansion/pci.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <proto/expansion.h>
#include <stdio.h>
#include <string.h>

/* Registers of the RTL8139, offsets into BAR 0 (I/O) or BAR 1 (memory) */
#define R_TSD0     0x10    /* 32 bit: transmit status 0, writing starts sending */
#define R_TSAD0    0x20    /* 32 bit: transmit address 0, bus address */
#define R_RBSTART  0x30    /* 32 bit: receive buffer, bus address */
#define R_CR       0x37    /*  8 bit: 0x10 reset, 0x08 receive, 0x04 transmit */
#define R_IMR      0x3C    /* 16 bit: interrupt mask */
#define R_ISR      0x3E    /* 16 bit: interrupt status, write 1 to clear */
#define R_TCR      0x40    /* 32 bit: 0x00060000 = internal loopback */
#define R_RCR      0x44    /* 32 bit: receive configuration */
#define R_TCTR     0x48    /* 32 bit: free-running timer */
#define R_TIMERINT 0x54    /* 32 bit: timer compare value, 0 = off */
#define INT_ROK    0x0001
#define INT_TOK    0x0004
#define INT_TIMER  0x4000
#define INT_USED   (INT_ROK | INT_TOK | INT_TIMER)

#define RXSIZE (8192 + 16 + 1536 + 48)   /* a multiple of the cache line, 64 */
#define TXSIZE 64

/* Little-endian access to a mapped register window */
static inline uint32 rd32(volatile uint8 *a)
{
    uint32 v;
    __asm__ volatile ("lwbrx %0,0,%1; eieio" : "=r"(v) : "r"(a) : "memory");
    return v;
}
static inline uint16 rd16(volatile uint8 *a)
{
    uint32 v;
    __asm__ volatile ("lhbrx %0,0,%1; eieio" : "=r"(v) : "r"(a) : "memory");
    return (uint16)v;
}
static inline void wr32(volatile uint8 *a, uint32 v)
{
    __asm__ volatile ("sync; stwbrx %0,0,%1; eieio" : : "r"(v), "r"(a) : "memory");
}
static inline void wr16(volatile uint8 *a, uint16 v)
{
    __asm__ volatile ("sync; sthbrx %0,0,%1; eieio" : : "r"(v), "r"(a) : "memory");
}

struct Card
{
    struct PCIDevice        *dev;
    struct PCIResourceRange *mem;
    volatile uint8          *reg;
    struct Interrupt        *irq;
    uint32                   vector;
    struct Task             *task;
    uint32                   sigMask;
    volatile uint32          status;     /* collected interrupt bits */
    volatile uint32          count;      /* interrupts that were ours */
    volatile uint32          foreign;    /* calls that were not ours */
};

/* Runs in interrupt context. Return 0 when the card did not interrupt. */
static uint32 card_irq(struct ExceptionContext *ctx, struct ExecBase *sysBase, APTR data)
{
    struct Card *c = data;
    uint16 s = rd16(c->reg + R_ISR) & INT_USED;
    (void)ctx; (void)sysBase;

    if (s == 0)
    {
        c->foreign++;
        return 0;
    }
    if (s & INT_TIMER)
        wr32(c->reg + R_TIMERINT, 0);    /* one shot */
    wr16(c->reg + R_ISR, s);             /* acknowledge */
    (void)rd16(c->reg + R_ISR);          /* push the posted write out */
    c->status |= s;
    c->count++;
    IExec->Signal(c->task, c->sigMask);
    return 1;
}

/* Wait at most 'ticks' (1/50 s) for interrupt bits. */
static BOOL wait_bits(struct Card *c, uint32 bits, int32 ticks)
{
    while ((c->status & bits) != bits && ticks-- > 0)
        IDOS->Delay(1);
    return (c->status & bits) == bits;
}

/* Prepare a buffer for DMA. Returns the bus address, or 0. The caller
   needs one contiguous segment, because the chip cannot gather. */
static uint32 dma_begin(APTR buf, uint32 size, uint32 flags)
{
    uint32 bus = 0;
    uint32 n = IExec->StartDMA(buf, size, flags);
    if (n == 0)
        return 0;
    struct DMAEntry *list = IExec->AllocSysObjectTags(ASOT_DMAENTRY,
        ASODMAE_NumEntries, n, TAG_DONE);
    if (list != NULL)
    {
        IExec->GetDMAList(buf, size, flags, list);
        printf("  DMA %5lu bytes at %p: %lu segment(s), first at 0x%08lX\n",
               size, buf, n, (uint32)list[0].PhysicalAddress);
        if (n == 1)
            bus = (uint32)list[0].PhysicalAddress;
        IExec->FreeSysObject(ASOT_DMAENTRY, list);
    }
    if (bus == 0)
        IExec->EndDMA(buf, size, flags | DMAF_NoModify);
    return bus;
}

static void loopback_test(struct Card *c)
{
    uint8 *rx = IExec->AllocVecTags(RXSIZE, AVT_Type, MEMF_SHARED,
        AVT_Contiguous, TRUE, AVT_Lock, TRUE, AVT_Alignment, 128,
        AVT_ClearWithValue, 0, TAG_DONE);
    uint8 *tx = IExec->AllocVecTags(128, AVT_Type, MEMF_SHARED,
        AVT_Contiguous, TRUE, AVT_Lock, TRUE, AVT_Alignment, 128,
        AVT_ClearWithValue, 0, TAG_DONE);

    if (rx != NULL && tx != NULL)
    {
        uint32 i, rxBus, txBus = 0;

        memset(tx, 0xFF, 6);                         /* broadcast */
        for (i = 6; i < TXSIZE; i++)
            tx[i] = (uint8)i;

        rxBus = dma_begin(rx, RXSIZE, 0);
        if (rxBus != 0)
            txBus = dma_begin(tx, TXSIZE, DMAF_ReadFromRAM);
        if (rxBus != 0 && txBus != 0)
        {
            c->status = 0;
            wr32(c->reg + R_RBSTART, rxBus);
            c->reg[R_CR] = 0x0C;                     /* receive and transmit on */
            wr32(c->reg + R_TCR, 0x00060000);        /* loopback */
            wr32(c->reg + R_RCR, 0x0000000F);        /* accept broadcast and more */
            wr32(c->reg + R_TSAD0, txBus);
            wr32(c->reg + R_TSD0, TXSIZE);           /* start */
            printf("  frame looped back: %s\n",
                   wait_bits(c, INT_ROK | INT_TOK, 50) ? "yes" : "NO");
            c->reg[R_CR] = 0x00;                     /* stop before EndDMA() */
            (void)rd16(c->reg + R_ISR);
        }
        if (txBus != 0)
            IExec->EndDMA(tx, TXSIZE, DMAF_ReadFromRAM);
        if (rxBus != 0)
        {
            IExec->EndDMA(rx, RXSIZE, 0);
            /* The chip puts a little-endian header before the frame:
               16 bits status, 16 bits length with 4 bytes of CRC. */
            printf("  header status 0x%02X%02X, length %u, data %s\n",
                   rx[1], rx[0], rx[2] | (rx[3] << 8),
                   memcmp(rx + 4, tx, TXSIZE) == 0 ? "matches" : "DIFFERS");
        }
    }
    IExec->FreeVec(tx);
    IExec->FreeVec(rx);
}

static void run_card(struct Card *c)
{
    int8 sig = IExec->AllocSignal(-1);
    if (sig == -1)
        return;
    c->task = IExec->FindTask(NULL);
    c->sigMask = 1UL << sig;
    c->irq = IExec->AllocSysObjectTags(ASOT_INTERRUPT,
        ASOINTR_Code, card_irq, ASOINTR_Data, c, TAG_DONE);
    if (c->irq != NULL)
    {
        c->irq->is_Node.ln_Name = (STRPTR)"rtl8139 example";
        c->vector = c->dev->MapInterrupt();

        /* The chip must be quiet before the server exists. */
        int32 tries = 10;
        c->reg[R_CR] = 0x10;
        while ((c->reg[R_CR] & 0x10) && --tries > 0)
            IDOS->Delay(1);                      /* a dead card reads 0xFF */
        wr16(c->reg + R_IMR, 0);
        wr16(c->reg + R_ISR, 0xFFFF);

        if (tries == 0)
            printf("  no end of reset\n");
        else if (IExec->AddIntServer(c->vector, c->irq))
        {
            wr16(c->reg + R_IMR, INT_USED);
            wr32(c->reg + R_TCTR, 0);
            wr32(c->reg + R_TIMERINT, 330000);       /* 10 ms at 33 MHz */
            IExec->Wait(c->sigMask | SIGBREAKF_CTRL_C);
            printf("  timer interrupt on virtual IRQ %lu, status 0x%04lX\n",
                   c->vector, c->status);

            loopback_test(c);

            wr16(c->reg + R_IMR, 0);
            wr32(c->reg + R_TIMERINT, 0);
            (void)rd16(c->reg + R_IMR);
            IExec->RemIntServer(c->vector, c->irq);
            printf("  %lu interrupts ours, %lu calls for other cards\n",
                   c->count, c->foreign);
        }
        IExec->FreeSysObject(ASOT_INTERRUPT, c->irq);
    }
    IExec->FreeSignal(sig);
}

int main(void)
{
    static struct Card card;
    struct Library *ExpansionBase = IExec->OpenLibrary("expansion.library", 53);
    struct PCIIFace *IPCI = (struct PCIIFace *)
        IExec->GetInterface(ExpansionBase, "pci", 1, NULL);

    if (IPCI != NULL)
    {
        card.dev = IPCI->FindDeviceTags(FDT_VendorID, 0x10EC,
            FDT_DeviceID, 0x8139, FDT_Index, 0, TAG_DONE);
        if (card.dev == NULL)
            printf("no RTL8139\n");
        else if (!card.dev->Lock(PCI_LOCK_EXCLUSIVE))
            printf("RTL8139 is in use by another driver\n");
        else
        {
            uint16 cmd = card.dev->ReadConfigWord(PCI_COMMAND);
            card.dev->WriteConfigWord(PCI_COMMAND,
                cmd | PCI_COMMAND_MEMORY | PCI_COMMAND_MASTER);
            card.mem = card.dev->GetResourceRange(1);
            uint32 bus = card.dev->ReadConfigLong(PCI_BASE_ADDRESS_1)
                       & PCI_BASE_ADDRESS_MEM_MASK;
            if (card.mem != NULL && (card.mem->Flags & PCI_RANGE_MEMORY) &&
                bus != 0)                                /* 0 = not assigned */
            {
                struct PCIResourceRange *io = card.dev->GetResourceRange(0);
                card.reg = (volatile uint8 *)card.mem->BaseAddress;
                printf("registers at %p, bus 0x%08lX\n", card.reg, bus);
                if (io != NULL)
                {
                    printf("  TCR by memory 0x%08lX, by I/O 0x%08lX\n",
                        rd32(card.reg + R_TCR),
                        card.dev->InLong(io->BaseAddress + R_TCR));
                    card.dev->FreeResourceRange(io);
                }
                run_card(&card);
            }
            if (card.mem != NULL)
                card.dev->FreeResourceRange(card.mem);
            card.dev->WriteConfigWord(PCI_COMMAND, cmd);
            card.dev->Unlock();
        }
        if (card.dev != NULL)
            IPCI->FreeDevice(card.dev);
    }
    IExec->DropInterface((struct Interface *)IPCI);
    IExec->CloseLibrary(ExpansionBase);
    return 0;
}
```

Output of two runs in the emulated X5000 looked like this:[^run]

```text
registers at 0xa0000000, bus 0xE0000000
  TCR by memory 0x74800000, by I/O 0x74800000
  timer interrupt on virtual IRQ 57, status 0x4000
  DMA  9792 bytes at 0x5877a000: 1 segment(s), first at 0x19524000
  DMA    64 bytes at 0x591b4000: 1 segment(s), first at 0x19527000
  frame looped back: yes
  header status 0x0001, length 68, data matches
  2 interrupts ours, 0 calls for other cards
```

The memory path and the I/O path read the same register. Both are byte-reversed on the way, one by `lwbrx` and one by the device object. The effective and the bus address of a buffer, on the other hand, have nothing in common.

The picture puts the numbers of this run side by side:

<img src="assets/cpu_view_card_view.svg" width="980" alt="The register window is 0xA0000000 for the program and 0xE0000000 on the bus; the receive buffer is 0x5877A000 for the program and 0x19524000 for the card, the transmit buffer 0x591B4000 and 0x19527000; the register TCR holds the bytes 00 00 80 74, which a plain load reads as 0x00008074 and a byte-reversed load as 0x74800000">

*Above: every address exists twice, and only the system knows the relation. Below: every value of more than one byte exists in two orders, and only the driver knows which one a register or a descriptor has.*[^views]

The virtual interrupt 57 was shared with the server of `sb128.audio`. (The two cards sit behind one root port, which only the emulator allows.) That card was idle, so no foreign call was counted.

Two interrupts did the whole job, one for the timer and one for the frame, because send and receive completed together. On real hardware they may come one by one. Code that waits for *one* interrupt per event would hang here.

---

## From Example to Driver

| Example | Real driver |
|---|---|
| finds card 0 | one unit per card, `FDT_Index` counts up |
| task waits with `Delay()` | unit task with a message port, see [device skeleton](exec_device_skeleton.md) |
| one request at a time | descriptor ring, interrupt acknowledges several completions |
| fixed 20 ms polling steps | the interrupt signals the unit task, a timer request guards against a dead card |
| program ends | `Expunge` refuses while units are open |
| `static struct Card` | allocated with `MEMF_SHARED`, see step 5 |
| nothing happens at a reboot | a [reset callback](reset_callbacks.md) |
| started from the Shell | loaded by its class, or with the kernel: [As a Kickstart Module](exec_device_skeleton.md#as-a-kickstart-module) |

The example as printed runs from an ordinary user-mode program. A module runs in user mode as well: "module" names the way the code is loaded, not a privilege level. Only interrupt servers and soft interrupts run in supervisor mode ([Driver Models](driver_models.md#what-all-drivers-share)).

### On Other Machines

The steps are the same on every machine with PCI, and so are the calls. What differs is what stands behind them, and how much of it anybody has checked:[^machines]

| Machine | `BaseAddress` of a memory BAR | Address from `GetDMAList()` for the card | Checked on |
|---|---|---|---|
| X5000 | differs from the BAR by a constant per controller | usable as it is: the firmware makes bus and physical addresses equal | emulator |
| Sam460ex | equal to the BAR | not established | emulator, and only cards in the PCI slot |
| Pegasos II | equal to the BAR | not established | emulator |
| X1000 | not known | not known | not at all |
| Classic with a PCI bus board | not known | not known, including whether a card reaches main memory at all | not at all |

A driver that follows the steps (pointer from `BaseAddress`, number from `MapInterrupt()`, addresses from `GetDMAList()`) contains none of these differences. The rows tell you where a test on a board must come before a promise of support. The complete comparison, with caches, interrupts and a program that prints the facts of the machine it runs on, is in [Drivers Across Machines](drivers_across_machines.md).

**Work in the server or in the task?** Keep the server to reading status, acknowledging and signaling. The caller of `Signal()` in an interrupt pays only a task switch. Use a software interrupt (`IExec->Cause()`) when the delay of the task scheduler is too long, for example for a sound buffer.

---

## Best Practices

1. Develop the hardware part as a program, and move it into a module when it works.
2. Lock the card exclusively, and do not take success as proof that nobody uses it.
3. Reset the chip and mask its interrupts before you add the interrupt server.
4. Test your own chip first in the server, clear the reason, read back, signal, return.
5. Access registers only through byte-swapping functions with the right barriers.
6. Give the card addresses from `GetDMAList()`, never your own pointers.
7. Handle more than one DMA segment, or allocate with `AVT_Contiguous` and check that the count is 1.
8. Stop the DMA engine before `EndDMA()` and before you free the buffer.
9. Restore `PCI_COMMAND`, unlock in the task that locked, and free in reverse order.
10. Install a [reset callback](reset_callbacks.md) that stops the card, and remove it before the code goes away.

---

## Troubleshooting

### All Registers Read as 0 or as All Ones

Memory decoding is off. Read `PCI_COMMAND`: we once found 0x0005 there, bus master and I/O without memory, left by another driver. Set `PCI_COMMAND_MEMORY`.

### Values Look Reversed

0x00008674 instead of 0x74860000 is a load without swap. Use `lwbrx`, or `InLong()` with the default endian mode. If everything is reversed only in I/O space, somebody called `SetEndian()` on this device object.

### Data Storage Exception at an Address From 0xE0000000 Up

The code uses a raw BAR value as a pointer or, with exec 53.89, `Physical`. The background section of `expansion.doc` recommends exactly that, and it is wrong on this machine; see [PCI Access on the X5000](x5000_pci_access.md#1-using-physical-as-a-pointer). Use `BaseAddress`.

### The Machine Hangs as Soon as Interrupts Are Enabled

The server does not remove the reason of the interrupt, or it was added after the card was unmasked and another driver's server on the same line does not know the card. Mask first. Read back after the acknowledge.

### DMA Never Completes

Check the bus master bit, then whether the descriptor holds an address from `GetDMAList()`, then the byte order of the descriptor itself. The card reads descriptors as little-endian.

### DMA Completes and the Data Is Old

The CPU read the buffer before `EndDMA()`, or `DMAF_ReadFromRAM` was given for the wrong direction. The emulator does not show this error.

### The Second Start of the Program Fails

The first run left the lock or the interrupt server behind. Follow every `return` in the program. Neither is cleaned up by the system at the end of a process.

---

## Pitfalls

### 1. The Calculated Interrupt

```c fragment
irq = 16 + dev->ReadConfigByte(PCI_INTERRUPT_LINE);     /* wrong */
irq = dev->MapInterrupt();                              /* right */
```

The first line is right on the X5000 and an accident elsewhere.

### 2. The Talking Interrupt Server

```c fragment
static uint32 card_irq(struct ExceptionContext *ctx, struct ExecBase *sys, APTR data)
{
    printf("interrupt!\n");      /* wrong: DOS waits */
    ...
```

`printf()` and every DOS call wait, and an interrupt cannot. Store the values and print them in the task; for debug output use `IExec->DebugPrintF()`.

### 3. DMA Into the Stack

```c fragment
uint8 buffer[1000];                                     /* wrong */

uint8 *buffer = IExec->AllocVecTags(1024, AVT_Type, MEMF_SHARED,
    AVT_Alignment, 64, TAG_DONE);                       /* right */
```

A local or global array shares cache lines with other variables, and its size is not a multiple of anything the card likes. Use an alignment of at least one cache line, 64 bytes on the X5000.

### 4. The Pointer Handed to the Card

```c fragment
wr32(c->reg + R_TSAD0, (uint32)tx);                     /* wrong: effective address */
wr32(c->reg + R_TSAD0, txBus);                          /* right: from GetDMAList() */
```

The two addresses have nothing in common, as the output of the example shows. The card would read or write somewhere else in memory.

### 5. The Loop With `CachePreDMA()`

A loop with `CachePreDMA()` from an AmigaOS 3.x driver should not be ported as it is; the function is obsolete since exec V50. Use `StartDMA()`.

---

## Compared With Other Systems

| Step | AmigaOS 4 | AmigaOS 3.x with Zorro boards | Linux |
|---|---|---|---|
| Find the card | `FindDeviceTags()` | `FindConfigDev()` | ID table, the kernel calls `probe()` |
| Claim it | `Lock()`, advisory | flag in `struct ConfigDev` | `pci_request_regions()` |
| Map registers | already mapped, `GetResourceRange()` | board address | `pci_iomap()` |
| Read a register | `lwbrx`, `InLong()` | plain memory access | `ioread32()`, `readl()` |
| Install an interrupt | `AddIntServer()`; every line is shared | `AddIntServer()` on `INTB_PORTS` or `INTB_EXTER` | `request_irq()`, sharing needs a flag |
| Addresses for DMA | `StartDMA()`, `GetDMAList()` | `CachePreDMA()` | `dma_map_sg()` |
| Limit of the card's addresses | nobody asks | – | DMA mask |
| Stop the card at a restart | `AddResetCallback()`, see [Reset and Reboot](reset_callbacks.md) | `KBD_ADDRESETHANDLER` of keyboard.device, for the keyboard reset only. The OS 4 SDK still documents the command; whether keyboard.device 53.x honors it is not documented: [Reset and Reboot](reset_callbacks.md#compared-with-other-systems) | `shutdown()` of the driver |
| Where it runs | user mode, in a program or in a module | any program | kernel module |

There is no DMA mask: nothing asks whether the card can address the memory, and `AllocVecTags()` has no tag for "below address X". (`AVT_PhysicalAlignment` constrains the alignment of the physical address, not its range.) `struct DMAEntry` holds each address in an `APTR` of 32 bits, so a card with 32-bit DMA can reach everything that the list can name.

A card that addresses less, for example 24 or 30 bits, gets no help. Its driver checks every address from `GetDMAList()` against the limit of the card. If a piece lies too high, it copies the data through a buffer of its own that passed the check, or fails the request. We know of no documented way to ask for low memory.

Can memory lie where the list cannot name it? An X1000 with 4 GB has half of it above 4 GiB, and AmigaOS uses 2 GB there. The X5000 kernel uses RAM beyond 2 GiB only with the boot option `moremem` ([Address Map](../01_hardware/x5000/address_map.md#physical-addresses)). What `GetDMAList()` returns for a buffer in such memory is not documented and was not tested here.[^compare]

---

## FAQ

**Does a crash of my program leave the card in a bad state?** Yes. Neither the lock nor the interrupt server nor a running DMA engine is cleaned up by the system.

**My driver works in the emulator. Is it finished?** No. The emulator's memory is always coherent, so it does not show cache errors, and it often completes work faster and in one piece.

---

## References

- SDK 54.25: `expansion/pci.h`, `interfaces/expansion.h`, `exec/memory.h` (`struct DMAEntry`), `exec/exectags.h`, `exec/interrupts.h`; `expansion.doc`, `exec.doc` (`AddResetCallback`, `RemResetCallback`, `ColdReboot`, `IceColdReboot`, `StartDMA`)
- [QEMU model of the RTL8139](https://github.com/qemu/qemu/blob/master/hw/net/rtl8139.c): register names, loopback mode and timer
- x5000-emu, `docs/os4-pcie.md` §7

## See Also

- [PCI Express on the X5000](../01_hardware/x5000/pcie.md): address spaces, interrupts, byte order
- [PCI Access on the X5000](x5000_pci_access.md): which address for which purpose, byte order in code, a program that lists the bus
- [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md): what a server may call and touch, soft interrupts
- [Interrupts and Timers of the X5000](../01_hardware/x5000/interrupts_and_timers.md): the controller, the three numbers of one interrupt
- [Interrupts and Timing on the X5000](x5000_interrupts_and_timing.md): the way to the server, time sources
- [Caches and DMA](../17_powerpc/caches_and_dma.md): what `StartDMA()` does on each machine, descriptor rings
- [Drivers Across Machines](drivers_across_machines.md): what a PCI driver must not assume, per machine
- [Reset and Reboot](reset_callbacks.md): the reset callback in full
- [A System to Test On](../12_toolchain/test_system.md#a-test-bench-for-drivers): public QEMU machines as a test bench
- [Driver models by device class](driver_models.md): which shell your driver needs
- [Exec device skeleton](exec_device_skeleton.md): units, tasks and IORequests
- [Memory](../03_exec/memory.md): `AllocVecTags()` and memory types
- [Tasks and scheduling](../03_exec/tasks_and_scheduling.md): signals and priorities

[^find]: `expansion.doc/FindDevice`; the search by class was tried on the emulated X5000.
[^lock]: `expansion.doc/Lock`, checked with two processes on the emulated X5000. The locks on the Radeon and the ES1370 were tried there too. `expansion.doc/Unlock` only warns about an `Unlock()` without a successful `Lock()` before it.
[^resident]: Locked by default: `exec.doc/AllocVecTagList`, tag `AVT_Lock`, and the table of types in [Memory](../03_exec/memory.md). That the code of a loaded file lies in executable memory is how the loader must work for the code to run; that this memory is locked for a loaded file as it is for an allocation is our conclusion. Paging per machine: [Virtual Memory and Pager](../03_exec/virtual_memory_pager.md#paging).
[^ring]: `exec.doc/StartDMA` for the promise about the mapping; `CACRF_ClearD` as `dcbf` on all machines: the table of flags in [Caches and DMA](../17_powerpc/caches_and_dma.md#cachecleare-flags-on-each-machine). The choice of `DMAF_ReadFromRAM` for a ring is our conclusion from the cache operations that the kernels perform in the two calls, as described there; the autodoc does not mention rings. The fragment was not compiled as a whole.
[^reset]: `exec.doc/AddResetCallback`. No callback was installed and no restart was watched for this guide.
[^machines]: X5000: [PCI Express on the X5000](../01_hardware/x5000/pcie.md). Sam460ex and Pegasos II: with exec 54.30 on the emulated machines every memory BAR held the address that the CPU uses. The emulated Sam460ex started from a disk at a SiI3112 card and the emulated Pegasos II had a working RTL8139, both with drivers of the system; that says little about the address rule, because we found no `StartDMA()` in the older IDE drivers ([Driver Models](driver_models.md#block-devices)) and an emulator need not model the windows of the bridge. X1000: [AmigaOne X1000](machine_x1000.md#what-is-not-known). Classic: the emulated machine has no PCI bus, [Programming a Classic Amiga](machine_classic.md#unknown-or-not-tested).
[^physical]: x5000-emu, `docs/os4-pcie.md` §6.5, for BARs without an address. The change was read in the kernels 54.30 and 54.57; with 54.30 `Physical` was equal to `BaseAddress` on the emulated X5000, Pegasos II and Sam460ex. The value for an unassigned BAR was read in the code of 54.30.
[^server]: `exec.doc/AddIntServer`; the priorities are from the server list of the emulated X5000.
[^dma]: `exec.doc` under `StartDMA`, `GetDMAList`, `EndDMA` and `CachePreDMA`. The segment count comes from the emulated X5000, where we never saw a buffer in several pieces; the picture follows the autodocs.
[^run]: Exec 53.89. That version of the program took the bus address from `Physical`; the lines that read it from the register instead were compiled, but the whole program was not run again.
[^views]: Addresses and the value of TCR from the output above. The single bytes and the result of a plain load follow from the little-endian order of the card; they were not read one by one.
[^compare]: `AVT_PhysicalAlignment`: `exec.doc/AllocVecTagList`. The memory of the X1000: [AmigaOne X1000](../01_hardware/x1000/amigaone_x1000.md#address-map). Reset handler of 3.x: `keyboard.doc/KBD_ADDRESETHANDLER` of the NDK 3.2; SDK 54.25 has the same entry in its `keyboard.doc` and the command number in `devices/keyboard.h`. AmigaOS 3.x: *Amiga ROM Kernel Reference Manual: Libraries*, [`FindConfigDev()`](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node0417.html), [`struct ConfigDev`](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node0416.html) with the flag and the board address, [interrupt servers](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node030B.html); [`CachePreDMA()`](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node01F3.html). Linux: [PCI drivers](https://docs.kernel.org/PCI/pci.html), [PCI functions](https://docs.kernel.org/driver-api/pci/pci.html), [register access](https://docs.kernel.org/driver-api/device-io.html), [DMA API](https://docs.kernel.org/core-api/dma-api-howto.html).
