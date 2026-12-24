#!/usr/bin/env python3
"""Programs with many functions and programs of up to 256 KiB, against Python, as machine code and in the portable machine,
and wrong numbers of functions.

usage: tests/many.py HUMBOLDT [HH]        HH is target/release/hh. Without it only machine code runs"""
import random, re
from common import *
HH = os.path.abspath(sys.argv[2]) if ''.join(sys.argv[2:3]) else None; R = random.Random(8); n = 0; M = 0xffffff
with tempfile.TemporaryDirectory() as d:
    def made(text): open(d + '/p.txt', 'w', newline='').write(text); run('make', d + '/p.txt'); return open(d + '/p.hb', 'rb').read()
    def both(*inputs, status=0, name='p.hb'):
        """What the program does with these inputs. If it is refused: the offset, and what the message says."""
        global n; r = subprocess.run([*H, 'run', d + '/' + name, *['=' + i for i in inputs]], capture_output=True); n += 1; assert r.returncode == status, (r.returncode, r.stderr[-300:])
        at = int(re.search(rb' at offset (\d+)', r.stderr)[1]) if status else None
        if HH:
            for i, b in enumerate(inputs): open(f'{d}/{i}', 'w', newline='').write(b)
            p = subprocess.run([HH, 'run', d + '/' + name, *[f'{d}/{i}' for i in range(len(inputs))]], capture_output=True); n += 1; assert p.returncode == status, (p.returncode, p.stderr[-300:])
            # hh shows the answer of a program with put too, which is 0 here.
            assert p.stdout in (r.stdout, r.stdout + b'0\n') if not status else int(re.search(rb'(?:refused|stopped) at (\d+)', p.stderr)[1]) == at, (p.stdout[-300:], p.stderr[-300:], r.stdout[-300:], r.stderr[-300:])
        return (at, r.stderr.decode()) if status else r.stdout
    # Function i calls 2 i + 1 and 2 i + 2, with one to four values, and does something no other one does.
    for count in (2, 254, 255, 256, 257, 300, 511, 1023, 4095):
        takes = [1] + [R.randrange(1, 5) for _ in range(count)]; add = [R.randrange(1000) for _ in range(count)]; mul = [R.randrange(1, 60) | 1 for _ in range(count)]; order = list(range(1, count)); R.shuffle(order)
        call = lambda i, x: f'f{i}(' + ', '.join([x, 'x + 1', '7', 'x * 2'][:takes[i]]) + ')'
        def body(i): return ''.join(f' s += {call(k, f"x + {k & 7}")}' for k in (2 * i + 1, 2 * i + 2) if k < count)
        t = 'fn main(a) { x = number(a) s = ' + str(add[0]) + body(0) + ' return s & 0xffffff }\n'
        t += ''.join(f'fn f{i}({", ".join("xyzw"[:takes[i]])}) {{ s = {" + ".join("xyzw"[:takes[i]])} * {mul[i]} + {add[i]}{body(i)} return s & 0xffffff }}\n' for i in order)
        def value(i, v):
            x = v[0]; s = add[0] if i == 0 else sum(v[:-1]) + v[-1] * mul[i] + add[i]
            for k in (2 * i + 1, 2 * i + 2):
                if k < count: s += value(k, [x + (k & 7), x + 1, 7, x * 2][:takes[k]])
            return s & M
        b = made(t); listing = run('show', d + '/p.hb', '--plain'); assert (b' callw ' in listing) == (count > 255) and b' call' in listing, count
        for a in ('0', '5', '-123456'): assert both(a) == b'%d\n' % value(0, [int(a)]), (count, a)
        # The listing becomes the same bytes.
        open(d + '/again.txt', 'wb').write(listing); run('make', d + '/again.txt'); assert open(d + '/again.hb', 'rb').read() == b, count
        print(f'{count} functions, {len(b)} bytes')
    open(d + '/q.txt', 'w').write('fn main() { return 1 }\n' + ''.join(f'fn f{i}() {{ }}\n' for i in range(4096))); assert 'q.txt:4097: more than 4096 functions' in run('run', d + '/q.txt', status=2)
    # Names of functions of a library count only if they are used, however many there are.
    open(d + '/many.txt', 'w').write(''.join(f'fn g{i}(x) {{ return x + {i} }}\n' for i in range(4000))); assert len(made('use many\nfn main(a) { return g3999(len(a)) }')) < 40 and both('ab') == b'4001\n'
    # A long chain of functions, of which the program goes only as far as it is told.
    for count in (500, 900, 3000): made('fn main(a) { return c0(number(a)) }\n' + ''.join(f'fn c{i}(n) {{ if n == 0 {{ return {i} }} return c{i + 1}(n - 1) }}\n' for i in range(count)) + f'fn c{count}(n) {{ return -1 }}'); assert both('0') == b'0\n' and both('300') == b'300\n' and both('499') == b'499\n'
    # Numbers of functions that do not exist, in every call. A number has 12 bits, and the register of the result the other four.
    head = b'HB03\0\0\0'; functions = 300; tail = b''.join(bytes([1, 0x70 | 1, *i.to_bytes(4, 'little'), 0x90, 0x00, 1, 0x10]) for i in range(1, functions))
    def program(code): open(d + '/x.hb', 'wb').write(head + b'\1' + code + tail + b'\xff')
    for f in (1, 2, 255, 256, 257, 298, 299):
        program(bytes([0x20, 9, 0xf1, 0x50 | f >> 8, f & 255, 0, 0, 0x15])); assert both(name='x.hb') == b'%d\n' % (9 + f)
    for f in (300, 301, 511, 512, 556, 1023, 4095):
        program(bytes([0x20, 9, 0xf1, 0x50 | f >> 8, f & 255, 0, 0, 0x15])); at, why = both(name='x.hb', status=1); assert at == 10 and 'a function that is missing' in why, (f, at, why)
    for cut in range(1, 5):
        open(d + '/x.hb', 'wb').write(head + b'\1' + bytes([0xf1, 0x50, 1, 0, 0])[:cut]); at, why = both(name='x.hb', status=1); assert at == 8 and 'does not allow' in why, (cut, at, why)
    # The first function that has no call of its own any more, by a number of the older calls: 255 is the last they can name.
    program(bytes([0x20, 9, 0xb5, 255, 0, 0x15])); assert both(name='x.hb') == b'264\n'
    # Long programs. An offset has 18 bits, and the line of a mistake is found behind the first 64 KiB too.
    many, pieces = 3300, []; x = 7
    for i in range(many): k = R.randrange(1000); pieces.append(f'fn p{i}(x, l) {{ y = x * 3 + {k + 1000} & 0xfffff\n if y & 1 == 0 {{ y += {70000 + k} }} else {{ y = y ^ {k} }} if x == {-1 - i} {{ stop("piece {i % 200}") }}\n return y & 0xfffff }}\n')
    def piece(i, x):
        k = int(re.search(r'\+ (\d+)', pieces[i])[1]) - 1000; y = x * 3 + k + 1000 & 0xfffff; return (y + 70000 + k if y % 2 == 0 else y ^ k) & 0xfffff
    text = 'fn main(a) { x = number(a) if x < 0 { return q0(x) } ' + ' '.join(f'x = q{j}(x)' for j in range(many // 50)) + ' return x }\n' + ''.join(f'fn q{j}(x) {{\n if x < 0 {{\n' + (f'  if x < {-50 * j - 50} {{ return q{j + 1}(x) }}\n' if j < many // 50 - 1 else '') + ' }\n' + ''.join(f' x = p{i}(x, 0)\n' for i in range(50 * j, 50 * j + 50)) + ' return x }\n' for j in range(many // 50)) + ''.join(pieces)
    b = made(text); assert 0x30000 < len(b) <= 0x40000, len(b); x = 7
    for i in range(many): x = piece(i, x)
    assert both('7') == b'%d\n' % x
    for i in (0, 77, 2000, many - 1):
        # Only this one stops, because every other one makes a number that is not below 0. It is asked for by its own call.
        c = made(text.replace('if x < 0 { return q0(x) }', f'if x < 0 {{ return p{i}(x, 0) }}')); at, why = both(str(-1 - i), status=1); line = text[:text.index(f'fn p{i}(')].count('\n') + 3          # its notes have a line more
        assert c[at] == 0x88 and f': piece {i % 200}\nline {line}: if y & 1 == 0' in why.replace('\r', ''), (i, at, why, line)
    assert at > 0x10000
    open(d + '/again.txt', 'wb').write(run('show', d + '/p.hb', '--plain')); run('make', d + '/again.txt'); assert open(d + '/again.hb', 'rb').read() == c
    print(f'{many} pieces, {len(b)} bytes')
    # More data than 64 KiB, in items that each have at most 60,000.
    big = [bytes(R.randrange(97, 123) for _ in range(50000)) for _ in range(5)]; b = made('fn main(a) { ' + ' '.join(f'put(D{i}[len(a) : 50000 - len(a)])' for i in range(5)) + ' }\n' + ''.join(f'data D{i} = "{x.decode()}"\n' for i, x in enumerate(big))); assert both('ab') == b''.join(x[2:-2] for x in big)
    open(d + '/q.txt', 'w').write('fn main(a) { put(' + ', '.join(f'D{i}' for i in range(6)) + ') }\n' + ''.join(f'data D{i} = "{x.decode()}"\n' for i, x in enumerate(big + big[:1]))); assert 'the program is too long. Its data takes 300012 bytes' in run('run', d + '/q.txt', status=2)
    open(d + '/q.txt', 'w').write('fn main(a) {\n x = number(a)\n' + ' if x == 1 { x = x * 70001 + 123456789012 }\n' * 60 + ' return x }\n' + ''.join(f'fn f{i}(x) {{\n' + ' x = x * 70001 + 123456789012\n' * 300 + ' return x }\n' for i in range(100))); assert 'the program is too long' in run('run', d + '/q.txt', status=2)
    # The longest program there is, and one byte more.
    for more, status in ((0, 0), (1, 1)):
        open(d + '/x.hb', 'wb').write(head + b'\1' + b'\2' * (2**18 - 11 + more) + b'\x86\7\xff'); r = both(name='x.hb', status=status); assert r == b'7\n' if not more else r[0] == 0 and 'too long' in r[1], r
done(n, 60 * (2 if HH else 1), 'runs of programs with many functions')
