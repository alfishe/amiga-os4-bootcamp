[← Home](../README.md) · [PowerPC](README.md)

# Instruction Set — Reading a Disassembly, Writing Inline Assembly

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE on all PowerPC models, 32-bit user code; compiler output is from GCC 11.5.0

## Overview

The *instruction set* is the list of operations that a processor can execute: load a word, add two registers, jump if a condition holds. PowerPC is a RISC design. All instructions have the same length of 32 bits, only loads and stores touch memory, and everything else works on registers. A *disassembly* shows the instructions of a compiled program as text; *inline assembly* puts single instructions into C source.

A C programmer needs this in two situations. The first is reading: a crash report names an address in a module without source, or you want to know what a system function really does. The second is writing the few operations that C cannot express, for example a cache instruction or access to a register with reversed bytes. For whole programs in assembly there is little reason on OS 4.

There are few rules to learn, but a mistake with one of them often goes unnoticed. Take one line of inline assembly, `addi %0,%1,4`, which adds 4 to a register. Tell GCC that the input may be in `"r"`, any general register. We put this line into 300 generated functions, and 296 of them were right. In the other 4 the compiler had put the input into `r0`, and the instruction returned 4 instead of the input plus 4, without a warning or a crash.[^r0]

The reason is a rule of the instruction set. In `addi` and in the address of every load and store, the register number 0 in the base position does not mean `r0`. It means the constant zero. The disassembler knows that and shows the wrong instruction as `li`, "load immediate": `addi r9,r0,4` appears as `li r9,4`. So the same rule decides whether a listing makes sense to you and whether your own assembly works.

Which register carries which argument is in [PowerPC ABI](../04_executables/ppc_abi.md); finding out *what* a stripped file calls is in [Reverse Engineering ELF Files](../13_diagnostics/reverse_engineering_elf.md). You should be able to read C; knowledge of another assembly language helps.

One warning before you open a manual: PowerPC manuals number bits from the most significant end. Bit 0 is the sign bit of a 32-bit register, and the manuals of 64-bit cores and EREF 2.0, Freescale's reference manual for programmers, count the same 32 bits as 32 to 63. Here they are 0 to 31. AmigaOS headers count with `1<<n` from the other end.

---

## A First Listing

The function `uint32 next(uint32 *p) { return p[1] + 4; }` consists of three instructions:

```asm
lwz     r3,4(r3)        # load the word at r3+4: p[1], p came in r3
addi    r3,r3,4         # add the constant 4
blr                     # return, the result is in r3
```

The result stands on the left, the inputs on the right. `4(r3)` is an address, a register plus a constant. A name often tells the operation and the size: `lwz` is "load word and zero", `stw` "store word", `lbz` "load byte", `cmpwi` "compare word with an immediate", a constant inside the instruction. The first argument and the result of a function are in `r3`.[^first]

To get such a listing:

```sh
ppc-amigaos-gcc -O2 -S file.c -o -          # from your own source
ppc-amigaos-objdump -d program              # from a finished file
```

### What You Want to Do, and Where It Is

