[← Home](../README.md) · [Networking](README.md)

# bsdsocket.library — Sockets, Per-Process State and the Event Loop

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE with bsdsocket.library 4.307 (Roadshow); other versions are marked

## Overview

A server written for Linux is ported in an afternoon. The accept loop works. Then each connection is moved into a worker process, as one would use a thread, and every socket call in the worker fails with error 13, "Permission denied". The socket is fine. The worker used the library base of its parent, and on AmigaOS the socket descriptors do not belong to the system or to the program: they belong to a *library base*, and the base belongs to one process.

That is the central idea of this library. There is no kernel that knows about sockets. bsdsocket.library is an ordinary shared library that contains a complete TCP/IP stack, and the base that `OpenLibrary()` returns is a private object with a descriptor table, an error number and signal masks. Everything unusual follows from this:

- A descriptor means nothing to dos.library, and another process needs a hand-over call to get it.
- Closing the library closes the sockets. *Not* closing it leaves them open after the program has ended.
- Waiting for the network and waiting for Exec signals is one call, `WaitSelect()`, because a process can only sleep in one place.

The stack on AmigaOS 4 is **Roadshow** by Olaf Barthel, derived from the 4.4BSD-Lite2 network code, with the programming interface of AmiTCP 4 plus extensions `[Web]` Roadshow documentation, `roadshow.doc` §1. It speaks IPv4 only: the autodoc lists `AF_INET` alone `[AutoDoc]` `bsdsocket.doc/-networking-`, and of the families 0 to 31 `socket()` accepted only `AF_INET` (2) for streams and datagrams `[Live]`. The one other family is `AF_ROUTE` (17), which takes only raw sockets and carries routing messages, not network traffic `[Live]` `[AutoDoc]` `bsdsocket.doc/-route-`.

---

## Architecture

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

