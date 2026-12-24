[← Home](../README.md) · [Toolchain](README.md)

# Porting Little-Endian Code and Assets — x86 and ARM Sources on Big-Endian PowerPC

<!-- type: guide -->

> **Applies to**: GCC 11.5.0 for `ppc-amigaos` with newlib, clib2 and clib4, as in the Docker image of [Cross Compiling](cross_compiling.md); all AmigaOS 4 machines

## Overview

This guide is for code that was written on a PC, a phone or a console of the last twenty years and now has to run on AmigaOS 4. Such code has usually never met a big-endian processor. The PowerPC stores the most significant byte of a number first, x86 and ARM as normally configured store it last. The number 0x12345678 is the bytes `12 34 56 78` in the memory of an Amiga and `78 56 34 12` in the memory of a PC, and in every file that a PC program wrote by copying its memory to disk.

The source compiles without a single warning, and the program starts. Then a WAV file plays as noise, a texture has its red and blue exchanged, a saved game loads with a level number of 16,777,216, and a length field asks `malloc()` for 3 GB. **The compiler cannot help**, because nothing is wrong with the code as C. What is wrong is an assumption about the bytes behind a pointer, and it has to be found by reading.

The work has a pattern. Data that comes from outside the program (files, network packets, data of a device) has a byte order defined by its format, and the code must convert at that border, once, when loading and saving. Data that the program hands to AmigaOS is in the order of the CPU, and the system converts for the graphics or sound card where that is necessary. Most of a port therefore needs no change at all; the changes gather in the loaders.

Byte order is the main trap but not the only one: plain `char` is unsigned, `long` and pointers have 32 bits, a misaligned `float` can end the program, and one processor core does all the work. This guide goes through them in the order in which they are usually met. Sources that come from the 68k Amiga have none of these problems and other ones: [AmigaOS 4 for 3.x Programmers](../00_overview/os4_for_3x_programmers.md).

```mermaid
flowchart TD
    D["A value that the program reads or writes"] --> Q1{"Does it cross the border<br/>of the program?"}
    Q1 -->|"no: computed and used<br/>in memory only"| OK["Nothing to do"]
    Q1 -->|"yes"| Q2{"Who is on the other side?"}
    Q2 -->|"a file or packet with a<br/>defined format"| F["Convert in the loader and the writer:<br/>Step 2 and Step 3"]
    Q2 -->|"AmigaOS: AHI, graphics.library,<br/>Nova, OpenGL ES"| S["CPU order; describe the format<br/>correctly: Step 5"]
    Q2 -->|"a device register or<br/>memory of a PCI card"| R["Little-endian, with barriers:<br/>driver articles"]
    Q2 -->|"your own code, through a cast<br/>or a union"| C["Rewrite with shifts: Step 4"]
```

---

## Prerequisites

- The compiler container and the alias `os4` from [Cross Compiling](cross_compiling.md)
- A source that builds on its original system, so that results can be compared

## Step 1: Find the Places

Byte order errors sit where memory is reinterpreted. Search the source for these patterns; each hit is a candidate, not yet an error:

| Search for | Why |
|---|---|
| `fread(&`, `fwrite(&`, `read(fd, &` on anything but `char` arrays | a structure or number copied between memory and a file |
| casts such as `*(uint32_t *)p`, `(uint16_t *)buffer` | bytes read as a number |
| `union` with an integer and a byte array or bit-fields | the same, hidden |
| `memcpy()` between a byte buffer and a number or structure | the same |
| `#pragma pack`, `__attribute__((packed))` | a structure that mirrors a file or packet |
| `htonl`, `ntohs` and missing ones | network code; see Step 5 |
| color constants such as `0xAARRGGBB` written through a byte pointer, and the reverse | pixel formats |
| `'ABCD'` multi-character constants compared with loaded numbers | file magic numbers |
| `wchar_t` or UTF-16 text read from files | 16-bit units with a byte order |

