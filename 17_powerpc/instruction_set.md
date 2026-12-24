[← Home](../README.md) · [PowerPC](README.md)

# Instruction Set — Reading a Disassembly, Writing Inline Assembly

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE on all PowerPC models, 32-bit user code; measured with exec 54.30 on the emulated AmigaOne X5000, GCC 11.5.0, binutils of the same tool chain

## Overview

A small program was generated for this article: 300 functions with some arithmetic and one line of inline assembly, `addi %0,%1,4`, which adds 4 to a register. The constraint for the input was `"r"`, "any general register". 296 functions were right. In the other 4 the compiler had put the input into `r0` `[RE]`, and the instruction returned 4 instead of the input plus 4 `[Live]`. No warning, no crash.

The reason is a rule of the instruction set: in `addi` and in the address of every load and store, the register number 0 in the base position does not mean `r0`. It means the constant zero `[Manual]` (e5500 Core Reference Manual Rev. 4, §3.4.2, for addresses; EREF 2.0, description of `addi`). The disassembler knows that and shows the wrong instruction as `li r0,4`, "load 4". So the same rule decides whether a listing makes sense to you and whether your own assembly works.

This article explains the few rules of that kind, the instructions that system modules really consist of, one function of the kernel line by line, and how to give GCC an assembly statement that it cannot misunderstand. Which register carries which argument is in [PowerPC ABI](../04_executables/ppc_abi.md); finding out *what* a stripped file calls is in [Reverse Engineering ELF Files](../13_diagnostics/reverse_engineering_elf.md).

**Bit numbers.** PowerPC manuals number bits from the most significant end: bit 0 is the sign bit of a 32-bit register. The manuals of 64-bit cores and EREF 2.0 count the same 32 bits as 32 to 63. This article uses 0 to 31. AmigaOS headers count with `1<<n` from the other end.

---

## Every Instruction Is One Longword

An instruction has 32 bits and is aligned to 4 bytes. The six highest bits are the primary opcode; what follows depends on the form `[Manual]` (EREF 2.0, Appendix B, instruction listings).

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

Four consequences explain most of what looks odd in a listing:

| Consequence | What you see |
|---|---|
| No instruction can hold a 32-bit constant | pairs: `lis r3,0x1234` + `ori r3,r3,0x5678`; `lis r9,x@ha` + `lwz r3,x@l(r9)` |
| Only loads and stores touch memory | `lwz`, `addi`, `stw` for what is one `ADDQ.L #1,(A0)` on a 68k |
| `bl` reaches ±32 MiB, a conditional branch ±32 KiB | far targets and pointers go through `CTR`: `mtctr`, `bctrl` |
| Three operands | the result does not have to destroy an input: `add r9,r3,r4` |

**The signed half.** The immediate of `addi`, `lwz` and `stw` is signed, that of `ori` is not. A pair `lis` + `addi` for the address 0x010A8020 is therefore `lis r9,0x010B` and `addi r9,r9,-32736`: the lower half counts as negative, and the upper half is one higher. The assembler writes `@ha` ("high adjusted") for this and the relocation is called `R_PPC_ADDR16_HA`. With `ori` no adjustment is needed. objdump prints immediates in decimal: `lis r3,4660` is 0x1234.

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

**CR is eight flag registers.** Each field has the bits `LT`, `GT`, `EQ` and `SO`:

```text
bit   0    4    8    12   16   20   24   28  31
     ┌────┬────┬────┬────┬────┬────┬────┬────┐
     │CR0 │CR1 │CR2 │CR3 │CR4 │CR5 │CR6 │CR7 │    each: LT GT EQ SO
     └────┴────┴────┴────┴────┴────┴────┴────┘
       │    └ set by floating-point instructions with a dot
       └ set by integer instructions with a dot, and by stwcx.
```

A compare names its field, `cmpwi cr7,r9,0`; without a name it is CR0. The branch names it again: `beq cr7,target`. Between the two any number of instructions can stand, because **loads, moves and plain arithmetic do not change CR**. Only the form with a dot does: `mr.`, `andi.`, `add.`. AltiVec compares with a dot set CR6 `[Manual]` (EREF 2.0, §4.6). In the 68k almost every instruction overwrites the condition codes, so a test has to stand directly before its branch. Here it usually does not, and in a listing you look upwards for the last compare *of the same field*.

