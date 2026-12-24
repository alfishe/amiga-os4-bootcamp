#!/usr/bin/env python3
"""Gate 4: every complete C example compiles with ppc-amigaos-gcc.

    python3 tools/kb_compile.py [--log] [FILE|DIR ...]

Checks blocks whose info string is "c", or "c inc=DIR" to add the subdirectory
DIR of the include paths (MiniGL and GL4ES both have GL/gl.h); DIR is looked up
in the configured directories and then in the SDK of the image.  "c fragment" and "c sdk=..."
are skipped.  All blocks go through one container run (docker), compiled in
parallel against OS4_INCLUDE and W3DN_INCLUDE.  Compile only, no link: linking
depends on the C library chosen.  Warnings are shown with --log.
"""
import os
import re
import subprocess
import sys
import tempfile

from kb_common import blocks, config, finish, read, rel, targets

DEFAULT_IMAGE = 'walkero/amigagccondocker:os4-gcc11'
# "c inc=DIR" also looks in the image's own SDK, after the configured directories.
IMAGE_SDK = '/opt/ppc-amigaos/ppc-amigaos/SDK/local'
IMAGE_INCLUDE = (IMAGE_SDK + '/common/include', IMAGE_SDK + '/clib4/include')


def main():
    argv = sys.argv[1:]
    log = '--log' in argv
    cfg = config()
    image = cfg.get('OS4_IMAGE', DEFAULT_IMAGE)
    units = []
    for p in targets([a for a in argv if a != '--log']):
        for info, n, lines in blocks(read(p)):
            m = re.fullmatch(r'c(?: inc=(\w+))?', info)
            if m:
                units.append(('%s:%d' % (rel(p), n), '\n'.join(lines) + '\n', m.group(1)))
    if not units:
        finish('compile', 0, [])
    incs = [d for k in ('W3DN_INCLUDE', 'OS4_INCLUDE', 'EXTRA_INCLUDE')
            for d in cfg.get(k, '').split(':') if d and os.path.isdir(d)]
    try:
        up = subprocess.run(['docker', 'image', 'inspect', image], capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        up = None
    if up is None or up.returncode:
        print('compile: SKIPPED, docker or the image %s is not available' % image)
        sys.exit(2)
    err, warn = [], []
    with tempfile.TemporaryDirectory(dir=cfg.get('TMP') or None) as d:
        for i, (_, src, sub) in enumerate(units):
            with open(os.path.join(d, '%d.c' % i), 'w', encoding='utf-8') as f:
                f.write(src)
            with open(os.path.join(d, '%d.c.opt' % i), 'w') as f:
                if sub:                                  # GL/ headers exist in several flavors
                    f.write(' '.join(['-isystem /inc%d/%s' % (j, sub) for j, x in enumerate(incs)
                                      if os.path.isdir(os.path.join(x, sub))] +
                                     ['-isystem %s/%s' % (x, sub) for x in IMAGE_INCLUDE]))
        vols, flags = ['-v', d + ':/kb'], ''
        for i, inc in enumerate(incs):
            vols += ['-v', '%s:/inc%d:ro' % (inc, i)]
            flags += ' -isystem /inc%d' % i
        cmd = ('cd /kb && ls *.c | xargs -P 4 -I{} sh -c '
               '"ppc-amigaos-gcc -mcrt=newlib -std=gnu99 -Wall -Wextra -Wno-unused-parameter'
               ' -O1%s @{}.opt -c {} -o /dev/null 2>{}.log || touch {}.bad"' % flags)
        r = subprocess.run(['docker', 'run', '--rm', '--network', 'none'] + vols + [image, 'sh', '-c', cmd],
                           capture_output=True, text=True, timeout=300)
        logs = [os.path.join(d, '%d.c.log' % i) for i in range(len(units))]
        if not all(os.path.exists(f) for f in logs):
            sys.exit('compile: the container run failed: %s' % (r.stderr or r.stdout)[-500:])
        for i, (where, _, _) in enumerate(units):
            text = read(logs[i]).strip()
            bad = os.path.exists(os.path.join(d, '%d.c.bad' % i))
            text = re.sub(r'^%d\.c' % i, '  block', text, flags=re.M)
            if bad:
                first = [t for t in text.split('\n') if 'error' in t][:4] or text.split('\n')[:4]
                err.append('%s: %s' % (where, '\n        '.join(first)))
            elif text:
                warn.append('%s: compiler warnings%s' % (where, '\n' + text if log else ' (--log)'))
    finish('compile', len(units), err, warn)


if __name__ == '__main__':
    main()
