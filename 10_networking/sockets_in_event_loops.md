[← Home](../README.md) · [Networking](README.md)

# Sockets in an Event Loop — A Window plus Sockets, Socket Events, a Client That Does Not Block

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE with bsdsocket.library 4.307 (Roadshow); the measured behavior is from that version, the new listings on this page are compiled and not run

## Overview

A program with a window sleeps in `Wait()` until Intuition signals it. A program with a connection sleeps in `recv()` or `select()` until the network has something. A program with both can sleep in only one place, and whichever it picks, the other half is dead: the window does not redraw while `recv()` waits, or the data lies unread while `Wait()` does.

AmigaOS 4 has two ways to join the two. `WaitSelect()` is `select()` with one more argument, a mask of Exec signals, so that the network call also wakes up for the window. *Socket events* go the other way: the stack sends an Exec signal when something happens on a socket, and the program keeps its `Wait()`.

This guide shows both with code, and then the third thing a program with a window needs: a client whose `connect()` and name lookup do not freeze the window for **as long as the network takes**.

The basics of sockets, the library base that belongs to one process, and the table of what `WaitSelect()` returns are in [bsdsocket.library](bsdsocket.md). Where the signal mask of a window comes from is explained in [ReAction Basics](../08_gui/reaction_basics.md#step-4-the-event-loop).

## Which Way to Wait

The question that decides is: **who calls `Wait()`?**

```mermaid
flowchart TD
    A{"Does the program wait for<br/>anything besides one socket?"} -->|"no"| B["blocking calls;<br/>Ctrl-C ends them"]
    A -->|"yes"| C{"Is the Wait() call<br/>in your own code?"}
    C -->|"yes"| D["replace Wait() by WaitSelect():<br/>window signals go into its mask"]
    C -->|"no: a framework or<br/>a library waits for you"| E{"Can it wait for<br/>one more signal?"}
    E -->|"yes"| F["socket events:<br/>one signal for all sockets"]
    E -->|"no"| G["a network process of your own<br/>that sends messages"]
```

A ReAction program owns its loop, as [ReAction Basics](../08_gui/reaction_basics.md#step-4-the-event-loop) shows, so it takes the left branch: `WaitSelect()` in place of `Wait()`. Socket events are for a loop that you cannot or do not want to rebuild: the `Wait()` sits in code of somebody else, or it already serves many sources and one more signal bit is the smallest change.

| | `WaitSelect()` | Socket events |
|---|---|---|
| The loop sleeps in | `WaitSelect()` | `Wait()`, unchanged |
| Reports | states: "this socket can be read now" | changes: "data has arrived", once |
| Per round | build the descriptor sets again | nothing |
| Sockets must be non-blocking | advisable | required |
| Stack | about 4000 bytes for the call | not documented |

## Prerequisites

- [bsdsocket.library](bsdsocket.md): `socket()`, `connect()`, `Errno()`, one base per process
- [ReAction Basics](../08_gui/reaction_basics.md): the window object, `WINDOW_SigMask`, `WM_HANDLEINPUT`
- [Processes](../05_dos/processes.md) for the last step: `CreateNewProcTags()` and the death signal

## Step 1: A Window Plus Sockets With WaitSelect()

The loop of a ReAction program has three lines that matter: ask the window object for its signal mask, `Wait()`, call `WM_HANDLEINPUT` until it has no more events. With sockets, the middle line changes:

```c fragment
/* Fragment: the core of the loop; the complete program is below. */
IIntuition->GetAttr(WINDOW_SigMask, win_obj, &winmask);   /* in every round */
sigs = winmask;                                           /* in: signals to wait for */
n = ISocket->WaitSelect(top + 1, &rd, NULL, NULL, NULL, &sigs);
if (n < 0)
    break;                        /* Ctrl-C or an error */
if (sigs & winmask)               /* out: signals that arrived */
    done = handle_window();       /* WM_HANDLEINPUT until WMHI_LASTMSG */
if (n > 0) {
    /* test the sets with FD_ISSET(), then accept() or recv() */
}
```

Four rules follow from how `WaitSelect()` reports:

1. **The mask goes in and comes out through the same variable.** Fill `sigs` before each call. Afterward it holds the signals that arrived, and they are already cleared in the task, so nobody else will tell you about them.
2. **Handle the window whenever its signal is in `sigs`**, also when sockets are ready in the same round. One call can report both.
3. **Test the descriptor sets only if the result is above 0.** After 0 they are empty; after −1 they still hold what you put in, and every socket looks ready.
4. **Ctrl-C is not in your mask.** It is the break signal of the library, and it ends the call with −1 and `EINTR`. Put it into the mask only if you want it reported like a window signal.

The sockets in such a loop should be non-blocking (`IoctlSocket(fd, FIONBIO, &on)`). `WaitSelect()` promises that a `recv()` will not wait, but only for the first call; a second `recv()` on the same socket in the same round can.

```mermaid
sequenceDiagram
    participant I as Intuition
    participant P as Program
    participant L as bsdsocket.library
    participant R as Peer
    loop every round
        P->>P: GetAttr(WINDOW_SigMask), build the read set
        P->>L: WaitSelect(sets, sigs = window mask)
        Note over P,L: the process sleeps on sockets and signals
        alt the user clicks
            I-->>P: Signal()
            L->>P: returns 0, sigs = window mask
            P->>I: WM_HANDLEINPUT until WMHI_LASTMSG
        else data arrives
            R->>L: bytes
            L->>P: returns 1, read set = this socket
            P->>L: recv()
        else both at once
            L->>P: returns 1, sigs = window mask
            P->>I: WM_HANDLEINPUT first
            P->>L: then recv()
        end
    end
```

## Step 2: Socket Events

With events the program keeps `Wait()` and gets one more signal. Three calls set this up, and one reads the events:

| Call | Prototype in `interfaces/bsdsocket.h` | What it does here |
|---|---|---|
| `SocketBaseTags()` | `LONG SocketBaseTags(...)`, a tag list | `SBTM_SETVAL(SBTC_SIGEVENTMASK)` with a signal **mask**, not a bit number: this signal announces events for all sockets of this base |
| `IoctlSocket()` | `LONG IoctlSocket(LONG sock, ULONG req, APTR argp)` | `FIONBIO` with a pointer to a `long` 1 makes the socket non-blocking |
| `setsockopt()` | `LONG setsockopt(LONG sock, LONG level, LONG optname, APTR optval, socklen_t optlen)` | level `SOL_SOCKET`, option `SO_EVENTMASK`: which events this socket reports |
| `GetSocketEvents()` | `LONG GetSocketEvents(ULONG *event_ptr)` | returns the descriptor of one socket with events and stores their bits, or returns −1 when no event is left |

The events are bits from `libraries/bsdsocket.h`:

```c sdk=libraries/bsdsocket.h
#define FD_ACCEPT	0x01	/* there is a connection to accept() */
#define FD_CONNECT	0x02	/* connect() completed */
#define FD_OOB		0x04	/* socket has out-of-band data */
#define FD_READ		0x08	/* socket is readable */
#define FD_WRITE	0x10	/* socket is writeable */
#define FD_ERROR	0x20	/* asynchronous error on socket */
#define FD_CLOSE	0x40	/* connection closed (graceful or not) */
```

The four functions as code. The autodoc names the option `SO_EVENTMASK` but not the type of its value; the listing passes a 32-bit mask, the type in which `GetSocketEvents()` returns the bits.[^evcode]

```c
#include <proto/exec.h>
#include <proto/bsdsocket.h>
#include <sys/ioctl.h>

/* Once per process: the signal that announces events.  Returns the bit, or -1. */
int8 events_begin(void)
{
    int8 bit = IExec->AllocSignal(-1);

    if (bit != -1 &&
        ISocket->SocketBaseTags(SBTM_SETVAL(SBTC_SIGEVENTMASK), 1UL << bit, TAG_END) != 0) {
        IExec->FreeSignal(bit);
        bit = -1;
    }
    return bit;
}

void events_end(int8 bit)
{
    ISocket->SocketBaseTags(SBTM_SETVAL(SBTC_SIGEVENTMASK), 0, TAG_END);
    IExec->FreeSignal(bit);
}

/* Once per socket, also for each socket that accept() returns. */
BOOL events_watch(int32 fd)
{
    uint32 wanted = FD_READ | FD_CLOSE | FD_ERROR;   /* a mask of FD_ bits */
    int32 on = 1;

    return ISocket->IoctlSocket(fd, FIONBIO, &on) == 0 &&        /* never block in recv() */
           ISocket->setsockopt(fd, SOL_SOCKET, SO_EVENTMASK, &wanted, sizeof wanted) == 0;
}

/* Call when the signal has arrived.  use() gets every piece of data;
   the result is FALSE when the connection fd has ended. */
BOOL events_drain(int32 fd, void (*use)(const char *data, int32 size))
{
    char buf[1024];
    uint32 events;
    int32 s, n;
    BOOL open = TRUE;

    while ((s = ISocket->GetSocketEvents(&events)) != -1) {      /* -1: queue is empty */
        if (s != fd)
            continue;                    /* a program with more sockets looks s up here */
        if (events & FD_READ) {
            while ((n = ISocket->recv(fd, buf, sizeof buf, 0)) > 0)
                use(buf, n);             /* until EWOULDBLOCK: no second FD_READ comes */
            if (n == 0 || ISocket->Errno() != EWOULDBLOCK)
                open = FALSE;            /* closed by the peer, or an error */
        }
        if (events & (FD_CLOSE | FD_ERROR))
            open = FALSE;
    }
    return open;
}
```

In the loop, the event signal is one more bit in the mask of `Wait()`:

```c fragment
/* Fragment: bit comes from events_begin(), fd was passed to events_watch(). */
IIntuition->GetAttr(WINDOW_SigMask, win_obj, &winmask);
got = IExec->Wait(winmask | 1UL << bit | SIGBREAKF_CTRL_C);
if (got & winmask)
    done = handle_window();
if (got & 1UL << bit)
    if (!events_drain(fd, use))
        done = TRUE;              /* the peer has closed */
if (got & SIGBREAKF_CTRL_C)
    done = TRUE;                  /* Wait() reports Ctrl-C like any other signal */
```

### Events Report Changes, Not States

Events follow a stricter protocol than `WaitSelect()`. Look at the third row, observed over the loopback interface:[^events]

| Action | Events |
|---|---|
| Non-blocking `connect()`, returns −1 with `EINPROGRESS` | listener `FD_ACCEPT`; client 0x1A = `FD_CONNECT`, `FD_READ`, `FD_WRITE` |
| Peer sends 5 bytes | `FD_READ` |
| Read 2 of the 5 bytes | **nothing**, though 3 bytes are left |
| Peer closes | 0x48 = `FD_CLOSE`, `FD_READ` |

Nobody reminds you of the 3 bytes. So read until `EWOULDBLOCK`, as `events_drain()` does. Since `FD_READ` can also arrive without data, the socket must be non-blocking. And an accepted socket does not inherit the event mask of the listener; call `events_watch()` for it again.

```mermaid
sequenceDiagram
    participant R as Peer
    participant S as Stack
    participant P as Program
    P->>S: SocketBaseTags(SBTC_SIGEVENTMASK), setsockopt(SO_EVENTMASK)
    R->>S: 5 bytes
    S-->>P: Signal()
    P->>S: GetSocketEvents()
    S-->>P: this socket, FD_READ
    P->>S: GetSocketEvents()
    S-->>P: -1, no more events
    loop until recv() fails with EWOULDBLOCK
        P->>S: recv()
        S-->>P: data
    end
    Note over P,S: a program that stops after 2 bytes gets no second FD_READ for the other 3
    R->>S: closes
    S-->>P: Signal(), then FD_CLOSE and FD_READ
```

The signal works only for the process that set it, also when the base is shared with `SBTC_CAN_SHARE_LIBRARY_BASES`.

## Step 3: A Client That Does Not Block

The first client of [bsdsocket.library](bsdsocket.md#basic-use) calls `gethostbyname()` and `connect()` and sleeps in each. In a program with a window, both freeze the window: a name server that does not answer, or a host that drops packets, takes many seconds. The two calls need different cures.

### connect()

A non-blocking `connect()` returns −1 at once with `EINPROGRESS`. The connection is complete, or has failed, when the socket becomes **writable**; `getsockopt()` with `SO_ERROR` then tells which, and clears the error.[^connect]

```mermaid
stateDiagram-v2
    state "Socket, non-blocking" as S
    state "Connecting: in the write set" as C
    state "Connected" as OK
    state "Failed: CloseSocket()" as F
    [*] --> S: socket(), IoctlSocket(FIONBIO)
    S --> OK: connect() returns 0
    S --> C: connect() returns -1, EINPROGRESS
    S --> F: any other error
    C --> OK: writable, SO_ERROR is 0
    C --> F: writable, SO_ERROR is not 0
    C --> F: your time limit has passed
```

```c
#include <proto/bsdsocket.h>
#include <sys/ioctl.h>

/* Step 1: start the connection.  Returns the socket, or -1.  *pending tells
   whether the caller has to wait for it. */
int32 connect_start(struct sockaddr_in *to, BOOL *pending)
{
    int32 on = 1, fd = ISocket->socket(AF_INET, SOCK_STREAM, 0);

    *pending = FALSE;
    if (fd < 0)
        return -1;
    if (ISocket->IoctlSocket(fd, FIONBIO, &on) == 0) {
        if (ISocket->connect(fd, (struct sockaddr *)to, sizeof *to) == 0)
            return fd;                   /* done at once */
        if (ISocket->Errno() == EINPROGRESS) {
            *pending = TRUE;             /* put fd into the write set of the loop */
            return fd;
        }
    }
    ISocket->CloseSocket(fd);
    return -1;
}

/* Step 2: the loop found fd in the write set.  Returns 0 if the connection
   stands, else the error number, for example ECONNREFUSED. */
int32 connect_finish(int32 fd)
{
    int32 error = 0;
    socklen_t len = sizeof error;

    if (ISocket->getsockopt(fd, SOL_SOCKET, SO_ERROR, &error, &len) < 0)
        error = ISocket->Errno();
    return error;
}

/* Both steps for a program without a loop of its own: wait at most
   `seconds`, or until a signal of *sigs arrives.  Returns the socket or -1. */
int32 connect_timeout(struct sockaddr_in *to, int32 seconds, uint32 *sigs)
{
    BOOL pending;
    int32 fd = connect_start(to, &pending);

    if (fd >= 0 && pending) {
        struct timeval tv;
        fd_set wr;

        tv.tv_sec = seconds;
        tv.tv_usec = 0;
        FD_ZERO(&wr);
        FD_SET(fd, &wr);
        if (ISocket->WaitSelect(fd + 1, NULL, &wr, NULL, &tv, sigs) != 1 ||
            connect_finish(fd) != 0) {   /* 0: timeout or signal; -1: Ctrl-C */
            ISocket->CloseSocket(fd);
            fd = -1;
        }
    }
    return fd;
}
```

In the loop of step 1, call `connect_start()` when the user asks for the connection, put the socket into the **write** set while it is pending, and call `connect_finish()` when `FD_ISSET()` finds it there. With socket events, ask for `FD_CONNECT` and call `connect_finish()` when it arrives.

**A time limit.** The stack ends an attempt by itself after its own timeout, which is not documented for Roadshow and was not measured here. For a shorter limit, pass a `struct timeval` to `WaitSelect()` and close the socket when the time has passed; treat the interval as approximate, see the [measurement](bsdsocket.md#waiting-waitselect-and-events). For reads on a blocking socket the autodoc documents the option `SO_RCVTIMEO` with a `struct timeval`; it was not tried here.

### The Name Lookup

`gethostbyname()` has no non-blocking form, and `getaddrinfo()` exists only from bsdsocket.library 4.370 on and blocks as well ([Functions Without Code](bsdsocket.md#functions-without-code)). Whether a pending Ctrl-C ends a lookup that waits for a name server was not tested here.

The cure is a second process. It needs its own library base, like every process that uses the stack, and it may block as long as it likes. This one resolves a name and ends; dos.library signals the parent at that moment:

```c
#include <proto/exec.h>
#include <proto/dos.h>
#include <string.h>
#define __NOLIBBASE__                    /* no global SocketBase and ISocket here: */
#define __NOGLOBALIFACE__                /* each process has its own pointer */
#include <proto/bsdsocket.h>

static char lookup_name[128];            /* written before the child starts */
static struct in_addr lookup_addr;       /* written by the child */
static volatile BOOL lookup_ok;

/* The child: its own library base, one blocking call, the result in a variable. */
static int32 resolver(void)
{
    struct Library *base = IExec->OpenLibrary("bsdsocket.library", 4);
    struct SocketIFace *ISock = NULL;

    if (base != NULL)
        ISock = (struct SocketIFace *)IExec->GetInterface(base, "main", 1, NULL);
    if (ISock != NULL) {
        struct hostent *host = ISock->gethostbyname(lookup_name);

        if (host != NULL) {              /* the result is static storage of this base */
            memcpy(&lookup_addr, host->h_addr, sizeof lookup_addr);
            lookup_ok = TRUE;
        }
        IExec->DropInterface((struct Interface *)ISock);
    }
    IExec->CloseLibrary(base);           /* NULL is allowed */
    return 0;
}

/* Starts one lookup.  The signal `bit` arrives when the child has ended;
   then lookup_result() is valid.  One lookup at a time. */
BOOL lookup_start(CONST_STRPTR name, int8 bit)
{
    strncpy(lookup_name, name, sizeof lookup_name - 1);
    lookup_ok = FALSE;
    return IDOS->CreateNewProcTags(NP_Entry, resolver, NP_Name, "resolver",
        NP_Child, TRUE, NP_StackSize, 32768,
        NP_NotifyOnDeathSigTask, NULL,   /* NULL: signal the process that creates */
        NP_NotifyOnDeathSignalBit, bit, TAG_END) != NULL;
}

BOOL lookup_result(struct in_addr *addr)
{
    *addr = lookup_addr;
    return lookup_ok;
}
```

The parent allocates a signal bit, adds it to the mask of `WaitSelect()` or `Wait()` and calls `lookup_result()` when it arrives. `NP_NotifyOnDeathSigTask` and `NP_NotifyOnDeathSignalBit` need dos.library V51.55 or later. Two limits of this short form: it serves one lookup at a time, because the name and the result are static variables. And the program must not end before the signal has arrived, because the child runs code of the program; `NP_Child` alone does not make the system wait, see [Processes](../05_dos/processes.md#what-np_child-does-and-does-not-do).

The two `#define` lines before the header are there because the file has more than one process. `<proto/bsdsocket.h>` normally declares a global `ISocket`, which `-lauto` opens for the main process. With `__NOLIBBASE__` and `__NOGLOBALIFACE__` the header declares neither the base nor the interface, so a call through the wrong pointer does not compile ([SDK Layout](../12_toolchain/sdk_layout.md#headers)).

## Complete Example: A Window That Listens

A window with a status line and a Quit button, and a TCP server on port 7007 in the same loop. Each connection may send anything; the window shows the total number of bytes. The program uses `-lauto` for `ISocket`, since it has only one process. It compiles and links; it was not run here.[^netwin]

```c
/* A ReAction window and TCP connections in one loop.  Anything sent to
   port 7007 is counted and shown.  Build: ppc-amigaos-gcc netwin.c -lauto */
#include <proto/exec.h>
#include <proto/intuition.h>
#include <proto/bsdsocket.h>
#include <classes/window.h>
#include <gadgets/button.h>
#include <gadgets/layout.h>
#include <sys/ioctl.h>
#include <signal.h>
#include <stdio.h>
#include <string.h>

#define PORT      7007
#define MAX_PEERS 8
enum { GID_QUIT = 1 };

static struct ClassLibrary *win_lib, *layout_lib, *button_lib;
static Class *win_class, *layout_class, *button_class;
static Object *win_obj, *status;
static struct Window *win;
static int32 peers[MAX_PEERS];
static char text[64] = "nothing received yet";

/* Empties the window's port.  Returns TRUE when the user wants to quit. */
static BOOL handle_window(void)
{
    uint32 result;
    int16 code;
    BOOL quit = FALSE;

    while ((result = IIntuition->IDoMethod(win_obj, WM_HANDLEINPUT, &code)) != WMHI_LASTMSG) {
        switch (result & WMHI_CLASSMASK) {
        case WMHI_CLOSEWINDOW:
            quit = TRUE;
            break;
        case WMHI_GADGETUP:
            if ((result & WMHI_GADGETMASK) == GID_QUIT)
                quit = TRUE;
            break;
        }
    }
    return quit;
}

static void accept_peer(int32 listener)
{
    int32 on = 1, i, fd = ISocket->accept(listener, NULL, NULL);

    if (fd < 0)
        return;
    for (i = 0; i < MAX_PEERS && peers[i] >= 0; i++)
        ;
    if (i == MAX_PEERS || ISocket->IoctlSocket(fd, FIONBIO, &on) < 0)
        ISocket->CloseSocket(fd);        /* no room, or it would block the window */
    else
        peers[i] = fd;
}

static void event_loop(int32 listener)
{
    uint32 total = 0;
    BOOL done = FALSE;

    while (!done) {
        char buf[512];
        fd_set rd;
        uint32 winmask = 0, sigs;
        int32 i, n, top = listener;

        FD_ZERO(&rd);                    /* sets and mask are rebuilt in every round */
        FD_SET(listener, &rd);
        for (i = 0; i < MAX_PEERS; i++) {
            if (peers[i] < 0)
                continue;
            FD_SET(peers[i], &rd);
            if (peers[i] > top)
                top = peers[i];
        }
        IIntuition->GetAttr(WINDOW_SigMask, win_obj, &winmask);
        sigs = winmask;

        n = ISocket->WaitSelect(top + 1, &rd, NULL, NULL, NULL, &sigs);
        if (n < 0)
            break;                       /* Ctrl-C or an error: rd and sigs are not valid */

        if (sigs & winmask)              /* the window first, and until it is empty */
            done = handle_window();
        if (n == 0)
            continue;                    /* only a signal: the sets are empty */

        if (FD_ISSET(listener, &rd))
            accept_peer(listener);
        for (i = 0; i < MAX_PEERS; i++) {
            if (peers[i] < 0 || !FD_ISSET(peers[i], &rd))
                continue;
            n = ISocket->recv(peers[i], buf, sizeof buf, 0);
            if (n > 0) {
                total += n;
                snprintf(text, sizeof text, "%lu bytes received", (unsigned long)total);
                IIntuition->SetGadgetAttrs((struct Gadget *)status, win, NULL,
                                           GA_Text, text, TAG_DONE);
            } else if (n == 0 || ISocket->Errno() != EWOULDBLOCK) {
                ISocket->CloseSocket(peers[i]);      /* closed by the peer, or broken */
                peers[i] = -1;
            }
        }
    }
}

static BOOL open_classes(void)
{
    win_lib    = IIntuition->OpenClass("window.class", 53, &win_class);
    layout_lib = IIntuition->OpenClass("gadgets/layout.gadget", 53, &layout_class);
    button_lib = IIntuition->OpenClass("gadgets/button.gadget", 53, &button_class);
    return win_lib != NULL && layout_lib != NULL && button_lib != NULL;
}

static BOOL build(void)
{
    Object *quit = IIntuition->NewObject(button_class, NULL,
        GA_ID, GID_QUIT, GA_RelVerify, TRUE, GA_Text, "_Quit", TAG_DONE);
    Object *root;

    status = IIntuition->NewObject(button_class, NULL,
        GA_ReadOnly, TRUE, GA_Text, text, TAG_DONE);
    root = IIntuition->NewObject(layout_class, NULL,
        LAYOUT_Orientation, LAYOUT_ORIENT_VERT,
        LAYOUT_AddChild, status,         /* a NULL child makes the layout fail */
        LAYOUT_AddChild, quit, TAG_DONE);
    if (root == NULL) {                  /* then the children are not disposed */
        IIntuition->DisposeObject(status);
        IIntuition->DisposeObject(quit);
        return FALSE;
    }
    win_obj = IIntuition->NewObject(win_class, NULL,
        WA_Title, "Listening on port 7007", WA_DragBar, TRUE, WA_CloseGadget, TRUE,
        WA_DepthGadget, TRUE, WA_Activate, TRUE, WA_InnerWidth, 260,
        WINDOW_Position, WPOS_CENTERSCREEN, WINDOW_Layout, root, TAG_DONE);
    if (win_obj == NULL)
        IIntuition->DisposeObject(root);
    return win_obj != NULL;
}

int main(void)
{
    struct sockaddr_in a;
    int32 listener, i, rc = 20;

    signal(SIGINT, SIG_IGN);             /* Ctrl-C ends WaitSelect(), not the program */
    for (i = 0; i < MAX_PEERS; i++)
        peers[i] = -1;
    memset(&a, 0, sizeof a);
    a.sin_len = sizeof a;
    a.sin_family = AF_INET;
    a.sin_port = htons(PORT);
    a.sin_addr.s_addr = htonl(INADDR_ANY);

    listener = ISocket->socket(AF_INET, SOCK_STREAM, 0);
    if (listener >= 0 && ISocket->bind(listener, (struct sockaddr *)&a, sizeof a) == 0 &&
        ISocket->listen(listener, 5) == 0) {
        if (open_classes() && build()) {
            win = (struct Window *)IIntuition->IDoMethod(win_obj, WM_OPEN);
            if (win != NULL) {
                event_loop(listener);
                rc = 0;
            }
            IIntuition->DisposeObject(win_obj);      /* closes the window, frees the gadgets */
        }
        IIntuition->CloseClass(button_lib);          /* NULL is allowed */
        IIntuition->CloseClass(layout_lib);
        IIntuition->CloseClass(win_lib);
    } else
        printf("port %d is not available\n", PORT);
    for (i = 0; i < MAX_PEERS; i++)
        if (peers[i] >= 0)
            ISocket->CloseSocket(peers[i]);
    if (listener >= 0)
        ISocket->CloseSocket(listener);
    return rc;
}
```

To try it, start the program and send to the port from another shell, for example with the `TCP:` device: `Echo "hello" >TCP:localhost/7007`. The window should stay movable while connections are open, and Quit, the close gadget and Ctrl-C should all end the program.

The window has no iconify gadget. A program that adds one must also handle `WMHI_ICONIFY` and `WMHI_UNICONIFY`, and then the rule "ask for `WINDOW_SigMask` in every round" becomes vital: the mask changes when the window closes.

## Best Practices

1. Decide by who calls `Wait()`: your own loop takes `WaitSelect()`, a foreign loop takes socket events.
2. Read `WINDOW_SigMask`, build the sets and fill the signal mask again before every `WaitSelect()`.
3. After `WaitSelect()`, handle the window first and empty its port; then the sockets.
4. Make every socket of an event loop non-blocking.
5. With socket events, read until `EWOULDBLOCK` and set `SO_EVENTMASK` again for each accepted socket.
6. Finish a non-blocking `connect()` with `SO_ERROR`, not with a second `connect()`.
7. Keep `gethostbyname()` out of the process that owns the window.

## Pitfalls

### 1. The Frozen Window: A Blocking Call in the Loop

```c fragment
if (FD_ISSET(fd, &rd))
    while ((n = ISocket->recv(fd, buf, sizeof buf, 0)) > 0)   /* wrong on a blocking socket */
        use(buf, n);
```

```c fragment
if (FD_ISSET(fd, &rd)) {
    n = ISocket->recv(fd, buf, sizeof buf, 0);                /* right: one call per round, */
    if (n > 0)                                                /* or a non-blocking socket */
        use(buf, n);
}
```

The first `recv()` returns what is there. The second finds nothing and sleeps, and the window with it, until the peer sends again.

### 2. The Lost Click: Sockets Before the Window

```c fragment
n = ISocket->WaitSelect(top + 1, &rd, NULL, NULL, NULL, &sigs);
if (n > 0) {
    serve_sockets(&rd);
    continue;                     /* wrong: sigs is thrown away */
}
```

`WaitSelect()` has already cleared the window's signal in the task. If the loop goes round without `WM_HANDLEINPUT`, the messages stay in the port, and no new signal announces them until the user does something else.

### 3. The Stale Mask: Reading `WINDOW_SigMask` Once

A mask read before the loop is wrong as soon as the window is iconified: its port is gone, and the signal may belong to something else. Ask in every round ([ReAction Basics](../08_gui/reaction_basics.md#step-4-the-event-loop)).

### 4. The Bit as a Mask

```c fragment
ISocket->SocketBaseTags(SBTM_SETVAL(SBTC_SIGEVENTMASK), bit, TAG_END);        /* wrong */
ISocket->SocketBaseTags(SBTM_SETVAL(SBTC_SIGEVENTMASK), 1UL << bit, TAG_END); /* right */
```

`AllocSignal()` returns a bit number, the tag wants a mask. With the number, the stack signals whatever bits that number happens to contain.

## Compared With Other Systems

| | AmigaOS 4 | Linux | Windows |
|---|---|---|---|
| GUI events and sockets in one wait | `WaitSelect()` with the window's signal mask | the toolkit's main loop watches the descriptor, for example `g_io_add_watch()` of GLib | `MsgWaitForMultipleObjects()` with an event of `WSAEventSelect()` |
| The network wakes a waiting GUI loop | socket events: an Exec signal | not needed: descriptors are the common currency | `WSAAsyncSelect()`: a window message |
| Report style | events report changes; `WaitSelect()` reports states | `epoll` offers both | `WSAEventSelect()` reports changes |
| Name lookup without blocking | a process of your own | `getaddrinfo_a()`, or a thread | `GetAddrInfoExW()` with an overlapped structure, or a thread |

The names `FD_READ`, `FD_ACCEPT` and `FD_CLOSE` are those of Winsock, and so is the idea of a mask per socket; the delivery differs, a signal and a queue here against a window message there.[^compare]

## References

- SDK 54.25, `netinclude` tree: `interfaces/bsdsocket.h`, `libraries/bsdsocket.h`, `sys/socket.h`, `sys/ioctl.h`
- SDK 54.25 autodoc `bsdsocket.doc`: `WaitSelect`, `GetSocketEvents`, `SocketBaseTagList`, `connect`, `getsockopt`, `IoctlSocket`
- SDK 54.25 autodoc `dos.doc/CreateNewProc`: `NP_NotifyOnDeathSigTask`, `NP_NotifyOnDeathSignalBit`
- [curl pull request 9265: threaded resolver on AmigaOS 4.x](https://github.com/curl/curl/pull/9265), a resolver in a second process in a real program

## See Also

- [bsdsocket.library](bsdsocket.md) — the basics, what `WaitSelect()` returns, handing a socket to another process
- [ReAction Basics](../08_gui/reaction_basics.md) — the window side of the loop
- [Messages and Signals](../03_exec/messages_and_signals.md) — signal bits and masks
- [Processes](../05_dos/processes.md) — starting a child and learning of its end
- [TLS With AmiSSL](tls_with_amissl.md) — encryption on top of a connected socket

[^evcode]: Prototypes from `interfaces/bsdsocket.h`; protocol from `bsdsocket.doc/GetSocketEvents` and `bsdsocket.doc/SocketBaseTagList`. The listing compiles; it was not run. The tests behind the table below used the same calls, but their source was not kept.
[^events]: Tried with 4.307 on the emulated X5000; the protocol is in `bsdsocket.doc/GetSocketEvents`. The limit of the signal to one process: `bsdsocket.doc/SocketBaseTagList`, `SBTC_CAN_SHARE_LIBRARY_BASES`.
[^connect]: `bsdsocket.doc/connect`, error `EINPROGRESS`: "It is possible to WaitSelect() for completion by selecting the socket for writing"; `SO_ERROR` and `SO_RCVTIMEO` in `bsdsocket.doc/getsockopt`. That a non-blocking `connect()` returns `EINPROGRESS` was seen with 4.307 on the emulated X5000; the listing itself compiles and was not run.
[^netwin]: The loop follows the table of results in [bsdsocket.library](bsdsocket.md#waiting-waitselect-and-events), which was measured with 4.307 on the emulated X5000, and the loop of [ReAction Basics](../08_gui/reaction_basics.md#step-6-the-complete-program), which was run there. `TCP:` from `tcp-handler.doc` of Roadshow.
[^compare]: Linux: [`g_io_add_watch()`](https://docs.gtk.org/glib/func.io_add_watch.html), [epoll(7)](https://man7.org/linux/man-pages/man7/epoll.7.html), [getaddrinfo_a(3)](https://man7.org/linux/man-pages/man3/getaddrinfo_a.3.html). Windows: [`MsgWaitForMultipleObjects()`](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-msgwaitformultipleobjects), [`WSAEventSelect()`](https://learn.microsoft.com/en-us/windows/win32/api/winsock2/nf-winsock2-wsaeventselect), [`WSAAsyncSelect()`](https://learn.microsoft.com/en-us/windows/win32/api/winsock/nf-winsock-wsaasyncselect), [`GetAddrInfoExW()`](https://learn.microsoft.com/en-us/windows/win32/api/ws2tcpip/nf-ws2tcpip-getaddrinfoexw).
