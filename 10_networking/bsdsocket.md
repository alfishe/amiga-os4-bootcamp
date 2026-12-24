[← Home](../README.md) · [Networking](README.md)

# bsdsocket.library — Sockets, WaitSelect(), Several Processes

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE with bsdsocket.library 4.307 (Roadshow); other versions are marked

## Overview

bsdsocket.library is the network programming interface of AmigaOS 4. A program that wants to look up a host name, connect to a server, or offer a service on the network opens this library and calls its functions. They are the *Berkeley sockets* known from Linux, macOS and Windows: `socket()`, `connect()`, `send()`, `recv()`, `accept()`. If you have written a network program elsewhere, most of the calls look familiar.

What differs is where the sockets live. On Linux they belong to the kernel. No kernel here knows about sockets: bsdsocket.library is an ordinary shared library that contains a complete TCP/IP stack. `OpenLibrary()` returns a *library base*, a private object with a table of socket descriptors, an error number and signal masks, and this base belongs to one process.

That explains most of what surprises a newcomer. Port a Linux server that hands each connection to a worker thread, and `recv()` in the worker fails with error 13, "Permission denied": the worker used the base of its parent. Closing the library closes the sockets; *not* closing it leaves them open after the program has ended. And because a process can only sleep in one place, waiting for the network and waiting for signals of the system is a single call, `WaitSelect()`.

The stack on AmigaOS 4 is **Roadshow** by Olaf Barthel, derived from the 4.4BSD-Lite2 network code, with the programming interface of AmiTCP 4 plus extensions. It speaks IPv4 only.[^stack]

You should know what a process and a signal are ([Tasks and Scheduling](../03_exec/tasks_and_scheduling.md)) and how a library is opened ([Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)). The drivers below the stack are the subject of [SANA-II Drivers](sana2_drivers.md).

---

## Basic Use

This function connects to a host, sends a request and counts the bytes of the answer. Linked with `-lauto`, the program gets `ISocket` opened before `main()` and closed at its end. Add a `main()` that calls it and build with `ppc-amigaos-gcc -mcrt=newlib fetch.c -lauto`; the network headers are in a default search directory of the SDK compiler, so no include option is needed.

```c
#include <string.h>
#include <proto/bsdsocket.h>

/* Returns the number of bytes received, or -1 if there was no connection. */
LONG fetch(STRPTR name, UWORD port, STRPTR request)
{
    struct hostent *host = ISocket->gethostbyname(name);   /* name to address */
    struct sockaddr_in to;
    char part[1024];
    LONG fd, n, total = -1;

    if (host == NULL)
        return -1;
    memset(&to, 0, sizeof to);
    to.sin_len = sizeof to;
    to.sin_family = AF_INET;                               /* IPv4 */
    to.sin_port = htons(port);
    memcpy(&to.sin_addr, host->h_addr, sizeof to.sin_addr);

    fd = ISocket->socket(AF_INET, SOCK_STREAM, 0);         /* a TCP socket */
    if (fd < 0)
        return -1;
    if (ISocket->connect(fd, (struct sockaddr *)&to, sizeof to) == 0 &&
        ISocket->send(fd, request, strlen(request), 0) == (LONG)strlen(request)) {
        total = 0;
        while ((n = ISocket->recv(fd, part, sizeof part, 0)) > 0)
            total += n;                                    /* 0: the peer has closed */
    }
    ISocket->CloseSocket(fd);                              /* not close() */
    return total;
}
```

