[← Home](../README.md) · [Diagnostics](README.md)

# Reverse Engineering ELF Files — Naming Calls Without Symbols

<!-- type: guide -->

> **Applies to**: AmigaOS 4 programs, libraries and Kickstart modules; examples built with GCC 11.5.0 (`-O2`, stripped), addresses from an X5000 with exec 53.89

## Overview

Reverse engineering means finding out from the machine code what a program does when the source code is not available. On AmigaOS 4 you need it when a crash report points into a library without source code, when a function behaves differently from its documentation, or when you want to know what a system module waits for. This guide shows how to read such a file with the tools of the SDK, and above all how to give the system calls in it their names back.

The names are the difficulty. Disassembled, the code is a stream of instructions in which every call looks the same: `bctrl`, "branch to the address in the count register". No name, no import table, no string that says which function is called. On Linux the dynamic linker needs the names of imported functions, so a stripped file (one without symbols) still has them. An OS 4 program has none, because it never asks the system for a function by name.

It asks for an **interface**, a table of function pointers, and calls through a fixed position in it. That is good news, because the position is public. `lwz r9,424(r3)` followed by a call *is* `IExec->OpenLibrary()` if `r3` holds IExec, on every system and in every version: the SDK header fixes the order. Once you know which interface a register holds, all calls through it have names.

We find that out first in a small program written for this purpose, then in a library, then for an address from a running system, and at last in the real thing: a Kickstart module and the kernel file.

```mermaid
flowchart TB
    F["Stripped ELF file"] --> S1["Step 1: strings, relocations,<br/>version, C runtime"]
    S1 --> Q{"Resident structure,<br/>magic word 0x4AFC?"}
    Q -->|"no: a program"| S2["Step 2: find the call with a<br/>library name and a version:<br/>OpenLibrary(), so its<br/>variable is IExec"]
    Q -->|"yes: a library, a device<br/>or a Kickstart module"| S4["Steps 4 and 6: rt_Init, interface<br/>tags, vector tables: where<br/>each method begins"]
    R["Address from a<br/>running system"] --> S5["Step 5: range, module,<br/>place in the file"]
    S2 --> S3["Step 3: ifnames.py puts<br/>candidates at every call<br/>through an interface"]
    S4 --> S3
    S5 --> S3
    S3 --> Q2{"One candidate?"}
    Q2 -->|"yes"| N["The call has its name"]
    Q2 -->|"no"| TR["Follow the register back to<br/>GetInterface(), compare<br/>the arguments"]
    TR --> N
```

*Every path ends at the same point: an offset in a known interface. The steps differ only in how you learn which interface a register holds.*

---

## When to Use It

| Situation | Better way first |
|---|---|
| A crash in your own program | `addr2line` with the unstripped file: [Reading Crash Logs](crash_logs.md) |
| "What does this function do?" | the autodoc and the SDK header, then a small test program |
| "Does this version have the function?" | [Interface Catalog](../15_references/interface_catalog.md), or a test of the version |
| A crash or a hang inside a system module | disassembly, as shown here |
| Code and documentation contradict each other | a test program, then disassembly for the reason |

---

## Prerequisites

- `ppc-amigaos-objdump` and `ppc-amigaos-readelf` from [Cross Compiling](../12_toolchain/cross_compiling.md)
- The SDK headers and Python 3
- [PowerPC ABI](../04_executables/ppc_abi.md) for registers and stack frames, [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md) for the idea of interfaces

Licenses may restrict the disassembly of programs. The rules differ between countries and are not covered here. The examples below are the author's own code.

---

## Step 1: What the File Tells

```sh
ppc-amigaos-readelf -S -r program     # sections and relocations
ppc-amigaos-objdump -s -j .rodata program   # strings and tables
ppc-amigaos-objdump -dr program       # code with relocations
```

Even a stripped OS 4 file keeps its **relocations**, because the loader needs them to move the program: [ELF Executables](../04_executables/elf_executables.md). For analysis they are worth more than symbols. A relocation proves that a number is an address, and says of what:

```text
010000ba  00000306 R_PPC_ADDR16_HA   01001000   .rodata + 0
010000ca  00000906 R_PPC_ADDR16_HA   01010010   .sbss + 8
```

Before you read any code, let the file answer these questions:

| Question | Where |
|---|---|
| Which libraries does it open? | strings that end in `.library`, `.device`, `.resource` |
| Which C runtime? | section `.__newlib_version`: newlib. String `clib4.library`: clib4. Neither: clib2 or none |
| Which version? | string `$VER:` |
| Library or program? | a `Resident` structure in `.rodata`: magic word 0x4AFC, see step 4 |
| Names left? | `readelf -s`; many system files kept some |

## Step 2: The Call Pattern

The sample program:

