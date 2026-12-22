#!/usr/bin/env python3
"""The humboldt command from outside: options, powers, state, serving, notes, exit status, and the programs against Python.

usage: tests/command.py HUMBOLDT"""
import csv, hashlib, io, os, random, re, struct, subprocess, sys, tempfile, zlib
H = os.path.abspath(sys.argv[1]); ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P = ROOT + '/programs/'
R = random.Random(5); n = 0
def go(*a, stdin=b'', status=0, cwd=None):
    global n; n += 1
    r = subprocess.run([H, *a], input=stdin, capture_output=True, cwd=cwd)
    assert r.returncode == status, (a, r)
    return r.stdout if status in (0, None) else (r.stdout + r.stderr).decode()
def threshold(code):
    """What Emperor's borrow form means: the largest accepted value."""
    if code[:2] == b'\x83\xff': c = struct.unpack('b', code[2:3])[0] % 2**32; rest = code[3:]
    else: assert code[:2] == b'\x81\xff'; c = struct.unpack('<I', code[2:6])[0]; rest = code[6:]
    assert rest == bytes.fromhex('19c0f7d8c3'); return c - 1
for _ in range(150):
    b = bytes(R.choice(b'ab \n\t.,') for _ in range(R.randrange(40))); assert int(go('run', P + 'words.hb', '-', stdin=b)) == len(b.split())
    b = bytes(R.choice(b'a,"\n"') for _ in range(R.randrange(30))); q = c = 0
    for x in b: q ^= x == 34; c += x == 10 and not q
    assert int(go('run', P + 'rows.hb', '-', stdin=b)) == c + (len(b) > 0 and (b[-1] != 10 or q)), b
    b = R.randbytes(R.randrange(300)); assert int(go('run', P + 'crc32.hb', '-', stdin=b)) == zlib.crc32(b)
    assert go('run', P + 'sha256.hb', '-', stdin=b).decode() == hashlib.sha256(b).hexdigest()
    v = R.choice([R.randrange(300), R.randrange(2**32 - 1), 2**32 - 2, 2**31, 2**32 - 129]); assert threshold(go('run', P + 'limit.hb', '-', stdin=b'%d' % v)) == v
    b = b''.join(bytes(R.choice(b'ab\xff') for _ in range(R.randrange(5))) + b'\n' for _ in range(R.randrange(9))); assert go('run', P + 'sort.hb', '-', stdin=b) == b''.join(sorted(b.splitlines(True)))
