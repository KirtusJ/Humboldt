#!/usr/bin/env python3
"""Checks what the gate hands to functions of machine code that are built into the command, against a second description of it.

usage: tests/functions.py HUMBOLDT [CASES] [SEED]

It makes a command with such functions: each reads all it is given and mixes it into its result, and adds 1 to each byte it may change.
Programs then call them with values that fit and values that do not. What comes back, or the reason for the stop, is worked out here too."""
import os, random, struct, subprocess, sys, tempfile
from common import *
CASES = int(sys.argv[2]) if len(sys.argv) > 2 else 1500
R = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 1)
MANY = 2**64
def command(d, functions):
    """The same command, with the same gate, and these functions as the last part of its archive"""
    more = struct.pack('<I', len(functions)) + functions
    if d[:2] != b'MZ':
        at, = struct.unpack_from('<Q', d, 184); p = parts(d, at)
        d = bytearray(d[:p[-1][1] - len(p[-1][0]) - 4] + more)
        struct.pack_into('<QQ', d, 208, len(d) - at, len(d) - at)
        return bytes(d)
    at, = struct.unpack_from('<I', d, 428); end = at + struct.unpack_from('<I', d, 416)[0] - 12
    p, = (p for p in (parts(d, b) for b in range(at + 64, at + 4096, 4)) if p and 0 <= end - p[-1][1] < 4)
    new = bytearray(d[:p[-1][1] - len(p[-1][0]) - 4] + more)
    new += bytes(-len(new) % 4)
    rest = len(new) - at + 12; whole = (rest + 511) & -512
    new += d[end:end + 12] + bytes(whole - rest)
    for where, x in ((96, whole), (144, 0x23000 + (rest + 4095 & -4096)), (240, 0x23000 + rest - 12), (416, rest), (424, whole)): struct.pack_into('<I', new, where, x)
    return bytes(new)
def parts(d, at):
    n, = struct.unpack_from('<I', d, at); at += 4; p = []
    if n != 11: return None
    for i in range(n):
        if at + 4 > len(d): return None
        z, = struct.unpack_from('<I', d, at); at += 4
        p.append((d[at:at + z], at + z)); at += z
    return p if at <= len(d) else None
REGISTERS = 7, 6, 2, 1, 8, 9
def code(values):
    c, r = bytearray(b'\xb8\x07\0\0\0'), iter(REGISTERS)                      # eax = 7
    step = bytes.fromhex('486bc01f')                                          # rax *= 31
    add = lambda x: bytes([0x48 | x >> 3 << 2, 1, 0xc0 | (x & 7) << 3])       # rax += x
    for k, w, fixed in values:
        x = next(r)
        if k == 1: c += step + add(x); continue
        if k & 4: n = 11; c += b'\x41\xbb' + struct.pack('<I', fixed)          # r11d = as many as it always wants
        else: n = next(r)
        c += step + add(n) + bytes([0x48 | n >> 3, 0xc1, 0xe0 | n & 7, w])    # rax += n, n <<= w
        turn = bytes([0x44 | x >> 3, 0x0f, 0xb6, 0x10 | x & 7]) + step + add(10)
        if k & 1: turn += bytes([0x40 | x >> 3, 0xfe, x & 7])                # one more in memory
        turn += bytes([0x48 | x >> 3, 0xff, 0xc0 | x & 7, 0x48 | n >> 3, 0xff, 0xc8 | n & 7])
        c += bytes([0x48 | (n >> 3) * 5, 0x85, 0xc0 | (n & 7) * 9, 0x74, len(turn) + 2]) + turn + bytes([0xeb, 256 - len(turn) - 7])
    return bytes(c + b'\xc3')
def line(at, values, result, name):
    v = bytes(k | w << 4 for k, w, _ in values)
    return struct.pack('<I', at) + v.ljust(3, b'\0') + bytes([result, len(name)]) + name.encode().ljust(63, b'\0') + struct.pack('<4H', *([n for *_, n in values] + [0] * 4)[:4])
functions = []
for i in range(120):
    v = [(k, R.randrange(8) if k == 1 else R.randrange(4), R.randrange(9) if k & 4 else 0) for k in (R.choice((1, 2, 3, 6, 7)) for _ in range(R.randrange(4)))]
    functions.append((f'f{i}' if i % 9 else 'long_name_' * 6 + str(i), v, R.choice((0, *(128 | s | b for s in (0, 64) for b in (0, 32, 48, 56)))), code(v)))
