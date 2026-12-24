#!/usr/bin/env python3
"""A second implementation of HB03, written separately from the Rust core to find mistakes in either.

usage: tests/second.py run PROGRAM.hb [INPUT...]     (HUMBOLDT_TRACE=1 prints each instruction)
       tests/second.py compare HOST [COUNT] [SEED]"""
import os, struct, subprocess, sys

TYPE, RANGE, ZERO, OVERFLOW, STEPS, MEMORY, DEPTH, HOST, OUTPUT, FIXED, MESSAGE = range(32, 43)


class Stop(Exception): pass


def width(b):
    if b in (1, 2, 255) or 0x10 <= b < 0x20: return 1
    if b == 3 or 0x20 <= b < 0x30 or 0x50 <= b < 0x60 or 0x80 <= b < 0x89: return 2
    if 0x30 <= b < 0x50 or 0x90 <= b < 0xad or 0xb0 <= b < 0xc8 or 0xd0 <= b < 0xd5 or 0xe0 <= b < 0xf0: return 3
    if 0x60 <= b < 0x70: return 4
    if 0x70 <= b < 0x80 or b in (0xf0, 0xf1): return 5
    return 0


def check(f, granted=5):
    """Returns the data items and for each function its start and its blocks, or raises Stop(reason, offset)."""
    if len(f) > 2**18: raise Stop(2, 0)
    if len(f) < 7 or f[:4] != b"HB03": raise Stop(1, 0)
    if f[4] & ~granted: raise Stop(9, 4)
    at, data = 7, []
    for _ in range(f[6]):
        if at + 2 > len(f) or at + 2 + f[at] + 256 * f[at + 1] > len(f): raise Stop(2, at)
        n = f[at] + 256 * f[at + 1]; data.append((at + 2, n)); at += 2 + n
    fns, closed, block = [], True, at
    while True:
        if at >= len(f): raise Stop(5, at)
        b, n = f[at], width(f[at])
        if n == 0: raise Stop(3, at)
        if at + n > len(f): raise Stop(4, at)
        i = f[at:at + n]
        if b == 1:
            if not closed: raise Stop(5, at)
            fns.append((at, [])); block = at
        elif b == 255:
            if not closed or not fns or at + 1 != len(f): raise Stop(5, at)
            break
        elif not fns: raise Stop(5, at)
        elif b == 2: fns[-1][1].append(at); block = at
        elif closed: raise Stop(10, at)
        h = b >> 4
        if (h == 9 or b in (0xa0, 0xa1, 0xa2, 0xa3, 0xa5, 0xa9, 0xaa, 0xab, 0xac)) and i[2] > 15: raise Stop(4, at)
        if b == 0x85 and i[1] > 15 or b in (0x87, 0x88) and i[1] > 31 or b in (0xc4, 0xc5) and i[1] & 15: raise Stop(4, at)
        if b in (0xa6, 0xa7) and i[2] & 15 not in (2, 4, 8, 10, 12): raise Stop(4, at)
        if b == 0xf0:
            if i[1] & 15 > 4: raise Stop(4, at)
            if i[2] > 7 or not f[4] >> i[2] & 1: raise Stop(9, at)
        if h == 5 and i[1] >= f[6]: raise Stop(8, at)
        closed = b == 3 or h == 1 or b in (0x86, 0x88)
        if at + n - block > 256: raise Stop(12, at)
        at += n
    for k, (at, blocks) in enumerate(fns):
        end = fns[k + 1][0] if k + 1 < len(fns) else len(f) - 1
        while at < end:
            b, n = f[at], width(f[at])
            if (b == 3 or b >> 4 in (4, 12, 14)) and f[at + n - 1] >= len(blocks): raise Stop(6, at)
            if b >> 4 in (6, 11) and f[at + 1] >= len(fns) or b == 0xf1 and (f[at + 1] % 16 * 256 + f[at + 2]) >= len(fns): raise Stop(7, at)
            at += n
    return data, fns


class Bytes:
    """Bytes at a place in some store. In `store is None` memory they can change."""
    __slots__ = ("store", "at", "n")
    def __init__(s, store, at, n): s.store, s.at, s.n = store, at, n
class List(Bytes): __slots__ = ()


