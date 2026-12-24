[← Home](../README.md) · [Libraries](README.md)

# utility.library — Tags, Hooks, Strings, UTF-8, Sorted Containers

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; utility.library 54.1 and 54.2 (FE Update 2)

## Overview

utility.library is a collection of small services that nearly every program and library needs: walking a list of *tags*, the name-and-value pairs that most system calls accept; calling a *hook*, a function that one program hands to another; copying and formatting strings, converting dates, handling UTF-8 text, and keeping sorted lists. It is part of the kernel image and always present.

Much of this looks like the C library, and an ordinary program can use either: the C library if the code shall be portable, utility.library for tags, hooks and text that follows the language of the user. The difference is that utility.library belongs to the system, not to your program. It is therefore the only C-library-like service for code that has no C library: shared libraries, devices, handlers. It is also under everything else. It starts before all disk-based modules, had 121 openers on an idle desktop, and tag lists and hook calls all over the system pass through its functions.[^openers]

The functions are simple, but some details differ from C and from each other. Copy "abcdef" into a buffer of 4 bytes. `Strlcpy()` returns 6, `SNPrintf()` returns 7, and both leave "abc". One counts the final NUL and the other does not, so the test for "was it cut?" is `>=` for one and `>` for the other. A program that gets this wrong works until a string has exactly the size of the buffer.

If you know the library from 3.x, little is missing. Of 38 functions of 3.1, 32 have the same name. The six missing ones are the 32-bit and 64-bit multiply and divide routines, which existed because the 68000 had no such instructions; C operators replace them. OS 4 added 37 methods ([API Coverage](../15_references/os3_api_coverage.md)), most of them for strings, UTF-8 and sorted containers.

You should know what an interface is, see [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md).

---

## Basic Use

A function that accepts tags, as most functions of the system do:

```c fragment
#define NOTE_Prio (TAG_USER + 1)

static int32 priority_of(const struct TagItem *tags)
{
    return (int32)IUtility->GetTagData(NOTE_Prio, 0, tags);  /* 0 if the tag is absent */
}
```

Formatting a string into a buffer:

```c fragment
TEXT line[24];

if (IUtility->SNPrintf(line, sizeof(line), "%ld files", count) > (LONG)sizeof(line))
    printf("text was cut\n");                   /* count is an int32: %ld, not %d */
```

