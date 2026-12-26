[← Home](../README.md) · [PowerPC](README.md)

# Floating Point and Vectors — FPU, AltiVec, SPE, and the Choice at Run Time

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE on all PowerPC models; compiler output is from GCC 11.5.0

## Overview

*Floating point* is calculation with numbers such as 0.1 or 6.02e23, which C calls `float` and `double`. Most PowerPC machines do it in a separate unit of the processor, the FPU, with 32 registers of its own. A *vector unit* applies one instruction to several numbers at once, for example to four `float` values; on PowerPC it is called AltiVec, and only some AmigaOS 4 machines have it.

If you write C and only need correct results, you need to know very little: the compiler does the work, and one program runs on every machine with an FPU. This article is for the next step: when you change the rounding mode, need reproducible results, want to use AltiVec without excluding other machines, write assembly, or have to support the A1222, which has neither `f` registers nor AltiVec.

Three effects are worth knowing from the start. They come from the compiler, the vector unit and the kernel:

- GCC fuses a multiplication and an addition into one instruction, and a C expression gives [another result](#fused-operations) than on a CPU without it.
- A vector register can lose its value at a task switch, because a bit in the register [`VRSAVE`](#vrsave-is-not-optional) was not set.
- A program switches the rounding mode to "toward zero" and starts a new process. The new process, which never asked for anything, may now round toward zero as well. In our test this happened to 22 of 40 children, because the kernel [does not initialize](#the-kernel-and-the-fpu-registers) the floating-point registers of a new task.[^child]

The survey of machines is in [PowerPC for AmigaOS 4](powerpc_for_os4.md), argument passing in [PowerPC ABI](../04_executables/ppc_abi.md). Bit numbers count from the most significant bit, 0 to 31; EREF 2.0 writes the bits of the status register as 32 to 63.

---

## Basic Use

Ordinary code needs no preparation. Before you call a function that contains AltiVec instructions, ask whether the machine has the unit:

```c fragment
uint32 vector = VECTORTYPE_NONE;

IExec->GetCPUInfoTags(GCIT_VectorUnit, &vector, TAG_DONE);
if (vector == VECTORTYPE_ALTIVEC)
    axpy_altivec(y, x, 0.5f, n);    /* in a file of its own, see "Building It" */
else
    axpy_scalar(y, x, 0.5f, n);     /* plain C, runs everywhere */
```

### Which Unit for Which Data

```mermaid
flowchart TD
    A["Inner loop with float data"] --> B{"GCIT_VectorUnit =<br/>VECTORTYPE_ALTIVEC?"}
    B -->|yes| V["AltiVec file"]
    B -->|no| C{"GCIT_Family =<br/>CPUFAMILY_E500?"}
    C -->|yes| I["Integer version<br/>or a library with SPE code"]
    C -->|no| F["Scalar FPU version<br/>with fmadd"]
```

| Data | X1000, G4 | X5000, Sam, G3 | A1222 |
|---|---|---|---|
| `float` arrays, pixels, audio | AltiVec | scalar with fused operations, unrolled | integer, SPE inside a library |
| `double` | scalar FPU | scalar FPU | avoid in loops |
| Triangles, scaling, blending | the graphics card on all: [Compositing](../06_graphics/compositing.md), [Warp3D Nova](../07_3d/warp3d_nova.md) | | |

---

## Which Machine Has Which Unit

The three newest native machines divide here: the X1000 has vectors, the X5000 has none, and the A1222 has something different from both.[^machines]

| Machine | CPU family | Scalar floating point | Vector unit |
|---|---|---|---|
| AmigaOne X5000 | e5500 | FPU, some instructions missing | none |
| AmigaOne X1000 | PA6T | FPU | AltiVec-compatible |
| AmigaOne XE, Pegasos II with G4 | 74xx | FPU | AltiVec |
| AmigaOne SE, XE, Micro-A1, Pegasos II with G3 | 750 | FPU | none |
| Sam440ep, Sam460ex, AmigaOne 500 | 440EP, 460EX | FPU | none |
| A1222 | e500v2 | **no FPU**; SPE calculates in the general registers | SPE: two `float` per register |
| Classic with BlizzardPPC, CyberStormPPC | 603e, 604e | FPU | none |

What an operation costs on each core is in [Cores Compared](cores_compared.md).

The registers of the three units differ as much as their instructions:

<img src="assets/fpu_altivec_spe_registers.svg" width="1000" alt="Register widths to scale: an FPU register of 64 bits that always holds a double; an AltiVec register of 128 bits divided into 4 float, 4 longwords, 8 halfwords or 16 bytes; VRSAVE with one bit per vector register; a general register of the e500v2 with 64 bits for SPE instructions, holding one double or two float, of which normal instructions see the lower 32 bits">

*An FPU register holds one number, an AltiVec register up to sixteen, and SPE has no registers of its own: it widens the general ones. The sections [The FPU](#the-fpu), [AltiVec](#altivec) and [SPE](#spe-the-a1222) explain each row.*

### What a Program Can Ask

For AltiVec there is a proper question, `GCIT_VectorUnit` = `VECTORTYPE_ALTIVEC`. Ask for the unit and never for the family 74xx, because the X1000 is of another family; its kernel appears to report the unit too, which was read in its code and not seen on a running machine. If the tag does not say `VECTORTYPE_ALTIVEC`, take the scalar path. Do not add a second test for the family of the PA6T as a fallback: a machine that has the unit and does not report it only runs the slower, correct code.

There is no tag for a normal FPU. `GCIT_Family` = `CPUFAMILY_E500` should mean that there is none: it is the family of the A1222, while the X5000 has `CPUFAMILY_E5500`. For optional FPU instructions there is no tag either, so leave them out.

These are the answers of four systems:[^ask]

| Machine, exec | Model string | `GCIT_VectorUnit` | `GCIT_Extensions` |
|---|---|---|---|
| X5000, 54.30 | `Freescale P50XX (E5500 core)` | 0 | empty |
| Pegasos II with G4, 54.30 | `Motorola MPC 7447/7457 Apollo` | 1 | `performancemonitor altivec` |
| Sam460ex, 54.30 | `AMCC PPC460EX` | 0 | empty |
| Classic with 604e, 53.70 | `604e` | 0 | `performancemonitor` |

---

## The FPU

### One Register Format

Each of the 32 registers `f0` to `f31` holds a 64-bit `double`, always. `lfs` expands a `float` on loading, `stfs` shortens it on storing. Precision is a property of the *instruction*:[^format]

| Instruction | 2^24 + 1 | Rounding |
|---|---|---|
| `fadd` | 16777217 | to 53 bits |
| `fadds` | 16777216 | to 24 bits, once |

`fadds` rounds the exact result directly to `float`; it is not an `fadd` with a second rounding. GCC selects it when all operands are `float`. A constant without `f` changes that: `a * 1.1` for a `float a` becomes `fmul` and `frsp`, `a * 1.1f` becomes one `fmuls`.

The classic FPU has no instruction that copies a general register to an `f` register, so conversions between integer and floating point go through memory:

| C | Generated code |
|---|---|
| `(int)d` | `fctiwz`, `stfd` to the stack, `lwz` of the lower half |
| `(double)i` | build the bit pattern 0x43300000_xxxxxxxx on the stack, `lfd`, `fsub` of a constant |
| `(unsigned)d` | a compare with 2^31 and two paths |

Store and load follow each other on the same address. In an inner loop such a conversion probably costs more than the calculation; keep the counter in the type you calculate with.

### The Status and Control Register, FPSCR

Rounding, flags and exceptions are controlled by one register, the *Floating-Point Status and Control Register*:[^fpscr]

```text
bit  0   1   2   3   4   5   6   7 ... 12   13  14  15 ... 19   21..23   24  25  26  27  28   29   30 31
    ┌───┬───┬───┬───┬───┬───┬───┬──────────┬───┬───┬───────────┬────────┬───┬───┬───┬───┬───┬────┬──────┐
    │FX │FEX│VX │OX │UX │ZX │XX │ VX...    │FR │FI │ class     │ VX...  │VE │OE │UE │ZE │XE │ NI │  RN  │
    └───┴───┴───┴───┴───┴───┴───┴──────────┴───┴───┴───────────┴────────┴───┴───┴───┴───┴───┴────┴──────┘
     sticky flags: invalid VX, overflow OX,  of the last         enable bits for exceptions   │  rounding
     underflow UX, zero divide ZX,           result                                  non-IEEE ┘  mode
     inexact XX
```

`mffs f0` reads it into an `f` register, `mtfsf 0xff,f0` writes it. Each FPSCR instruction waits for all floating-point instructions before it and holds back those behind it, and on the e5500 `mtfsf` alone takes 7 cycles. Changing the mode for a single operation is therefore expensive.

### Rounding

With `RN` set directly in front of the instruction, the last four hexadecimal digits of 1/3, which is 0x3FD55555_55555555 (with the sign bit for −1/3), come out like this:[^rounding]

| RN | Mode | 1/3 | −1/3 | `fctiw` of 2.5 | 1 − 1 |
|---|---|---|---|---|---|
| 0 | nearest, ties to even | ...5555 | ...5555 | 2 | +0 |
| 1 | toward zero | ...5555 | ...5555 | 2 | +0 |
| 2 | toward +∞ | ...55**56** | ...5555 | 3 | +0 |
| 3 | toward −∞ | ...5555 | ...55**56** | 2 | **−0** |

The mode acts on every arithmetic instruction, also inside library functions that expect mode 0. `(int)d` is safe from it: it uses `fctiwz`, the variant with "z", and always cuts. `rint()` follows the mode. newlib has no `fenv.h`, though clib2 and clib4 do, so with newlib you need inline assembly, as in the [example](#complete-example-rounding-mode-and-run-time-choice).

### NaN, Infinity, and Conversion to Integers

| Operation | Result | FPSCR flag |
|---|---|---|
| 1 / 0 | +∞ | ZX |
| 0 / 0, ∞ − ∞ | NaN 0x7FF80000_00000000 | VX with the reason |
| 1e308 · 1e308 | +∞; in mode 1 the largest finite number | OX, XX |
| signaling NaN + 1 | the same NaN with the "quiet" bit set | VX |
| quiet NaN + 1 | the operand, sign and payload kept | none |
| `(int)` of NaN | 0x80000000 | VX |
| `(int)1e10`, `(int)-1e10` | 0x7FFFFFFF, 0x80000000 | VX |
| `fcmpu` with NaN | "unordered": LT, GT and EQ are all 0 | none |
| `fsel` with NaN in the test | the *second* alternative | none |

A NaN keeps the bits of the operand that brought it in, so a self-made payload can mark its origin through a chain of additions. Converting a number that is too large saturates; the C standard calls the result undefined, so test the range first and do not rely on it. And `a > b ? a : b` returns `b` if one of them is a NaN: GCC compiles it to `fcmpu` and one branch, so the result depends on the order of the operands.[^nan]

### Exceptions Do Not Interrupt a Program

A division by zero never stops a program. It gives infinity, and the flag `ZX` stays set until you clear it. Whether an enabled exception (`VE`, `ZE`, ...) becomes a trap depends on two bits in the machine state register, `FE0` and `FE1`. In a task both are 0, the "ignore exceptions mode", and a program cannot change these bits in user mode.[^noexc]

You can use this. To check a calculation, clear the flags before it and read them **once** after it, which is much cheaper than testing each operand.

Do not set the enable bits, though. They bring no trap, but the architecture then leaves the target register of an invalid operation or a division by zero *unchanged*: the program goes on with an old value. With `OE` an overflow delivers a number with a shifted exponent instead of ∞. The emulator does not reproduce this; with `VE` set it still delivered the NaN.

A [trap handler](../03_exec/interrupts_and_exceptions.md#traps) for floating-point errors is not called under these conditions. Code in supervisor mode, or a trap handler that changes the saved MSR, can set `FE0` and `FE1`; see [Exceptions and Privilege](exceptions_and_privilege.md).

### Denormalized Numbers

Numbers below 2^−1022 lose precision step by step instead of becoming 0. 1e-160 · 1e-160 gives the denormalized 9.99989e-321 with the flags `UX` and `XX`. On the e5500 a denormalized operand delays the instruction by 4 cycles, two by 5. The bit `NI` makes this core replace denormalized operands and results by 0 with the same sign. Its effect differs between implementations, and the emulator ignores it, so code that depends on it cannot be tested there. Leave it 0 unless a measurement on the board shows a reason.[^ni]

---

## Fused Operations

`fmadd f1,f2,f3,f4` calculates f2 · f3 + f4 with **one** rounding at the end. All 106 bits of the product enter the addition. The family has eight members: `fmadd`, `fmsub`, `fnmadd`, `fnmsub` and the `s` forms.

GCC uses them without being asked, from `-O2` on and with `-Os`; with `-O1` it does not:

```c
double cross(double a, double b, double c, double d)
{
    return a * b - c * d;
}
```

```asm
fmul    f3,f3,f4        # c*d, rounded
fmsub   f1,f1,f2,f3     # a*b exact, minus the rounded c*d
```

With a = d = 1.1 and b = c = 3.3 the mathematical result is 0. Compiled with `-O2`, the function returned 2.04e-16. With both products rounded first the result is 0. Neither compiler nor CPU is wrong: the fused form is more exact, and shows the rounding error of the other product.[^fused]

But `if (a*b - c*d == 0)` fails, and so can `sqrt(x*x - y*y)` for `x == y`: the argument may be a tiny negative number, and `sqrt()` of it is NaN. Results differ from the 68k, from x86 without FMA, and between `-O1` and `-O2` of the same compiler. A checksum over floating-point results is not portable.

| Option of GCC 11.5.0, with `-O2` | `a*b - c*d` |
|---|---|
| default (`-std=gnu..`) | fused |
| `-ffp-contract=off` | separate |
| `-std=c99` and other strict standards | separate |

Use `-ffp-contract=off` for the files where reproducible results matter, and leave the default, which fuses, for all others. Where you *want* the exact product, call `fma()` of newlib, which is really fused: `fma(x, x, -(x*x))` gave −8.3e-19 for x = 0.1, the rounding error of the product.

### Instructions That Are Missing on the e5500

The e5500 has no `fsqrt`, `fre`, `frsqrtes`, `fcpsgn`, `frim`, `frin`, `frip`, `friz`, and no conversion to unsigned integers. It has `fsel`, and the estimates `fres` and `frsqrte`. GCC knows this and calls the library: `sqrt()` and `floor()` were function calls for every tested `-mcpu`, also with `-ffast-math`. The architecture promises little for the estimates, a relative error of at most 1/256 for `fres` and 1/32 for `frsqrte`, and a core may be better; refine them with Newton steps, and never store the raw value in a file or compare it between machines.

---

## The Kernel and the FPU Registers

The registers `f0` to `f31` and FPSCR are 264 bytes. The kernel saves them only for tasks that use them; where this stands in the whole sequence of a switch is in [What a Task Switch Saves and Restores](../03_exec/tasks_and_scheduling.md#what-a-task-switch-saves-and-restores):[^lazy]

```mermaid
sequenceDiagram
    participant T as New task
    participant C as CPU
    participant K as Kernel
    T->>C: first floating-point instruction
    Note over C: MSR bit FP is 0
    C->>K: exception 0x800, FPU unavailable
    K->>C: set FP in the saved MSR, return
    Note over K: six instructions,<br/>no register is loaded
    C->>T: the same instruction runs, with old register contents
    Note over T,K: from now on every switch saves and restores f0-f31 and FPSCR
```

The vector is described in [Exceptions and Privilege](exceptions_and_privilege.md#fpu-and-altivec-off-until-used). Once a task uses the FPU, its mode is private. A parent in mode 2 and a child in mode 1 ran side by side for 20 ticks, and each found its own mode at every check.

What the kernel leaves open is the start. It does not initialize the floating-point registers of a new task. It only switches the unit on when the task uses it first, and whatever the last user left is still there. The numbers for the test from the Overview, 40 new processes for each mode; as many as inherited the mode also found their parent's private value in register `f14`:

| Mode set by the parent | Child saw the parent's `f14` | Child rounded in that mode |
|---|---|---|
| 1 | 22 of 40 | 22 |
| 2 | 23 of 40 | 23 |
| 3 | 26 of 40 | 26 |

In the other cases another task had probably used the FPU in between, so the numbers depend on the load of the system. On the Pegasos II and Sam460ex the picture is the same, with 17 to 24 of 40 children, and the code of the handler does the same in all the kernels for the X5000, X1000, AmigaOne, Pegasos II, Sam440 and Sam460.[^inherit]

**Classic is different, and no better.** There a new task has the FPU from the first instruction. Its first registers come from the memory of the new context, which nobody clears. Of 200 new processes 195 started with zeros and 5 with random contents, for example FPSCR 0x7E80875E; none had the values of its parent. A random FPSCR can contain any rounding mode and set enable bits.[^classicfpu]

**So a program that depends on the rounding mode sets it at the start of each of its processes.** That is a complete protection for this program. To be fair to others, a program that changes the mode restores it as soon as the calculation is done, in any case before it waits, calls foreign code or creates a process. This only makes the window small: if the task is interrupted in between, a new process can still inherit the mode.

Interrupt code must not use floating point at all. The registers of the interrupted task are saved only sometimes; see [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md#writing-an-interrupt-server).

---

## Complete Example: Rounding Mode and Run-Time Choice

```c
#include <exec/exectags.h>
#include <proto/exec.h>

#include <stdio.h>

/* ---- rounding mode ---------------------------------------------------- */

enum { ROUND_NEAREST = 0, ROUND_ZERO = 1, ROUND_UP = 2, ROUND_DOWN = 3 };

/* Writes the whole FPSCR: the mode, no enabled exceptions, flags cleared.
   Returns the old one. */
static inline double fpu_begin(uint32 mode)
{
    union { uint64 u; double d; } v = { mode };
    double old;

    __asm__ volatile ("mffs %0" : "=d" (old));
    __asm__ volatile ("mtfsf 0xff,%0" : : "d" (v.d) : "cr1");
    return old;
}

static inline void fpu_end(double old)
{
    __asm__ volatile ("mtfsf 0xff,%0" : : "d" (old) : "cr1");
}

/* Emits no instruction. A value that passes through cannot be calculated
   earlier (inputs) or later (results) than this point. */
#define FP_FENCE(x) __asm__ volatile ("" : "+d" (x))

static double divide(double a, double b, uint32 mode)
{
    double old = fpu_begin(mode), r;

    FP_FENCE(a);
    FP_FENCE(b);
    r = a / b;
    FP_FENCE(r);
    fpu_end(old);
    return r;
}

/* ---- run-time choice -------------------------------------------------- */

typedef void (*AxpyFunc)(float *y, const float *x, float a, uint32 n);

static void axpy_scalar(float *y, const float *x, float a, uint32 n)
{
    for (uint32 i = 0; i < n; i++)
        y[i] += a * x[i];
}

/* In axpy_altivec.c, compiled with -maltivec. NULL in builds
   without that file. */
static AxpyFunc axpy_altivec = NULL;

int main(void)
{
    uint32 vector = VECTORTYPE_NONE;
    static float x[8] __attribute__((aligned(16))) = { 1, 2, 3, 4, 5, 6, 7, 8 };
    static float y[8] __attribute__((aligned(16)));
    static const char *name[4] = { "nearest", "zero", "up", "down" };
    AxpyFunc axpy = axpy_scalar;

    for (uint32 m = 0; m < 4; m++) {
        union { double d; uint64 u; } r = { divide(1.0, 3.0, m) };
        printf("1/3 %-8s 0x%016llx\n", name[m], r.u);
    }

    IExec->GetCPUInfoTags(GCIT_VectorUnit, &vector, TAG_DONE);
    if (vector == VECTORTYPE_ALTIVEC && axpy_altivec != NULL)
        axpy = axpy_altivec;
    axpy(y, x, 0.5f, 8);
    printf("%s: %g %g ... %g\n",
           axpy == axpy_altivec ? "AltiVec" : "scalar", y[0], y[1], y[7]);
    return 0;
}
```

```text
1/3 nearest  0x3fd5555555555555
1/3 zero     0x3fd5555555555555
1/3 up       0x3fd5555555555556
1/3 down     0x3fd5555555555555
scalar: 0.5 1 ... 4
```

The output is the same on all four kinds of machine we could run it on. Replace the `NULL` pointer by the prototype of the function above when you link the AltiVec file. Writing the whole FPSCR in `fpu_begin()` also clears the flags, so a `mffs` before `fpu_end()` would show what happened in between.[^example]

---

## AltiVec

AltiVec adds 32 registers of 128 bits, `v0` to `v31`, separate from the FPU. One instruction works on 4 `float`, 4 longwords, 8 halfwords or 16 bytes. There is **no `double`**. The strongest instruction is `vperm`, which picks 16 arbitrary bytes out of two registers.[^altivec]

Somebody who comes from the FPU stumbles over four things. `lvx` and `stvx` clear the lower four address bits, so an unaligned address raises no exception and loads *other* data; align with `AVT_Alignment`, or load twice and combine with `vec_lvsl()` and `vec_perm()`. There is no path to `r` or `f` registers, and scalars enter and leave through memory. `vmaddfp` exists, a plain vector multiplication does not: GCC multiplies by adding a vector of −0.0. For 1/x and 1/√x there are only estimates, which you must refine.

In the system itself, `graphics.library` uses the unit most: 835 `lvx`, 690 `stvx`, 583 `vperm`, and 367 data stream instructions (`dst` family) for prefetching. `minigl.library` uses it for matrix and vertex work. newlib contains 24 vector instructions, all of them saving and restoring registers in the code of `setjmp()` and `longjmp()`. If you count for yourself, use `objdump -M 7450`: without the option the tool shows part of the AltiVec instructions as SPE instructions (`ev...`), because both use primary opcode 4.

### Building It

```c fragment
/* axpy_altivec.c: not compiled by the gate, because it needs its own options:
   ppc-amigaos-gcc -O2 -maltivec -c axpy_altivec.c */
#include <altivec.h>
#include <exec/types.h>

/* y[i] += a * x[i]; x and y aligned to 16 bytes, n a multiple of 4 */
void axpy_altivec(float *y, const float *x, float a, uint32 n)
{
    vector float va = vec_splats(a);

    for (uint32 i = 0; i < n; i += 4)
        vec_st(vec_madd(va, vec_ld(0, x + i), vec_ld(0, y + i)), 0, y + i);
}
```

The loop is `lvx`, `lvx`, `vmaddfp`, `stvx` and the loop control; the frame contains `mfvrsave` and `mtvrsave`.[^axpy]

#### Which Options Give What

Three spellings occur in this base and elsewhere. With GCC 11.5.0 of the SDK they differ less than their names suggest:[^altiopts]

| Options | Vector instructions for `<altivec.h>` code | Vectors made from plain C loops | `VRSAVE` maintained |
|---|---|---|---|
| `-O2 -maltivec` | yes | no | yes |
| `-O2 -maltivec -mabi=altivec` | yes; the output was identical to the line above | no | yes |
| `-O2 -mcpu=7450` | yes | no | yes |
| `-O3 -mcpu=7450`, or `-O3 -maltivec` | yes | **yes** | yes |

`-maltivec` allows the instructions and the `vector` types. `-mabi=altivec` asks for the calling convention that passes vectors in vector registers. With this compiler it is redundant: `-maltivec` switches it on together with the maintenance of `VRSAVE`, and the output for a function with a vector argument was the same with and without it. The rest of this base therefore writes `-maltivec` alone. `-mcpu=7450` switches AltiVec on as part of the CPU and also orders instructions for the G4. `-O3` adds the vectorizer, which then turns ordinary loops of the same file into vector code.

**The recipe of this base: one file for the vector code, compiled with `-O2 -maltivec`.** Write the loops with `<altivec.h>`; the makefile rule for such a file is in [Building Projects](../12_toolchain/building_projects.md#one-file-with-altivec). If you would rather let the compiler vectorize plain C, compile that one file with `-O3 -mcpu=7450`; it is as safe for `VRSAVE`, but check the output, because the vectorizer decides loop by loop.

**A separate file is necessary.** `__attribute__((target("altivec")))` on one function stops with "target attribute or pragma changes AltiVec ABI" in GCC 11.5.0. And with `-maltivec` for the whole program the compiler may use vectors anywhere, before your check has run.

### VRSAVE Is Not Optional

`VRSAVE` is a 32-bit register with one bit for each vector register; the bit for `v0` is the most significant. Linux and AIX ignore it, and the AIX documentation forbids programs to touch it. **The OS 4 kernel uses it.** The exception entry of the AmigaOne and X1000 kernels reads `VRSAVE` and tests bit after bit; only registers whose bit is set are stored:[^vrsave]

```asm
mfvrsave r5              # AmigaOne kernel 54.30, 0x01007574
stw      r5,960(r1)
addi     r20,r1,448      # vr[] in the ExceptionContext
clrrwi.  r0,r5,31        # bit 0: v0 in use?
beq      1f
li       r21,0
stvx     v0,r21,r20
1:                       # the same for v1 to v31
```

A program that uses `v5` without setting bit 5 works until an interrupt switches to another task that uses `v5` too. Then it calculates with foreign data. Two processes tried it with `v20`, each comparing its own value in a loop while the other one ran:

| Bit for `v20` in `VRSAVE` | Wrong values |
|---|---|
| set in both processes | none |
| not set in the child | the child lost its value 2 times |
| not set in the parent | the parent lost its value 3 times |

The program that forgets the bit damages only itself. One loss, step by step:

```mermaid
sequenceDiagram
    participant A as Process A,<br/>bit for v20 not set
    participant K as Kernel
    participant B as Process B,<br/>bit for v20 set
    Note over A: loads v20<br/>with its value
    A->>K: interrupt, task switch
    Note over K: VRSAVE of A: bit clear,<br/>v20 is not stored
    K->>B: B runs
    Note over B: writes its own v20
    B->>K: interrupt, task switch
    Note over K: VRSAVE of B: bit set,<br/>v20 is stored
    K->>A: A runs again
    Note over A: calculates with<br/>the v20 of B
    Note over K,B: B loses nothing,<br/>its v20 is loaded again
```

With the bit set in A too, its `v20` is stored and loaded again like that of B. The losses are few because the value can only change at a task switch, and that is the danger: such an error passes a short test.

With `-maltivec` GCC maintains `VRSAVE` at the start and end of each function, and you have nothing to do. The same holds for the other ways to get vector code out of this compiler, `-mcpu=7450` and the redundant pair `-maltivec -mabi=altivec`, see [Which Options Give What](#which-options-give-what). Hand-written assembly, and objects or tables of instructions taken **from Linux sources**, usually do not. Add `mfvrsave`, `oris`/`ori`, `mtvrsave` and the restore.

The unit is enabled lazily like the FPU. Here the handler does load something: it sets `VSCR` to 0. That is the "Java" mode, which respects denormalized numbers and can cause an extra exception for them; the mode without them is faster and less exact. The vector registers themselves are not cleared: all of 40 new processes on the Pegasos II found the parent's value in `v20`.[^vscr]

---

## SPE: the A1222

The e500v2 core has neither `f` nor `v` registers. Its general registers are 64 bits wide for SPE instructions, and normal instructions see the lower 32 bits. `efdadd r3,r3,r4` adds two `double` values in `r3` and `r4`; `efsadd` adds `float`, `evfsadd` two pairs of them.

**It is not the same arithmetic.** SPE operations never produce infinity, NaN or denormalized numbers in hardware. With the SPE exceptions disabled, an overflow gives the largest finite number, an underflow gives 0, and an infinity, NaN or denormalized number as *input* gives a default result. Results as in IEEE 754 need exception handlers in software. Which of these modes OS 4 selects is not known here.[^spe]

**And it is not the same ABI.** FE Update 3 contains three builds of newlib 53.87 with the same version number, and one of them is for the A1222 only. The instructions in the files show how different it is:[^newlib]

| Instructions | normal build | A1222 build |
|---|---|---|
| FPU arithmetic (`fadd`, `fmul`, `fdiv`, `fmadd`, ...) | 3010 | 0 |
| FPU loads and stores | 6339 | 0 |
| SPE scalar (`efs...`, `efd...`) | 0 | 5269 |
| SPE vector, load and store (`ev...`) | 0 | 6621 |

A normal program passes `x` for `sin(x)` in `f1`, which does not exist. The library therefore has a small stub in front of each such function. This one belongs to a function with a `float` argument and a `float` result, so it also converts between the `double` format of `f1` and `float`:

```asm
mr       r12,r1
mflr     r0
clrrwi   r1,r1,4          # align the stack to 16 bytes
stwu     r12,-16(r1)
stw      r0,4(r12)        # return address
mfsprg   r12,7            # pointer to a register block
evldd    r3,176(r12)      # the emulated f1
efscfd   r3,r3            # double to float
bl       function
mfsprg   r12,7
efdcfs   r3,r3            # float to double
evstdd   r3,176(r12)      # result back into the emulated f1
lwz      r1,0(r1)         # then restore LR and return
```

Offset 176 is where `f1` lies in `struct ExceptionContext` (`fpr[0]` at 168). So the "FPU" of an A1222 seems to be an array in memory, and special register `SPRG7`, readable in user mode, points to it.

```mermaid
flowchart LR
    P["Program compiled for the FPU"] -->|"fadd, fmul, lfd"| E["Emulation:<br/>replaced at load time<br/>by elf.library"]
    P -->|"sin(x), printf()"| S["Stub in newlib"]
    E --> B["Register block in memory:<br/>f0 to f31"]
    S --> B
    S --> N["newlib code<br/>with SPE instructions"]
```

The left half of the diagram is documented by the change log of FE Update 2 and was not verified here: elf.library 53.30 replaces FPU opcodes by code fragments when a program is loaded, exec 54.30 fixed a scheduler error that destroyed SPE registers at task switches, and newlib gained the native build. A second, slower emulator for programs that the replacement cannot handle is reported by [Intuition Base](https://intuitionbase.com/articles/a1222-plus-amiga-one-plus); the user selects it per program in the Compatibility preferences. We have not examined it, so the diagram leaves it out.[^a1222log]

**What the kernel saves of the SPE state is not known here.** No kernel for the A1222 was available, so the enable bit, the save area for the upper halves of the general registers and for the SPE status register, and the place of the register block behind `SPRG7` in a task were not examined. One thing follows from the header: `struct ExceptionContext` has 32-bit `gpr[]` and no field for upper halves, so the state cannot live in the public context as it is. Where it does live is open.

**No way to build SPE code was verified here.** The compiler of the current SDK, GCC 11.5.0, rejects `-mspe`, and with `-mcpu=8548` it still emits FPU instructions. The one published description, by the author of a Warp3D driver, uses a GCC between 5.4 and 7 with `-mspe -mcpu=8540 -mfloat-gprs=double -mabi=spe`, keeps every public function that takes `float` or `double` compiled for the normal ABI, compiles only the inner routines for SPE, and patches the generated assembly so that the stack is aligned to 16 bytes. It does not say where such a compiler for AmigaOS 4 can be obtained, and we have not built or run anything with it. The newlib of the system is the only SPE library that this base can name; whether any other math, mixer or matrix library has an SPE build is not known. Plan a port for the emulated FPU: one published comparison with the FPU of the Sam460LE gives 11% to 83% of its speed for the fast translator and around 1% for the slow emulator. Code with floating-point math in every inner loop is the worst case for it.[^speroute]

Advice for programs that shall run there:

- Put many operations behind one library call. `sin()` of the system's newlib, or a routine of a library built for the SPE, pays the stub once.
- Integers and fixed point cost nothing extra.
- Do not generate FPU code at run time without testing: a translator that works when a file is loaded should not be able to see it.
- Do not link objects with different conventions. The linker refuses it: "uses hard float, ... uses soft float". The same message appears for **`-mcpu=440`** and `-mcpu=464`: GCC takes these cores for CPUs without FPU and passes `double` in `r3` and `r4`. For the Sam machines use `-mcpu=440fp` or `464fp`.

---

## Best Practices

1. Ask for the vector unit, not for the CPU family, and always keep a scalar version.
2. Put AltiVec code into its own source file with `-maltivec`; compile everything else without.
3. Write constants for `float` code with `f`: `1.1f`.
4. Set the rounding mode at the start of a process that depends on it, and restore it right after use.
5. Compile code whose results must be reproducible with `-ffp-contract=off`.
6. Clear the flags before a calculation and read them once after it, instead of testing every operand.
7. Align vector data to 16 bytes, scalar data to its size.
8. Keep floating point out of interrupt code.
9. In hand-written vector code, save, set and restore `VRSAVE`.

---

## Pitfalls and Antipatterns

### 1. The Escaped Division: a Calculation Leaves Its Rounding Mode

```c fragment
/* Wrong: the division is not tied to the two assembly statements */
__asm__ volatile ("mtfsf 0xff,%0" : : "d" (mode));
r = a / b;
__asm__ volatile ("mtfsf 0xff,%0" : : "d" (nearest));
```

In a test with this code all four modes gave the same result for 1/3. GCC had moved the division behind the second statement; the same code in a small function compiles to `mtfsf`, `mtfsf`, `fdiv`. `volatile` keeps the *statements* in order, not the arithmetic between them. The empty statements `FP_FENCE()` in the example bind the operands and the result. `-frounding-math` does not help: the GCC manual calls it experimental and gives no guarantee, and the test compiled to the same wrong code with it.[^moved]

### 2. `float` at an Odd Address

`lfs` from an address that is no multiple of 4 raises an alignment exception on the e5500 and ends the program. The emulator hides it. Details: [Alignment](powerpc_for_os4.md#alignment).

```c fragment
f = *(float *)(bytes + 1);              /* wrong: the address is odd */
memcpy(&f, bytes + 1, sizeof(f));       /* right */
```

### 3. The Exact Comparison: `==` After a Refactoring

```c fragment
if (a * b - c * d == 0.0)                       /* wrong: one product is not rounded */
if (fabs(a * b - c * d) <= 1e-12 * fabs(a * b)) /* right: a tolerance that fits the data */
```

A value that stays in a register has the fused or `double` result; a value stored as `float` is rounded. Moving a line can change which one you compare. Compare with a tolerance, or compile the file with `-ffp-contract=off` and store explicitly.

### 4. The Silent NaN: `!(a < b)` Is Not `a >= b`

With a NaN both comparisons are false. A loop `while (error > limit)` ends at once when `error` becomes NaN, and looks successful. Test `if (!(error <= limit))` for the failure.

### 5. `-ffast-math` for Data That Must Survive

It allows GCC to assume that no NaN exists. `a / 3` became a multiplication by the rounded constant 1/3, whose last digit can differ. Use it for pictures, not for data that must survive.

### 6. Testing AltiVec Code on the X5000

It cannot run there: the first vector instruction is illegal. A handler for illegal instructions is no way to detect the unit either, because on the X5000 these handlers are [broken in 54.30 and 54.57](../03_exec/interrupts_and_exceptions.md#handlers-for-illegal-instructions-are-broken-in-5430-and-5457).

---

## Compared with Other Systems

| Subject[^compfpu] | AmigaOS 4 | AmigaOS 3.x | Linux on PowerPC | x86-64 | Where the comparison ends |
|---|---|---|---|---|---|
| Floating-point unit | in all machines but the A1222 | optional 68881, 68882, or in the full 68040 and 68060, not in the LC and EC types | depends on the core | always | |
| Access from a program | C, FPU registers in the ABI | `mathieee...` libraries, or code for the FPU | C | C | |
| Widest format in hardware | 64 bits | 80 bits | 64 bits; 128 bits with VSX on some server cores | 80 bits in the old x87 unit | |
| Vector unit | AltiVec on G4 and X1000 | none | AltiVec, VSX on newer server cores | SSE, AVX | AltiVec has no `double` |
| Saving vector registers | by the bits in `VRSAVE` | – | all, `VRSAVE` ignored | all | a forgotten bit does harm only here |
| FPU state of a new process | left over from an earlier user | – | copied by `fork()`, reset by `exec()` | on Linux the same | |

The 68881 calculates with 80 bits inside. On PowerPC `double` is the widest format, and `long double` is the same 64 bits ([types](../04_executables/ppc_abi.md#types)). `mathieeedoubbas.library` still exists for 68k programs; native code uses the C library.

Linux code ignores `VRSAVE`, and on OS 4 a forgotten bit loses a register. On x86, one register, `MXCSR`, sets the rounding of vector code. Here FPSCR rules the scalar unit and `VSCR` the vector unit; `VSCR` has no rounding field, so AltiVec always rounds to nearest.

---

## FAQ

**Is `float` faster than `double`?** On a 603e and a 750 some operations are, on an e5500 only the divide; see [Latencies](cores_compared.md#latencies). With AltiVec only `float` can be used at all.

**Why does the same program print a different last digit on another machine or at another optimization level?** Because of [fused operations](#fused-operations).

**Can I use AltiVec on the X5000?** No, the processor has no vector unit. See [Which Unit for Which Data](#which-unit-for-which-data).

**Does a program for the FPU run on an A1222?** Through emulation, which is slow, see [SPE](#spe-the-a1222).

---

## What Is Not Known

All runs were emulated, so nothing here says how fast any path is. `GCIT_VectorUnit` was not read on a running X1000 or A1222, and no kernel for the A1222 was available. Which optional instructions (`fsqrt`, `frim`) the PA6T has is open, for want of a manual with a list. No document says whether the start contents of the FPU registers were left undefined on purpose.

---

## References

- *EREF 2.0: A Programmer's Reference Manual for Freescale Power Architecture Processors*, Rev. 0: §2.3, §3.4 (registers, formats, rounding), §4.6.1.7 (exceptions)
- *e5500 Core Reference Manual*, Rev. 4: Table 3-1, §3.4.4 ([nxp.com](https://www.nxp.com/))
- *Signal Processing Engine (SPE) Programming Environments Manual*, Rev. 0, §3.3.1 ([copy](https://ftp.libre-soc.org/SPEPEM.pdf))
- IBM, [AIX vector programming](https://www.ibm.com/docs/en/ssw_aix_72/generalprogramming/vector_prog.html): `VRSAVE`, Java mode
- GCC: [mailing list on `lvx`](https://gcc.gnu.org/legacy-ml/gcc/2015-03/msg00140.html); [options for floating point](https://gcc.gnu.org/onlinedocs/gcc-11.5.0/gcc/Optimize-Options.html)
- SDK 54.25: `exec/exectags.h`, `exec/interrupts.h`; autodoc `exec.doc` (`GetCPUInfo`)
- Intuition Base, [A1222 Plus](https://intuitionbase.com/articles/a1222-plus-amiga-one-plus): the two FPU emulators in use
- FE Update 2 archive: kernels of seven machines, ChangeLog; FE Update 3 archive: newlib 53.87 in three builds, ChangeLog

## See Also

- [Instruction Set](instruction_set.md): condition register, inline assembly, optional instructions
- [Cores Compared](cores_compared.md): latencies of FPU and AltiVec
- [Performance](performance.md): why a loop waits for the FPU, and how to change it
- [Classic Amiga with a PowerPC Card](../01_hardware/classic/classic_powerpc.md): the machines with a 603e or 604e
- [Exceptions and Privilege](exceptions_and_privilege.md): the MSR and the vectors
- [PowerPC for AmigaOS 4](powerpc_for_os4.md): families, `GetCPUInfo()`, alignment
- [PowerPC ABI](../04_executables/ppc_abi.md): `f1` to `f8`, saved registers
- [Acceleration](../06_graphics/acceleration.md): AltiVec and DMA in graphics.library

[^child]: exec 54.30 on the emulated X5000. The Pegasos II and the Sam460ex, also emulated, behave the same.
[^machines]: Machines and families: [Hardware Platforms](../00_overview/hardware_platforms.md). Missing units of the e5500: e5500 Core Reference Manual Rev. 4, Table 3-1.
[^ask]: All four emulated. For the X1000 the kernel of FE Update 2 was read: it stores the value 1 beside the string `altivec` in its CPU description (0x0100C63C). The kernels for the AmigaOne and the Pegasos II have the string `performancemonitor altivec` for the G4 types. The meaning of the family is our conclusion.
[^format]: EREF 2.0, §3.4.3.5.1. The two sums were calculated on the emulated X5000; instructions for the C expressions from the output of the compiler.
[^fpscr]: Bits: EREF 2.0, Table 3-5. Serialization: e5500 Core Reference Manual Rev. 4, §3.4.4.1.5; cycles: Table 10-4 there.
[^rounding]: Measured on the emulated X5000. `fenv.h`: headers of the tool chain.
[^nan]: All rows of the table measured on the emulated X5000, in agreement with EREF 2.0, §3.4.3.2, §4.6.1.7.1 and the description of `fsel`.
[^noexc]: The register read 0x0002F030 in a task on the emulated X5000. The mode: EREF 2.0, Table 4-25; the effect of the enable bits: §4.6.1.7 and §4.6.1.7.3.
[^ni]: Result and flags from the emulated X5000. `NI`: e5500 Core Reference Manual Rev. 4, §2.5.2 and §3.4.4.1; the delay: Table 9-47, event 163, which counts it; EREF 2.0, Table 3-5.
[^fused]: The instruction: e5500 Core Reference Manual Rev. 4, §3.4.4.1.2. Options and generated code: GCC 11.5.0; results calculated on the emulated X5000. The missing instructions below: Table 3-1 of the same manual. Accuracy of the estimates: *EREF*, Rev. 1, descriptions of `fres` and `frsqrte`.
[^lazy]: A fresh process had the machine state 0x0002D030 (FP = 0, no `ECF_FPU` in `Context->Flags`), and 0x0002F030 after its first floating-point instruction. The handler in the stock kernel 54.30 for the X5000 is 0x01005058 to 0x0100506C: it sets bit 0x2000 in `SRR1` and returns. The save code tests the same bit and jumps over the 32 stores if it is 0 (0x010051A8).
[^inherit]: X5000: a second run gave 26, 31 and 27 of 40. Pegasos II 18 to 24, Sam460ex 17 to 21, all with 54.30 and emulated. The handler was compared in the kernels 53.89, FE Update 2 and FE Update 3 (54.57), stock and debug; the X1000 differs only in the return instruction `rfid`.
[^classicfpu]: Emulated Classic system with a 604e, exec 53.70; machine state of a new task 0x0000F070. With 53.89 and 54.57 in the same system 196 of 200 starts were clean, and a second start of 53.89 gave 200 clean ones. The code that creates a task allocates the context and sets its MSR, but writes neither the floating-point registers nor FPSCR: disassembly of 53.16, 53.70, 53.89 and 54.57.
[^altivec]: `lvx`: GCC mailing list, see References. Multiplication: compiler output. Counts: FE Update 2, `graphics.library` 54.248 and the other modules.
[^vrsave]: Linux and AIX: IBM, AIX vector programming. Kernels of FE Update 2; the listing is from the AmigaOne. The test with `v20` ran on the emulated Pegasos II with 54.30; the course in the diagram follows from the entry code and that test.
[^vscr]: Handler: AmigaOne kernel of FE Update 2, 0x0100A740 to 0x0100A77C. Java mode: AIX documentation. In the new processes `VRSAVE` and `VSCR` were 0.
[^axpy]: Compiler output. The function was run on the emulated Pegasos II, called through the run-time choice of the example below, and gave the right result.
[^spe]: Registers: EREF 2.0, §2.3 and §3.3.1. Arithmetic: SPE Programming Environments Manual, §3.3.1.3 and §3.3.1.4.
[^newlib]: Counted in the files; the stub is at 0x01003BA0 of the A1222 build. That the register block is the emulated FPU is our reading of the code.
[^speroute]: `-mspe` and `-mcpu=8548` were tried with GCC 11.5.0 of the SDK. Compiler versions, options and method: [Kea Sigma Delta, Optimizing Code for the e500 SPE](https://keasigmadelta.com/?p=8295). Speeds: [Intuition Base](https://intuitionbase.com/articles/a1222-plus-amiga-one-plus); not measured here. Context layout: `exec/interrupts.h` in SDK 54.25.
[^altiopts]: Compiled with `ppc-amigaos-gcc` 11.5.0: a loop `y[i] += a * x[i]` in plain C and the same with `vec_ld`, `vec_madd`, `vec_st` and a `vector float` argument. Looked for `lvx`, `stvx`, `vmaddfp`, `mfvrsave` and `mtvrsave` in the assembly; the two `-maltivec` outputs of the second file were compared byte by byte. Compiled only, not run.
[^a1222log]: In the change log of FE Update 3 only the section on exec is marked "not applicable" for the A1222; elf.library, newlib and other parts name changes for this machine, and the archive has a newlib but no kernel for it.
[^example]: Emulated X5000, Pegasos II and Sam460ex with exec 54.30, and an emulated Classic system.
[^moved]: Run on the emulated X5000, and read in the output of GCC 11.5.0. `-frounding-math`: GCC options for floating point, see References.
[^compfpu]: 68k: manuals of the [68881](https://bitsavers.org/components/motorola/68000/68020/MC68881_MC68882_Floating-Point_Coprocessor_Users_Manual_1ed_1987.pdf), [68040](https://bitsavers.org/components/motorola/68000/68040/MC68040_Users_Manual_1993.pdf) and [68060](https://bitsavers.org/components/motorola/68000/68060/MC68060UM_AD_Rev1_M68060_Users_Manual_1994.pdf); math libraries: [ROM Kernel Reference Manual: Libraries](https://archive.org/stream/1990-beats-steve-amiga-rom-kernel-ref-3rd/1990-beats-steve-amiga-rom-kernel-ref-3rd_djvu.txt). Linux: [`process.c`](https://github.com/torvalds/linux/blob/master/arch/powerpc/kernel/process.c), [`vector.S`](https://github.com/torvalds/linux/blob/master/arch/powerpc/kernel/vector.S), [`isa-versions.rst`](https://github.com/torvalds/linux/blob/master/Documentation/arch/powerpc/isa-versions.rst), [`elf_hwcaps.rst`](https://github.com/torvalds/linux/blob/master/Documentation/arch/powerpc/elf_hwcaps.rst), [`core.c`](https://github.com/torvalds/linux/blob/master/arch/x86/kernel/fpu/core.c). x86-64: [Intel SDM](https://cdrdv2-public.intel.com/825743/325462-sdm-vol-1-2abcd-3abcd-4.pdf), volume 1, chapters 8 and 10.
