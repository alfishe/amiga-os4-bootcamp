#!/usr/bin/env python3
"""Read AmigaOS 4 system lists out of a running QEMU guest.

    tools/os4probe.py SOCK [libraries|devices|resources|ports|semaphores|
                            residents|memory|tasks|interfaces|all]

SOCK is a QEMU human-monitor unix socket.  The guest is paused while memory is
read and resumed afterwards if it was running.  Nothing is written to the guest.

Supported guest: AmigaOS 4.1 FE on the emulated AmigaOne X5000 (exec 53.x).
Two facts are specific to that target:
  * ExecBase is stored at physical address 4;
  * the kernel keeps a flat software page table at physical 0x01000000, one
    8-byte entry per 4 KiB page; word 0 = physical page | flags, flags 0 =
    unmapped.
All structure offsets follow the public SDK headers (2-byte packing).
"""
import os
import re
import socket
import struct
import sys
import tempfile

PT_PA, PT_SIZE = 0x01000000, 0x800000

# struct ExecBase offsets, exec/execbase.h (pack 2)
EB = {'ResModules': 300, 'MemList': 322, 'ResourceList': 336, 'DeviceList': 350,
      'LibList': 378, 'PortList': 392, 'TaskReady': 406, 'TaskWait': 420,
      'SemaphoreList': 532, 'ThisTask': 276}
STATE = {0: 'invalid', 1: 'added', 2: 'running', 3: 'ready', 4: 'waiting',
         5: 'except', 6: 'removed', 7: 'crashed', 8: 'suspended'}


class Guest:
    def __init__(self, path):
        self.s = socket.socket(socket.AF_UNIX)
        self.s.connect(path)
        self.s.settimeout(20)
        self.dir = os.path.dirname(os.path.abspath(path))
        self._until_prompt()
        self.was_running = 'running' in self.cmd('info status')
        self.cmd('stop')
        self.pt = self.raw(PT_PA, PT_SIZE)

    def close(self):
        if self.was_running:
            self.cmd('cont')
        self.s.close()

    def _until_prompt(self):
        out = b''
        while not out.rstrip().endswith(b'(qemu)'):
            chunk = self.s.recv(65536)
            if not chunk:
                raise IOError('monitor closed')
            out += chunk
        return out.decode(errors='replace')

    def cmd(self, c):
        self.s.sendall(c.encode() + b'\n')
        return self._until_prompt()

    def raw(self, pa, n):
        fd, fn = tempfile.mkstemp(prefix='.os4probe-', dir=self.dir)
        os.close(fd)
        try:
            self.cmd('pmemsave 0x%x %d "%s"' % (pa, n, fn))
            with open(fn, 'rb') as f:
                data = f.read()
        finally:
            os.unlink(fn)
        if len(data) != n:
            raise IOError('short read at physical 0x%x' % pa)
        return data

    def read(self, ea, n):
        out = b''
        while n:
            step = min(n, 0x1000 - (ea & 0xFFF))
            w, w1 = struct.unpack_from('>II', self.pt, (ea >> 12) * 8)
            if w1 & 1 or not w & 0xFFF:        # word 1: bit 0 = invalid, top 4 bits = PA[35:32]
                raise IOError('0x%08x is not mapped' % ea)
            out += self.raw((w1 >> 28) << 32 | (w & 0xFFFFF000) | (ea & 0xFFF), step)
            ea, n = ea + step, n - step
        return out

    def u32(self, ea):
        return struct.unpack('>I', self.read(ea, 4))[0]

    def text(self, ea, n=80):
        if not ea:
            return ''
        try:
            n = min(n, 0x1000 - (ea & 0xFFF)) if n <= 0x1000 else n
            s = self.read(ea, n)
        except IOError:
            return '?'
        s = s.split(b'\0')[0].decode('latin-1')
        return re.sub(r'[^\x20-\x7e]', ' ', s).strip()

    def nodes(self, head, size):
        """Yield (address, bytes) for each node of an Exec list."""
        node, seen = self.u32(head), set()
        while node and node not in seen:
            seen.add(node)
            b = self.read(node, size)
            succ = struct.unpack_from('>I', b)[0]
            if succ == 0:
                return
            yield node, b
            node = succ


def name(g, b):
    return g.text(struct.unpack_from('>I', b, 10)[0]) or '(unnamed)'


