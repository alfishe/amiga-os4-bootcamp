[← Home](../README.md) · [Exec](README.md)

# ExecBase and Structures — Offsets, Sizes, Live Values

<!-- type: reference -->

> **Applies to**: AmigaOS 4.1 FE; offsets from the headers of SDK 54.25, live values from exec 53.89 (debug kernel) on the emulated X5000

## Overview

ExecBase is the central data structure of the kernel: the base of exec.library, with the lists of all tasks, libraries, devices and ports. This page gives the offsets, sizes and typical values of ExecBase and of the structures that hang on it, such as `Task`, `Process`, `Library` and `ExceptionContext`, for reading memory dumps, crash logs and disassemblies. The definitions are in the SDK headers under `exec/` and in `dos/dosextens.h`; the headers give names and order only, so the offsets were computed by the compiler and checked on a running system.[^offsets] In programs use the field names or, better, the [functions](#fields-that-have-a-function); [Tasks and Scheduling](tasks_and_scheduling.md), [Libraries and Interfaces](libraries_and_interfaces.md) and [Synchronization](synchronization.md) explain what the structures are for.

---

## How the Structures Hang Together

A dump is read by following pointers from one structure to the next. This is the way from `SysBase` to the objects that the tables below describe, with the field that leads there:

```mermaid
flowchart TB
    SB["SysBase"] --> EB["ExecBase<br/>begins with a struct Library"]
    EB -->|"MainInterface +632"| IEX["IExec"]
    EB -->|"LibList +378,<br/>DeviceList +350"| LIB["struct Library<br/>or Device"]
    EB -->|"TaskReady +406,<br/>TaskWait +420"| TASK["struct Task"]
    EB -->|"PortList +392"| PORT["MsgPort<br/>public ports only"]
    EB -->|"ResModules +300"| RES["array of pointers<br/>to struct Resident"]
    LIB -->|"base + lib_PosSize"| EXT["struct ExtendedLibrary"]
    EXT -->|"Interfaces +12,<br/>MainIFace +32"| IFD["InterfaceData,<br/>then the methods from +60"]
    IFD -->|"LibBase +16"| LIB
    TASK -->|"node type 13"| PROC["struct Process:<br/>the Task, then pr_MsgPort +92"]
    TASK -->|"tc_ETask +34"| ET["private extension"]
    RES -->|"rt_Init +22"| CODE["init code"]
```

*Every list in ExecBase is a `struct List`, and its nodes are the first field of the structures it leads to, so the address of a node is the address of the object. `IExec` is an `InterfaceData` like any other, and its `LibBase` is `SysBase`.*

---

## Layout, Alignment and Sizes

All values in memory are big-endian: the most significant byte comes first, so a dump can be read from left to right.

Most exec headers contain `#pragma pack(2)`, so a 32-bit field may start at any even address. This is the 68k layout, and it is the reason that 68k programs can read the same structures. It also makes counting offsets by hand unreliable. Four structures that are new in OS 4 use the default PowerPC alignment: `ExtendedLibrary`, `InterfaceData`, `Interface` and `ExceptionContext`.

If you know the offsets of AmigaOS 3.2 by heart, you can go on using them. **Every field that exists in both systems has the same offset**, among them all of `Task`, `Process`, `MsgPort`, `SignalSemaphore`, `IOStdReq` and `Resident`.[^ndk] Only these differ:

| Structure | 3.2 | OS 4 |
|---|---|---|
| `ExecBase` | 632 bytes | 678 bytes, new fields at the end |
| `Process` | 228 bytes | 356 bytes, new fields at the end |
| `Task` +34 | `tc_TrapAlloc`, `tc_TrapAble` | `tc_ETask`, a pointer |
| `Library` +15 | padding byte | `lib_ABIVersion` |

Equal offsets do not mean equal contents. The "Live" columns below show what is in the fields today.

| Structure | Size | Alignment |
|---|---|---|
| `Node` | 14 | 2 |
| `MinNode` | 8 | 2 |
| `List` | 14 | 2 |
| `MinList` | 12 | 2 |
| `Message` | 20 | 2 |
| `MsgPort` | 34 | 2 |
| `IORequest` | 32 | 2 |
| `IOStdReq` | 48 | 2 |
| `Unit` | 38 | 2 |
| `Library`, `Device` | 34 | 2 |
| `ExtendedLibrary` | 36 | 4 |
| `InterfaceData` | 60 | 4 |
| `Interface` | 76 | 4 |
| `Resident` | 26 | 2 |
| `Task` | 92 | 2 |
| `Process` | 356 | 2 |
| `SignalSemaphore` | 46 | 2 |
| `SemaphoreMessage` | 24 | 2 |
| `Interrupt` | 22 | 2 |
| `IntVector` | 12 | 2 |
| `SoftIntList` | 16 | 2 |
| `ExceptionContext` | 968 | 8 |
| `ExecBase` (public part) | 678 | 2 |

Sizes such as 34 and 46 are not multiples of 4. If you put your own data behind such a structure, let the compiler place it, and do not assume the alignment that `lwarx` or a DMA (direct memory access) engine needs.

---

## ExecBase

The global variable `SysBase` of a program points to it. In the examined system it was at `0x022E7CB2`; the address differs between kernels, and address 4 of the 68k is not the way to get it. Three cases are easily mixed up:

| Who reads | What happens | Use it? |
|---|---|---|
| A program reads the longword at **effective** address 4 | Page 0 is not mapped. The read faults, and the fault handler of the X5000 and AmigaOne kernels recognizes a `lwz` or `lwzx` from address 4 and supplies the pointer ([Exceptions and Privilege](../17_powerpc/exceptions_and_privilege.md#instructions-that-the-kernel-emulates)). Every read costs an exception; other kernels and other instructions are not covered | no: use `SysBase` |
| A debugger reads **effective** address 4 of a stopped guest | fails: there is no mapping, and the handler does not run for the debugger | no |
| A debugger reads **physical** address 4 | On the X5000 kernels 53.89, 54.30 and 54.57 the word holds the pointer to ExecBase once the kernel has built it; before that it holds whatever was in RAM, the opcode 0x4E800020 in one boot log. Who writes it, and at which step of the cold start, was not traced. It is a property of these kernels, not of AmigaOS 4 | on the X5000 yes; check that offset 38, `ChkBase`, holds the complement of the address. For other machines see [Live Inspection](../13_diagnostics/live_inspection.md#other-machines-than-the-x5000) |

 The structure begins with a `struct Library`, so offsets 0 to 33 are in the [Library](#library-and-extendedlibrary) table.

<img src="assets/execbase_map.svg" width="900" alt="The 678 public bytes of ExecBase as a column to scale: Library header, version and checksum fields, 16 interrupt vectors, scheduler state, task defaults, eight system lists, five soft interrupt queues, alert and semaphore list, Kick and ex_ fields, and the V50 part from offset 632, followed by private kernel data">

*The interrupt vectors and the lists take most of the room; the fields that a crash analysis reads first, the scheduler state, are 24 bytes at offset 276. Everything from 632 on is new in OS 4.*

"Obsolete" marks fields that the header wraps in `FieldIsObsolete()`.[^execbase]

| Offset | Hex | Size | Field | Live value or meaning |
|---|---|---|---|---|
| 34 | 0x22 | 2 | `SoftVer` | 0x0059 = 89, the revision |
| 38 | 0x26 | 4 | `ChkBase` | complement of the base address: `0xFDD1834D` |
| 62 | 0x3E | 4 | `MaxLocMem` | 0: no chip memory |
| 82 | 0x52 | 2 | `ChkSum` | |
| 84 | 0x54 | 192 | `IntVects[16]` | 12 bytes each; only 3, 4, 5, 13, 14, 15 and private data in 6 are used, more on Classic, see [Interrupts](interrupts_and_exceptions.md#interrupt-numbers) |
| 276 | 0x114 | 4 | `ThisTask` | running task. Obsolete, use `FindTask(NULL)` |
| 280 | 0x118 | 4 | `IdleCount` | 0, did not change |
| 284 | 0x11C | 4 | `DispCount` | number of task switches; +408 and +769 in one second, in two runs with an idle desktop |
| 288 | 0x120 | 2 | `Quantum` | 4, not the real quantum |
| 290 | 0x122 | 2 | `Elapsed` | 4 |
| 292 | 0x124 | 2 | `SysFlags` | pending work, see below |
| 294 | 0x126 | 1 | `IDNestCnt` | `Disable()` depth, −1 = interrupts on. Obsolete |
| 295 | 0x127 | 1 | `TDNestCnt` | `Forbid()` depth, −1 = switching on. Obsolete |
| 296 | 0x128 | 2 | `AttnFlags` | 0xC013, see below |
| 298 | 0x12A | 2 | `AttnResched` | |
| 300 | 0x12C | 4 | `ResModules` | array of resident module pointers |
| 304 | 0x130 | 4 | `TaskTrapCode` | default handlers for new tasks |
| 308 | 0x134 | 4 | `TaskExceptCode` | |
| 312 | 0x138 | 4 | `TaskExitCode` | |
| 316 | 0x13C | 4 | `TaskSigAlloc` | `0x0000FFFF` |
| 320 | 0x140 | 2 | `TaskTrapAlloc` | |
| 322 | 0x142 | 14 | `MemList` | |
| 336 | 0x150 | 14 | `ResourceList` | |
| 350 | 0x15E | 14 | `DeviceList` | |
| 364 | 0x16C | 14 | `IntrList` | |
| 378 | 0x17A | 14 | `LibList` | |
| 392 | 0x188 | 14 | `PortList` | public ports only |
| 406 | 0x196 | 14 | `TaskReady` | sorted by priority, without the running task. Obsolete |
| 420 | 0x1A4 | 14 | `TaskWait` | Obsolete |
| 434 | 0x1B2 | 80 | `SoftInts[5]` | 16 bytes each, priorities −32 to +32 |
| 514 | 0x202 | 16 | `LastAlert[4]` | |
| 530 | 0x212 | 1 | `VBlankFrequency` | 50, also when the vertical blank servers run at another rate |
| 531 | 0x213 | 1 | `PowerSupplyFrequency` | 50 |
| 532 | 0x214 | 14 | `SemaphoreList` | public semaphores only |
| 546 | 0x222 | 4 | `KickMemPtr` | 0 |
| 550 | 0x226 | 4 | `KickTagPtr` | 0 |
| 554 | 0x22A | 4 | `KickCheckSum` | |
| 560 | 0x230 | 4 | `ex_LaunchPoint` | private |
| 564 | 0x234 | 4 | `ex_RamLibPrivate` | private |
| 568 | 0x238 | 4 | `ex_EClockFrequency` | 25,000,000, not 709,379: the time base of the X5000/20, its platform clock of 800 MHz divided by 32. Other emulated machines: 33,333,333 (Pegasos II), 1,150,000,011 (Sam460ex). Classic measures it at each boot: values from 16,993,760 to 66,314,020 in different boots of the emulator |
| 572 | 0x23C | 4 | `ex_CacheControl` | 0 |
| 576 | 0x240 | 4 | `ex_TaskID` | 0, not used as task counter |
| 580 | 0x244 | 20 | `ex_Reserved1[5]` | the first word is used: timer.device stores the address of its decrementer hook here, see [below](#private-fields-that-other-articles-use) |
| 600 | 0x258 | 4 | `ex_MMULock` | 0 |
| 616 | 0x268 | 12 | `ex_MemHandlers` | low memory handlers |
| 628 | 0x274 | 4 | `ex_MemHandler` | private |
| 632 | 0x278 | 4 | `MainInterface` | equals `IExec`; the first field of the V50 part |
| 636 | 0x27C | 4 | `Private01` | |
| 640 | 0x280 | 4 | `Private02` | 1,250,000 = quantum in ticks of the time base, 50 ms. Not 50 ms on every machine, see [Tasks and Scheduling](tasks_and_scheduling.md#the-quantum-is-50-ms) |
| 648 | 0x288 | 4 | `Private04` | page backend |
| 652 | 0x28C | 4 | `Private05` | VM area structure |
| 656 | 0x290 | 14 | `Private06` | a list |
| 670 | 0x29E | 4 | `Private07` | |
| 674 | 0x2A2 | 4 | `EmuWS` | emulator workspace of the running context; exec exchanges it around interrupts |

The kernel keeps more data behind offset 678. The header's comment on this: "there are more additions, but you don't need to know what it is".

### Private Fields That Other Articles Use

Some private fields have been identified, and other articles refer to them by offset. They have no header, may move with any kernel, and are listed here so that a reader of a dump finds them in one place. The column on the right says where each was seen:[^privfields]

| Offset | Hex | Content | Checked in | Explained in |
|---|---|---|---|---|
| 580 | 0x244 | address of the decrementer hook of timer.device; 0 before the device starts | 53.89 | [Interrupts and Timing on the X5000](../14_driver_development/x5000_interrupts_and_timing.md#decrementer-one-register-for-everybody) |
| 640 | 0x280 | quantum in ticks of the time base; the kernel loads it into the decrementer itself only while no hook is installed at offset 580 | 53.89, 54.30 | [Tasks and Scheduling](tasks_and_scheduling.md#the-quantum-is-50-ms) |
| 648 | 0x288 | pointer to the page backend; its semaphore, the backend lock, at + 14 | 53.89, 54.30 | [Kernel Locks and Deadlocks](kernel_locks_and_deadlocks.md#lookup-identifying-a-lock) |
| 652 | 0x28C | pointer to the VM area structure; the VM area lock at + 32 of it | 53.89, 54.30 | the same lookup, and [Memory System Internals](memory_system_internals.md#vm-area) |
| 696 | 0x2B8 | address for the other way of timer.device, a stub copied over the vector code; 0 on the X5000 | 53.89 | [Interrupts and Timing on the X5000](../14_driver_development/x5000_interrupts_and_timing.md#decrementer-one-register-for-everybody) |
| 724 | 0x2D4 | bit 0: multitasking has started; the page layer takes its locks only when it is set | 53.89 | – |
| 2380 | 0x94C | pool list mutex | 54.30 | [Kernel Locks and Deadlocks](kernel_locks_and_deadlocks.md#lookup-identifying-a-lock) |
| 2384 | 0x950 | memory mutex | 54.30 | the same |
| 2410 | 0x96A | page lock, a `SignalSemaphore` inside ExecBase | 53.89, 54.30 | the same |

For 54.57 none of these offsets was checked. The inner offsets of the structures behind 648 and 652 are in the two linked articles.

### SysFlags

The header calls them "misc internal system flags". These are the ones whose meaning we know from the code of exec 53.89, with values as `1 << n`:

| Bit | Value | Meaning |
|---|---|---|
| 0 | 0x0001 | a task switch is pending |
| 13 | 0x2000 | a soft interrupt is queued |
| 14 | 0x4000 | the quantum has expired |

A value of 0x0001 or 0x4001 that *stays* in a dump, together with a `TDNestCnt` of 0 or more, shows a task that sits in `Forbid()`. With an `IDNestCnt` of 0 or more it sits in `Disable()`: the switch waits for the end of both ([Tasks and Scheduling](tasks_and_scheduling.md#how-the-next-task-is-chosen)).[^sysflags]

### AttnFlags

68k programs see a 68020 with FPU, plus two bits that say "a PowerPC not in the list":[^attn]

| Bits set in 0xC013 | Name |
|---|---|
| 0, 1 | `AFB_68010`, `AFB_68020` |
| 4 | `AFB_68881` |
| 14 | `AFB_OTHER`: a PowerPC not in the list |
| 15 | `AFB_PRIVATE` |

The bits 8 to 13 name old PowerPC types and are 0 on a P5020. Native code asks `GetCPUInfoTags()`.

---

## Task and Process

`tc_SigWait` is usually the first field to look at: it says what a sleeping task waits for. If offset 0x16 of a task holds `0x00000010`, the task sleeps until it gets a lock. `tc_State` tells whether it sleeps at all.[^task]

| Offset | Hex | Size | Field | Note |
|---|---|---|---|---|
| 0 | 0x00 | 14 | `tc_Node` | type 1 = task, 13 = process; priority at +9, name at +10 |
| 14 | 0x0E | 1 | `tc_Flags` | 0x08 `TF_ETASK` set (live), 0x20 `TF_EXCEPT` = exception pending |
| 15 | 0x0F | 1 | `tc_State` | 1 added, 2 running, 3 ready, 4 waiting, 5 exception, 6 removed, 7 crashed, 8 suspended |
| 16 | 0x10 | 1 | `tc_IDNestCnt` | saved counter of a task that is not running |
| 17 | 0x11 | 1 | `tc_TDNestCnt` | same |
| 18 | 0x12 | 4 | `tc_SigAlloc` | |
| 22 | 0x16 | 4 | `tc_SigWait` | **what a sleeping task waits for**; `0x00000010` alone = a lock |
| 26 | 0x1A | 4 | `tc_SigRecvd` | |
| 30 | 0x1E | 4 | `tc_SigExcept` | |
| 34 | 0x22 | 4 | `tc_ETask` | private extension |
| 38 | 0x26 | 4 | `tc_ExceptData` | |
| 42 | 0x2A | 4 | `tc_ExceptCode` | |
| 46 | 0x2E | 4 | `tc_TrapData` | |
| 50 | 0x32 | 4 | `tc_TrapCode` | not used by `SetTaskTrap()`, which has a private table |
| 54 | 0x36 | 4 | `tc_SPReg` | saved stack pointer; stale while the task runs |
| 58 | 0x3A | 4 | `tc_SPLower` | |
| 62 | 0x3E | 4 | `tc_SPUpper` | |
| 66 | 0x42 | 4 | `tc_Switch` | 0 |
| 70 | 0x46 | 4 | `tc_Launch` | |
| 74 | 0x4A | 14 | `tc_MemEntry` | |
| 88 | 0x58 | 4 | `tc_UserData` | |
| 92 | 0x5C | 34 | `pr_MsgPort` | from here on only in a process |
| 132 | 0x84 | 4 | `pr_StackSize` | |
| 148 | 0x94 | 4 | `pr_Result2` | the value of `IoErr()` |
| 172 | 0xAC | 4 | `pr_CLI` | |

---

## Library and ExtendedLibrary

| Offset | Size | Field | exec.library live |
|---|---|---|---|
| 0 | 14 | `lib_Node` | type 9 |
| 14 | 1 | `lib_Flags` | 0x04 `LIBF_SUMUSED` |
| 15 | 1 | `lib_ABIVersion` | 1 = native |
| 16 | 2 | `lib_NegSize` | 906: size of the 68k jump table |
| 18 | 2 | `lib_PosSize` | 2456: 678 public bytes, the rest private |
| 20 | 2 | `lib_Version` | 53 |
| 22 | 2 | `lib_Revision` | 89 |
| 24 | 4 | `lib_IdString` | "exec 53.89 (28.11.2016)" |
| 28 | 4 | `lib_Sum` | |
| 32 | 2 | `lib_OpenCnt` | 0 |

A native library has a `struct ExtendedLibrary` at `base + lib_PosSize`. The place is not documented. It is right for `utility.library`, where `Parent` points back to the base:[^extlib]

| Offset | Size | Field | utility.library live |
|---|---|---|---|
| 0 | 4 | `Parent` | the library base |
| 4 | 4 | `ILibrary` | the manager interface |
| 8 | 4 | `IDevice` | 0; set for devices |
| 12 | 14 | `Interfaces` | list of `InterfaceData` |
| 28 | 4 | `ExtFlags` | 0 |
| 32 | 4 | `MainIFace` | the interface for 68k calls |

---

## InterfaceData

Every interface pointer (`IExec`, `IDOS`) points to this structure, and the methods follow.

| Offset | Hex | Size | Field | `IExec` live |
|---|---|---|---|---|
| 0 | 0x00 | 14 | `Link` | name at +10: "main"; type 0 |
| 16 | 0x10 | 4 | `LibBase` | equals `SysBase` |
| 20 | 0x14 | 4 | `RefCount` | 44 |
| 24 | 0x18 | 4 | `Version` | 1 |
| 28 | 0x1C | 4 | `Flags` | 0x08 `IFLF_CHANGED` |
| 32 | 0x20 | 4 | `CheckSum` | |
| 36 | 0x24 | 4 | `PositiveSize` | 1060 in 53.89, 1108 in 54.30, 1132 in 54.57 and in the header of SDK 54.25 |
| 40 | 0x28 | 4 | `NegativeSize` | 0 |
| 44 | 0x2C | 4 | `IExecPrivate` | 0 |
| 48 | 0x30 | 4 | `EnvironmentVector` | 0 |
| 52 | 0x34 | 8 | `Reserved3`, `Reserved4` | |
| 60 | 0x3C | 16 | `Obtain`, `Release`, `Expunge`, `Clone` | |
| 76 | 0x4C | | first own method | |

Watch `PositiveSize`. A current header offers 72 bytes, or 18 methods, that exec 53.89 does not have; 54.30 lacks the last 6. Calling one of them jumps through whatever lies behind the table. Test the version first ([Libraries and Interfaces](libraries_and_interfaces.md)).[^iface]

Some method offsets that help when reading a disassembly (`lwz r9,offset(r3)` with `r3` = `IExec`): `Signal` 292, `Wait` 296, `ObtainSemaphore` 368, `AllocVecTags` 936, `MutexObtain` 1012.

---

## Resident

The tag that announces a module. The kernel finds it by the word 0x4AFC followed by a pointer to itself.[^resident]

| Offset | Size | Field | timer.device live |
|---|---|---|---|
| 0 | 2 | `rt_MatchWord` | 0x4AFC |
| 2 | 4 | `rt_MatchTag` | its own address, `0x02049F52` |
| 6 | 4 | `rt_EndSkip` | `0x02049F6C`, 26 bytes later |
| 10 | 1 | `rt_Flags` | 0x21 = `RTF_NATIVE`, `RTF_COLDSTART` |
| 11 | 1 | `rt_Version` | 53 |
| 12 | 1 | `rt_Type` | 3 = `NT_DEVICE` |
| 13 | 1 | `rt_Pri` | 64 |
| 14 | 4 | `rt_Name` | "timer.device" |
| 18 | 4 | `rt_IdString` | "timer.device 53.2 (17.9.2014)" |
| 22 | 4 | `rt_Init` | `0x01C1F3C0`, a PowerPC function. Without `RTF_NATIVE` it would be 68k code |

---

## Nodes, Lists, Ports, Requests, Locks

| Structure | Offsets |
|---|---|
| `Node` | `ln_Succ` 0, `ln_Pred` 4, `ln_Type` 8, `ln_Pri` 9, `ln_Name` 10 |
| `List` | `lh_Head` 0, `lh_Tail` 4 (always 0), `lh_TailPred` 8, `lh_Type` 12 |
| `Message` | `mn_ReplyPort` 14, `mn_Length` 18 |
| `MsgPort` | `mp_Flags` 14, `mp_SigBit` 15, `mp_SigTask` 16, `mp_MsgList` 20 |
| `IORequest` | `io_Device` 20, `io_Unit` 24, `io_Command` 28, `io_Flags` 30, `io_Error` 31 |
| `IOStdReq`, in addition | `io_Actual` 32, `io_Length` 36, `io_Data` 40, `io_Offset` 44 |
| `SignalSemaphore` | `ss_NestCount` 14, `ss_WaitQueue` 16, `ss_MultipleLink` 28, `ss_Owner` 40, `ss_QueueCount` 44 |
| `Interrupt` | `is_Data` 14, `is_Code` 18 |

An empty list is recognized by `lh_TailPred` pointing to the list itself. A free semaphore has `ss_QueueCount` −1 and `ss_Owner` 0.

<img src="assets/list_head_and_nodes.svg" width="900" alt="A struct List with two nodes: lh_Head points to the first node, the successor of the last node points to lh_Tail inside the list header, which is 0, and lh_TailPred points to the last node. Below, an empty list whose lh_Head points to its own lh_Tail and whose lh_TailPred points to the list itself">

*Follow the green pointers when you walk a list in a dump: the walk is over at the node whose `ln_Succ` is the address of the list plus 4, because the word there is 0. That address is not a node.*[^lists]

Node types most often seen in dumps: 1 task, 2 68k interrupt server, 3 device, 4 port, 5 message pending, 6 message without reply port, 7 message replied, 8 resource, 9 library, 13 process, 15 semaphore, 20 native interrupt, 21 queued native soft interrupt, 25 interface, 28 vector port of a file system.[^nodes]

---

## ExceptionContext

The register dump that a crash leaves behind. [Interrupts and Exceptions](interrupts_and_exceptions.md#the-context) says which registers are valid in it.

| Offset | Hex | Size | Field |
|---|---|---|---|
| 0 | 0x000 | 4 | `Flags` |
| 4 | 0x004 | 4 | `Traptype`, the PowerPC vector |
| 8 | 0x008 | 4 | `msr` |
| 12 | 0x00C | 4 | `ip` |
| 16 | 0x010 | 128 | `gpr[32]` |
| 144 | 0x090 | 4 | `cr` |
| 148 | 0x094 | 4 | `xer` |
| 152 | 0x098 | 4 | `ctr` |
| 156 | 0x09C | 4 | `lr` |
| 160 | 0x0A0 | 4 | `dsisr` |
| 164 | 0x0A4 | 4 | `dar` |
| 168 | 0x0A8 | 256 | `fpr[32]` |
| 424 | 0x1A8 | 8 | `fpscr` |
| 432 | 0x1B0 | 16 | `vscr` |
| 448 | 0x1C0 | 512 | `vr` |
| 960 | 0x3C0 | 4 | `vrsave` |

---

## Fields That Have a Function

Reading a field directly ties a program to today's kernel. For most of them there is a call:

| Instead of reading | Call |
|---|---|
| `ThisTask` | `FindTask(NULL)` |
| `IDNestCnt`, `TDNestCnt` | `GetSystemInfoTags()` with `GSITAG_InterruptState`, `GSITAG_SchedulerState`, V54.27+; nothing on 53.x |
| `AttnFlags` | `GetCPUInfoTags()` |
| any field of another task | no function. `GetTaskAttrsTags()` with `GTATAG_IsValidTask` tells whether the pointer is a task; copy the fields within `Forbid()` |
| `ex_EClockFrequency` | `ITimer->ReadEClock()`, see [timer.device](../09_devices/timer_device.md) |
| `LibList`, `DeviceList`, `PortList` | `OpenLibrary()`, `FindPort()`; for a listing walk the list within `Forbid()` and copy what you need |

---

## Program: Check Your System

Before you trust these tables on another kernel version, run this program there. It compares fields with facts that are known in another way. `IExec` and `SysBase` come from the startup code.[^program]

```c
#include <stddef.h>
#include <stdio.h>

#include <exec/exec.h>
#include <exec/execbase.h>
#include <exec/interfaces.h>
#include <exec/resident.h>
#include <proto/exec.h>

#define SHOW(type, field, meaning, ok) \
    printf("%-15s %-13s +%-4lu %s\n", #type, #field, \
           (unsigned long)offsetof(struct type, field), \
           (ok) ? meaning : "DOES NOT MATCH")

int main(void)
{
    struct ExecBase *eb = (struct ExecBase *)SysBase;
    struct Task *me = IExec->FindTask(NULL);
    struct Resident *res;
    struct Library *lib;
    int local;

    printf("exec %u.%u, sizeof: ExecBase %lu, Task %lu, Library %lu, "
           "InterfaceData %lu\n",
           eb->LibNode.lib_Version, eb->LibNode.lib_Revision,
           (unsigned long)sizeof(struct ExecBase),
           (unsigned long)sizeof(struct Task),
           (unsigned long)sizeof(struct Library),
           (unsigned long)sizeof(struct InterfaceData));

    /* Each line compares a field with something known independently. */
    SHOW(ExecBase, ChkBase, "complement of the base address",
         eb->ChkBase == ~(uint32)eb);
    SHOW(ExecBase, ThisTask, "is FindTask(NULL)", eb->ThisTask == me);
    SHOW(ExecBase, LibList, "is a valid list head",
         (APTR)eb->LibList.lh_Head->ln_Pred == (APTR)&eb->LibList);
    SHOW(ExecBase, MainInterface, "is IExec",
         (APTR)eb->MainInterface == (APTR)IExec);
    SHOW(Task, tc_SPLower, "below a local variable",
         (APTR)&local > me->tc_SPLower);
    SHOW(Task, tc_SPUpper, "above a local variable",
         (APTR)&local < me->tc_SPUpper);
    SHOW(InterfaceData, LibBase, "is SysBase",
         IExec->Data.LibBase == (struct Library *)SysBase);
    SHOW(InterfaceData, PositiveSize, "covers MutexObtain()",
         IExec->Data.PositiveSize > offsetof(struct ExecIFace, MutexObtain));

    lib = IExec->OpenLibrary("utility.library", 53);
    if (lib != NULL) {
        struct ExtendedLibrary *ext =
            (struct ExtendedLibrary *)((uint8 *)lib + lib->lib_PosSize);

        if (lib->lib_ABIVersion == 1)
            SHOW(ExtendedLibrary, Parent, "is the library base",
                 ext->Parent == lib);
        IExec->CloseLibrary(lib);
    }

    res = IExec->FindResident("timer.device");
    if (res != NULL)
        SHOW(Resident, rt_MatchTag, "points to the tag itself",
             res->rt_MatchWord == RTC_MATCHWORD && res->rt_MatchTag == res);
    return 0;
}
```

```text
exec 53.89, sizeof: ExecBase 678, Task 92, Library 34, InterfaceData 60
ExecBase        ChkBase       +38   complement of the base address
ExecBase        ThisTask      +276  is FindTask(NULL)
ExecBase        LibList       +378  is a valid list head
ExecBase        MainInterface +632  is IExec
Task            tc_SPLower    +58   below a local variable
Task            tc_SPUpper    +62   above a local variable
InterfaceData   LibBase       +16   is SysBase
InterfaceData   PositiveSize  +36   covers MutexObtain()
ExtendedLibrary Parent        +0    is the library base
Resident        rt_MatchTag   +2    points to the tag itself
```

The private structures behind `tc_ETask`, the mutex object and everything behind ExecBase + 678 have no header and may change with every kernel. What is known of the saved registers of a task is in [Tasks and Scheduling](tasks_and_scheduling.md#what-a-task-switch-saves-and-restores), of the lock objects in [Synchronization](synchronization.md#layout-of-the-lock-objects).

---

## References

- SDK 54.25: `exec/execbase.h`, `exec/tasks.h`, `exec/libraries.h`, `exec/interfaces.h`, `exec/resident.h`, `exec/nodes.h`, `exec/lists.h`, `exec/ports.h`, `exec/io.h`, `exec/semaphores.h`, `exec/interrupts.h`, `dos/dosextens.h`
- NDK 3.2, C headers of the same names, for the comparison of the layout
- SDK 54.25 autodocs: `exec.doc` (`GetSystemInfo`, `GetCPUInfo`, `GetTaskAttrs`)
- x5000-emu, `docs/os4-internals.md` §3 (structures in memory dumps)

## See Also

- [Tasks and Scheduling](tasks_and_scheduling.md)
- [Libraries and Interfaces](libraries_and_interfaces.md)
- [Interrupts and Exceptions](interrupts_and_exceptions.md)
- [Module Versions](../15_references/module_versions.md)
- [Interface Catalog](../15_references/interface_catalog.md)

[^offsets]: `offsetof()` and `sizeof()` of `ppc-amigaos-gcc` 11 with the headers of SDK 54.25, printed by a program that ran on AmigaOS 4.1; selected fields were compared with known values in memory.
[^ndk]: Computed from the headers of the 3.2 NDK with the same compiler and 2-byte packing: 124 of 124 compared values are equal.
[^execbase]: Fields and offsets from `exec/execbase.h`, values from the running system. Divider of the time base: P5020 manual, section 28.3.16. `Private02` and `EmuWS` were identified in the disassembly of exec 53.89, `Private04` and `Private05` in x5000-emu, `docs/os4-internals.md` §3.2.
[^sysflags]: Disassembly of exec 53.89.
[^attn]: Names from `exec/execbase.h`, value from the emulated X5000.
[^task]: States from `exec/tasks.h`, the process fields from `dos/dosextens.h`. The private trap table was read in the disassembly of exec 53.89.
[^extlib]: Checked on the emulated X5000 for utility.library only. The example program repeats the check.
[^iface]: Sizes read from the running kernels 53.89, 54.30 and 54.57.
[^resident]: `exec/resident.h`; the values are from the running system.
[^nodes]: Numbers from `exec/nodes.h`.
[^program]: The output is from the emulated X5000 with 53.89. Offsets and sizes are the same with 54.30 and 54.57.
[^lists]: `exec/lists.h`: the macros `NewList()` and `IsListEmpty()` give the pointers of the empty list, and the list functions keep `lh_Tail` at 0.
[^privfields]: 580 and 696: disassembly of `kernel.debug` 53.89 and timer.device 53.2, as cited in the linked article. 648, 652, 724 and 2410: x5000-emu, `docs/os4-internals.md` §2.3 and §3.2 (53.89), `docs/os4-pager-deadlock.md` §10 (54.30). 2380 and 2384: disassembly of exec 54.30. The word at physical address 4 before the kernel has run: boot log of the debug kernel, see [Kernel Cold Start](../02_boot/kernel_coldstart.md); afterwards: read on the emulated X5000 with the three kernels by `tools/os4probe.py`.
