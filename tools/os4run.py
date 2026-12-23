#!/usr/bin/env python3
"""Compile a C file (or take a binary) and run it inside an AmigaOS 4 guest.

    tools/os4run.py serve QUEUE [PORT]           host side server, 127.0.0.1 only
    tools/os4run.py run QUEUE FILE [ARGS...]     queue FILE.c or a binary, print its output

The guest runs a small poller once (Python 2.5 of AmigaOS is enough):

    python -c "import urllib;exec(urllib.urlopen('http://10.0.2.2:8767/agent').read())"

10.0.2.2 is the host as seen through QEMU user networking.  Jobs run one after
the other, each in its own background process.  After 20 s without an end the
poller reports what the program wrote so far and goes on with the next job, so
a crashed program (suspended behind the Grim Reaper) does not block the queue.
OS4RUN_TIMEOUT sets how long "run" waits for the output (default 40 s).
OS4RUN_CFLAGS replaces the optimization flags of a .c file (default "-O1"), for
example "-O2 -maltivec -mabi=altivec".
"""
import http.server
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

from kb_common import config

IMAGE = os.environ.get('OS4_IMAGE', 'walkero/amigagccondocker:os4-gcc11')

AGENT = r'''
import urllib, os, time
U = 'http://10.0.2.2:%(port)d/'
LIMIT = %(limit)d
def slurp(name):
    try:
        f = open(name, 'rb')
        d = f.read()
        f.close()
        return d
    except IOError:
        return ''
print 'os4run agent ready'
while 1:
    try:
        j = urllib.urlopen(U + 'next').read()
    except IOError:
        j = ''
    if not j:
        time.sleep(1)
        continue
    n, a = (j.split('\n', 1) + [''])[:2]
    b = 'RAM:j' + n
    f = open(b, 'wb')
    f.write(urllib.urlopen(U + 'exe/' + n).read())
    f.close()
    f = open(b + '.s', 'w')
    f.write('FailAt 9999\n%%s >%%s.out %%s\nEcho >%%s.end "rc=$RC"\n' %% (b, b, a, b))
    f.close()
    os.system('Protect ' + b + ' rwed')
    os.system('Run <NIL: >NIL: Execute ' + b + '.s')
    t = 0
    while t < LIMIT and not os.path.exists(b + '.end'):
        time.sleep(0.5)
        t = t + 0.5
    o = slurp(b + '.out')
    if not os.path.exists(b + '.end'):
        o = o + '\n[os4run] no end after %%d s: crashed or still running\n' %% LIMIT
    else:
        for x in ('', '.s', '.out', '.end'):
            try:
                os.remove(b + x)
            except OSError:
                pass
    urllib.urlopen(U + 'out/' + n, o or '(no output)\n').read()
'''


def serve(queue, port):
    os.makedirs(queue, exist_ok=True)

    class H(http.server.BaseHTTPRequestHandler):
        def reply(self, data):
            self.send_response(200)
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            part = self.path.strip('/').split('/')
            if part == ['agent']:
                return self.reply((AGENT % {'port': port, 'limit': 20}).encode())
            if part == ['next']:
                with open(os.path.join(queue, 'alive'), 'w'):
                    pass                        # its mtime = last sign of life of the guest
                for j in sorted(f[:-4] for f in os.listdir(queue) if f.endswith('.job')):
                    with open(os.path.join(queue, j + '.job')) as f:
                        args = f.read()
                    os.rename(os.path.join(queue, j + '.job'), os.path.join(queue, j + '.taken'))
                    return self.reply((j + '\n' + args).encode())
                return self.reply(b'')
            if len(part) == 2 and part[0] == 'exe' and part[1].isdigit():
                with open(os.path.join(queue, part[1] + '.exe'), 'rb') as f:
                    return self.reply(f.read())
            self.send_error(404)

        def do_POST(self):
            part = self.path.strip('/').split('/')
            data = self.rfile.read(int(self.headers.get('Content-Length', 0)))
            if len(part) == 2 and part[0] == 'out' and part[1].isdigit():
                tmp = os.path.join(queue, part[1] + '.tmp')
                with open(tmp, 'wb') as f:
                    f.write(data)
                os.rename(tmp, os.path.join(queue, part[1] + '.out'))
                return self.reply(b'ok')
            self.send_error(404)

        def log_message(self, *a):
            pass

    http.server.ThreadingHTTPServer(('127.0.0.1', port), H).serve_forever()


def build(src, out):
    with tempfile.TemporaryDirectory(dir=os.path.dirname(out)) as d:
        shutil.copy(src, os.path.join(d, 'x.c'))
        vols, flags = [], ''
        opt = shlex.join(shlex.split(os.environ.get('OS4RUN_CFLAGS', '-O1')))
        cfg = config()
        dirs = [x for k in ('W3DN_INCLUDE', 'EXTRA_INCLUDE') for x in cfg.get(k, '').split(':') if os.path.isdir(x)]
        for i, inc in enumerate(dirs):
            vols += ['-v', '%s:/inc%d:ro' % (inc, i)]
            flags += ' -isystem /inc%d' % i
        r = subprocess.run(['docker', 'run', '--rm', '--network', 'none', '-v', d + ':/x'] + vols + [IMAGE, 'sh', '-c',
                            'cd /x && ppc-amigaos-gcc -mcrt=newlib -std=gnu99 -Wall ' + opt + flags + ' x.c -o x.exe -lauto -lm'],
                           capture_output=True, text=True, timeout=120)
        sys.stderr.write(r.stderr)
        if r.returncode:
            sys.exit('compile failed')
        shutil.copy(os.path.join(d, 'x.exe'), out)


def run(queue, prog, args):
    queue = os.path.abspath(queue)
    ident = str(time.time_ns())
    base = os.path.join(queue, ident)
    if prog.endswith('.c'):
        build(prog, base + '.exe')
    else:
        shutil.copy(prog, base + '.exe')
    with open(base + '.tmpjob', 'w') as f:
        f.write(' '.join(args))
    os.rename(base + '.tmpjob', base + '.job')
    end = time.time() + float(os.environ.get('OS4RUN_TIMEOUT', '40'))
    while time.time() < end:
        if os.path.exists(base + '.out'):
            with open(base + '.out', 'rb') as f:
                sys.stdout.write(f.read().decode('latin-1'))
            return 0
        time.sleep(0.2)
    state = 'started but not finished' if os.path.exists(base + '.taken') else 'never picked up'
    if os.path.exists(base + '.job'):
        os.unlink(base + '.job')
    print('timeout: the job was %s' % state, file=sys.stderr)
    return 1


if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] == 'serve':
        serve(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 8767)
    elif len(sys.argv) >= 4 and sys.argv[1] == 'run':
        sys.exit(run(sys.argv[2], sys.argv[3], sys.argv[4:]))
    else:
        sys.exit(__doc__)
