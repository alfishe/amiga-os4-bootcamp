"""Shared helpers for the knowledge base gates."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRATCH = os.path.join(ROOT, 'scratch', 'tmp')
os.makedirs(SCRATCH, exist_ok=True)
for _v in ('TMPDIR', 'TMP', 'TEMP'):        # tempfile, mmdc and its browser: never the system disk
    os.environ[_v] = SCRATCH
META = {'README.md', 'PLAN.md', 'AGENTS.md'}
FENCE = re.compile(r'^( {0,3})(`{3,}|~{3,})\s*(.*?)\s*$')


def config():
    """KEY=VALUE pairs from tools/sources.local, overridden by the environment."""
    cfg = {}
    path = os.path.join(ROOT, 'tools', 'sources.local')
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    k, v = line.split('=', 1)
                    cfg[k.strip()] = v.strip()
    for k in ('OS4_INCLUDE', 'W3DN_INCLUDE', 'OS4_IMAGE', 'EXTRA_INCLUDE'):
        if os.environ.get(k):
            cfg[k] = os.environ[k]
    return cfg


def all_docs():
    out = []
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = sorted(x for x in dirs if not x.startswith('.') and x not in ('tools', 'assets', 'scratch'))
        out += [os.path.join(d, f) for f in sorted(files) if f.endswith('.md')]
    return out


def targets(argv):
    """Files named on the command line, else every document."""
    names = [a for a in argv if not a.startswith('-')]
    if not names:
        return all_docs()
    out = []
    for n in names:
        p = os.path.abspath(n)
        if os.path.isdir(p):
            out += [f for f in all_docs() if f.startswith(p + os.sep)]
        elif p.endswith('.svg') and os.path.exists(p):
            continue                    # checked by kb_svg.py
        elif os.path.exists(p):
            out.append(p)
        else:
            sys.exit('no such file: %s' % n)
    return out


def rel(p):
    return os.path.relpath(p, ROOT)


def is_article(p):
    return os.path.basename(p) not in META


def read(p):
    with open(p, encoding='utf-8') as f:
        return f.read()


def blocks(text):
    """[(info string, first content line number, [lines])] of fenced blocks."""
    out, cur = [], None
    for n, line in enumerate(text.split('\n'), 1):
        m = FENCE.match(line)
        if cur is None:
            if m:
                cur = (m.group(2), m.group(3), n + 1, [])
        elif m and m.group(2)[0] == cur[0][0] and len(m.group(2)) >= len(cur[0]) and not m.group(3):
            out.append(cur[1:])
            cur = None
        else:
            cur[3].append(line)
    if cur is not None:
        out.append((cur[1] + ' UNCLOSED', cur[2], cur[3]))
    return out


def prose(text):
    """The text with fenced blocks blanked, line numbers preserved."""
    out, fence = [], None
    for line in text.split('\n'):
        m = FENCE.match(line)
        if fence is None and m:
            fence = m.group(2)
            out.append('')
        elif fence is not None:
            if m and m.group(2)[0] == fence[0] and len(m.group(2)) >= len(fence) and not m.group(3):
                fence = None
            out.append('')
        else:
            out.append(line)
    return '\n'.join(out)


def finish(gate, checked, errors, warnings=()):
    for w in warnings:
        print('warn  ' + w)
    for e in errors:
        print('ERROR ' + e)
    print('%s: %s (%d checked, %d errors, %d warnings)'
          % (gate, 'FAIL' if errors else 'ok', checked, len(errors), len(warnings)))
    sys.exit(1 if errors else 0)
