#!/usr/bin/env python3
"""Rebuild the documentation map in the root README from the section READMEs.

    python3 tools/kb_index.py [--check]

A section README lists its articles as "| [name.md](name.md) | description |".
The rows are copied between the kb-index markers of README.md with the section
path added.  Parallel authors edit only their section README.
"""
import os
import re
import sys

from kb_common import ROOT, read

BEGIN, END = '<!-- kb-index:begin -->', '<!-- kb-index:end -->'


def main():
    if any(x in ('-h', '--help') for x in sys.argv[1:]):
        print(__doc__.strip())
        return
    out = []
    for d in sorted(os.listdir(ROOT)):
        idx = os.path.join(ROOT, d, 'README.md')
        if not re.match(r'\d\d_', d) or not os.path.exists(idx):
            continue
        text = read(idx)
        title = re.search(r'^# (.+)$', text, re.M).group(1)
        rows = re.findall(r'^\| \[([^\]]+)\]\(([^)]+\.md)\) \| (.+?) \|$', text, re.M)
        rows = [r for r in rows if os.path.exists(os.path.join(ROOT, d, r[1]))]
        if rows:
            out += ['### %s — [%s](%s/README.md)' % (d[:2], title, d), '', '| File | Topic |', '|---|---|']
            out += ['| [%s](%s/%s) | %s |' % (n, d, f, t) for n, f, t in rows] + ['']
    path = os.path.join(ROOT, 'README.md')
    text = read(path)
    a, b = text.index(BEGIN) + len(BEGIN), text.index(END)
    new = text[:a] + '\n\n' + '\n'.join(out) + '\n' + text[b:]
    if '--check' in sys.argv:
        sys.exit(0 if new == text else 'README.md is out of date: run tools/kb_index.py')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(new)


if __name__ == '__main__':
    main()