Both are excerpts. `IUtility` is opened by the C startup code; the [complete example](#complete-example-a-sorted-registry-with-tags) uses both and says what a library has to do.

### When to Use What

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

When locale.library starts, it replaces four methods of `IUtility` for the whole system: `Stricmp`, `Strnicmp`, `ToLower` and `ToUpper`. All others stay in the kernel. The mechanism is `SetMethod()`, see [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md).

So the result of `Stricmp()` depends on the language of the user, and it changes during the boot. Do not build a file format or a protocol on this order. The four functions also work with single bytes of the system character set, never with UTF-8: `ToUpper(0xE4)` gives `0xC4`, ä to Ä in ISO-8859-1.[^replaced]

---

## Tags

A tag list is an array of `struct TagItem`, two 32-bit words each. The control tags are resolved by the functions, not by you:[^tags]

| Tag | Value | Effect |
|---|---|---|
| `TAG_DONE` | 0 | end |
| `TAG_IGNORE` | 1 | skip this item |
| `TAG_MORE` | 2 | go on at the array in `ti_Data`; this array ends here |
| `TAG_SKIP` | 3 | skip this item and the next `ti_Data` items |

`NextTagItem()` hides all four, and it is the only correct way to walk a list:

```c fragment
struct TagItem *state = (struct TagItem *)tags, *tag;

while ((tag = IUtility->NextTagItem(&state)) != NULL) {
    switch (tag->ti_Tag) {
        case NOTE_Date: date = tag->ti_Data;        break;
        case NOTE_Prio: prio = (int32)tag->ti_Data; break;
        /* unknown tags are ignored */
    }
}
```

<img src="assets/taglist_control_tags.svg" width="900" alt="Two arrays of tag items: the first with NOTE_Prio 5, TAG_IGNORE, TAG_SKIP 1, a skipped NOTE_Date and TAG_MORE pointing to the second with NOTE_Date 0, NOTE_Prio 0 and TAG_DONE; NextTagItem() returns NOTE_Prio 5, NOTE_Date 0 and NOTE_Prio 0">

*A constructed list with all four control tags. Whoever builds the first array decides what is chained behind it; here these are defaults, which lose against every item before them.*[^tagpicture]

`CloneTagItems()` gives a flat copy: control tags resolved, chained lists appended, duplicates kept. `CloneTagItems(NULL)` gives an empty list and not NULL.

`GetTagData()` returns the **first** match. If two arrays are chained with `TAG_MORE`, the items of the first array win, so a list of defaults belongs in the second. The lookup is a linear search, so for a method with many attributes walk the list once with `NextTagItem()` and a `switch` instead of calling `GetTagData()` for each attribute.

Watch the sizes. `AllocateTagItems(n)` gives exactly `n` slots. The word behind them is foreign memory, so `n` must include the place for `TAG_DONE`. And `ti_Data` has 32 bits: a 64-bit value goes in by pointer, or as two tags.

### Tables Instead of Code: `PackStructureTags()`

`PackStructureTags()` copies tags to the fields of a structure, driven by a table from the macros in `utility/pack.h`. It truncates without a message: a tag value of 70,000 for a `PKCTRL_UWORD` field arrived as 4464. The table has 13 bits for the offset of a field and 10 bits for the distance of a tag from its base, so a structure beyond 8 KB cannot be described.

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

The structure is that of 3.x; the calling side changed. There, `h_Entry` was jumped to with the arguments in `a0`, `a2` and `a1`, and a small assembler stub moved them to the stack for C. On OS 4 you write a normal C function `uint32 f(struct Hook *, APTR object, APTR message)` and put it into `h_Entry`. No stub, and no `h_SubEntry` trick.

You call it with `CallHookPkt()` and never through the pointer, because the entry can be 68k code. The function asks exec what kind of memory the address belongs to and starts the emulator if necessary. Details are in [68k Code and Petunia](../04_executables/petunia_68k.md#function-pointers-from-both-worlds). `CallHook()` is the variant that takes the message as arguments and builds it on the stack.

The check is cheap, the change of worlds is not. For a function that returns at once, the emulator needed:[^hooks]

| Call | Time |
|---|---|
| directly through a pointer | 7 ns |
| `CallHookPkt()`, native entry | 29 ns |
| `CallHookPkt()`, 68k entry | 745 ns |

---

## Strings Without a C Library

| Method | Result | Text was cut if |
|---|---|---|
| `Strlcpy()`, `Strlcat()` | length it would have had, **without** NUL | `result >= size` |
| `SNPrintf()`, `VSNPrintf()` | length it would have had, **with** NUL | `result > size` |
| `ASPrintf()`, `VASPrintf()` | new string, release with `IExec->FreeVec()` | never; NULL if no memory |

### Measuring a Length

The C idiom `snprintf(NULL, 0, …)` fails here. The autodoc says that a NULL buffer for `SNPrintf()` still gives the size, but this is only true with a buffer size above zero: `SNPrintf(NULL, 0, "%s", "abc")` returns 0, and `SNPrintf(NULL, 100, "%s", "abc")` returns 4. `ASPrintf()` avoids the question.[^strings]

### The Format Is Not That of C

The format is that of `RawDoFmt()`. Without `l`, integers are 16 bits wide, and the arguments are read from memory in sequence. One wrong size shifts everything after it:[^format]

| Format and arguments | Output |
|---|---|
| `"%d"` with 70000, first in the list | `1`, and all following values are wrong |
| `"%ld"` with 70000 | `70000` |
| `"%lld"` with 5000000000 | `5000000000` |
| `"%05ld"` with −42 | `-0042` |
| `"%f"` with 1.5 | `f`: floating point is not supported; use `snprintf()` of C |

In the first line, 70000 is `0x00011170`, and `%d` takes only the upper half, `0x0001`. The lower half is left over for the next format:

<img src="assets/rawdofmt_shift.svg" width="760" alt="The bytes 00 01 11 70 of the argument 70000 and the next argument. Two formats %ld take four bytes each and print the right values. A format %d takes only two bytes and prints 1, and the next %ld reads half of each argument">

*After one `%d`, every following format reads two bytes too early.*

Always write `%ld`, `%lu`, `%lx`, and `%lc` for characters. A compiler cannot check this: its warnings follow the rules of C.

### Memory

`SetMem()`, `ClearMem()` and `MoveMem()` are `memset()` and `memmove()`. `MoveMem()` has source and destination in the order of `CopyMem()`, the reverse of C, and handles overlapping areas in both directions. In the emulator they were no faster than newlib. They can use cache instructions and get slow on memory that is not cacheable, such as device registers and apertures.[^memory]

---

## UTF-8

Version 54 has eleven functions to convert, count, validate and compare Unicode text. They work with UTF-8 strings and with arrays of `int32`, called UCS-4 here. Their case tables come from Unicode and not from locale.library. They are tools for a program that handles UTF-8 itself, for example text from the network. The system does not speak UTF-8; its [character sets](locale_and_charsets.md) are another subject.

Results to know before you rely on them:[^utf8]

| Input | Result |
|---|---|
| `C0 AF` (overlong), `ED A0 80` (surrogate), `61 E4 62` (ISO-8859-1) | `UTF8Count(…, TRUE)` gives −1 for each |
| `UTF8Stricmp()` of ä and Ä, α and Α | 0, equal |
| `UTF8Stricmp()` of ß and "ss" | not equal: only one-to-one mappings |
| `UTF8Stricmp()` with an invalid string | `0x7FFFFFFF`, which looks like "greater" |
| `UTF8toUCS4()` into a buffer that is too small | −2, and what fits is stored with a terminator |
| `61 E4 62` with `UTF_INVALID_SUBST_FFFD` | `61 FFFD`: the valid `b` is **swallowed** |

The last line matters when you want to repair bad text. The lead byte `E4` promises three bytes, and the decoder consumed the valid character after it. For text that may be ISO-8859-1, test the whole string with `UTF8Count(s, TRUE)` first and decide then. Do not repair it with the substitution flag.

Buffer sizes are in **bytes** on both sides. For a string of `n` characters, UCS-4 needs `(n + 1) * 4` bytes and UTF-8 at most `4 * n + 1`.

---

## Sorted Containers: Skip List and Splay Tree

Both hold nodes sorted by a key. You supply a hook that compares two keys. The library allocates the nodes.[^containers]

| | Skip list | Splay tree |
|---|---|---|
| Structure | linked list with random shortcuts | binary tree that moves each found node to the top |
| Your data | extend `struct SkipNode`, give the full size | separate area, pointer in `sn_UserData` |
| Walk in order | `GetFirstSkipNode()`, `GetNextSkipNode()` | not possible with the public methods |
| Duplicate key | **accepted** in 54.1 and 54.2, see below | refused, `st_Error` is `INSERTNODE_DUPLICATE_KEY` |
| Find | does not reorganize the list | **changes the tree** |
| Safe from | 50 | 53.2 for creation, 53.5 for `RemoveSplayNode()` |

Which one is faster depends on what you ask for. With 10,000 nodes, random 8-character keys and a `strcmp()` hook, one operation took this long in the emulator:

| 10,000 nodes | Insert | Find any | Find among 5 hot keys |
|---|---|---|---|
| skip list, `max_levels` 4 | 9.3 µs | 15.3 µs, 305 comparisons | — |
| skip list, `max_levels` 10 | 3.2 µs | 1.6 µs, 26 comparisons | — |
| skip list, `max_levels` 16 | 3.1 µs | 1.6 µs, 25 comparisons | — |
| splay tree | 3.5 µs | 2.7 µs, 44 comparisons | 0.4 µs, 7 comparisons |

<img src="assets/skip_list_levels.svg" width="900" alt="Skip list with eight sorted nodes and four levels: every node is in the chain of level 1, fewer nodes reach each higher level; a search for the key p runs along level 4 to the node k, steps down one level and reaches p along level 3">

*The principle, not the memory of the library: a linear list in which each node has a search table of random height. The search shown is the usual one for this structure; the order of steps inside utility.library was not read.*[^skippicture]

**`max_levels` is a limit on the size of the list.** With 4 levels and 1000 nodes a search needs 29 to 49 comparisons, with 10,000 nodes 301 to 336: it degrades to a linear search. Use about log2 of the largest expected size. More costs little. The document allows 1 to 32 and calls values below 4 "practically useless".

The splay tree pays for its reorganization and wins when the same few keys are asked again and again. That is a cache.

Neither has a lock: if several tasks use one, protect it yourself. For the splay tree **a search is a write**: `FindSplayNode()` needs exclusive access. A shared semaphore would corrupt it, and the `const` in its prototype is misleading. For the skip list the document says nothing about several readers at the same time. Use exclusive access there too, unless you accept the risk.

### Duplicate Keys

The autodoc says that keys of a skip list must be unique and that a duplicate "will be treated as an error". Versions 54.1 and 54.2 do not do that. Two inserts of the key "k" gave two nodes and `sl_Error` 0. The walk showed both, `FindSkipNode()` found the first, and `RemoveSkipNode()` had to be called twice. Search before you insert if you need unique keys, and do not rely on duplicates: another version may follow the document.

### Other Containers

exec has an AVL tree with nodes in your own memory (`IExec->AVL_AddNode()` and others). For a plain exec list, `SortList()` and `SortMinList()` exist from V54.2, which FE Update 2 has. The interface of 54.1 **ends** before them, and a call would run into foreign memory. Test the version of `UtilityBase` first, as shown in [Interface Catalog](../15_references/interface_catalog.md).

---

## Dates, Random Numbers, SHA-1, Named Objects

**Dates.** `Amiga2Date()` and `Date2Amiga()` convert seconds since 1 January 1978, unsigned. The end is 7 February 2114, 06:28:15. `CheckDate()` returns 0 for a bad date, and also for the valid date 1 January 1978, 00:00:00. It rejects 29 February 2100 and hour 24, but accepts the year 2200 with a result that has overflowed. Check the year yourself.

**`Random()`** keeps its state in your own `struct RandomState`, so tasks do not disturb each other. A state of 0, 0 gives 2147483647 forever. Two seeds that are near each other give first numbers that are near each other: the seeds (1500000000, 5) and (1500000001, 5) began with 1941154288 and 1941202559. If you seed with the time, as recommended, discard the first value. Do not use it for keys or passwords.

**SHA-1** comes as `MessageDigest_SHA_Init()`, `_Update()`, `_Final()`; "abc" gives the published value `a9993e36…9cd0d89d`. SHA-1 is broken against deliberate collisions. It is good enough to detect damage. For security use AmiSSL.

**`GetUniqueID()`** counts up from the start of the system and can be called in interrupts.

**Named objects** are a registry of counted objects, by default without case. The root namespace is public; on an idle desktop you find `DataTypesList`, `IPrefs_SwapMouseButtons` and `IPrefs_ScrollWheelMultiplier` in it. `FindNamedObject()` increases a count, `ReleaseNamedObject()` decreases it. For memory shared between programs exec offers named memory, for exclusion named semaphores: see [Synchronization](../03_exec/synchronization.md).[^small]

---

## Complete Example: A Sorted Registry With Tags

Notes sorted by name, without regard to case. The program uses a hook, a tag function of its own with `VARARGS68K`, a skip list with extended nodes, dates, and both kinds of truncation test. `IUtility` is opened by the startup code of newlib. In a library do it by hand with `OpenLibrary("utility.library", 53)` and `GetInterface()`.

The list stores only the **pointer** to the key, and the key must stay valid as long as the node. The example inserts with a temporary key and then sets `sn_Key` to an equal copy inside the node. This works, but it is outside the letter of the document, which says "You may not change the keys", because a change of the order damages the list. Here the order cannot change, because the old and the new key are equal. If you want to stay inside the rule, allocate the key string yourself before the insert and free it after the node is removed.[^key]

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

```text
DRIVER: rejected
Boot     2026-12-25 prio -1
driver   1978-01-01 prio 5
pager    2026-12-24 prio 0
```

`driver` has no date tag. The default 0 is the valid date 1 January 1978. A real program needs another default, or a test with `FindTagItem()`, which can tell "absent" from "zero".

---

## Best Practices

1. Walk tag lists with `NextTagItem()` only; read many attributes in one pass.
2. Call hooks with `CallHookPkt()`.
3. Write `l` in every integer format: `%ld`, `%lu`, `%lx`, `%lc`.
4. Compare the result of `Strlcpy()` with `>=`, that of `SNPrintf()` with `>`.
5. Use `ASPrintf()` when you do not know the length, and release with `IExec->FreeVec()`.
6. Do not build files or protocols on the order of `Stricmp()`.
7. Give `CreateSkipList()` about log2 of the expected number of nodes as `max_levels`.
8. Protect containers with a mutex; for a splay tree also while searching.
9. Keep the key inside the node, or alive as long as the node.

---

## Pitfalls and Antipatterns

### 1. One Test for Two Kinds of Result

```c fragment
TEXT buf[8];

/* Wrong: SNPrintf() returns 8 for 7 characters, so a text that just fits is reported as cut */
if (IUtility->SNPrintf(buf, sizeof(buf), "%s", name) >= (LONG)sizeof(buf))
/* Right */
if (IUtility->SNPrintf(buf, sizeof(buf), "%s", name) > (LONG)sizeof(buf))
```

The reverse mistake, `>` with `Strlcpy()`, does harm: it misses the loss of one character.

### 2. The Direct Hook: Calling `h_Entry`

```c fragment
result = hook->h_Entry(hook, obj, msg);                 /* wrong */
result = IUtility->CallHookPkt(hook, obj, msg);         /* right */
```

`hook->h_Entry(hook, obj, msg)` works in every test with native programs and crashes with the first 68k client.

### 3. The Short Format: `%d` for a 32-Bit Value

```c fragment
IUtility->SNPrintf(buf, sizeof(buf), "%d of %d", done, total);      /* wrong */
IUtility->SNPrintf(buf, sizeof(buf), "%ld of %ld", done, total);    /* right */
```

Both numbers are wrong in the first line, because `%d` reads 16 bits, see [The Format Is Not That of C](#the-format-is-not-that-of-c).

### 4. The Stack Key: a Key That Dies Before the Node

```c fragment
/* Wrong: the list keeps the pointer, the array is gone after the return */
TEXT key[32];
IUtility->Strlcpy(key, name, sizeof(key));
return IUtility->InsertSkipNode(list, key, sizeof(struct Note));
```

The next search compares with whatever is on the stack. The list looks unsorted, or the hook crashes.

### 5. The Short Node: `sizeof` of the Extra Data Only

```c fragment
struct Note { struct SkipNode node; uint32 date; };

IUtility->InsertSkipNode(list, key, sizeof(uint32));        /* wrong: extra data only */
IUtility->InsertSkipNode(list, key, sizeof(struct Note));   /* right */
```

`InsertSkipNode()` wants the size of the whole extended node, `InsertSplayNode()` the size of the extra data. Four bytes for a skip node give NULL and `INSERTNODE_TOO_SHORT`. A size between `sizeof(struct SkipNode)` and the real structure is accepted, and the program then writes beyond the node.

### 6. The Unwashed Node: Reading Fields You Did Not Set

The extra space is not cleared, and fresh nodes contain old data. Set every field.[^nodes]

---

## Compared with Other Systems

| Subject[^computil] | AmigaOS 4 | AmigaOS 3.x | C and POSIX | Windows | Where the comparison ends |
|---|---|---|---|---|---|
| Open list of parameters | tags | tags | `setsockopt()`: one option for each call, with its length | `STARTUPINFOEX` attribute list | unknown tags are ignored without an error |
| Callback | `struct Hook`, `CallHookPkt()` | the same, with a register stub | function pointer and `void *` | function pointer and `LPARAM` | a hook may contain 68k code |
| Bounded copy | `Strlcpy()` | none; `Strncpy()` in 3.2 | `strlcpy()` of BSD, in POSIX since 2024 | `StringCchCopy()` | |
| Format into a buffer | `SNPrintf()` | `RawDoFmt()` of exec; `VSNPrintf()` in 3.2 | `snprintf()` | `StringCchPrintf()` | 16-bit `%d`, no `%f` |
| Sorted container | skip list, splay tree | AVL trees in exec 45, removed again in 3.1.4 | `tsearch()` | `RtlInsertElementGenericTable()` in the kernel | |
| Epoch | 1 January 1978 | the same | 1 January 1970 | 1 January 1601 | |

`SNPrintf()` is not the `snprintf()` of POSIX: 16-bit `%d`, NUL counted, no `%f`, no size query with length 0. `MoveMem()` has the arguments in reverse. The epoch is 1 January 1978, and the count is unsigned.

In 3.x sources, a hook function with register arguments (`__reg`, `__asm`) becomes a plain C function with the order hook, object, message. `UMult32()` and the other math routines are gone from the interface. 68k programs that call them were not tested.

---

## Unknown or Not Tested

All times are from an emulator, and none is known for real hardware. The four methods that locale.library replaces were tried with English only. Whether versions after 54.2 refuse duplicate keys in a skip list is open.

---

## References

- SDK 54.25: `interfaces/utility.h`, `utility/tagitem.h`, `utility/hooks.h`, `utility/pack.h`, `utility/data_structures.h`, `utility/random.h`, `utility/message_digest.h`, `utility/date.h`, `utility/name.h`, `utility/utility.h`
- SDK 54.25 autodocs: `utility.doc`, `exec.doc/RawDoFmt`

## See Also

- [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)
- [Memory](../03_exec/memory.md)
- [Writing a Library](../04_executables/writing_a_library.md)
- [68k Code and Petunia](../04_executables/petunia_68k.md)
- [AmigaOS 3.x API Coverage](../15_references/os3_api_coverage.md)

[^openers]: Counted on the emulated X5000 with 54.1. The two results for "abcdef" were measured there too, and agree with `utility.doc`.
[^replaced]: All slots of the interface were checked on the emulated X5000: these four point into `LIBS:locale.library`, the others into the kernel. The autodoc only hints at it, in `utility.doc/Stricmp`.
[^tags]: `utility/tagitem.h`; the behavior of the functions was measured with 54.1. Finding the sixth item of a list with chaining took 105 ns in the emulator. Bits of the pack table: `utility/pack.h`.
[^hooks]: Emulated X5000, so only the ratios are of interest. How the entry is recognized: `utility.doc/CallHookPkt`.
[^strings]: Table: `utility.doc`. `SNPrintf()` with NULL was measured with 54.1 and 54.2.
[^format]: Measured on the emulated X5000; the default of 16 bits is in `exec.doc/RawDoFmt`. What the format after the `%d` reads, as drawn in the picture, is derived. The document gives `ll` "since 54.1". It worked with exec 53.89, where locale.library has replaced `RawDoFmt()`; before locale.library is loaded this was not tested.
[^memory]: Emulated X5000: 1 MB took 102 to 108 µs to clear with either, and 333 to 341 µs to copy with `memcpy()`, `CopyMem()` or `MoveMem()`. Slow memory: `utility.doc/SetMem`.
[^utf8]: Measured on the emulated X5000. Case tables: `utility.doc/UTF8Stricmp`.
[^containers]: Versions, limits and access rules: `utility.doc`, under `CreateSkipList` and `CreateSplayTree`. Times and comparisons were measured on the emulated X5000; the comparisons vary from run to run because the shortcuts are random. Duplicate keys were tried with 54.1 and 54.2, the latter on the emulated X5000 and Pegasos II.
[^small]: `utility.doc`; dates, random numbers, the digest and the three named objects were checked on the emulated X5000.
[^key]: `utility.doc/InsertSkipNode`. The example was run on the emulated X5000.
[^nodes]: Both pitfalls with nodes were seen on the emulated X5000.
[^computil]: 3.x: `utility.doc`, `exec.doc`, `exec_lib.sfd` and the release notes of exec in the [NDK 3.2](https://aminet.net/dev/misc/NDK3.2.lha); hooks: [ROM Kernel Reference Manual: Libraries](https://archive.org/stream/1990-beats-steve-amiga-rom-kernel-ref-3rd/1990-beats-steve-amiga-rom-kernel-ref-3rd_djvu.txt). C and POSIX: [N1570](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n1570.pdf) for the callback of `thrd_create()`, [`strlcpy()`](https://pubs.opengroup.org/onlinepubs/9799919799/functions/strlcpy.html) and [the Epoch](https://pubs.opengroup.org/onlinepubs/9799919799/basedefs/V1_chap04.html) in POSIX, [`strlcpy()` in OpenBSD](https://man.openbsd.org/strlcpy.3), [setsockopt(3p)](https://man7.org/linux/man-pages/man3/setsockopt.3p.html), [snprintf(3)](https://man7.org/linux/man-pages/man3/snprintf.3.html), [tsearch(3)](https://man7.org/linux/man-pages/man3/tsearch.3.html). Windows: [`STARTUPINFOEX`](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-startupinfoexw), [`EnumWindows()`](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-enumwindows), [`StringCchCopy()`](https://learn.microsoft.com/en-us/windows/win32/api/strsafe/nf-strsafe-stringcchcopyw), [`StringCchPrintf()`](https://learn.microsoft.com/en-us/windows/win32/api/strsafe/nf-strsafe-stringcchprintfw), [generic tables](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntddk/nf-ntddk-rtlinsertelementgenerictable), [`FILETIME`](https://learn.microsoft.com/en-us/windows/win32/api/minwinbase/ns-minwinbase-filetime).
[^tagpicture]: The list is constructed from the meaning of the control tags in `utility/tagitem.h` and was not run in this form; that `GetTagData()` returns the first match was measured.
[^skippicture]: `utility.doc/CreateSkipList` describes the structure as a linear list with a skip table for each node, whose size a probabilistic process decides.
