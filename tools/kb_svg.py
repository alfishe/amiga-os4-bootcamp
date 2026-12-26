#!/usr/bin/env python3
"""Gate 3b: illustrations in NN_section/assets/*.svg.

    python3 tools/kb_svg.py [--png DIR] [FILE.svg|FILE.md|DIR ...]

Checks each file: well-formed, self-contained, title and description, palette,
readable text, text inside the canvas and its box, no text over other text.
Checks each <img> in the articles: file, width, alternative text; and that no
illustration is unused.  --png DIR renders the files with rsvg-convert, to be
looked at.  Text widths are computed for a monospace font (0.602 em).
"""
import glob
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

from kb_common import ROOT, all_docs, finish, read, rel

NS = '{http://www.w3.org/2000/svg}'
PALETTE = set('''#1e1e2e #313244 #45475a #585b70 #6c7086 #7f849c #9399b2 #a6adc8 #bac2de #cdd6f4
 #f9e2af #a6e3a1 #f38ba8 #89b4fa #89dceb #cba6f7 #fab387 #94e2d5 #11111b #181825 none'''.split())
ALLOWED = {'svg', 'title', 'desc', 'defs', 'marker', 'g', 'rect', 'line', 'polyline', 'polygon', 'path',
           'circle', 'ellipse', 'text', 'tspan', 'clipPath', 'pattern', 'use'}
PRIVATE = re.compile(r'/Users/|/Volumes/|/home/\w|/private/tmp|\b(?:172\.(?:1[6-9]|2\d|3[01])|192\.168)\.')
IMG = re.compile(r'<img\s[^>]*>')
MIN_FONT, MAX_WIDTH, EM = 11, 1000, 0.602


def num(v, d=0.0):
    m = re.match(r'\s*(-?[\d.]+)', v or '')
    return float(m.group(1)) if m else d


def walk(el, st, texts, rects, err):
    tag = el.tag.replace(NS, '')
    if tag not in ALLOWED:
        err.append('element <%s> is not allowed' % tag)
        return
    st = dict(st)
    for k in ('font-size', 'text-anchor', 'font-weight'):
        if el.get(k):
            st[k] = el.get(k)
    for k in ('fill', 'stroke'):
        v = (el.get(k) or '').lower()
        if v and v not in PALETTE and not v.startswith('url(#'):
            err.append('%s="%s" is not in the palette' % (k, v))
    for k, v in el.attrib.items():
        if k.endswith('href') and not v.startswith('#'):
            err.append('external reference %s' % v[:60])
        if k == 'style' or k.startswith('on'):
            err.append('attribute %s: use presentation attributes' % k)
    t = el.get('transform')
    if t:
        m = re.fullmatch(r'\s*translate\(\s*(-?[\d.]+)(?:[\s,]+(-?[\d.]+))?\s*\)\s*', t)
        if m:
            st['x'], st['y'] = st['x'] + float(m[1]), st['y'] + float(m[2] or 0)
        elif re.match(r'\s*rotate', t):
            st['rot'] = True
        else:
            err.append('transform "%s": only translate and rotate' % t[:40])
    if tag in ('defs', 'marker', 'clipPath', 'pattern'):
        return
    if tag == 'rect':
        rects.append((st['x'] + num(el.get('x')), st['y'] + num(el.get('y')), num(el.get('width')), num(el.get('height'))))
    if tag == 'text':
        x, y = num(el.get('x')), num(el.get('y'))
        spans = [(x, y, el.text or '', st)]
        for s in el:
            sx = num(s.get('x'), spans[-1][0] if s.get('x') is None else 0)
            sy = num(s.get('y'), spans[-1][1]) + num(s.get('dy'))
            sst = dict(st, **{k: s.get(k) for k in ('font-size', 'text-anchor') if s.get(k)})
            if s.get('x') is None and s.get('dy') is None and s.get('y') is None:   # continues the line
                px, py, pt, pst = spans[-1]
                spans[-1] = (px, py, pt + (s.text or '') + (s.tail or ''), pst)
            else:
                spans.append((sx, sy, (s.text or '') + (s.tail or ''), sst))
        for sx, sy, txt, sst in spans:
            txt = ' '.join(txt.split())
            if not txt:
                continue
            fs = num(sst.get('font-size'), 12)
            if fs < MIN_FONT:
                err.append('font size %g below %d: "%s"' % (fs, MIN_FONT, txt[:40]))
            if st.get('rot'):
                continue
            w, a = len(txt) * fs * EM, sst.get('text-anchor', 'start')
            left = st['x'] + sx - (w / 2 if a == 'middle' else w if a == 'end' else 0)
            texts.append((left, st['y'] + sy - fs * 0.75, w, fs * 0.95, txt))
        return
    for c in el:
        walk(c, st, texts, rects, err)


