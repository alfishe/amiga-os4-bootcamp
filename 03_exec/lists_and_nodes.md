[← Home](../README.md) · [Exec](README.md)

# Lists and Nodes — struct Node, struct List, the Safe Loop

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (exec 53.x and 54.x); `GetHead()` and `GetSucc()` need V51

## Overview

An exec *list* is a doubly linked list, and a *node* is the pair of pointers that links one element into it. You do not allocate nodes beside your data: you put a `struct Node` at the **start of your own structure**, so the address of the node is the address of the element. This is the same idea as `struct list_head` in the Linux kernel or the intrusive lists of Boost.

Almost everything in the system is such a list. The messages waiting at a port, the tasks that are ready to run, the open libraries, the waiters of a semaphore: each is a `struct List` with nodes that are the first field of a larger structure. That is why `struct Message`, `struct Task` and `struct Library` all begin with a `struct Node`, and why you meet `ln_Type`, `ln_Pri` and `ln_Name` in articles that are not about lists at all.

Two things surprise a newcomer. The list functions **do not lock anything**: a list that two tasks touch needs a lock of its own. And the end of a list is not a `NULL` pointer in the last node, so a hand-written loop that tests `node->ln_Succ` reads one element too many. `GetHead()` and `GetSucc()` hide that detail and return `NULL` at the end.