`cmpwi` and `cmpw` compare signed, `cmplwi` and `cmplw` ("logical") unsigned. The branch does not know the difference; the compare tells you the C type.

The hints `+` and `-` behind a branch are guesses of the compiler about its direction. The e5500 ignores them and predicts from the history of the branch `[Manual]` (e5500 Core Reference Manual Rev. 4, §3.4.5.1). For the reader they are useful, but only if the disassembler knows the encoding. An older one uses a single bit, whose meaning depends on the direction of the branch; the newer one uses two bits and can also say "no hint" (EREF 2.0, Table 4-27 and §C.4.3) `[Manual]`. The X5000 kernels 54.30, stock and debug, use the newer one; `dos.library` 54.112 contains no hints `[RE]`. For the X5000 kernel `ppc-amigaos-objdump` selects the older reading on its own: it prints `beq-` for 0x41820000, which has no hint at all, and turns a `bne+` at the end of a loop into `bne-`. In the stock kernel 54.30 it shows 6188 branches with `-`; with `-M e5500` 1373 remain `[RE]`. **Read hints in these files only in a listing made with `-M e5500` or `-M power4`.**

---

## What Modules Consist Of

Counted in four modules of FE Update 2, the stock X5000 kernel (exec 54.30), `dos.library` 54.112, `intuition.library` 54.28 and `graphics.library` 54.248: 580,952 instructions `[RE]`. Twenty mnemonics make up 76% of them, fifty 94%.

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

The count is a linear disassembly of the code sections, so a few tables between the functions are counted as instructions. For the X5000 kernel the tool chain selects the e500 decoder on its own and leaves 2562 words, mostly loads and stores of the FPU, as `.long`; with `-M e5500` 24 remain. That is 0.4% of the total and moves no row of the table by more.

What the numbers say about OS 4:

- **Calls through a pointer (`bctrl`, 2.4%) are more frequent than direct calls (`bl`, 2.0%).** That is the price and the mark of [interfaces](../03_exec/libraries_and_interfaces.md).
- **`isel` does not occur** in any of the four, although the kernel file is for the X5000 only and its CPU has the instruction. It does not occur in the kernels for the other six machines either, stock and debug, 53.89 to 54.57 `[RE]`. Outside the kernel this is a necessity: the same `dos.library` file runs on CPUs without `isel`.
- **`sc`, the system call instruction, occurs 8 times in the kernel and nowhere else.** A Linux program is full of ways into the kernel; an OS 4 program calls `IExec` functions with `bctrl` and enters them in user mode `[Inferred]`.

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

`rlwinm rA,rS,SH,MB,ME` rotates `rS` left by `SH`, then keeps the bits `MB` to `ME` and clears the others. All shifts by a constant are this one instruction, and the assembler shows short names for common cases `[Manual]` (EREF 2.0, Appendix C.3):

| Written | Is | C |
|---|---|---|
| `slwi r3,r4,2` | `rlwinm r3,r4,2,0,29` | `x << 2` |
| `srwi r3,r4,5` | `rlwinm r3,r4,27,5,31` | `x >> 5`, unsigned |
| `clrlwi r3,r4,24` | `rlwinm r3,r4,0,24,31` | `x & 0xFF` |
| `clrrwi r3,r4,4` | `rlwinm r3,r4,0,0,27` | `x & ~15` |
| – | `rlwinm r3,r3,27,24,31` | `(x >> 5) & 0xFF` |
| `insrwi r3,r4,8,16` | `rlwimi r3,r4,8,16,23` | replaces bits: `x = (x & ~0xFF00) \| ((y & 0xFF) << 8)` |

To read one: `ME` = 31 means "a field, right-aligned", and its width is 32 − `MB`. The start is 32 − `SH` bits from the right end. The last two rows are what GCC made of the C expression on the right `[RE]`. `objdump -M raw` prints the middle column. If `MB` is greater than `ME`, the mask wraps around: it keeps the bits from `MB` to 31 and from 0 to `ME` `[Manual]` (EREF 2.0, Table 5-3).

