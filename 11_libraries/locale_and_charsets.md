[← Home](../README.md) · [Libraries](README.md)

# Locale and Character Sets — Catalogs, 8-Bit Text, UTF-8 at the Border

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; locale.library 54.2, diskfont.library 53.9, utility.library 54.1

## Overview

*Localization* means that a program speaks the language of its user: menus and messages in German or French, dates and numbers in the form that is usual in the country. AmigaOS 4 does this with locale.library. The program contains its texts in one language and asks the system for a *catalog*, a file with the same texts in the language of the user. The user chooses languages and country once, in the locale preferences, for all programs.

The second subject of this page is the *character set*, the rule that says which character a byte stands for. AmigaOS 4 uses 8-bit text: each character is one byte, and one byte has only 256 values, too few for all languages. The byte `0xA4` is therefore a currency sign on one system and a euro sign on the next. The text is the same, the program is the same; the user has chosen "english" on one and "english_ISO-8859-15" on the other.

AmigaOS 3.x did not have this problem because it had only one character set, ISO-8859-1, and translators of other languages replaced the fonts. AmigaOS 4 gave every text a **character set number**. It did not switch to Unicode. Data that comes from elsewhere can have another set: catalogs, fonts and keymaps carry their number, and the system converts them when they are loaded. UTF-8 exists only as a **format at the border**, in catalogs, in some file systems and in conversion functions. Screens, gadgets and `Text()` do not understand it.

For most programs this means: keep the built-in texts in pure ASCII, open a catalog, and convert text from the network or from modern files at the point where it enters or leaves.