def check(path):
    err = []
    src = read(path)
    if len(src) > 60000:
        err.append('larger than 60 kB')
    if PRIVATE.search(src):
        err.append('private data')
    if re.search(r'<!DOCTYPE|<!ENTITY|@import|data:', src):
        err.append('DOCTYPE, entity, import or data URI')
        return err
    try:
        root = ET.fromstring(src)
    except ET.ParseError as x:
        return ['not well-formed: %s' % x]
    vb = [float(v) for v in re.split(r'[\s,]+', (root.get('viewBox') or '').strip()) if v]
    if len(vb) != 4 or vb[0] or vb[1]:
        return ['viewBox "0 0 W H" is missing']
    if vb[2] > MAX_WIDTH:
        err.append('wider than %d' % MAX_WIDTH)
    for t in ('title', 'desc'):
        n = root.find(NS + t)
        if n is None or not (n.text or '').strip():
            err.append('<%s> is missing' % t)
    if 'monospace' not in (root.get('font-family') or ''):
        err.append('font-family of the root must end in monospace')
    texts, rects = [], []
    walk(root, {'x': 0.0, 'y': 0.0}, texts, rects, err)
    for x, y, w, h, t in texts:
        if x < 2 or y < 2 or x + w > vb[2] - 2 or y + h > vb[3] - 2:
            err.append('text leaves the canvas: "%s"' % t[:50])
            continue
        cx, cy = x + w / 2, y + h / 2
        box = [r for r in rects if r[0] <= cx <= r[0] + r[2] and r[1] <= cy <= r[1] + r[3]]
        if box:
            r = min(box, key=lambda r: r[2] * r[3])
            if x < r[0] or x + w > r[0] + r[2] or y < r[1] - 1 or y + h > r[1] + r[3] + 1:
                err.append('text leaves its box: "%s"' % t[:50])
    for i, a in enumerate(texts):
        for b in texts[i + 1:]:
            if min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]) > 1 and min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]) > 1:
                err.append('text over text: "%s" and "%s"' % (a[4][:30], b[4][:30]))
    return err


def main():
    argv, png = sys.argv[1:], None
    if '--png' in argv:
        i = argv.index('--png')
        png = os.path.abspath(argv[i + 1])
        os.makedirs(png, exist_ok=True)
        del argv[i:i + 2]
    every = sorted(glob.glob(os.path.join(ROOT, '[0-9][0-9]_*', '**', 'assets', '*.svg'), recursive=True))
    err, used = [], {}
    for p in all_docs():
        for n, line in enumerate(read(p).split('\n'), 1):
            for tag in IMG.findall(re.sub(r'`[^`]*`', '', line)):
                src = re.search(r'src="([^"]+)"', tag)
                f = os.path.normpath(os.path.join(os.path.dirname(p), src.group(1))) if src else ''
                used.setdefault(f, []).append(p)
                where = '%s:%d' % (rel(p), n)
                if not os.path.exists(f):
                    err.append('%s: image not found' % where)
                if not re.search(r'width="\d+"', tag):
                    err.append('%s: <img> without width' % where)
                alt = re.search(r'alt="([^"]*)"', tag)
                if not alt or len(alt.group(1)) < 20:
                    err.append('%s: <img> needs an alternative text that says what the picture shows' % where)
    todo = every
    if argv:
        named = {os.path.abspath(a) for a in argv}
        todo = [s for s in every if s in named or any(p in named for p in used.get(s, []))
                or any(s.startswith(d + os.sep) for d in named)]
    for s in todo:
        err += ['%s: %s' % (rel(s), x) for x in check(s)]
        if s not in used:
            err.append('%s: not used by any article' % rel(s))
        if png:
            if not shutil.which('rsvg-convert'):
                sys.exit('rsvg-convert not found (librsvg)')
            subprocess.run(['rsvg-convert', '-z', '1.5', s, '-o',
                            os.path.join(png, rel(s).replace('/', '_')[:-4] + '.png')], check=True)
    finish('svg', len(todo), err)


main()
