[← Home](../README.md)

# Networking

On AmigaOS 4 the whole TCP/IP stack is a shared library, and a socket belongs to the process that opened it. Below the stack, network drivers still follow a standard from the 68k era, with a few additions for native code. Read the first article if you write or port a program that uses the network, the second if you write the driver for a card.

| Article | What you find there |
|---|---|
| [bsdsocket.library — Your Sockets Belong to a Library Base](bsdsocket.md) | How to wait for sockets and signals together, hand a connection to another process, and avoid functions that report success and do nothing. |
| [SANA-II Network Drivers — The Request Comes Before the Data](sana2_drivers.md) | How a driver receives packets nobody asked for, what the stack sends it, and a complete driver to start from. |