The picture follows each bit through the fifth and the first row of the table:

<img src="assets/rlwinm_rotate_mask.svg" width="1000" alt="Three rows of 32 bits: source bits 19 to 26 move to positions 24 to 31 by a rotation left by 27, then the mask clears positions 0 to 23. Below, slwi by 2: source bits 2 to 31 move to positions 0 to 29">

*Drawn from the definition of `rlwinm` (EREF 2.0, §5, and Appendix C.3 for `slwi`) `[Manual]`; it holds for all cores.*

### Sequences That Are One Operation

Output of GCC 11.5.0 with `-O2` `[RE]`:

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

`Enqueue()` inserts a node into a list by priority. In the debug kernel 54.30 the method first writes a trace message and then calls the function that does the work (link address 0x0103A520). Its core `[RE]` (`kernel.debug`, exec 54.30, 0x0103A548 to 0x0103A58C), disassembled with `-M e5500`, with labels instead of addresses:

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
2. **Which offsets?** 0, 4 and 9 behind a pointer. In `exec/nodes.h` that is `ln_Succ`, `ln_Pred` and `ln_Pri` `[SDK]`. Offset 0 of the list is `lh_Head`.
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

The listing answers questions that no document has to answer. The loop ends only when the existing priority is *lower*, so a new node goes behind its equals. No lock is taken: the caller must protect the list. And line 17 loads what line 15 has just stored; the compiler could not know that `s->ln_Pred` and the node do not overlap.

```mermaid
flowchart TD
    A["Lines 1-2<br/>s = first node"] --> T
    T["Lines 10-12<br/>load the successor of s,<br/>compare it with 0"] -->|"bne: node exists"| C
    C["Lines 3-8<br/>compare the priorities"] -->|"s has the same<br/>or a higher priority"| N["Line 9<br/>s = successor"]
    N --> T
    T -->|"end of the list"| I["Lines 13-18<br/>insert the node before s"]
    C -->|"blt: lower priority found"| I
```

*Control flow of the listing, `[RE]` exec 54.30: a loop that is entered at its test and has two exits to the same place. `s` is `r8`.*

The last step in practice: the C above, compiled with GCC 11.5.0, gives the same loop with other registers and CR0 in place of CR7 `[RE]`.

### Start and End of a Function

`stwu r1,-n(r1)`, `mflr r0`, `stw r0,n+4(r1)` begin a frame; `lwz r0`, `mtlr r0`, `addi r1,r1,n`, `blr` end it. Do not expect the pieces in one block. The function that searches a name for `FindName()` in the same kernel tests for an empty list first, and executes `mflr` only after that branch, six instructions into the code (0x0103A974) `[RE]`. Such a function has two ends, and a branch between them. GCC calls this shrink-wrapping: the fast path does not pay for the frame.

Three more shapes:

