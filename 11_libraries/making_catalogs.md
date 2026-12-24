[← Home](../README.md) · [Libraries](README.md)

# Making a Catalog — .cd and .ct Files, flexcat and CatComp, Makefile Rule, Testing

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE; locale.library V50 and newer; FlexCat 2.18, CatComp of SDK 54.25

## Overview

A *catalog* is the file from which a program takes its texts in the language of the user. [Locale and Character Sets](locale_and_charsets.md) explains how a program opens one and what the system does with character sets. This guide shows the other half: **how the catalog file comes into being**, from the list of texts to the file in the archive.

The way has four files. The programmer lists every text once, with a name and a number, in a *catalog description* (`.cd`). A tool turns this list into a C header, so that the program and the list cannot drift apart. A translator writes one *catalog translation* (`.ct`) per language, and the same tool compiles description and translation into the catalog.

Two tools do this work. **CatComp** belongs to the SDK and runs on AmigaOS. **flexcat** is what a cross-compiler has: it reads the same two file formats, and it is the tool of this guide. Every command below was run, on a Linux host; the program that uses the result compiles and was not run.

---

## Prerequisites

| You need | Where |
|---|---|
| `OpenCatalog()`, `GetCatalogStr()`, and why NULL is a normal result | [Locale: Catalogs](locale_and_charsets.md#catalogs) |
| The cross-compiler image with `flexcat` | [Cross-Compiling](../12_toolchain/cross_compiling.md) |
| A text editor that can save in ISO-8859-15, or the decision for UTF-8 | [Step 3](#step-3-the-translation-file) |

---

## The Files and Who Makes Them

```mermaid
flowchart TB
    subgraph P["programmer"]
        cd["counter.cd:<br/>names, numbers, English texts"]
        sd["strings_h.sd:<br/>template of the header"]
        src["counter.c"]
    end
    subgraph T["translator"]
        ct["locale/german.ct"]
    end
    subgraph F["flexcat"]
        h["counter_strings.h"]
        cat["catalogs/german/counter.catalog"]
        new["empty .ct for a new language"]
    end
    cd --> h
    sd --> h
    h --> src
    cd --> new --> ct
    cd --> cat
    ct --> cat
    src --> prog["counter"]
    prog --> dist["archive: counter and<br/>Catalogs/german/counter.catalog"]
    cat --> dist
```

*The description file is the source of everything else. Nothing in the flexcat box is edited by hand; the empty `.ct` leaves it once, to become the translator's file.*

The example is the program of [A Complete ReAction Application](../08_gui/reaction_application.md), which takes its window title, button labels and menu from these files.

The tool is `CatComp` on an AmigaOS 4 system with the SDK and `flexcat` on a cross-compiler; the lines for CatComp are given next to those of flexcat.[^tools]

---

## Step 1: The Description File

```text
; counter.cd: every text of the program, written by the programmer
#version 1
#language english
;
MSG_WINDOW_TITLE (1//)
Counter
;
MSG_VALUE_FMT (//40)
Value: %ld
;
MSG_ADD_GAD (//)
_Add
;
MSG_RESET_GAD (//)
_Reset
;
MSG_MENU_PROJECT (10//)
Project
;
MSG_MENU_ADD (//)
A|Add
;
MSG_MENU_RESET (//)
R|Reset
;
MSG_MENU_QUIT (//)
Q|Quit
```

An entry has two lines. The first is the name and, in parentheses, three optional numbers: the **number** of the string, its minimum and its maximum length. An empty number means "one more than the entry before"; `(//40)` only limits the translation to 40 characters. The second line is the built-in text, with the escapes of C. Lines that begin with `;` are comments.[^cd]

The texts carry their markup with them. The underscore in `_Add` marks the key of a ReAction button, and `A|Add` is the form of a [menu label](../08_gui/menus_requesters_icons.md#building-the-tree) with its shortcut. A translator may change both.

## Step 2: The Header

CatComp has the form of its header built in: `CatComp counter.cd CFILE counter_strings.h` writes a file with several sections, which the source selects with `#define CATCOMP_NUMBERS` and similar lines before the `#include`.[^catcompheader]

flexcat writes any text file from a template, the *source description*. The compiler image contains the program but no template, so write one; these lines are enough:

```text
##stringtype C
##shortstrings
/* %b_strings.h: made by flexcat from %b.cd. Do not edit. */
#ifndef %b_STRINGS_H
#define %b_STRINGS_H

#define %i %d
#define %i_STR %s

#endif
```

`%b` is the base name of the `.cd` file. A line with `%i` (name), `%d` (number) or `%s` (text as a C string) is repeated for every string. Saved as `strings_h.sd` in the directory where flexcat is called, it is used like this:

```sh
flexcat counter.cd counter_strings.h=strings_h.sd
```

The command prints nothing and writes this file:[^flexcatrun]

```c fragment
/* counter_strings.h: made by flexcat from counter.cd. Do not edit. */
#ifndef counter_STRINGS_H
#define counter_STRINGS_H

#define MSG_WINDOW_TITLE 1
#define MSG_VALUE_FMT 2
#define MSG_ADD_GAD 3
#define MSG_RESET_GAD 4
#define MSG_MENU_PROJECT 10
#define MSG_MENU_ADD 11
#define MSG_MENU_RESET 12
#define MSG_MENU_QUIT 13
#define MSG_WINDOW_TITLE_STR "Counter"
#define MSG_VALUE_FMT_STR "Value: %ld"
#define MSG_ADD_GAD_STR "_Add"
#define MSG_RESET_GAD_STR "_Reset"
#define MSG_MENU_PROJECT_STR "Project"
#define MSG_MENU_ADD_STR "A|Add"
#define MSG_MENU_RESET_STR "R|Reset"
#define MSG_MENU_QUIT_STR "Q|Quit"

#endif
```

(A generated file, hence a fragment.) The program needs one macro on top of it, and every text is then `TXT(MSG_ADD_GAD)`:

```c fragment
/* Fragment: catalog is the global result of OpenCatalog(), NULL included. */
#include "counter_strings.h"
#define TXT(id) ILocale->GetCatalogStr(catalog, id, id##_STR)
```

## Step 3: The Translation File

`flexcat counter.cd NEWCTFILE locale/german.ct` writes an empty translation file with all names and the English texts as comments. Its three head lines are placeholders, `<name>.catalog 1.<rev>`, `language nolanguage` and `codeset 0`: fill them in too. Filled in, the file looks like this:

```text
## version $VER: counter.catalog 1.0 (24.12.2026)
## language german
## codeset 111
;
MSG_WINDOW_TITLE
Zähler
;
MSG_VALUE_FMT
Wert: %ld
;
MSG_ADD_GAD
_Addieren
;
MSG_RESET_GAD
_Zurücksetzen
;
MSG_MENU_PROJECT
Projekt
;
MSG_MENU_ADD
A|Addieren
;
MSG_MENU_RESET
Z|Zurücksetzen
;
MSG_MENU_QUIT
Q|Quit
```

- `language` is the **English** name. Names in the language itself, like "deutsch", belong to 3.x.
- `codeset` must be the set in which the file was **saved**; here the editor wrote ISO-8859-15. Nothing checks this: flexcat copied the bytes of a UTF-8 file into a catalog marked 111 without a message. A file edited on a modern system is usually UTF-8: write 106, or convert the file.
- **106 in the file is safe.** While loading, locale.library converts the texts to the set of the user and replaces what that set lacks by `?`, as [What a Conversion Loses](locale_and_charsets.md#what-a-conversion-loses) shows. The [crash](locale_and_charsets.md#asking-for-utf-8-crashes) concerns only a program that passes `OC_WantedCodeSet, 106`.
- Without a `codeset` line flexcat stops with "missing catalog translation codeset".
- Never change the meaning of a number. Raise the version and ask for it with `OC_Version`; otherwise an old catalog shows wrong texts in the right places.

## Step 4: The Catalog

```sh
mkdir -p catalogs/german
flexcat counter.cd locale/german.ct CATALOG catalogs/german/counter.catalog
```

This printed nothing either and wrote a file of 264 bytes. The directory must exist: without it flexcat reports "cannot open catalog file" and ends with return code 10. With CatComp the line is `CatComp counter.cd german.ct CATALOG Catalogs/german/counter.catalog`.

Both tools leave out strings that are identical with the built-in text. In the example that is number 13, `Q|Quit`; the catalog ends with number 12. A missing number is therefore normal, and the program shows its own text for it.[^flexcatrun]

**On an ARM host the `flexcat` of the image does not start.** In the arm64 variant of the image, the one that Docker takes on such a host, `/usr/bin/flexcat` is an x86-64 program. We copied it out and ran it in an x86-64 Linux container for the results above; building [flexcat](https://github.com/adtools/flexcat) from its sources for the host is the other way.

## Step 5: The Makefile Rule

In a makefile the two steps are two rules. The translations lie in `locale/`, and the catalogs go to `catalogs/`, which the `dist` target of [Building Projects](../12_toolchain/building_projects.md) copies into the archive as `Catalogs`:

```make
FLEXCAT   = flexcat
LANGUAGES = german
CATALOGS  = $(LANGUAGES:%=catalogs/%/counter.catalog)

all: counter $(CATALOGS)

counter.o: counter_strings.h

counter_strings.h: counter.cd strings_h.sd
	$(FLEXCAT) counter.cd $@=strings_h.sd

catalogs/%/counter.catalog: locale/%.ct counter.cd
	mkdir -p $(dir $@)
	$(FLEXCAT) counter.cd $< CATALOG $@
```

## Step 6: Place and Test the Catalog

`OpenCatalog()` looks in `PROGDIR:Catalogs/<language>/` first. [`PROGDIR:`](../00_overview/glossary.md) is the directory from which the running program was loaded, so a program in `Work:Counter/` finds `Work:Counter/Catalogs/german/counter.catalog`. `LOCALE:Catalogs/` is the place for the catalogs of the system; an application keeps its own.

To test a translation:

1. Copy the program and the `Catalogs` directory into one directory of the test system.
2. Either move the language to the top of the list in the Locale preferences, or add `OC_Language, "german"` to the `OpenCatalog()` call for the test.
3. Start the program. The texts must be the translated ones, and those that the translation leaves out the English ones.
4. Rename the `Catalogs` directory and start again: the program must run in English, without a message.

The steps were not run with these files; the [search order](locale_and_charsets.md#how-opencatalog-works) behind them was observed with other test catalogs.

---

## Using the Header in a Program

The smallest complete user of the header. It contains two of the generated lines itself, so that it is one file; a project includes `counter_strings.h`. Links with `-lauto`. It compiles; it was not run.

```c
#include <dos/dos.h>
#include <libraries/locale.h>
#include <proto/dos.h>
#include <proto/locale.h>

/* From counter_strings.h */
#define MSG_WINDOW_TITLE 1
#define MSG_VALUE_FMT 2
#define MSG_WINDOW_TITLE_STR "Counter"
#define MSG_VALUE_FMT_STR "Value: %ld"

#define TXT(id) ILocale->GetCatalogStr(catalog, id, id##_STR)

static struct Catalog *catalog;         /* NULL: the built-in texts are used */

int main(void)
{
    catalog = ILocale->OpenCatalog(NULL, "counter.catalog",
        OC_BuiltInLanguage, "english",  /* the language of the _STR texts */
        TAG_DONE);                      /* no test: NULL is a normal result */

    IDOS->Printf("%s\n", TXT(MSG_WINDOW_TITLE));
    IDOS->Printf(TXT(MSG_VALUE_FMT), 42);
    IDOS->Printf("\n");

    ILocale->CloseCatalog(catalog);     /* the texts are invalid from here */
    return RETURN_OK;
}
```

In a program with a window the rules stay the same, and three more come from the way a user interface holds its texts:

- **The catalog pointer is global**, opened before the first object is created and closed after the last one is disposed, because gadgets and menus keep the pointers.
- **Arrays of labels are filled at run time.** A static initializer such as `{ "TCP", "UDP", NULL }` for `CHOOSER_LabelArray` cannot call `GetCatalogStr()`; assign the elements after `OpenCatalog()`.
- **Shortcuts are part of the text.** The translator decides which letter is underlined. Nothing checks whether two labels of one window ask for the same key.

[A Complete ReAction Application](../08_gui/reaction_application.md) shows all three in a program with window, menu and ARexx port.

---

## If the Sources Have No Catalog Yet

`Localize` from the SDK finds the strings in C files and, in a second run, replaces them by calls. It prints a list, you remove what must not be translated (`"SYS:"`, templates), and `LOCALIZE PATCH` writes new sources and a `.cd` file. It does not know types or contexts, so the list needs careful reading.[^localize]

---

## Best Practices

1. Keep one `.cd` file as the only place where a text is written.
2. Give the first string of each group a number and let the tool count the rest; leave gaps between groups.
3. Never reuse a number for another meaning. Raise the version instead.
4. Say in the `.ct` file which set it was saved in, and check it: open the catalog on the target system once.
5. Build header and catalogs in the makefile, not by hand.
6. Ship the catalogs in `Catalogs/<language>/` next to the program.
7. Test with the `Catalogs` directory renamed.

---

## Pitfalls

### 1. The Mislabeled File: UTF-8 Saved, `codeset 111` Declared

```text
## codeset 111
;
MSG_WINDOW_TITLE
Zähler                  ; saved by a modern editor: 5A C3 A4 68 6C 65 72
```

flexcat wrote these seven bytes into a catalog that says 111, with return code 0. The system then shows two characters for the umlaut. Declare 106 for such a file, or convert it with `iconv -f UTF-8 -t ISO-8859-15`.

### 2. The Stale Header: Catalog and Program From Different `.cd` Files

A string inserted in the middle of the description shifts the automatic numbers behind it. A catalog from the old description then answers with the wrong text, and nothing reports it. Add new strings at the end of their group, or give the version in `#version`, in the `## version` line and in `OC_Version` so that an old catalog is refused.

### 3. The Format That Changed: `%ld` Translated Away

The translation of `Value: %ld` must keep the `%ld`. A translation with `%s` in its place makes the program read a number as a pointer.

Both tools compare the format commands of the two texts, and both only **warn**. flexcat printed `warning: mismatching placeholders for identifier 'MSG_VALUE_FMT'` for `Wert: %s`, and `missing placeholders` for a translation without any; it ended with return code 5 and **wrote the catalog all the same**. In a makefile the return code stops `make`, but the wrong catalog is already there and the next run of `make` takes it as up to date: delete it, or put the line `.DELETE_ON_ERROR:` into the makefile. CatComp makes the same check unless the description switches it off with `#printf_check_off`, which a text with a literal percent sign needs.[^formats]

---

## Troubleshooting

| Message or symptom | Cause | Solution |
|---|---|---|
| `rosetta error: failed to open elf at /lib64/ld-linux-x86-64.so.2` on a Mac with an ARM processor | the `flexcat` of the image is an x86-64 program on an ARM host | run it in an x86-64 container, or build flexcat for the host |
| `ERROR: cannot open source description file` | the template is not in the current directory | write one as in [Step 2](#step-2-the-header), call flexcat where it lies, or set `FLEXCAT_SDDIR` to its directory |
| `warning: mismatching placeholders for identifier 'NAME'`, return code 5 | the translation has other format commands than the built-in text | pitfall 3; delete the catalog that was written |
| `warning: string too long for identifier 'NAME'`, return code 5 | the translation is longer than the maximum in the `.cd` | shorten it, or raise the limit and check the window |
| `ERROR: missing catalog translation codeset` | the `.ct` has no `## codeset` line | add it |
| `ERROR: cannot open catalog file` | the target directory does not exist | `mkdir -p` first |
| `warning: 'NAME' missing in catalog description` | the `.ct` has a string that the `.cd` no longer has | remove it from the translation |
| The program stays English | catalog not in `PROGDIR:Catalogs/<language>/`, other file name than in `OpenCatalog()`, or the language is the built-in one | see [How `OpenCatalog()` Works](locale_and_charsets.md#how-opencatalog-works) |
| Two wrong characters for each umlaut | pitfall 1 | |

---

## Compared With Other Systems

| Step[^compare] | AmigaOS 4 | gettext on Linux | Windows resources | Where the comparison ends |
|---|---|---|---|---|
| List of texts | `.cd`, written by hand | `.pot`, extracted from the sources by `xgettext` | string table in an `.rc` file | here the list comes first and the source follows it |
| Key of a text | a number | the English text | a number | changing the English text does not invalidate a translation |
| Translation | `.ct` per language | `.po` per language | one `.rc` per language | flexcat also reads a `.po` file in place of the `.ct` |
| Compiled form | `.catalog`, an IFF file | `.mo` | resource in a DLL | |
| Compiler | CatComp, flexcat | `msgfmt` | `rc` | |

---

## References

- SDK 54.25: `Documentation/Tools/Locale/CatComp.doc`, `Documentation/Tools/Localize/localize.doc`, `Examples/CatComp`
- SDK 54.25 autodoc: `locale.doc` (`OpenCatalogA`, `GetCatalogStr`)
- [flexcat](https://github.com/adtools/flexcat), sources and documentation; FlexCat 2.18 in the image `walkero/amigagccondocker:os4-gcc11`

## See Also

- [Locale and Character Sets](locale_and_charsets.md)
- [A Complete ReAction Application](../08_gui/reaction_application.md)
- [Building Projects](../12_toolchain/building_projects.md)
- [Shipping a Program](../12_toolchain/shipping_a_program.md)

[^tools]: `Documentation/Tools/Locale/CatComp.doc` in the SDK. `flexcat` is in the compiler image `walkero/amigagccondocker:os4-gcc11` as `/usr/bin/flexcat`; called without arguments it names itself "FlexCat 2.18 [linux/x86_64] (27.04.2016)". The image has no CatComp for the host.
[^cd]: `CatComp.doc`, section on catalog description files. That flexcat counts in the same way is seen in the header below: the strings got 1 to 4 and 10 to 13.
[^catcompheader]: `CatComp.doc` and `Examples/CatComp/helloworld.c` in the SDK. Not run here.
[^flexcatrun]: Run with FlexCat 2.18 from the image on these files; the header is the unchanged output. A search of the whole image for `*.sd` files found none. The template was used exactly as shown. The catalog was read with a hex dump: its `CSET` chunk says 111, and its last string has the number 12.
[^localize]: `Documentation/Tools/Localize/localize.doc` in the SDK.
[^formats]: flexcat: run with FlexCat 2.18 and a `german.ct` in which the one line was changed; the catalog file existed after the warning. CatComp: `CatComp.doc`, "Formatted Output Commands"; not run here.
[^compare]: gettext: [GNU gettext manual](https://www.gnu.org/software/gettext/manual/gettext.html), [gettext(3)](https://man7.org/linux/man-pages/man3/gettext.3.html). Windows: [string resources](https://learn.microsoft.com/en-us/windows/win32/menurc/stringtable-resource), [resource compiler](https://learn.microsoft.com/en-us/windows/win32/menurc/resource-compiler). The `POFILE` argument is in the usage text that FlexCat 2.18 prints.
