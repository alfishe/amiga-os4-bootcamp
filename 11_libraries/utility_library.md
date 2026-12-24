[← Home](../README.md) · [Libraries](README.md)

# utility.library — Tags, Hooks, Strings, UTF-8, Sorted Containers

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE; utility.library 54.1, measured on the emulated X5000; marked checks with 54.2 (FE Update 2) on the emulated X5000 and Pegasos II

## Overview

Three bounded string functions of this library look alike, and their results count differently. `Strlcpy()` returns the length without the final NUL, `SNPrintf()` returns it with the NUL. The test for "was it cut?" is `>=` for one and `>` for the other. A program that gets this wrong works until a string has exactly the size of the buffer.

Such details matter because utility.library is under everything. It is linked into the kernel, starts before all disk-based modules, and had 121 openers on an idle desktop `[Live]`. Tag lists and hook calls all over the system pass through its functions. It is also the only C-library-like service for code that has no C library: shared libraries, devices, handlers.

**Compared with 3.x** it is not a full equivalent by name, but nothing useful is lost. Of 38 functions of 3.1, 32 have the same name. The six missing ones are the 32-bit and 64-bit multiply and divide routines, which existed because the 68000 had no such instructions. C operators replace them. OS 4 added 37 methods ([API Coverage](../15_references/os3_api_coverage.md)). For tags and hooks this article describes only what differs or surprises. The new part is strings, UTF-8, containers and small services.

---

## Where It Sits

```mermaid
flowchart TB
    P["Program, library, device"] --> I["IUtility, shared by all tasks"]
    I --> K["Code in the kernel image: tags, dates, memory, UTF-8, containers, SHA-1"]
    I -->|"4 methods replaced"| L["locale.library: Stricmp, Strnicmp, ToLower, ToUpper"]
    I --> H["CallHookPkt()"]
    H -->|"entry is native"| N["C function"]
    H -->|"entry is 68k"| E["Emulator: a0 hook, a2 object, a1 message"]
    K --> R["RawDoFmt() of exec: all formatted output"]
```

The interface has a peculiarity that the autodoc only hints at. When locale.library starts, it replaces four methods of `IUtility` for the whole system. A walk over all slots showed exactly `Stricmp`, `Strnicmp`, `ToLower` and `ToUpper` pointing into `LIBS:locale.library`; all others point into the kernel `[Live]`. The mechanism is `SetMethod()`, see [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md). Two consequences:

- The result of `Stricmp()` depends on the language of the user, and it changes during the boot `[AutoDoc]` `utility.doc/Stricmp`. Do not build a file format or a protocol on this order.
- The functions work with single bytes of the system character set, never with UTF-8. `ToUpper(0xE4)` gives `0xC4`, ä to Ä in ISO-8859-1 `[Live]`.

---

## Tags

A tag list is an array of `struct TagItem`, two 32-bit words each. The control tags are resolved by the functions, not by you `[SDK]` `utility/tagitem.h`:

| Tag | Value | Effect |
|---|---|---|
| `TAG_DONE` | 0 | end |
| `TAG_IGNORE` | 1 | skip this item |
| `TAG_MORE` | 2 | go on at the array in `ti_Data`; this array ends here |
| `TAG_SKIP` | 3 | skip this item and the next `ti_Data` items |

What the functions do with them, measured `[Live]`:

- `NextTagItem()` hides all four. It is the only correct way to walk a list.
- `CloneTagItems()` gives a flat copy: control tags resolved, chained lists appended, duplicates kept. `CloneTagItems(NULL)` gives an empty list and not NULL.
- `GetTagData()` returns the **first** match. If a caller chains its defaults behind the tags of the user with `TAG_MORE`, the user wins.
- `AllocateTagItems(n)` gives exactly `n` slots. The word behind them is foreign memory, so `n` must include the place for `TAG_DONE`.

A lookup is a linear search. Finding the sixth item of a list with chaining took 105 ns `[Live, emulated]`. For a method with many attributes walk the list once with `NextTagItem()` and a `switch` instead of calling `GetTagData()` for each attribute.