All calls here *block*: the process sleeps until there is a result. `recv()` returns what has arrived, which can be less than you asked for, so it belongs into a loop. A server with several clients is in the [complete example](#complete-example-an-echo-server). In a program with a window, the two calls that can sleep for many seconds, `gethostbyname()` and `connect()`, need the treatment of [A Client That Does Not Block](sockets_in_event_loops.md#step-3-a-client-that-does-not-block).

The network headers still write `LONG`, `ULONG`, `UWORD` and `STRPTR`, and their examples end tag lists with `TAG_END`. These are the same types as `int32`, `uint32`, `uint16` and `STRPTR` of the other articles, and `TAG_END` is the same value as `TAG_DONE`; this article follows the headers so that the prototypes match.

### Which Interface for Which Program?

| You want | Use |
|---|---|
| a client with one connection and no window | blocking calls of `ISocket`, or newlib sockets |
| source that also compiles on Linux | [newlib sockets](#newlib-sockets) |
| a server | `ISocket` with [`WaitSelect()`](#waiting-waitselect-and-events) |
| a window together with connections | [Sockets in an Event Loop](sockets_in_event_loops.md) |
| a connection from a program that only knows files | the `TCP:` device, see [below](#structure-of-the-stack) |
| a server that is needed now and then | the [superserver](#servers-on-demand) |
| encrypted connections, HTTPS | AmiSSL on top of a socket: [TLS With AmiSSL](tls_with_amissl.md) |

Do **not** use sockets between two programs on the same machine if both are yours: an Exec message carries a pointer without a copy ([Messages and Signals](../03_exec/messages_and_signals.md)). And a protocol that is not IP needs the [network driver](sana2_drivers.md) itself.

---

## Structure of the Stack

```mermaid
flowchart TB
    subgraph P1["Process A"]
        A1["ISocket A"] --> B1["base A<br/>256 descriptors<br/>errno, signal masks"]
        N["newlib socket()"]
    end
    subgraph P2["Process B"]
        A2["ISocket B"] --> B2["base B<br/>256 descriptors<br/>errno, signal masks"]
    end
    N --> NL["newlib.library<br/>its own descriptor numbers"]
    T["TCP: handler"] --> ST
    B1 --> ST["Stack inside bsdsocket.library<br/>sockets, routes, resolver"]
    B2 --> ST
    NL -.->|"path inferred"| ST
    ST -->|"queued I/O requests"| DR["SANA-II driver<br/>p50x0_eth.device"]
```

The picture shows two processes, each with a base of its own, and below them the one stack that serves all. A program can also use the sockets of the C library newlib, but the two interfaces do not share descriptors; see [newlib Sockets](#newlib-sockets).

The library is loaded from `LIBS:` when something opens it first. On an X5000 that happened before the Workbench appeared, and the network driver followed a little later, loaded by `AddNetInterface` in `S:Network-Startup`. The library starts four processes, all at priority 0. Their names tell most of what they do:[^processes]

| Process | Task |
|---|---|
| `TCP/IP Control` | owns a public message port of the same name; apparently the stack's own process |
| `TCP/IP Configuration` | probably rereads files in `DEVS:Internet` when they change, and runs DHCP |
| `TCP/IP Superserver` | starts servers named in `DEVS:Internet/servers`, like `inetd` |
| `TCP/IP Log` | shows and records log messages |

`TCP:` is a DOS device added when the library starts. `TCP:host/port` opens a connection, `TCP:port` accepts one, and any program that can read a file can use it.

Besides `AF_INET`, the family of IPv4, the stack has one other family, `AF_ROUTE` (17), which takes only raw sockets and carries routing messages, not network traffic.[^stack]

---

## The Library Base and Its State

### One Base per Process, Not per Opener

The autodoc says that every `OpenLibrary()` returns a base crafted for the opener. In fact the unit is the **process**, not the call:[^base]

| Test | Result with 4.307 |
|---|---|
| Open the library twice in one process | the same base and the same interface twice; the open count of this base is 2 |
| Open it in a child process | a different base, first descriptor is 0 again |
| `socket()` or `recv()` through the parent's interface in the child | −1, error 13 (`EACCES`) |
| `gethostbyname("localhost")` in the same way | works: the check is not in every function |
| The same after `SBTC_CAN_SHARE_LIBRARY_BASES` was set to 1 | works |

So if your process opens the library twice, treat it as one object. A link library or a plug-in in your process shares your descriptor numbers, your `errno` pointer and your break mask.

One base per worker is affordable. The autodoc calls reopening costly and advises to use it sparingly, but it also puts a base below 500 bytes unless the resolver is used, and under emulation opening one took less than a millisecond. A plain Exec task must not use the library: the autodoc says that tasks are prevented from calling it, and that it may not even open.

### What a Base Contains

| State | Set or read with | Default in 4.307 |
|---|---|---|
| Descriptor table | `SBTC_DTABLESIZE` | 256 entries |
| Error number | `Errno()`, or `SBTC_ERRNO` | — |
| Pointer to the program's `errno` | `SBTC_ERRNOPTR(sizeof(errno))` | not linked |
| Break signal | `SBTC_BREAKMASK` | `SIGBREAKF_CTRL_C` (0x1000) |
| Event signal | `SBTC_SIGEVENTMASK` | none |
| Sharing with other processes | `SBTC_CAN_SHARE_LIBRARY_BASES` | off |

All of these go through one call, `SocketBaseTags()`. Each tag code is wrapped in a macro that says whether you read or write, and whether the value is in the tag or behind a pointer:

```c sdk=libraries/bsdsocket.h
#define SBTC_BREAKMASK		1
#define SBTC_SIGEVENTMASK	4
#define SBTC_DTABLESIZE		8
#define SBTC_CAN_SHARE_LIBRARY_BASES 51
#define SBTC_SYSTEM_STATUS 56
```

The return value is 0, or the index of the first tag that failed. `SBTM_GETREF()` and `SBTM_SETVAL()` are the two forms used in practice.

Be careful with the rest of the tag list. Other options of the same call change the **whole stack**: IP forwarding, time to live, UDP checksums, the answer to ping, the log file. There is no protection; any program can set them.[^tags]

### Is the Network Up?

A successful `OpenLibrary()` proves nothing about a connection. Query `SBTC_SYSTEM_STATUS`, which returns a set of bits. A configured system with Ethernet answers 0x3D: interfaces (0x01), broadcast interfaces (0x04), resolver (0x08), routes (0x10) and default route (0x20), but no point-to-point interface (0x02). To learn about address changes, set `SBTC_SIG_ADDRESS_CHANGE_MASK`; the signal does not say what changed.[^tags]

---

## Errors, Ctrl-C and Blocking Calls

Functions return −1 and store a code. The codes are BSD numbers, the same as in newlib's `errno.h`: 9 `EBADF`, 24 `EMFILE`, 32 `EPIPE`, 35 `EWOULDBLOCK`, 36 `EINPROGRESS`, 61 `ECONNREFUSED`. With `ISocket` they do **not** arrive in `errno` unless you link the variable. Read `Errno()` at once, or link:

```c fragment
ISocket->SocketBaseTags(SBTM_SETVAL(SBTC_ERRNOPTR(sizeof(errno))), &errno, TAG_END);
```

There is no `SIGPIPE`. Writing to a connection that the peer has closed can succeed once, and then returns −1 with `EPIPE`.[^errors]

A blocking call returns −1 with `EINTR` when the break signal arrives, and the signal **stays set** so that the program can see it. A call that does not have to wait ignores the signal. If you want a different abort signal, for example one that a parent process sends, put it into `SBTC_BREAKMASK`.

One trap belongs to the C library, not to the stack. newlib tests Ctrl-C in its output functions. A program can leave `WaitSelect()` correctly with `EINTR` and be ended by newlib at the next `printf()`, before it has closed the library. Call `signal(SIGINT, SIG_IGN)` when the program handles the signal itself.

---

## Waiting: WaitSelect() and Events

A GUI program sleeps in `Wait()` on the signals of its windows. A network program sleeps in `select()`. `WaitSelect()` joins them: it takes the three descriptor sets, a timeout and a pointer to an Exec signal mask. Before the call the mask names the signals to wait for, for example the `WINDOW_SigMask` of a ReAction window; afterward it holds those that arrived. The complete loop for a window with sockets is in [Sockets in an Event Loop](sockets_in_event_loops.md#step-1-a-window-plus-sockets-with-waitselect).

```mermaid
sequenceDiagram
    participant P as Program
    participant L as bsdsocket.library
    participant X as Window port or timer
    P->>L: WaitSelect(n, &rd, &wr, 0, &tv, &sigs)
    Note over P,L: process sleeps on sockets, timeout, sigs and break mask
    X-->>P: Signal()
    L->>P: returns 0, sigs = arrived signals
    P->>X: GetMsg() until empty
    P->>L: WaitSelect() with sets and sigs filled in again
    L->>P: returns 1, rd = ready descriptors
```

What it returns when several things happen at once:[^waitselect]

| Situation | Return | `*signals` afterward |
|---|---|---|
| Timeout | 0 | 0 |
| User signal only | 0 | the signal; it is cleared in the task |
| Data ready and user signal | 1 | both reported in one call |
| Ctrl-C, not in the mask | −1, `EINTR` | unchanged, meaningless; signal still set |
| Ctrl-C **and** data ready | −1, `EINTR` | the data is still there for the next call |
| Ctrl-C included in the user mask | number of ready sockets | 0x1000, treated like any user signal |
| `tv_usec` above 999,999 | −1, `EINVAL` | — |

After −1 the descriptor sets are not modified, so every bit you set is still set. Testing them would report all sockets as ready.

Treat the timeout as approximate and do not build a clock from it: 200 ms came back after 181 and 183 ms in two runs under emulation. `WaitSelect()` needs about 4000 bytes of stack.

### Socket Events

The alternative needs no descriptor sets, but it reports changes and not states. Allocate a signal, set its mask with `SBTC_SIGEVENTMASK`, and select events per socket with `setsockopt()` and the option `SO_EVENTMASK`. When the signal arrives, call `GetSocketEvents()` until it returns −1; each call names a socket and its event bits. The signal can be part of a normal `Wait()`.

The price is a stricter protocol: after an `FD_READ` the program must read until `EWOULDBLOCK`, because data that it leaves behind is not announced again. Prototypes, code and the observed events are in [Sockets in an Event Loop](sockets_in_event_loops.md#step-2-socket-events).

### Choosing a Way to Wait

| Program | Use |
|---|---|
| Client with one connection, no window | blocking calls; Ctrl-C works by itself |
| Server, or a window plus some sockets, in a loop that you write yourself | `WaitSelect()` in place of `Wait()`, with the window signals in the mask |
| A loop that you cannot change, because a framework or a library calls `Wait()` for you | socket events, or a network process that sends messages |
| Ported POSIX code | newlib `select()`, or its extension `waitselect()` with a signal mask (`sys/select.h`) |

The criterion is who calls `Wait()`. A ReAction program does so itself, so it belongs to the second row. [Sockets in an Event Loop](sockets_in_event_loops.md#which-way-to-wait) compares the two ways in detail.

---

## Several Processes

If one process with one loop can do the job, stay there: no hand-over, no shared state.

If you need workers, give each its own base and hand the sockets over. The owner calls `ReleaseSocket(fd, UNIQUE_ID)` and gets a number. It passes the number to the worker, which calls `ObtainSocket(id, AF_INET, SOCK_STREAM, 0)` on its own base. What travels between the processes is the number, never a descriptor:[^handover]

```mermaid
sequenceDiagram
    participant R as Peer
    participant S as Stack
    participant O as Owner, base A
    participant W as Worker, base B
    R->>S: connect()
    O->>S: accept()
    S-->>O: descriptor in base A
    O->>S: ReleaseSocket(fd, UNIQUE_ID)
    S-->>O: number of the socket
    Note over O: fd is invalid now, EBADF
    Note over S: from here nobody<br/>owns the socket
    O->>W: the number, by message or as entry data
    R->>S: send(), the data is kept
    W->>S: OpenLibrary() creates base B
    W->>S: ObtainSocket(number, AF_INET, SOCK_STREAM, 0)
    S-->>W: descriptor in base B
    Note over S,W: the worker owns the socket
    W->>S: recv()
    S-->>W: the data
```

The descriptor becomes invalid in the sender (`EBADF`), and data sent in between is not lost. A second `ObtainSocket()` with the same number fails. `ReleaseCopyOfSocket()` keeps the original open.

A released socket that nobody picks up is owned by nobody, so handle the case that the worker does not start. Both calls return −1 on failure. `ReleaseSocket()` fails with `ENOMEM`, `EBADF`, or `EINVAL` if you chose a number yourself that must be unique and is already in use; `ObtainSocket()` for example with `EBADF` if no socket has this number, or `EMFILE` if the table of the worker is full.

Seen from the socket, the hand-over is one of several changes of owner:

```mermaid
stateDiagram-v2
    state "Descriptor in base A" as A
    state "Released: a number, no owner" as N
    state "Descriptor in base B" as B
    state "Closed" as X
    state "Open without a program" as O
    [*] --> A: socket() or accept()
    A --> N: ReleaseSocket(fd, UNIQUE_ID)
    N --> B: ObtainSocket(number, ...) in the worker
    N --> N: nobody obtains it
    A --> X: CloseSocket(), or CloseLibrary() of base A
    B --> X: CloseSocket(), or CloseLibrary() of base B
    A --> O: program ends without CloseLibrary()
    X --> [*]
```

*Two states have no exit by themselves: the released socket that nobody obtains, and the socket of a base that was never closed, which can be base B as well ([pitfall 1](#1-the-orphaned-base-ending-without-closelibrary)).*

The third way is a shared base. `SBTC_CAN_SHARE_LIBRARY_BASES` allows calls from any process, but there is still one error number for all, and signals go only to the process that configured them. `SBTC_ERROR_HOOK` is called in the context of the caller and can deliver errors per process.

### Servers on Demand

A server need not run all the time. The superserver runs the program named in `DEVS:Internet/servers`; the program tests `ProcessIsServer(NULL)` and takes its connection with `ObtainServerSocket()`.

```mermaid
sequenceDiagram
    participant R as Peer
    participant S as TCP/IP Superserver
    participant P as Server program
    participant L as bsdsocket.library, base of the program
    R->>S: connect() to a port from DEVS:Internet/servers
    S->>P: starts the program named for this port
    P->>L: OpenLibrary()
    P->>L: ProcessIsServer(NULL)
    L-->>P: TRUE, started by the superserver
    P->>L: ObtainServerSocket()
    L-->>P: descriptor of the connection, or -1 if there is none or it was already claimed
    P->>R: recv(), send()
    P->>L: CloseSocket(), CloseLibrary()
```

Both functions are extensions; `SBTC_HAVE_SERVER_API` tells whether a library has them.[^server]

---

## newlib Sockets

newlib, the C library, offers `socket()`, `select()`, `gethostbyname()` and the rest without opening anything. The rule "one base per process" does not show there: a child process can use the parent's descriptor and create its own without preparation. These functions are entry points into newlib.library, which in turn seems to use bsdsocket.library.[^newlib]

The catch is that newlib has **its own numbers**. After standard input, output and error, the first socket is 3, while `ISocket` in the same process counts differently, and neither side knows the numbers of the other. Never pass a descriptor from one API to the other. `read()`, `write()` and `close()` work on newlib sockets; with `ISocket` use `recv()`, `send()` and `CloseSocket()`.

| | `ISocket` | newlib |
|---|---|---|
| Portable source | no | yes |
| Exec signals | `WaitSelect()`, events | `waitselect()` |
| Stack options, interfaces, monitoring | yes | no |
| Descriptor type | base-specific number | C library file descriptor |

---

## Functions Without Code

Before bsdsocket.library 4.370 of FE Update 3, `getaddrinfo()` and five related functions exist, but have no code. Use `gethostbyname()` if your program shall run on older systems.

A header newer than the library is a real risk here. The SDK interface header dates from 2016 or later; the library up to FE Update 2, version 4.307, is from 2012. The gap has a nasty form, because the missing functions do not crash. They return 0, and for `getaddrinfo()` that means success:[^gaps]

| Function | In the SDK | With 4.307 |
|---|---|---|
| `getaddrinfo()`, `freeaddrinfo()`, `gai_strerror()`, `getnameinfo()`, `gethostbyname_r()`, `gethostbyaddr_r()` of `ISocket` | declared, documented | the slots exist and point to the same code as `Reserved1()`. It returns 0, so `getaddrinfo()` reports **success** and leaves the list NULL |
| newlib `getaddrinfo()` | declared | linking it makes the program refuse to start: "requires newlib.library 53.49 or newer!" (newlib 53.36). With 53.62 of FE Update 2 the program starts, and the call returns −11 with the text "no reentrant resolve functions" |

A test for a non-null pointer or for the size of the interface does not reveal such a stub. Ask the library:

```c fragment
ULONG have = 0;

if (ISocket->SocketBaseTags(SBTM_GETREF(SBTC_HAVE_GETHOSTADDR_R_API), &have, TAG_END) != 0)
    have = 0;            /* 4.307 does not know the tag and returns 1 */
```

**From 4.370 (FE Update 3) on the six functions have code**, and the query above returns 0 and TRUE. `getaddrinfo()` still has limits there:

| Call with 4.370 | Result |
|---|---|
| port "80", `ai_socktype` `SOCK_STREAM` | right address and port |
| "http" or an unknown service, `SOCK_STREAM` | 0 for success, but port 0 |
| "80" or a service, socket type 0 or no hints | −8, `EAI_SERVICE`; for a number the autodoc says so |

So set the socket type and pass the port as a number, or take it from `getservbyname()`. See [N3](../13_diagnostics/known_defects.md#n3-service-names-in-getaddrinfo). On older systems use `gethostbyname()`, and copy the result before the next call, because it points to static storage.

A program that shall run on every release can decide like this:

```mermaid
flowchart TD
    Q["SocketBaseTags(SBTM_GETREF(<br/>SBTC_HAVE_GETHOSTADDR_R_API), &have)"] --> R{"Returns 0, and<br/>have is TRUE?"}
    R -->|"no: 4.307, up to FE Update 2"| H["gethostbyname(), copy the result;<br/>port from getservbyname()"]
    R -->|"yes: 4.370, FE Update 3"| G["getaddrinfo() with ai_socktype SOCK_STREAM<br/>and the port as a number"]
    G --> C{"Result 0 and<br/>a list that is not NULL?"}
    C -->|"yes"| OK["use the list, then freeaddrinfo()"]
    C -->|"no"| H
```

The other groups have tags too: routing, interface, monitoring, DNS, server and kernel memory functions all answer "supported" in 4.307.

One default differs from its documentation. The autodoc says that names are translated from ISO 8859-1 for international domains (`IDNCS_ISO_8859_LATIN_1`, 1), but 4.307 returned 0, `IDNCS_ASCII`, no translation.

---

## Complete Example: An Echo Server

An echo server for up to 16 clients in one loop. A child process with its own base tests it over the loopback interface; its end, reported by dos.library as a signal, stops the server. Build with `ppc-amigaos-gcc -mcrt=newlib echo.c -lauto`. If all goes well, it prints `echo correct`.[^example]

```c
#include <proto/exec.h>
#include <proto/dos.h>
#include <signal.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#define __NOLIBBASE__                    /* no global SocketBase and ISocket: */
#define __NOGLOBALIFACE__                /* this program has a pointer per process */
#include <proto/bsdsocket.h>

#define MAX_CLIENTS 16

struct Client { LONG fd; LONG used; char buf[1024]; };

static UWORD serverPort;                 /* written before the child starts */
static LONG childResult = -1;

/* Every process opens its own library base. */
static struct SocketIFace *openSockets(struct Library **base)
{
    struct SocketIFace *ISock = NULL;

    *base = IExec->OpenLibrary("bsdsocket.library", 4);
    if (*base)
        ISock = (struct SocketIFace *)IExec->GetInterface(*base, "main", 1, NULL);
    if (*base && !ISock) {
        IExec->CloseLibrary(*base);
        *base = NULL;
    }
    return ISock;
}

static void closeSockets(struct Library *base, struct SocketIFace *ISock)
{
    if (ISock)
        IExec->DropInterface((struct Interface *)ISock);
    if (base)
        IExec->CloseLibrary(base);       /* also closes its descriptors */
}

static void loopback(struct sockaddr_in *a, UWORD port)
{
    memset(a, 0, sizeof *a);
    a->sin_len = sizeof *a;              /* BSD 4.4: the length is in the address */
    a->sin_family = AF_INET;
    a->sin_port = htons(port);
    a->sin_addr.s_addr = htonl(INADDR_LOOPBACK);
}

/* Test client: sends one line and reads until all of it has come back. */
static int32 clientEntry(STRPTR args, int32 length, struct ExecBase *sysbase)
{
    (void)args; (void)length; (void)sysbase;    /* the documented form; unused here */
    static const char text[] = "echo this";
    struct Library *base;
    struct SocketIFace *ISock = openSockets(&base);
    struct sockaddr_in to;
    char in[sizeof text];
    LONG fd = -1, got = 0, n;

    if (ISock)
        fd = ISock->socket(AF_INET, SOCK_STREAM, 0);
    if (fd >= 0) {
        loopback(&to, serverPort);
        if (ISock->connect(fd, (struct sockaddr *)&to, sizeof to) == 0 &&
            ISock->send(fd, (APTR)text, sizeof text, 0) == (LONG)sizeof text) {
            while (got < (LONG)sizeof text &&
                   (n = ISock->recv(fd, in + got, sizeof text - got, 0)) > 0)
                got += n;
            if (got == (LONG)sizeof text && memcmp(in, text, sizeof text) == 0)
                childResult = 0;
        }
        ISock->CloseSocket(fd);
    }
    closeSockets(base, ISock);
    return 0;
}

static void acceptClient(struct SocketIFace *ISock, LONG listener, struct Client *c)
{
    LONG on = 1, i, fd = ISock->accept(listener, NULL, NULL);

    if (fd < 0)
        return;
    for (i = 0; i < MAX_CLIENTS && c[i].fd >= 0; i++)
        ;
    if (i == MAX_CLIENTS || ISock->IoctlSocket(fd, FIONBIO, &on) < 0) {
        ISock->CloseSocket(fd);
        return;
    }
    c[i].fd = fd;
    c[i].used = 0;
}

/* Returns 0 when the client is gone. */
static int serveClient(struct SocketIFace *ISock, struct Client *c, int canRead, int canWrite)
{
    LONG n;

    if (canRead) {
        n = ISock->recv(c->fd, c->buf + c->used, sizeof c->buf - c->used, 0);
        if (n == 0 || (n < 0 && ISock->Errno() != EWOULDBLOCK))
            return 0;
        if (n > 0)
            c->used += n;
    }
    if (canWrite && c->used) {
        n = ISock->send(c->fd, c->buf, c->used, 0);
        if (n < 0 && ISock->Errno() != EWOULDBLOCK)
            return 0;
        if (n > 0) {
            c->used -= n;
            memmove(c->buf, c->buf + n, c->used);
        }
    }
    return 1;
}

/* Returns when quitMask arrives (TRUE) or after Ctrl-C or an error (FALSE). */
static int serve(struct SocketIFace *ISock, LONG listener, ULONG quitMask)
{
    static struct Client c[MAX_CLIENTS];
    fd_set rd, wr;
    ULONG sigs;
    LONG i, n, top;
    int quit = FALSE;

    for (i = 0; i < MAX_CLIENTS; i++)
        c[i].fd = -1;
    for (;;) {
        FD_ZERO(&rd);                    /* WaitSelect() overwrites the sets */
        FD_ZERO(&wr);
        FD_SET(listener, &rd);
        top = listener;
        for (i = 0; i < MAX_CLIENTS; i++) {
            if (c[i].fd < 0)
                continue;
            if (c[i].used < (LONG)sizeof c[i].buf)
                FD_SET(c[i].fd, &rd);
            if (c[i].used)               /* ask for "writable" only with data to send */
                FD_SET(c[i].fd, &wr);
            if (c[i].fd > top)
                top = c[i].fd;
        }
        sigs = quitMask;                 /* and the mask too */
        n = ISock->WaitSelect(top + 1, &rd, &wr, NULL, NULL, &sigs);
        if (n < 0)
            break;                       /* Ctrl-C or an error: sets and mask invalid */
        if (sigs & quitMask) {
            quit = TRUE;
            break;
        }
        if (n == 0)
            continue;
        if (FD_ISSET(listener, &rd))
            acceptClient(ISock, listener, c);
        for (i = 0; i < MAX_CLIENTS; i++) {
            if (c[i].fd >= 0 && !serveClient(ISock, &c[i], FD_ISSET(c[i].fd, &rd) != 0,
                                             FD_ISSET(c[i].fd, &wr) != 0)) {
                ISock->CloseSocket(c[i].fd);
                c[i].fd = -1;
            }
        }
    }
    for (i = 0; i < MAX_CLIENTS; i++)
        if (c[i].fd >= 0)
            ISock->CloseSocket(c[i].fd);
    return quit;
}

int main(void)
{
    struct Library *base;
    struct SocketIFace *ISock = openSockets(&base);
    struct sockaddr_in a;
    socklen_t len = sizeof a;
    int8 bit = IExec->AllocSignal(-1);
    LONG fd = -1;

    signal(SIGINT, SIG_IGN);             /* else newlib ends the program at the next printf() */
    if (ISock && bit != -1)
        fd = ISock->socket(AF_INET, SOCK_STREAM, 0);
    loopback(&a, 0);                     /* port 0: the stack picks one */
    if (fd >= 0 && ISock->bind(fd, (struct sockaddr *)&a, sizeof a) == 0 &&
        ISock->listen(fd, 5) == 0 &&
        ISock->getsockname(fd, (struct sockaddr *)&a, &len) == 0) {
        serverPort = ntohs(a.sin_port);
        /* dos.library sends the signal at the very end of the child. */
        if (IDOS->CreateNewProcTags(NP_Start, clientEntry, NP_Name, "echo client",
                                    NP_Child, TRUE, NP_StackSize, 32768,
                                    NP_NotifyOnDeathSigTask, NULL,   /* NULL: this process */
                                    NP_NotifyOnDeathSignalBit, bit, TAG_END)) {
            int gone = serve(ISock, fd, 1UL << bit);

            ISock->CloseSocket(fd);      /* a client that still waits gets an error now */
            fd = -1;
            if (!gone)
                IExec->Wait(1UL << bit);
        }
    }
    printf("port %u: %s\n", serverPort, childResult == 0 ? "echo correct" : "failed");
    if (fd >= 0)
        ISock->CloseSocket(fd);
    closeSockets(base, ISock);
    if (bit != -1)
        IExec->FreeSignal(bit);
    return childResult == 0 ? 0 : 20;
}
```

Four things in it are worth copying. Sets and mask are rebuilt before each call. A socket is in the write set only while there is something to send, otherwise the loop would spin. The client sockets are non-blocking (`IoctlSocket()` with `FIONBIO`), so one slow client cannot stop the others. And the child opens its own library.

The two `#define` lines before `<proto/bsdsocket.h>` belong to that last point. Without them the header declares a global `ISocket`, and `-lauto` would open it for the main process; a call through it in the child would compile and fail with `EACCES`. With them neither the base nor the interface is declared, and every function must be handed its pointer. A program with one process does not need them ([SDK Layout](../12_toolchain/sdk_layout.md#headers)). The death signal is one of the ways to learn of a child's end that [Processes](../05_dos/processes.md#six-ways-to-learn-of-the-end) compares; `NULL` for `NP_NotifyOnDeathSigTask` means the process that calls `CreateNewProcTags()`.

One simplification: the server closes a connection as soon as `recv()` returns 0, and drops what it has not yet sent back. A server whose clients use `shutdown()` must first empty its buffer.

---

## Best Practices

1. Open the library once in every process that uses sockets, and close it on every exit path.
2. Read `Errno()` directly after the call that failed, or link your variable with `SBTC_ERRNOPTR`.
3. Fill in the descriptor sets and the signal mask again before each `WaitSelect()`, and look at them only if the result is not negative.
4. Make sockets non-blocking in an event loop, and read until `EWOULDBLOCK` when you use socket events ([Sockets in an Event Loop](sockets_in_event_loops.md)).
5. Hand a socket over with `ReleaseSocket()` and `ObtainSocket()`, never as a number of your own base.
6. Test the version of the library before you call `getaddrinfo()`.
7. Use `htons()` and `htonl()`, although they change nothing on this processor.

---

## Pitfalls and Antipatterns

### 1. The Orphaned Base: Ending Without CloseLibrary()

```c fragment
struct SocketIFace *ISock = openSockets(&base);
...
if (error)
    exit(20);            /* wrong: base and sockets stay */
```

```c fragment
if (error)
    rc = 20;             /* right: every path reaches the end */
...
closeSockets(base, ISock);
return rc;
```

AmigaOS does not track resources, so the base and its sockets survive the program. Listening ports stay in use. Worse, the library finds a base by the address of the process, and addresses are reused. A later, unrelated program can run in a process at the same address, get the old base back, and fail at its first `socket()` because the descriptor table is still full. A shell command runs in the process of the shell, so there the next command must inherit the state every time.[^leak]

`-lauto` adds a destructor that closes the library; it does not run when the program crashes.

### 2. The Borrowed Descriptor: Passing a Descriptor to a Worker

```c fragment
IDOS->CreateNewProcTags(NP_Start, worker, NP_UserData, fd, TAG_END);  /* wrong */
```

```c fragment
/* Right: the owner passes a number that every base understands ... */
LONG id = ISocket->ReleaseSocket(fd, UNIQUE_ID);
if (id != -1 &&
    !IDOS->CreateNewProcTags(NP_Start, worker, NP_UserData, id, TAG_END))
    fd = ISocket->ObtainSocket(id, AF_INET, SOCK_STREAM, 0);  /* no worker: take it back */

/* ... and the worker gets a descriptor of its own base. */
fd = ISock->ObtainSocket(id, AF_INET, SOCK_STREAM, 0);
```

In the worker's base the number `fd` is unused, or it is a different socket.

### 3. The Stale Set: Reading the Sets After an Error

```c fragment
WaitSelect(n, &rd, ...);      /* wrong: result ignored */
if (FD_ISSET(fd, &rd))        /* still true after EINTR */
    recv(fd, ...);            /* blocks */
```

```c fragment
if (WaitSelect(n, &rd, ...) > 0 && FD_ISSET(fd, &rd))   /* right */
    recv(fd, ...);
```

After −1 the sets are what you put in, so every socket looks ready.

### 4. The Swallowed Ctrl-C: Shared Bits in Break Mask and User Mask

If Ctrl-C is in both, it is reported as a user signal and `WaitSelect()` does not fail. That is legal and sometimes convenient, but code that waits for `EINTR` then never ends. Leave the signal out of the user mask, or test for it there.

### 5. The Invisible Error: Leaving Out htons()

```c fragment
to.sin_port = 80;            /* works here, wrong on every little-endian system */
to.sin_port = htons(80);     /* right everywhere */
```

Network byte order is big-endian, and so is AmigaOS 4. That is why the forgotten macro is invisible here.

---

## Compared with Other Systems

The interface comes from the 68k Amiga. AmigaOS up to 3.1 had no sockets of its own; the user installed a stack such as AmiTCP, and it brought bsdsocket.library. AmigaOS 4 delivers the stack with the system and keeps the interface.

| | AmigaOS 4, `ISocket` | Linux | Windows, Winsock |
|---|---|---|---|
| The stack is in | a shared library | the kernel | the kernel |
| Before the first call | `OpenLibrary()`, `GetInterface()` in each process | nothing | `WSAStartup()` |
| A descriptor belongs to | the library base, so to one process | the process with all its threads | the process with all its threads |
| Error number | `Errno()` | `errno` | `WSAGetLastError()` |
| Close | `CloseSocket()` | `close()` | `closesocket()` |
| Wait for network and system events | `WaitSelect()` with a signal mask | `epoll` with `eventfd` or `signalfd` | `WSAEventSelect()` with `WSAWaitForMultipleEvents()` |
| Give a socket to another process | `ReleaseSocket()`, `ObtainSocket()` | `SCM_RIGHTS` message | `WSADuplicateSocket()` |
| When the program crashes | sockets stay open | sockets are closed | sockets are closed |

[Socket events](sockets_in_event_loops.md#step-2-socket-events) behave like edge-triggered `epoll`: both report a change once, and both need non-blocking sockets that are read until empty. The comparison ends at the wake-up, which here is an ordinary Exec signal.[^compare]

A programmer from Linux should drop these habits:

| Habit | On AmigaOS 4 |
|---|---|
| Sockets are files | only inside newlib, not for dos.library |
| Threads share descriptors | only with a shared base or through newlib |
| The system cleans up after a crash | it does not |
| `SIGPIPE`, `poll()`, `epoll`, Unix domain sockets | not in `ISocket`; network traffic is `AF_INET` only |
| IPv6 | no |

---

## References

- SDK 54.25, `netinclude` tree: `interfaces/bsdsocket.h`, `libraries/bsdsocket.h`, `sys/socket.h`; newlib `sys/select.h`
- SDK 54.25 autodoc `bsdsocket.doc`: `OpenLibrary`, `SocketBaseTagList`, `WaitSelect`, `GetSocketEvents`, `ReleaseSocket`, `ObtainSocket`, `ObtainServerSocket`
- Roadshow documentation on the system disk (`Documentation/Roadshow`): `roadshow.doc`, `tcp-handler.doc`, `RoadshowControl.doc`
- [curl pull request 9265: threaded resolver on AmigaOS 4.x](https://github.com/curl/curl/pull/9265)
- [Developing Network Applications](https://wiki.amigaos.net/wiki/Developing_Network_Applications), AmigaOS wiki, for further reading

## See Also

- [Sockets in an Event Loop](sockets_in_event_loops.md) — a window plus sockets, socket events with code, a client that does not block
- [TLS With AmiSSL](tls_with_amissl.md) — encrypted connections
- [SANA-II Drivers](sana2_drivers.md) — below the stack
- [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md) — signals, ending a child safely
- [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md) — per-opener bases and interfaces
- [Interface Catalog](../15_references/interface_catalog.md) — stub slots and how to test for them

[^stack]: Origin: `roadshow.doc` §1 in the Roadshow documentation. Families: `bsdsocket.doc/-networking-` lists `AF_INET` alone, `bsdsocket.doc/-route-` describes the other. Of the families 0 to 31, `socket()` accepted only `AF_INET` (2) for streams and datagrams on the emulated X5000.
[^processes]: Read in the running system on the emulated X5000. The tasks of the first two are concluded from their names, the others are documented; `TCP:` from `tcp-handler.doc`.
[^base]: Tried with 4.307 on the emulated X5000; the statement about tasks was not tried. Opening the library and getting the interface took 0.2 and 0.5 ms in two runs, which are emulated times. The base in a library list is a public template, not one of the private bases. Size, cost and rules: `bsdsocket.doc/OpenLibrary`.
[^tags]: `bsdsocket.doc/SocketBaseTagList`; defaults and the status 0x3D read with 4.307 on the emulated X5000.
[^errors]: Codes compared between SDK headers and results on the emulated X5000. The interrupted call was a `recv()` that waited for a datagram; `socket()` succeeded with a pending Ctrl-C, as the autodoc says.
[^waitselect]: Measured with 4.307 on the emulated X5000; stack size from `bsdsocket.doc/WaitSelect`.
[^handover]: Tried on the emulated X5000, where the receiver got the socket as its descriptor 0. Error codes and the rules of the shared base from `bsdsocket.doc/ReleaseSocket`, `bsdsocket.doc/ObtainSocket` and `bsdsocket.doc/SocketBaseTagList`; servers from `bsdsocket.doc/ObtainServerSocket`.
[^newlib]: Tried with newlib 53.36 and 53.62; `getsockname()` on the other kind of descriptor failed in both directions. The way through bsdsocket.library is our conclusion from these results and from a linker stub that only jumps to a slot of newlib.library.
[^gaps]: Slots and calls tried on the emulated X5000 with 4.307 and 4.370; `bsdsocket.doc/getaddrinfo`. In August 2022 a contributor to curl also found that `getaddrinfo()` "appears to be broken" on AmigaOS 4.x: [pull request 9265](https://github.com/curl/curl/pull/9265).
[^example]: It was run on the emulated X5000, Pegasos II and Sam460ex, with the child's function declared without parameters and started with the older tag name `NP_Entry`. The listing now has the form that `dos.doc/CreateNewProc` documents, three parameters and `NP_Start`, which is the same tag value in `dos/dostags.h`; in this form it compiles and was not run again.
[^leak]: Seen in a test on the emulated X5000 with two unrelated programs; the case of the shell is our conclusion. The destructor is in `libauto.a` of the SDK.
[^compare]: Linux: [socket(7)](https://man7.org/linux/man-pages/man7/socket.7.html), [socket(2)](https://man7.org/linux/man-pages/man2/socket.2.html), [pthreads(7)](https://man7.org/linux/man-pages/man7/pthreads.7.html), [errno(3)](https://man7.org/linux/man-pages/man3/errno.3.html), [epoll(7)](https://man7.org/linux/man-pages/man7/epoll.7.html), [eventfd(2)](https://man7.org/linux/man-pages/man2/eventfd.2.html), [signalfd(2)](https://man7.org/linux/man-pages/man2/signalfd.2.html), [unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html) for `SCM_RIGHTS`, [_exit(2)](https://man7.org/linux/man-pages/man2/_exit.2.html) for the closing of descriptors, [ipv6(7)](https://man7.org/linux/man-pages/man7/ipv6.7.html). Windows: [`WSAStartup()`](https://learn.microsoft.com/en-us/windows/win32/api/winsock2/nf-winsock2-wsastartup), [`WSAGetLastError()`](https://learn.microsoft.com/en-us/windows/win32/api/winsock2/nf-winsock2-wsagetlasterror), [`closesocket()`](https://learn.microsoft.com/en-us/windows/win32/api/winsock2/nf-winsock2-closesocket), [`WSAEventSelect()`](https://learn.microsoft.com/en-us/windows/win32/api/winsock2/nf-winsock2-wsaeventselect), [`WSADuplicateSocket()`](https://learn.microsoft.com/en-us/windows/win32/api/winsock2/nf-winsock2-wsaduplicatesocketw), [terminating a process](https://learn.microsoft.com/en-us/windows/win32/procthread/terminating-a-process), [threads](https://learn.microsoft.com/en-us/windows/win32/procthread/about-processes-and-threads), [filtering platform](https://learn.microsoft.com/en-us/windows/win32/fwp/windows-filtering-platform-architecture-overview) for the TCP/IP stack in the kernel. The history: [readme of AmiTCP 3.0](https://aminet.net/package/comm/net/AmiTCP-bin-30b2).
[^server]: `bsdsocket.doc/ProcessIsServer` and `bsdsocket.doc/ObtainServerSocket`. Not tried here.