functions += [('all', [(3, 0, 0)], 128, code([(3, 0, 0)])),
              ('lost', [], 128, bytes.fromhex('4d31ff0f0b')),                 # r15 = 0, and an instruction that no processor has
              ('leaves', [], 0, bytes.fromhex('b8ffffffff660f6ee8c3')),       # xmm5 = -1
              ('finds', [], 128, bytes.fromhex('66480f7ee8c3')),              # rax = xmm5
              ('stack', [], 128, bytes.fromhex('4889e083e00fc3')),            # the lowest digit of its address
              # 64 KiB of stack, all of it written
              ('deep', [], 128, bytes.fromhex('b90020000048f7d9488d04cc' '48c700050000004883c0084839e075f0' 'b801000000c3'))]
table, body = b'', b''
start = (80 * (len(functions) + 1) + 63) // 64 * 64
for name, v, r, c in functions:
    table += line(start + len(body), v, r, name); body += c.ljust((len(c) + 15) // 16 * 16, b'\xcc')
folder = tempfile.mkdtemp()
new = f'{folder}/humboldt' + '.exe' * WINDOWS
with open(H[-1], 'rb') as f, open(new, 'wb') as o: o.write(command(f.read(), table.ljust(start, b'\0') + body))
os.chmod(new, 0o755)
listed = subprocess.run([*H[:-1], new, 'functions'], capture_output=True).stdout.decode().split('\n')
assert [l.split('(')[0] for l in listed[:-1]] == [f[0] for f in functions]

INPUT = bytes(R.randrange(1, 128) for _ in range(64))
FRESH = bytes(i * 7 & 255 for i in range(64))
def untouched(n):
    """What the function all makes of n bytes that are 0"""
    return (7 * 31 + n) * pow(31, n, MANY) % MANY
def signed(v): return v - MANY if v >> 63 else v
def value(like):
    """The text of a value for a program, what it is, where it lies: 0 fresh, 1 input, 2 its own"""
    k = R.choice((like, like, like, like, like, like, 0, 1, 2))
    if k == 0: return 'nil', None, 0, 0
    if k == 1:
        n = R.choice((0, 1, -1, 127, 128, 255, 256, -128, -129, 32767, 32768, 65535, 65536, -32768, -32769, 2**31 - 1, 2**31, 2**32 - 1, 2**32, -2**31, -2**31 - 1, 2**63 - 1, -2**63 + 1, R.randrange(-2**63 + 1, 2**63)))
        return str(n), n, 0, 0
    where = R.choice((0, 0, 0, 0, 1, 2))
    z = R.choice((1, 8, 8, 8)); a = R.randrange(0, 64 // z + 1) * z; b = R.randrange(a // z, 64 // z + 1) * z
    if where == 2: a, b = 0, R.choice((0, 8, 3)); return '"' + 'x' * b + '"', b'x' * b, None, 2
    return f'{"bc"[where]}[{a} : {b}]', (a, b), a, where
def expected(f, given):
    """The reason for a stop, or the result and the fresh memory afterwards"""
    name, values, result, _ = f
    memory = [bytearray(FRESH), bytearray(INPUT)]
    seen = []
    for i in range(3):
        k, w, fixed = values[i] if i < len(values) else (0, 0, 0)
        text, v, at, where = given[i] if i < len(given) else ('nil', None, 0, 0)
        if k < 2:
            if (0 if v is None else 1 if isinstance(v, int) else 2) != k: return 32
            if k == 0: break
            bits = 8 << (w & 3); low, high = (-(1 << bits - 1), 1 << bits - 1) if w > 3 else (0, 1 << bits)
            if bits < 64 and not low <= v < high: return 33
            continue
        if v is None or isinstance(v, int): return 32
        if k & 1 and where: return 41
        n = len(v) if where == 2 else v[1] - v[0]
        if n % (1 << w) or where != 2 and at % (1 << w): return 33
        if where == 2 and w and at_own(n, w): return None
        if k & 4 and n >> w < fixed: return 33
        for kk, a, b, there in seen:
            if (kk & 1 or k & 1) and there == where != 2 and at < b and a < at + n: return 33
        seen.append((k, at or 0, (at or 0) + n, where))
    r = 7
    for (k, w, fixed), (text, v, at, where) in zip(values, given):
        if k == 1: r = (r * 31 + v) % MANY; continue
        d = v if where == 2 else memory[where][v[0]:v[1]]
        if k & 4: d = d[:fixed << w]
        r = (r * 31 + (len(d) >> w)) % MANY
        for j, b in enumerate(d):
            r = (r * 31 + b) % MANY
            if k & 1: memory[0][v[0] + j] = (b + 1) & 255
    if result == 0: return b'nil ' + memory[0]
    bits = 64 - (result & 63); r %= 1 << bits
    if result & 64 or bits == 64: r -= (r >> bits - 1) << bits
    return b'%d ' % r + memory[0]
def at_own(n, w): return True          # where a constant of the program begins is its own business
STOPS = {32: 'a value of the wrong kind', 33: 'a place, size or value outside its limits', 41: 'this cannot be changed'}
def ask(text, *more):
    with open(f'{folder}/p.txt', 'w') as f: f.write(text)
    with open(f'{folder}/input', 'wb') as f: f.write(INPUT)
    r = subprocess.run([*H[:-1], new, 'run', f'{folder}/p.txt', f'{folder}/input', '--allow', 'functions', *more], capture_output=True, timeout=SECONDS)
    return r.returncode, r.stdout, r.stderr.decode()
n = good = 0
while n < CASES:
    f = R.choice(functions[:120])
    given = [value(min(k, 2)) for k, *_ in f[1]]
    if R.random() < .1: given = given[:-1] if R.random() < .5 else (given + [value(1)])[:3]
    e = expected(f, given)
    if e is None: continue
    text = 'fn main(c) {\n    b = bytes(64)\n    for i in 0 .. 64 { b[i] = i * 7 & 255 }\n    r = host(5, "%s"%s)\n    if kind(r) == 0 { put("nil ") } else { put(decimal(r), " ") }\n    put(b)\n    return 0\n}\n' % (f[0], ''.join(', ' + g[0] for g in given))
    status, out, err = ask(text)
    if isinstance(e, bytes): assert (status, out) == (0, e), (f[:3], given, status, out, err, e); good += 1
    else: assert status == 1 and STOPS[e] in err, (f[:3], given, status, out, err, e)
    n += 1
one = lambda x, *more: ask('fn main(c) { %s }' % x, *more)
others = [
    (one('return host(5, "lost")'), 1, 'fault'),
    (one('host(5, "leaves") return host(5, "finds")'), 0, '0\n'),
    (one('return host(5, "deep")'), 0, '1\n'),
    (one('return host(5, "stack")'), 0, '8\n'),
    # Only the command puts functions into the gate, calls them at any place and asks the processor.
    *((one('b = bytes(56) c = bytes(64) return host(6, %s)' % w, '--allow', 'programs'), 1, 'a power said no') for w in ('16, c', '17, 0, b, c', '18, 0, 0', '19', '-1')),
    (one('return host(5, "f1000")'), 1, 'a power said no'),
    (one('return host(5, "")'), 1, 'a power said no'),
    (one('return host(5)'), 1, 'a power said no'),
    (one('return host(5, 1)'), 1, 'a power said no'),
    (one('host(5, "leaves") return host(5, "lost")'), 1, 'fault'),
    # Memory that nobody has touched before the function does
    (one('b = bytes(5000000) r = host(5, "all", b) put(decimal(r), " ", decimal(b[4999999]), " ", decimal(count(b, 1)))'), 0, '%d 1 5000000' % signed(untouched(5000000))),
]
for i, ((status, out, err), s, w) in enumerate(others): assert status == s and w in out.decode() + err, (i, status, out, err)
r = subprocess.run([*H[:-1], new, 'run', f'{folder}/p.txt', f'{folder}/input'], capture_output=True)
assert r.returncode == 1 and b'a power that is not allowed' in r.stderr, r
assert good > CASES / 4
done(n + len(others) + 1, CASES, f'calls of functions built into the command as expected, {good} of them carried out')
