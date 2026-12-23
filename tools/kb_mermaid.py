#!/usr/bin/env python3
"""Gate 3: every Mermaid block renders with mmdc (mermaid-cli).

    python3 tools/kb_mermaid.py [--keep DIR] [FILE|DIR ...]

Diagrams are batched into a few mmdc runs.  Only a failing batch is rendered
again one diagram at a time, to name the culprit.  Blocks that rendered before
are remembered by hash in tools/.cache/.  --keep DIR stores the SVG files.
"""
import concurrent.futures as cf
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

from kb_common import ROOT, blocks, finish, read, rel, targets

CACHE = os.path.join(ROOT, 'tools', '.cache', 'mermaid')
WORKERS = 3


def render(items, keep=None):
    """Render [(id, source)] in one browser session; return the error text or None."""
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, 'in.md')
        with open(src, 'w', encoding='utf-8') as f:
            f.write('\n\n'.join('```mermaid\n%s\n```' % s for _, s in items) + '\n')
        try:
            r = subprocess.run(['mmdc', '-q', '-i', src, '-o', os.path.join(d, 'out.md')],
                               capture_output=True, text=True, timeout=150)
        except subprocess.TimeoutExpired:
            return 'timeout'
        svgs = sorted((f for f in os.listdir(d) if f.endswith('.svg')),
                      key=lambda f: int(f.rsplit('-', 1)[1][:-4]))
        if r.returncode or len(svgs) != len(items):
            text = (r.stderr or r.stdout).strip().split('\n')
            return ' '.join(t.strip() for t in text[:4])[:300] or 'no output'
        if keep:
            for (ident, _), f in zip(items, svgs):
                shutil.copy(os.path.join(d, f), os.path.join(keep, ident + '.svg'))
    return None


def main():
    argv, keep = sys.argv[1:], None
    if '--keep' in argv:
        i = argv.index('--keep')
        keep = os.path.abspath(argv[i + 1])
        os.makedirs(keep, exist_ok=True)
        del argv[i:i + 2]
    if not shutil.which('mmdc'):
        print('mermaid: SKIPPED, mmdc not found (npm i -g @mermaid-js/mermaid-cli)')
        sys.exit(2)
    os.makedirs(CACHE, exist_ok=True)
    todo, total, err = [], 0, []
    for p in targets(argv):
        for info, n, lines in blocks(read(p)):
            if info.split()[:1] != ['mermaid']:
                continue
            total += 1
            s = '\n'.join(lines)
            if s.lstrip().startswith('sequenceDiagram'):
                for k, text in enumerate(lines):
                    if re.search(r'(?:->>|-->>|->|-->|-x|-\)|[Nn]ote\s.*?)[^:]*:\s*"|^\s*(?:participant|actor)\s.*\bas\s+"', text):
                        err.append('%s:%d: quotation marks are printed literally in a sequence diagram' % (rel(p), n + k + 1))
            h = hashlib.sha256(s.encode()).hexdigest()[:24]
            if keep or not os.path.exists(os.path.join(CACHE, h)):
                todo.append(('%s-%d' % (rel(p).replace('/', '_')[:-3], n), s, h, '%s:%d' % (rel(p), n)))
    batches = [b for b in (todo[i::WORKERS] for i in range(WORKERS)) if b]
    with cf.ThreadPoolExecutor(WORKERS) as ex:
        results = list(ex.map(lambda b: render([(x[0], x[1]) for x in b], keep), batches))
        bad = [x for b, r in zip(batches, results) if r for x in b]
        single = dict(zip((x[3] for x in bad), ex.map(lambda x: render([(x[0], x[1])], keep), bad)))
    for x in todo:
        if single.get(x[3]):
            err.append('%s: %s' % (x[3], single[x[3]]))
        else:
            open(os.path.join(CACHE, x[2]), 'w').close()
    finish('mermaid', total, err)


if __name__ == '__main__':
    main()
