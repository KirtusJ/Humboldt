#!/usr/bin/env python3
"""Programs with many functions, against Python, as machine code and in the portable machine, and wrong numbers of functions.

usage: tests/many.py HUMBOLDT [HH]        HH is target/release/hh. Without it only machine code runs"""
import random, re
from common import *
HH = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else None; R = random.Random(8); n = 0; M = 0xffffff
with tempfile.TemporaryDirectory() as d:
    def made(text): open(d + '/p.txt', 'w', newline='').write(text); run('make', d + '/p.txt'); return open(d + '/p.hb', 'rb').read()
    def both(*inputs, status=0, name='p.hb'):
        """What the program does with these inputs. If it is refused: the offset, and what the message says."""
        global n; r = subprocess.run([*H, 'run', d + '/' + name, *['=' + i for i in inputs]], capture_output=True); n += 1; assert r.returncode == status, r
        at = int(re.search(rb' at offset (\d+)', r.stderr)[1]) if status else None
        if HH:
            for i, b in enumerate(inputs): open(f'{d}/{i}', 'w', newline='').write(b)
            p = subprocess.run([HH, 'run', d + '/' + name, *[f'{d}/{i}' for i in range(len(inputs))]], capture_output=True); n += 1; assert p.returncode == status, p
            assert p.stdout.replace(b'\r', b'') == r.stdout if not status else int(re.search(rb'(?:refused|stopped) at (\d+)', p.stderr)[1]) == at, (p, r)
        return (at, r.stderr.decode()) if status else r.stdout
    # Function i calls 2 i + 1 and 2 i + 2, with one to four values, and does something no other one does.
    for count in (2, 254, 255, 256, 257, 300, 511, 1023, 1600):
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
done(n, 55 * (2 if HH else 1), 'runs of programs with many functions')