for b in (b'', b'4294967295', b'1a', b'-1', b'1\n2', b'99999999999'): assert 'a number' in go('run', P + 'limit.hb', '-', stdin=b, status=1)
with tempfile.TemporaryDirectory() as d:
    def text(s, name='p.txt'): open(f'{d}/{name}', 'w').write(s); return f'{d}/{name}'
    # Notes belong to one program, and a listing turns back into the same bytes.
    for p in sorted(os.listdir(P)) + ['../src/' + x for x in sorted(os.listdir(ROOT + '/src'))]:
        if not p.endswith('.hb'): continue
        b = open(P + p, 'rb').read(); t = open(P + p[:-1] + 'n').read(); assert t[2:66] == hashlib.sha256(b).hexdigest(), p
        assert go('show', P + p).decode() == t
        go('make', text(go('show', P + p, '--plain').decode()), d + '/again.hb'); assert open(d + '/again.hb', 'rb').read() == b, p
        go('make', text(t), d + '/again.hb'); assert open(d + '/again.hb', 'rb').read() == b and open(d + '/again.hn').read() == t, p
    # The thermostat against a model, with its state in a file.
    for t in range(4):
        k = f'{d}/keep{t}'; on = wait = 0; x = 200
        for i in range(120):
            x = max(-420, min(900, x + R.randrange(-25, 26))) if R.random() < .97 else R.choice([-32768, 32767, -401, 851, -400, 850])
            if not -400 <= x <= 850: on = want = 0
            elif wait: wait -= 1; want = on
            else:
                if x < 190 and not on: on, wait = 1, 5
                elif x > 210 and on: on, wait = 0, 5
                want = on
            assert int(go('run', P + 'thermostat.hb', '-', '--keep', k, stdin=struct.pack('<h', x))) == want, (i, x)
            if not -400 <= x <= 850: x = 200
    # State, output and the answer count only if the program finishes.
    k = d + '/k'; open(k, 'wb').write(b'\7'); p = text('keep s 1\nfn main(a) { s[0] += 1 put("x") if len(a) > 0 { return a[9] } return 0 }')
    assert go('run', p, '=', '--keep', k) == b'x' and open(k, 'rb').read() == b'\x08'
    m = go('run', p, '=y', '--keep', k, status=1); assert 'x' not in m.split('humboldt')[0] and 'outside its limits' in m and 'line 2' in m and open(k, 'rb').read() == b'\x08'
    assert go('serve', p, '--keep', k, stdin=b'\n\n') == b'xx' and open(k, 'rb').read() == b'\x0a'
    assert go('serve', P + 'words.hb', stdin=b'a b\n') == b'' and go('serve', text('fn main(a) { put(decimal(len(a)), "\\n") }'), stdin=b'a b\n\nc') == b'3\n0\n1\n'
    # What it answers.
    assert go('run', text('fn main() { return -5 }')) == b'-5\n' and go('run', text('fn main() { put("a") return 7 }'), status=7) == 'a' and go('run', text('fn main() { return nil }')) == b''
    assert go('run', text('fn main(a, b, c, d) { return kind(a) * 1000 + kind(b) * 100 + kind(c) * 10 + kind(d) }'), '=', '=x') == b'2200\n'
    assert go('run', text('fn main(a) { return bytes(3) }')) == b'\0\0\0'
    # Limits.
    assert 'no steps left' in go('run', text('fn main() { loop { } }'), '--steps', '1000', status=1)
    assert 'no memory left' in go('run', text('fn main() { return len(bytes(5000)) }'), '--memory', '4096', status=1)
    assert 'too many calls' in go('run', text('fn main() { return f(1) } fn f(a) { return f(a) }'), status=1)
    # Powers: none without permission, files only inside their folder.
    os.makedirs(d + '/in/sub'); open(d + '/in/a', 'w').write('A'); open(d + '/in/sub/b', 'w').write('B'); open(d + '/out', 'w').write('no'); os.symlink('../out', d + '/in/l'); os.symlink('a', d + '/in/m')
    p = text('fn main(a) { b = read(a) if kind(b) == 0 { return 0 } put(b) return 0 }')
    assert 'not allowed read' in go('run', p, '=a', status=1)
    for name, want in dict(a=b'A', m=b'A', l=b'0\n', sub=b'0\n', none=b'0\n').items(): assert go('run', p, '=' + name, '--read', d + '/in') == want, name
    for name, want in {'sub/b': b'B', 'sub/../a': b'A', '../out': b'0\n', d + '/out': b'0\n', '': b'0\n', '.': b'0\n'}.items(): assert go('run', p, '=' + name, '--read', d + '/in') == want, name
    assert 'said no' in go('run', p, '=' + 'x' * 5000, '--read', d + '/in', status=1)
    p = text('fn main(a) { return write(a, "new") }'); assert go('run', p, '=l', '--write', d + '/in') == b'' and open(d + '/out').read() == 'no'
    assert go('run', p, '=n', '--write', d + '/in') == b'1\n' and open(d + '/in/n').read() == 'new'
    assert 'no' in go('run', p, '=n', '--read', d + '/in', status=1) and 'not a folder' in go('run', p, '=n', '--write', d + '/none', status=1)
    assert go('run', text('fn main(a) { o = command("sort\\0-r", a) return o }'), '=a\nb\n', '--allow', 'commands') == b'b\na\n\0'
    assert go('run', text('fn main() { o = command("sh\\0-c\\0echo x; exit 3", "") return o[len(o) - 1] }'), '--allow', 'commands') == b'3\n'
    assert go('run', text('fn main() { o = command("no such command", "") return o[len(o) - 1] }'), '--allow', 'commands') == b'127\n'
    assert go('run', text('fn main() { return time() > 1700000000000 and len(random(9)) == 9 }'), '--allow', 'time', '--allow', 'random') == b'1\n'
    # Mistakes outside the program.
    for a in (['run'], ['run', d + '/none'], ['nothing', 'x'], ['run', p, '--steps'], ['run', p, '--steps', 'x'], ['run', p, '--allow', 'all'], ['run', p, '1', '2', '3', '4', '5'], ['make', text('fn main() { x = y }')]): go(*a, status=2)
    assert b':1: this name has no value yet, at y' in subprocess.run([H, 'run', text('fn main() { x = y }')], capture_output=True).stderr
    # Hexadecimal, and machine code for other hosts.
    assert go('run', text('48423032 000000 01 8110 11 ff'), '=abcd') == b'4\n' and go('code', P + 'words.hb')[:1] == b'\xe9'
print(n, 'uses of the command as expected')
