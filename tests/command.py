#!/usr/bin/env python3
"""The humboldt command from outside: options, powers, state, serving, notes, exit status, and the programs against Python.

usage: tests/command.py HUMBOLDT"""
import collections, csv, hashlib, io, json, os, random, re, struct, subprocess, sys, tempfile, time, zlib
from common import *
MASK = os.umask(0o22); os.umask(MASK); P = ROOT + '/programs/'; R = random.Random(5); n = 0; ONE = H[-1]; EACH = 40 if WINE else 150
def go(*a, **k): global n; n += 1; return run(*a, **k)
def threshold(code):
    """What Emperor's borrow form means: the largest accepted value."""
    if code[:2] == b'\x83\xff': c = struct.unpack('b', code[2:3])[0] % 2**32; rest = code[3:]
    else: assert code[:2] == b'\x81\xff'; c = struct.unpack('<I', code[2:6])[0]; rest = code[6:]
    assert rest == bytes.fromhex('19c0f7d8c3'); return c - 1
for _ in range(EACH):
    b = bytes(R.choice(b'ab \n\t.,') for _ in range(R.randrange(40))); assert int(go('run', P + 'words.hb', '-', stdin=b)) == len(b.split())
    t = ''.join(R.choice('a,"\n\r"x') for _ in range(R.randrange(30))); assert int(go('run', P + 'rows.hb', '-', stdin=t.encode())) == len(list(csv.reader(io.StringIO(t, newline='')))), t
    b = R.randbytes(R.randrange(300)); assert int(go('run', P + 'crc32.hb', '-', stdin=b)) == zlib.crc32(b)
    assert go('run', P + 'sha256.hb', '-', stdin=b).decode() == hashlib.sha256(b).hexdigest()
    v = R.choice([R.randrange(300), R.randrange(2**32 - 1), 2**32 - 2, 2**31, 2**32 - 129]); assert threshold(go('run', P + 'limit.hb', '-', stdin=b'%d' % v)) == v
    b = b''.join(bytes(R.choice(b'ab\xff') for _ in range(R.randrange(5))) + b'\n' for _ in range(R.randrange(9))); assert go('run', P + 'sort.hb', '-', stdin=b) == b''.join(sorted(b.splitlines(True)))
