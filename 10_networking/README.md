[← Home](../README.md)

# Networking

The TCP/IP stack and its drivers. Programs use the first article; the other two are for authors of network drivers.

| File | Topic |
|---|---|
| [bsdsocket.md](bsdsocket.md) | Sockets on Roadshow: a first client, choosing an interface, one library base per process, errors and Ctrl-C, `WaitSelect()` and socket events measured, handing sockets to another process, newlib sockets, functions without code in 4.307, an echo server, antipatterns, comparison with Linux and Winsock |
| [sana2_drivers.md](sana2_drivers.md) | SANA-II network drivers: read queues, what Roadshow really sends, states of a unit, copy hooks from 68k tags to `S2_SANA2HOOK`, DMA callbacks, interrupts, interface files, antipatterns, comparison with Linux |
| [sana2_example_driver.md](sana2_example_driver.md) | `softpeer.device`: the complete SANA-II part of a driver with a virtual host behind it, how to build and test it without a card, troubleshooting |
