#!/usr/bin/env python3
"""add64, mul64, high64 and below64 against Python's numbers, which have no greatest one. As machine code and in the
portable machine.

usage: tests/unsigned.py HUMBOLDT [HH] [COUNT] [SEED]        HH is target/release/hh. Without it only machine code runs

Every pair of numbers near an edge, and COUNT more of every length. The numbers lie in registers of the machine, in memory
or in the text, and a result takes the place of an operand. Then numbers of 64 to 1024 bits, made of these four."""
import random, struct
from common import *
HH = os.path.abspath(sys.argv[2]) if ''.join(sys.argv[2:3]) else None; N = int(sys.argv[3]) if len(sys.argv) > 3 else 100000; R = random.Random(sys.argv[4] if len(sys.argv) > 4 else '1')
M = 2**64; n = 0; signed = lambda v: v - M if v >= M // 2 else v
WANT = [('add64', lambda a, b: (a + b) % M), ('mul64', lambda a, b: a * b % M), ('high64', lambda a, b: a * b >> 64), ('below64', lambda a, b: int(a < b))]
EDGE = sorted({v % M for k in (0, 1, 8, 31, 32, 33, 62, 63, 64) for d in (-2, -1, 0, 1, 2) for v in (2**k + d,)} | {0xffffffff00000000, 0x5555555555555555, 0xaaaaaaaaaaaaaaaa})
pairs = [(a, b) for a in EDGE for b in EDGE] + [(R.getrandbits(R.randrange(65)), R.getrandbits(R.randrange(65))) for _ in range(N)]
with tempfile.TemporaryDirectory() as d:
    def both(text, *inputs):
        """What the text writes for these inputs, by each machine."""
        global n; open(d + '/p.txt', 'w').write(text); run('make', d + '/p.txt'); names = []
        for i, b in enumerate(inputs): names.append(f'{d}/{i}'); open(names[-1], 'wb').write(b)
        o = run('run', d + '/p.hb', *names, '--steps', '100000000000'); n += 1
        if HH: p = subprocess.run([HH, 'run', d + '/p.hb', *names], capture_output=True, check=True); assert p.stdout == o + b'0\n' * (p.stdout[-2:] == b'0\n'), 'the portable machine differs'; n += 1
        return o
    given = b''.join(struct.pack('<QQ', *p) for p in pairs)
    def compare(what, text, want):
        o = both(text, given); assert len(o) == 8 * len(pairs) * len(want), (what, len(o)); o = struct.unpack(f'<{len(o) // 8}Q', o)
        for i, (a, b) in enumerate(pairs):
            for k, f in enumerate(want): assert o[i * len(want) + k] == f(a, b), (what, k, hex(a), hex(b), hex(o[i * len(want) + k]), hex(f(a, b)))
        print(f'{what:46} {len(pairs)} pairs')
    loop = 'fn main(a) { o = bytes(8) for i in 0 .. len(a) / 16 { x = get8(a, i * 16) y = get8(a, i * 16 + 8) %s } }\n'; show = 'set8(o, 0, %s) put(o) '
    f = {name: fn for name, fn in WANT}
    compare('in registers', loop % ''.join(show % f'{w}(x, y)' for w in f), [*f.values()])
    compare('in memory', loop % ''.join(show % f'f{w}(x, y)' for w in f) + ''.join(f'fn f{w}(x, y) {{ return {w}(x, y) }}\n' for w in f), [*f.values()])
    compare('the same number twice', loop % ''.join(show % f'{w}(x, x)' for w in f), [lambda a, b, g=g: g(a, a) for g in f.values()])
    for w, g in f.items():
        compare(f'{w}, the result in place of either', loop % (f'z = {w}(x, y) x = {w}(x, y) ' + show % 'x' + f'y = {w}(z, y) ' + show % 'y'), [g, lambda a, b, g=g: g(g(a, b), b)])
        compare(f'{w} in a condition', loop % (f'k = 5 if {w}(x, y) == 0 {{ k = 6 }} ' + show % 'k'), [lambda a, b, g=g: 6 if g(a, b) == 0 else 5])
    # Numbers in the text, which have a sign there.
    word = lambda v: f'({signed(v)})' if signed(v) > -M // 2 else '(-9223372036854775807 - 1)'
    some = [R.choice(pairs) for _ in range(150)] + [(a, b) for a in (0, 1, M // 2 - 1, M // 2, M - 1) for b in (0, 1, M // 2 - 1, M // 2, M - 1)]
    for i in range(0, len(some), 25):
        part = some[i:i + 25]; o = both('fn main() { o = bytes(8) ' + ' '.join(f'f{k}(o)' for k in range(len(part))) + ' }\n' + ''.join(f'fn f{k}(o) {{ ' + ''.join(show % f'{w}({word(a)}, {word(b)})' for w in f) + '}\n' for k, (a, b) in enumerate(part)))
        assert struct.unpack(f'<{len(part) * 4}Q', o) == tuple(g(a, b) for a, b in part for g in f.values()), part
    # Longer numbers, in pieces of 8 bytes with the low one first: a + b, a * b, and whether a < b.
    wide = '''fn main(a, b) {
    n = len(a) / 8
    s = bytes(len(a) + 8) c = 0
    for i in 0 .. n { t = add64(get8(a, i * 8), get8(b, i * 8)) k = below64(t, get8(a, i * 8)) u = add64(t, c) c = k | below64(u, t) set8(s, i * 8, u) }
    set8(s, n * 8, c)
    p = bytes(len(a) * 2)
    for i in 0 .. n { row(p, a, b, i) }
    less = 0
    for i in 0 .. n { x = get8(a, i * 8) y = get8(b, i * 8) if x != y { less = below64(x, y) } }
    put(s, p, less)
}
fn row(p, a, b, i) {
    c = 0 x = get8(a, i * 8)
    for j in 0 .. len(b) / 8 {
        at = (i + j) * 8 y = get8(b, j * 8)
        low = add64(mul64(x, y), c) high = add64(high64(x, y), below64(low, c))
        now = add64(low, get8(p, at)) c = add64(high, below64(now, low))
        set8(p, at, now)
    }
    set8(p, i * 8 + len(b), c)
}
'''
    for i in range(300):
        k = R.choice([1, 2, 3, 4, 8, 16]); a, b = (R.choice([0, 1, 2**(64 * k) - 1, 2**(64 * k - 1), R.getrandbits(64 * k), R.getrandbits(R.randrange(64 * k + 1)), sum(R.choice([0, M - 1, M // 2]) << 64 * j for j in range(k))]) for _ in 'ab')
        if i % 9 == 0: b = a
        assert both(wide, a.to_bytes(8 * k, 'little'), b.to_bytes(8 * k, 'little')) == (a + b).to_bytes(8 * k + 8, 'little') + (a * b).to_bytes(16 * k, 'little') + bytes([a < b]), (k, a, b)
    print('numbers of 64 to 1024 bits                     300 pairs')
print(f'{len(pairs)} pairs in {n} runs,', 'both machines' if HH else 'machine code only')
done(n, 200 * (2 if HH else 1), 'runs give what Python gives')