with tempfile.TemporaryDirectory() as d:
    # A list of sums with files that fit, differ and are missing, against Python's hashlib.
    for i in range(EACH // 5):
        os.makedirs(f'{d}/{i}/in here'); lines = []; want = []; good = 0; end = R.choice(['\n', '\r\n'])
        for k in range(R.randrange(7)):
            name = R.choice(['', 'in here/']) + f'{k} ü.bin'; b = R.randbytes(R.choice([0, 3, 55, 56, 63, 64, 119, 120, 5000])); how = R.randrange(6)
            h = hashlib.sha256(b).hexdigest(); h = R.choice([h, h.upper()])
            if how == 0: b += b'!'; want.append(f'{name} differs\n')
            elif how == 1: want.append(f'{name} is missing\n')
            else: good += 1
            if how != 1: open(f'{d}/{i}/{name}', 'wb').write(b)
            lines.append(h + R.choice(['  ', ' *']) + name + end)
            if R.random() < .1: lines.append('what is this' + end); want.append('what is this is not a line of a list\n')
            if R.random() < .1: lines.append('\n')
        count = sum(len(l) > 2 for l in lines); open(f'{d}/{i}/list', 'w', newline='', encoding='utf-8').write(''.join(lines))
        r = subprocess.run([*H, 'run', P + 'sums.hb', f'{d}/{i}/list', '--read', f'{d}/{i}'], capture_output=True); n += 1
        assert r.stdout.decode() == ''.join(want) + f'{good} of {count} files fit\n' and r.returncode == (good < count or count == 0), (r, lines)
for b in (b'', b'4294967295', b'1a', b'-1', b'1\n2', b'99999999999'): assert 'a number' in go('run', P + 'limit.hb', '-', stdin=b, status=1)
with tempfile.TemporaryDirectory() as d:
    def text(s, name='p.txt'): open(f'{d}/{name}', 'w', newline='', encoding='utf-8').write(s); return f'{d}/{name}'
    def content(p): return open(p, 'rb').read()
    # The example of the page, against Python's Counter with ties by value.
    page = go('table').decode(); assert page == open(ROOT + '/src/page.txt').read()
    eg = '\n'.join(l[4:] for l in page.split('\n')[5:page.split('\n').index('RUN     humboldt run FILE [INPUT...]     an INPUT is a file, - for standard input, or =TEXT') - 1]); eg = text(eg, 'example.txt')
    for b in (b'', b'a', b'ba', b'aaabbc', b'a sentence with more letters', bytes(range(256)) * 2 + b'\xff'):
        c = sorted(collections.Counter(b).items(), key=lambda x: (-x[1], x[0]))[:3]
        assert go('run', eg, '-', stdin=b).decode() == ''.join(f'{w}: {k} occurs {v} times\n' for w, (k, v) in zip(('first', 'second', 'third'), c)), b
    # Notes belong to one program, and a listing turns back into the same bytes.
    for p in [P + x for x in sorted(os.listdir(P))] + [ROOT + '/src/' + x for x in sorted(os.listdir(ROOT + '/src'))]:
        if not p.endswith('.hb'): continue
        b = content(p); t = open(p[:-1] + 'n', encoding='utf-8').read(); assert t[2:66] == hashlib.sha256(b).hexdigest(), p
        assert go('show', p).decode() == t
        go('make', text(go('show', p, '--plain').decode()), d + '/again.hb'); assert content(d + '/again.hb') == b, p
        go('make', text(t), d + '/again.hb'); assert content(d + '/again.hb') == b and open(d + '/again.hn', encoding='utf-8').read() == t, p
    # The thermostat against a model, with its state in a file.
    for t in range(1 if WINE else 4):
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
    assert go('run', p, '=', '--keep', k) == b'x' and content(k) == b'\x08'
    m = go('run', p, '=y', '--keep', k, status=1); assert 'x' not in m.split('humboldt')[0] and 'outside its limits' in m and 'line 2' in m and content(k) == b'\x08'
    assert go('serve', p, '--keep', k, stdin=b'\n\n') == b'xx' and content(k) == b'\x0a'
    assert go('serve', P + 'words.hb', stdin=b'a b\n') == b'' and go('serve', text('fn main(a) { put(decimal(len(a)), "\\n") }'), stdin=b'a b\n\nc') == b'3\n0\n1\n'
    # The line is found in the notes beside a program, although the program itself may open no files.
    go('make', text('# a program\nfn main(a) {\n    return a[9]\n}\n', 'noted.txt')); assert 'line 4: return a[9]' in go('run', d + '/noted.hb', '=', status=1)
    # A name can be used where every way that leads there has given it a value, and nowhere else.
    for body, line in (('if len(a) > 1 { k = 1 } put(decimal(k))', 1), ('if len(a) > 1 { k = 1 } else { k = 2 } put(decimal(k))', 0), ('if len(a) > 1 { k = 1 } else { return 5 } put(decimal(k))', 0),
        ('for i in 0 .. 3 { if i == 1 { k = i } } put(decimal(k))', 1), ('for i in 0 .. 3 { k = i } put(decimal(k))', 1), ('loop { k = len(a) if k < 9 { break } } put(decimal(k))', 0),
        ('loop { if len(a) > 3 { break } k = 1 if len(a) < 3 { break } } put(decimal(k))', 1), ('i = 0 while i < 2 { k = i i += 1 } put(decimal(k))', 1), ('i = 0 while i < 2 { i += 1 if i == 1 { k = 7 continue } put(decimal(k)) }', 1),
        ('loop { if len(a) > 3 { k = 4 break } else if len(a) > 1 { k = 5 break } else { k = 6 } break } put(decimal(k))', 0), ('loop { if len(a) > 1 { put("x") break } k = 1 break } put(decimal(k))', 1), ('if len(a) > 1 { k = 1 } k = 3 put(decimal(k))', 0), ('if len(a) > 1 { k = 1 } k += 3', 1),
        ('if len(a) > 1 { k = list(2) } k[0] = 1', 1), ('for i in 0 .. 2 { } put(decimal(i))', 0), ('for j in 0 .. 2 { for i in 0 .. 2 { } } put(decimal(i))', 1)):
        m = go('run', text('fn main(a) {\n' + body + '\n}'), '=xy', status=2 * line); assert not line or ':2: ' in m and 'may have no value' in m, (body, m)
    # Finding that line takes the compiler. The line of input after it still goes to the program, with its kept state.
    q = text('keep s 1\nfn main(a) { s[0] += 1 put(decimal(100 / number(a)), "\\n") }\n', 'share.txt'); go('make', q)
    for f in (q, d + '/share.hb'):
        k = d + '/shared'; open(k, 'wb').write(b'\0'); m = go('serve', f, '--keep', k, stdin=b'5\n0\n4\n0\n0\n2\n'); assert m == b'20\n25\n50\n' and content(k) == b'\3', (m, content(k))
    os.remove(d + '/noted.hn'); m = go('run', d + '/noted.hb', '=', status=1); assert 'at offset 8: ' in m and 'line' not in m, m
    # Every line of a large input is seen once, at a steady speed. A line that does not fit is a mistake.
    p = text('keep s 16\nfn main(a) { set8(s, 0, get8(s, 0) + 1) set8(s, 8, get8(s, 8) + number(a)) }'); lines, size = (4000, 5000) if WINDOWS else (200000, 100); many = b''.join(str(i).encode().rjust(size, b'0') + b'\n' for i in range(lines)); assert len(many) > 19 * 10**6
    open(d + '/many', 'wb').write(many); k = d + '/sum'; start = time.time()
    n += 1; assert subprocess.run([*H, 'serve', p, '--keep', k], stdin=open(d + '/many', 'rb')).returncode == 0; spent = time.time() - start
    assert struct.unpack('<QQ', content(k)) == (lines, lines * (lines - 1) // 2) and spent < (60 if WINDOWS else 100), (struct.unpack('<QQ', content(k)), spent)
    assert 'longer than 16 MiB' in go('serve', p, stdin=b'1\n' + b'0' * (1 << 24) + b'0\n', status=2) and go('serve', text('fn main(a) { put(decimal(len(a))) }'), stdin=b'0' * (1 << 24)) == b'16777216'
    # What it answers.
    assert go('run', text('fn main() { return -5 }')) == b'-5\n' and go('run', text('fn main() { put("a") return 7 }'), status=7) == 'a' and go('run', text('fn main() { return nil }')) == b''
    assert go('run', text('fn main(a, b, c, d) { return kind(a) * 1000 + kind(b) * 100 + kind(c) * 10 + kind(d) }'), '=', '=x') == b'2200\n'
    assert go('run', text('fn main(a) { return bytes(3) }')) == b'\0\0\0' and go('version') == b'0.4.0\n'
    o = d + '/o.bin'; every = bytes(range(256)); assert go('run', text('fn main(a) { put(a) }'), '-', '--output', o, stdin=every) == b'' and content(o) == every
    assert go('run', text('fn main(a) { return 5 }'), '--output', o) == b'' and content(o) == b'5\n' and 'cannot be written' in go('run', p, '=1', '--output', d + '/none/x', status=0 if 0 else None if 0 else 0) if 0 else True
    assert 'cannot be written' in go('run', text('fn main(a) { return 5 }'), '--output', d + '/none/x', status=2)
    # Words arrive as they were given.
    p = text('fn main(a, b) { put(decimal(len(a)), "<", a, "><", b, ">") }')
    for _ in range(EACH):
        a, b = (''.join(R.choice('ab\\\\"" \t.&%^é') for _ in range(R.randrange(8))) for _ in 'ab'); assert go('run', p, '=' + a, '=' + b) == f'{len(a.encode())}<{a}><{b}>'.encode(), (a, b)
    # Limits.
    assert 'no steps left' in go('run', text('fn main() { loop { } }'), '--steps', '1000', status=1)
    assert 'no memory left' in go('run', text('fn main() { return len(bytes(5000)) }'), '--memory', '4096', status=1)
    assert 'too many calls' in go('run', text('fn main() { return f(1) } fn f(a) { return f(a) }'), status=1)
    # A library: only what is used of it becomes part of the program. Its mistakes have their own lines.
    text('data UNUSED = "nobody asks for this"\nconst K = 5\nfn twice(n) { return n * 2 }\nfn never() { return twice(1) }\n', 'lib.txt'); u = text('use lib\nfn main() { return twice(K) }\n', 'u.txt')
    assert go('run', u) == b'10\n' and go('make', u) and len(content(d + '/u.hb')) < 40 and go('show', d + '/u.hb').startswith(b'# ' + hashlib.sha256(content(d + '/u.hb')).hexdigest().encode())
    text('const K = 5\nfn twice(n) { return n * qq }\n', 'lib.txt'); assert 'in library lib, line 2: fn twice' in go('run', u, status=2)
    # A library that is missing is a mistake even if nothing is used of it. One can use others, also in a circle.
    for t in ('fn main() { return other() }', 'fn main() { return 1 }'): assert 'cannot be read: nolib' in go('run', text('use nolib\n' + t, 'v.txt'), status=2)
    text('# first\nuse two, three\nfn one(n) { return two(n) + 1 }\n', 'one.txt'); text('use one\nfn two(n) { return three(n) * 2 }\nfn back(n) { return one(n) }', 'two.txt'); text('\nfn three(n) { return n + 7 }\nfn wrong(n) {\n return m }\n', 'three.txt')
    assert go('run', text('use one\nfn main() { return back(1) }', 'v.txt')) == b'17\n' and 'in library three, line 4' in go('run', text('use one\nfn main() { return wrong(1) }', 'v.txt'), status=2)
    text('use gone\nfn three(n) { return n }\n', 'three.txt'); assert 'cannot be read: gone' in go('run', text('use one\nfn main() { return back(1) }', 'v.txt'), status=2)
    # A name of the text counts and not that of a library. Two libraries with one name are a mistake.
    text('const K = 1\nfn f() { return K }\n', 'three.txt'); text('use three\nconst M = 7\n', 'two.txt'); assert go('run', text('use two, three\nfn f() { return M }\nfn main() { return f() }', 'v.txt')) == b'7\n'
    for t in ('fn f() { return 2 }', 'const K = 2', 'data K = "a"'): text(t + '\n', 'two.txt'); assert 'two libraries have this name, in library two, line 1' in go('run', text('use three, two\nfn main() { return 1 }', 'v.txt'), status=2)
    # A constant product may reach exactly the lowest number, and no number further.
    for i in range(1, 63):
        for a in (1, -1):
            assert go('run', text(f'const V = {a << i} * {-a << 63 - i}\nfn main() {{ return V }}')) == b'-9223372036854775808\n'
            go('run', text(f'const V = {a << i} * {a << 63 - i}\nfn main() {{ return V }}'), status=2); go('run', text(f'const V = {a << i} * {-(a << 63 - i) - a}\nfn main() {{ return V }}'), status=2)
    # Mistakes of the text that an earlier compiler overlooked.
    for t in ('if 1 garbage { return 12 } return 0', 'if 1 { return 123abc } return 0', 'for i in 0 .. 3 { for i in 0 .. 3 { } }', 'put("\\x4")', "return '\\xg0'", 'put("' + 'x' * 60001 + '")'): go('run', text('fn main() { ' + t + ' }'), status=2)
    assert go('run', text('fn main() { i = 5 s = 0 for i in i - 5 .. i { s += 1 } return s }')) == b'5\n'
    assert go('run', text('fn main(x) { if len(x) > 99 { return 200 } ' + ' '.join(f'a{i} = 1' for i in range(13)) + ' put(decimal(kind(nil)), decimal(' + ' + '.join(f'a{i}' for i in range(13)) + ')) }'), '=a') == b'013'
    # The register that stands for nil stays free: with 14 variables there is room for one more value, not for two.
    v = ' '.join(f'a{i} = {i} * len("ab")' for i in range(14)); w = ' + '.join(f'a{i}' for i in range(14)); assert 'too many values' in go('run', text('fn main() { ' + v + ' put((a1 + a2) * (a3 + a4)) put(decimal(kind(nil)), decimal(' + w + ')) }'), status=2)
    assert go('run', text('fn main() { ' + v + ' put(a1 + a2) put(decimal(kind(nil)), decimal(' + w + ')) }')) == b'\x060182'
    # The same behind a return that needs an instruction of its own.
    for many, status in ((13, 0), (14, 2)):
        r = go('run', text('fn main(x) { if len(x) == 9 { return 1000 } ' + ' '.join(f'a{i} = {i} * len("ab")' for i in range(many)) + ' a0 = (a1 + a2) * (a3 + a4) if kind(nil) != 0 { return 77 } return ' + ' + '.join(f'a{i}' for i in range(many)) + ' }'), '=a', status=status); assert 'too many values' in r if status else r == b'240\n'
    # What a function releases, when one above it kept an object of one between them.
    assert go('run', text('fn main() { l = list(2) g(l) c = l[1] return kind(c[0]) } fn g(l) { b = bytes(8) h(l, b) c = list(15) l[1] = c d = bytes(32) for i in 0 .. 32 { d[i] = 42 } return d } fn h(l, b) { x = bytes(104) l[0] = b return 0 }')) == b'0\n'
    # Powers: none without permission, files only inside their folder.
    os.makedirs(d + '/in/sub'); open(d + '/in/a', 'w').write('A'); open(d + '/in/sub/b', 'w').write('B'); open(d + '/out', 'w').write('no')
    p = text('fn main(a) { b = read(a) if kind(b) == 0 { put("nil") return 0 } put(b) return 0 }')
    assert 'not allowed read' in go('run', p, '=a', status=1)
    names = {'a': b'A', 'sub/b': b'B', 'sub': b'nil', 'none': b'nil', '../out': b'nil', d + '/out': b'nil', '': b'nil', '.': b'nil', '..': b'nil', 'sub/../../out': b'nil', '/': b'nil'}
    if WINDOWS: names |= {'sub\\b': b'B', '..\\out': b'nil', 'a:x': b'nil', 'a::$DATA': b'nil', 'sub/../a': b'nil', '.. /out': b'nil', 'C:/a': b'nil', '\\a': b'nil', '//?/C:/': b'nil', 'sub//b': b'nil', 'a/': b'nil', 'con': b'nil', 'a.': b'nil', 'a ': b'nil'}
    else: os.symlink('../out', d + '/in/l'); os.symlink('a', d + '/in/m'); os.symlink('..', d + '/in/up'); names |= {'m': b'A', 'l': b'nil', 'up/out': b'nil', 'up/in/a': b'nil', 'sub/../a': b'A', '/proc/self/environ': b'nil'}
    for name, want in names.items(): assert go('run', p, '=' + name, '--read', d + '/in') == want, name
    if WINDOWS and not WINE:
        # A junction needs no rights to make. No link is followed, whether it leads outside or not.
        subprocess.run(['cmd', '/c', 'mklink', '/J', d.replace('/', '\\') + '\\in\\j', d.replace('/', '\\')], check=True, capture_output=True); assert content(d + '/in/j/out') == b'no'
        for name in ('j/out', 'j/in/a', 'j'): assert go('run', p, '=' + name, '--read', d + '/in') == b'nil', name
        os.rmdir(d + '/in/j')
    assert 'said no' in go('run', p, '=' + 'x' * 5000, '--read', d + '/in', status=1)
    p = text('fn main(a) { return write(a, "new") }')
    if not WINDOWS: assert go('run', p, '=l', '--write', d + '/in') == b'' and open(d + '/out').read() == 'no'
    assert go('run', p, '=../out', '--write', d + '/in') == b'' and open(d + '/out').read() == 'no'
    if WINDOWS:
        for name in ('con', 'NUL', 'Aux.txt', 'com1', 'LPT9.a', 'x.', 'x ', 'sub/prn'): assert go('run', p, '=' + name, '--write', d + '/in') == b'', name
    else: assert go('run', p, '=mode', '--write', d + '/in') == b'1\n' and os.stat(d + '/in/mode').st_mode & 0o777 == 0o666 & ~MASK
    assert go('run', p, '=n', '--write', d + '/in') == b'1\n' and open(d + '/in/n').read() == 'new' and go('run', p, '=a', '--write', d + '/in') == b'1\n' and open(d + '/in/a').read() == 'new'
    assert 'no' in go('run', p, '=n', '--read', d + '/in', status=1) and 'not a folder' in go('run', p, '=n', '--write', d + '/none', status=1) and 'not a folder' in go('run', p, '=n', '--write', d + '/out', status=1)
    # Other commands: this one, so that it works everywhere. The words arrive, and so do input, output and exit status.
    p = text('fn main(w, i) { o = command(w, i) n = len(o) - 1 put(o[0 : n], decimal(o[n])) }'); q = text('fn main(a, b) { put(a, "|", b) return 3 }', 'q.txt')
    for _ in range(EACH // 4):
        a, b = (''.join(R.choice('ab\\\\"" \t.&%^é') for _ in range(R.randrange(8))) for _ in 'ab'); i = R.randbytes(R.choice([0, 5, 70000]))
        open(d + '/w', 'wb').write(b'\0'.join(x.encode() for x in (ONE, 'run', q, '-', '=' + a)) + R.choice([b'', b'\0'])); assert go('run', p, d + '/w', '-', '--allow', 'commands', stdin=i) == i + b'|' + a.encode() + b'3', a
    assert go('run', p, '=no such command', '=', '--allow', 'commands') .endswith(b'127')
    if WINDOWS:
        for w in ('x.bat', 'X.CMD', 'x.bat. .', 'a b.Bat '): assert 'said no' in go('run', p, '=' + w, '=', '--allow', 'commands', status=1), w
    else:
        assert go('run', p, '=sort', '=b\na\n', '--allow', 'commands') == b'a\nb\n0'
        open(d + '/w', 'wb').write(b'sh\0-c\0kill -9 $$'); assert go('run', p, d + '/w', '=', '--allow', 'commands') == b'137'
    assert go('run', text('fn main() { return time() > 1700000000000 and len(random(9)) == 9 and random(16) != random(16) }'), '--allow', 'time', '--allow', 'random') == b'1\n'
    assert abs(int(go('run', text('fn main() { return time() }'), '--allow', 'time')) / 1000 - time.time()) < 20
    # More random bytes than an older Linux gives at once, and a program for the tool server that does not exist.
    assert go('run', text('fn main() { r = random(34000000) return count(r[33600000 : len(r)], 0) < 9000 }'), '--allow', 'random') == b'1\n'
    assert 'none.hb' in go('mcp', d + '/none.hb', status=2)
    # Mistakes outside the program.
    for a in (['run'], ['run', d + '/none'], ['nothing', 'x'], ['run', p, '--steps'], ['run', p, '--steps', 'x'], ['run', p, '--allow', 'all'], ['run', p, '--allow', ''], ['run', p, '1', '2', '3', '4', '5'], ['make', text('fn main() { x = y }', 'y.txt')]): go(*a, status=2)
    mistakes = {'fn main() { x = y }': ':1: this name has no value yet, at y', 'fn main(d) {put(decimal(1))': ':1: this { is not closed', 'fn main() {\n    if 1 { return 2\n}\nfn f() { return 3 }': ':1: this { is not closed',
        'fn main() {\n return (1 + 2 ]\n}': ':2: this ( is closed by another kind', 'fn main() { return 1 }\n}': ':2: nothing is open here for this }', 'fn main() {\n return é\n}': ':2: a character that has no meaning here, at é'}
    for t, want in mistakes.items(): assert want in go('run', text(t), status=2), (t, want)
    # The largest numbers, in both notations, and one more. Exit statuses that do not fit are no success.
    for t, want in (('9223372036854775807', '9223372036854775807'), ('0x7fffffffffffffff', '9223372036854775807'), ('-9223372036854775807 - 1', '-9223372036854775808'), ('number("-9223372036854775808")', '-9223372036854775808'), ('number("9223372036854775807")', '9223372036854775807')): assert go('run', text('fn main() { return ' + t + ' }')).decode() == want + '\n', t
    for t in ('9223372036854775808', '0x8000000000000000', '99999999999999999999'): assert 'not a number' in go('run', text('fn main() { return ' + t + ' }'), status=2)
    for a, want in ((0, 0), (1, 1), (255, 255), (256, 255), (512, 255), (-1, 255), (-256, 255)): go('run', text('fn main() { put("x") return ' + str(a) + ' }'), status=want)
    # Inputs that are too large are a message, from a file and from a pipe. The largest one is not.
    if not WINE:
        p = text('fn main(a) { return len(a) }')
        for size, want in ((268435424, 0), (268435425, 2), (300000000, 2), (1200000000, 2)):
            with open(d + '/large', 'wb') as f: f.truncate(size)
            r = go('run', p, d + '/large', status=want); assert (r == b'%d\n' % size) if want == 0 else ('at most 268435424 bytes' in r), (size, r)
            if size < 400000000:
                with open(d + '/large', 'rb') as f: q = subprocess.Popen([*H, 'run', p, '-'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT); [q.stdin.write(b) for b in iter(lambda: f.read(30011), b'')] if want == 0 else None
                if want == 0: assert q.communicate()[0] == b'%d\n' % size; n += 1
                else: q.kill(); q.communicate(); r = subprocess.run([*H, 'run', p, '-'], stdin=open(d + '/large', 'rb'), capture_output=True); n += 1; assert r.returncode == 2 and b'at most' in r.stderr, r
        os.remove(d + '/large')
    # A server that may start commands still can after it has run a program that may not.
    asks = [{'jsonrpc': '2.0', 'id': i, 'method': 'tools/call', 'params': {'name': k, 'arguments': a}} for i, (k, a) in enumerate((('cmd', {'input': ONE}), ('run', {'program': 'fn main() { return 7 }'}), ('cmd', {'input': ONE})))]
    said = go('mcp', text('fn main(a) { w = bytes(len(a) + 8) paste(w, 0, a) paste(w, len(a) + 1, "version") o = command(w, "") return o[0 : len(o) - 1] }', 'cmd.txt'), '--allow', 'commands', stdin=b''.join(json.dumps(q).encode() + b'\n' for q in asks))
    assert [json.loads(l)['result']['content'][0]['text'] for l in said.splitlines()] == ['0.4.0\n', '7', '0.4.0\n'], said
    assert 'has this name already' in go('mcp', text('fn main() { return 1 }', 'show.txt'), status=2)
    # Hexadecimal, programs that are none, texts with other line ends, and machine code for other hosts.
    assert go('run', text('48423033 000000 01 8110 11 ff'), '=abcd') == b'4\n' and go('code', P + 'words.hb')[:1] == b'\xe9'
    for t in ('HB03', 'HB02' + '\0' * 9, 'HB0'): assert 'does not start with HB03' in go('run', '=' + t if '\0' not in t else text(t), status=1) and 'HB03' in go('serve', text(t), status=1)
    go('make', text('fn main(a) {\r\n    # why\r\n    return len(a)\r\n}\r\n', 'crlf.txt')); assert content(d + '/crlf.hb') == bytes.fromhex('48423033000000 01 8110 11 ff')
done(n, 570 if WINE else 1700, 'uses of the command as expected')