`ti_Data` has 32 bits. A 64-bit value goes in by pointer, or as two tags.

### Tables Instead of Code

`PackStructureTags()` copies tags to the fields of a structure, driven by a table from the macros in `utility/pack.h`. It truncates without a message: a tag value of 70,000 for a `PKCTRL_UWORD` field arrived as 4464 `[Live]`. The table has 13 bits for the offset of a field and 10 bits for the distance of a tag from its base `[SDK]` `utility/pack.h`, so a structure beyond 8 KB cannot be described.

---

## Hooks

A hook is a function pointer plus user data in a structure:

```c sdk=utility/hooks.h
struct Hook
{
    struct MinNode  h_MinNode;     /* General purpose user minnode   */
    HOOKFUNC        h_Entry;       /* CallHookPkt() calls code here  */
    HOOKFUNC        h_SubEntry;    /* General purpose user function  */
    APTR            h_Data;        /* General purpose user data      */
};
```

What changed is the calling side. On 3.x, `h_Entry` was jumped to with the arguments in `a0`, `a2` and `a1`, and a small assembler stub moved them to the stack for C. On OS 4:

- **You write** a normal C function `uint32 f(struct Hook *, APTR object, APTR message)` and put it into `h_Entry`. No stub, and no `h_SubEntry` trick.
- **You call** with `CallHookPkt()` and never through the pointer, because the entry can be 68k code. The function asks exec what kind of memory the address belongs to and starts the emulator if necessary `[AutoDoc]` `utility.doc/CallHookPkt`. Details in [68k Code and Petunia](../04_executables/petunia_68k.md#function-pointers-from-both-worlds).

| Call of a function that returns at once | Time `[Live, emulated]` |
|---|---|
| directly through a pointer | 7 ns |
| `CallHookPkt()`, native entry | 29 ns |
| `CallHookPkt()`, 68k entry | 745 ns |

`CallHook()` is the variant that takes the message as arguments and builds it on the stack.

---

## Strings Without a C Library

| Method | Result | Text was cut if |
|---|---|---|
| `Strlcpy()`, `Strlcat()` | length it would have had, **without** NUL | `result >= size` |
| `SNPrintf()`, `VSNPrintf()` | length it would have had, **with** NUL | `result > size` |
| `ASPrintf()`, `VASPrintf()` | new string, release with `IExec->FreeVec()` | never; NULL if no memory |

The table is from `utility.doc` and was confirmed: "abcdef" into 4 bytes gave 6 from `Strlcpy()` and 7 from `SNPrintf()`, with "abc" in the buffer both times `[Live]`.

**Measuring a length.** The autodoc says that a NULL buffer for `SNPrintf()` still gives the size. In 54.1 and 54.2 this is only true with a buffer size above zero: `SNPrintf(NULL, 0, "%s", "abc")` returned 0, and `SNPrintf(NULL, 100, "%s", "abc")` returned 4 `[Live]`. The C idiom `snprintf(NULL, 0, …)` therefore fails here. `ASPrintf()` avoids the question.

**The format is that of `RawDoFmt()`, not of C.** Without `l`, integers are 16 bits wide, and the arguments are read from memory in sequence. One wrong size shifts everything after it `[Live]`:

| Format and arguments | Output |
|---|---|
| `"%d"` with 70000, first in the list | `1`, and all following values are wrong |
| `"%ld"` with 70000 | `70000` |
| `"%lld"` with 5000000000 | `5000000000` |
| `"%05ld"` with −42 | `-0042` |
| `"%f"` with 1.5 | `f`: floating point is not supported |

The first line in detail: 70000 is `0x00011170`, and `%d` takes only the upper half, `0x0001`.

<img src="assets/rawdofmt_shift.svg" width="760" alt="The bytes 00 01 11 70 of the argument 70000 and the next argument. Two formats %ld take four bytes each and print the right values. A format %d takes only two bytes and prints 1, and the next %ld reads half of each argument">

*Source: result of the first two lines of the table `[Live]`; the default of 16 bits is from `exec.doc/RawDoFmt` `[AutoDoc]`, the reading of the following format is derived `[Inferred]`.*

The document gives `ll` "since 54.1" `[AutoDoc]` `exec.doc/RawDoFmt`. It worked here with exec 53.89, where locale.library has replaced `RawDoFmt()`; before locale.library is loaded this was not tested.

Always write `%ld`, `%lu`, `%lx`, and `%lc` for characters. A compiler cannot check this: its warnings follow the rules of C.

**Memory.** `SetMem()`, `ClearMem()` and `MoveMem()` are `memset()` and `memmove()`. `MoveMem()` has source and destination in the order of `CopyMem()`, the reverse of C, and handles overlapping areas in both directions `[Live]`. There is no speed to gain over newlib: 1 MB took 102 to 108 µs to clear with either, and 333 to 341 µs to copy with `memcpy()`, `CopyMem()` or `MoveMem()` `[Live, emulated]`. They can use cache instructions and get slow on memory that is not cacheable, such as device registers and apertures `[AutoDoc]` `utility.doc/SetMem`.

---

## UTF-8

Version 54 has eleven functions to convert, count, validate and compare Unicode text. They work with UTF-8 strings and with arrays of `int32`, called UCS-4 here. Their case tables come from Unicode and not from locale.library `[AutoDoc]` `utility.doc/UTF8Stricmp`. They are tools for a program that handles UTF-8 itself, for example text from the network. The system does not speak UTF-8: the character set of file names, fonts and gadgets is another subject.

Measured behavior `[Live]`:

| Input | Result |
|---|---|
| `C0 AF` (overlong), `ED A0 80` (surrogate), `61 E4 62` (ISO-8859-1) | `UTF8Count(…, TRUE)` gives −1 for each |
| `UTF8Stricmp()` of ä and Ä, α and Α | 0, equal |
| `UTF8Stricmp()` of ß and "ss" | not equal: only one-to-one mappings |
| `UTF8Stricmp()` with an invalid string | `0x7FFFFFFF`, which looks like "greater" |
| `UTF8toUCS4()` into a buffer that is too small | −2, and what fits is stored with a terminator |
| `61 E4 62` with `UTF_INVALID_SUBST_FFFD` | `61 FFFD`: the valid `b` is **swallowed** |

The last line is important for repair of bad text. The lead byte `E4` promises three bytes, and the decoder consumed the valid character after it. For text that may be ISO-8859-1, test the whole string with `UTF8Count(s, TRUE)` first and decide then. Do not repair it with the substitution flag.

Buffer sizes are in **bytes** on both sides. For a string of `n` characters, UCS-4 needs `(n + 1) * 4` bytes and UTF-8 at most `4 * n + 1`.

---

## Sorted Containers: Skip List and Splay Tree

Both hold nodes sorted by a key. You supply a hook that compares two keys. The library allocates the nodes.

| | Skip list | Splay tree |
|---|---|---|
| Structure | linked list with random shortcuts | binary tree that moves each found node to the top |
| Your data | extend `struct SkipNode`, give the full size | separate area, pointer in `sn_UserData` |
| Walk in order | `GetFirstSkipNode()`, `GetNextSkipNode()` | not possible with the public methods |
| Duplicate key | **accepted** in 54.1 and 54.2, see below | refused, `st_Error` is `INSERTNODE_DUPLICATE_KEY` |
| Find | does not reorganize the list | **changes the tree** |
| Safe from | 50 | 53.2 for creation, 53.5 for `RemoveSplayNode()` `[AutoDoc]` |

Cost with random 8-character keys and a `strcmp()` hook, per operation `[Live, emulated]`:

| 10,000 nodes | Insert | Find any | Find among 5 hot keys |
|---|---|---|---|
| skip list, `max_levels` 4 | 9.3 µs | 15.3 µs, 305 comparisons | — |
| skip list, `max_levels` 10 | 3.2 µs | 1.6 µs, 26 comparisons | — |
| skip list, `max_levels` 16 | 3.1 µs | 1.6 µs, 25 comparisons | — |
| splay tree | 3.5 µs | 2.7 µs, 44 comparisons | 0.4 µs, 7 comparisons |

How to read it:

- **`max_levels` is a limit on the size of the list.** With 4 levels and 1000 nodes a search needed 29 to 49 comparisons in several runs (the shortcuts are random), with 10,000 nodes 301 to 336 `[Live]`. It degrades to a linear search. Use about log2 of the largest expected size. More costs little. The document allows 1 to 32 and calls values below 4 "practically useless" `[AutoDoc]` `utility.doc/CreateSkipList`.
- **The splay tree pays for reorganization** and wins when the same few keys are asked again and again. That is a cache.
- Neither has a lock. For the splay tree **a search is a write**: `FindSplayNode()` needs exclusive access `[AutoDoc]` `utility.doc/CreateSplayTree`. A shared semaphore would corrupt it. The `const` in its prototype is misleading. For the skip list the document says nothing about several readers at the same time, and this was not tested: use exclusive access there too, unless you accept the risk.

### Duplicate Keys

The autodoc says that keys of a skip list must be unique and that a duplicate "will be treated as an error". Versions 54.1 and 54.2 do not do that. Two inserts of the key "k" gave two nodes and `sl_Error` 0. The walk showed both, `FindSkipNode()` found the first, and `RemoveSkipNode()` had to be called twice `[Live]`. Search before you insert if you need unique keys, and do not rely on duplicates: another version may follow the document.

exec has a third container, an AVL tree with nodes in your own memory (`IExec->AVL_AddNode()` and others). For a plain exec list, `SortList()` and `SortMinList()` exist from V54.2. FE Update 2 has 54.2, and the two slots are there `[Live]`. The interface of 54.1 **ends** before them. A call would run into foreign memory. Test the version of `UtilityBase` first, as shown in [Interface Catalog](../15_references/interface_catalog.md).

---

## Small Services

- **Dates.** `Amiga2Date()` and `Date2Amiga()` convert seconds since 1 January 1978, unsigned. The end is 7 February 2114, 06:28:15 `[Live]`. `CheckDate()` returns 0 for a bad date, and also for the valid date 1 January 1978, 00:00:00. It rejected 29 February 2100 and hour 24, but accepted the year 2200 with a result that had overflowed `[Live]`. Check the year yourself.
- **`Random()`.** The state is in your own `struct RandomState`, so tasks do not disturb each other. Two traps `[Live]`: a state of 0, 0 gives 2147483647 forever. And two seeds that are near each other give first numbers that are near each other: the seeds (1500000000, 5) and (1500000001, 5) began with 1941154288 and 1941202559. If you seed with the time, as recommended, discard the first value. Not for keys or passwords `[AutoDoc]`.
- **SHA-1.** `MessageDigest_SHA_Init()`, `_Update()`, `_Final()`; "abc" gave the published value `a9993e36…9cd0d89d` `[Live]`. SHA-1 is broken against deliberate collisions. It is good enough to detect damage. For security use AmiSSL.
- **`GetUniqueID()`** counts up from the start of the system and can be called in interrupts.
- **Named objects** are a registry of counted objects, by default without case. The root namespace is public. On the idle desktop it had three entries, `DataTypesList`, `IPrefs_SwapMouseButtons` and `IPrefs_ScrollWheelMultiplier` `[Live]`. `FindNamedObject()` increases a count, `ReleaseNamedObject()` decreases it. For memory shared between programs exec offers named memory, for exclusion named semaphores: see [Synchronization](../03_exec/synchronization.md).

---

## Complete Example: A Sorted Registry With Tags

Notes sorted by name, without regard to case. It shows a hook, a tag function of your own with `VARARGS68K`, a skip list with extended nodes, dates, and both kinds of truncation test. `IUtility` is opened by the startup code of newlib. In a library do it by hand with `OpenLibrary("utility.library", 53)` and `GetInterface()`.

The list stores only the **pointer** to the key, and the key must stay valid as long as the node. The example inserts with a temporary key and then sets `sn_Key` to an equal copy inside the node. The autodoc says "You may not change the keys", because a change of the order damages the list `[AutoDoc]` `utility.doc/InsertSkipNode`. Here the order cannot change, because the old and the new key are equal, and it worked `[Live]`. But it is outside the letter of the document. If you want to stay inside it, allocate the key string yourself before the insert and free it after the node is removed.

```c
#include <stdarg.h>
#include <stdio.h>

#include <dos/dos.h>
#include <exec/exec.h>
#include <proto/exec.h>
#include <proto/utility.h>
#include <utility/data_structures.h>
#include <utility/date.h>
#include <utility/hooks.h>
#include <utility/tagitem.h>

#define NOTE_Dummy (TAG_USER + 0x1000)
#define NOTE_Date  (NOTE_Dummy + 1)     /* uint32, seconds since 1978 */
#define NOTE_Prio  (NOTE_Dummy + 2)     /* int32, default 0 */

struct Note {
    struct SkipNode node;               /* must be first */
    uint32 date;
    int32  prio;
    TEXT   name[32];
};

static uint32 compare_names(struct Hook *hook, APTR key1, APTR key2)
{
    (void)hook;
    return (uint32)IUtility->Stricmp(key1, key2);
}

static struct Note *add_note(struct SkipList *list, CONST_STRPTR name,
                             const struct TagItem *tags)
{
    struct Note *n;
    TEXT key[sizeof(n->name)];

    /* >= : Strlcpy() does not count the final NUL */
    if (IUtility->Strlcpy(key, name, sizeof(key)) >= (LONG)sizeof(key))
        return NULL;
    if (IUtility->FindSkipNode(list, key) != NULL)
        return NULL;                    /* the list itself accepts duplicates */

    n = (struct Note *)IUtility->InsertSkipNode(list, key, sizeof(*n));
    if (n == NULL)
        return NULL;                    /* reason in list->sl_Error */
    IUtility->Strlcpy(n->name, key, sizeof(n->name));
    n->node.sn_Key = n->name;           /* key[] dies with this function */
    n->date = IUtility->GetTagData(NOTE_Date, 0, tags);
    n->prio = (int32)IUtility->GetTagData(NOTE_Prio, 0, tags);
    return n;
}

static struct Note *VARARGS68K add_note_tags(struct SkipList *list,
                                             CONST_STRPTR name, ...)
{
    struct Note *n;
    va_list ap;

    va_startlinear(ap, name);
    n = add_note(list, name, va_getlinearva(ap, struct TagItem *));
    va_end(ap);
    return n;
}

int main(void)
{
    struct Hook hook = { .h_Entry = compare_names };
    struct ClockData cd = { .mday = 24, .month = 12, .year = 2026 };
    struct SkipList *list;
    struct SkipNode *sn;
    uint32 day = IUtility->CheckDate(&cd);

    if (day == 0)
        return RETURN_ERROR;
    list = IUtility->CreateSkipList(&hook, 8);
    if (list == NULL)
        return RETURN_FAIL;

    add_note_tags(list, "pager",  NOTE_Date, day, TAG_DONE);
    add_note_tags(list, "Boot",   NOTE_Date, day + 86400, NOTE_Prio, -1, TAG_DONE);
    add_note_tags(list, "driver", NOTE_Prio, 5, TAG_DONE);
    if (add_note_tags(list, "DRIVER", TAG_DONE) == NULL)
        printf("DRIVER: rejected\n");

    for (sn = IUtility->GetFirstSkipNode(list); sn != NULL;
         sn = IUtility->GetNextSkipNode(list, sn)) {
        struct Note *n = (struct Note *)sn;
        TEXT line[24];

        IUtility->Amiga2Date(n->date, &cd);
        /* > : SNPrintf() counts the final NUL. %ld needs a 32-bit argument */
        if (IUtility->SNPrintf(line, sizeof(line), "%04ld-%02ld-%02ld prio %ld",
                               (int32)cd.year, (int32)cd.month, (int32)cd.mday,
                               n->prio) > (LONG)sizeof(line))
            printf("cut: ");
        printf("%-8s %s\n", n->name, line);
    }
    IUtility->DeleteSkipList(list);     /* frees all nodes */
    return RETURN_OK;
}
```

Output on the running system `[Live]`:

```text
DRIVER: rejected
Boot     2026-12-25 prio -1
driver   1978-01-01 prio 5
pager    2026-12-24 prio 0
```

`driver` has no date tag. The default 0 is the valid date 1 January 1978. A real program needs another default, or a test with `FindTagItem()`, which can tell "absent" from "zero".

---

## When to Use What

| Task | Use | Not |
|---|---|---|
| Compare names as a user sees them | `Stricmp()` | `strcasecmp()`, which knows ASCII only in the C locale |
| Compare keywords of a file or protocol | `strcasecmp()` or your own ASCII comparison | `Stricmp()`, depends on the user's language |
| Sort for display in the order of a language | `ILocale->StrnCmp()` with a collation type | `Stricmp()` |
| Some hundred sorted items, walked and searched | skip list | sorting an exec list again and again |
| Cache with few hot keys | splay tree with a mutex | splay tree with a shared semaphore |
| Large nodes that you allocate yourself | AVL tree of exec | skip list |
| Formatted text in a library | `ASPrintf()`, `SNPrintf()` | newlib without its initialization |

---

## Pitfalls

### 1. One Test for Both Kinds of Result

```c fragment
/* Wrong: SNPrintf() returns 8 for 7 characters, so a text that just fits is reported as cut */
if (IUtility->SNPrintf(buf, sizeof(buf), "%s", name) >= sizeof(buf))
/* Right */
if (IUtility->SNPrintf(buf, sizeof(buf), "%s", name) > (LONG)sizeof(buf))
```

The reverse mistake, `>` with `Strlcpy()`, does harm: it misses the loss of one character.

### 2. Calling `h_Entry`

`hook->h_Entry(hook, obj, msg)` works in every test with native programs and crashes with the first 68k client.

### 3. A Key on the Stack

```c fragment
/* Wrong: the list keeps the pointer, the array is gone after the return */
TEXT key[32];
IUtility->Strlcpy(key, name, sizeof(key));
return IUtility->InsertSkipNode(list, key, sizeof(struct Note));
```

The next search compares with whatever is on the stack. The list looks unsorted, or the hook crashes.

### 4. `sizeof` of the Extra Data Only

`InsertSkipNode()` wants the size of the whole extended node, `InsertSplayNode()` the size of the extra data. Four bytes for a skip node gave NULL and `INSERTNODE_TOO_SHORT` `[Live]`. A size between `sizeof(struct SkipNode)` and the real structure is accepted, and the program then writes beyond the node.

### 5. Reading New Nodes

The extra space is not cleared: fresh nodes contained old data `[Live]`. Set every field.

---

## What Programmers From Other Systems Get Wrong

- **POSIX:** `SNPrintf()` is not `snprintf()`: 16-bit `%d`, NUL counted, no `%f`, no size query with length 0. `MoveMem()` has the arguments in reverse.
- **POSIX:** the epoch is 1 January 1978 and the count is unsigned.
- **3.x:** a hook function with register arguments (`__reg`, `__asm`) becomes a plain C function with the order hook, object, message.
- **3.x:** `UMult32()` and the other math routines are gone from the interface. 68k programs were not tested.

## Unknown or Not Tested

- Whether versions after 54.2 refuse duplicate keys in a skip list.
- Behavior of the four locale-dependent methods with languages other than English.
- Timing on real hardware.

## References

- SDK 54.25: `interfaces/utility.h`, `utility/tagitem.h`, `utility/hooks.h`, `utility/pack.h`, `utility/data_structures.h`, `utility/random.h`, `utility/message_digest.h`, `utility/date.h`, `utility/name.h`, `utility/utility.h`
- SDK 54.25 autodocs: `utility.doc`, `exec.doc/RawDoFmt`

## See Also

- [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)
- [Memory](../03_exec/memory.md)
- [Writing a Library](../04_executables/writing_a_library.md)
- [68k Code and Petunia](../04_executables/petunia_68k.md)
- [AmigaOS 3.x API Coverage](../15_references/os3_api_coverage.md)