```c
#include <proto/dos.h>
#include <proto/exec.h>
#include <proto/utility.h>

struct Counter {
    struct UtilityIFace *utility;
    uint32 calls;
};

static int32 count(struct Counter *c, CONST_STRPTR word)
{
    c->calls++;
    return c->utility->Strnicmp(word, "amiga", 5);
}

int main(int argc, char **argv)
{
    struct Counter c = { NULL, 0 };
    struct Library *base = IExec->OpenLibrary("utility.library", 53);
    int32 hits = 0;

    if (base == NULL)
        return RETURN_FAIL;
    c.utility = (struct UtilityIFace *)IExec->GetInterface(base, "main", 1, NULL);
    if (c.utility != NULL) {
        for (int i = 1; i < argc; i++)
            if (count(&c, argv[i]) == 0)
                hits++;
        IDOS->Printf("%ld of %ld\n", hits, c.calls);
        IExec->DropInterface((struct Interface *)c.utility);
    }
    IExec->CloseLibrary(base);
    return RETURN_OK;
}
```

The start of `main()` in the stripped file, comments added:

```asm
stwu   r1,-48(r1)         # new stack frame
lis    r10,256            # 0x0100....
mflr   r0
li     r5,53              # third argument: 53
lis    r25,257            # 0x0101....
lwz    r9,24(r25)         # r9 = longword at 0x01010018, a variable
mr     r29,r4             # keep argv
addi   r4,r10,4096        # second argument: 0x01001000, a string
lwz    r10,424(r9)        # method at offset 424
mtctr  r10
mr     r31,r3             # keep argc
mr     r3,r9              # first argument: the interface itself
bctrl
mr.    r24,r3             # result, compared with 0
```

The compiler mixes the instructions of independent statements. Ignore the order and collect facts:

1. **A call through an interface** is `lwz rF,OFFSET(rI)`, `mtctr rF`, `bctrl`, and `r3` holds the same value as `rI`. A call inside the program is a plain `bl`.
2. **The offset** belongs to a method: (offset − 60) / 4 is its position in the structure, because `struct InterfaceData` has 60 bytes. (424 − 60) / 4 = 91, counted from 0.
3. **The arguments** start in `r4`. The string at 0x01001000 is `utility.library`, and `r5` is 53.

A name, a version, a result that is tested for 0: that is `OpenLibrary("utility.library", 53)`, and the variable at 0x01010018 is `IExec`. **From now on every call through this variable has a name.**[^pattern]

<img src="assets/interface_call_pattern.svg" width="940" alt="lwz r9,24(r25) reads the variable IExec, which points to the interface; lwz r10,424(r9) reads slot 91, OpenLibrary; mtctr and bctrl jump to the address found there">

*Two loads lead from the variable to the function: the first fetches the interface, the second the slot.*

Other patterns that you will meet:

| Code | Meaning |
|---|---|
| `lis rX,HI` and later `addi rX,rX,LO` | address of a constant. `LO` is signed: if it is negative, `HI` is one too high |
| `lis rX,HI` and later `lwz rY,LO(rX)` | content of a global variable |
| `lwz rX,632(rY)` with `rY` = SysBase | `IExec`: `MainInterface` in ExecBase |
| `lwz rX,16(rI)` | the library base that belongs to an interface |
| `crset 4*cr1+eq` before `bctrl` | call of an interface method with variable arguments, such as `Printf()` or a `...Tags()` function. Before the `bl` of an ordinary C function such as `printf()`, `crset` means floating-point arguments and `crclr` none |
| `li r12,N` and `b` | stub of newlib or clib4; N is the offset in the interface of the C library: [C Runtimes](../12_toolchain/c_runtimes.md) |
| offsets 60 and 64 | `Obtain()`, `Release()` |

## Step 3: Let a Script Name the Calls

The header has the whole table, so a script can do it:

```python
#!/usr/bin/env python3
"""ifnames.py INCLUDE_H [IFACE ...] < objdump.txt

Names the interface calls in the output of "ppc-amigaos-objdump -dr":
"lwz rF,OFF(rI)", "mtctr rF", "bctrl".  If a relocation says that rI was
loaded from IExec, IDOS ..., the name is certain; else all candidates among
the given interfaces are printed (at most four).
"""
import pathlib
import re
import sys

FIRST = 60                                      # sizeof(struct InterfaceData)


def load(include):
    """{'ExecIFace': {60: 'Obtain', ...}, ...} from the SDK headers."""
    tables = {}
    for path in sorted(pathlib.Path(include, 'interfaces').glob('*.h')):
        text = re.sub(r'/\*.*?\*/', '', path.read_text('latin-1'), flags=re.S)
        for m in re.finditer(r'struct\s+(\w+IFace)\s*\{(.*?)\n\};', text, re.S):
            names = []
            for member in m[2].split(';'):      # one slot per member
                s = (re.search(r'\(\*\s*(\w+)\s*\)', member)
                     or re.search(r'\bAPTR\s+(\w+)', member))
                if s:
                    names.append(s[1])
            tables[m[1]] = {FIRST + 4 * i: n for i, n in enumerate(names)}
    return tables


def main():
    tables = load(sys.argv[1])
    wanted = sys.argv[2:] or list(tables)
    loads, owner, last, target = {}, {}, None, None
    for line in sys.stdin:
        line = line.rstrip('\n')
        if m := re.search(r'\blwz\s+(r\d+),(-?\d+)\((r\d+)\)', line):
            loads[m[1]] = (int(m[2]), owner.get(m[3]))
            owner.pop(m[1], None)
            last = m[1]
        elif m := re.search(r'R_PPC_ADDR16_LO\s+I(\w+)$', line):
            owner[last] = m[1].replace('_', '') + 'IFace'
        elif m := re.search(r'\bmtctr\s+(r\d+)', line):
            target = loads.get(m[1])
        elif re.search(r'\bbctrl?\b', line) and target:
            offset, sure = target
            hits = [f'{i}->{tables[i][offset]}' for i in ([sure] if sure else wanted)
                    if offset in tables.get(i, {})]
            line += '\t; ' + (' | '.join(hits[:4]) or f'offset {offset}?')
            line += ' ...' if len(hits) > 4 else ''
            target = None
        print(line)


if __name__ == '__main__':
    main()
```

```sh
ppc-amigaos-objdump -dr sample > sample.txt
python3 ifnames.py $SDK/include/include_h ExecIFace DOSIFace UtilityIFace < sample.txt
```

The call sites of `main()` in the stripped file:

```text
 10000f8:  bctrl  ; ExecIFace->OpenLibrary | DOSIFace->CreateNewProc
 1000128:  bctrl  ; ExecIFace->GetInterface | DOSIFace->GetFileSysPort
 1000174:  bctrl  ; ExecIFace->FreeSignal | DOSIFace->SelectInput | UtilityIFace->Strnicmp
 10001b0:  bctrl  ; ExecIFace->Private1 | DOSIFace->Printf
 10001c4:  bctrl  ; ExecIFace->DropInterface | DOSIFace->GetArgStr
 10001e0:  bctrl  ; ExecIFace->CloseLibrary | DOSIFace->CreateNewProcTagList
```

With symbols in the file, all but the third line become unique, because the relocation names `IExec` or `IDOS`. In a stripped file you decide.

The reliable way is the origin of the interface. In the third call it is in `r30`, and `r30` is the result of the second call, `GetInterface()`, whose first argument is the library from the first call. So `r30` is the `main` interface of utility.library. The arguments confirm it: the call has 5 in `r6` and two pointers, while `FreeSignal()` takes one number, `SelectInput()` one file handle, and `Strnicmp()` two strings and a length. Results help too. A `mr.` with a jump to the cleanup code means "allocation or open failed".

The script follows no register copies and no jumps. Private slots have names like `Private1`. And the header must be new enough for the program; the order of old methods does not change.[^script]

## Step 4: A Library

A library has no `main()`, but it has tables that lead to every function. The path starts at the `Resident` structure. This is the `.rodata` of the demo library from [Writing a Library](../04_executables/writing_a_library.md), stripped, shortened:

```text
 1001060                                     00004afc
 1001070 0100106e 01001088 a0010900 01001000
 1001080 0100104b 01001088 8000000a 00000034
 1001090 80000003 01000274 80000009 010010b0
 10010a0 8000000c 00000001 00000000 00000000
 10010b0 010010fc 010010bc 00000000 80000009
 10010c0 01001030 80000001 010010dc 80000006
 10010d0 00000001 00000000 00000000 01000094
 10010e0 010000a8 00000000 00000000 01000120
 10010f0 01000330 0100015c ffffffff 80000009
```

Follow the pointers, in the dump or in the picture of the same bytes:

<img src="assets/library_tables_in_dump.svg" width="990" alt="Arrows on the hex dump: rt_Init leads to the library tags, CLT_Interfaces to the interface array, its second entry to the tags of main, and MIT_VectorTable to the function addresses">

*Four jumps lead from the magic word to the list of functions.*