A code base that already runs on a big-endian system (an old Mac version, a console port for PowerPC, a MIPS router) has most of this done, usually behind a macro such as `SDL_BYTEORDER`, `WORDS_BIGENDIAN` or `__BIG_ENDIAN__`. Find out which macro the project uses and make sure it is set. The compiler itself defines `__BIG_ENDIAN__`, `_BIG_ENDIAN`, and `__BYTE_ORDER__` equal to `__ORDER_BIG_ENDIAN__`.[^macros]

## Step 2: Read Numbers From Bytes

The form that is right on every processor reads **bytes** and assembles the number with shifts. It does not ask which machine it runs on, and it works at any address:

```c fragment
static uint32_t le32(const uint8_t *p)
{
    return p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}
```

This is a fragment of the complete example below. It costs nothing: GCC recognizes the pattern and compiles the whole function to **one instruction**, `lwbrx`, the PowerPC load with reversed bytes. The alternatives are equally fast, so choose by readability:[^lwbrx]

| Source | Object code at `-O2` |
|---|---|
| the four shifts above | `lwbrx` |
| `__builtin_bswap32(*p)` | `lwbrx` |
| `__builtin_bswap16(*p)` | `lhbrx` |
| `*p = __builtin_bswap32(v)` | `stwbrx` |
| `__builtin_bswap64(*p)` | two `lwbrx`, since the registers have 32 bits for a program |

The builtins swap always, so code that must also build on a PC wraps them in a test of `__BYTE_ORDER__`. Which ready-made header exists depends on the C library:[^headers]

| Header | newlib | clib2 | clib4 |
|---|---|---|---|
| `<endian.h>` with `le32toh()`, `htole16()`, ... | no | no | yes |
| `<byteswap.h>` with `bswap_32()` | no | no | no; `<sys/byteswap.h>` with `bswap16()`, `bswap32()`, `bswap64()` |
| `<machine/endian.h>` with `BYTE_ORDER`, `__bswap32()` | yes | no | no |

