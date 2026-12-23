# AGENTS.md — Article Standards and Quality Gates

> **Audience**: AI coding assistants and human contributors.
> Read this before writing or changing any `.md` file in this repository.

---

## Scope

This knowledge base covers **AmigaOS 4 and the PowerPC processors it runs on**: the operating system from version 4.0 to 4.1 Final Edition and its updates, and the PowerPC architecture as far as a programmer of these machines needs it.

| In scope | Out of scope (link, do not repeat) |
|---|---|
| ExecSG, interfaces, ELF, virtual memory, DOS 5x, ReAction, compositing, Warp3D, Warp3D Nova, OpenGL ES 2 | Custom chip programming, HUNK internals, 68k assembly: [amiga-bootcamp](https://github.com/alfishe/amiga-bootcamp) |
| PowerPC Amiga hardware as the OS sees it | Hardware repair, tuning or support for single machines |
| PowerPC architecture and the cores of OS 4 machines (603e/604e, 7xx, 74xx, 440/460, PA6T, e500v2, e5500): instructions, memory model, caches, MMU, exceptions, FPU and vector units, performance | PowerPC of game consoles, POWER servers and Macintosh, except as one-line comparisons |
| AmigaOS 4 on Classic Amigas with a PowerPC card (BlizzardPPC, CyberStormPPC): what is the same and what differs from machines designed for PowerPC. The latter get more detail, because their hardware offers more | The 68k side of Classic Amigas beyond what OS 4 uses |
| 68k emulation **as OS 4 provides it** (Petunia, `EmulateTags`) | Emulators of classic Amigas |
| MorphOS, AROS, AmigaOS 3.2: one-line comparisons | MorphOS, AROS, AmigaOS 3.2 as subjects |

**The classic trap.** Most Amiga text on the web describes AmigaOS 1.x–3.x. Never carry a 3.x fact into an article without checking it against an OS 4 source. Typical false carry-overs: LVO offsets, `A6` library bases, `MEMF_CHIP` for graphics, `Forbid()` as a cheap lock, `CreateProc()`, `struct Library` negative-size jump tables, planar bitmaps.

---

## Evidence

Every non-obvious technical claim must be traceable. Put the tag at the end of the sentence, the table caption or the paragraph.

| Tag | Meaning | Minimum citation |
|---|---|---|
| `[SDK]` | Read in an SDK header or example | header path, e.g. `exec/interfaces.h` |
| `[AutoDoc]` | Stated by an autodoc | file and function, e.g. `exec.doc/AllocVecTagList` |
| `[Live]` | Observed in a running AmigaOS 4.1 FE guest | what was measured, module version |
| `[RE]` | Derived from disassembly or a binary dump | module, version, offset |
| `[Manual]` | Processor manual or data sheet of the manufacturer | document, revision, section or table |
| `[Web]` | Published source | link in References |
| `[Inferred]` | A conclusion, not an observation | the reasoning, in the text |

Rules:

1. **Unknown is an answer.** Write "not documented; not tested here". Never fill a gap with a plausible number.
2. **Sources conflict: say so.** Give both and say which one the live system supports.
3. **Performance numbers** need a source and the machine. Timings taken under emulation are not hardware timings and must be labeled as emulated.
4. **An emulator is not a board.** A fact seen only on the emulated X5000 is marked as such when hardware could differ.
5. **Do not cite memory.** "Commonly known" is not a source.

### Reference baseline

| Source | Version | Notes |
|---|---|---|
| SDK headers | 54.25 | Baseline for structures, prototypes, constants |
| SDK autodocs | 54.25 | Some functions exist in `interfaces/*.h` without an autodoc entry: say "undocumented" |
| Warp3D Nova SDK | headers and `Warp3DNova.doc` | Distributed apart from the OS SDK |
| Live system 1 | FE Update 1 for the X5000: exec 53.89, dos 53.158, graphics 54.226, intuition 54.26 | Most articles were measured here. **Carries parts of Enhancer Software** (third party): RadeonHD.chip 2.22, SmartFilesystem 1.293, diskcache.library 3.31, `p50x0_eth.device` 52.6, sound and wav datatypes 54.x, Nova, ogles2 |
| Live system 2 | FE Update 2 with Hotfix: exec 54.30, dos 54.112, graphics 54.248, intuition 54.28 | Copy of a real X5000's system disk, run in the emulator. **Carries parts of Enhancer Software 2.2**: RadeonHD.chip 3.7, RadeonRX.chip 2.11, SmartFilesystem 1.293, `p50x0_eth.device` 52.6, wav.datatype 54.14, Nova, ogles2. Live system 3 is based on the same disk. Do not describe these files as parts of AmigaOS: [Enhancer Software](16_updates/enhancer_software.md) |
| Live system 3 | FE Update 3: exec 54.57, dos 54.136, graphics 54.256, intuition 54.33 | Run in the emulator with three changes that the emulator needs. Do not describe these changes as properties of AmigaOS |
| Live system 4 | Classic, Final Edition 53.71: exec 53.70 (debug kernel), dos 53.157, graphics 54.148, intuition 54.10 | Emulated Amiga 4000 with CyberStormPPC (604e) and AGA; UAE with a QEMU processor core. Files unpacked, not installed. No PCI. One Zorro board belongs to the emulator |
| Live system 5 | Pegasos II (G4), FE Update 2 with Hotfix: exec 54.30 (debug kernel) | QEMU. Its own firmware and a separate loader replace Open Firmware and `amigaboot.of`: draw no conclusions about the boot path. Third-party graphics driver. Disk filled by a script |
| Live system 6 | Sam460ex, FE Update 2 with Hotfix: exec 54.30 (debug kernel) | QEMU. U-Boot built for the emulator. Disk at an added SATA controller, filled by a script |
| x5000-emu notes | QEMU `x5000` machine documentation | Private project. Cite as "x5000-emu, `docs/<file>.md` §n", without a link |

Internals differ between the systems. Name the versions on which a statement was checked, and only those.

State the minimum version where an API is newer than V50, e.g. "V53.12+", exactly as the header or autodoc gives it.

---

## Language and Notation

- American English. Direct technical prose, active voice, no marketing, no filler.
- **Hexadecimal is C style**: `0x01800000`. OS 4 documentation and headers use it; the Motorola `$` form is not used here.
- **Big-endian**. The CPU, structures and files are big-endian; PCI devices are little-endian. State this wherever bytes cross that border.
- Bit numbering: PowerPC manuals number bit 0 as the **most** significant bit. AmigaOS headers use `1<<n`. Say which one you use.
- Types: use the SDK's `uint32`, `int32`, `CONST_STRPTR`, not `ULONG`, except when quoting a header.
- Expand an abbreviation on first use in each article.
- Analogies are taken from software and hardware only. No cooking, traffic or building analogies.

---

## Article Skeleton

Line 1 is the breadcrumb, then the title, then the type and applicability block:

```markdown
[← Home](../README.md) · [Exec](README.md)

# Memory — AllocVecTagList, Memory Types, Virtual Memory

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE (exec 53.x); differences in 54.x are marked
```

| Type | For | Must contain |
|---|---|---|
| `concept` | Subsystems, architecture | Overview, mechanism with at least one Mermaid diagram, API or structures, example, pitfalls, references |
| `reference` | Catalogs, tables, formats | Overview of 2–4 sentences, tables, references |
| `guide` | Step-by-step tasks | Overview, prerequisites, steps, a complete example, troubleshooting, references |
| `history` | History, versions, platforms | Overview, dated facts with sources, references |

Section names that the gate looks for: `## Overview`, `## Pitfalls` (or `## Troubleshooting`), `## References`, `## See Also`. Other headings are free.

### Overview

- **concept / guide / history**: open with the concrete problem or surprise, then the mechanism, then the consequence. Short paragraphs.
- **reference**: one paragraph. What it is, which header or library, where the context is explained. No story.

### Content expectations for `concept`

1. **Why** it exists: what AmigaOS 3.x did and why that stopped working.
2. **How** it works, in numbered phases when it is a process.
3. **Structures**, quoted from the header.
4. **A complete example** that compiles.
5. **When to use / when not to use**, as a decision table when there are alternatives.
6. **Pitfalls**: wrong code, why it fails, right code.
7. **What a 3.x or a Linux/POSIX programmer will get wrong**, when it applies.

Target length: 200–450 lines. Split beyond 600. Length is never a goal: a short article with verified facts beats a long one with padding.

---

## Code Blocks

The language tag decides how a block is checked.

| Fence | Meaning | Gate |
|---|---|---|
| ` ```c ` | Complete translation unit | Compiled with `ppc-amigaos-gcc` |
| ` ```c inc=MiniGL ` | The same, with an extra include subdirectory | Compiled |
| ` ```c sdk=exec/interfaces.h ` | Quote from an SDK header | Every code line must exist in that header |
| ` ```c fragment ` | Excerpt or deliberately wrong code | Not compiled; the text says why it is a fragment |
| ` ```mermaid ` | Diagram | Rendered with `mmdc` |
| ` ```asm `, ` ```sh `, ` ```text ` | Disassembly, commands, logs | Not checked |

Rules for examples:

- Call the OS through interfaces (`IExec->AllocVecTags(...)`). Do not use `__USE_INLINE__`.
- With automatic opening (`-lauto`), say so. At least the library and interface articles show manual `OpenLibrary()` / `GetInterface()`.
- Show the full life cycle: acquire, check, use, release in reverse order.
- Check every allocation and every `OpenLibrary()` / `GetInterface()`.
- "It compiles" is not "it was run". Say that an example was run only if it was.

---

## Diagrams

A diagram earns its place when it shows order, parallelism, structure, proportion or change that the prose needs many sentences for. A picture of a table or of a three-step list does not.

| The reader asks | Use |
|---|---|
| What are the parts, and who calls whom? | component diagram: Mermaid `flowchart` with `subgraph` for libraries, tasks, privilege levels or hardware |
| What happens next, what is decided? | Mermaid `flowchart` |
| Who sends what to whom, and who waits? | Mermaid `sequenceDiagram`, with `activate`, `par`, `alt` and `Note` |
| Which states exist, what changes them? | Mermaid `stateDiagram-v2` |
| Who is responsible for which step of a longer process? | swimlane (business process style): `flowchart` with one `subgraph` per role |
| When did it happen? | Mermaid `timeline` |
| Where does it lie, how large is it, which bits, what overlaps in time? | SVG illustration: memory maps, disk and structure layouts, bit fields, timing, layer stacks, before and after |
| Which of many differs where? | SVG infographic: matrix of versions, machines or features |

Mermaid rules:

- Every `concept` article has at least one diagram that carries information the prose does not repeat word by word.
- At most about 15 nodes. Quote labels that contain parentheses, slashes or colons: `A["OpenLibrary()"]`.
- Default theme only, no colors, no `classDef`. Only the types named above.

SVG rules:

- One file per picture in `NN_section/assets/`, included as `<img src="assets/name.svg" width="W" alt="...">`. The alternative text says what the picture shows, not that it is one.
- Catppuccin Mocha palette on its dark canvas `#1e1e2e`, as in the sister bases: panels `#313244`, blocks `#45475a`, borders `#585b70`, text `#cdd6f4`, secondary text `#a6adc8`; yellow `#f9e2af` for a source, green `#a6e3a1` for a destination or "works", red `#f38ba8` for danger, blue `#89b4fa`, sky `#89dceb`, mauve `#cba6f7`, peach `#fab387` and teal `#94e2d5` to tell groups apart. Color is never the only carrier of a meaning.
- Font stack `'Menlo','Consolas','Courier New',monospace`, nothing below 11 px, width at most 1000.
- Sizes are proportional, or the picture says "not to scale".
- Every number in a picture stands in the article with its evidence tag; the line below the picture names source and machine.
- Self-contained: no scripts, no external files, no embedded bitmaps.
- Look at the rendered picture (`tools/kb_svg.py --png DIR`) before you call it done.

ASCII boxes (`┌─┐`) remain for small byte layouts next to code.

---

## Copyright and Privacy

- AmigaOS binaries, disk images and full autodocs are proprietary: **never** store them here. Quote only what a claim needs: a structure, a few log lines, a few instructions.
- Autodoc text is paraphrased. A quoted sentence is marked as a quotation.
- No host names, IP addresses, user names, local paths, serial numbers or license keys. Paths outside this repository are written relative to a named source ("SDK", "x5000-emu").

---

## Quality Gates

An article is **done** only when gates 1–5 pass.

| Gate | What | How |
|---|---|---|
| 1. Lint | Skeleton, links, anchors, index, orphans, notation, privacy | `python3 tools/kb_lint.py` |
| 2. Symbols | Every `IFoo->Method`, SDK quote and SDK constant exists | `python3 tools/kb_symbols.py` |
| 3. Diagrams | Every Mermaid block renders; every illustration is readable, self-contained and used | `python3 tools/kb_mermaid.py`, `python3 tools/kb_svg.py` |
| 4. Code | Every ` ```c ` block compiles | `python3 tools/kb_compile.py` |
| 5. Review | An independent reviewer, not the author, scores the article | Rubric below |

`tools/check.sh` runs gates 1–4 in parallel. It takes file names to check only those. Tool set-up: [tools/README.md](tools/README.md).

**Never weaken a gate to make an article pass.** If a gate is wrong, fix the gate and say so.

### Review rubric

The reviewer opens the cited sources. A review that did not open them is not a review.

| Criterion | 0 | 1 | 2 |
|---|---|---|---|
| **Accuracy** | A false statement remains | Imprecise in places | Sampled claims (at least 10) all match their sources |
| **Evidence** | Claims without tags | Gaps | Every non-obvious claim traceable |
| **OS 4 focus** | 3.x facts presented as OS 4 | Unmarked mixtures | Clean, differences explicit |
| **Usefulness** | Restates the header | Explains | A developer can act on it |
| **Depth** | Stub | Adequate | Mechanism, trade-offs, failure modes |
| **Clarity** | Confusing | Readable | Precise and compact |

Pass: **Accuracy 2**, no zeros, total at least 10 of 12. Findings are classed:

- **blocker**: false statement, invented API, code that cannot work, leaked private data;
- **major**: missing evidence, missing failure mode, misleading simplification;
- **minor**: wording, structure.

Blockers and majors are fixed and the changed passages checked again before the status in [PLAN.md](PLAN.md) becomes ✅.

---

## Workflow

1. Read [README.md](README.md) (documentation map) and the section README. Do not duplicate: link.
2. Take the article from [PLAN.md](PLAN.md); it lists scope and primary sources.
3. Read the primary sources first: SDK header, autodoc, live data. Then the web: [wiki.amigaos.net](https://wiki.amigaos.net/), os4coding.net, the Hyperion forum. Forum posts are leads, not proof.
4. Write. Tag evidence while writing, not afterwards.
5. Run `tools/check.sh <file>`.
6. Update the section README and the root documentation map with a **descriptive** entry.
7. Independent review, fixes, status update in PLAN.md.

Planning state lives in PLAN.md only. Do not add per-article notes, decision logs or analysis files.

---

## Commits

**Do not commit without an explicit request from the user.** Format: `docs(os4): <what changed>`. No co-author trailers.
