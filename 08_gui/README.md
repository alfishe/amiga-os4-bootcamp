[← Home](../README.md)

# User Interface

One task stands between every key press and every program, and some of your gadget code runs inside it. Many a frozen AmigaOS 4 desktop comes back to this. These articles follow the input from the keyboard to your window and then show how to build windows, forms, menus and whole applications on top of it.

To write a program with buttons, start with ReAction Basics. To find out why the pointer stopped, start with the input path.

| Article | What you find there |
|---|---|
| [Intuition in AmigaOS 4 — A Window You Can Change While It Is Open](intuition_os4.md) | Change an open window, read the mouse wheel, share one port between windows, and avoid a call that kills input for everybody. |
| [ReAction Basics — Windows and Forms Without Coordinates](reaction_basics.md) | Build a form that follows the font and the window size, up to a complete program with a list and an iconify button. |
| [ReAction Class Catalog — Which Class Draws What](reaction_class_catalog.md) | Find the ready-made class for a job, its main attributes, and the names in the SDK that your system does not have yet. |
| [BOOPSI on PowerPC — Your Gadget Runs in Another Task](boopsi_on_ppc.md) | Write a gadget class of your own, and know which of its methods run in the task of input.device, where waiting is forbidden. |
| [application.library — Programs That Can Be Asked to Quit](application_library.md) | Let a program run once only, quit when asked, keep its preferences as XML, show notifications and hold back the screen blanker. |
| [Menus, Requesters and Icons — Old Calls and New Objects](menus_requesters_icons.md) | Menus whose items keep their identity when you move them, context menus, requesters that stay visible, and why PNG icons do not load. |
| [The Input Path — Why Ctrl-Amiga-Amiga Can Be Dead](input_path.md) | Follow a key from the USB report to your window, see where it can get stuck, and tell a dead kernel from a waiting task. |