- **`b` to another function as the last instruction** is a tail call. The callee returns directly to your caller, and your function is missing in a stack trace.
- **`bctr` without `l`** is a `switch`, or a tail call through a pointer.
- **`lwz r9,10(r31)`**, an offset that is no multiple of 4, is normal here: `ln_Name` has offset 10, because system structures keep their 68k layout. The stock kernel has 428 loads of this kind `[RE]`. The e5500 performs them in hardware `[Manual]` (e5500 Core Reference Manual Rev. 4, §4.9.7); see [Alignment](../01_hardware/powerpc_for_os4.md#alignment) for the accesses that fail.

### Two Dialects

| | GNU `ppc-amigaos-objdump` | LLVM `llvm-objdump` |
|---|---|---|
| Registers | `r3` | `3` |
| CR field 0 | not shown | not shown |
| Unknown instruction | `.long 0x...` | `<unknown>` |
| AltiVec, SPE | `-M altivec`, `-M e500` | depends on the target option |

`.long` in the middle of code means data, or an instruction for which the disassembler was not switched on. In `petunia.library` 107,305 of 150,507 words decode as `.long`: most of that code section is tables `[RE]` `[Inferred]`.

---

## Inline Assembly

### When

| Task | Use |
|---|---|
| Byte order | `__builtin_bswap32(*p)`: GCC makes `lwbrx` of it `[RE]` |
| Leading zeros | `__builtin_clz()`: `cntlzw` |
| Upper half of a product, 64-bit sums | plain C with `uint64`: `mulhwu`, `addc`, `adde` |
| Time base | `__builtin_ppc_get_timebase()`: the loop with `mftbu` |
| Atomic add, compare and swap | `__sync_fetch_and_add()`, `__sync_bool_compare_and_swap()`: the loop with `lwarx` and `stwcx.` and its barriers. For locks: [Synchronization](../03_exec/synchronization.md) |
| Rounding mode, FPU status | [Floating Point and Vectors](floating_point_and_vectors.md) |
| Cache instructions, `sync`, `eieio`, device registers, carry chains | inline assembly |
| More than about ten instructions | a separate `.s` file with a normal function |

The first five rows were checked in the output of GCC 11.5.0 `[RE]`. A builtin is better than an assembly statement, because the compiler can schedule it, combine it and calculate it at compile time.

### The Contract

```text
__asm__ volatile ( "template" : outputs : inputs : clobbers );
```

GCC does not read the template. It believes the three lists. Everything the statement does and the lists do not say is an error that appears when the compiler happens to use the register.

| Constraint | Meaning on PowerPC |
|---|---|
| `r` | general register, **including `r0`** |
| `b` | general register except `r0`: for `rA` of `addi`, loads, stores, cache instructions |
| `f`, `d` | floating-point register |
| `m` | memory operand; print with `%U0%X0` behind the mnemonic to allow all address forms |
| `Z` | memory operand for an indexed instruction; print with `%y0` |
| `I`, `K` | constant for a signed, unsigned 16-bit immediate |
| `=` `+` `&` | written only; read and written; written **before all inputs were read** |

| Clobber | Needed when the template contains |
|---|---|
| `"cr0"` | any instruction with a dot, `cmpwi` without a field, `stwcx.` |
| `"cr7"` etc. | compares into that field |
| `"ctr"` | `mtctr`, `bdnz` |
| `"xer"` | `addic`, `addc`, `adde`, `srawi`, `subfic` |
| `"memory"` | writes, or reads, of memory that no operand names; every barrier |
| `"lr"` | `bl` – but do not call from inline assembly, see [Pitfalls](#pitfalls) |

`volatile` says "do not remove and do not move out of loops". It does not say "touches memory".

### What Happens Without It

For each kind of mistake 300 random functions were generated twice, once with the correct lists and once with the mistake. Both versions ran with eight sets of arguments, and the results were compared `[Live]`:

| Mistake | Wrong functions of 300 |
|---|---|
| Clobber `"cr0"` missing with `andi.` | 144 |
| `&` missing in a two-instruction template | 45 |
| `"r"` instead of `"b"` for `rA` | 4 |
| Clobber `"xer"` missing with `addic` | 0 |

The generator placed the statement between two uses of the same comparison, so the first number is high on purpose. The point is the third and the fourth row. A mistake that shows in 1% of the functions passes every test of the function in which you made it, and shows after an unrelated change. The zero in the last row is luck with this compiler, not a permission: GCC 11.5.0 kept each carry pair together.

### Example

Complete, run with the same output on the emulated X5000, Pegasos II and Sam460ex (54.30) and on an emulated Classic system `[Live]`:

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
- Labels are numbers, `1:` and `1b`. A named label appears twice when the function is inlined twice, and the assembler stops.
- Nothing between `addic` and `addze` changes the carry: `lwzu` and `bdnz` do not touch `XER`.

---

## Optional Instructions

The common part of the instruction set, everything in the tables above, exists in every CPU that runs OS 4, with one exception: the A1222 has no FPU instructions ([SPE](floating_point_and_vectors.md#spe-the-a1222)). The rest needs a decision at run time, see [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md).

| Instruction | e5500 `[Manual]` | Remark |
|---|---|---|
| `isel` | yes | the assembler rejects it for the 603, 604, 750, 7450 and accepts it for 440, 464, 476, e500, e500mc, e5500 |
| `popcntw`, `cmpb`, `prtyw` | yes | rejected for 60x, 7xx, 74xx, 440, e500 |
| `mulld`, `ld`, `std`, `ldbrx` | yes | 64 bits wide: **do not use on OS 4**, the upper halves are lost ([details](../01_hardware/powerpc_for_os4.md#64-bit-cores-in-a-32-bit-system)) |
| `lswi`, `stswi` | **no** | exec completes them in software |
| `fsqrt`, `fre`, `frim`, `frin`, `frip`, `friz` | **no** | illegal instruction, see [Floating Point and Vectors](floating_point_and_vectors.md) |
| `eieio`, `mbar` | yes, the same encoding | the assembler accepts one name or the other, depending on `-m` |

"The assembler" is `ppc-amigaos-as` with the matching `-m` option `[RE]`. **Acceptance proves nothing about the chip.** The same assembler takes `fsqrt` with `-me5500`, although the manual of the core lists it as unsupported (Table 3-1). Only a rejection is a useful hint.

---

## Pitfalls

### Assembly That Calls a Function

```c fragment
/* Wrong, even with a complete list */
__asm__ volatile ("bl other" : : : "lr", "ctr", "memory", "r0", "r3" /* ... */);
```

`"lr"` makes GCC save the link register. But GCC still believes that the function calls nobody, so it creates no stack frame. The generated code was `mflr r0`, `stw r0,4(r1)`, `bl other` `[RE]`. The called function stores *its* return address into 4(`r1`) as well, the same longword. After the return, `lwz r0,4(r1)` loads the address behind the `bl`, and `blr` jumps there again, for ever. Call functions from C.

### Pushing Something on the Stack

There is no `-(sp)`. Below `r1` nothing is reserved, and at 0(`r1`) and 4(`r1`) are the back chain and the slot for a return address. Declare a local array and pass it as an `"m"` operand.

### A Condition as Output

```c fragment
/* Compiles without a warning, returns nonsense */
__asm__ ("cmpwi %1,3" : "=@cceq" (equal) : "r" (a));
```

This is the syntax for flag outputs on x86 and Arm. GCC 11.5.0 for AmigaOS accepts it and reads the letters as constraints: `c` is the count register. The generated code is `cmpwi r3,3` and `mfctr r3` `[RE]`. In a test both 3 and 4 gave 0x01843E8C, the address of the exec method that had been called last `[Live]`. Turn the condition into a number inside the template, as `is_zero()` does, or compare in C.

### Device Registers With a Plain Pointer

`volatile` in C keeps the number and the order of the accesses in the *instruction stream*. The CPU may still perform them in another order. Device access needs `eieio` or `sync` as well; working functions are in [PCI Drivers](../14_driver_development/pci_drivers.md).

### Reading `subf` Backwards

`subf r3,r4,r5` is `r5 - r4`: "subtract from". objdump also prints `subf`, never the more natural `sub r3,r5,r4`. The same holds for `subfc`, `subfe` and `subfic r3,r4,10`, which is `10 - r4`.

### Inventing a No-Operation

Write `nop`, which is `ori r0,r0,0`. Other instructions without a visible effect can be hints to the processor and make the program slower `[Manual]` (EREF 2.0, §4.5.2.1).

---

## What a 68k Programmer Will Get Wrong

- **Flags after a load.** `lwz` sets none. Write `cmpwi` or use a dot form.
- **Sizes.** Registers are always used as 32 bits in user code; the size belongs to loads and stores.
- **`r0`** is no base register. `r1`, `r2` and `r13` are taken.
- **`A6`.** There is no library base register. A method gets its interface as the first argument in `r3`.
- **The stack.** `bl` does not push anything. A function without calls may never touch the stack.
- **Self-modifying code** needs a cache flush; see [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md#caches).

## What Is Not Known

- Which compiler version built each system module; the frequency table mixes them.
- Timing. All run-time tests here ran in an emulator and compared results, not speed.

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
