[← Home](../README.md)

# Networking

The TCP/IP stack and its drivers. Programs use the first three articles; the other three are for authors of network drivers.

| File | Topic |
|---|---|
| [bsdsocket.md](bsdsocket.md) | Sockets on Roadshow: a first client, choosing an interface, one library base per process, errors and Ctrl-C, `WaitSelect()` and socket events measured, handing sockets to another process, newlib sockets, functions without code in 4.307, an echo server, antipatterns, comparison with Linux and Winsock |
| [sockets_in_event_loops.md](sockets_in_event_loops.md) | A window plus sockets in one loop: who calls `Wait()` decides between `WaitSelect()` with the window's signal mask and socket events; both with prototypes and code, events report changes and not states; a client that does not block: non-blocking `connect()` finished with `SO_ERROR`, time limit, name lookup in a second process; complete window that listens on a port, pitfalls, comparison with GLib and Winsock |
| [tls_with_amissl.md](tls_with_amissl.md) | TLS on top of a connected socket: opening AmiSSL through `amisslmaster.library` with the socket interface and `errno` of the process, a context that verifies the server, `SSL_set_fd()` with an `ISocket` descriptor, release in reverse; complete function, what is not covered, pitfalls |
| [sana2_drivers.md](sana2_drivers.md) | SANA-II network drivers: read queues, what Roadshow really sends, states of a unit, the command set with what the specification demands and what Roadshow was seen to send, fields of `S2_DEVICEQUERY`, events and a pulled cable, multicast, copy hooks from 68k tags to `S2_SANA2HOOK`, DMA callbacks and how to read the copy counters, interrupts, interface files, antipatterns, comparison with Linux |
| [sana2_example_driver.md](sana2_example_driver.md) | `softpeer.device`: the complete SANA-II part of a driver with a virtual host behind it, the three files and their status, how to build and test it without a card, troubleshooting |
| [sana2_example_frame.md](sana2_example_frame.md) | The two other files of `softpeer.device`, compiled and not run: the Exec device frame with exclusive opens, `AbortIO()` and `NSCMD_DEVICEQUERY`, and the virtual host that answers ARP and ping; whether a SANA-II driver needs a 68k jump table |