If you know locale.library from 3.x, you know most of this one, because all 24 functions exist ([API Coverage](../15_references/os3_api_coverage.md)). New are `IsBlank()`, `FormatString32()` and two undocumented functions, `Locale_DateToStr()` and `Locale_StrToDate()`, plus everything about character sets. One of the new features is broken: asking `OpenCatalog()` for UTF-8 [crashes the calling program](#asking-for-utf-8-crashes).

---

## Basic Use

```c fragment
struct Catalog *cat = ILocale->OpenCatalog(NULL, "program.catalog",
    OC_BuiltInLanguage, "english",      /* language of the texts in the program */
    TAG_DONE);                          /* NULL is a normal result */

printf("%s\n", ILocale->GetCatalogStr(cat, 1, "Open file"));

ILocale->CloseCatalog(cat);             /* the strings are invalid from here */
```

`NULL` as the first argument means "the language settings of the user". The number 1 names the string in the catalog, and `"Open file"` is used if there is no catalog or no such string. The program does not have to know which of these cases it is in.

### When to Use What

| Task | Use |
|---|---|
| Texts of the program | catalog, built-in strings in ASCII; [Making a Catalog](making_catalogs.md) |
| Dates and numbers for people | [`FormatDate()`](#dates), [`%lD`](#format-strings), formats from `struct Locale` |
| Dates and numbers in files | fixed formats, never the locale |
| Convert between 8-bit sets and UTF-8 | mapping table and utility.library, see the [example](#complete-example-utf-8-at-the-border) |
| Unicode case-insensitive comparison | `UTF8Stricmp()` |
| Sort for display | `StrnCmp()` with `SC_COLLATE2` |
| File names from a UTF-8 source | convert first; what happens on disk depends on the [file system](../05_dos/handlers_and_filesystems.md) |

---

## Languages, Countries and Character Sets

The system works with 8-bit text in one default character set, chosen by the first language in the locale preferences. The country is a separate choice and decides about dates, numbers and currency.

```mermaid
flowchart TB
    P["Locale preferences: list of languages, one country"] --> L["First language driver, e.g. german_ISO-8859-15.language"]
    L --> C["Default character set: number 111"]
    L --> S["Sorting, case, names of days and months"]
    P --> R["Country file: date, number and currency formats"]
    P --> D["All languages in the list: directories to search for catalogs"]
    C --> F["Fonts opened without TA_CharSet"]
    C --> K["Characters from the keyboard"]
    C --> T["Catalogs, converted while loading"]
```

The number is the *MIBenum* of the IANA registry, a copy of which is in `L:CharSets/character-sets`:

| Number | Name | Note |
|---|---|---|
| 0 | none given | in a catalog file it means ISO-8859-1; under some language names of 3.x another set |
| 3 | US-ASCII | part of all supported sets |
| 4 | ISO-8859-1 | Western Europe, no euro sign |
| 5, 112 | ISO-8859-2, ISO-8859-16 | Central Europe |
| 106 | UTF-8 | only as a format of catalogs, never the system default |
| 111 | ISO-8859-15 | like 4 with the euro sign |
| 2104 | Amiga-1251 | Russian |

<img src="assets/charset_bytes.svg" width="860" alt="Matrix of four characters and three character sets: o with diaeresis is F6 in ISO-8859-1 and ISO-8859-15 and C3 B6 in UTF-8; the euro sign is missing in ISO-8859-1, A4 in ISO-8859-15 and E2 82 AC in UTF-8; the currency sign is A4 in ISO-8859-1, missing in ISO-8859-15 and C2 A4 in UTF-8; a CJK character exists only in UTF-8, as E6 97 A5">

*Read it by columns for the cost of a conversion: a red cell is a character that gets lost, and a row with different bytes is a text that looks wrong when the set is assumed and not known.*[^bytes]

`ObtainCharsetInfo()` of diskfont.library translates between number, name and Unicode table. It knows 258 sets by name, but `L:CharSets` contains only 34 tables, and without a table a set can neither be converted nor used for a font.

Not every language can be served this way, as the developers themselves say. The default set must be an 8-bit set whose positions 0 to 160 are those of ISO-8859-1. Languages that need more than the remaining 95 characters, such as Chinese or Japanese, are excluded, and so are right-to-left writing and combining characters.[^sets]

---

## Catalogs

A catalog is a file in the Interchange File Format (IFF, type `CTLG`) with numbered strings of one language. The program contains its strings in one language itself and asks for replacements.

### How `OpenCatalog()` Works

1. Take the list of preferred languages. A language from `OC_Language` comes before them.
2. If a language equals `OC_BuiltInLanguage` (default "english"), return NULL. The built-in strings are right. If you gave `OC_BuiltInCodeSet`, that set must match too. `OC_PreferExternal, TRUE` (V53.4) makes the library look on the disk even then, so that users can correct your texts; it works only together with an `OC_BuiltInCodeSet` other than 0 and 3.
3. Otherwise search `PROGDIR:Catalogs/<language>/<name>`, then `LOCALE:Catalogs/<language>/<name>`, then the same with the additions for UTF-8 and ASCII variants, then under the old name of the language ("deutsch" for "german").
4. Compare the version with `OC_Version`. It must be **equal**; 0, the default, accepts every version.
5. Convert the strings to the wanted character set. What does not exist there becomes `?`.

```mermaid
flowchart TD
    A["OpenCatalog(NULL, name, tags)"] --> L["Next language: OC_Language first,<br/>then the list of the user"]
    L --> B{"Equal to OC_BuiltInLanguage,<br/>and no OC_PreferExternal?"}
    B -->|"yes"| N1["NULL: the built-in<br/>strings are right"]
    B -->|"no"| S{"File found? PROGDIR:Catalogs, LOCALE:Catalogs,<br/>UTF-8 and ASCII variants, old language name"}
    S -->|"no"| M{"More languages?"}
    M -->|"yes"| L
    M -->|"no"| N2["NULL, IoErr() 205"]
    S -->|"yes"| V{"OC_Version 0,<br/>or equal to the file?"}
    V -->|"no"| N3["Not accepted:<br/>NULL in our test"]
    V -->|"yes"| C["Convert the strings to the wanted set,<br/>missing characters become ?"]
    C --> OK["Catalog, cat_CodeSet<br/>is the set of the strings"]
```

*Three of the four ends are NULL, and none of them is an error of your program.*

NULL is a normal result. A user whose language is "english-british" gets it whenever there is no such catalog, with `IoErr()` 205. Pass the NULL on: `GetCatalogStr(NULL, id, default)` returns the default.

Nor does a catalog that is not NULL prove that a translation was found. From V52.2 the result can be a catalog that contains only your own strings in another character set, with a version number from `OC_BuiltInVersion`.[^opencatalog]

### What a Conversion Loses

A test catalog in UTF-8 contains `Größe: 5 €` and `日 č`. Opened on a system with ISO-8859-1, it gives this:[^conversions]

| Tags in addition to `OC_Language, "german"` | `cat_CodeSet` | String 0 | String 1 |
|---|---|---|---|
| none | 4 | `Größe: 5 ?` | `? ?` |
| `OC_BuiltInCodeSet, 4` | 4 | `Größe: 5 ?` | `? ?` |
| `OC_WantedCodeSet, 111` | 111 | `Größe: 5 €`, euro as `A4` | `? ?` |
| `OC_Version, 3` (the real one) | 4 | as in the first line | |
| `OC_Version, 2` | NULL | built-in string | |
| `OC_WantedCodeSet, 106` | **crash** | | |

The umlauts survive, the euro sign survives only if you ask for set 111, and the other characters never do.

### Asking for UTF-8 Crashes

The document says that from V52.2 `OpenCatalog()` can convert to UTF-8. A program that shows Unicode text itself would want exactly that. In locale.library 54.2 the call ends with a memory access to address 0. The task is suspended inside the library, and when we tried it, the whole desktop stopped responding afterward.

The reason is visible in the code. For the names of the catalog directories there are three tables of 13 suffixes each: normal, UTF-8 and US-ASCII. The search starts with the last entry, number 12. In the normal table this is an empty string. In the tables for UTF-8 (106) and US-ASCII (3) the entry is NULL, and the library passes it to `strlen()`. So the crash does not depend on the catalog. It happens as soon as a search on disk begins for a plain file name and `OC_WantedCodeSet` 106 or 3.[^crash]

FE Updates 2 and 3 keep version 54.2, so the crash remains there. **Do not use these two values.** Open the catalog normally and convert it yourself, as in the example below. This loses characters which the system set does not have.

### Character Sets of the Shipped Catalogs

The 1073 catalogs in `LOCALE:Catalogs` are almost all in 8-bit sets. One, the only Hebrew catalog, is in UTF-8. 133 say 0, "not given", and two have no such chunk.

Your program does not see the 0: `OpenCatalog()` reports 4 for such catalogs in `cat_CodeSet`. Only a tool that reads catalog files itself must interpret it. It means 4 for the English language names. For the names of 3.x the library assumes the set that was usual then, for example ISO-8859-7 for "greek" and Amiga-1251 for "russian".[^shipped]

---

## Making a Catalog

Two text files are written by people, two files are made by a tool, `CatComp` from the SDK or `flexcat` on a cross-compiler:

| File | Written or made by | Contains |
|---|---|---|
| `program.cd`, the catalog description | programmer | name, number, length limits and English text of each string |
| `program_strings.h` | tool, from the `.cd` | the numbers and the built-in strings for the C source |
| `german.ct`, a catalog translation | translator, one per language | header lines and the translated texts |
| `program.catalog` | tool, from the `.cd` and one `.ct` | the loadable catalog of one language |

**[Making a Catalog](making_catalogs.md) shows all four files for one program, the commands that were run, a makefile rule and how to test the result.** Between the programmer and the translator there is one place where a mistake slips through:

```mermaid
flowchart TB
    subgraph P["programmer"]
        cd["write program.cd"]
        build["compile the program"]
    end
    subgraph T["translator"]
        ct["write german.ct<br/>with language and codeset"]
    end
    subgraph C["CatComp or flexcat"]
        hdr["make program_strings.h"]
        cat["make program.catalog"]
    end
    subgraph R["running program"]
        open{"OpenCatalog()<br/>finds a catalog?"}
        use["translated text"]
        def["built-in text"]
    end
    cd --> hdr --> build --> open
    cd --> ct
    cd --> cat
    ct -->|"codeset line: nobody checks it"| cat
    cat --> open
    open -->|yes| use
    open -->|no| def
```

The translator's file begins with three header lines:

```text
## version $VER: program.catalog 1.0 (1.2.2026)
## language german
## codeset 111
```

- `language` is the **English** name. Names in the language itself, like "deutsch", belong to 3.x.
- `codeset` must be the set in which the file was **saved**. Nothing checks this. A file edited on a modern system is usually UTF-8: write 106, or convert the file.
- **106 in the file is safe.** While loading, the library converts the texts to the set of the user and replaces what that set lacks by `?`, as [What a Conversion Loses](#what-a-conversion-loses) shows. The [crash](#asking-for-utf-8-crashes) concerns only a program that passes `OC_WantedCodeSet, 106`.
- The tools leave out strings that are identical with the built-in text. A missing number is therefore normal.
- Never change the meaning of a number. Raise the version and ask for it with `OC_Version`; otherwise an old catalog shows wrong texts in the right places.

The catalog belongs into `Catalogs/<language>/` next to the program: [`PROGDIR:`](../00_overview/glossary.md), where the search starts, is the directory from which the running program was loaded. A program with a window takes its gadget labels, its title and its menu from the catalog in the same way as the fragment under [Basic Use](#basic-use); [A Complete ReAction Application](../08_gui/reaction_application.md) is such a program.[^tools]

### Format Strings

Word order differs between languages, so a translation must be able to swap arguments. `FormatString()` can, and the table below was measured with it.

For the other formatting functions we have only a conclusion. locale.library replaces the `RawDoFmt()` of exec with its own ([SetMethod(): Replacing a Function](../03_exec/libraries_and_interfaces.md#setmethod-replacing-a-function) shows the replaced vector), so functions that format through `RawDoFmt()`, such as `Printf()` of dos and `SNPrintf()` of utility, should accept the same commands; this was not tested. The `printf()` of a C library is another implementation: `%lD` and `%1U$s` are not C, and whether newlib accepts `%2$s` was not tested here. Format a translated text with `FormatString32()`, or keep its arguments in a fixed order.[^format]

| Format | Arguments | Result |
|---|---|---|
| `%2$ld %1$s %1U$s` | "word", 5 | `5 word Word` |
| `%ld %lD` | 1234567 twice | `1234567 1,234,567` |
| `%lx %lX` | 0xABC twice | `ABC abc`: the reverse of C |

`FormatString()` reads 16-bit values without `l`. `FormatString32()` (V51.12) reads 32 bits and is the better choice for new code.

### Dates

`FormatDate()` writes a date in the form of the user's country. It delivers the text character by character to a [hook](utility_library.md), a structure with a function pointer; the last character is the terminating zero:[^dates]

```c fragment
/* Fragment: the present date and time in the short form of the country. */
static TEXT text[64];
static uint32 used;

static void put_char(struct Hook *hook, struct Locale *locale, TEXT c)
{
    (void)hook;
    (void)locale;
    if (used < sizeof(text) - 1)
        text[used++] = c;
}

struct Hook hook = { .h_Entry = (HOOKFUNC)put_char };
struct Locale *locale = ILocale->OpenLocale(NULL);
struct DateStamp now;

IDOS->DateStamp(&now);
used = 0;
ILocale->FormatDate(locale, locale->loc_ShortDateTimeFormat, &now, &hook);
text[used] = '\0';                      /* in case the text was cut */
ILocale->CloseLocale(locale);
```

The second argument is a template in the style of `strftime()`; `loc_DateTimeFormat` and `loc_ShortDateTimeFormat` of `struct Locale` are the two that the user has chosen with the country. The date is a `struct DateStamp`, the form in which DOS reports the dates of files.

---

## Comparing and Sorting

Where does `ö` belong in a list? `StrnCmp()` has three answers, here with the English driver and ISO-8859-1:[^sorting]

| Pair | `SC_ASCII` | `SC_COLLATE1` | `SC_COLLATE2` |
|---|---|---|---|
| `o`, `ö` | less | **equal** | less |
| `ö`, `z` | **greater** | less | less |
| `e`, `E` | equal | equal | less |
| `_`, `a` | greater | less | less |

**`SC_COLLATE2` is for lists that a user reads.** It distinguishes accents and case only if the letters are the same otherwise. `SC_COLLATE1` is for searching without regard to accents. `SC_ASCII` is what `Stricmp()` of [utility.library](utility_library.md) does, and it places `ö` behind `z`.

The results depend on the first language of the user. Do not store data in this order, or a change of the preferences breaks a binary search.

---

## Text on the Screen

A string is bytes; the font gives them a meaning. If a string is not in the default set, the font must be opened for its set, with `TA_CharSet` in a `struct TTextAttr`. diskfont then takes a bitmap font of this set, or renders the glyphs of an outline font with the mapping table. A menu of `menu.class` has the attribute `MA_CharSet` for the same purpose.[^fonts]

There are two consistent designs:

| Design | `OpenCatalog()` | Font |
|---|---|---|
| **Not aware**, right for most programs | no `OC_BuiltInCodeSet`; built-in strings in pure ASCII | default font |
| **Aware** | `OC_BuiltInCodeSet, 4` | opened with `TA_CharSet` and the value of `cat_CodeSet` |

A program that gives `OC_BuiltInCodeSet` but uses the default font has promised something that it does not keep.

For Unicode text beyond one set there is no system function. A program would have to select glyphs itself, for example through a font engine; we have not tried it.

---

## Complete Example: UTF-8 at the Border

Everything that leaves the machine, by network, JSON or XML, should be UTF-8. The example opens a system catalog and converts a string to UTF-8. Then it converts incoming UTF-8 to the system set and counts what was lost. All library bases come from `-lauto`; the C compiler must not touch the bytes, so they are written as escapes.

```mermaid
flowchart LR
    U1["UTF-8 from outside:<br/>network, JSON, XML"] --> DEC["UTF8Decode():<br/>one Unicode value<br/>for each character"]
    DEC --> FIND["search the value in the table;<br/>not found: ? and count it"]
    FIND --> T1["8-bit text for gadgets,<br/>Text(), file names"]
    TAB["ObtainCharsetInfo(DFCS_NUMBER, n,<br/>DFCS_MAPTABLE):<br/>256 Unicode values"] --> FIND
    TAB --> ENC
    T2["8-bit text of the system:<br/>catalog strings, user input"] --> ENC["UTF8Encode(table[byte])"]
    ENC --> U2["UTF-8 to outside"]
```

*The two directions of the example below. Outward nothing can be lost, inward everything that the table does not contain.*

```c
#include <stdio.h>

#include <diskfont/diskfonttag.h>
#include <dos/dos.h>
#include <libraries/locale.h>
#include <proto/diskfont.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <proto/locale.h>
#include <proto/utility.h>
#include <utility/utility.h>

/* 256 Unicode values for a charset number, NULL if unknown.
   0, "not given", is treated as ISO-8859-1, number 4. */
static const uint32 *map_table(uint32 codeset)
{
    return (const uint32 *)IDiskfont->ObtainCharsetInfo(DFCS_NUMBER,
        codeset != 0 ? codeset : 4, DFCS_MAPTABLE);
}

/* 8-bit charset to UTF-8.  Returns FALSE if the text was cut. */
static BOOL to_utf8(const uint32 *map, CONST_STRPTR src, STRPTR dst, int32 size)
{
    while (*src != '\0') {
        int32 n = IUtility->UTF8Encode((int32)map[(uint8)*src], dst, size - 1,
                                       UTF_INVALID_SUBST_FFFD);
        if (n < 0)
            break;
        dst += n;
        size -= n;
        src++;
    }
    *dst = '\0';
    return *src == '\0';
}

/* UTF-8 to an 8-bit charset.  Returns the number of characters that the
   charset does not have (stored as '?'), or -1 if src is not UTF-8. */
static int32 from_utf8(const uint32 *map, CONST_STRPTR src, STRPTR dst, int32 size)
{
    int32 c, lost = 0;

    while (size > 1 && (c = IUtility->UTF8Decode(&src, 0)) != 0) {
        uint32 i;

        if (c == -1) {
            *dst = '\0';
            return -1;
        }
        for (i = 0; i < 256 && map[i] != (uint32)c; i++)
            ;
        if (i == 256) {
            i = '?';
            lost++;
        }
        *dst++ = (TEXT)i;
        size--;
    }
    *dst = '\0';
    return lost;
}

int main(void)
{
    struct Locale *loc = ILocale->OpenLocale(NULL);     /* never NULL */
    struct Catalog *cat;
    const uint32 *sys = map_table(loc->loc_CodeSet), *map;
    TEXT utf8[128], back[128];
    CONST_STRPTR text;
    int32 lost;

    /* OC_Language only for this test: normally the user decides */
    cat = ILocale->OpenCatalog(NULL, "sys/dos.catalog",
                               OC_BuiltInLanguage, "english",
                               OC_Language, "german",
                               TAG_DONE);
    text = ILocale->GetCatalogStr(cat, 115, "bad number"); /* cat may be NULL */
    map = map_table(cat != NULL ? cat->cat_CodeSet : 3);        /* 3: US-ASCII */

    if (map != NULL && sys != NULL) {
        if (!to_utf8(map, text, utf8, sizeof(utf8)))
            printf("cut: ");
        printf("catalog %s, charset %lu, %lu bytes, as UTF-8 %lu bytes\n",
               cat != NULL ? cat->cat_Language : "built in",
               cat != NULL ? cat->cat_CodeSet : 3,
               IUtility->Strlen(text), IUtility->Strlen(utf8));

        /* o-umlaut, euro sign, c with caron */
        lost = from_utf8(sys, "\xC3\xB6 \xE2\x82\xAC \xC4\x8D", back, sizeof(back));
        printf("to %s: \"%s\", %ld lost\n",
               (STRPTR)IDiskfont->ObtainCharsetInfo(DFCS_NUMBER, loc->loc_CodeSet,
                                                    DFCS_MIMENAME), back, lost);
        lost = from_utf8(sys, "caf\xE9", back, sizeof(back));
        printf("Latin-1 taken for UTF-8: %ld\n", lost);
    }
    ILocale->CloseCatalog(cat);         /* text is invalid from here */
    ILocale->CloseLocale(loc);
    return RETURN_OK;
}
```

With ISO-8859-1 as system set it prints:[^example]

```text
catalog german, charset 4, 21 bytes, as UTF-8 22 bytes
to ISO-8859-1: "ö ? ?", 2 lost
Latin-1 taken for UTF-8: -1
```

The catalog file is in ISO-8859-15 on disk. `cat_CodeSet` says 4, because it was converted. The string "Ungültiger Zahlenwert" has one umlaut, hence one byte more.

The return value of `from_utf8()` is the important design decision. A user who opens a file, changes one line and saves it must not lose all characters that the system cannot show. If something was lost, keep the original.

---

## Best Practices

1. Write built-in strings in English and in pure ASCII.
2. Give `OC_BuiltInLanguage`, pass a NULL catalog on, and keep the default string next to each number.
3. Give `OC_Version` as soon as the texts of a released program change, and never reuse a number.
4. Let the user's settings decide; `OC_Language` is for tests.
5. Convert UTF-8 at the border, and count what gets lost.
6. Use fixed formats in files and protocols, the locale only for people.
7. Sort lists for the user with `SC_COLLATE2`, and do not store data in this order.
8. Leave enough room in the layout: a translation is often longer than the original.
9. Do not pass `OC_WantedCodeSet` 106 or 3.

---

## Pitfalls and Antipatterns

### 1. The English Exit: a Missing Catalog Treated as an Error

```c fragment
/* Wrong: ends for every English user */
cat = ILocale->OpenCatalog(NULL, "program.catalog", OC_BuiltInLanguage, "english", TAG_DONE);
if (cat == NULL)
    return RETURN_FAIL;
```

```c fragment
/* Right: no test at all; GetCatalogStr() accepts NULL */
cat = ILocale->OpenCatalog(NULL, "program.catalog", OC_BuiltInLanguage, "english", TAG_DONE);
text = ILocale->GetCatalogStr(cat, 1, "Open file");
```

### 2. The Dangling Label: Strings Used After `CloseCatalog()`

```c fragment
label = ILocale->GetCatalogStr(cat, 1, "Open file");
ILocale->CloseCatalog(cat);                     /* wrong: the menu still shows label */
IIntuition->ClearMenuStrip(window);

IIntuition->ClearMenuStrip(window);             /* right: first the menu, */
ILocale->CloseCatalog(cat);                     /* then the catalog       */
```

The pointers from `GetCatalogStr()` point into the catalog. Menus and gadgets with these labels must be gone first. This is also true for default strings: from V52.2 the function may return a converted copy of your string and not your pointer.[^pitfalls]

### 3. The Local Character: Non-ASCII in Built-In Strings

`"\xA9 2026"` is a copyright sign on a Western system and something else on a Greek one, and the default string is returned unchanged, whatever the set of the catalog. Write "(c)", or pass `OC_BuiltInLanguage, "ASCIIenglish"` and ship an English catalog with the real characters, as the developers recommend.

### 4. The Wrong Library: `toupper()` and `isalpha()` of C

```c fragment
c = toupper(*s);                                /* wrong: C locale, signed char */
c = ILocale->ConvToUpper(locale, (uint8)*s);    /* right */
```

They follow the C library's own locale. For text of the user take `ConvToUpper()` and `IsAlpha()` of locale.library, and pass bytes as `uint8`. A signed `char` with an umlaut is negative.

### 5. The Tight Buffer: Sizes After a Conversion

One byte becomes up to three in UTF-8 for the characters of an 8-bit set, for example the euro sign. Do not cut UTF-8 with `Strlcpy()`: it can divide a character. `to_utf8()` above stops between characters.

---

## Compared with Other Systems

| Subject[^complocale] | AmigaOS 4 | AmigaOS 3.x | Linux | Windows | Where the comparison ends |
|---|---|---|---|---|---|
| Text in the system | 8 bits, with a character set number | 8 bits, ISO-8859-1 | UTF-8 | UTF-16 | no Unicode on the screen here |
| Translations | catalogs | catalogs | gettext, `.mo` files | string resources | catalogs use numbers, gettext the English text |
| Choice of language | list in the preferences | the same | `LANG`, `LC_ALL` | user setting | one setting for all programs |
| Missing translation | built-in string | the same | the English key | language list of the resources | |
| Sort order | `StrnCmp()` with a collation type | the same | `strcoll()` | `CompareStringEx()` | |
| Conversion | mapping table and `UTF8Encode()` | none in the system | `iconv()` | `MultiByteToWideChar()` | no single function for a string here |

A Linux programmer will look for the UTF-8 locale, and there is none. `setlocale()` does not make the system understand UTF-8, and a source file in UTF-8 with `"Größe"` shows two wrong characters for each umlaut. Another habit comes from gettext, which uses the English text as key. Catalogs use numbers, so changing the default text does not invalidate the translations.

On 3.x, `loc_CodeSet` was always 0, and now it is a number that you have to respect. Languages have English names, "german" and not "deutsch"; the old names are only a fallback in the search for catalogs.

---

## FAQ

**My umlauts appear as two strange characters. Why?** The text is UTF-8 and was shown as 8-bit text. Convert it, or save the source or the `.ct` file in the set that you declare.

**How do I make the catalog file on a cross-compiler?** With `flexcat`; [Making a Catalog](making_catalogs.md) has the commands.

**Do I have to ship an English catalog?** No. The built-in strings are used. One is useful if they shall contain characters outside of ASCII.

---

## Unknown or Not Tested

The conversion of built-in strings to UTF-8, announced for V52.2, uses the same search as the call that crashes and was not run. All results are from a system in British English. Whether a locale.library newer than 54.2 corrects the tables is not known, and 53.7 of the Classic edition was not tested.

---

## References

- SDK 54.25: `libraries/locale.h`, `diskfont/diskfonttag.h`, `graphics/text.h`, `utility/utility.h`, `Examples/CatComp`
- SDK 54.25 documents: `Documentation/Localization/Localization.doc`, `Documentation/Tools/Locale/CatComp.doc`, `Documentation/Tools/Localize/localize.doc`
- SDK 54.25 autodocs: `locale.doc`, `diskfont.doc` (`ObtainCharsetInfo`, `OpenDiskFont`)
- locale.library 54.2, disassembly

## See Also

- [Making a Catalog](making_catalogs.md)
- [A Complete ReAction Application](../08_gui/reaction_application.md)
- [utility.library](utility_library.md)
- [Bitmaps and RastPorts](../06_graphics/bitmaps_and_rastports.md)
- [Handlers and File Systems](../05_dos/handlers_and_filesystems.md)
- [Known Defects](../13_diagnostics/known_defects.md)

[^sets]: Limits: SDK, `Documentation/Localization/Localization.doc`. Sets and tables counted on the emulated X5000, where everything on this page was measured.
[^opencatalog]: `locale.doc/OpenCatalogA`; the NULL with `IoErr()` 205 was observed.
[^conversions]: Test catalog opened on the emulated X5000 with locale.library 54.2.
[^crash]: Disassembly of locale.library 54.2. The case 106 was run, and the crash address is in this place; the case 3 follows from the table and was not run. The same table shows that the suffix for ASCII catalogs is `_US_ASCII`, not `_US-ASCII` as in the document.
[^shipped]: Counted in the files. A test catalog with 0 and one without the chunk both reported 4. Old names: `Documentation/Localization/Localization.doc`.
[^tools]: `Documentation/Tools/Locale/CatComp.doc` in the SDK for the file formats; the omission of identical strings and the unchecked codeset line were also seen with FlexCat 2.18, see [Making a Catalog](making_catalogs.md).
[^format]: The table was measured with `FormatString()` on the emulated X5000. That the other functions can swap arguments is our conclusion from the replaced `RawDoFmt()`.
[^dates]: `locale.doc/FormatDate`, which gives the arguments of a native hook function as `(struct Hook *, struct Locale *, TEXT)`, and `libraries/locale.h` for the fields. The fragment was compiled inside a test program; it was not run.
[^sorting]: Measured on the emulated X5000.
[^fonts]: Fonts: `diskfont.doc/OpenDiskFont`. Menus: `intuition/menuclass.h`.
[^example]: Run on the emulated X5000.
[^pitfalls]: `locale.doc/GetCatalogStr`. The unchanged default string of the next paragraph was observed; the recommendation is in `Localization.doc`.
[^complocale]: 3.x: `locale.doc`, `diskfont.doc`, `libraries/locale.h` and the release notes of locale.library in the [NDK 3.2](https://aminet.net/dev/misc/NDK3.2.lha). The autodoc there describes character set numbers since V46, but the release notes say that 46.8 has them switched off. Linux: [utf-8(7)](https://man7.org/linux/man-pages/man7/utf-8.7.html), [locale(7)](https://man7.org/linux/man-pages/man7/locale.7.html), [gettext(3)](https://man7.org/linux/man-pages/man3/gettext.3.html), [strcoll(3)](https://man7.org/linux/man-pages/man3/strcoll.3.html), [iconv(3)](https://man7.org/linux/man-pages/man3/iconv.3.html). Windows: [Unicode](https://learn.microsoft.com/en-us/windows/win32/intl/unicode), [string resources](https://learn.microsoft.com/en-us/windows/win32/menurc/stringtable-resource), [user interface languages](https://learn.microsoft.com/en-us/windows/win32/intl/user-interface-language-management), [`CompareStringEx()`](https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-comparestringex), [`MultiByteToWideChar()`](https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-multibytetowidechar).
[^bytes]: Byte values computed from the published tables of ISO-8859-1, ISO-8859-15 and UTF-8. The euro sign as `A4` in set 111 and the `?` for missing characters were also seen in the catalog test under [What a Conversion Loses](#what-a-conversion-loses).
