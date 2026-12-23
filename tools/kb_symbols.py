#!/usr/bin/env python3
"""Gate 2: API names and SDK quotations exist in the SDK headers.

    python3 tools/kb_symbols.py [FILE|DIR ...]

Errors:   IFoo->Method (prose and code) that neither the SDK nor the article declares;
          a line of a ```c sdk=PATH block that is not in that header.
Warnings: `UPPER_CASE` names with an SDK prefix that no header contains.
A name that is wrong on purpose goes into a `c fragment` block with the comment
/* does not exist */ on the same line.
"""
import os
import re
import sys

from kb_common import blocks, config, finish, prose, read, rel, targets

CALL = re.compile(r'\bI[A-Z]\w*->\s*(\w+)')
CONST = re.compile(r'`([A-Z][A-Z0-9]*_[A-Za-z0-9_]*[A-Za-z0-9])`')


def load(dirs):
    text = {}
    for base in dirs:
        for d, _, files in os.walk(base):
            for f in files:
                if f.endswith('.h'):
                    p = os.path.join(d, f)
                    with open(p, encoding='latin-1') as fh:
                        text[os.path.relpath(p, base)] = fh.read()
    return text


def squash(s):
    s = re.sub(r'/\*.*?\*/', ' ', s, flags=re.S)
    s = re.sub(r'/\*.*$|//.*$|^.*?\*/', ' ', s)
    return re.sub(r'\s+', '', s)


def main():
    cfg = config()
    dirs = [d for k in ('OS4_INCLUDE', 'W3DN_INCLUDE', 'EXTRA_INCLUDE')
            for d in cfg.get(k, '').split(':') if d]
    dirs = [d for d in dirs if os.path.isdir(d)]
    if not dirs:
        print('symbols: SKIPPED, set OS4_INCLUDE (tools/README.md)')
        sys.exit(2)
    # the socket headers clash with those of newlib, so gate 4 must not see them
    hdr = load(dirs + [d for d in cfg.get('NET_INCLUDE', '').split(':') if d and os.path.isdir(d)])
    methods = set()
    for path, t in hdr.items():
        if path.startswith('interfaces') or '/interfaces/' in path:
            methods |= set(re.findall(r'\(\s*\*\s*(\w+)\s*\)', t))
            methods |= set(re.findall(r'\bAPTR\s+(\w+)\s*;', t))
    words = set(re.findall(r'\w+', '\n'.join(hdr.values())))
    prefixes = {w.split('_')[0] for w in words if re.match(r'[A-Z][A-Z0-9]*_[A-Za-z]', w)}

    err, warn, files = [], [], targets(sys.argv[1:])
    for p in files:
        if os.path.basename(p) == 'AGENTS.md':     # its names are placeholders
            continue
        text = read(p)
        # methods of interfaces that the article itself declares in a code block
        own = set()
        for _, _, lines in blocks(text):
            own |= set(re.findall(r'\(\s*\*\s*(\w+)\s*\)\s*\(\s*struct\s+\w+IFace\s*\*\s*Self', '\n'.join(lines)))
        for n, line in enumerate(text.split('\n'), 1):
            if 'does not exist' in line:
                continue
            for m in CALL.finditer(line):
                if m.group(1) not in methods | own and m.group(1) != 'Data':
                    err.append('%s:%d: no interface has %s()' % (rel(p), n, m.group(1)))
        for n, line in enumerate(prose(text).split('\n'), 1):
            for m in CONST.finditer(line):
                w = m.group(1)
                if w not in words and w.split('_')[0] in prefixes:
                    warn.append('%s:%d: %s is not in the SDK headers' % (rel(p), n, w))
        for info, start, lines in blocks(text):
            m = re.search(r'\bsdk=(\S+)', info)
            if not m:
                continue
            h = m.group(1)
            if h not in hdr:
                err.append('%s:%d: no such SDK header: %s' % (rel(p), start, h))
                continue
            have = squash(re.sub(r'//[^\n]*', '', hdr[h]))
            full = re.sub(r'\s+', '', hdr[h])          # for lines inside a long comment
            for i, line in enumerate(lines):
                s = squash(line)
                if s and s not in ('...', '…') and s not in have and re.sub(r'\s+', '', line) not in full:
                    err.append('%s:%d: not in %s: %s' % (rel(p), start + i, h, line.strip()))
    finish('symbols', len(files), err, warn)


if __name__ == '__main__':
    main()