1. **0x0100106E**: `4AFC`, and the next longword is its own address. That is `rt_MatchWord` and `rt_MatchTag`. The kernel finds modules the same way.
2. Then the end, flags 0xA0, version 1, type 9 (`NT_LIBRARY`), priority 0, name (0x01001000 = `kbdemo.library`), version string, and `rt_Init` = 0x01001088.
3. **0x01001088** is a tag list: 0x8000000A = `CLT_DataSize`, 52 bytes; 0x80000003 = `CLT_InitFunc`, **the init function is at 0x01000274**; 0x80000009 = `CLT_Interfaces`, at 0x010010B0; 0x8000000C = `CLT_NoLegacyIFace`, no jump table for 68k programs. The same number means something else in another list: 0x80000009 is `MIT_Name` in step 5.
4. **0x010010B0**: pointers to one tag list per interface, ending with 0. There are two here; the first, at 0x010010FC, is cut off in the dump.
5. **0x010010BC**: `MIT_Name` = 0x01001030 `"main"`; `MIT_VectorTable` = 0x010010DC; `MIT_Version` = 1.
6. **0x010010DC**: the functions: `Obtain` 0x01000094, `Release` 0x010000A8, two empty slots, then the library's **own methods** at 0x01000120, 0x01000330, 0x0100015C. 0xFFFFFFFF ends the table.

With a header, the methods have names now. Without one, you know at least how many there are and where they begin. The tag values `CLT_...` are in `exec/exectags.h`, `MIT_...` in `exec/interfaces.h`. Old tag lists for a 68k jump table (`CLT_Vector68K`) lead to 68k code or stubs in the same way.

Devices have the same structure with type 3. Programs with a normal C start have none of this; begin at the entry point, find the call that receives `main` as an argument.

## Step 5: From a Running System to the File

The range of an address decides which way leads to the file:

```mermaid
flowchart TB
    A["Address in a running system"] --> Q{"Which range?"}
    Q -->|"0x018... to 0x01F..."| N1{"Module and<br/>offset known?"}
    Q -->|"0x020... to 0x023..."| KD["Kickstart data: subtract the<br/>distance of the section,<br/>from readelf -S and the boot log"]
    Q -->|"0x7..."| N2{"Section and<br/>offset known?"}
    Q -->|"0x1... to 0x6..."| HP["Heap or stack: in no file;<br/>data of a program: compare<br/>one address with nm"]
    Q -->|"0x8... and higher"| HW["Card, chip register or<br/>kernel heap: in no file"]
    N1 -->|"yes"| K1["add the offset to<br/>the start of .text"]
    N1 -->|"kernel"| K2["subtract 0x007FFF80:<br/>address in the file"]
    N1 -->|"no"| W["nearest interface function:<br/>whois.py"]
    N2 -->|"yes"| D1["start of .text + offset<br/>+ correction"]
    N2 -->|"no"| D2["subtract the load distance:<br/>compare one address with nm"]
    D1 --> L["addr2line"]
    D2 --> L
```