A program can use both interfaces, but they do not share descriptors; what is known about the way through newlib.library is in [newlib Sockets](#newlib-sockets).

The library is loaded from `LIBS:` when something opens it first. On the test system the first opener appears before the Workbench, and the network driver is loaded a little later by `AddNetInterface` in `S:Network-Startup` `[Live]`. The library starts four processes, all at priority 0 `[Live]`:

| Process | Task, judging by its name and the documentation |
|---|---|
| `TCP/IP Control` | owns a public message port of the same name; the stack's own process `[Inferred]` |
| `TCP/IP Configuration` | rereads files in `DEVS:Internet` when they change, runs DHCP `[Inferred]` |
| `TCP/IP Superserver` | starts servers named in `DEVS:Internet/servers`, like `inetd` |
| `TCP/IP Log` | shows and records log messages |

`TCP:` is a DOS device added when the library starts. `TCP:host/port` opens a connection, `TCP:port` accepts one, and any program that can read a file can use it `[Web]` Roadshow documentation, `tcp-handler.doc`.

Interfaces, drivers and the files in `DEVS:NetInterfaces` are the subject of [SANA-II Drivers](sana2_drivers.md).

---

## The Library Base Is the State

### One Base per Process

The autodoc says that every `OpenLibrary()` returns a base crafted for the opener `[AutoDoc]` `bsdsocket.doc/OpenLibrary`. Measured, the unit is the **process**, not the call `[Live]`:

| Test | Result with 4.307 |
|---|---|
| Open the library twice in one process | the same base and the same interface twice; the open count of this base is 2 |
| Open it in a child process | a different base, first descriptor is 0 again |
| `socket()` or `recv()` through the parent's interface in the child | −1, error 13 (`EACCES`) |
| `gethostbyname("localhost")` in the same way | works: the check is not in every function |
| The same after `SBTC_CAN_SHARE_LIBRARY_BASES` was set to 1 | works |

The private base is not the entry that a library list shows; that one is a public template `[Live]`. A base is small, below 500 bytes, unless the resolver is used `[AutoDoc]` `bsdsocket.doc/OpenLibrary`. Opening the library and getting the interface took 0.2 and 0.5 ms in two runs (emulated) `[Live]`. A plain Exec task must not use the library: the autodoc says that tasks are prevented from calling it, and that it may not even open. Not tested here.

A process that opens the library twice must therefore treat it as one object. A link library or a plug-in in your process shares your descriptor numbers, your `errno` pointer and your break mask.

### What a Base Contains

| State | Set or read with | Default in 4.307 `[Live]` |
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

Other options with the same call change the **whole stack**: IP forwarding, time to live, UDP checksums, the answer to ping, the log file `[AutoDoc]` `bsdsocket.doc/SocketBaseTagList`. There is no protection; any program can set them.

### Is the Network Up?

A successful `OpenLibrary()` proves nothing about a connection. Query `SBTC_SYSTEM_STATUS`. The configured test system returned 0x3D `[Live]`: interfaces (0x01), broadcast interfaces (0x04), resolver (0x08), routes (0x10) and default route (0x20), but no point-to-point interface (0x02). To learn about address changes, set `SBTC_SIG_ADDRESS_CHANGE_MASK`; the signal does not say what changed `[AutoDoc]`.

---

## Errors, Ctrl-C and Blocking Calls

Functions return −1 and store a code. The codes are BSD numbers and match newlib's `errno.h` where they were compared: 9 `EBADF`, 24 `EMFILE`, 32 `EPIPE`, 35 `EWOULDBLOCK`, 36 `EINPROGRESS`, 61 `ECONNREFUSED` `[Live]` `[SDK]`. With `ISocket` they do **not** arrive in `errno` unless you link the variable. Read `Errno()` at once, or link:

```c fragment
ISocket->SocketBaseTags(SBTM_SETVAL(SBTC_ERRNOPTR(sizeof(errno))), &errno, TAG_END);
```

There is no `SIGPIPE`. Writing to a connection that the peer has closed succeeded once, then returned −1 with `EPIPE` `[Live]`.

A blocking call returns −1 with `EINTR` when the break signal arrives, and the signal **stays set** so that the program can see it. A `recv()` that waited for a datagram behaved this way `[Live]`. A call that does not have to wait ignores the signal `[AutoDoc]`; `socket()` with a pending Ctrl-C succeeded `[Live]`. If you want a different abort signal, for example one that a parent process sends, put it into `SBTC_BREAKMASK`.

One trap belongs to the C library, not to the stack. newlib tests Ctrl-C in its output functions. The first version of a test program for this article left `WaitSelect()` correctly with `EINTR` and was ended by newlib at the next `printf()`, before it had closed the library `[Live]`. Call `signal(SIGINT, SIG_IGN)` when the program handles the signal itself.

---

## Waiting: WaitSelect() and Events

A GUI program sleeps in `Wait()` on the signals of its windows. A network program sleeps in `select()`. `WaitSelect()` joins them: it takes the three descriptor sets, a timeout and a pointer to an Exec signal mask.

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

Measured with 4.307 `[Live]`:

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

A timeout of 200 ms came back after 181 and 183 ms in two runs (emulated) `[Live]`. Treat the timeout as approximate, and do not build a clock from it. `WaitSelect()` needs about 4000 bytes of stack `[AutoDoc]`.

### Socket Events

The alternative needs no descriptor sets. Allocate a signal, set it with `SBTC_SIGEVENTMASK`, and select events per socket with `setsockopt(fd, SOL_SOCKET, SO_EVENTMASK, ...)`. When the signal arrives, call `GetSocketEvents()` until it returns −1; each call names a socket and its event bits. The signal can be part of a normal `Wait()`.

A test over the loopback interface shows how the events behave `[Live]`:

| Action | Events |
|---|---|
| Non-blocking `connect()`, returns −1 with `EINPROGRESS` | listener `FD_ACCEPT`; client 0x1A = `FD_CONNECT`, `FD_READ`, `FD_WRITE` |
| Peer sends 5 bytes | `FD_READ` |
| Read 2 of the 5 bytes | **nothing**, though 3 bytes are left |
| Peer closes | 0x48 = `FD_CLOSE`, `FD_READ` |

Three consequences. An event reports a change, not a state, so read until `EWOULDBLOCK`. `FD_READ` can arrive without data, so the socket must be non-blocking. And an accepted socket does not inherit the event mask of the listener; set it again.

### Which One

| Program | Use |
|---|---|
| Client with one connection, no window | blocking calls; Ctrl-C works by itself |
| Server, or a window plus some sockets | `WaitSelect()` with the window signals in the mask |
| Large existing `Wait()` loop, ReAction or MUI program | socket events, or a network process that sends messages |
| Ported POSIX code | newlib `select()`, or its extension `waitselect()` with a signal mask `[SDK]` `sys/select.h` |

---

## Several Processes

Three designs work, in order of preference.

1. **One process, one loop.** No hand-over, no shared state.
2. **One base per process, sockets handed over.** The owner calls `ReleaseSocket(fd, UNIQUE_ID)` and gets a number. It passes the number to the worker, which calls `ObtainSocket(id, AF_INET, SOCK_STREAM, 0)` on its own base. In a test the descriptor became invalid in the sender (`EBADF`), the receiver got it as its descriptor 0, data sent in between was not lost, and a second `ObtainSocket()` with the same number failed `[Live]`. `ReleaseCopyOfSocket()` keeps the original open. A released socket that nobody picks up is owned by nobody, so handle the case that the worker does not start `[Inferred]`. Both calls return −1 on failure: `ReleaseSocket()` with `ENOMEM`, `EBADF`, or `EINVAL` if you chose a number yourself that must be unique and is already in use, `ObtainSocket()` for example with `EBADF` if no socket has this number, or `EMFILE` if the table of the worker is full `[AutoDoc]` `bsdsocket.doc/ReleaseSocket`, `bsdsocket.doc/ObtainSocket`. The [diagram](#the-hand-over) shows the steps.
3. **A shared base.** `SBTC_CAN_SHARE_LIBRARY_BASES` allows calls from any process. There is still one error number for all, and signals go only to the process that configured them `[AutoDoc]`. `SBTC_ERROR_HOOK` is called in the context of the caller and can deliver errors per process.

### The Hand-Over

What travels between the processes is the number, never a descriptor:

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

### Servers on Demand

Servers can also be started on demand. The superserver runs the program named in `DEVS:Internet/servers`; the program tests `ProcessIsServer(NULL)` and takes its connection with `ObtainServerSocket()` `[AutoDoc]`.

---

## newlib Sockets

newlib offers `socket()`, `select()`, `gethostbyname()` and the rest without opening anything. These functions are entry points into newlib.library, which uses bsdsocket.library `[Inferred]` from a linker stub that only jumps to a slot of newlib.library, and from the results below. Measured `[Live]` newlib 53.36, repeated with 53.62:

- newlib has **its own numbers**. After standard input, output and error, the first socket was 3, while the first number from `ISocket` in the same process was a different one. `getsockname()` on the other kind failed in both directions. Never pass a descriptor from one API to the other.
- `read()`, `write()` and `close()` work on newlib sockets. With `ISocket` use `recv()`, `send()` and `CloseSocket()`.
- A child process could use the parent's descriptor and create its own without preparation. newlib hides the rule about bases.

| | `ISocket` | newlib |
|---|---|---|
| Portable source | no | yes |
| Exec signals | `WaitSelect()`, events | `waitselect()` |
| Stack options, interfaces, monitoring | yes | no |
| Descriptor type | base-specific number | C library file descriptor |

---

## Version Gaps

A header newer than the library is a real risk here. The SDK interface header dates from 2016 or later, the library of the test system from 2012.

| Function | In the SDK | On the test system `[Live]` |
|---|---|---|
| `getaddrinfo()`, `freeaddrinfo()`, `gai_strerror()`, `getnameinfo()`, `gethostbyname_r()`, `gethostbyaddr_r()` of `ISocket` | declared, documented | the slots exist and point to the same code as `Reserved1()`. It returns 0, so `getaddrinfo()` reports **success** and leaves the list NULL |
| newlib `getaddrinfo()` | declared | linking it makes the program refuse to start: "requires newlib.library 53.49 or newer!" (newlib 53.36). With 53.62 of FE Update 2 the program starts, and the call returns −11 with the text "no reentrant resolve functions" |

A test for a non-null pointer or for the size of the interface does not reveal such a stub. Ask the library:

```c fragment
ULONG have = 0;

if (ISocket->SocketBaseTags(SBTM_GETREF(SBTC_HAVE_GETHOSTADDR_R_API), &have, TAG_END) != 0)
    have = 0;            /* 4.307 does not know the tag and returns 1 */
```

**From 4.370 (FE Update 3) on the six functions have code**, and the query above returns 0 and TRUE `[Live]`. `getaddrinfo()` has limits there `[Live]`:

| Call with 4.370 | Result |
|---|---|
| port "80", `ai_socktype` `SOCK_STREAM` | right address and port |
| "http" or an unknown service, `SOCK_STREAM` | 0 for success, but port 0 |
| "80" or a service, socket type 0 or no hints | −8, `EAI_SERVICE`; for a number the autodoc says so `[AutoDoc]` `bsdsocket.doc/getaddrinfo` |

So set the socket type and pass the port as a number, or take it from `getservbyname()`. See [N3](../13_diagnostics/known_defects.md#n3-service-names-in-getaddrinfo).

The other groups have tags too: routing, interface, monitoring, DNS, server and kernel memory functions all answered "supported" `[Live]`. The gap is known outside: in August 2022 a contributor to curl wrote in a pull request that `getaddrinfo()` "appears to be broken" on AmigaOS 4.x `[Web]`. With `gethostbyname()` copy the result before the next call, because it points to static storage `[AutoDoc]`.

One default differs from its documentation: the autodoc says that names are translated from ISO 8859-1 for international domains (`IDNCS_ISO_8859_LATIN_1`, 1). The test system returned 0, `IDNCS_ASCII`, no translation `[Live]`.

---

## Complete Example

An echo server for up to 16 clients in one loop. A child process with its own base tests it over the loopback interface; its end, reported by dos.library as a signal, stops the server. The program was run on the emulated X5000, Pegasos II and Sam460ex and printed `echo correct` `[Live]`. Build with `ppc-amigaos-gcc -mcrt=newlib echo.c -lauto`.

```c
#include <proto/exec.h>
#include <proto/dos.h>
#include <signal.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#define __NOLIBBASE__
#define __NOGLOBALIFACE__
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
static int32 clientEntry(void)
{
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
        if (IDOS->CreateNewProcTags(NP_Entry, clientEntry, NP_Name, "echo client",
                                    NP_Child, TRUE, NP_StackSize, 32768,
                                    NP_NotifyOnDeathSigTask, NULL,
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

The points to copy: sets and mask are rebuilt before each call; a socket is in the write set only while there is something to send, otherwise the loop would spin; the client sockets are non-blocking, so one slow client cannot stop the others; and the child opens its own library. One simplification: the server closes a connection as soon as `recv()` returns 0, and drops what it has not yet sent back. A server whose clients use `shutdown()` must first empty its buffer.

---

## Pitfalls

### 1. Ending Without CloseLibrary()

```c fragment
struct SocketIFace *ISock = openSockets(&base);
...
if (error)
    exit(20);            /* wrong: base and sockets stay */
```

AmigaOS does not track resources, so the base and its sockets survive the program. Listening ports stay in use. Worse, the library finds a base by the address of the process, and addresses are reused. In a test, one program ended without closing. A later, unrelated program ran in a process at the same address, got the old base back, and its first `socket()` failed because the descriptor table was still full `[Live]`. A shell command runs in the process of the shell, so there the next command inherits the state with certainty `[Inferred]`.

Use one exit path that every error reaches, and close the library there. `-lauto` adds a destructor that closes it `[SDK]` `libauto.a`; it does not run when the program crashes.

### 2. Passing a Descriptor to a Worker

```c fragment
IDOS->CreateNewProcTags(NP_Entry, worker, NP_UserData, fd, TAG_END);  /* wrong */
```

In the worker's base this number is unused, or it is a different socket. Pass the number returned by `ReleaseSocket()`.

### 3. Reusing the Sets After an Error

```c fragment
WaitSelect(n, &rd, ...);      /* wrong: result ignored */
if (FD_ISSET(fd, &rd))        /* still true after EINTR */
    recv(fd, ...);            /* blocks */
```

### 4. Shared Bits in Break Mask and User Mask

If Ctrl-C is in both, it is reported as a user signal and `WaitSelect()` does not fail. That is legal and sometimes convenient, but code that waits for `EINTR` then never ends.

### 5. "It Is Big-Endian, htons() Does Nothing"

Right, and that is why a forgotten `htons()` is invisible here and breaks the program on every little-endian system. Use the macros anyway.

### 6. What a Linux Programmer Expects

| Habit | On AmigaOS 4 |
|---|---|
| Sockets are files | only inside newlib, not for dos.library |
| Threads share descriptors | only with a shared base or through newlib |
| The system cleans up after a crash | it does not |
| `SIGPIPE`, `poll()`, `epoll`, Unix domain sockets | not in `ISocket` `[SDK]` `interfaces/bsdsocket.h`; network traffic is `AF_INET` only |
| IPv6 | no |

---

## References

- SDK 54.25, `netinclude` tree: `interfaces/bsdsocket.h`, `libraries/bsdsocket.h`, `sys/socket.h`; newlib `sys/select.h`
- SDK 54.25 autodoc `bsdsocket.doc`: `OpenLibrary`, `SocketBaseTagList`, `WaitSelect`, `GetSocketEvents`, `ReleaseSocket`, `ObtainSocket`, `ObtainServerSocket`
- Roadshow documentation on the system disk (`Documentation/Roadshow`): `roadshow.doc`, `tcp-handler.doc`, `RoadshowControl.doc`
- [curl pull request 9265: threaded resolver on AmigaOS 4.x](https://github.com/curl/curl/pull/9265)
- [Developing Network Applications](https://wiki.amigaos.net/wiki/Developing_Network_Applications), AmigaOS wiki, for further reading

## See Also

- [SANA-II Drivers](sana2_drivers.md) — below the stack
- [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md) — signals, ending a child safely
- [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md) — per-opener bases and interfaces
- [Interface Catalog](../15_references/interface_catalog.md) — stub slots and how to test for them