| Task | Section |
|---|---|
| Look up what an unknown instruction does | [Loads and Stores](#loads-and-stores), [`rlwinm`](#rlwinm-the-universal-bit-instruction), [Sequences](#sequences-that-are-one-operation) |
| Follow a branch to its compare | [The Condition Register](#the-condition-register) |
| Read a whole function | [One Function, Line by Line](#one-function-line-by-line) |
| Write an assembly statement in C | [Inline Assembly](#inline-assembly), first [whether you need it](#builtins-instead-of-assembly) |
| Know whether an instruction exists on all machines | [Optional Instructions](#optional-instructions) |

---

## Instruction Formats

An instruction has 32 bits and is aligned to 4 bytes. The six highest bits are the primary opcode; what follows depends on the form:[^forms]

```text
bit   0      6      11     16                    31
     ┌──────┬──────┬──────┬───────────────────────┐
D    │opcode│  rD  │  rA  │  16-bit immediate     │  lwz  addi  cmpwi  ori
     ├──────┼──────┼──────┼──────┬───────────┬────┤
X    │opcode│  rD  │  rA  │  rB  │ ext. opc. │ Rc │  add  or  cmpw  lwzx
     ├──────┼──────┼──────┼──────┼─────┬─────┼────┤
M    │opcode│  rS  │  rA  │  SH  │ MB  │ ME  │ Rc │  rlwinm  rlwimi
     ├──────┼──────┼──────┼──────┴─────┴──┬──┼────┤
B    │opcode│  BO  │  BI  │  displacement │AA│ LK │  beq  bne  bdnz
     ├──────┼──────┴──────┴───────────────┼──┼────┤
I    │opcode│  24-bit displacement        │AA│ LK │  b  bl
     └──────┴─────────────────────────────┴──┴────┘
```

These forms explain most of what looks odd in a listing. A constant has at most 16 bits, a branch has a limited reach, and calculations take their operands from registers:

| Consequence | What you see |
|---|---|
| No instruction can hold a 32-bit constant | pairs: `lis r3,0x1234` + `ori r3,r3,0x5678`; `lis r9,x@ha` + `lwz r3,x@l(r9)` |
| Only loads and stores touch memory | `lwz`, `addi`, `stw` for what is one `ADDQ.L #1,(A0)` on a 68k |
| `bl` reaches ±32 MiB, a conditional branch ±32 KiB | far targets and pointers go through `CTR`: `mtctr`, `bctrl` |
| Three operands | the result does not have to destroy an input: `add r9,r3,r4` |

The first row needs care when you read it back. The immediate of `addi`, `lwz` and `stw` is signed, that of `ori` is not. A pair `lis` + `addi` for the address 0x010A8020 is therefore `lis r9,0x010B` and `addi r9,r9,-32736`: the lower half counts as negative, and the upper half is one higher. The assembler writes `@ha` ("high adjusted") for this and the relocation is called `R_PPC_ADDR16_HA`. With `ori` no adjustment is needed. objdump prints immediates in decimal: `lis r3,4660` is 0x1234.

<img src="assets/lis_addi_high_adjusted.svg" width="900" alt="The address 0x010A8020 split into 0x010A and 0x8020. For addi the lower half counts as minus 32736, so lis loads 0x010B, and 0x010B0000 minus 32736 gives the address. For ori the lower half is unsigned and lis loads 0x010A">

*The same address, built twice. When you read a `lis` followed by `addi`, `lwz` or `stw` with a negative offset, subtract before you conclude where the pointer goes.*

---

## Registers and the Condition Register

A program in user mode sees 32 general registers, 32 floating-point registers, and four special ones. Their roles in a call are in the [ABI table](../04_executables/ppc_abi.md#registers).

| Register | Written by | Read by |
|---|---|---|
| `LR` link register | `bl`, `bctrl`, `mtlr` | `blr` (return), `mflr` |
| `CTR` count register | `mtctr`, `bdnz` | `bctr`, `bctrl` (call), `bdnz` (loop) |
| `CR` condition register, 8 fields of 4 bits | compares, instructions with a dot, `mtcrf` | conditional branches, `isel`, `mfcr` |
| `XER` | `addc`, `adde`, `srawi`, `subfic` (carry `CA`), `addo` (overflow) | `adde`, `subfe`, `addze` |

No instruction reads the program counter directly, and no register is a stack pointer in hardware: `r1` is one only by agreement.

### The Condition Register

Each field of CR has the bits `LT`, `GT`, `EQ` and `SO`:

```text
bit   0    4    8    12   16   20   24   28  31
     ┌────┬────┬────┬────┬────┬────┬────┬────┐
     │CR0 │CR1 │CR2 │CR3 │CR4 │CR5 │CR6 │CR7 │    each: LT GT EQ SO
     └────┴────┴────┴────┴────┴────┴────┴────┘
       │    └ set by floating-point instructions with a dot
       └ set by integer instructions with a dot, and by stwcx.
```

A compare names its field, `cmpwi cr7,r9,0`; without a name it is CR0. The branch names it again: `beq cr7,target`. Between the two any number of instructions can stand, because **loads, moves and plain arithmetic do not change CR**. Only the form with a dot does: `mr.`, `andi.`, `add.`. AltiVec compares with a dot set CR6. In the 68k almost every instruction overwrites the condition codes, so a test has to stand directly before its branch. Here it usually does not, and in a listing you look upwards for the last compare *of the same field*.[^cr]

`cmpwi` and `cmpw` compare signed, `cmplwi` and `cmplw` ("logical") unsigned. The branch does not know the difference; the compare tells you the C type.

### Branch Hints, and Why objdump Gets Them Wrong

The hints `+` and `-` behind a branch are guesses of the compiler about its direction. The e5500, the core of the X5000, ignores them and predicts from the history of the branch. For the reader they are useful, but only if the disassembler knows the encoding, and there are two. The older one uses a single bit, whose meaning depends on the direction of the branch; the newer one uses two bits and can also say "no hint".

The X5000 kernels use the newer one, and `ppc-amigaos-objdump` selects the older reading for them on its own. It prints `beq-` for 0x41820000, which has no hint at all, and turns a `bne+` at the end of a loop into `bne-`. In the stock kernel 54.30 it shows 6188 branches with `-`; with `-M e5500` 1373 remain. **Read hints in these files only in a listing made with `-M e5500` or `-M power4`.**[^hints]

---

## The Most Frequent Instructions

You do not have to learn the whole instruction set to read OS 4. In the kernel, `dos.library`, `intuition.library` and `graphics.library` together, twenty mnemonics make up 76% of the 580,952 instructions, fifty 94%:[^count]

| Group | Share | Mnemonics |
|---|---|---|
| Load | 20.7% | `lwz` alone 15.7%; `lhz`, `lha`, `lbz`, `lwzx`, `lwzu`, `lmw` |
| Copy a register, load a constant | 16.9% | `mr`, `li`, `lis`, `mr.` |
| Store | 12.5% | `stw` 9.1%; `sth`, `stb`, `stwu`, `stmw` |
| Arithmetic | 10.6% | `addi` 6.4%; `add`, `subf`, `mullw`, `mulli`, `subfe`, `neg` |
| Logic, shift, rotate | 9.7% | `ori`, `andi.`, `rlwinm`, `clrlwi`, `slwi`, `srwi`, `extsh`, `extsb` |
| Branch without condition, call, return | 8.8% | `b`, `bctrl`, `bl`, `blr`, `bctr` |
| Conditional branch | 8.1% | `beq`, `bne`, `ble`, `bgt`, `bdnz` |
| Compare | 6.0% | `cmpwi`, `cmpw`, `cmplwi`, `cmplw` |
| Special registers and CR bits | 5.0% | `mtctr`, `mtlr`, `mflr`, `crset`, `mtcrf` |

Calls through a pointer (`bctrl`, 2.4%) are more frequent than direct calls (`bl`, 2.0%), because every call to another module goes through its [interface](../03_exec/libraries_and_interfaces.md). The system call instruction `sc` occurs 8 times in the kernel and nowhere else. A Linux program enters its kernel with it; an OS 4 program calls `IExec` functions with `bctrl` and enters them in user mode.

One instruction is missing. `isel` selects between two registers without a branch, and it occurs in none of the four modules, although the kernel file is for the X5000 only and its CPU has the instruction. The kernels for the other six machines do not have it either. Outside the kernel this is a necessity: the same `dos.library` file runs on CPUs without `isel`.

### Loads and Stores

| Instruction | Effect |
|---|---|
| `lwz r9,8(r3)` | `r9` = longword at `r3`+8 |
| `lwzx r9,r3,r4` | address = `r3`+`r4` |
| `lwzu r9,4(r3)` | address = `r3`+4, and `r3` is set to it: `*++p` |
| `lbz`, `lhz` | byte, halfword; the upper bits become **zero** |
| `lha` | halfword with sign |
| `lwbrx`, `stwbrx`, `lhbrx`, `sthbrx` | longword or halfword with the bytes in reverse order; only the indexed form exists |
| `lmw r28,16(r1)` | loads `r28` to `r31` from successive longwords |
| `stwu r1,-32(r1)` | stores the old `r1` and moves it: a new stack frame in one step |

There is no signed byte load. `lbz` followed by `extsb` means `signed char` or `int8` in the source. A load always replaces the *whole* register; nothing corresponds to the 68k `MOVE.B`, which leaves 24 bits as they were.

### `rlwinm`, the Universal Bit Instruction

`rlwinm rA,rS,SH,MB,ME` rotates `rS` left by `SH`, then keeps the bits `MB` to `ME` and clears the others. All shifts by a constant are this one instruction, except the signed shift to the right (`srawi`), and the assembler shows short names for common cases:[^rlwinm]

| Written | Is | C |
|---|---|---|
| `slwi r3,r4,2` | `rlwinm r3,r4,2,0,29` | `x << 2` |
| `srwi r3,r4,5` | `rlwinm r3,r4,27,5,31` | `x >> 5`, unsigned |
| `clrlwi r3,r4,24` | `rlwinm r3,r4,0,24,31` | `x & 0xFF` |
| `clrrwi r3,r4,4` | `rlwinm r3,r4,0,0,27` | `x & ~15` |
| – | `rlwinm r3,r3,27,24,31` | `(x >> 5) & 0xFF` |
| `insrwi r3,r4,8,16` | `rlwimi r3,r4,8,16,23` | replaces bits: `x = (x & ~0xFF00) \| ((y & 0xFF) << 8)` |

To read one: `ME` = 31 means "a field, right-aligned", and its width is 32 − `MB`. The start is 32 − `SH` bits from the right end. `objdump -M raw` prints the middle column. If `MB` is greater than `ME`, the mask wraps around: it keeps the bits from `MB` to 31 and from 0 to `ME`.

<img src="assets/rlwinm_rotate_mask.svg" width="1000" alt="Three rows of 32 bits: source bits 19 to 26 move to positions 24 to 31 by a rotation left by 27, then the mask clears positions 0 to 23. Below, slwi by 2: source bits 2 to 31 move to positions 0 to 29">

*The fifth and the first row of the table, bit by bit: what the rotation moves, and what the mask then throws away.*

### Sequences That Are One Operation

Some groups of instructions make sense only as a whole. GCC with `-O2` writes these:[^sequences]

| Listing | C |
|---|---|
| `mulhwu r9,..` then `mullw` or `srwi`, `add`; a strange constant such as 0x24924925 | unsigned division by a constant, here 7 |
| `srawi r10,r3,31` + `mulhw` + `srawi` + `subf` | signed division by a constant |
| `xor r3,r3,r4` + `cntlzw r3,r3` + `srwi r3,r3,5` | `a == b`: 32 leading zeros exist only for 0, and 32 >> 5 is 1 |
| `subfc` + `subfe r3,r3,r3` + `neg` | `a < b`, unsigned, out of the carry bit |
| `addc r4,r4,r6` + `adde r3,r3,r5` | `uint64` addition |
| `mftbu`, `mftb`, `mftbu`, `cmpw`, `bne` back | time base in 64 bits, repeated if the upper half changed |
| `cmplwi r3,6` + `bgt` + `lis`, `addi`, `slwi`, `lwzx`, `add`, `mtctr`, `bctr` | `switch` with seven cases; the table holds distances from its own start |

---

## One Function, Line by Line

`Enqueue()` inserts a node into a list by priority. This is the core of the function in the debug kernel 54.30, with labels instead of addresses:[^enqueue]

```asm
        lwz     r8,0(r30)        #  1
        b       2f               #  2
1:      lbz     r9,9(r8)         #  3
        lbz     r10,9(r31)       #  4
        extsb   r9,r9            #  5
        extsb   r10,r10          #  6
        cmpw    cr7,r9,r10       #  7
        blt-    cr7,3f           #  8
        mr      r8,r7            #  9
2:      lwz     r7,0(r8)         # 10
        cmpwi   cr7,r7,0         # 11
        bne+    cr7,1b           # 12
3:      stw     r8,0(r31)        # 13
        lwz     r9,4(r8)         # 14
        stw     r9,4(r31)        # 15
        stw     r31,4(r8)        # 16
        lwz     r9,4(r31)        # 17
        stw     r31,0(r9)        # 18
```

Read it in this order:

1. **Which registers live longer than a call?** `r30` and `r31` are used but never set here. They belong to the callee-saved group, so the start of the function, between `stwu` and line 1, saved their old values with `stw` and copied the arguments into them: `or. r30,r3,r3`, which also tests for 0, and `mr r31,r4`. The method is `Enqueue(list, node)`: `r30` = list, `r31` = node.
2. **Which offsets?** 0, 4 and 9 behind a pointer. In `exec/nodes.h` that is `ln_Succ`, `ln_Pred` and `ln_Pri`. Offset 0 of the list is `lh_Head`.
3. **Types.** Lines 3 to 6 load bytes and extend the sign: `ln_Pri` is an `int8`. Line 7 compares signed. The condition of a branch comes from the last compare that wrote the same CR field, here CR7.
4. **The loop.** Line 12 jumps back, so 3 to 12 are the loop. Line 2 enters it in the middle, at the test: that is a `while`, not a `do`.
5. **Two copies of one variable.** `r7` is the successor of `r8`. Line 9 moves on.
6. **Calls.** There is none here. At a `bctrl`, look for the interface in `r3` and for the offset with which the method was loaded.
7. **The test.** Write the C, compile it and compare the listings. If the structure differs, go back to step 2.

```c fragment
/* Reconstruction, not original source */
struct Node *s = list->lh_Head;                          /* 1 */
while (s->ln_Succ != NULL && s->ln_Pri >= node->ln_Pri)  /* 10-12, 3-8 */
    s = s->ln_Succ;                                      /* 9 */
node->ln_Succ = s;                                       /* 13 */
node->ln_Pred = s->ln_Pred;                              /* 14, 15 */
s->ln_Pred = node;                                       /* 16 */
node->ln_Pred->ln_Succ = node;                           /* 17, 18 */
```

Compiled with GCC 11.5.0, this C gives the same loop with other registers and CR0 in place of CR7.

The listing confirms what the autodoc promises. The loop ends only when the existing priority is *lower*, so a new node goes behind its equals, and no lock is taken: the caller must protect the list. One instruction looks superfluous: line 17 loads what line 15 has just stored. The compiler could not know that `s->ln_Pred` and the node do not overlap.

```mermaid
flowchart TD
    A["Lines 1-2<br/>s = first node"] --> T
    T["Lines 10-12<br/>load the successor of s,<br/>compare it with 0"] -->|"bne: node exists"| C
    C["Lines 3-8<br/>compare the priorities"] -->|"s has the same<br/>or a higher priority"| N["Line 9<br/>s = successor"]
    N --> T
    T -->|"end of the list"| I["Lines 13-18<br/>insert the node before s"]
    C -->|"blt: lower priority found"| I
```

The control flow shows what steps 4 and 5 found: a loop that is entered at its test and has two exits to the same place. `s` is `r8`.

### Start and End of a Function

`stwu r1,-n(r1)`, `mflr r0`, `stw r0,n+4(r1)` begin a frame; `lwz r0`, `mtlr r0`, `addi r1,r1,n`, `blr` end it. Do not expect the pieces in one block. The function that searches a name for `FindName()` tests for an empty list first, and executes `mflr` only after that branch, six instructions into the code. Such a function has two ends, and a branch between them. GCC calls this shrink-wrapping: the fast path does not pay for the frame.[^frames]

Three more shapes:

- **`b` to another function as the last instruction** is a tail call. The callee returns directly to your caller, and your function is missing in a stack trace.
- **`bctr` without `l`** is a `switch`, or a tail call through a pointer.
- **`lwz r9,10(r31)`**, an offset that is no multiple of 4, is normal here: `ln_Name` has offset 10, because system structures keep their 68k layout. The stock kernel has 428 loads of this kind, and the e5500 performs them in hardware; see [Alignment](powerpc_for_os4.md#alignment) for the accesses that fail.

### GNU and LLVM Listings

| | GNU `ppc-amigaos-objdump` | LLVM `llvm-objdump` |
|---|---|---|
| Registers | `r3` | `3` |
| Unknown instruction | `.long 0x...` | `<unknown>` |
| AltiVec, SPE | `-M altivec`, `-M e500` | depends on the target option |

`.long` in the middle of code means data, or an instruction for which the disassembler was not switched on. In `petunia.library` 107,305 of 150,507 words decode as `.long`; most of that code section must be tables.[^petunia]

---

## Inline Assembly

### Builtins Instead of Assembly

A builtin is better than an assembly statement, because the compiler can schedule it, combine it and calculate it at compile time. The first five rows of this table need no assembly:[^builtins]

| Task | Use |
|---|---|
| Byte order | `__builtin_bswap32(*p)`: GCC makes `lwbrx` of it |
| Leading zeros | `__builtin_clz()`: `cntlzw` |
| Upper half of a product, 64-bit sums | plain C with `uint64`: `mulhwu`, `addc`, `adde` |
| Time base | `__builtin_ppc_get_timebase()`: the loop with `mftbu` |
| Atomic add, compare and swap | `__sync_fetch_and_add()`, `__sync_bool_compare_and_swap()`: the loop with `lwarx` and `stwcx.` and its barriers. For locks: [Synchronization](../03_exec/synchronization.md) |
| Rounding mode, FPU status | [Floating Point and Vectors](floating_point_and_vectors.md) |
| Cache instructions, `sync`, `eieio`, device registers, carry chains | inline assembly |
| More than about ten instructions | a separate `.s` file with a normal function |

### Operands, Constraints and Clobbers

```text
__asm__ volatile ( "template" : outputs : inputs : clobbers );
```

GCC does not read the template. It believes the three lists. Everything the statement does and the lists do not say is an error that appears when the compiler happens to use the register.

| Constraint | Meaning on PowerPC |
|---|---|
| `r` | general register, **including `r0`** |
| `b` | general register except `r0`: for `rA` of `addi`, loads, stores, cache instructions |
| `f`, `d` | floating-point register |
| `m` | memory operand; print with `%X0` behind the mnemonic, so that the indexed form is possible. Addresses that update the base register need the constraint `m<>` and `%U0` as well |
| `Z` | memory operand for an indexed instruction; print with `%y0` |
| `I`, `K` | constant for a signed, unsigned 16-bit immediate |
| `=` `+` `&` | written only; read and written; written **before all inputs were read** |

The third list names what the template destroys besides its outputs:

| Clobber | Needed when the template contains |
|---|---|
| `"cr0"` | any instruction with a dot, `cmpwi` without a field, `stwcx.` |
| `"cr7"` etc. | compares into that field |
| `"ctr"` | `mtctr`, `bdnz` |
| `"xer"` | `addic`, `addc`, `adde`, `srawi`, `subfic` |
| `"memory"` | writes, or reads, of memory that no operand names; every barrier |
| `"lr"` | `bl` – but do not call from inline assembly, see [pitfall 1](#1-the-secret-call-assembly-that-calls-a-function) |

`volatile` says "do not remove and do not move out of loops". It does not say "touches memory".

### What a Wrong List Costs

The experiment from the Overview, repeated for each kind of mistake with 300 random functions:[^mistakes]

| Mistake | Wrong functions of 300 |
|---|---|
| Clobber `"cr0"` missing with `andi.` | 144 |
| `&` missing in a two-instruction template | 45 |
| `"r"` instead of `"b"` for `rA` | 4 |
| Clobber `"xer"` missing with `addic` | 0 |

The first number is high on purpose, because the statement was placed between two uses of the same comparison. The third row is the dangerous one. A mistake that shows in 1% of the functions will probably pass the test of the function in which you made it, and appear after an unrelated change. The zero in the last row does not permit anything: GCC 11.5.0 happened to keep each carry pair together.

### Complete Example

The program is complete, and its output was the same on all four kinds of machine we could run it on:[^example]

```c
#include <exec/types.h>

#include <stdio.h>
#include <string.h>

/* One instruction, two inputs, one output. "%" = the inputs may be swapped. */
static inline uint32 mul_high(uint32 a, uint32 b)
{
    uint32 r;
    __asm__ ("mulhwu %0,%1,%2" : "=r" (r) : "%r" (a), "r" (b));
    return r;
}

/* A little-endian longword. "Z" = memory operand for an indexed instruction,
   %y prints it as "rA,rB" or "0,rB". No "memory" clobber is needed. */
static inline uint32 load_le32(const uint32 *p)
{
    uint32 r;
    __asm__ ("lwbrx %0,%y1" : "=r" (r) : "Z" (*p));
    return r;
}

/* A sum with carry over an array. The inputs are used after the first output
   was written, so the outputs that are written early carry "&" or "+". */
static uint32 checksum(const uint32 *p, uint32 count)
{
    uint32 sum = 0, tmp;

    if (count == 0)
        return 0;
    __asm__ (
        "addi    %1,%1,-4       \n\t"
        "mtctr   %3             \n\t"
        "addic   %0,%0,0        \n"      /* carry = 0 */
        "1:                     \n\t"
        "lwzu    %2,4(%1)       \n\t"
        "adde    %0,%0,%2       \n\t"
        "bdnz    1b             \n\t"
        "addze   %0,%0          \n\t"
        : "+&r" (sum), "+&b" (p), "=&r" (tmp)
        : "r" (count), "m" (*(const uint32 (*)[count]) p)
        : "ctr", "xer");
    return sum;
}

/* The compare result leaves the asm statement as an ordinary register. */
static inline uint32 is_zero(uint32 a)
{
    uint32 r;
    __asm__ ("cntlzw %0,%1\n\tsrwi %0,%0,5" : "=r" (r) : "r" (a));
    return r;
}

int main(void)
{
    static const uint8 bytes[4] = { 0x78, 0x56, 0x34, 0x12 };
    static uint32 data[5] = { 0xFFFFFFFF, 2, 0x80000000, 0x80000000, 5 };
    uint32 word, i;
    uint64 slow = 0;

    memcpy(&word, bytes, 4);
    printf("big-endian load    0x%08lx\n", word);
    printf("lwbrx              0x%08lx\n", load_le32(&word));
    printf("__builtin_bswap32  0x%08lx\n", (uint32)__builtin_bswap32(word));

    printf("mulhwu             0x%08lx\n", mul_high(0x89ABCDEF, 0x12345678));
    printf("C, long long       0x%08lx\n",
           (uint32)(((uint64)0x89ABCDEF * 0x12345678) >> 32));

    for (i = 0; i < 5; i++)
        slow += data[i];
    while (slow >> 32)
        slow = (slow & 0xFFFFFFFF) + (slow >> 32);
    printf("checksum           0x%08lx, in C 0x%08lx\n",
           checksum(data, 5), (uint32)slow);
    printf("is_zero            %lu %lu\n", is_zero(0), is_zero(7));
    return 0;
}
```

```text
big-endian load    0x78563412
lwbrx              0x12345678
__builtin_bswap32  0x12345678
mulhwu             0x09ca39e0
C, long long       0x09ca39e0
checksum           0x00000008, in C 0x00000008
is_zero            1 0
```

Points to copy from `checksum()`:

- `"+&b"` for the pointer: it is read and written (`+`), written while `count` is still needed (`&`), and stands in the base position of `lwzu` (`b`).
- The array is an input operand of type "array of `count` elements". GCC then knows which memory is read, and a `"memory"` clobber is not needed.
- Labels are numbers, `1:` and `1b` ("the last 1 before this line"). A named label appears twice when the function is inlined twice, and the assembler stops.
- Nothing between `addic` and `addze` changes the carry: `lwzu` and `bdnz` do not touch `XER`.

---

## Optional Instructions

The common part of the instruction set, everything in the tables above, exists in every CPU that runs OS 4, with one exception: the A1222 has no FPU instructions ([SPE](floating_point_and_vectors.md#spe-the-a1222)). The rest needs a decision at run time, see [PowerPC for AmigaOS 4](powerpc_for_os4.md).

| Instruction | On the e5500 | Remark |
|---|---|---|
| `isel` | yes | the assembler rejects it for the 603, 604, 750, 7450 and accepts it for 440, 464, 476, e500, e500mc, e5500 |
| `popcntw`, `cmpb`, `prtyw` | yes | rejected for 60x, 7xx, 74xx, 440, e500 |
| `mulld`, `ld`, `std`, `ldbrx` | yes | 64 bits wide: **do not use on OS 4**, the upper halves are lost ([details](powerpc_for_os4.md#64-bit-cores-in-a-32-bit-system)) |
| `lswi`, `stswi` | **no** | exec completes them in software |
| `fsqrt`, `fre`, `frim`, `frin`, `frip`, `friz` | **no** | illegal instruction, see [Floating Point and Vectors](floating_point_and_vectors.md) |
| `lbarx`, `lharx`, `stbcx.`, `sthcx.` | **no** | atomic access to a byte or halfword: use `lwarx` and `stwcx.` on the whole word |
| `eieio`, `mbar` | yes, the same encoding | the assembler accepts one name or the other, depending on `-m` |

**That the assembler accepts an instruction proves nothing about the chip.** `ppc-amigaos-as` takes `fsqrt` with `-me5500`, although the manual of the core lists it as unsupported. Only a rejection is a useful hint.[^optional]

**Only the e5500 was checked against its manual.** For the 603e, 604e, G3, G4, 440EP, 460EX and PA6T this base has no column: the assembler's answer in the last column is the only evidence, and it is a hint about the architecture level, not about a chip. Which of `isel`, `popcntw`, `fsel`, `fres`, `frsqrte`, `stfiwx`, `lwsync`, `dcba`, the data stream instructions or `mfocrf` raise an illegal instruction exception on these cores was not established from their manuals and not tried. A binary built with `-mcpu=` for one core is safe only on that core; for everything else ask the system at run time.

What happens when a missing instruction is executed depends on the kernel, not on the core:[^missing]

| Kernel | Result |
|---|---|
| X5000, 53.89 | string instructions are emulated; any other illegal instruction goes to the trap handler of the task or to the crash report |
| X5000, 54.30 | the same emulation; any other one ends the task with a jump to address 0, defect [K8](../13_diagnostics/known_defects.md#k8-program-exceptions-jump-to-address-0) |
| X5000, 54.57 | the same emulation; the report works, a task's own handler cannot return, defect K9 |
| AmigaOne, X1000 | nothing is emulated |
| Pegasos II, Sam460ex with 54.30, Classic with 53.70 | trap handler or crash report; emulation not examined |

---

## Best Practices

1. Look for a builtin or plain C first; use assembly only for what they cannot do.
2. Write one small `static inline` function per operation, with one statement inside.
3. Use `"b"` for every register in a base position.
4. Mark an output with `&` if it is written before the last input is read.
5. List everything the template destroys: `"cr0"` for each dot instruction, `"ctr"`, `"xer"`, `"memory"`.
6. Use numbered labels, `1:` and `1b`.
7. Read the generated code with `-S`; a test that passes proves little here.
8. Disassemble the modules of the X5000 with `-M e5500`.

---

## Pitfalls and Antipatterns

### 1. The Secret Call: Assembly That Calls a Function

```c fragment
/* Wrong, even with a complete list */
__asm__ volatile ("bl other" : : : "lr", "ctr", "memory", "r0", "r3" /* ... */);
```

`"lr"` makes GCC save the link register. But GCC still believes that the function calls nobody, so it creates no stack frame. The generated code was `mflr r0`, `stw r0,4(r1)`, `bl other`. The called function stores *its* return address into 4(`r1`) as well, the same longword. After the return, `lwz r0,4(r1)` loads the address behind the `bl`, and `blr` jumps there again, for ever. Call functions from C.

### 2. The Homemade Push: Storing Below the Stack Pointer

```c fragment
uint32 tmp;

__asm__ ("stw %0,-4(1)" : : "r" (value));       /* wrong: nothing is reserved there */
__asm__ ("stw%U0%X0 %1,%0" : "=m" (tmp) : "r" (value));     /* right: a local variable */
```

There is no `-(sp)`. Below `r1` nothing is reserved, and at 0(`r1`) and 4(`r1`) are the back chain and the slot for a return address. Declare a local array and pass it as an `"m"` operand.

### 3. The Foreign Syntax: a Condition as Output

```c fragment
/* Compiles without a warning, returns nonsense */
__asm__ ("cmpwi %1,3" : "=@cceq" (equal) : "r" (a));
```

This is the syntax for flag outputs on x86 and Arm. GCC 11.5.0 for AmigaOS accepts it and reads the letters as constraints: `c` is the count register. The generated code is `cmpwi r3,3` and `mfctr r3`. In a test both 3 and 4 gave 0x01843E8C, the address of the exec method that had been called last. Turn the condition into a number inside the template, as `is_zero()` does, or compare in C.[^pitfalls]

### 4. The Bare Pointer: Device Registers Without a Barrier

```c fragment
card->length = n;                               /* both volatile, still not enough */
card->start  = 1;

card->length = n;
__asm__ volatile ("eieio" : : : "memory");      /* right */
card->start  = 1;
```

`volatile` in C keeps the number and the order of the accesses in the *instruction stream*. The CPU may still perform them in another order. Device access needs `eieio` or `sync` as well; working functions are in [PCI Drivers](../14_driver_development/pci_drivers.md).

### 5. Reading `subf` Backwards

`subf r3,r4,r5` is `r5 - r4`: "subtract from". objdump also prints `subf`, never the more natural `sub r3,r5,r4`. The same holds for `subfc`, `subfe` and `subfic r3,r4,10`, which is `10 - r4`.

### 6. Inventing a No-Operation

Write `nop`, which is `ori r0,r0,0`. Other instructions without a visible effect can be hints to the processor and make the program slower.

---

## Compared with Other Processors

AmigaOS 3.x runs on the 68k family, whose instructions have variable length and can work on memory directly.

| Subject[^compisa] | PowerPC | 68k | x86-64 | 64-bit Arm |
|---|---|---|---|---|
| Length of an instruction | 4 bytes | 2 bytes and more | 1 to 15 bytes | 4 bytes |
| General registers | 32 | 8 data, 8 address | 16 | 31 |
| Arithmetic on memory | no | yes | yes | only atomic instructions such as `ldadd`, on cores with the Large System Extensions (LSE) |
| Flags | 8 fields, written only on demand | one set, by most instructions | one set, by most arithmetic | one set, on demand |
| Return address | `LR` | stack | stack | `x30` |
| Extract a bit field in one instruction | `rlwinm` | `bfextu`, from the 68020 on | `bextr`, on CPUs with BMI1 | `ubfx` |
| Atomic update | `lwarx`, `stwcx.` | `tas`; `cas` from the 68020 on | `lock` prefix | `ldxr`, `stxr`; `ldadd`, `cas` with LSE |

### Habits From the 68k

- **Flags after a load.** `lwz` sets none. Write `cmpwi` or use a dot form.
- **Sizes.** Registers are always used as 32 bits in user code; the size belongs to loads and stores.
- **`r0`** is no base register. `r1`, `r2` and `r13` are taken.
- **`A6`.** There is no library base register. A method gets its interface as the first argument in `r3`.
- **The stack.** `bl` does not push anything. A function without calls may never touch the stack.
- **Self-modifying code** needs a cache flush; see [PowerPC for AmigaOS 4](powerpc_for_os4.md#caches).

Nothing here says how fast an instruction is, because all tests ran in an emulator and compared results. For speed see [Performance](performance.md).

---

## References

- *EREF 2.0: A Programmer's Reference Manual for Freescale Power Architecture Processors*, Rev. 0: §2 (computation modes), §3.3 and §3.5 (registers), §4.5.2 (instruction forms), Appendix B (encodings), Appendix C (simplified mnemonics)
- *e5500 Core Reference Manual*, Rev. 4: §3.1.1 with Table 3-1, §3.4, §4.9.7 ([nxp.com](https://www.nxp.com/))
- GCC manual: [Machine Constraints, PowerPC](https://gcc.gnu.org/onlinedocs/gcc-11.5.0/gcc/Machine-Constraints.html), [Extended Asm](https://gcc.gnu.org/onlinedocs/gcc-11.5.0/gcc/Extended-Asm.html)
- SDK 54.25: `exec/nodes.h`, `exec/lists.h`
- Disassembly of FE Update 2: kernel and debug kernel for the X5000 (exec 54.30), `dos.library` 54.112, `intuition.library` 54.28, `graphics.library` 54.248

## See Also

- [PowerPC ABI](../04_executables/ppc_abi.md): registers in calls, stack frame
- [Reverse Engineering ELF Files](../13_diagnostics/reverse_engineering_elf.md): naming interface calls
- [Floating Point and Vectors](floating_point_and_vectors.md): the instructions that differ most between machines
- [Memory Model and Atomics](memory_model_and_atomics.md): `lwarx`, `stwcx.`, barriers
- [Caches and DMA](caches_and_dma.md): cache instructions, generated code
- [Cores Compared](cores_compared.md): latencies and optional units
- [Performance](performance.md): compiler options and loops
- [Crash Logs](../13_diagnostics/crash_logs.md): registers and addresses in a report

[^r0]: Generated functions compiled with GCC 11.5.0 and run on the emulated X5000, exec 54.30; `r0` seen in the listing. The rule: e5500 Core Reference Manual Rev. 4, §3.4.2, for addresses; EREF 2.0, description of `addi`.
[^forms]: EREF 2.0, Appendix B, instruction listings.
[^cr]: EREF 2.0, §4.6.
[^hints]: e5500: e5500 Core Reference Manual Rev. 4, §3.4.5.1. Encodings: EREF 2.0, Table 4-27 and §C.4.3. Counted in the kernels 54.30, stock and debug; `dos.library` 54.112 contains no hints.
[^count]: FE Update 2: stock X5000 kernel (exec 54.30), `dos.library` 54.112, `intuition.library` 54.28, `graphics.library` 54.248. A linear disassembly of the code sections, so a few tables between the functions are counted as instructions, and the modules may come from different compiler versions. For the kernel the tool chain selects the e500 decoder on its own and leaves 2562 words, mostly loads and stores of the FPU, as `.long`; with `-M e5500` 24 remain. That is 0.4% of the total and moves no row by more. `isel` was searched in the kernels of all seven machines, stock and debug, 53.89 to 54.57. How OS 4 programs enter the kernel is our conclusion from the count of `sc` and from the interfaces.
[^rlwinm]: EREF 2.0, §5 for the definition, Table 5-3 for the wrapped mask, Appendix C.3 for the short names. The last two rows are what GCC made of the C expression on the right. The picture is drawn from the definition and holds for all cores.
[^sequences]: Output of GCC 11.5.0.
[^enqueue]: `kernel.debug`, exec 54.30, 0x0103A548 to 0x0103A58C, disassembled with `-M e5500`. In this kernel the method first writes a trace message and then calls the function that does the work (link address 0x0103A520). Offsets: `exec/nodes.h`. Order of equal priorities and the missing lock: `exec.doc/Enqueue`.
[^frames]: The search function is at 0x0103A974 in the debug kernel 54.30. Misaligned loads in hardware: e5500 Core Reference Manual Rev. 4, §4.9.7.
[^petunia]: Counted with objdump; that the words are tables is our conclusion.
[^builtins]: Checked in the output of GCC 11.5.0.
[^mistakes]: Each function was generated twice, once with the correct lists and once with the mistake. Both versions ran with eight sets of arguments on the emulated X5000, and the results were compared.
[^example]: Emulated X5000, Pegasos II and Sam460ex with exec 54.30, and an emulated Classic system.
[^missing]: [Exceptions and Privilege](exceptions_and_privilege.md#the-program-exception), where the tests and the kernels read are named.
[^optional]: e5500 Core Reference Manual Rev. 4, for the second column: Table 3-1 for what is missing, Table 10-4 for what exists, Table 3-35 for `mbar`; `ppc-amigaos-as` with the matching `-m` option for the third.
[^pitfalls]: Compiler output of both fragments from GCC 11.5.0; the wrong flag output was also run on the emulated X5000. No-operations that are hints: EREF 2.0, §4.5.2.1.
[^first]: Written after the output of GCC for this function; names of the instructions: EREF 2.0, §5.
[^compisa]: 68k: [M68000 Family Programmer's Reference Manual](https://bitsavers.org/components/motorola/68000/68000/M68000PM_AD_Rev_1_Programmers_Reference_Manual_1992.pdf). x86-64: [Intel SDM](https://cdrdv2-public.intel.com/825743/325462-sdm-vol-1-2abcd-3abcd-4.pdf), volumes 1 and 2. Arm: [procedure call standard](https://github.com/ARM-software/abi-aa/blob/main/aapcs64/aapcs64.rst) for the registers, a [copy of the instruction descriptions](https://www.scs.stanford.edu/~zyedidia/arm64/adds_addsub_imm.html) of Arm, and the Linux files [`atomic_ll_sc.h`](https://github.com/torvalds/linux/blob/master/arch/arm64/include/asm/atomic_ll_sc.h) and [`atomic_lse.h`](https://github.com/torvalds/linux/blob/master/arch/arm64/include/asm/atomic_lse.h).