def interfaces(g, base, pos):
    """[(name, version, function-pointer bytes)] from the ExtendedLibrary."""
    out = []
    try:
        head = base + pos + 12          # struct List Interfaces
        for _, d in g.nodes(head, 60):  # struct InterfaceData
            ver, psize = struct.unpack_from('>I', d, 24)[0], struct.unpack_from('>I', d, 36)[0]
            out.append((name(g, d), ver, psize))
    except IOError:
        pass
    return out


def show_libs(g, eb, which, with_if=False):
    print('== %s' % which)
    for a, b in g.nodes(eb + EB[which], 34):
        flags, abi, neg, pos, ver, rev = struct.unpack_from('>BBHHHH', b, 14)
        ids = g.text(struct.unpack_from('>I', b, 24)[0])
        opens = struct.unpack_from('>H', b, 32)[0]
        print('%08x  %-32s %3d.%-4d open=%-4d flags=%02x abi=%d  %s'
              % (a, name(g, b), ver, rev, opens, flags, abi, ids))
        if with_if and abi != 1:        # an interface may still come from LIBS:<name>.l.<interface>
            print('            interfaces not listed: 68k ABI library')
        if with_if and abi == 1:
            for n, v, p in interfaces(g, a, pos):
                print('            interface %-20s v%d  %d bytes' % (n, v, p))


def show_named(g, eb, which, size=14):
    print('== %s' % which)
    for a, b in g.nodes(eb + EB[which], size):
        print('%08x  pri=%-4d %s' % (a, struct.unpack_from('>b', b, 9)[0], name(g, b)))


def show_memory(g, eb):
    print('== MemList')
    for a, b in g.nodes(eb + EB['MemList'], 32):
        attr = struct.unpack_from('>H', b, 14)[0]
        lo, up, free = struct.unpack_from('>III', b, 20)
        print('%08x  pri=%-4d attr=%04x %08x-%08x free=%-10d %s'
              % (a, struct.unpack_from('>b', b, 9)[0], attr, lo, up, free, name(g, b)))


def show_tasks(g, eb):
    print('== Tasks')
    rows = [(g.u32(eb + EB['ThisTask']), None)]
    for q in ('TaskReady', 'TaskWait'):
        rows += list(g.nodes(eb + EB[q], 66))
    for a, b in rows:
        b = b or g.read(a, 66)
        print('%08x  pri=%-4d %-8s %-9s %s' % (
            a, struct.unpack_from('>b', b, 9)[0],
            {1: 'task', 13: 'process'}.get(b[8], str(b[8])),
            STATE.get(b[15], str(b[15])), name(g, b)))


def show_residents(g, eb):
    print('== ResModules (order of the resident array)')
    p, n = g.u32(eb + EB['ResModules']), 0
    while n < 400:
        rt = g.u32(p)
        p += 4
        if rt == 0:
            break
        if rt & 0x80000000:
            p = rt & 0x7FFFFFFF
            continue
        b = g.read(rt, 26)
        fl, ver, typ, pri = struct.unpack_from('>BBBb', b, 10)
        nm, ids = struct.unpack_from('>II', b, 14)
        print('%08x  pri=%-4d flags=%02x type=%-3d v%-3d %-28s %s'
              % (rt, pri, fl, typ, ver, g.text(nm), g.text(ids)))
        n += 1


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    what = sys.argv[2] if len(sys.argv) > 2 else 'all'
    g = Guest(sys.argv[1])
    try:
        eb = struct.unpack('>I', g.raw(4, 4))[0]
        ver, rev = struct.unpack('>HH', g.read(eb + 20, 4))
        print('ExecBase %08x  exec %d.%d' % (eb, ver, rev))
        jobs = {
            'libraries': lambda: show_libs(g, eb, 'LibList'),
            'interfaces': lambda: show_libs(g, eb, 'LibList', True),
            'devices': lambda: show_libs(g, eb, 'DeviceList'),
            'resources': lambda: show_named(g, eb, 'ResourceList'),
            'ports': lambda: show_named(g, eb, 'PortList'),
            'semaphores': lambda: show_named(g, eb, 'SemaphoreList'),
            'memory': lambda: show_memory(g, eb),
            'tasks': lambda: show_tasks(g, eb),
            'residents': lambda: show_residents(g, eb),
        }
        for key, job in jobs.items():
            if what == key or (what == 'all' and key != 'libraries'):
                try:
                    job()
                except IOError as e:
                    print('!! %s: %s' % (key, e))
    finally:
        g.close()


if __name__ == '__main__':
    main()