class Machine:
    def __init__(s, f, inputs, keep=b"", memory=700, depth=6, steps=400, output=4096, power=None, granted=5):
        s.f, s.inputs, s.steps, s.depth, s.power, s.limit = f, inputs, steps, depth, power, output
        s.data, s.fns = check(f, granted); s.mem = bytearray(memory); s.kinds = {}; s.out = bytearray(); s.keep = keep
        s.mem[:len(keep)] = keep; s.top = up(len(keep)); s.trace = os.environ.get("HUMBOLDT_TRACE")
    def spend(s, n):
        if n > s.steps: raise Stop(STEPS)
        s.steps -= n
    def view(s, v): return bytes((s.mem if v.store is None else v.store)[v.at:v.at + v.n])
    def make(s, kind, n):
        s.spend(1)
        if n < 0: raise Stop(RANGE)
        size = max(up(9 * n), 8) if kind is List else up(n)
        if s.top + size > len(s.mem): raise Stop(MEMORY)
        s.spend(size // 16); s.mem[s.top:s.top + size] = bytes(size)
        v = kind(None, s.top, n)
        if kind is List: s.kinds[s.top] = [None] * n
        s.top += size; return v
    def run(s):
        try:
            r = [None] * 16
            for i, d in enumerate(s.inputs[:4]): r[i] = Bytes(d, 0, len(d))
            if s.keep: r[4] = Bytes(None, 0, len(s.keep))
            s.stack = []
            v = s.call(0, r)
            if type(v) in (Bytes, List): s.put(v); v = None
            return ("finished", v, bytes(s.out), s.steps, bytes(s.mem[:len(s.keep)]))
        except Stop as e: return ("stopped", e.args[0], s.at)
    def put(s, v):
        if type(v) not in (int, Bytes): raise Stop(TYPE)
        s.spend(1)
        if type(v) is int:
            if not 0 <= v < 256: raise Stop(RANGE)
            b = bytes([v])
        else: b = s.view(v); s.spend(v.n // 16)
        if len(s.out) + len(b) >= s.limit: raise Stop(OUTPUT)
        s.out += b
    def same(s, a, b):
        if a is None or b is None: raise Stop(TYPE)
        if type(a) is Bytes and type(b) is Bytes:
            s.spend(1)
            if a.n != b.n: return 0
            x, y = s.view(a), s.view(b)
            k = next((i for i in range(a.n) if x[i] != y[i]), a.n); s.spend(k // 16); return int(k == a.n)
        if type(a) is List and type(b) is List: return int(a.at == b.at)
        return int(type(a) is int and type(b) is int and a == b)
    def call(s, k, r):
        start, blocks = s.fns[k]
        s.at = start; s.spend(1)
        if len(s.stack) >= s.depth: raise Stop(DEPTH)
        s.stack.append(s.top)
        f, at = s.f, start + 1
        def num(i):
            if type(r[i]) is not int: raise Stop(TYPE)
            return r[i]
        def obj(i, *k):
            if type(r[i]) not in (k or (Bytes,)): raise Stop(TYPE)
            return r[i]
        def inside(n, i, w):
            if i < 0 or i + w > n: raise Stop(RANGE)
        def own(v):
            if v.store is not None: raise Stop(FIXED)
        def fits(v):
            if not -2**63 <= v < 2**63: raise Stop(OVERFLOW)
            return v
        signed = lambda v: (v & 2**64 - 1 ^ 1 << 63) - (1 << 63)
        while True:
            s.at = at; b = f[at]; n = width(b); i = f[at:at + n]; h, q = b >> 4, b & 15; at += n
            a = i[1] if n > 1 else 0; x, y = a >> 4, a & 15; c = i[2] if n > 2 else 0; go = None
            if s.trace: print(s.at, i.hex(" "), [v if type(v) is int or v is None else f"{type(v).__name__[0]}{v.at}:{v.n}" for v in r])
            if b == 2: s.spend(1)
            elif b == 3: go = a
            elif h == 1 or b == 0x86:
                v, base = (r[q] if h == 1 else a - 256 if a > 127 else a), s.stack[-1]
                if type(v) in (Bytes, List):
                    s.spend(1)
                    if v.store is None and v.at >= base:
                        if type(v) is Bytes:
                            if v.at != base: s.spend(v.n // 16); s.mem[base:base + v.n] = s.view(v); v = Bytes(None, base, v.n)
                            s.top = base + up(v.n)
                    else: s.top = base
                else: s.top = base
                s.stack.pop(); return v
            elif h == 2: r[q] = a - 256 if a > 127 else a
            elif h == 3: r[q] = int.from_bytes(i[1:], "little", signed=True)
            elif h == 5: r[q] = Bytes(f, *s.data[a])
            elif b in (0x85, 0x87, 0x88):
                if x and type(r[y]) in (int, Bytes): s.out.clear()
                s.put(r[y])
                if b == 0x88: raise Stop(MESSAGE)
            elif h == 7: r[q] = int.from_bytes(i[1:], "little", signed=True)
            elif b == 0x80: r[x] = r[y]
            elif b == 0x81: r[x] = obj(y, Bytes, List).n
            elif b in (0x82, 0x83): r[x] = s.make(List if b & 1 else Bytes, num(y))
            elif b == 0x84: r[x] = [type(None), int, Bytes, List].index(type(r[y]))
            elif b == 0x9f: r[x] = s.same(r[y], r[c])
            elif b in (0xa9, 0xaa, 0xab, 0xac):
                u, v = num(y) % 2**64, num(c) % 2**64; r[x] = signed({0xa9: u + v, 0xaa: u * v, 0xab: u * v >> 64, 0xac: int(u < v)}[b] % 2**64)
            elif h == 9:
                u, v = num(y), num(c); m = 2**32 - 1
                if q in (3, 4):
                    if v == 0: raise Stop(ZERO)
                    d = abs(u) // abs(v) * (1 if (u < 0) == (v < 0) else -1); fits(d); r[x] = d if q == 3 else u - d * v
                else:
                    r[x] = [lambda: fits(u + v), lambda: fits(u - v), lambda: fits(u * v), None, None, lambda: u & v, lambda: u | v, lambda: u ^ v,
                            lambda: signed(u << (v & 63)), lambda: signed((u & 2**64 - 1) >> (v & 63)), lambda: u >> (v & 63),
                            lambda: ((u & m) >> (v & 31) | (u & m) << (32 - (v & 31))) & m, lambda: u + v & m, lambda: u * v & m, lambda: int(u < v)][q]()
            elif b in (0xa0, 0xa8):
                o, j = obj(y, Bytes, List), c if b == 0xa8 else num(c); inside(o.n, j, 1)
                r[x] = s.kinds[o.at][j] if type(o) is List else s.view(Bytes(o.store, o.at + j, 1))[0]
            elif b == 0xa1:
                o, j = obj(x, Bytes, List), num(y); v = r[c]
                if type(o) is Bytes: num(c); own(o)
                inside(o.n, j, 1)
                if type(o) is Bytes:
                    if not 0 <= v < 256: raise Stop(RANGE)
                    s.mem[o.at + j] = v
                else:
                    if type(v) in (Bytes, List) and v.store is None and v.at > o.at:
                        first = s.top
                        for z in reversed(range(len(s.stack))):
                            s.spend(1)
                            if s.stack[z] <= o.at: break
                            if s.stack[z] <= v.at: s.stack[z] = first
                            else: first = s.stack[z]
                    s.kinds[o.at][j] = v
            elif b in (0xa2, 0xa3):
                o, v = obj(y), num(c); j = num(x) if b == 0xa3 else 0; s.spend(1); inside(o.n, j, 0)
                if not 0 <= v < 256: raise Stop(RANGE)
                d = s.view(o)
                if b == 0xa2: s.spend(o.n // 16); r[x] = d.count(v)
                else:
                    k = d.find(v, j); k = o.n if k < 0 else k; s.spend((k - j) // 16); r[x] = k
            elif b == 0xa4:
                o, j, k = obj(y), num(c >> 4), num(c & 15); inside(o.n, k, 0); inside(k, j, 0); r[x] = Bytes(o.store, o.at + j, k - j)
            elif b == 0xa5:
                o, j, v = obj(x), num(y), obj(c); s.spend(1); own(o); inside(o.n, j, v.n); s.spend(v.n // 16); s.mem[o.at + j:o.at + j + v.n] = s.view(v)
            elif b == 0xa6:
                o, j = obj(y), num(c >> 4); w = c & 7 or 8; inside(o.n, j, w)
                r[x] = signed(int.from_bytes(s.view(Bytes(o.store, o.at + j, w)), "big" if c & 15 > 8 else "little"))
            elif b == 0xa7:
                o, j, v = obj(x), num(y), num(c >> 4); own(o); w = c & 7 or 8; inside(o.n, j, w)
                s.mem[o.at + j:o.at + j + w] = (v & (1 << 8 * w) - 1).to_bytes(w, "big" if c & 15 > 8 else "little")
            elif h in (6, 11) or b == 0xf1:
                g, to, args = (y << 8 | c, x, i[3:]) if h == 15 else (a, q, i[2:])
                back = s.at; v = s.call(g, [r[k] for z in args for k in (z >> 4, z & 15)] + [None] * (16 - 2 * len(args))); r[to] = v; s.at = back
            elif b in (0xc0, 0xc1):
                if num(x) < num(y) + (b & 1): go = c
            elif b in (0xc6, 0xc7):
                if (num(x) < y) == (b == 0xc6): go = c
            elif b in (0xc4, 0xc5):
                if (num(x) == 0) == (b == 0xc4): go = c
            elif h == 12:
                if s.same(r[x], r[y]) == (b == 0xc2): go = c
            elif h == 13:
                v = num(y)
                r[x] = [lambda: fits(v + (c - 256 if c > 127 else c)), lambda: v & c, lambda: signed(v << (c & 63)), lambda: signed((v & 2**64 - 1) >> (c & 63)), lambda: fits(v * c)][q]()
            elif h in (4, 14):
                if r[q] is None: raise Stop(TYPE)
                if (type(r[q]) is int and r[q] == a) == (h == 14): go = c
            else:
                args = ([r[k] for z in i[3:] for k in (z >> 4, z & 15)][:y] + [None] * 4)[:4]
                if any(type(v) is List for v in args): raise Stop(TYPE)
                s.spend(1 + sum(v.n for v in args if type(v) is Bytes) // 16); v = args[0]
                # The powers of the tests: add the number of the power, or copy bytes.
                if type(v) is int:
                    if v + c >= 2**63: raise Stop(HOST)
                    r[x] = v + c
                elif v is None: r[x] = None
                else:
                    if s.top + v.n > len(s.mem): raise Stop(HOST)
                    if s.top + up(v.n) > len(s.mem): raise Stop(MEMORY)
                    s.mem[s.top:s.top + v.n] = s.view(v); r[x] = Bytes(None, s.top, v.n); s.top += up(v.n); s.spend(v.n // 16)
            if go is not None: at = blocks[go]


def up(n): return (n + 7) & ~7


if __name__ == "__main__":
    sys.setrecursionlimit(20000)
    if sys.argv[1:2] == ["run"]:
        f = open(sys.argv[2], "rb").read()
        r = Machine(f, [open(p, "rb").read() for p in sys.argv[3:]], b"\0" * f[5], 1 << 26, 1000, 1 << 40, 1 << 30, granted=255).run()
        if r[0] == "finished":
            sys.stdout.buffer.write(r[2] + (b'%d\n' % r[1] if r[1] is not None else b'')); print(2**40 - r[3], "steps", file=sys.stderr)
        else: sys.exit(f"stopped at {r[2]}: reason {r[1]}")
    elif sys.argv[1:2] == ["compare"]:
        # The host writes random programs and what the Rust core does with them, one per line. A comparison
        # counts only if the host wrote as many as it was asked for, and ended well.
        count, seed = int((sys.argv[3:] or ["20000"])[0]), (sys.argv[4:] or ["1"])[0]
        p = subprocess.Popen([sys.argv[2], "random", str(count), seed], stdout=subprocess.PIPE, text=True); n = 0; tally = {}
        for l in p.stdout:
            h, theirs = l.rstrip("\n").split(" ", 1); f = bytes.fromhex(h)
            try:
                m = Machine(f, [b'an input, (with) "marks"\n'], b"\1" * f[5] if len(f) > 5 else b""); r = m.run()
                mine = f"finished {r[1]} {r[2].hex() or '-'} {r[3]} {r[4].hex() or '-'}" if r[0] == "finished" else f"stopped {r[1]} {r[2]} {m.out.hex() or '-'}"
            except Stop as e: mine = f"refused {e.args[0]} {e.args[1]}"
            if mine != theirs: sys.exit(f"DIFFERENT after {n}\n{h}\nsecond {mine}\nfirst  {theirs}")
            n += 1; k = " ".join(mine.split()[:2]) if mine[0] != "f" else "finished"; tally[k] = tally.get(k, 0) + 1
        if p.wait() or n != count or count < 1: sys.exit(f"not a comparison: the host wrote {n} of {count} programs and ended with {p.returncode}")
        print(n, "programs, no difference:", tally)
    else: sys.exit(__doc__)
