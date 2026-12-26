#!/usr/bin/env python3
"""Rebuild the documentation map in the root README from the section READMEs.

    python3 tools/kb_index.py [--check]

A section README lists its articles as "| [name.md](name.md) | description |".
The rows are copied between the kb-index markers of README.md with the section
path added.  Parallel authors edit only their section README.

A section may be divided into folders, as the hardware section is by machine.
Its README then lists the README of each folder in the same form, and the
articles of every folder follow in a table of their own.
"""
import os
import re
import sys

from kb_common import ROOT, read

BEGIN, END = '<!-- kb-index:begin -->', '<!-- kb-index:end -->'


def section(d, heading):
    """The table of the README in folder d, then those of the folders it lists."""
    text = read(os.path.join(ROOT, d, 'README.md'))
    title = re.search(r'^# (.+)$', text, re.M).group(1)
    rows = re.findall(r'^\| \[([^\]]+)\]\(([^)]+\.md)\) \| (.+?) \|$', text, re.M)
    rows = [r for r in rows if os.path.exists(os.path.join(ROOT, d, r[1]))]
    if not rows:
        return []
    out = ['%s[%s](%s/README.md)' % (heading, title, d), '', '| File | Topic |', '|---|---|']
    out += ['| [%s](%s/%s) | %s |' % (n, d, f, t) for n, f, t in rows] + ['']
    for _, f, _ in rows:
        if re.fullmatch(r'\w+/README\.md', f):
            out += section(d + '/' + os.path.dirname(f), '#### ')
    return out


def main():
    if any(x in ('-h', '--help') for x in sys.argv[1:]):
        print(__doc__.strip())
        return
    out = []
    for d in sorted(os.listdir(ROOT)):
        if re.match(r'\d\d_', d) and os.path.exists(os.path.join(ROOT, d, 'README.md')):
            out += section(d, '### %s — ' % d[:2])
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
