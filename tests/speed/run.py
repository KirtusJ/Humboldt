#!/usr/bin/env python3
"""The same five small tasks in five languages, each as a whole process. usage: tests/speed/run.py HUMBOLDT [ROUNDS]"""
import os, random, statistics, subprocess, sys, tempfile, time
D = os.path.dirname(os.path.abspath(__file__)) + '/'; H = os.path.abspath(sys.argv[1]); N = int(sys.argv[2]) if len(sys.argv) > 2 else 7
with tempfile.TemporaryDirectory() as d:
    r = random.Random(1); text = b''.join(r.choice([b'the', b'penguin', b'"ice"', b'42', b'swims']) + r.choice([b' ', b', ', b'\n']) for _ in range(1800000))[:8 << 20]
    open(d + '/text', 'wb').write(text); open(d + '/small', 'wb').write(text[:1 << 20])
    subprocess.run(['gcc', '-O2', D + 'all.c', '-o', d + '/c'], check=True)
    for p in ('words', 'crc32'): subprocess.run([H, 'make', D + f'../../programs/{p}.hn', f'{d}/{p}.hb'], check=True, stdout=-3)
    for p in ('fib', 'sieve', 'numbers'): subprocess.run([H, 'make', D + p + '.txt', f'{d}/{p}.hb'], check=True, stdout=-3)
    langs = {'C, gcc -O2': [d + '/c'], 'Humboldt': [H, 'run'], 'LuaJIT': ['luajit', D + 'all.lua'], 'Lua 5.4': ['lua5.4', D + 'all.lua'], 'CPython': ['python3', D + 'all.py']}
    tasks = {'words': d + '/text', 'crc32': d + '/small', 'fib': None, 'sieve': None, 'numbers': None}
    print(f'{"ms":12}' + ''.join(f'{t:>10}' for t in tasks))
    for l, c in langs.items():
        o = f'{l:12}'
        for t, f in tasks.items():
            a = c + ([f'{d}/{t}.hb', *([f] if f else []), '--steps', '10000000000', '--memory', '1000000000'] if l == 'Humboldt' else [t, *([f] if f else [])])
            v = []; said = None
            for _ in range(N if l != 'CPython' else 3):
                s = time.perf_counter(); p = subprocess.run(a, capture_output=True, text=True); v.append(time.perf_counter() - s); assert p.returncode == 0, (a, p); said = p.stdout.strip().split('.')[0]
            if l.startswith('C,'): tasks[t], ok = f, None; globals().setdefault('want', {})[t] = said
            assert said == want[t], (l, t, said, want[t]); o += f'{statistics.median(v) * 1e3:10.1f}'
        print(o, flush=True)
