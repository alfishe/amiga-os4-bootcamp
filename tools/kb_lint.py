#!/usr/bin/env python3
"""Gate 1: structure, links, index, notation and privacy.

    python3 tools/kb_lint.py [FILE|DIR ...]
"""
import os
import re
import sys

from kb_common import ROOT, all_docs, blocks, finish, is_article, prose, read, rel, targets

TYPES = {
    'concept': ['mermaid', 'pitfalls', 'code'],
    'reference': ['table'],
    'guide': ['pitfalls', 'code'],
    'history': [],
}
LINK = re.compile(r'(?<!!)\[[^\]]*\]\(([^)\s]+)\)')
BRITISH = re.compile(
    r'\b(colou?rs?(?<!color)(?<!colors)|behaviours?|initialis\w+|synchronis\w+|optimis\w+|'
    r'organis\w+|recognis\w+|serialis\w+|virtualis\w+|centre[ds]?|catalogues?|licence[ds]?|'
    r'favour\w*|neighbour\w*|modelling|labelled|cancelled|whilst|grey)\b', re.I)
PRIVATE = [
    (re.compile(r'\b(?:172\.(?:1[6-9]|2\d|3[01])|192\.168)\.\d+(?:\.\d+)?\b'), 'private IP address'),
    (re.compile(r'(?:/Users/|/Volumes/|/home/\w|/private/tmp)'), 'local path'),
    (re.compile(r'scratchpad', re.I), 'local path'),
    (re.compile(r'[\w.]+@[\w-]+\.(?:com|net|org|ru|de)\b'), 'e-mail address'),
]
PLACEHOLDER = re.compile(r'\b(TODO|FIXME|TBD|XXX|lorem ipsum)\b')
TAG = re.compile(r'\[(?:SDK|AutoDoc|Live|RE|Manual|Web|Inferred)\b[^\]]*\]')


def slugs(text):
    seen, out = {}, set()
    for line in prose(text).split('\n'):
        m = re.match(r'#{1,6}\s+(.*?)\s*#*$', line)
        if not m:
            continue
        t = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', m.group(1))
        s = re.sub(r'[^\w\- ]', '', t.lower().replace('`', '')).replace(' ', '-')
        n = seen.get(s, 0)
        seen[s] = n + 1
        out.add(s if n == 0 else '%s-%d' % (s, n))
    return out


def links(path, text):
    for n, line in enumerate(prose(text).split('\n'), 1):
        line = re.sub(r'`[^`]*`', '', line)
        for m in LINK.finditer(line):
            yield n, m.group(1)


def check(path, err, warn):
    text = read(path)
    lines = text.split('\n')
    body = prose(text)
    where = rel(path)

    def e(n, msg):
        err.append('%s:%d: %s' % (where, n, msg))

    for info, n, _ in blocks(text):
        if info.endswith('UNCLOSED'):
            e(n, 'unclosed code fence')
        elif not info:
            e(n, 'code fence without a language')

    for n, target in links(path, text):
        if re.match(r'(https?|mailto):', target):
            continue
        file, _, anchor = target.partition('#')
        dest = os.path.normpath(os.path.join(os.path.dirname(path), file)) if file else path
        if not os.path.exists(dest):
            e(n, 'broken link: %s' % target)
        elif not dest.startswith(ROOT):
            e(n, 'link leaves the repository: %s' % target)
        elif anchor and dest.endswith('.md') and anchor not in slugs(read(dest)):
            e(n, 'no such heading: %s' % target)

    for n, line in enumerate(lines, 1):
        for rx, what in PRIVATE:
            if rx.search(line):
                e(n, what)

    if os.path.basename(path) == 'AGENTS.md':
        return
    for n, line in enumerate(body.split('\n'), 1):
        m = BRITISH.search(line)
        if m:
            e(n, 'British spelling: %s' % m.group(0))
        if re.search(r'(?<![\w$])\$[0-9A-Fa-f]{4,8}\b', line):
            e(n, 'Motorola hex notation; use 0x')

    if not is_article(path):
        return
    if not re.match(r'\[← Home\]\((\.\./)+README\.md\) · \[[^\]]+\]\(README\.md\)$', lines[0]):
        e(1, 'line 1 is not the breadcrumb')
    if len(re.findall(r'^# ', body, re.M)) != 1:
        e(1, 'exactly one level-1 heading is required')
    m = re.search(r'^> \*\*Type\*\*: (\w+)', body, re.M)
    kind = m.group(1) if m else None
    if kind not in TYPES:
        e(1, 'missing or unknown "> **Type**: ..." line')
    if not re.search(r'^> \*\*Applies to\*\*: \S', body, re.M):
        e(1, 'missing "> **Applies to**: ..." line')
    for h in ('Overview', 'References', 'See Also'):
        if not re.search(r'^## %s\b' % h, body, re.M):
            e(1, 'missing section "## %s"' % h)
    have = {
        'mermaid': '```mermaid' in text,
        'pitfalls': bool(re.search(r'^## .*(Pitfall|Troubleshooting)', body, re.M)),
        'code': bool(re.search(r'^```(c|sh|asm)\b', text, re.M)),
        'table': bool(re.search(r'^\|[\s:|-]+\|$', body, re.M)),
    }
    for need in TYPES.get(kind, []):
        if not have[need]:
            e(1, 'type "%s" requires: %s' % (kind, need))
    tags = len(TAG.findall(body))
    if tags < 5:
        e(1, 'only %d evidence tags' % tags)
    for n, line in enumerate(body.split('\n'), 1):
        if PLACEHOLDER.search(re.sub(r'`[^`]*`', '', line)):
            e(n, 'placeholder text')
    internal = {os.path.basename(t.split('#')[0]) for _, t in links(path, text)
                if not t.startswith('http') and t.split('#')[0].endswith('.md')} - {'README.md'}
    if len(internal) < 2:
        e(1, 'fewer than 2 links to other articles')
    index = os.path.join(os.path.dirname(path), 'README.md')
    if not os.path.exists(index) or '(%s)' % os.path.basename(path) not in read(index):
        e(1, 'not listed in the section README')
    if '(%s)' % rel(path) not in read(os.path.join(ROOT, 'README.md')):
        e(1, 'not listed in the root README')
    if len(lines) > 650:
        warn.append('%s: %d lines, consider splitting' % (where, len(lines)))


def main():
    files, err, warn = targets(sys.argv[1:]), [], []
    for p in files:
        check(p, err, warn)
    finish('lint', len(files), err, warn)


if __name__ == '__main__':
    main()