A port that expects the Linux headers therefore finds them in none of the three in full. Ten lines of your own with the shift form or the builtins are the portable answer; the instruction behind them is described in [Instruction Set](../17_powerpc/instruction_set.md#builtins-instead-of-assembly).

**Sample data and pixels** are swapped in place after loading, in one loop over the buffer. The complete example does it for 16-bit samples.

**Floating-point numbers** in a file are IEEE 754 on both sides; only the bytes are reversed. Read the 4 or 8 bytes as an integer in the file's order and copy the bits with `memcpy()`:

```c fragment
uint32_t bits = le32(p);
float f;
memcpy(&f, &bits, sizeof(f));
```

Never cast the pointer to `float *`. Apart from the byte order, a `float` read at an address that is not a multiple of 4 ends the program on some machines, see Step 6.

## Step 3: Structures in Files

Engines often load a header with one `fread()` into a structure. Three things differ between the PC build and this one, and all three must be right before the bytes mean the same:

| Property | x86, ARM | `ppc-amigaos` |
|---|---|---|
| byte order of each field | least significant byte first | most significant byte first |
| alignment of `double` and `long long` in a structure | 4 on 32-bit x86 Linux, 8 elsewhere | 8 |
| `sizeof(long)`, `sizeof(void *)`, `sizeof(size_t)` | 8 on 64-bit systems except Windows (`long` 4) | 4 |
| bit-fields | first field in the least significant bits | first field in the **most** significant bits |

The safest loader reads the header into a byte array and takes each field out with `le16()` and `le32()`, as the complete example does. It needs no packing, no assumption about padding, and one line per field.

Where the structure is used all over the code and should stay, GCC can do the conversion itself. The attribute `scalar_storage_order` makes every access to a field swap the bytes:[^sso]

```c
#include <stdint.h>
#include <stdio.h>

/* The 14-byte file header of a BMP picture, exactly as on disk. */
struct __attribute__((packed, scalar_storage_order("little-endian"))) bmp_file_header {
    uint8_t  magic[2];          /* "BM" */
    uint32_t file_size;
    uint16_t reserved1, reserved2;
    uint32_t pixel_offset;
};

_Static_assert(sizeof(struct bmp_file_header) == 14, "layout differs from the file");

int main(int argc, char **argv)
{
    struct bmp_file_header head;
    FILE *f;

    if (argc != 2) {
        printf("usage: bmphead FILE.bmp\n");
        return 5;
    }
    f = fopen(argv[1], "rb");
    /* The cast tells the compiler that raw bytes are meant. */
    if (f == NULL || fread((void *)&head, sizeof(head), 1, f) != 1
        || head.magic[0] != 'B' || head.magic[1] != 'M') {
        printf("%s: not a BMP file\n", argv[1]);
        if (f != NULL)
            fclose(f);
        return 10;
    }
    /* The compiler reads these fields with lwbrx. */
    printf("file size %lu, pixels at offset %lu\n",
           (unsigned long)head.file_size, (unsigned long)head.pixel_offset);
    fclose(f);
    return 0;
}
```

This example compiles for AmigaOS 4 and was not run there. Built for big-endian PowerPC Linux and run in the user-mode emulator of QEMU, and built for a little-endian host, it printed the same sizes for the same file. The access `head.file_size` became an `lwbrx` in the object code. The attribute has limits that the compiler watches: you cannot take the address of such a field and pass it to code that expects a normal `uint32_t *`, and passing the whole structure to `fread()` needs the cast to `void *` shown here, or GCC warns of an incompatible storage order. Floating-point fields were not tried. `packed` removes the padding, which the file does not have. The `_Static_assert` is the cheap protection against a layout that silently differs.

**Bit-fields** cannot be repaired by a swap, because the order of the fields inside the word is reversed, not the bytes. A structure with `unsigned a:4, b:12, c:16` puts `a` into the top four bits here. Replace bit-fields that mirror a file or a hardware format by masks and shifts on a number that was loaded with `le32()`.

**Saved games and caches written by the PC version** are files like any other. If the format is "the structure as it lies in memory", define it now as little-endian and convert on this side, so that files can be exchanged with the PC version.

## Step 4: Code That Looks at Its Own Bytes

Some code never touches a file and still depends on byte order: it stores a number and reads part of it back through another type.

| Pattern | Result on a PC | Here |
|---|---|---|
| `*(uint8_t *)&value32` | lowest byte | highest byte |
| `union { uint32_t rgba; uint8_t c[4]; }`, `c[0]` | lowest byte | highest byte |
| `*(uint16_t *)&value32` | low half | high half |
| `(uint32_t *)&value64`, element 0 | low half | high half |
| hash or checksum over `(uint32_t *)text` | one value | another value |
| `if (*(uint32_t *)p == 'FFIR')`, constants written backwards on purpose | true for "RIFF" | false |

The cure is the same every time: say what you mean with arithmetic. `value & 0xFF` is the lowest byte on every machine; `(uint8_t)(value >> 24)` is the highest. Compare magic numbers as bytes with `memcmp()`.

Hashes need a decision. If the hash values are stored in files or shared with a PC build, the function must read its input in a defined order (with `le32()`); if they live only in memory, any order will do.

## Step 5: What AmigaOS Expects

Toward the system, the rule is simple: **give AmigaOS numbers in the order of the CPU.** The system and its drivers convert for the hardware. What needs care is the description of the format, because pixel and sample formats name byte positions:

| Interface | Order of your data | Details |
|---|---|---|
| AHI, sound samples | 16-bit and 32-bit samples big-endian, that is, native; the driver swaps for the card | [AHI Audio](../09_devices/ahi_audio.md) |
| datatypes: pictures and sounds loaded by the system | delivered converted, for example WAV samples in big-endian order | [Datatypes](../11_libraries/datatypes.md) |
| graphics.library pixel arrays and bitmaps | the format name gives the bytes in memory: `PIXF_A8R8G8B8` is `AA RR GG BB`, which equals the number 0xAARRGGBB here. Names ending in `PC` are the little-endian forms | [Pixel Formats in Memory](../06_graphics/bitmaps_and_rastports.md#pixel-formats-in-memory) |
| a locked bitmap in video memory | the format of the bitmap; the byte order across the bus is handled for you | [Framebuffers and VRAM](../06_graphics/framebuffers_and_vram.md#byte-order) |
| Warp3D Nova vertex and index buffers | CPU order; the driver swaps when you unlock and must know the element size first | [Nova Shaders and Resources](../07_3d/nova_shaders_and_resources.md) |
| OpenGL ES 2 arrays, uniforms, textures | CPU order; the library converts | [OpenGL ES 2](../07_3d/opengl_es2.md) |
| sockets | network order is big-endian, so `htonl()` and `ntohs()` do nothing here | [Sockets](../10_networking/bsdsocket.md) |
| registers and memory of PCI cards | little-endian, and each access needs the right barrier | [Memory Order and Atomic Operations](../17_powerpc/memory_model_and_atomics.md#byte-order) |

Two consequences for ports.

A texture loader written for a PC often produces "RGBA bytes" and uploads them as 32-bit numbers, or the reverse. On a PC the two views differ by a full reversal and the code has the matching format constant. Here the number 0xAARRGGBB and the bytes `AA RR GG BB` are the same thing. Decide for each buffer whether it is an array of bytes or an array of numbers, then choose the format name; exchanged red and blue, or a transparent picture, is the sign of a wrong choice. [3D Overview](../07_3d/3d_overview.md) names this as the place where ports go wrong.

Network code that forgot a `htonl()` worked nowhere on a PC, so it is rare. The opposite is common: a protocol defined as little-endian (many game protocols are) with code that sends structures as they are. Treat packets as files, Step 2 and 3.

## Step 6: The Other Differences From a PC

These are not about byte order, and a port from x86 or ARM meets them in the same week.

**Plain `char` is unsigned.** The compiler defines `__CHAR_UNSIGNED__`; a function that stores −1 in a `char` and tests `c < 0` returns false here.[^char] Typical victims: `char c = getc(f); if (c == EOF)`, which never ends, tables indexed with a `char` that was meant to be negative, and sign extension of 8-bit sample data. Write `signed char` or `int8_t` where the sign matters, or build with `-fsigned-char` as a first aid for a large code base.

**`long`, pointers and `size_t` have 32 bits.** Code from 64-bit systems that keeps file sizes or time stamps in `long`, or packs a pointer and a tag into 64 bits, needs `int64_t` and a look at every `%ld`. A file above 2 GB also needs the 64-bit file functions of the C library: [C Runtimes](c_runtimes.md#differences-in-numbers). All programs share one address space, so the memory for assets is limited by the machine and by the other programs: [Memory](../03_exec/memory.md).

**A misaligned `float` can end the program.** x86 reads any type at any address. Here integers are tolerant, but a `float` or `double` read in place at an odd offset of a file buffer costs an exception per access or stops the program, depending on the machine; the emulator hides it. Copy the bytes with `memcpy()` first, as in Step 2: [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md#alignment).

**No SSE, no NEON.** Intrinsics of other processors need the plain C path of the source. AltiVec exists only on part of the machines, has to be selected at run time and built in a file of its own: [Building Projects](building_projects.md#one-file-with-altivec).

**One core does the work.** An engine that starts eight worker threads gains nothing and pays for the switches. Configure it for one or two threads; a thread for sound or loading still helps responsiveness: [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md#multiple-cores). Which pthread functions exist: [C Runtimes](c_runtimes.md#posix-threads).

**Nothing is freed for you, and there is no `fork()` or `mmap()` of files.** What Unix code may expect from the system and what it gets is in [C Runtimes](c_runtimes.md#compared-with-other-systems).

---

## Complete Example: A WAV Loader for Both Byte Orders

The program reads the header of a WAV file field by field, loads 16-bit samples, and brings them into the order of the CPU. It contains no test for the operating system and builds unchanged on a PC. The samples are then in the form that AHI wants.

```c
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Read from bytes: right on every CPU, and at any address. */
static uint16_t le16(const uint8_t *p)
{
    return (uint16_t)(p[0] | (p[1] << 8));
}

static uint32_t le32(const uint8_t *p)
{
    return p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

/* A float in a little-endian file: assemble the bits, then copy them. */
static float lefloat(const uint8_t *p)
{
    uint32_t bits = le32(p);
    float f;

    memcpy(&f, &bits, sizeof(f));
    return f;
}

/* Swap 16-bit samples in place; does nothing on a little-endian CPU. */
static void samples_to_cpu(int16_t *s, size_t count)
{
#if __BYTE_ORDER__ == __ORDER_BIG_ENDIAN__
    for (size_t i = 0; i < count; i++)
        s[i] = (int16_t)__builtin_bswap16((uint16_t)s[i]);
#else
    (void)s; (void)count;
#endif
}

struct wav_info {
    uint16_t format, channels, bits;
    uint32_t rate;
    int16_t *samples;           /* in the byte order of the CPU */
    size_t   count;
};

/* Returns 0 on success. The caller frees info->samples. */
static int wav_load(const char *name, struct wav_info *info)
{
    uint8_t head[12], chunk[8], fmt[16];
    FILE *f = fopen(name, "rb");
    int result = -1;

    memset(info, 0, sizeof(*info));
    if (f == NULL)
        return -1;
    if (fread(head, 1, 12, f) != 12 || memcmp(head, "RIFF", 4) != 0
        || memcmp(head + 8, "WAVE", 4) != 0)
        goto out;

    while (fread(chunk, 1, 8, f) == 8) {
        uint32_t size = le32(chunk + 4);

        if (size > 0x7FFFFFF0)          /* damaged file: fseek() takes a long */
            goto out;
        if (memcmp(chunk, "fmt ", 4) == 0 && size >= 16) {
            if (fread(fmt, 1, 16, f) != 16)
                goto out;
            info->format   = le16(fmt);
            info->channels = le16(fmt + 2);
            info->rate     = le32(fmt + 4);
            info->bits     = le16(fmt + 14);
            size -= 16;
        } else if (memcmp(chunk, "data", 4) == 0) {
            if (info->format != 1 || info->bits != 16)
                goto out;               /* this example: 16-bit PCM only */
            info->count = size / 2;
            info->samples = malloc(info->count * 2);
            if (info->samples == NULL
                || fread(info->samples, 2, info->count, f) != info->count)
                goto out;
            samples_to_cpu(info->samples, info->count);
            result = 0;
            goto out;
        }
        /* skip the rest of the chunk and its pad byte */
        if (fseek(f, (long)(size + (size & 1)), SEEK_CUR) != 0)
            goto out;
    }
out:
    if (result != 0) {
        free(info->samples);
        info->samples = NULL;
    }
    fclose(f);
    return result;
}

int main(int argc, char **argv)
{
    static const uint8_t one[4] = { 0x00, 0x00, 0x80, 0x3f };   /* 1.0f, little-endian */
    struct wav_info info;

    printf("1.0f from a little-endian file: %g\n", lefloat(one));
    if (argc != 2) {
        printf("usage: wavinfo FILE.wav\n");
        return 5;
    }
    if (wav_load(argv[1], &info) != 0) {
        printf("%s: not a 16-bit PCM WAV file\n", argv[1]);
        return 10;
    }
    printf("%u channel(s), %lu Hz, %lu samples, first %d\n", info.channels,
           (unsigned long)info.rate, (unsigned long)info.count,
           info.count ? info.samples[0] : 0);
    free(info.samples);
    return 0;
}
```

The example compiles for AmigaOS 4 with newlib, clib2 and clib4. On AmigaOS it was **not run**. It was run on both byte orders under Linux: built with a little-endian host compiler, and built with GCC for big-endian PowerPC Linux and run in the user-mode emulator of QEMU. Both printed for a generated file with the samples 100 to 107:[^example]

```text
1.0f from a little-endian file: 1
2 channel(s), 44100 Hz, 8 samples, first 100
```

So the swap and the shift functions are tested on a big-endian PowerPC, with the C library of Linux. What is left for a run on AmigaOS is the C library of the system: `fopen()`, `fseek()` and `printf()` of newlib or clib4.

---

## Best Practices

1. Convert at the border, in loader and writer, and keep all data in memory in CPU order.
2. Read file fields from a byte array with shift functions; let the compiler make `lwbrx` of them.
3. Define every format of your own, saved games included, with a fixed byte order.
4. Check the layout of file structures with `_Static_assert` on the size.
5. Replace bit-fields that mirror a format by masks and shifts.
6. Write `int8_t` or `signed char` where a byte has a sign.
7. Copy floating-point values out of buffers with `memcpy()`.
8. Compare every loader's output with the PC build, field by field, before looking at the picture or listening to the sound.

## Pitfalls

### 1. The Structure Read in One Piece

```c fragment
/* Wrong: fields arrive with reversed bytes, and the padding may differ. */
struct wav_fmt fmt;
fread(&fmt, sizeof(fmt), 1, f);
rate = fmt.sample_rate;
```

On a PC the bytes of the file are the bytes of the structure. Here `sample_rate` 44,100 (0x0000AC44) becomes 0x44AC0000, more than a billion.

```c fragment
/* Right: bytes first, numbers by arithmetic. */
uint8_t raw[16];
fread(raw, 1, 16, f);
rate = le32(raw + 4);
```

### 2. The Swap on Both Sides

```c fragment
/* Wrong: swapped when loaded, and once more by a helper deeper down. */
value = __builtin_bswap32(read_u32(f));     /* read_u32() already converts */
```

A port in progress often has two layers that both "fix" the order, and the value is wrong again. Convert in exactly one layer, the lowest one that knows the format, and name its functions after the format (`read_le32`), not after the action (`swap32`).

### 3. The Loop That Never Ends

```c fragment
/* Wrong: char is unsigned here, so c is never equal to EOF (-1). */
char c;
while ((c = getc(f)) != EOF)
    count++;
/* Right. */
int c;
while ((c = getc(f)) != EOF)
    count++;
```

The wrong form is an error on every system and stays unnoticed where `char` is signed.

### 4. Red and Blue Exchanged

```c fragment
/* Wrong for this buffer: bytes R, G, B, A were described as a number 0xAARRGGBB. */
uint8_t *rgba = decode_png(...);                 /* R G B A in memory */
upload(rgba, PIXF_A8R8G8B8);
/* Right: name the format by its bytes in memory. */
upload(rgba, PIXF_R8G8B8A8);
```

`upload()` stands for the call of your graphics path. On a PC, a loader that delivers bytes R, G, B, A is often labeled "ABGR" because that is the number a PC reads from them. The format names of graphics.library describe memory, so take the name that spells the bytes.

### 5. The Float in the Buffer

```c fragment
/* Wrong: wrong bytes, and a misaligned access. */
float scale = *(float *)(buffer + 6);
/* Right. */
float scale = lefloat(buffer + 6);
```

## Troubleshooting

| Symptom | Likely cause | Look at |
|---|---|---|
| Sound is loud noise with the right length | 16-bit samples not swapped | Step 2, sample loop |
| Sound plays at a wrong speed or the loader rejects the file | header fields not converted | Step 3 |
| Picture has exchanged colors or is invisible | bytes described with the format name of a number | Step 5 |
| A size or count is huge, `malloc()` fails | 32-bit field with reversed bytes | Step 2 |
| A value is 256 or 16,777,216 times too large | 16-bit or 32-bit field not converted | Step 2 |
| A loop over a file never ends | `char` compared with `EOF` | Step 6 |
| Negative 8-bit values appear as 128 to 255 | plain `char` used as a signed number | Step 6 |
| Crash in a loader on a real machine, not in the emulator | misaligned `float` | Step 6 |
| Flags of a packed header are wrong although the bytes are right | bit-field order | Step 3 |
| Link error for `le32toh` or `bswap_32` | the C library lacks the Linux header | Step 2, header table |

## Compared with Other Systems

| | AmigaOS 4 on PowerPC | Linux on x86-64 | Linux on 64-bit ARM | AmigaOS 3.x on 68k |
|---|---|---|---|---|
| Byte order | big-endian | little-endian | little-endian | big-endian |
| Plain `char` | unsigned | signed | unsigned | signed with the usual compilers |
| `long`, pointer | 32 bits | 64 bits | 64 bits | 32 bits |
| Misaligned `float` | exception or program end, by machine | allowed | allowed | allowed from the 68020 on |
| Load with reversed bytes | one instruction, `lwbrx` | `movbe`, or `mov` and `bswap` | `ldr` and `rev` | several instructions |

The 68k and the PowerPC share the byte order, which is why sources from AmigaOS 3.x have no such work. Among today's systems ARM comes closest in one respect, the unsigned `char`: code that already runs on ARM Linux has that part behind it.[^others]

---

## References

- Compiler: `ppc-amigaos-gcc` 11.5.0 in the image `walkero/amigagccondocker:os4-gcc11`; headers `newlib/include/machine/endian.h`, `clib4/include/endian.h`, `clib4/include/sys/byteswap.h`
- GCC manual: [type attribute `scalar_storage_order`](https://gcc.gnu.org/onlinedocs/gcc-11.5.0/gcc/Common-Type-Attributes.html), [`__builtin_bswap32`](https://gcc.gnu.org/onlinedocs/gcc-11.5.0/gcc/Other-Builtins.html), [`-funsigned-char`](https://gcc.gnu.org/onlinedocs/gcc-11.5.0/gcc/C-Dialect-Options.html)
- SDK 54.25: `graphics/gfx.h` for the pixel format names

## See Also

- [Cross Compiling](cross_compiling.md)
- [C Runtimes](c_runtimes.md)
- [Building Projects](building_projects.md)
- [Instruction Set](../17_powerpc/instruction_set.md): `lwbrx` and the builtins
- [Memory Order and Atomic Operations](../17_powerpc/memory_model_and_atomics.md): byte order of device registers
- [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md): alignment, vector units
- [Performance](../17_powerpc/performance.md)
- [AmigaOS 4 for 3.x Programmers](../00_overview/os4_for_3x_programmers.md): the other direction of porting

[^macros]: Predefined macros printed by `ppc-amigaos-gcc -dM -E` in the image.
[^lwbrx]: Each line was compiled with `-O2` and the object disassembled.
[^headers]: Looked for in the include directories of the three runtimes in the image; a file that includes `<endian.h>` and `<byteswap.h>` was compiled with each. With clib4, `le32toh()` and `bswap32()` compiled; with newlib, `BYTE_ORDER` and `__bswap32()` from `<machine/endian.h>`.
[^sso]: GCC manual, type attribute `scalar_storage_order`. Sizes and the `lwbrx` were checked with the compiler of the image, with all three runtimes; the same file gave these sizes for the table above: `long`, pointer and `size_t` 4 bytes, and a `double` after a `uint16_t` at offset 8. The bit-field order was read from the constant that the compiler computed for a union of a bit-field structure and a `uint32_t`. Values for other systems: their ABI documents, see the last footnote.
[^char]: The macro is in the predefined list; the function was compiled, and the compiler reduced it to "return 0".
[^example]: Compiled with `-std=gnu99 -Wall -Wextra` and each `-mcrt`. The two Linux runs used `gcc` and `powerpc-linux-gnu-gcc` (static, run with `qemu-ppc`) of Debian 13 on files made by a script: one with a chunk of odd length before the data, one with an `fmt` chunk of 18 bytes.
[^others]: x86-64: [System V ABI, AMD64 supplement](https://gitlab.com/x86-psABIs/x86-64-ABI). ARM: [Procedure Call Standard for the Arm 64-bit Architecture](https://github.com/ARM-software/abi-aa/blob/main/aapcs64/aapcs64.rst), which defines `char` as unsigned. 68k: [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2) and the manuals of its compilers; the 68000 itself faults on a misaligned word access. PowerPC alignment: see [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md#alignment).
