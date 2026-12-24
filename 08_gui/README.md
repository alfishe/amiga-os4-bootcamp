[← Home](../README.md)

# User Interface

Intuition V5x, ReAction, the application library and AmiDock.

| File | Topic |
|---|---|
| [intuition_os4.md](intuition_os4.md) | Open a window and change it later, what Intuition gained since 3.x: attributes that change at run time, wheel and toolbox messages, shared ports, screen notification, shared pictures; measured defaults and a system-wide crash to avoid |
| [reaction_basics.md](reaction_basics.md) | Build a resizable form with window.class and layout.gadget: opening classes, weights, event loop, list handling, changing an open window; complete program that was run, comparison with GadTools, Qt, GTK and CSS |
| [reaction_application.md](reaction_application.md) | One program that joins the four parts of a desktop application: ReAction window, menuclass menu, ARexx port and catalog; one `Wait()` on `WINDOW_SigMask`, `AREXX_SigMask` and Ctrl-C, one function per action for gadget, menu item and command, labels from the catalog with built-in defaults, the dispose order; complete program that compiles, test of a translation, pitfalls |
| [reaction_class_catalog.md](reaction_class_catalog.md) | Which class for which purpose; all gadget, image and helper classes with purpose, main attributes and installed version; built-in classes, additions since V50, SDK names newer than the system |
| [boopsi_on_ppc.md](boopsi_on_ppc.md) | Classes, objects and dispatchers, when to write a class, 68k and native hook entries, a measured table of which gadget methods run in input.device, `GM_EXTENT`, complete custom gadget class, comparison with GObject, Qt and Cocoa |
| [application_library.md](application_library.md) | Register a program and when to do so: single instance, standard messages, XML preferences objects, notifications, blanker and game mode, dock icons; measured results and interface version trap |
| [menus_requesters_icons.md](menus_requesters_icons.md) | Menu objects with stable IDs, context menus, which requester for which question, requester.class and asl, old menus with `struct NewMenu`, localized labels, icon image formats, scaling, and why PNG icons do not load, which tool edits icons |
| [workbench_startup.md](workbench_startup.md) | What `main()` receives after a double click (`argc` 0, the WBStartup message), arguments as lock and name, current directory and `PROGDIR:`, reading tool types with `FindToolType()` and `MatchToolValue()`, stack size from the icon, one program for Shell and Workbench start, making icons: default images, project icons with a default tool, a picture as a true-color icon |
| [game_input.md](game_input.md) | Keyboard and mouse for a game: the IDCMP classes and their fields, table of raw key codes and qualifier bits, key state kept by the program, key repeat, text with `MapRawKey()`, mouse buttons and the right-button trap, relative movement, hiding and confining the pointer, what to do when the focus is lost; complete program that compiles |
| [input_path.md](input_path.md) | Which way to read keys; a key press from the USB report to the IntuiMessage: keyboard driver, input.device, handler chain with priorities, Intuition's states, queues and limits; what a stall looks like, why Ctrl-Amiga-Amiga can be dead; handler probe that was run |
