[← Home](../README.md) · [Networking](README.md)

# TLS With AmiSSL — Opening the Library, Wrapping a Socket, Verifying the Server

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE with AmiSSL 5 (amisslmaster.library 5.x) and the headers of SDK 54.25; the listing is compiled and was not run

## Overview

bsdsocket.library carries bytes and encrypts nothing. For HTTPS, or any other protocol over TLS (Transport Layer Security), a program puts **AmiSSL** between itself and the socket. AmiSSL is OpenSSL packaged as AmigaOS shared libraries: the functions are the ones you know from OpenSSL, `SSL_new()`, `SSL_connect()`, `SSL_read()`, and what is specific to the Amiga is how you get at them.

That part is short but not obvious. A program does not open the library with the OpenSSL code directly. It opens a small *master* library and asks it for the AmiSSL version that fits the headers it was compiled with; several versions can be installed side by side, because OpenSSL changes its interface between releases. And AmiSSL has to be told which socket interface and which `errno` belong to the calling process, since on AmigaOS 4 both are per process.

AmiSSL is not a part of every system. A current version, 5.25, is installed by FE Update 3; the systems before it carry version 3.7 from 2006, which cannot open a current HTTPS site. On those, the user installs AmiSSL from its own distribution ([Drivers and Network History](../16_updates/drivers_network_history.md#amissl)).[^versions]

You should know how to connect a socket ([bsdsocket.library](bsdsocket.md#basic-use)) and how to open a library by hand ([Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)).

## Prerequisites

- AmiSSL 5 on the target system: `LIBS:amisslmaster.library` version 5 or later, and an AmiSSL that is **at least as new as the headers the program was built with**. For the headers of SDK 54.25 that is AmiSSL 5.25, see step 1
- SDK 54.25, which contains the AmiSSL headers (`proto/amisslmaster.h`, `proto/amissl.h`, `amissl/amissl.h`) and the OpenSSL headers under `openssl/`; no additional include path is needed
- A connected, blocking TCP socket of the calling process

## Steps

```mermaid
sequenceDiagram
    participant P as Program
    participant M as amisslmaster.library
    participant A as AmiSSL library
    participant S as bsdsocket.library
    participant R as Server
    P->>S: socket(), connect()
    P->>M: OpenLibrary(), GetInterface()
    P->>M: OpenAmiSSLTags(version, ISocket, errno)
    M->>A: opens the fitting version, initializes it for this process
    M-->>P: 0, IAmiSSL is set
    P->>A: SSL_CTX_new(), SSL_new(), SSL_set_fd(fd)
    P->>A: SSL_connect()
    A->>S: send(), recv() through the program's ISocket
    S->>R: handshake
    P->>A: SSL_write(), SSL_read()
    A->>S: encrypted bytes
    P->>A: SSL_shutdown(), SSL_free(), SSL_CTX_free()
    P->>M: CloseAmiSSL()
    P->>S: CloseSocket()
```

### Step 1: Open AmiSSL Through Its Master Library

Open `amisslmaster.library` and call `OpenAmiSSLTags()` (amisslmaster V5). The first argument is the oldest AmiSSL version the program accepts; `AMISSL_CURRENT_VERSION` means the one of the headers in use. That choice has a price: the headers of SDK 54.25 stand at AmiSSL 5.25, so a program built with them asks for 5.25 or later, and newer AmiSSL headers raise the demand further. On a system with an older AmiSSL 5 the call fails, although the master library opened. Tell the user which version is needed. That the call fails then is our conclusion from the autodoc, which calls the argument the minimum version; it was not tried. The tags that matter on AmigaOS 4:[^open]

| Tag | Value | Purpose |
|---|---|---|
| `AmiSSL_GetIAmiSSL` | `struct AmiSSLIFace **` | receives the interface. Do not drop it yourself: `CloseAmiSSL()` does |
| `AmiSSL_ISocket` | `struct SocketIFace *` | the socket interface of **this process**, through which AmiSSL sends and receives |
| `AmiSSL_ErrNoPtr` | `int *` | your `errno`. AmiSSL links it to the socket library with `SBTC_ERRNOLONGPTR`, and this replaces a pointer you set there yourself |
| `AmiSSL_UsesOpenSSLStructs` | `BOOL` | FALSE if the program never touches the inside of an OpenSSL structure; then a later AmiSSL can serve it without a recompile. The default is TRUE |

The call returns 0 on success. Each opener gets its own master base. A second process of the same program does not open AmiSSL again; by the autodoc it calls `InitAmiSSL()` with its own socket interface and `errno`, and `CleanupAmiSSL()` before it ends.

### Step 2: Create a Context That Verifies

From here on the code is OpenSSL, called through `IAmiSSL->`. A context holds the settings for many connections. Two calls make it check the server: `SSL_CTX_set_default_verify_paths()` selects the certificate authorities that AmiSSL brings along, and `SSL_CTX_set_verify()` with `SSL_VERIFY_PEER` makes the handshake fail if the certificate is not signed by one of them. Without the second call a connection is encrypted but may lead to anybody.

### Step 3: Wrap the Socket

`SSL_new()` creates the object for one connection, and `SSL_set_fd()` gives it the descriptor. This is a descriptor of the `ISocket` named in step 1, not a number of the C library ([newlib sockets](bsdsocket.md#newlib-sockets) have their own). `SSL_set1_host()` names the host that the certificate must be issued for, and the control call `SSL_CTRL_SET_TLSEXT_HOSTNAME` sends that name to the server, which many servers need to pick the right certificate. `SSL_connect()` then runs the handshake.[^verify]

### Step 4: Read, Write, Close in Reverse

`SSL_write()` and `SSL_read()` replace `send()` and `recv()`. At the end: `SSL_shutdown()`, `SSL_free()`, `SSL_CTX_free()`, `CloseAmiSSL()`, then the master interface and library. `SSL_free()` does not close the socket; that remains the program's job.

## Complete Example

The function gets a connected socket, for example from the `fetch()` of [bsdsocket.library](bsdsocket.md#basic-use) without its `send()` and `recv()`, and speaks TLS on it. It is linked with `-lauto`, which supplies `ISocket`; the AmiSSL libraries are opened by hand, because the version has to be chosen. Build: `ppc-amigaos-gcc -mcrt=newlib tls.c -lauto`, as part of a program with a `main()`.[^example]

```c
/* TLS on top of a connected socket.  Build: ppc-amigaos-gcc tls.c -lauto */
#include <proto/exec.h>
#include <proto/bsdsocket.h>
#include <proto/amisslmaster.h>
#include <proto/amissl.h>
#include <libraries/amisslmaster.h>
#include <libraries/amissl.h>
#include <amissl/amissl.h>
#include <errno.h>
#include <string.h>

/* fd: a connected, blocking TCP socket of this process.  Sends the request
   encrypted and returns the number of bytes of the answer, or -1. */
int32 fetch_tls(int32 fd, CONST_STRPTR host, CONST_STRPTR request)
{
    struct Library *AmiSSLMasterBase = IExec->OpenLibrary("amisslmaster.library", AMISSLMASTER_MIN_VERSION);
    struct AmiSSLMasterIFace *IAmiSSLMaster = NULL;
    struct AmiSSLIFace *IAmiSSL = NULL;
    int32 total = -1;

    if (AmiSSLMasterBase != NULL)
        IAmiSSLMaster = (struct AmiSSLMasterIFace *)
            IExec->GetInterface(AmiSSLMasterBase, "main", 1, NULL);
    /* Opens the amissl library that fits the headers, and initializes it for
       this process: it must know our socket interface and our errno. */
    if (IAmiSSLMaster != NULL &&
        IAmiSSLMaster->OpenAmiSSLTags(AMISSL_CURRENT_VERSION,
            AmiSSL_UsesOpenSSLStructs, FALSE,
            AmiSSL_GetIAmiSSL, &IAmiSSL,
            AmiSSL_ISocket, ISocket,
            AmiSSL_ErrNoPtr, &errno,
            TAG_DONE) == 0) {
        SSL_CTX *ctx = IAmiSSL->SSL_CTX_new(IAmiSSL->TLS_client_method());
        SSL *ssl = NULL;

        if (ctx != NULL) {
            IAmiSSL->SSL_CTX_set_default_verify_paths(ctx);      /* AmiSSL's certificates */
            IAmiSSL->SSL_CTX_set_verify(ctx, SSL_VERIFY_PEER, NULL);
            ssl = IAmiSSL->SSL_new(ctx);
        }
        if (ssl != NULL &&
            IAmiSSL->SSL_set_fd(ssl, fd) == 1 &&                 /* a descriptor of ISocket */
            IAmiSSL->SSL_set1_host(ssl, host) == 1 &&            /* name the certificate must carry */
            IAmiSSL->SSL_ctrl(ssl, SSL_CTRL_SET_TLSEXT_HOSTNAME,
                              TLSEXT_NAMETYPE_host_name, (void *)host) == 1 &&
            IAmiSSL->SSL_connect(ssl) == 1 &&                    /* handshake, with verification */
            IAmiSSL->SSL_write(ssl, request, strlen(request)) > 0) {
            char part[1024];
            int n;

            total = 0;
            while ((n = IAmiSSL->SSL_read(ssl, part, sizeof part)) > 0)
                total += n;
            IAmiSSL->SSL_shutdown(ssl);
        }
        if (ssl != NULL)
            IAmiSSL->SSL_free(ssl);                              /* does not close fd */
        if (ctx != NULL)
            IAmiSSL->SSL_CTX_free(ctx);
        IAmiSSLMaster->CloseAmiSSL();                            /* also drops IAmiSSL */
    }
    IExec->DropInterface((struct Interface *)IAmiSSLMaster);     /* NULL is allowed */
    IExec->CloseLibrary(AmiSSLMasterBase);
    return total;
}
```

## What This Page Does Not Cover

- **Non-blocking sockets.** On a non-blocking socket `SSL_connect()`, `SSL_read()` and `SSL_write()` return an error, and `SSL_get_error()` says `SSL_ERROR_WANT_READ` or `SSL_ERROR_WANT_WRITE`; the program waits for that with `WaitSelect()` and repeats the call ([Sockets in an Event Loop](sockets_in_event_loops.md)). This is OpenSSL's protocol and was not tried here with AmiSSL.
- **Servers, client certificates, the choice of ciphers.** They work as in OpenSSL; see its manual.
- **AmiSSL before version 5.** `OpenAmiSSLTags()` does not exist there; the autodoc describes the older pair `InitAmiSSLMaster()` and `OpenAmiSSL()` as deprecated.

## Best Practices

1. Open AmiSSL through `amisslmaster.library`, never the versioned library directly.
2. Pass `AmiSSL_ISocket` and `AmiSSL_ErrNoPtr` of the process that will call the `SSL_` functions.
3. Switch verification on, and name the host with `SSL_set1_host()`.
4. Tell the user to install or update AmiSSL when `OpenLibrary("amisslmaster.library", 5)` or `OpenAmiSSLTags()` fails; do not fall back to an unencrypted connection silently.
5. Release in reverse order, and close the socket yourself.

## Pitfalls

### 1. Encrypted, to Anybody: No Verification

```c fragment
ssl = IAmiSSL->SSL_new(ctx);                 /* wrong: the default verifies nothing */
```

```c fragment
IAmiSSL->SSL_CTX_set_default_verify_paths(ctx);
IAmiSSL->SSL_CTX_set_verify(ctx, SSL_VERIFY_PEER, NULL);
ssl = IAmiSSL->SSL_new(ctx);                 /* right, together with SSL_set1_host() */
```

A client context of OpenSSL does not verify the server unless told to. The handshake succeeds with any certificate, also with that of an attacker in the middle.

### 2. The Foreign Descriptor

`SSL_set_fd()` with a descriptor from newlib's `socket()`, or from the library base of another process, gives AmiSSL a number that means something else in the interface it was initialized with. Create the socket through the same `ISocket` that went into `AmiSSL_ISocket`.

### 3. The Lost `errno` Link

A program that linked its `errno` to the socket library itself and then opens AmiSSL without `AmiSSL_ErrNoPtr` loses the link: AmiSSL sets a pointer of its own in the socket library. Always pass the tag.

## Compared With Other Systems

| | AmigaOS 4 with AmiSSL | Linux with OpenSSL |
|---|---|---|
| Getting the functions | `OpenLibrary()` of the master library, `OpenAmiSSLTags()` | link with `-lssl -lcrypto` |
| Version chosen | at run time, by the master library, from the version the program names | at link time, by the shared library name |
| Per process | AmiSSL must be initialized with the socket interface and `errno` of each process | nothing |
| The `SSL_` calls | through `IAmiSSL->`, same names and arguments | direct |
| Descriptor for `SSL_set_fd()` | of the program's `ISocket` | a file descriptor |

## References

- SDK 54.25 autodocs `amisslmaster.doc` (`--background--`, `OpenAmiSSLTagList`, `CloseAmiSSL`) and `amissl.doc` (`InitAmiSSLA`, `CleanupAmiSSLA`)
- SDK 54.25 headers `libraries/amisslmaster.h`, `libraries/amissl.h`, `interfaces/amissl.h`, `openssl/ssl.h`
- [AmiSSL project](https://github.com/jens-maus/amissl): distribution, SDK and example programs
- [OpenSSL manual pages](https://docs.openssl.org/master/man3/): `SSL_CTX_new`, `SSL_set1_host`, `SSL_connect`, `SSL_get_error`

## See Also

- [bsdsocket.library](bsdsocket.md) — the socket below
- [Sockets in an Event Loop](sockets_in_event_loops.md) — waiting without blocking
- [Drivers and Network History](../16_updates/drivers_network_history.md#amissl) — which release carries which AmiSSL
- [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md) — opening a library by hand

[^open]: `amisslmaster.doc/OpenAmiSSLTagList` and `amisslmaster.doc/--background--`; the tags for the socket interface and `errno` are described in `amissl.doc/InitAmiSSLA`, which also describes the use in a second process. `AMISSL_CURRENT_VERSION` and `AMISSLMASTER_MIN_VERSION` (5) from `libraries/amisslmaster.h`.
[^example]: Compiled with GCC 11 against SDK 54.25; not run, so the behavior of the handshake on a real system is not confirmed here. The OpenSSL calls follow the OpenSSL manual; that `CloseAmiSSL()` also releases the interface is in `amisslmaster.doc/OpenAmiSSLTagList`, tag `AmiSSL_GetIAmiSSL`.
[^versions]: The master library and its reason: `amisslmaster.doc/--background--`. Versions per release: the table in [Drivers and Network History](../16_updates/drivers_network_history.md#amissl). The headers of SDK 54.25 list AmiSSL 5.25 as their newest version (`AMISSL_V360` in `libraries/amisslmaster.h`).
[^verify]: OpenSSL manual: [`SSL_CTX_set_verify`](https://docs.openssl.org/master/man3/SSL_CTX_set_verify/), [`SSL_set1_host`](https://docs.openssl.org/master/man3/SSL_set1_host/), [`SSL_set_tlsext_host_name`](https://docs.openssl.org/master/man3/SSL_CTX_set_tlsext_servername_callback/). That the descriptor belongs to the interface passed with `AmiSSL_ISocket` is our reading of `amissl.doc/InitAmiSSLA`; all of these functions exist in `interfaces/amissl.h`.
