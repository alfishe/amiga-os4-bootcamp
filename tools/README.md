[← Home](../README.md)

# Tools — Quality Gates and Live Probe

| Tool | Purpose |
|---|---|
| [env.sh](env.sh) | Source it first in a shell: temporary files and caches go to `scratch/` |
| [check.sh](check.sh) | Runs gates 1–4 in parallel on the whole base or on the named files |
| [kb_lint.py](kb_lint.py) | Gate 1: skeleton, links, anchors, index entries, orphans, notation, private data |
| [kb_links.py](kb_links.py) | All links at once: relative, existing, right anchor; `--web` also fetches the external ones |
| [kb_symbols.py](kb_symbols.py) | Gate 2: interface methods, SDK quotations and constants exist in the headers |
| [kb_mermaid.py](kb_mermaid.py) | Gate 3: every Mermaid block renders |
| [kb_svg.py](kb_svg.py) | Gate 3: illustrations are self-contained, use the palette, and no text leaves its box or covers other text; `--png DIR` renders them |
| [kb_compile.py](kb_compile.py) | Gate 4: every complete C example compiles for `ppc-amigaos` |
| [kb_index.py](kb_index.py) | Rebuilds the documentation map in the root README from the section READMEs |
| [kb_move.py](kb_move.py) | Moves an article with its pictures and rewrites every link to and from it |
| [os4probe.py](os4probe.py) | Reads the library, interface, device, resident and task lists of a running guest through a QEMU monitor socket |
| [os4run.py](os4run.py) | Compiles a C file and runs it in the guest through a job queue served over HTTP; returns the program's output |

## Set-up

Gate 1 needs Python 3 only. The others need:

- **Gate 2**: the AmigaOS 4 SDK headers (public download from Hyperion Entertainment) and, for the 3D articles, the Warp3D Nova SDK.
- **Gate 3**: `mmdc` from [mermaid-cli](https://github.com/mermaid-js/mermaid-cli).
- **Gate 4**: Docker and the image `walkero/amigagccondocker:os4-gcc11`.

Create `tools/sources.local` (ignored by git), or set the same names in the environment:

```sh
OS4_INCLUDE=/path/to/SDK/Include/include_h
W3DN_INCLUDE=/path/to/warp3dnova/local/common/include
EXTRA_INCLUDE=/path/to/ogles2/include:/path/to/minigl/include
NET_INCLUDE=/path/to/SDK/Include/netinclude   # gate 2 only
```

A block marked ` ```c inc=DIR ` adds the subdirectory `DIR` of these directories to the include path, and after them the same subdirectory of the SDK inside the image, which carries `MiniGL`, `GL4ES` and `ogles2`.

A gate whose tool or SDK is missing reports `SKIPPED` and exits with status 2. Skipped is not passed.

## Usage

```sh
tools/check.sh                              # everything
tools/check.sh 03_exec/memory.md            # one article
python3 tools/kb_compile.py --log FILE      # show compiler warnings
python3 tools/kb_mermaid.py --keep out FILE # keep the SVG files
python3 tools/os4probe.py monitor.sock all  # lists of a running guest
```

## Limits

- No gate compares text shown as log output with a real log. Reviewers must do that.
- The compile gate does not link and does not run anything.
- `os4run.py` loses the output of a program that crashes the guest, and a job queued before a guest restart must be submitted again.
- `os4run.py` compiles with `-O1`; `OS4RUN_CFLAGS="-O2 -maltivec -mabi=altivec"` in the environment replaces that flag, for example to test what the optimizer does.
- A program under `os4run.py` has 20 s. Its standard output is a file: call `fflush(stdout)` after each line, or the output of a program that never ends is lost.

## Changing a gate

A gate is changed when it is wrong, not when an article fails it. After a change, run it on the whole base and on a file that must fail.