These are the ranges of an X5000; a Classic Amiga uses others.[^ranges] The correction for code from disk is a story of its own, told with its measurements in [Crash Logs](crash_logs.md#step-4-where-module-section-offset). In short: for ip add 4, for lr and the stack trace nothing; with a 54.x kernel and "section 0" add 0x24 and 0x20.

### Disk-Based Modules

A crash report gives module, section and offset, and with the correction you are done. If you have only an address, you need the load address of the module. For your own program it is simple: compare the printed address of a function with `nm`:

```text
runtime 0x7FBDA520 - file 0x01000500 = 0x7EBDA020
```

Each section has its own difference. Code, constants and data are placed separately, so subtract the right one.

### Kickstart Modules

A Kickstart module (`dos.library.kmod`) is in most cases an ELF file of type `EXEC`, linked near 0x01000000 like a program; only `strap.kmod` and `CDFileSystem` are of type `REL`, with sections that start at 0. A report prints `native kernel module Kickstart/dos.library.kmod+0x000255c8`. The offset counts from the start of `.text`: add it to the address of that section, here 0x01000074. No correction is needed here.

The kernel file is an exception: it is linked at 0x01000080, and its code runs 0x007FFF80 higher. Module addresses change with the list of modules in the kicklayout.[^kmod]

**Which of these numbers hold for every kernel?** Only the one for the code, and only on the X5000. The kernel is the first module and its `.text` is loaded at 0x01800000, so the distance is 0x01800000 minus the link address of `.text`. That link address is 0x01000080 in the four X5000 kernel files we looked at: 53.89 and 54.30, each as stock and as debug kernel. For 54.57, and for any kernel you did not check, read it with `readelf -S`. The distances of constants and data are different in **every** file: `.rodata` is linked at 0x01069000 in the stock kernel 53.89, at 0x010A0000 in its debug kernel, at 0x0106F000 and 0x010A7000 in the two of 54.30. Take the link address from `readelf -S` and the load address from the `ROData:` and `Data:` lines of the boot log; [Relocation](../02_boot/kicklayout_and_loader.md#relocation) shows both columns for one kernel. For every module after the kernel the load address comes from the log as well, since it depends on the sizes of all modules before it; the stock kernel prints no such lines, so take them from the debug kernel of the same release with the same Kicklayout.[^distances]

### Names for Any Address

The most productive trick needs no file. The function pointers in all interfaces of the running system are exact start addresses with public names. Sort them, and look which one lies nearest below an unknown address:

```python
#!/usr/bin/env python3
"""whois.py SOCK INCLUDE_H ADDRESS ... - nearest interface function below an address."""
import bisect
import os
import struct
import sys

sys.path.insert(0, os.environ.get('OS4_TOOLS', 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ifnames
import os4probe as probe


def main():
    tables = {k.lower(): v for k, v in ifnames.load(sys.argv[2]).items()}
    known = {}
    g = probe.Guest(sys.argv[1])
    try:
        exec_base = struct.unpack('>I', g.raw(4, 4))[0]
        for base, b in g.nodes(exec_base + probe.EB['LibList'], 34):
            if b[15] != 1:                      # no interfaces: 68k ABI
                continue
            lib, pos = probe.name(g, b), struct.unpack_from('>H', b, 18)[0]
            for iface, d in g.nodes(base + pos + 12, 60):
                size = struct.unpack_from('>I', d, 36)[0]
                kind = probe.name(g, d)
                stem = lib.split('.')[0] if kind == 'main' else kind
                names = tables.get(stem + 'iface', {})
                for off in range(60, size, 4):
                    known[g.u32(iface + off)] = '%s/%s->%s' % (
                        lib, kind, names.get(off, 'offset %d' % off))
    finally:
        g.close()
    order = sorted(known)
    for a in (int(x, 16) for x in sys.argv[3:]):
        i = bisect.bisect_right(order, a) - 1
        print('%08x  %s + 0x%x' % (a, known[order[i]], a - order[i]))


if __name__ == '__main__':
    main()
```

It uses `ifnames.py` in the same directory and [os4probe.py](../tools/os4probe.py). Here it names some return addresses of sleeping tasks, found as described in [Live Inspection](live_inspection.md):

```text
$ python3 whois.py monitor.sock $SDK/include/include_h 01835bb0 01828fcc 019ca508 01988bcc
01835bb0  exec.library/main->WaitIO + 0xe4
01828fcc  exec.library/main->RemTask + 0xb88
019ca508  hunk.library/main->UnLoadHunkTags + 0x2480
01988bcc  dos.library/main->TimedDosRequesterTags + 0x34
```

**Trust small distances only.** `WaitIO + 0xe4` is inside `WaitIO()`: that task waits for an I/O request. `RemTask + 0xb88` is some internal function behind `RemTask()`. `UnLoadHunkTags + 0x2480` is probably not hunk.library at all: the address came from `input.device`, whose module lies behind it and has no public interface.

The function behind an address of this kind can also be a stub that jumps to the real one. The rule of thumb is a hint, and the disassembly is the proof.

---

## Step 6: A Kickstart Module and the Kernel

The files in `Kickstart/` are the system itself: the kernel, dos.library, Intuition, the drivers of the boot. They are read like the demo library of step 4, with three additions. Some of them still carry names. The kernel does not describe its main library by a tag list. And the debug kernel is a dictionary for the stock kernel.

The numbers in this step come from the files of the FE Update 1 system for the X5000: kernel 53.89, dos.library 53.158, intuition.library 54.26. The commands were run on the host with the cross tools; nothing here needs a running system.

```mermaid
flowchart TB
    F["File in Kickstart/"] --> N{"nm shows more than<br/>one or two names?"}
    N -->|"yes: dos, elf,<br/>ram-handler, ramlib"| NM["Use the names: nm, then<br/>objdump from the address"]
    N -->|"no"| R{"Resident with a<br/>tag list in rt_Init?"}
    R -->|"yes: most libraries<br/>and devices"| W["Walk as in step 4:<br/>CLT_Interfaces, MIT_VectorTable"]
    R -->|"no: exec in<br/>the kernel"| V["Find the vector table by<br/>its form among the relocations"]
    W --> SL["Slot number = (offset − 60) / 4:<br/>the method has its address"]
    V --> SL
    F --> D["Internal function,<br/>not in any interface"]
    D --> DS["Debug kernel: the string with its<br/>name, the relocation that uses it,<br/>the function around that place"]
    DS --> ST["Stock kernel: the same function<br/>by slot, callers and constants"]
```

### Look for Names First

Stripping is not universal in the Kickstart. Count the function symbols before you do anything else:

```sh
ppc-amigaos-nm dos.library.kmod | grep -c ' [Tt] '      # 872
ppc-amigaos-nm intuition.library.kmod | grep -c ' [Tt] ' # 1
```

In this Kickstart `dos.library.kmod` has 872 function names, `elf.library.kmod` 145, `ram-handler.kmod` 83, `ramlib.kmod` 29; `kernel` has four, and every other module one or none. Where names exist, the work is ordinary:

```text
$ ppc-amigaos-nm dos.library.kmod | grep -w 'J_Open\|J_Lock\|Begin_Process'
0100a8fc t Begin_Process
0101c06c T J_Lock
010237d8 T J_Open
$ ppc-amigaos-objdump -d --start-address=0x0100a8fc --stop-address=0x0100a910 dos.library.kmod
 100a8fc:	94 21 ff 70 	stwu    r1,-144(r1)
 100a900:	7c c8 02 a6 	mflr    r6
```

In this file the functions behind the methods of `IDOS` have the prefix `J_`, and the stubs for the 68k jump table are called `stub_…PPC`. That is where the function names in the DOS articles of this base come from. A report line `Kickstart/dos.library.kmod+0x000255c8` becomes a name the same way: add the start of `.text`, 0x01000074, and look for the nearest symbol below 0x0102563C in the sorted output of `nm`.

Whether a later release still ships the names has to be looked up for each file; we counted this one Kickstart.

### A Module Without Names

`intuition.library.kmod` has no names and is read exactly as in step 4. Its `Resident` structure stands at the start of `.rodata`, 0x010A5000, with the flags 0xA1; `rt_Init` points to this tag list:

| Tag | Value | Meaning |
|---|---|---|
| 0x8000000A `CLT_DataSize` | 0x1C0C | size of the library base |
| 0x80000009 `CLT_Interfaces` | 0x010A5070 | array of interface tag lists: continue here |
| 0x80000001 `CLT_Vector68K` | 0x010A738C | jump table for 68k programs |
| 0x80000003 `CLT_InitFunc` | 0x01000148 | the init function |

From `CLT_Interfaces` the way to `MIT_VectorTable` and to the address of each method is the one of step 4, and `ifnames.py` of step 3 gives the slot number of a method from `interfaces/intuition.h`.

### The Kernel: Many Residents, and exec Without a Tag List

The kernel file contains about twenty `Resident` structures, not one: `kernel` itself, `exec.library`, `utility.library`, `expansion.library`, several resources, and small ones such as `idle.task`, `reaper.task`, `modules` and `kdebug.resident`. A search for the word 0x4AFC followed by its own address finds them all, most in `.rodata` and two in `.data`.

For most of them `rt_Init` is a function, not a tag list. That includes `exec.library` (flags 0x22: no `RTF_AUTOINIT`), whose interface the cold start builds by hand. So the walk of step 4 does not lead to `IExec`. The vector table is found by its **form** instead. In a file that keeps its relocations, a table of functions is a run of `R_PPC_ADDR32` entries against `.text` at addresses four bytes apart, and an interface table begins with `Obtain`, `Release` and two empty slots:

```text
$ ppc-amigaos-readelf -r kernel | grep R_PPC_ADDR32
...
0106dda0  00000101 R_PPC_ADDR32      01000080   .text + 1e848
0106dda4  00000101 R_PPC_ADDR32      01000080   .text + 1e85c
0106ddb0  00000101 R_PPC_ADDR32      01000080   .text + 175ac
0106ddb4  00000101 R_PPC_ADDR32      01000080   .text + 181f4
...
```

The gap between 0x0106DDA4 and 0x0106DDB0 is the two slots without a function, `Expunge` and `Clone`. From 0x0106DDA0 the table has 250 slots and ends with 0xFFFFFFFF. That it is the table of `IExec` follows from one known slot: number 91 is `OpenLibrary()`, offset 424, as in step 2.

Now any method is three additions away. `ObtainSemaphore()` is slot 77, offset 368 in the interface:

```text
table + 77 * 4        = 0x0106DED4, which holds 0x0101D714   address in the file
0x0101D714 + 0x007FFF80 = 0x0181D694                         address in the running X5000
```

```text
$ ppc-amigaos-objdump -d -M e5500 --start-address=0x0101d714 --stop-address=0x0101d744 kernel
 101d714:	94 21 ff d0 	stwu    r1,-48(r1)
 101d718:	7c 08 02 a6 	mflr    r0
 ...
 101d734:	81 23 00 9c 	lwz     r9,156(r3)
 101d738:	83 a3 00 10 	lwz     r29,16(r3)
 101d73c:	7d 29 03 a6 	mtctr   r9
 101d740:	4e 80 04 21 	bctrl
```

`r3` is `Self`, the interface. The function loads the library base from offset 16 of it, which is ExecBase here, and calls another method of the same interface through offset 156, with the pattern of step 2. In the other direction, a return address of a sleeping task such as 0x0181D728 minus 0x007FFF80 is 0x0101D7A8, which lies in this function: the task sits in `ObtainSemaphore()`.

**Give objdump the processor.** Without an option, objdump leaves the instructions it does not expect as `.long`: 2442 words in the debug kernel 53.89, among them the Book E instructions for the TLB and the interrupt enable bit. With `-M e500mc` 56 remain, with `-M e5500` none that is code. For the kernels of the other machines choose the option of their processor.

### An Internal Function: The Debug Kernel as a Dictionary

Functions such as `PageUnmap` or `HAL_SuspendTaskWithUpdate` are in no interface. Their names in this base come from the debug kernel, which prints the name of the function in front of each message and therefore contains it as a string. The way from the string to the code uses the relocations once more:

```text
$ strings -a -t x kernel.debug | grep -w HAL_SuspendTaskWithUpdate
  a558c HAL_SuspendTaskWithUpdate
$ ppc-amigaos-readelf -r kernel.debug | grep -i '.rodata + 558c'
0101957e  00000206 R_PPC_ADDR16_HA   010a0000   .rodata + 558c
01019586  00000204 R_PPC_ADDR16_LO   010a0000   .rodata + 558c
...
```

1. The string is at offset 0xA558C of the file. `.rodata` begins at offset 0xA0000, so it is `.rodata` + 0x558C.
2. Twelve relocations use that address, in pairs: a `lis` and an `addi` that build the pointer for the call of the print function. All lie between 0x0101957E and 0x0101988A.
3. Search backward from the first one for the start of the function (next section): 0x01019370, `stwu r1,-80(r1)`. That is `HAL_SuspendTaskWithUpdate` in the debug kernel 53.89.

The same trick gives the **private slots** of an interface their names. The SDK header calls them `Private…`; the function behind the slot in the debug kernel says what it is. For slot 208 of `IExec`, offset 892, the only name string that the code of the slot refers to is `_impl_PageBackendLock`, for 207 and 209 `_impl_PageBackendFree` and `_impl_PageBackendUnlock`. Public slots confirm the method: slot 77 refers to `_impl_ObtainSemaphore`, slot 59 to `_impl_Wait`, slot 91 to `_impl_OpenLibrary`.

**From the debug kernel to the stock kernel.** The stock file has no such strings, and its code is not the same: the messages are gone, registers and frame sizes differ. Three things carry over:

- **The slot number.** A method has the same slot in both files. The table of the debug kernel 53.89 begins at 0x010A9B2C, that of the stock kernel at 0x0106DDA0; slot 77 is 0x0102C910 in one and 0x0101D714 in the other.
- **Callers and callees.** An internal function is called from methods you already have. Find the call in the method of the debug kernel, count which call of the method it is, and take the same call in the stock method.
- **Constants and offsets.** Fields of public structures keep their offsets. `HAL_SuspendTaskWithUpdate` of the debug kernel stores the state 8 into byte 15 of the task (`li r10,8` / `stb r10,15(r29)`); in the stock kernel 53.89 the same pair of instructions occurs at three places, in two functions. That narrows the search, and the callers decide. We did not carry this particular match to the end, so no stock address is given here.

A match found this way is a conclusion, not a fact of the file. Say so when you quote it, and name both versions.[^kernelre]

### Where a Function Begins and Ends

For an address inside stripped code, three marks give the function around it:

| Mark | Looks like | Caveat |
|---|---|---|
| Start | `stwu r1,-N(r1)`, usually followed within a few instructions by `mflr r0` | a leaf function that needs no stack has neither; its start is then the target of a `bl` or an entry of a vector table |
| End | `addi r1,r1,N` with the same N, `mtlr r0`, `blr` | a function can have several exits, and code of the function can follow the first `blr` |
| Tail call | `addi r1,r1,N` and then `b` to another function instead of `blr` | the jump target is another function, not a part of this one; it will be missing in a stack trace |

Search backward from the address to the nearest `stwu r1,-N(r1)` and forward to the matching `addi r1,r1,N`. Then check the result against two independent lists of starts: every target of a `bl` in the file, and every entry of a vector table. In the kernel the second list is the longer one, because the kernel calls most of its own functions through `IExec`: its disassembly has 2354 direct calls to only about 500 different targets, and 2393 calls through the count register. The registers and the frame layout are in [PowerPC ABI](../04_executables/ppc_abi.md#stack-frame), the look of a tail call and of a `switch` in [Instruction Set](../17_powerpc/instruction_set.md).[^bounds]

## Best Practices

1. Write down **what you want to know** before you start. "Which signal does it wait for?" is an hour, "how does it work?" is a month.
2. Start from fixed points: strings, library names, tag values. Tag constants are excellent, because they are large, unique numbers: search the header directories for 0x80000009.
3. Compile a small program that does what you suspect, with several optimization levels, and compare. Same compiler family, same patterns.
4. Name functions in your notes by address **and module version**. Code moves in every build.
5. Confirm on the running system: a test program that calls the function with chosen values beats an hour of reading.
6. State the certainty: read in code, observed, or concluded.

Interactive tools such as Ghidra and IDA read PowerPC ELF files. They were not tested for this article. Whatever tool you use, create the interface structures as types from the SDK headers; then `lwz r9,424(r3)` shows the member name.

## Troubleshooting

| Symptom | Cause | Cure |
|---|---|---|
| The names make no sense | wrong interface assumed | follow the register back to `GetInterface()` |
| Every offset is wrong by 4 or 8 | table parsed wrongly: `Expunge_UNIMPLEMENTED` and reserved slots count too | compare with `OpenLibrary` = 424 |
| `bctrl` without a preceding `lwz ...(rI)` | pointer from a structure, a hook, or a vector passed as argument | look where `CTR` comes from; hooks have `h_Entry` at offset 8 |
| Offsets below 60 | fields of `InterfaceData`, no calls | 16 = library base |
| Code looks senseless | data, or 68k code in the module | check relocations and section flags |
| Address of a string is off by 0x10000 | low half is negative | subtract 1 from the high half |

## Compared with Other Systems

| Question[^compre] | AmigaOS 4 | AmigaOS 3.x | Linux |
|---|---|---|---|
| What does a call of a library look like? | `lwz rF,OFFSET(rI)`, `mtctr`, `bctrl` | `JSR -552(A6)` | a call of an entry in the PLT (procedure linkage table) |
| What does the offset count from? | the interface, positive | the library base, negative; different numbers | – |
| Where is the name? | in the SDK header, by position | in the table of vector offsets, by position | in the file itself |
| Where are the libraries listed? | nowhere; look for the strings of `OpenLibrary()`. Only programs linked with `-use-dynld` have a PLT and `DT_NEEDED`: [Shared Objects](../04_executables/shared_objects.md) | nowhere; the same strings | `DT_NEEDED` |

## References

- SDK 54.25: `exec/interfaces.h`, `exec/exectags.h`, `exec/resident.h`, `interfaces/exec.h`, `interfaces/dos.h`, `interfaces/utility.h`
- x5000-emu, `docs/debugging-boot.md` §9 (addresses of the kernel), `docs/os4-internals.md` §4 (interfaces, symbolizing)
- GCC 11.5.0 and binutils 2.40, disassembly of the sample programs

## See Also

- [Live Inspection](live_inspection.md)
- [Crash Logs](crash_logs.md)
- [PowerPC ABI](../04_executables/ppc_abi.md)
- [Writing a Library](../04_executables/writing_a_library.md)
- [Interface Catalog](../15_references/interface_catalog.md)
- [ExecBase and Structures](../03_exec/execbase_and_structures.md)

[^pattern]: Disassembly of the sample program. Offsets and the size of `InterfaceData`: `exec/interfaces.h` and `interfaces/exec.h`.
[^script]: Its table agrees with the [Interface Catalog](../15_references/interface_catalog.md) in the number of slots, 268 for exec and 319 for DOS, and with four exec offsets verified in a running system.
[^ranges]: Emulated X5000 with exec 53.89, see [Address Map](../01_hardware/x5000/address_map.md#reading-a-pointer). The distance of the kernel code: [Relocation](../02_boot/kicklayout_and_loader.md#relocation).
[^distances]: Section headers of the kernel files 53.89 and 54.30 for the X5000, stock and debug. The load address 0x01800000: boot logs of the debug kernels, see [Kernel Cold Start](../02_boot/kernel_coldstart.md#on-other-machines) for the other machines, which use other ranges.
[^kernelre]: Files of the FE Update 1 Kickstart for the X5000, read with `ppc-amigaos-nm`, `-readelf` and `-objdump` 2.40 on the host. The run address of `ObtainSemaphore()` agrees with the one that x5000-emu, `docs/os4-internals.md` §5.2 gives for the stock kernel 53.89, and the return address 0x0181D728 is from a stack listed there. Slot numbers: `interfaces/exec.h` of the SDK 54.25, counted as in step 3.
[^bounds]: Counts from the disassembly of the stock kernel 53.89. The patterns are those of GCC for the SysV ABI; hand-written assembly in the exception path of the kernel does not follow them.
[^kmod]: Headers of the module files. For the return addresses in the examined reports, the instruction before the address found this way is a call. Kernel: x5000-emu, `docs/debugging-boot.md` §9.2.
[^compre]: 3.x: [Calling a Library Function](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node0290.html) and `lvo/exec_lib.i` of the [NDK 3.2](https://aminet.net/dev/misc/NDK3.2.lha), where -552 is `OpenLibrary()`. Linux: [elf(5)](https://man7.org/linux/man-pages/man5/elf.5.html) and [ld.so(8)](https://man7.org/linux/man-pages/man8/ld.so.8.html).
