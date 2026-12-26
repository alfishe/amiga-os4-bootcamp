#!/usr/bin/env python3
"""Move documents and pictures, and rewrite every relative link to and from them.

    python3 tools/kb_move.py OLD NEW [OLD NEW ...]

Paths are relative to the repository.  Pictures that a moved article uses move
with it into the assets folder beside it.  The breadcrumb in line 1 and the
section READMEs are left to the author; paths in PLAN.md are adapted.
"""
import os
import re
import subprocess
import sys

from kb_common import ROOT, all_docs, read, rel


def main():
    args = sys.argv[1:]
    if not args or len(args) % 2 or args[0].startswith('-'):
        sys.exit(__doc__.strip())
    os.chdir(ROOT)
    moved = dict(zip(args[::2], args[1::2]))
    for a, b in list(moved.items()):
        if not os.path.exists(a) or os.path.exists(b):
            sys.exit('cannot move %s to %s' % (a, b))
        for pic in re.findall(r'src="(assets/[^"]+)"', read(a)) if a.endswith('.md') else ():
            moved[os.path.join(os.path.dirname(a), pic)] = os.path.join(os.path.dirname(b), pic)
    out = {}
    for doc in map(rel, all_docs()):
        old, new = os.path.dirname(doc), os.path.dirname(moved.get(doc, doc))

        def link(m):
            path, mark, anchor = m[2].partition('#')
            target = os.path.normpath(os.path.join(old, path))
            if not path or re.match(r'[a-z]+:', path) or not os.path.exists(target):
                return m[0]
            path = os.path.relpath(moved.get(target, target), new or '.') + ('/' if path.endswith('/') else '')
            return m[1] + path + mark + anchor + m[3]

        text = read(doc)
        fixed = re.sub(r'(\]\()([^)\s]+)(\))', link, text)
        fixed = re.sub(r'(src=")([^"]+)(")', link, fixed)
        if doc == 'PLAN.md':
            for a, b in moved.items():
                fixed = fixed.replace('`%s`' % a, '`%s`' % b)
        if fixed != text:
            out[moved.get(doc, doc)] = fixed
    for a, b in moved.items():
        os.makedirs(os.path.dirname(b), exist_ok=True)
        subprocess.run(['git', 'mv', a, b], check=True)
    for path, text in out.items():
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)
    print('%d files moved, %d documents changed' % (len(moved), len(out)))


if __name__ == '__main__':
    main()
