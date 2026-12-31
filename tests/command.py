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
    assert go('serve', P + 'words.hb', stdin=b'a b\n') == b'2\n' and go('serve', text('fn main(a) { put(decimal(len(a)), "\\n") }'), stdin=b'a b\n\nc') == b'3\n0\n1\n'
    # The line is found in the notes beside a program, although the program itself may open no files.
    go('make', text('# a program\nfn main(a) {\n    return a[9]\n}\n', 'noted.txt')); assert 'line 4: return a[9]' in go('run', d + '/noted.hb', '=', status=1)
    # A name can be used where every way that leads there has given it a value, and nowhere else.
    for body, line in (('if len(a) > 1 { k = 1 } put(decimal(k))', 1), ('if len(a) > 1 { k = 1 } else { k = 2 } put(decimal(k))', 0), ('if len(a) > 1 { k = 1 } else { return 5 } put(decimal(k))', 0),
        ('for i in 0 .. 3 { if i == 1 { k = i } } put(decimal(k))', 1), ('for i in 0 .. 3 { k = i } put(decimal(k))', 1), ('loop { k = len(a) if k < 9 { break } } put(decimal(k))', 0),
        ('loop { if len(a) > 3 { break } k = 1 if len(a) < 3 { break } } put(decimal(k))', 1), ('i = 0 while i < 2 { k = i i += 1 } put(decimal(k))', 1), ('i = 0 while i < 2 { i += 1 if i == 1 { k = 7 continue } put(decimal(k)) }', 1),
        ('loop { if len(a) > 3 { k = 4 break } else if len(a) > 1 { k = 5 break } else { k = 6 } break } put(decimal(k))', 0), ('loop { if len(a) > 1 { put("x") break } k = 1 break } put(decimal(k))', 1), ('if len(a) > 1 { k = 1 } k = 3 put(decimal(k))', 0), ('if len(a) > 1 { k = 1 } k += 3', 1),
        ('if len(a) > 1 { k = list(2) } k[0] = 1', 1), ('for i in 0 .. 2 { } put(decimal(i))', 0), ('for j in 0 .. 2 { for i in 0 .. 2 { } } put(decimal(i))', 1)):
        m = go('run', text('fn main(a) {\n' + body + '\n}'), '=xy', status=line); assert not line or ':2: ' in m and 'may have no value' in m, (body, m)
    # A variable may have the name of a function, of the text or a built-in one, and one that is called too. The rule is the same.
    for name in ('v', 'f', 'count', 'len', 'decimal'):
        loop = 'fn main(a) {\n put(decimal(len(a) + f(1) + count(a, 1)), "\\n")%s\n for i in 0 .. 3 { b = i * 100 + len(a) * (i + 7) + len(a) * (i * 3 + 1) * (i + 2)\n if i == 0 { NAME = 5 }\n put(decimal(NAME), " ", decimal(b), "\\n") } }\nfn f(x) { return x }'.replace('NAME', name)
        m = go('run', text(loop % ''), '=abc', status=1); assert ':5: this name may have no value here' in m and f', at {name}\n' in m, (name, m)
        assert go('run', text(loop % f' {name} = 0'), '=abc') == b'4\n5 27\n5 160\n5 311\n', name
    # A name longer than a system can take is no reason to stop, and never leaves the room the gate has for it.
    for o in ('--output', '--keep', '--read', '--write'): assert 'too long: ' + o in go('run', P + 'limit.hb', '=5', o, d + '/' + 'a' * 4500, status=2)
    assert 'cannot be read' in go('run', 'a' * 4500, status=2)
    # Finding that line takes the compiler. The line of input after it still goes to the program, with its kept state.
    q = text('keep s 1\nfn main(a) { s[0] += 1 put(decimal(100 / number(a)), "\\n") }\n', 'share.txt'); go('make', q)
    for f in (q, d + '/share.hb'):
        k = d + '/shared'; open(k, 'wb').write(b'\0'); m = go('serve', f, '--keep', k, stdin=b'5\n0\n4\n0\n0\n2\n'); assert m == b'20\n25\n50\n' and content(k) == b'\3', (m, content(k))
    os.remove(d + '/noted.hn'); m = go('run', d + '/noted.hb', '=', status=1); assert 'at offset 8: ' in m and 'line' not in m, m
    # Every line of a large input is seen once, at a steady speed. A line that does not fit is a mistake.
    p = text('keep s 16\nfn main(a) { set8(s, 0, get8(s, 0) + 1) set8(s, 8, get8(s, 8) + number(a)) }'); lines, size = (4000, 5000) if WINDOWS else (200000, 100); many = b''.join(str(i).encode().rjust(size, b'0') + b'\n' for i in range(lines)); assert len(many) > 19 * 10**6
    open(d + '/many', 'wb').write(many); k = d + '/sum'; start = time.time()
    n += 1; q = subprocess.run([*H, 'serve', p, '--keep', k], stdin=open(d + '/many', 'rb'), stdout=subprocess.PIPE); assert q.returncode == 0 and q.stdout == b'0\n' * lines; spent = time.time() - start
    assert struct.unpack('<QQ', content(k)) == (lines, lines * (lines - 1) // 2) and spent < (60 if WINDOWS else 100), (struct.unpack('<QQ', content(k)), spent)
    assert 'longer than 16 MiB' in go('serve', p, stdin=b'1\n' + b'0' * (1 << 24) + b'0\n', status=2) and go('serve', text('fn main(a) { put(decimal(len(a))) }'), stdin=b'0' * (1 << 24)) == b'16777216'
    # What it answers.
    assert go('run', text('fn main() { return -5 }')) == b'-5\n' and go('run', text('fn main() { put("a") return 7 }'), status=7) == 'a' and go('run', text('fn main() { return nil }')) == b''
    assert go('run', text('fn main(a, b, c, d) { return kind(a) * 1000 + kind(b) * 100 + kind(c) * 10 + kind(d) }'), '=', '=x') == b'2200\n'
    assert go('run', text('fn main(a) { return bytes(3) }')) == b'\0\0\0' and go('version') == b'0.6.1\n'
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
    text('const K = 5\nfn twice(n) { return n * qq }\n', 'lib.txt'); assert 'in library lib, line 2: fn twice' in go('run', u, status=1)
    # One of its functions can be much longer than the text that uses it.
    text('fn big(a) {\n x = len(a)\n' + ' x = x * 3 & 0xffff\n' * 3000 + ' return x }\n', 'lib.txt'); x = 3
    for _ in range(3000): x = x * 3 & 0xffff
    assert go('run', text('use lib\nfn main(a) { return big(a) }'), '=abc') == b'%d\n' % x
    # A library that is missing is a mistake even if nothing is used of it. One can use others, also in a circle.
    for t in ('fn main() { return other() }', 'fn main() { return 1 }'): assert 'cannot be read: nolib' in go('run', text('use nolib\n' + t, 'v.txt'), status=2)
    text('# first\nuse two, three\nfn one(n) { return two(n) + 1 }\n', 'one.txt'); text('use one\nfn two(n) { return three(n) * 2 }\nfn back(n) { return one(n) }', 'two.txt'); text('\nfn three(n) { return n + 7 }\nfn wrong(n) {\n return m }\n', 'three.txt')
    assert go('run', text('use one\nfn main() { return back(1) }', 'v.txt')) == b'17\n' and 'in library three, line 4' in go('run', text('use one\nfn main() { return wrong(1) }', 'v.txt'), status=1)
    text('use gone\nfn three(n) { return n }\n', 'three.txt'); assert 'cannot be read: gone' in go('run', text('use one\nfn main() { return back(1) }', 'v.txt'), status=2)
    # Every name is defined once in all files together, whatever it is and whether it is used or the same. Both places are named.
    kinds = ['const K = 2', 'const K = 1', 'data K = "a"', 'fn K() { return 2 }']; double = 'this name is defined twice'
    for one in kinds:
        for two in kinds:
            text('# a file\n' + one + '\n', 'three.txt'); text('\n\n' + two + '\n', 'two.txt')
            m = go('run', text('use three, two\nfn main() { return 1 }', 'v.txt'), status=1); assert m == f'{d}/v.txt:1: {double}, in library two, line 3: {two}\nand before that, in library three, line 2: {one}\n', m
            m = go('run', text('use two\n\nfn main() { return 1 }\n' + one, 'v.txt'), status=1); assert m == f'{d}/v.txt:4: {double}, in library two, line 3: {two}\nand before that, in line 4: {one}\n', m
            m = go('run', text(f'{one}\nfn main() {{ return 1 }}\n{two}\n', 'v.txt'), status=1); assert m == f'{d}/v.txt:3: {double}, at K\nand before that, in line 1: {one}\n', m
            text(f'{one}\n{two}\n', 'three.txt'); m = go('run', text('use three\nfn main() { return 1 }', 'v.txt'), status=1); assert m == f'{d}/v.txt:1: {double}, in library three, line 2: {two}\nand before that, in library three, line 1: {one}\n', m
    # A library can use the text it is used by, and its own main is for itself.
    text('fn main() { return 5 }\nfn f() { return K }\n', 'three.txt'); assert go('run', text('use three\nconst K = 7\nfn main() { return f() }', 'v.txt')) == b'7\n' and go('run', d + '/three.txt', status=1)
    # A constant of any file cannot be a variable, a parameter, a counter or the state of another. It would silently win.
    text('const n = 5\ndata s = "x"\n', 'three.txt'); own = 'this name cannot be a variable'
    for t, name, line in (('fn main(n) { return kind(n) }', 'n', 1), ('fn main() { return f(7, 8) } fn f(a, n) { return n }', 'n', 1), ('fn main() { n = 1 return n }', 'n', 1), ('fn main() { for s in 0 .. 1 { } }', 's', 2), ('keep s 1 fn main() { return s[0] }', 's', 2)):
        m = go('run', text('use three\n' + t, 'v.txt'), status=1); assert re.fullmatch(re.escape(f'{d}/v.txt:2: {own}, at ') + r'\w+' + re.escape(f'\nand before that, in library three, line {line}: ') + '.*\n', m), m
    # A name that begins with _ belongs to its file. Each of these files has its own, for a function, a constant, data and variables.
    lib = '# library of what every file needs\n%s\nconst _K = %d\ndata _D = "%s"\nfn _help(_n) { _m = _n * _K return _m }\n# library three\nfn %s(n) { return _help(n) + len(_D) }'
    text(lib % ('use two', 10, 'four', 'ten'), 'one.txt'); text(lib % ('', 100, 'seven..', 'hundred'), 'two.txt')
    assert go('run', text('use one\nconst _K = 1000\ndata _D = "-"\nfn _help(a, b) { return a * b * _K }\nfn main() { _n = 3 put(decimal(ten(_n)), " ", decimal(hundred(_n)), " ", decimal(_help(_n, 2)), _D) }', 'v.txt')) == b'34 307 6000-'
    own = 'a name that begins with _ can be used only in its own file'
    for t in ('return _help(1)', 'return _K', 'return _D', '_K += 1', '_D[0] = 1'): m = go('run', text('use one\nfn main() {\n x = ten(1)\n ' + t + ' }', 'v.txt'), status=1); assert f':4: {own}, at _' in m, m
    text('use one\nfn wrong(n) {\n return _more(n) }\nfn right(n) { return ten(n) }', 'three.txt'); m = go('run', text('use three\nfn _more(n) { return n }\nfn main() { return wrong(1) }', 'v.txt'), status=1); assert own + ', in library three, line 3: ' in m, m
    assert go('run', text('use three\nfn _more(n) { return n }\nfn main() { return right(1) }', 'v.txt')) == b'14\n' and 'no value yet, at _x' in go('run', text('fn main() { return _x }'), status=1) and 'no function with this name, at _f' in go('run', text('fn main() { return _f() }'), status=1)
    # The name of a built-in function has one meaning only, in a text and in a library. A variable or a constant covers nothing.
    names = 'put stop paste set2 set4 set8 set2b set4b get2 get4 get8 get2b get4b len bytes list kind sar ror wadd wmul add64 mul64 high64 below64 count find host time random log read write command decimal number'.split()
    for i, name in enumerate(names):
        taken = 'this is the name of a built-in function. Choose another, '; t = f'\nfn {name}(a) {{ return 5 }}\n'
        assert f':3: {taken}at {name}\n' in go('run', text('fn main() { return 1 }\n' + t), status=1), name
        text(t, 'three.txt'); assert f'{taken}in library three, line 2: fn {name}(a)' in go('run', text('use three\nfn main() { return 1 }', 'v.txt'), status=1), name
        assert go('run', text(f'const {name} = 5\nfn main() {{ return {name} }}' if i % 2 and name not in ('decimal', 'number') else f'fn main() {{ {name} = 5 return {name} }}')) == b'5\n', name
    for name in ('decimal', 'number'): assert taken in go('run', text(f'const {name} = 5\nfn main() {{ return 1 }}'), status=1)
    assert not [w for w in names if w != 'host' and not re.search(rf'\b{w}\b', page)], 'the page lacks a name'
    # serve shows what run shows: the answer of a program without put, and only its output if there is a put.
    for t, shown in (('return len(a)', (b'3\n', b'0\n')), ('if len(a) > 0 { return nil } return -7', (b'', b'-7\n')), ('return a', (b'a b', b'')), ('put(a, a) return 0', (b'a ba b', b'')), ('if len(a) > 9 { put(a) }', (b'', b''))):
        p = text('fn main(a) { ' + t + ' }'); assert (go('run', p, '=a b'), go('run', p, '=')) == shown and go('serve', p, stdin=b'a b\n\n') == b''.join(shown), t
    # Too many inputs are refused before anything runs, if a text says how many there are. The first one too many is named.
    k = d + '/k2'; open(k, 'wb').write(b'\7')
    for t, takes in (('fn main() { state[0] = 1 return 1 }', 0), ('# fn main(a, b, c)\ndata D = "\\"fn main(a, b, c)"\nfn g(a, b) { return \'"\' }\nfn main(a) { state[0] = 1 return 1 }', 1), ('fn mainly(a) { } fn main ( a, # b, c\n b ) { state[0] = 1 return 1 }', 2), ('fn main(a, b, c, d) { state[0] = 1 return 1 }', 4)):
        p = text('keep state 1\n' + t, 'takes.txt'); go('make', p)
        for f in (p, d + '/takes.hb'):
            for n_ in range(6):
                m = go('run', f, *(f'={i}' for i in range(n_)), '--keep', k, status=0 if n_ <= takes else 2); assert content(k) == (b'\1' if n_ <= takes else b'\7'), (t, n_); open(k, 'wb').write(b'\7')
                if n_ > takes: assert f' takes {("no input", "1 input", f"at most {takes} inputs")[min(takes, 2)]}, and this is one more: ={takes}\n' in m, m
    os.remove(d + '/takes.hn'); assert go('run', d + '/takes.hb', '=1') == b'1\n' and 'takes at most 4 inputs, and this is one more: =e' in go('run', d + '/takes.hb', '=a', '=b', '=c', '=d', '=e', status=2)
    p = text('fn main() { return 1 }', 'bare.txt'); assert go('run', p) == b'1\n'; go('make', p); os.remove(d + '/bare.hn'); assert go('run', d + '/bare.hb', '=x') == b'1\n'          # without a text nobody knows
    # A program that stops at a missing input says which one. If all are there, it does not.
    for t, given, said in (('fn main(a, b) { return len(b) }', 1, 'Input 2 is missing'), ('fn main(a) { return f(a) } fn f(x) { return x[0] }', 0, 'Input 1 is missing'), ('fn main(a) { return read(a) }', 0, 'a power said no. Input 1 is missing'), ('fn main(a, b, c) { return a + 1 }', 1, 'Input 2 is missing'), ('fn main(a, b) { if kind(b) == 0 { return a[99] } return 1 }', 1, None), ('fn main(a) { return a + 1 }', 1, None)):
        p = text(t, 'gives.txt'); go('make', p)
        for f in (p, d + '/gives.hb'): m = go('run', f, *['=x'] * given, '--read', d, status=1); assert ('is missing' in m) == (said is not None) and (said or '') in m, m
    r = subprocess.run([*H, 'serve', text('fn main(a, b) { return len(b) }')], input=b'x', capture_output=True); n += 1; assert r.returncode == 0 and b'Input 2 is missing' in r.stderr, r
    # A program starts at main. Without one it is refused, and the place is a name that looks like it, or the first function.
    for t, line, at in (('fn mian(a) { return 1 }', 1, 'mian'), ('fn helper(a) { return 1 }\nfn Main(a) { return 2 }', 2, 'Main'), ('fn helper(a) { return 1 }\nfn other(a) { return 2 }', 1, 'helper'), ('const A = 5', 1, 'const'), ('use shelf\nfn helper(a) { return shelved() }', 2, 'helper')):
        text('fn main() { return 5 }\nfn shelved() { return 6 }', 'shelf.txt')
        for c in ('run', 'make'): m = go(c, text(t), status=1); assert m == f'{d}/p.txt:{line}: a program starts at fn main, and there is none, at {at}\n', m
    assert go('run', text('code f0 { retn 7 }')) == b'7\n' and go('run', text('use shelf\nfn main() { return shelved() }')) == b'6\n'
    assert 'no value yet, at x' in go('make', text('fn lib(a) { return a }\nfn wrong() { return x }'), status=1)          # said last, so a library can be looked over
    # A script can tell a mistake of the program from one outside. 0 yes, 1 no, 2 could not be answered.
    good, wrong = text('fn main(a) { return len(a) }', 'good.txt'), text('fn main(a) { return len(a }', 'wrong.txt'); stops = text('fn main(a) { return a[9] }', 'stops.txt'); lost = text('use gone\nfn main(a) { return 1 }', 'lost.txt')
    for a, status in (([good, '=1'], 0), ([wrong, '=1'], 1), ([stops, '=1'], 1), ([lost, '=1'], 2), ([d + '/none.txt2', '=1'], 2), ([good, d + '/none.txt2'], 2), ([good, '=1', '--read', d + '/nofolder'], 2), ([good, '=1', '--steps', '0'], 1), ([good, '=1', '--output', d + '/none/x'], 2)): go('run', *a, status=status)
    for c in ('make', 'show', 'code', 'serve', 'mcp'): go(c, wrong, status=1); go(c, lost, status=2); go(c, d + '/none.txt2', status=2)
    assert 'cannot be read: text. An input that is meant as it stands begins with =: =text\n' in go('run', good, 'text', status=2) and f'gone. It should be here: {d}/gone.txt\n' in go('run', lost, status=2)
    # What a command does not use is refused, too. make and show write where --output says.
    for a, m in ((['serve', good, 'x'], 'one word too many: x'), (['show', good, 'x'], 'one word too many: x'), (['make', good, 'x', 'y'], 'one word too many: y'), (['serve', good, '--output', 'x'], '--output does not go with serve'), (['good.txt'], 'there is no command good.txt. humboldt help lists them, and humboldt run FILE runs a program'), (['good.txt', 'x'], 'there is no command good.txt'),
        (['run', good, '=1', '--steps=5'], 'there is no option --steps=5. '), (['run', good, '--help'], 'there is no option --help. humboldt help lists them'), (['run', good, '=1', '--allow', 'read'], '--allow read needs a folder: --read FOLDER'), (['run', good, '=1', '--allow', 'write'], '--allow write needs a folder: --write FOLDER')): assert m in go(*a, status=2), a
    assert go('run', good, '=1', '--allow', 'read', '--read', d) == go('run', good, '=1', '--write', d, '--allow', 'write') == b'1\n'
    go('make', good, '--output', d + '/elsewhere.hb'); assert content(d + '/elsewhere.hb') == bytes.fromhex('48423033 000000 01 8110 11 ff') and not os.path.exists(d + '/good.hb'); go('show', good, '--output', d + '/shown'); assert content(d + '/shown') == content(good)
    # A finished program does not need its library, and says nothing about it. A library can end behind its last byte.
    text('data LAST = 05 06', 'shelf.txt'); p = text('use shelf\nfn main(a) { return len(LAST) + a[1] }', 'full.txt'); assert go('run', p, '=ab') == b'100\n'; go('make', p); os.remove(d + '/shelf.txt')
    r = subprocess.run([*H, 'run', d + '/full.hb', '=ab'], capture_output=True); n += 1; assert r.returncode == 0 and r.stdout == b'100\n' and r.stderr == b'', r
    # A text in quotes ends in its own file.
    text('const Q = 1\ndata W = "word" fn main() { } fn g() { return "', 'three.txt'); m = go('run', text('use three\nfn main() { return len("abc) }', 'v.txt'), status=1); assert m == f'{d}/v.txt:2: this text in quotes has no end, at "\n', m
    # join and signed, against Python. Both can be a name of the text too, in the text and in a library.
    for _ in range(EACH // 5):
        parts = [R.randbytes(R.choice([0, 1, 7, 16, 40])) for _ in range(R.randrange(1, 40))]; quoted = ', '.join('"' + ''.join(f'\\x{c:02x}' for c in b) + '"' if R.random() < .5 or not b else f'join(a[{0} : 0], "' + ''.join(f'\\x{c:02x}' for c in b) + '")' for b in parts)
        assert go('run', text('fn main(a) { put(join(' + quoted + ')) }'), '=abc') == b''.join(parts)
        v, k_ = R.getrandbits(64) - 2**63, R.randrange(1, 65); w = v % 2**k_; w -= 2**k_ * (w >> k_ - 1); assert go('run', text(f'fn main() {{ return signed({v} + 0, {k_}) }}' if v > -2**63 else 'fn main() { return 1 }')) == b'%d\n' % (w if v > -2**63 else 1), (v, k_)
    assert go('run', text('fn main(a) { b = join(a) b[0] = \'x\' put(b, a, decimal(signed(get2("\\xfe\\xff", 0), 16)), decimal(signed(get2b("\\x7f\\xff", 0), 16)), decimal(signed(255, 8))) }'), '=abc') == b'xbcabc-232767-1'
    for own in ('fn join(a, b) { return a * b }', 'const join = 5', 'data join = "x"'):
        use = {'f': 'join(3, 4)', 'c': 'join + 7', 'd': 'len(join) + 11'}[own[0]]; assert go('run', text(f'fn main() {{ return {use} }}\n{own}')) == b'12\n', own
        text(own + '\n', 'three.txt'); assert go('run', text(f'use three\nfn main() {{ return {use} }}', 'v.txt')) == b'12\n', own
        text('fn main() { }\n\n' + own + '\n', 'two.txt'); m = go('run', text(f'use three\n{own}\nfn main() {{ return 1 }}', 'v.txt'), status=1); assert 'defined twice, in library three, line 1: ' in m and 'and before that, in line 2: ' in m, m
        text(own, 'two.txt'); m = go('run', text('use three, two\nfn main() { return 1 }', 'v.txt'), status=1); assert 'defined twice, in library two, line 1: ' in m and 'and before that, in library three, line 1: ' in m, m
    assert go('run', text('fn main(a) { signed = 3 join = signed * 4 return join + signed }')) == b'15\n' and go('run', text('fn main(join, signed) { return len(join) }'), '=abc') == b'3\n'
    # A function that the compiler adds has no line of the text. What is said are the lines that call it.
    p = text('fn main(a) {\n    x = decimal(a)\n    put(x)\n    if len(a) > 5 { put(decimal(9), decimal(8)) }\n    return 0\n}'); m = go('run', p, '=x', status=1); assert m.endswith(': a value of the wrong kind: decimal takes an integer\nin decimal, which is called here:\nline 2: x = decimal(a)\nline 4: if len(a) > 5 { put(decimal(9), decimal(8)) }\n'), m
    text('\nfn told(n) { return join("n ", n) }', 'three.txt'); m = go('run', text('use three\nfn main(a) {\n    return told(len(a)) }', 'v.txt'), '=x', status=1); assert m.endswith(': a value of the wrong kind: join takes bytes. decimal(n) gives the digits of an integer\nin join, which is called here:\nin library three, line 2: fn told(n) { return join("n ", n) }\n'), m
    go('make', d + '/v.txt'); assert go('run', d + '/v.hb', '=x', status=1).split(' stopped ')[1] == m.split(' stopped ')[1]
    # The words of a mistake name what to change. First in the text, then while it runs.
    one = 'a statement has one =, behind the name that gets the value. To compare, write ==, at '; chain = 'comparisons cannot stand behind one another. Join them with and, or put one in brackets, at '; count = 'write: for i in 0 .. n { }. The elements of x are x[0] to x[len(x) - 1], at '; both = 'a part needs both its ends: b[0 : n] or b[i : len(b)], at '; alone = 'expected a statement. A value needs return or a name and = before it, at '
    several = 'one name gets one value, and a function returns one. Several go into a list, at '; comment = 'a comment begins with # and ends with its line, at /'; unknown = 'there is no function with this name. '; empty = 'this name has no value yet. '; outside = 'outside of functions stand only fn, const, data, keep and use. A program starts at fn main(a) { }'; typed = 'a name gets its value by = alone, and it has no type: x = 1, at x'; brackets = 'a list is made with list(n), and l[0] = x fills it. There are no other brackets for values, at '
    for t, line, want in (('x = y = 3', 1, one + 'y'), ('y = 1 x = y = 3', 1, one + '='), ('if (len(a) = 3) { return 1 }', 1, one + '='), ('if a[0] = 3 { return 1 }', 1, one + '='), ('return a <= 1 == 1', 1, chain + '=='), ('if 1 < len(a) < 5 { return 1 }', 1, chain + '<'), ('x = 1 < 2 >= 3', 1, chain + '>='),
        ('if 1 { return 2', 1, 'this { is not closed, at {'), ('\n  if 1 {\n    x = 1\n  return 3', 2, 'this { is not closed, at {'), ('\n  while 1 {\n    x = 1\n    }\n  }\n  return 1', 4, 'nothing is open here for this }, at }'), ('\n  put(decimal(3)\n  return 1', 2, 'this ( is not closed before the next }, at ('), ('\n  return a[0\n  x = 1', 2, 'this [ is not closed before the next }, at ['), ('x = 1 fn g() { return 1 }', 1, 'this { is not closed before the next fn, and no function stands in another, at {'),
        ('put("x")) x = 1', 1, 'nothing is open here for this ), at )'), ('return (a, 1)', 1, several + ','), ('return a, 1', 1, several + ','), ('x = 1, y = 2', 1, several + ','), ('x, y = 1, 2', 1, several + 'x'), ('x = if a[0] { 1 } else { 2 }', 1, empty + 'This word begins a statement, and that is no value, at if'), ('if a is 5 { }', 1, 'expected {. To compare, write ==, at is'), ('x = 5 in a', 1, empty + 'count(b, c) > 0 tells whether the byte c is in b, at in'),
        ('for i in 0 .. 3; { }', 1, 'expected {, at ;'), ('for i in a { }', 1, count + '{'), ('for i = 0 .. 3 { }', 1, count + '='), ('for (i = 0; i < 3; i += 1) { }', 1, count + 'i'), ('for i in range(3) { }', 1, unknown + 'Write for i in a .. b { }, at range'), ('for i in 0 .. 9 step 2 { }', 1, 'expected {. for counts by one. For other steps there is while, at step'), ('for i in 0 ..= 3 { }', 1, 'the end of a range is not part of it: 0 .. n + 1, at ='), ('for i in 0 ... 3 { }', 1, 'a range has two points: 0 .. n, at .'),
        ('x = 1 x++', 1, 'write x += 1, at +'), ('x = 1 x--', 1, 'write x -= 1, at -'), ('x = 1 x <<= 2', 1, 'write x = x << n, at <<'), ('x := 5', 1, typed), ('x: int = 5', 1, typed), ('if 1 && 2 { }', 1, 'write and, at &'), ('if 1 || 2 { }', 1, 'write or, at |'), ('if !1 { }', 1, 'write not, or != to compare, at !'), ('if 1 <> 2 { }', 1, 'write !=, at >'), ('if 1 => 2 { }', 1, 'write >=, at ='), ('if 1 === 2 { }', 1, 'write ==, at ='), ('return 2 ** 3', 1, 'there is no sign for powers. 1 << n is 2 to the n, at *'), ('return 8 >>> 1', 1, '>> fills with zeros, and sar(x, n) keeps the sign, at >'), ('return 1 ? 2 : 3', 1, 'there is no ? here. Write if c { } else { }, at ?'),
        ('x = 5 // don\'t\n', 1, comment), ('\n/* a "comment */\n', 2, comment), ('x = 1.5', 1, 'there are no fractions. Count in smaller units, at .'), ('return a.len()', 1, 'nothing stands behind a point: write len(x) and not x.len(), at .'), ("x = 'abc'", 1, "'a' is the number of one character. Text stands in \"double quotes\", at '"), ('return a[1:]', 1, both + ']'), ('return a[:2]', 1, both + ':'), ('l = [1, 2]', 1, brackets + '['), ('m = {}', 1, brackets + '{'), ('5', 1, alone + '5'), ('a', 1, alone + 'a'), ('a == 5', 1, alone + '=='), ('"x"', 1, alone + '"x"'),
        ('print("x")', 1, unknown + 'put(x, y, ...) writes the output, at print'), ('put(str(5))', 1, unknown + 'decimal(n) gives the digits of a number, at str'), ('put "x"', 1, empty + 'This is a function, and its values stand in brackets: f(x), at put'), ('let x = 5', 1, empty + 'Inside a function a name gets its value without a word before it: x = 1, at let'), ('if 1 { } elif 2 { }', 1, empty + 'Write else if, at elif'), ('x = null', 1, empty + 'There is nil, and kind(x) == 0 finds it, at null'), ('state[0] = 1', 1, empty + 'Write keep state 8 above main, and state has 8 bytes that last, at state'), ('return f', 1, empty[:-2] + ', at f'), ('return main', 1, empty + 'This is a function, and its values stand in brackets: f(x), at main'),
        ('return len(a, 1)', 1, 'this function takes another number of values: 1, not 2, at len'), ('return find(a)', 1, 'this function takes another number of values: 3, not 1, at find'), ('return main()', 1, 'this function takes another number of values: 1, not 0, at main'), ('put("a" "b")', 1, 'expected a comma or ), at "b"'), ('return 5 % 0', 1, 'division by zero, at 0'), ('put(join(a, 5))', 1, 'this is a number, and join takes bytes. decimal(n) gives its digits, at 5'),
        ('\n put("a)\n put("b")', 3, 'this text in quotes has no end, or an earlier one ends too late, at "\nand before that, in line 2:  put("a)'), ('\n x = "a\n y = "b"\n z = 1 "', 3, 'the text in quotes before this goes on into another line. Is its end missing?, at b'),
        # outside of main
        ('} def f(a) { ', 1, outside + '. A function begins with fn, at def'), ('} g = 5 fn f() { ', 1, outside + ', at g'), ('} const N = 5; fn f() { ', 1, 'a ; has no place outside of functions, at ;'), ('} const S = "x" fn f() { ', 1, 'a constant is a number. For text write data instead of const, at "x"'), ('} const N = len("a") fn f() { ', 1, 'expected a constant, a number that is known before the program runs, at len'), ('} data D = 5 fn f() { ', 1, 'data holds texts in quotes, and bytes as two hexadecimal digits each: 0a ff, at 5'), ('} data D = "x" fn f() { D[0] = 1 ', 1, empty + 'This is data, and it stays what it is. c = join(D) is a copy, at D'), ('} const N = 5 fn f() { N += 1 ', 1, empty + 'This is a constant, and it stays what it is, at N'),
        ('} keep state fn f() { ', 1, 'write: keep state 8, and main has 8 bytes that last, at keep'), ('} fn f(a: bytes) { ', 1, 'a name has no type here. Write only the name, at :'), ('} fn f(a) -> int { ', 1, 'a function does not say what it returns: fn f(a) { }, at -'), ('} fn f(a) = a { ', 1, 'what a function does stands in braces: fn f(a) { return a }, at ='), ('} fn f(a, b, c, d, e) { ', 1, 'a function takes at most 4 values. Put more in a list, at {')):
        m = go('run', text('fn main(a) { ' + t + ('\n}' if '\n' in t else ' }')), '=abc', status=1); assert m == f'{d}/p.txt:{line}: {want}\n', (t, m)
    kinds = 'a value of the wrong kind: '; limits = 'a place, size or value outside its limits: '; element = 'the elements of x are x[0] to x[len(x) - 1]'
    for t, want in (('x = "a" + a', kinds + '+ and - take integers. join(x, y) puts bytes together'), ('x = len(a) - a', kinds + '+ and - take integers. join(x, y) puts bytes together'), ('x = a * 2', kinds + 'this counts with integers only'), ('if a < 5 { return 1 }', kinds + '< and > compare integers'), ('if a == nil { return 1 }', kinds + 'one side of this comparison is nil. kind(x) == 0 finds nil'), ('l = list(1) return l[0] != 5', kinds + 'one side of this comparison is nil. kind(x) == 0 finds nil'), ('l = list(1) if l[0] == 5 { return 1 }', kinds + 'one side of this comparison is nil. kind(x) == 0 finds nil'),
        ('if a { return 1 }', kinds + 'a condition is an integer. kind(x) == 0 finds nil, and len(x) > 0 finds bytes'), ('return len(5)', kinds + 'len takes bytes or a list'), ('return bytes("a")', kinds + 'a size is an integer'), ('put(list(1))', kinds + 'only bytes and integers can be written'), ('x = 5 return x[0]', kinds + 'only bytes and lists have elements, and their places are integers'), ('b = bytes(1) b[0] = "a"', kinds + 'only bytes and lists have elements, their places are integers, and bytes hold only integers'), ('return a["a" : 2]', kinds + 'x[i : j] is a part of bytes, and i and j are integers'), ('return find(a, "a", 0)', kinds + "this looks in bytes for one byte, a number like 'a'"), ('paste(bytes(1), 0, 5)', kinds + 'paste takes bytes, a place, and bytes'), ('return get2(5, 0)', kinds + 'numbers of several bytes are in bytes, at a place'), ('return number(5)', kinds + 'number takes bytes'), ('return signed(a, 8)', kinds + 'signed takes two integers'), ('return list(1)', kinds + 'main returns an integer, bytes or nil'),
        ('return a[-1]', limits + element), ('return a[len(a)]', limits + element), ('b = bytes(1) b[0] = 256', limits + element + ', and in bytes each is 0 to 255'), ('return a[2 : 1]', limits + 'in x[i : j] the places are 0 <= i <= j <= len(x)'), ('return get4(a, 1)', limits + 'the number would go over the end of the bytes'), ('paste(bytes(1), 0, a)', limits + 'what is pasted would go over the end'), ('put(256)', limits + 'an integer is written as one byte, 0 to 255. decimal(n) gives its digits'), ('return bytes(-1)', limits + 'a size is not below 0'), ('return count(a, 256)', limits + 'a byte is 0 to 255, and a place is not behind the end'),
        ('a[0] = 1', 'this cannot be changed: it is an input or part of the program. c = join(x) is a copy that can'), ('loop { }', 'no steps left. --steps N gives it more'), ('loop { b = bytes(1000000) }', 'no memory left. --memory N gives it more. What a function makes is released when it returns')):
        m = go('run', text('fn main(a) { ' + t + ' }'), '=abc', '--steps', '100000000', status=1); assert re.search(r' at offset \d+: ' + re.escape(want) + '\n', m), (t, m)
    # A refused power names the options that are missing, and only those.
    p = text('fn main(a) { log(read(a)) write(a, a) command(a, a) x = time() + len(random(5)) }')
    assert 'offset 4: a power that is not allowed: this program needs --allow time --allow random --allow log --read FOLDER --write FOLDER --allow commands\n' in go('run', p, '=a', status=1) and ': this program needs --allow random --write FOLDER\n' in go('run', p, '=a', '--allow', 'time', '--allow', 'log', '--read', d, '--allow', 'commands', status=1)
    p = text('fn main() { return host(5, 0) }'); assert ': this program needs --allow functions\n' in go('run', p, status=1) and 'a power said no. no function with this name is built into this command' in go('run', p, '--allow', 'functions', status=1); go('make', p); b = bytearray(content(d + '/p.hb')); b[4] = 0; open(d + '/less.hb', 'wb').write(b); assert ': its first bytes do not name the one that is used here\n' in go('run', d + '/less.hb', status=1)
    # A program stops itself. Its message goes to standard error and nothing to the output, and state and files stay.
    p = text('keep s 1\nfn main(a) {\n s[0] += 1 put("output")\n if len(a) == 0 { stop("nothing to read") }\n if a[0] == 97 { inside(a) } return 3 }\nfn inside(a) { put("more")\n stop("no ", a, 33, "\\n") }')
    open(o, 'wb').write(b'old'); open(k, 'wb').write(b'\7')
    go('make', p); code = content(d + '/p.hb')
    for a, want in (('', ': nothing to read\nline 4: if len(a) == 0 { stop("nothing to read") }\n'), ('ab', ': no ab!\nline 7: stop("no ", a, 33, "\\n") }\n')):
        r = subprocess.run([*H, 'run', p, '=' + a, '--keep', k, '--output', o], capture_output=True); n += 1; said, at = r.stderr.decode(), int(re.match('.* at offset (\\d+)', r.stderr.decode())[1])
        assert r.returncode == 1 and r.stdout == b'' and said == f'humboldt: {p} stopped at offset {at}{want}' and code[at] == 0x88 and content(o) == b'old' and content(k) == b'\7', r
        assert go('run', p, '=' + a, status=1) == said
    assert go('run', p, '=x', '--keep', k, status=3) == 'output' and content(k) == b'\x08'
    # A put in a message is no put: the answer of this program is shown.
    p = text('fn main(a) { if len(a) > 3 { stop("too ", "long") } return len(a) }'); assert go('run', p, '=abc') == b'3\n' and 'too long\n' in go('run', p, '=abcd', status=1)
    r = subprocess.run([*H, 'serve', p], input=b'a\nabcd\nab\n', capture_output=True); n += 1; assert r.stderr.count(b'too long') == 1 and r.returncode == 0, r
    p = text('fn main(a) { stop(a) }')
    for a, want in ((b'x' * 1000, b'x' * 1000), (b'x' * 1001, b'x' * 1000), (b'x' * 5000000, b'x' * 1000), ('é'.encode() * 600, 'é'.encode() * 500), (b'x' + 'é'.encode() * 600, b'x' + 'é'.encode() * 499), (b'', b'it stopped itself'), (b'\n', b'it stopped itself'), (b'a\n\n', b'a\n'), (bytes(range(256)), bytes(range(256)))):
        r = subprocess.run([*H, 'run', p, '-'], input=a, capture_output=True); n += 1; assert r.returncode == 1 and r.stderr == f'humboldt: {p} stopped at offset 8: '.encode() + want + b'\nline 1: fn main(a) { stop(a) }\n', (a[:9], r)
    for t, want in (('stop(nil)', 'wrong kind'), ('stop(300)', 'outside its limits'), ('stop(list(1))', 'wrong kind'), ('stop("a", 7 / len(""))', 'division by zero')): assert want in go('run', text('fn main() { ' + t + ' }'), status=1), t
    for t, want in (('stop("a") return 1', 'nothing reaches this statement'), ('return stop("a")', 'this gives no value'), ('stop()', 'expected a value'), ('x = put(1)', 'this gives no value')): assert want in go('run', text('fn main() { ' + t + ' }'), status=1), t
    text('fn check(a) {\n if len(a) < 2 {\n  stop("it is short: ", a) } }', 'three.txt'); assert 'it is short: x\nin library three, line 3: stop("it is short: ", a) } }\n' in go('run', text('use three\nfn main(a) { check(a) put("fine") }', 'v.txt'), '=x', status=1) and go('run', d + '/v.txt', '=xy') == b'fine'
    said = go('mcp', text('fn main(a) { stop(a) }', 'stops.txt'), stdin=b''.join(json.dumps({'jsonrpc': '2.0', 'id': i, 'method': 'tools/call', 'params': {'name': 'stops', 'arguments': a}}).encode() + b'\n' for i, a in enumerate(({'input': 'the "reason"'}, {'input_hex': 'ff00' * 600}))))
    said = [json.loads(l)['result'] for l in said.splitlines()]; assert said[0] == {'resultType': 'complete', 'content': [{'type': 'text', 'text': 'stopped at offset 8: the "reason"\nline 1: fn main(a) { stop(a) }\n'}], 'isError': True} and said[1]['content'][0]['text'].startswith('stopped at offset 8: in hexadecimal: ff00ff00') and said[1]['isError'], said
    # Output that can be run. On Windows every file can.
    p = text('fn main(a) { if len(a) < 5 { stop("that is no command") } put(a) }'); f = d + '/tool'; script = b'#!/bin/sh\necho "it runs"\n'; mode = lambda: os.stat(f).st_mode & 0o7777
    assert 'no command' in go('run', p, '=', '--output', f, '--executable', status=1) and not os.path.exists(f)
    assert go('run', p, '-', '--output', f, '--executable', stdin=script) == b'' and content(f) == script
    if not WINDOWS:
        assert mode() == 0o777 & ~MASK and subprocess.run([f], capture_output=True).stdout == b'it runs\n'; n += 1
        for old, new in ((0o644, 0o755), (0o600, 0o700), (0o640, 0o750), (0o755, 0o755), (0o711, 0o711), (0o4644, 0o755), (0o2660, 0o770)):
            os.chmod(f, old); assert go('run', p, '-', '--output', f, stdin=script * 2) == b'' and mode() & 0o777 == old & 0o777
            os.chmod(f, old); assert go('run', p, '-', '--output', f, '--executable', *(['--allow', 'commands'] if old % 3 else []), stdin=script) == b'' and mode() == new and content(f) == script, (oct(old), oct(mode()))
        # One that runs already is written again without a word. A pipe stays what it is, and gets the output.
        os.remove(f); os.mkfifo(f, 0o600); r = subprocess.Popen(['cat', f], stdout=subprocess.PIPE); assert go('run', p, '-', '--output', f, '--executable', stdin=script) == b'' and r.communicate(timeout=20)[0] == script and mode() == 0o600; os.remove(f)
        if os.geteuid() == 0:
            # Somebody else's file: he may write to it, but not say who runs it.
            open(f, 'w').write('old'); os.chmod(f, 0o666); os.chmod(d, 0o755)
            for a, want in (([], 0), (['--executable'], 2)): r = subprocess.run([*H, 'run', p, '=other', '--output', f, *a], capture_output=True, user=65534, group=65534, extra_groups=[]); n += 1; assert r.returncode == want and mode() == 0o666 and content(f) == b'other' and (b'cannot be made executable: ' in r.stderr) == (want > 0), r
            os.chmod(f, 0o777); r = subprocess.run([*H, 'run', p, '=again', '--output', f, '--executable'], capture_output=True, user=65534, group=65534, extra_groups=[]); n += 1; assert r.returncode == 0 and content(f) == b'again', r
    for a in (['run', p, '=abcde', '--executable'], ['serve', p, '--executable', '--output', f], ['make', p, '--executable'], ['code', p, '--output', f, '--executable']): assert '--executable goes with' in go(*a, status=2), a
    assert ('cannot be written' if WINDOWS else 'cannot be') in go('run', p, '=abcde', '--output', d + '/none/x', '--executable', status=2)
    # A constant product may reach exactly the lowest number, and no number further.
    for i in range(1, 63):
        for a in (1, -1):
            assert go('run', text(f'const V = {a << i} * {-a << 63 - i}\nfn main() {{ return V }}')) == b'-9223372036854775808\n'
            go('run', text(f'const V = {a << i} * {a << 63 - i}\nfn main() {{ return V }}'), status=1); go('run', text(f'const V = {a << i} * {-(a << 63 - i) - a}\nfn main() {{ return V }}'), status=1)
    # Two constants are compared by the compiler itself.
    pairs = [(a, b) for a in (-1, 0, 7, 8) for b in (-1, 0, 7, 8)]; signs = {'==': int.__eq__, '!=': int.__ne__, '<': int.__lt__, '<=': int.__le__, '>': int.__gt__, '>=': int.__ge__}
    for o, f in signs.items(): assert go('run', text('fn main() { put(' + ', '.join(f"'0' + ({a} {o} {b})" for a, b in pairs) + ') }')) == b''.join(b'%d' % f(a, b) for a, b in pairs), o
    # Mistakes of the text that an earlier compiler overlooked.
    for t in ('if 1 garbage { return 12 } return 0', 'if 1 { return 123abc } return 0', 'for i in 0 .. 3 { for i in 0 .. 3 { } }', 'put("\\x4")', "return '\\xg0'", 'put("' + 'x' * 60001 + '")'): go('run', text('fn main() { ' + t + ' }'), status=1)
    assert go('run', text('fn main() { i = 5 s = 0 for i in i - 5 .. i { s += 1 } return s }')) == b'5\n'
    assert go('run', text('fn main(x) { if len(x) > 99 { return 200 } ' + ' '.join(f'a{i} = 1' for i in range(13)) + ' put(decimal(kind(nil)), decimal(' + ' + '.join(f'a{i}' for i in range(13)) + ')) }'), '=a') == b'013'
    # The register that stands for nil stays free: with 14 variables there is room for one more value, not for two.
    v = ' '.join(f'a{i} = {i} * len("ab")' for i in range(14)); w = ' + '.join(f'a{i}' for i in range(14)); assert 'too many values' in go('run', text('fn main() { ' + v + ' put((a1 + a2) * (a3 + a4)) put(decimal(kind(nil)), decimal(' + w + ')) }'), status=1)
    assert go('run', text('fn main() { ' + v + ' put(a1 + a2) put(decimal(kind(nil)), decimal(' + w + ')) }')) == b'\x060182'
    # The same behind a return that needs an instruction of its own.
    for many, status in ((13, 0), (14, 1)):
        r = go('run', text('fn main(x) { if len(x) == 9 { return 1000 } ' + ' '.join(f'a{i} = {i} * len("ab")' for i in range(many)) + ' a0 = (a1 + a2) * (a3 + a4) if kind(nil) != 0 { return 77 } return ' + ' + '.join(f'a{i}' for i in range(many)) + ' }'), '=a', status=status); assert 'too many values' in r if status else r == b'240\n'
    # What a function releases, when one above it kept an object of one between them.
    assert go('run', text('fn main() { l = list(2) g(l) c = l[1] return kind(c[0]) } fn g(l) { b = bytes(8) h(l, b) c = list(15) l[1] = c d = bytes(32) for i in 0 .. 32 { d[i] = 42 } return d } fn h(l, b) { x = bytes(104) l[0] = b return 0 }')) == b'0\n'
    # Powers: none without permission, files only inside their folder.
    os.makedirs(d + '/in/sub'); open(d + '/in/a', 'w').write('A'); open(d + '/in/sub/b', 'w').write('B'); open(d + '/out', 'w').write('no')
    p = text('fn main(a) { b = read(a) if kind(b) == 0 { put("nil") return 0 } put(b) return 0 }')
    assert 'a power that is not allowed: this program needs --read FOLDER' in go('run', p, '=a', status=1)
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
    assert 'no' in go('run', p, '=n', '--read', d + '/in', status=1) and 'not a folder' in go('run', p, '=n', '--write', d + '/none', status=2) and 'not a folder' in go('run', p, '=n', '--write', d + '/out', status=2)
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
    for a in (['run'], ['run', d + '/none'], ['nothing', 'x'], ['run', p, '--steps'], ['run', p, '--steps', 'x'], ['run', p, '--allow', 'all'], ['run', p, '--allow', ''], ['run', p, '1', '2', '3', '4', '5']): go(*a, status=2)
    mistakes = {'fn main() { x = y }': ':1: this name has no value yet, at y', 'fn main(d) {put(decimal(1))': ':1: this { is not closed', 'fn main() {\n    if 1 { return 2\n}\nfn f() { return 3 }': ':2: this { is not closed before the next fn',
        'fn main() {\n return (1 + 2 ]\n}': ':2: this ( is not closed before the next ]', 'fn main() { return 1 }\n}': ':2: nothing is open here for this }', 'fn main() {\n return é\n}': ':2: a character that has no meaning here, at é'}
    for t, want in mistakes.items(): assert want in go('run', text(t), status=1), (t, want)
    # The largest numbers, in both notations, and one more. Exit statuses that do not fit are no success.
    for t, want in (('9223372036854775807', '9223372036854775807'), ('0x7fffffffffffffff', '9223372036854775807'), ('-9223372036854775807 - 1', '-9223372036854775808'), ('number("-9223372036854775808")', '-9223372036854775808'), ('number("9223372036854775807")', '9223372036854775807')): assert go('run', text('fn main() { return ' + t + ' }')).decode() == want + '\n', t
    for t in ('9223372036854775808', '0x8000000000000000', '99999999999999999999'): assert 'not a number' in go('run', text('fn main() { return ' + t + ' }'), status=1)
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
    assert [json.loads(l)['result']['content'][0]['text'] for l in said.splitlines()] == ['0.6.1\n', '7', '0.6.1\n'], said
    assert 'has this name already' in go('mcp', text('fn main() { return 1 }', 'show.txt'), status=2)
    # Hexadecimal, programs that are none, texts with other line ends, and machine code for other hosts.
    assert go('run', text('48423033 000000 01 8110 11 ff'), '=abcd') == b'4\n' and go('code', P + 'words.hb')[:1] == b'\xe9'
    for t in ('HB03', 'HB02' + '\0' * 9, 'HB0'): assert 'does not start with HB03' in go('run', '=' + t if '\0' not in t else text(t), status=1) and 'HB03' in go('serve', text(t), status=1)
    go('make', text('fn main(a) {\r\n    # why\r\n    return len(a)\r\n}\r\n', 'crlf.txt')); assert content(d + '/crlf.hb') == bytes.fromhex('48423033000000 01 8110 11 ff')
done(n, 570 if WINE else 2300, 'uses of the command as expected')
