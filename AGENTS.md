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

Every non-obvious technical claim must be traceable, and no reader should trip over the proof. **Sources go into footnotes, in plain words. The text itself carries no tags, no lists of module versions and no test protocol.**

```markdown
Freed memory is not cleared, so a stale pointer often keeps working for a while.[^stale]

[^stale]: Read back after `FreeVec()` on the emulated X5000, exec 53.89 and 54.30. The autodoc promises nothing: `exec.doc/FreeVec`.
```

- One footnote per paragraph or table is normal; it may name several sources and say which statement each one supports. A second one in the same paragraph only when a claim is surprising or disputed.
- Definitions stand together at the end of the file, after "See Also". Names are short words, not numbers.
- A footnote says how we know: SDK header (path), autodoc (file and function), measured on a running system (which system, module version, what was measured), disassembly (module, version, offset), processor manual (document, section), published source (link or entry in References), or our own conclusion (with the reasoning).
- **What changes the reader's decision stays in the text**: "only on emulated machines", "our conclusion, not documented", "54.30 and later". Say it once, where it matters, in an ordinary sentence.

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

## Two Readers, One Article

Every article serves a **newcomer** who can read C and knows nothing about AmigaOS 4, and an **experienced user or developer** who wants the exact fact. Neither may have to work around the other. Order the material so that both are served:

1. **Plain first.** The first paragraph of the Overview says what the thing is and what it is for, in words a newcomer understands. If a page about X does not say what X is, it is broken.
2. **From the known to the unknown.** Explain a term before you use it, or link it at first use. What an article presupposes stands in the Overview, with a link.
3. **From the general to the particular.** What it is → why it exists → how it works → how to use it → what goes wrong → internals and exceptions. Addresses, offsets, version differences and undocumented behavior come late, in sections of their own that an expert finds by their heading.
4. **The normal case before the exception.** Show the correct call first, then how it fails. Never introduce a subject by its bug.
5. **Simple example before the complete one.** A few lines that show the idea, then the full program.
6. **Findable for the expert.** Descriptive headings, tables for flags, limits and versions, a direct answer at the top of each section.
7. **Common sense decides.** These rules serve understanding. Where one of them makes a page harder to understand, understanding wins. A hook that needs knowledge the reader does not have yet is not a hook but a riddle: leave it out.

Not wanted: riddles and teasers, headings that hide their subject, aphorisms, forced wit, talk about how this base was tested, defensive disclaimers.

Check: could the newcomer say after the Overview what this is and when they need it? Could the expert find one specific fact in 30 seconds?

---

## Pre-Flight: Knowledge Base Scan (MANDATORY)

Before writing or expanding any article, you **must**:

1. **Read the root [README.md](README.md)** — it contains the full Documentation Map with every article in the repository. Understand what already exists to avoid duplicating content and to identify cross-linking opportunities.
2. **Scan the section's `README.md`** — know what sibling articles exist in the same folder. Your article should complement, not repeat, adjacent content.
3. **Search for related content** — use grep or file listing to find existing mentions of your topic across the repository. If another article already covers a subtopic in depth, link to it rather than rewriting it.
4. **Check for established patterns** — look at the exemplary articles of [amiga-bootcamp](https://github.com/alfishe/amiga-bootcamp), above all `09_intuition/idcmp.md`, `08_graphics/animation.md` and `03_loader_and_exec_format/exe_crunchers.md`, to match style, depth, and structure.

> [!IMPORTANT]
> Every article must exist within the knowledge graph. Orphaned articles are unacceptable. Update the root README's Documentation Map when adding new articles.

---

## Article Structure

Every article must follow this skeleton. Omit sections that genuinely don't apply, but the **Overview** and **Navigation** are mandatory.

### 1. Navigation Breadcrumb (line 1)

```markdown
[← Home](../README.md) · [Section Name](README.md)
```

### 2. Title

Use a single `#` heading. Include the subject and a subtitle with key subtopics:

```markdown
# Memory — AllocVecTagList, Memory Types, Pools
# Messages and Signals — Ports, Ownership, Server Tasks
# Warp3D Nova — Shaders, Buffers, Explicit Submission
```

After the title come the type (a comment for the gate, invisible to readers) and the versions:

```markdown
<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (exec 53.x); differences in 54.x are marked
```

Types: `concept`, `guide`, `history` and `machine` are Type A below, `reference` is Type B. `machine` is for the hardware articles in `01_hardware`: they need a block diagram and tables, and contain no program code, best practices or pitfalls of programming.

### 3. Overview

The section `## Overview` comes first after the title. Two distinct styles depending on article type — choose before you write.

---

#### Type A: Concept Articles (history, hardware, OS subsystem, architectural deep-dives, guides)

These articles answer *why* something exists and *what changed because of it*. The overview should be **scannable and alive** — a reader understands scope in under 10 seconds *and wants to keep reading*.

**Planning checklist** (answer these, then write prose that embeds the answers naturally):

| Question | What it means |
|---|---|
| **What is it?** | Define the thing, its scope, and where it lives. |
| **What was the problem?** | Why does this exist? Concrete pain, not abstract need. |
| **How does it work / how did it evolve?** | Core mechanism or historical arc. |
| **Why does it matter?** | What changed? Numbers, not adjectives. |

**Voice:**

- **Open with a hook, once the reader knows what this is about** (see "Two Readers, One Article"). A contradiction, a surprise, a concrete image. "The Amiga had the best graphics chipset in the world — and a CPU that couldn't do math." Not "Floating-point arithmetic is the computational foundation of..."
- **Write like you're explaining to a smart colleague at a bar.** Short sentences. Concrete nouns (chips, scanlines, frames, hours). No filler.
- **Bold vivid details, not section labels.** Bold `**two and a half video scanlines**`, not `**The problem.**`.
- **Paragraphs tell a story.** Hook → problem → solution arc → punchline. 2–5 sentences each.
- **Every paragraph gets a blank line after it.** Never a monolithic block. If you have 6 sentences about four CPU generations, split them into 2–3 paragraphs — one per phase or per idea. The blank lines are not optional; they are how the reader breathes.

Bad (form-filling):
> **What it is.** Floating-point arithmetic is the computational foundation of 3D rendering...
> **The problem.** The 68000 CPU was integer-only...
> **The solution.** First, Motorola shipped the MC68881...

Good (alive prose — FPU article):
> In 1985, the Amiga had the best graphics chipset in the world — and a CPU that couldn't do math. The 68000 was an integer-only processor: brilliant at moving pixels, helpless at trigonometry. Ask it to compute `sin(0.7)` and it would freeze for **two and a half video scanlines**...
>
> That was the problem the FPU solved. Motorola shipped four generations between 1984 and 1994, each designed under the same brutal constraint: floating-point circuits are **30× more complex** than integer circuits...

---

#### Type B: Reference Articles (register catalogs, file format specs, interface tables, API listings, version tables, error code tables)

These articles exist to be **looked up**, not read cover-to-cover. The overview must be minimal: state what the thing is, where it lives, and get out of the way.

**Template (one paragraph, 2–4 sentences):**

> [Thing] is [definition — one sentence]. It lives in [library / chip / SDK header path / file]. See [cross-link] for the broader context.

**Rules:**
- No hook. No drama. No story arc. The reader came here to look up a register or a flag — don't waste their time.
- State the library name, SDK header, or file extension so the reader knows they're in the right place.
- One paragraph only. No blank-line separation.
- Never stretch to fill space — if 2 sentences cover it, stop.

Good:
> The interface catalog lists every library of a running AmigaOS 4.1 system with its interfaces and the number of methods in each. The data come from the library list of exec; the prototypes are in the SDK under `include_h/interfaces/`. See [Libraries and Interfaces](03_exec/libraries_and_interfaces.md) for how a program obtains an interface.

### 4. Architecture / How It Works

- Use **Mermaid diagrams** for system relationships, data flows, and state machines
- Show where the component sits in the overall system (hardware, driver, library, OS layer)
- Explain the **hardware backing** — which device, which driver, which bus, what the processor does

### 5. Data Structures & Register Tables

- Show the **actual C struct** from the SDK headers
- Follow with a **field description table** for non-obvious fields
- Quote it in a ` ```c sdk=path ` block, which the gate compares with the header
- **Hardware Registers**: Documentation must use the following table format, including the R/W (Read/Write/Strobe) capability:
  ```markdown
  | Address   | Name    | R/W | Description |
  |-----------|---------|-----|-------------|
  | `0xFE11C500` | ULCR | R/W | UART line control: word length, parity, stop bits |
  ```

### 6. API Reference

- Show the interface method with its minimum version: `IExec->AllocVecTagList()`, V50
- Include practical usage snippets immediately after each prototype
- Group related functions together

### 7. Decision Guides & Comparison Tables

When multiple approaches exist, provide a **decision matrix**:

```markdown
| Criterion | Option A | Option B |
|---|---|---|
| When to use | ... | ... |
| Limitation | ... | ... |
```

### 8. Historical Context & Modern Analogies (MANDATORY for architectural topics)

This is **not optional** for any article covering a fundamental or architectural concept.

**Historical perspective:**
- Include a **competitive landscape** table comparing to other systems of its time: AmigaOS 3.x, MorphOS and AROS in one line each, Linux, Windows, Mac OS
- Explain what AmigaOS 3.x did, why that no longer worked, and what AmigaOS 4 chose instead
- Provide **pros/cons analysis** for the machines AmigaOS 4 runs on

**Modern analogies:**
- Add a **comparison table** mapping AmigaOS 4 concepts to modern equivalents (Linux kernel and POSIX, COM, Wayland, Vulkan, ALSA, etc.)
- Explain **why** the analogy holds and where it breaks down
- Help modern developers build intuition by connecting unfamiliar concepts to things they already know

### 9. Practical Examples

- Every article except those of the types `history`, `machine` and `reference` must include at least one **complete, working code example**
- Examples must compile (gate 4) — no pseudocode unless explicitly marked. "It compiles" is not "it was run"
- Show the full lifecycle: init → use → cleanup
- Annotate non-obvious lines with inline comments

### 10. When to Use / When NOT to Use

Every API or subsystem article must include explicit guidance on:
- **When to use** — the ideal scenarios, applicability ranges, sweet spots
- **When NOT to use** — situations where a different approach is better, with explanation of why
- **Applicability ranges** — quantify limits with a source, or say that no figure is known

### 11. Best Practices & Antipatterns

- **Best practices**: Numbered list of actionable recommendations. Each item should be one line.
- **Antipatterns**: Common bad habits that compile but produce subtle bugs, poor performance, or system instability. Show the antipattern and the correct alternative side by side.

### 12. Pitfalls & Common Mistakes

- Use a dedicated **Pitfalls** section near the end
- Each pitfall gets a numbered subsection with:
  - A **bad code example** showing the bug
  - An explanation of **why** it fails
  - The **correct** version

### 13. Use Cases

Provide real-world use cases that demonstrate practical application:
- What kind of software uses this feature?
- Which AmigaOS 4 programs, drivers or system parts rely on it?
- What are the common integration patterns?

### 14. FAQ (when topic resonates)

For topics that commonly generate questions (memory management, interfaces, 3D cards, boot problems), include a short FAQ section addressing the most frequent developer questions.

### 15. References

- SDK header paths and autodocs
- Cross-links to related articles in this repository
- External links where authoritative (wiki.amigaos.net, processor manuals)

---

## Depth Expectations

### Shallow (unacceptable)

A struct dump with no context, no explanation of relationships, no examples, no pitfalls. This is a header file, not documentation.

### Adequate

Overview + struct descriptions + one example + references. Functional but not a learning resource.

### Deep (target quality)

Everything above, plus:
- Architectural diagrams showing hardware relationships
- Historical context and competitive landscape
- Modern analogies for accessibility
- Decision guides for choosing between approaches
- Multiple examples covering common and edge cases
- Comprehensive pitfalls with bad/good code pairs
- Performance analysis with quantified costs
- Cross-references to related articles

**Every article in this repository should target "Deep" quality.**

---

## What Makes an Exemplary Article — Key Differentiators

Analysis of the best articles of amiga-bootcamp (`exe_crunchers.md`, `idcmp.md`, `animation.md`) reveals consistent patterns that separate deep technical writing from shallow reference stubs:

### 1. The "Why It Exists" Opening

Every great article opens by answering *why* someone should care — not just what the thing is. Compare:

- ✗ *"IDCMP is a messaging system in Intuition."*
- ✓ *"Rather than polling for input, an Amiga application **sleeps** — consuming zero CPU — until Intuition sends a message. This is fundamental to why AmigaOS could multitask smoothly on a 7 MHz 68000 with 512 KB of RAM."*

### 2. Multi-Phase Architecture Diagrams

Great articles don't just describe a process — they break it into **numbered phases** with Mermaid diagrams at each stage. Example: `exe_crunchers.md` walks through 7 discrete steps of the decrunch stub, each with its own code block and explanation. This transforms opaque behavior into a debuggable mental model.

### 3. Named Antipatterns with Bad/Good Pairs

The best articles give antipatterns memorable names:
- "The Kitchen Sink" (requesting all IDCMP flags)
- "The Phantom Gadget" (dereferencing IAddress after ReplyMsg)
- "The Signal Swallower" (checking only one signal source)

Each antipattern shows the **broken code**, explains **why it breaks**, and provides the **corrected version**. This pattern is far more effective than generic warnings.

### 4. Decision Flowcharts

When multiple approaches exist, the best articles include a Mermaid decision flowchart that guides the reader to the correct choice. See IDCMP's "Use IDCMP or Exec MsgPort?" flowchart — it encodes the decision logic visually.

### 5. Use-Case Cookbooks

Beyond toy examples, exemplary articles include a **cookbook** of real-world patterns:
- Double-click detection
- Rubber-band selection
- Multi-signal event loops (IDCMP + Timer + ARexx)
- Menu multi-select chains

These are copy-paste-ready patterns that solve actual developer problems.

### 6. Quantified Performance Tables

Great articles don't just say "this is slow" — they provide concrete numbers:
- "Mouse movement at fast drag: ~500+ messages/sec — can starve other tasks"
- "3 blitter ops per BOB per frame — expensive at scale"
- "Decompression: ~2–5 seconds on a 7 MHz 68000"

### 7. Cross-Platform Comparison Tables

The best articles include a comparison table that maps Amiga concepts to their equivalents on other platforms (both contemporary and modern). This serves two purposes:
- **Historical context** — shows what was unique about the Amiga
- **Modern accessibility** — helps developers coming from Windows/macOS/Linux build intuition

See IDCMP's comparison with Win32/X11/Cocoa/Qt and animation's comparison with Atari ST/C64/NES.

### 8. Memory Safety Checklists

For any API that involves allocation, messaging, or shared resources, exemplary articles include a **risk/cause/prevention** table that acts as a pre-flight checklist.

### What Mediocre Articles Are Missing

Compare the above with shallow articles that typically lack:
- No "why" — just "what"
- No architecture diagrams
- No decision guides — reader doesn't know when to use the feature
- No pitfalls — reader will hit every bug the hard way
- No antipatterns — reader will write bad code that compiles
- No performance data — reader has no budget intuition
- No cross-platform context — reader can't connect to existing knowledge
- No use-case cookbook — reader can describe the API but can't solve problems with it

---

## Content Principles

1. **Hardware grounding** — Say which processor, driver and bus stand behind a feature, and on which machines it behaves differently.

2. **No placeholders** — Every code example must be complete enough to compile. Every struct must show real fields from SDK headers. Every register must show the real address.

3. **API Versioning** — Always specify the minimum OS version required for an API (e.g., V53.12+), exactly as the header or autodoc gives it. SDK 54.25 is the baseline.

4. **Big-Endian Warning** — Any article dealing with file formats (ELF, IFF, disk structures) or memory structures must state that AmigaOS 4 is **Big-Endian** and PCI devices are little-endian.

5. **Honest trade-offs** — When the OS provides an API that most professional software bypassed, say so. When a feature has scaling problems, quantify them. Don't oversell.

6. **Cross-linking** — Every article should link to at least 2–3 related articles. The documentation is a graph, not a list.

7. **Source attribution** — See "Evidence". This is a technical reference, not folklore.

8. **De-abbreviation** — When introducing abbreviations (MMU, HAL, DMA, RTG), always provide the full name on first use and include a full-name column in summary tables.

9. **Real-world grounding** — Every feature must be contextualized with real use cases, applicability ranges, and honest guidance on when to use alternatives. Avoid documenting APIs in a vacuum.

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

- One file per picture in the `assets/` folder beside the article, included as `<img src="assets/name.svg" width="W" alt="...">`. The alternative text says what the picture shows, not that it is one.
- Catppuccin Mocha palette on its dark canvas `#1e1e2e`, as in the sister bases: panels `#313244`, blocks `#45475a`, borders `#585b70`, text `#cdd6f4`, secondary text `#a6adc8`; yellow `#f9e2af` for a source, green `#a6e3a1` for a destination or "works", red `#f38ba8` for danger, blue `#89b4fa`, sky `#89dceb`, mauve `#cba6f7`, peach `#fab387` and teal `#94e2d5` to tell groups apart. Color is never the only carrier of a meaning.
- Font stack `'Menlo','Consolas','Courier New',monospace`, nothing below 11 px, width at most 1000.
- Sizes are proportional, or the picture says "not to scale".
- Every number in a picture stands in the article with its source. The line below the picture says what to see in it; source and machine go into a footnote.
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
| 1. Lint | Skeleton, footnotes, stock phrases, links, anchors, index, orphans, notation, privacy | `python3 tools/kb_lint.py` |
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
| **Evidence** | Claims without a source | Gaps | Every non-obvious claim traceable, none of it in the way |
| **OS 4 focus** | 3.x facts presented as OS 4 | Unmarked mixtures | Clean, differences explicit |
| **Usefulness** | Restates the header | Explains | A developer can act on it |
| **Depth** | Stub | Adequate | Mechanism, trade-offs, failure modes |
| **Readability** | A log or a pile of tables | Understandable with effort | Reads in one go; prose leads, tables serve |
| **Structure** | Mandatory sections missing | Gaps | Follows "Article Structure"; what is left out does not apply |

Pass: **Accuracy 2, Readability 2**, no zeros, total at least 12 of 14. Findings are classed:

- **blocker**: false statement, invented API, code that cannot work, leaked private data;
- **major**: missing evidence, missing failure mode, misleading simplification;
- **minor**: wording, structure.

Blockers and majors are fixed and the changed passages checked again before the status in [PLAN.md](PLAN.md) becomes ✅.

---

## Workflow

1. Read [README.md](README.md) (documentation map) and the section README. Do not duplicate: link.
2. Take the article from [PLAN.md](PLAN.md); it lists scope and primary sources.
3. Read the primary sources first: SDK header, autodoc, live data. Then the web: [wiki.amigaos.net](https://wiki.amigaos.net/), os4coding.net, the Hyperion forum. Forum posts are leads, not proof.
4. Write. Add the footnotes while writing, not afterwards.
5. Run `tools/check.sh <file>`.
6. Update the section README and the root documentation map with a **descriptive** entry.
7. Independent review, fixes, status update in PLAN.md.

Planning state lives in PLAN.md only. Do not add per-article notes, decision logs or analysis files.

---

## README Index Maintenance

When creating or significantly expanding an article:
- Update the section's `README.md` index table
- Update the root `README.md` Documentation Map if the article is new
- Index entries should be descriptive, not just the topic name:
  - ✗ `Memory`
  - ✓ `AllocVecTags() and the three memory types that exist, what TypeOfMem() and AvailMem() really report, item and memory pools with relative cost, replacing 3.x flags, DMA buffers`
- **`01_hardware` holds machines, one folder for each, and its README lists machines only.** An article there describes the machine: what it is, who built it and when, processor, memory, chips, buses, slots and ports, address map, interrupt wiring, clocks, revisions, comparison with other machines, what AmigaOS leaves unused. One short table may say whether a part works under AmigaOS
- **Software does not belong there**: which driver file serves which part, how a program finds a device, code examples, best practices and pitfalls of programming go to `14_driver_development/machine_<name>.md`; the start of the system goes to `02_boot`; what holds for all machines goes to `00_overview`, `17_powerpc` or the section of the subject. The two sides link to each other
- The front page and section indexes use the form of amiga-bootcamp: what the base is, why it exists, what is inside, quick start by role, then the map. No hooks there. The map is generated: `tools/kb_index.py`

---

## Temporary Files

**Nothing on the system disk.** Downloads, extracted archives, disk images, builds, logs, pictures for a check: everything goes to `scratch/<purpose>/`, which git ignores. Never the system's temporary directory, the home directory or the session folder of an agent. Source `tools/env.sh` first in every shell; the gates redirect themselves. Whoever creates a scratch folder deletes it when its purpose is done and names in the report what stays and why.

---

## Commits

**Do not commit without an explicit request from the user.** Format: `docs(os4): <what changed>`. No co-author trailers.
