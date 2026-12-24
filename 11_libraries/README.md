[← Home](../README.md)

# Libraries

Shared services for applications.

| File | Topic |
|---|---|
| [utility_library.md](utility_library.md) | What the library offers and when to prefer it to the C library: tags, hooks from two processors, bounded strings and their two ways to count, UTF-8 functions, skip lists and splay trees measured, dates, random numbers |
| [datatypes.md](datatypes.md) | Loading any picture or sound: files recognized by content, descriptors and classes, where the alpha channel gets lost and how to keep it, `PMODE_V43`, sound attributes that differ between class versions, display in a window, scaling and saving |
| [datatypes_class.md](datatypes_class.md) | Teaching the system a new file format: private or public class, what `OM_NEW` has to do, a tested decoder inside a program, library interface and descriptor for installation, porting a 3.x class |
| [locale_and_charsets.md](locale_and_charsets.md) | Translating a program: opening catalogs, format strings and dates; one 8-bit character set per system, catalogs and their conversion measured, the crash when a catalog is requested in UTF-8, sorting, fonts per character set, converting to and from UTF-8 |
| [making_catalogs.md](making_catalogs.md) | From a list of texts to the catalog file: the `.cd` description and the `.ct` translation of one program, the header and the catalog made with flexcat on a cross-compiler (commands that were run, the template flexcat needs, what it does with UTF-8), the CatComp lines, a makefile rule, where the catalog lies and how to test it, comparison with gettext |
| [scripting_arexx_python.md](scripting_arexx_python.md) | Controlling programs by text commands: when to offer a port, a first script, an ARexx port with arexx.class, the commands and templates a program should offer, the loop next to a window, starting macros, reading replies, the Amiga modules of Python 2.5, Python as an ARexx host, what does not work, comparison with D-Bus, COM and AppleScript |