The offsets of the fields, for reading a memory dump, are in [ExecBase and Structures](execbase_and_structures.md#nodes-lists-ports-requests-locks). Locks are the subject of [Synchronization](synchronization.md).

---

## Basic Use

```c fragment
/* Excerpt: a list of your own structures; error checks left out */
struct Job
{
    struct Node node;        /* must be the first field */
    int32       number;
};

struct List list;
IExec->NewList(&list);                        /* an empty list */

IExec->AddTail(&list, &job->node);            /* append */

for (struct Node *n = IExec->GetHead(&list); n != NULL; n = IExec->GetSucc(n))
{
    struct Job *j = (struct Job *)n;          /* the node is the element */
    /* use j, but do not remove it here */
}

struct Job *first = (struct Job *)IExec->RemHead(&list);   /* NULL if empty */
```

This is an excerpt: `job` must point to memory that lives as long as it is in the list. The [complete example](#complete-example-a-sorted-list) allocates, sorts, walks and frees.

---

## The Two Structures

```c sdk=exec/nodes.h
struct Node
{
    struct Node * ln_Succ; /* Pointer to next (successor) */
    struct Node * ln_Pred; /* Pointer to previous (predecessor) */
    uint8         ln_Type;
    int8          ln_Pri;  /* Priority, for sorting */
    STRPTR        ln_Name; /* ID string, null terminated */
}; /* Note: word aligned */
```

| Field | Meaning |
|---|---|
| `ln_Succ`, `ln_Pred` | the next and the previous node. Set by the list functions; never write them yourself |
| `ln_Type` | what the element is: `NT_TASK` 1, `NT_MSGPORT` 4, `NT_MESSAGE` 5, `NT_REPLYMSG` 7, `NT_LIBRARY` 9, `NT_PROCESS` 13, `NT_SIGNALSEM` 15 and so on. For your own lists use `NT_USER` (254) and lower, or leave it 0 |
| `ln_Pri` | a priority from −128 to 127. Only `Enqueue()` reads it, to keep a list sorted |
| `ln_Name` | a name, or `NULL`. `FindName()` searches by it. The node holds only the pointer; the string must live as long as the node |

`struct MinNode` is the same without the last three fields: 8 bytes, for lists that need neither type nor name. The list header exists in the same two sizes:

```c sdk=exec/lists.h
struct List
{
    struct Node * lh_Head;
    struct Node * lh_Tail;
    struct Node * lh_TailPred;
    uint8         lh_Type;
    uint8         l_pad;
}; /* word aligned */
```

The header is the unusual part. Its first two pointers act as a node **before** the first element, its second and third as a node **behind** the last one; the two overlap in `lh_Tail`, which is always `NULL`.[^layout]

```mermaid
flowchart LR
    subgraph H["struct List"]
        HEAD["lh_Head"]
        TAIL["lh_Tail = NULL"]
        TP["lh_TailPred"]
    end
    HEAD -->|"first"| A["Node A"]
    A -->|"ln_Succ"| B["Node B"]
    B -->|"ln_Succ"| TAIL
    TP -->|"last"| B
    B -->|"ln_Pred"| A
    A -->|"ln_Pred"| HEAD
```

*The last node points to the address of `lh_Tail` inside the header, not to `NULL`. Read as a node, that address has a successor of `NULL`.*

Three consequences follow:

- **The end test.** In a hand-written loop the last real node is the one whose `ln_Succ->ln_Succ` is `NULL`. `GetSucc()` makes this test for you and returns `NULL`.
- **The empty list.** `lh_Head` points to `lh_Tail`, and `lh_TailPred` points to the header. The macro `IsListEmpty()` tests the second. A header filled with zeros is **not** an empty list; it must be initialized with `NewList()`.
- **No special cases.** Inserting and removing never has to ask whether a node is the first or the last, which is why `Remove()` needs only the node and not the list.

---

## The Functions

All are methods of `IExec`; none of them allocates memory or can fail.[^functions]

| Purpose | Call | Notes |
|---|---|---|
| Initialize a header | `NewList(list)`, `NewMinList(minlist)` | also the macros `NEWLIST()` and `NEWMINLIST()` of `exec/lists.h` |
| Add at the end, at the front | `AddTail(list, node)`, `AddHead(list, node)` | `AddTail()` plus `RemHead()` gives a queue |
| Add sorted | `Enqueue(list, node)` | by `ln_Pri`, highest first; behind nodes of equal priority |
| Add behind a given node | `Insert(list, node, pred)` | `pred` `NULL` means at the front |
| Take the first, the last | `RemHead(list)`, `RemTail(list)` | return the node, or `NULL` if the list is empty |
| Take a given node | `Remove(node)` | the node must be in a list |
| Look without removing | `GetHead(list)`, `GetTail(list)`, `GetSucc(node)`, `GetPred(node)` | V51; return `NULL` at the end and accept `NULL` |
| Find by name | `FindName(list, name)`, `FindIName(list, name)` (V50) | compare `ln_Name`; `FindIName()` ignores case. To find the next match, call it again with the found node as `list` |
| Append a whole list | `MoveList(dest, source)` | the source list is empty afterwards |
| Test for empty | `IsListEmpty(list)`, `IsMinListEmpty(minlist)` | macros |

A `struct MinList` and its nodes go through the same functions with a cast, as far as the function does not read type, priority or name: `Enqueue()` and `FindName()` need full nodes.

`AllocSysObjectTags()` can also create lists and nodes (`ASOT_LIST`, `ASOT_NODE`), already initialized and with room for your own fields through `ASONODE_Size`. It saves the call of `NewList()` and can copy the name string (`ASONODE_CopyName`). For nodes inside your own structure, as in the examples here, you do not need it.

---

## The Safe Loop

Walking a list and removing nodes in the same loop needs one more variable. `Remove()` invalidates the pointers in the node, so read the successor **before** you remove:[^remove]

```c fragment
/* Excerpt: remove and free every element */
struct Node *n, *next;

for (n = IExec->GetHead(&list); n != NULL; n = next)
{
    next = IExec->GetSucc(n);     /* first */
    IExec->Remove(n);             /* then */
    IExec->FreeVec(n);
}
```

To empty a list completely, the shorter form is `while ((n = IExec->RemHead(&list)) != NULL)`.

The loop is safe only if nobody else changes the list meanwhile. For a list that belongs to one task there is nothing to do. For a list shared by several tasks, obtain a mutex or semaphore around every access, reading included: [Synchronization](synchronization.md#basic-use). For the lists of the system itself (tasks, ports, libraries) there are functions that do the search for you, such as `FindTask()` and `FindPort()`; do not walk them by hand in a program.

---

## Complete Example: A Sorted List

The program builds a list of jobs sorted by priority, prints it, finds one by name and frees all of it. `IExec` and `IDOS` are set up by the startup code.

```c
#include <proto/exec.h>
#include <proto/dos.h>

struct Job
{
    struct Node node;      /* first field: a Job pointer is a Node pointer */
    int32       number;
};

static BOOL add_job(struct List *list, CONST_STRPTR name, int8 pri, int32 number)
{
    struct Job *job = IExec->AllocVecTags(sizeof(*job),
        AVT_Type, MEMF_PRIVATE,
        AVT_ClearWithValue, 0,
        TAG_DONE);

    if (job == NULL)
        return FALSE;

    job->node.ln_Type = NT_USER;
    job->node.ln_Pri  = pri;
    job->node.ln_Name = (STRPTR)name;    /* a string constant: lives long enough */
    job->number       = number;

    IExec->Enqueue(list, &job->node);    /* sorted by ln_Pri, highest first */
    return TRUE;
}

int main(void)
{
    struct List  list;
    struct Node *n, *next;
    int          rc = RETURN_OK;

    IExec->NewList(&list);

    if (!add_job(&list, "print", 0, 1) ||
        !add_job(&list, "save", 5, 2) ||
        !add_job(&list, "index", -3, 3) ||
        !add_job(&list, "mail", 5, 4))
    {
        IDOS->Printf("no memory\n");
        rc = RETURN_FAIL;
    }
    else
    {
        /* Read only: no node is removed in this loop */
        for (n = IExec->GetHead(&list); n != NULL; n = IExec->GetSucc(n))
        {
            struct Job *job = (struct Job *)n;

            IDOS->Printf("%-6s priority %2ld, number %ld\n",
                         n->ln_Name, (int32)n->ln_Pri, job->number);
        }

        n = IExec->FindName(&list, "index");
        if (n != NULL)
            IDOS->Printf("found \"index\": number %ld\n", ((struct Job *)n)->number);
    }

    /* Removing: fetch the successor before the node leaves the list */
    for (n = IExec->GetHead(&list); n != NULL; n = next)
    {
        next = IExec->GetSucc(n);
        IExec->Remove(n);
        IExec->FreeVec(n);
    }

    return rc;
}
```

Compiles; not run. By the rule of `Enqueue()` the expected order is save, mail, print, index: the two jobs of priority 5 stay in the order in which they were added.

---

## When to Use, and When Not

| Situation | Use |
|---|---|
| A queue or a small collection inside your program | an exec list; nothing to allocate beyond your elements |
| Elements that the system also handles: messages, I/O requests, interrupt servers | you have no choice, they are nodes already |
| Search by key among many elements | not a list: `FindName()` compares every node. The skip lists and splay trees of utility.library or the AVL trees of exec fit better, see [utility.library](../11_libraries/utility_library.md) |
| Random access by index | an array |
| One element in two lists at once | two node fields in the structure. The second one is not at offset 0, so subtract its offset to get from the node back to the element |

---

## Best Practices

1. Put the node first in your structure, so that one cast converts between node and element.
2. Initialize every header with `NewList()` before the first use.
3. Walk with `GetHead()` and `GetSucc()`, and test the result against `NULL`.
4. Read the successor before you `Remove()` a node.
5. Remove a node from its list before you free its memory.
6. Protect a list that more than one task uses with a mutex or semaphore, for reading too.
7. Keep the string behind `ln_Name` alive as long as the node.

---

## Pitfalls

### 1. The NULL Test on ln_Succ

```c fragment
/* Wrong: runs one step too far and treats the list header as an element */
for (n = list.lh_Head; n != NULL; n = n->ln_Succ)
    use((struct Job *)n);
```

The successor of the last node is the address of `lh_Tail` in the header, which is not `NULL`. The loop body runs once more with a pointer into the header and reads the fields behind it as a `Job`. Correct by hand is `n->ln_Succ != NULL` as the condition; simpler is the pair of functions:

```c fragment
for (n = IExec->GetHead(&list); n != NULL; n = IExec->GetSucc(n))
    use((struct Job *)n);
```

### 2. The Zeroed Header

```c fragment
/* Wrong: a cleared structure is not an empty list */
struct List list = { 0 };
IExec->AddTail(&list, &job->node);
```

`AddTail()` must link the new node behind the node that `lh_TailPred` names, and that pointer is `NULL` here, so it stores into page 0. A store there ends the program with a DSI exception, see [ExecSG Overview](execsg_overview.md#what-is-protected-and-what-is-not). This is our conclusion from the layout; the case was not run. Call `NewList()` first.

### 3. Freed but Still Linked

```c fragment
/* Wrong: the neighbors still point to the freed block */
IExec->FreeVec(job);
```

Freed memory is not cleared, so the list keeps working until the block is used again; the error then appears far from its cause. `Remove()` first, then free.

### 4. Removing Twice

The autodoc says that since V50 `Remove()` changes the pointers of the removed node "to prevent disaster from Removing a node twice". Which values it writes is not documented and was not examined here, so do not test them. Keep your own flag if a node may or may not be in a list.[^remove]

---

## Compared with Other Systems

| AmigaOS 4 | AmigaOS 3.x | Linux kernel | C++ |
|---|---|---|---|
| `struct Node` inside the element | the same structures | `struct list_head` inside the element | `boost::intrusive::list`; `std::list` allocates its own nodes |
| header with overlapping head and tail node | the same | circular list, header is a `list_head` | sentinel node |
| `GetHead()`, `GetSucc()` (V51) | not present; loops test `ln_Succ->ln_Succ` by hand | `list_for_each_entry()` | iterators |
| `Enqueue()` by `ln_Pri` | the same | none; `list_sort()` | `std::list::sort()` |
| no locking | no locking; `Forbid()` by habit | no locking; the caller holds a lock or uses RCU | no locking |

Coming from 3.x, nothing in the layout has changed, and old loops still work. What is new are the four `Get...()` functions, `NewMinList()`, `MoveList()` and the changed node after `Remove()`.[^others]

---

## References

- SDK 54.25: `exec/nodes.h`, `exec/lists.h`, `exec/exectags.h`, `interfaces/exec.h`
- SDK 54.25 autodocs: `exec.doc` (`NewList`, `AddTail`, `Enqueue`, `Insert`, `Remove`, `RemHead`, `GetHead`, `GetSucc`, `FindName`, `MoveList`, `AllocSysObject`)

## See Also

- [ExecBase and Structures](execbase_and_structures.md)
- [Messages and Signals](messages_and_signals.md)
- [Synchronization](synchronization.md)
- [Memory](memory.md)
- [utility.library](../11_libraries/utility_library.md)

[^layout]: `exec/lists.h`: the fields and the macro `NEWLIST()`, which stores the address of `lh_Tail` in `lh_Head`, `NULL` in `lh_Tail` and the address of `lh_Head` in `lh_TailPred`. The reading as two overlapping nodes follows from these three stores.
[^functions]: Prototypes in `interfaces/exec.h`; behavior from the entries of the same names in `exec.doc`. `GetHead`, `GetTail`, `GetSucc` and `GetPred` are marked V51 there, and their entries say that a `NULL` argument gives `NULL`. That `FindName()` distinguishes case is our conclusion from the separate entry `exec.doc/FindIName`, "case insensitive". The order of `Enqueue()` is from `exec.doc/Enqueue`: "in front of the first node with a lower priority".
[^remove]: `exec.doc/Remove`, notes and example. The quotation is from its notes.
[^others]: AmigaOS 3.x: [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2), `exec/lists.h` and `exec.doc`, which have no `GetHead`. Linux: [linked lists in the kernel](https://docs.kernel.org/core-api/list.html). C++: [Boost.Intrusive](https://www.boost.org/doc/libs/release/doc/html/intrusive.html).
