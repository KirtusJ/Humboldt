#!/usr/bin/env python3
"""Small tasks in several languages, each as a whole process: start, read the input, work, write the answer.

usage: tests/speed/run.py HUMBOLDT [ROUNDS]     needs gcc, luajit, lua5.4 and python3; what is missing is left out

In every round each language does each task once, in an order drawn anew. Every run has to end well and give exactly what
C gives. The table shows medians in milliseconds, and below them the middle half of the runs. "Python, library" uses
what Python brings along for a task, which is written in C. "Humboldt, text" compiles its text on every run."""
import os, platform, random, shutil, statistics, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *
D = os.path.dirname(os.path.abspath(__file__)) + '/'; N = int(sys.argv[2]) if len(sys.argv) > 2 else 11
assert N > 0
def version(*a): r = subprocess.run(a, capture_output=True, text=True); return (r.stdout + r.stderr).split('\n')[0]
with tempfile.TemporaryDirectory() as d:
    r = random.Random(1); text = b''.join(r.choice([b'the', b'penguin', b'"ice"', b'42', b'swims']) + r.choice([b' ', b', ', b'\n']) for _ in range(1800000))[:8 << 20]
    open(d + '/text', 'wb').write(text); open(d + '/none', 'wb').write(b'')
    subprocess.run(['gcc', '-O2', D + 'all.c', '-o', d + '/c'], check=True)
    tasks = {'nothing': 'none', 'words': 'text', 'crc32': 'text', 'fib': 'none', 'sieve': 'none', 'numbers': 'none'}; source = {t: ROOT + f'/programs/{t}.hn' if t in ('words', 'crc32') else D + t + '.txt' for t in tasks}
    for t in tasks: run('make', source[t], f'{d}/{t}.hb')
    limits = ['--steps', '10000000000', '--memory', '1000000000']
    langs = {'C, gcc -O2': lambda t: [d + '/c', t], 'Humboldt': lambda t: [*H, 'run', f'{d}/{t}.hb', *limits], 'Humboldt, text': lambda t: [*H, 'run', source[t], *limits]}
    if shutil.which('luajit'): langs['LuaJIT'] = lambda t: ['luajit', D + 'all.lua', t]
    if shutil.which('lua5.4'): langs['Lua'] = lambda t: ['lua5.4', D + 'all.lua', t]
    langs['Python, loops'] = lambda t: ['python3', D + 'all.py', t]; langs['Python, library'] = lambda t: ['python3', D + 'all.py', t]
    print(version('gcc', '--version'), '|', version(*H, 'version') and 'Humboldt ' + version(*H, 'version'), *[version(l, '-v') for l in ('luajit', 'lua5.4') if shutil.which(l)], version('python3', '--version'), sep=' | ')
    print(next((l.split(': ')[1].strip() for l in open('/proc/cpuinfo') if l.startswith('model name')), '?'), '|', os.cpu_count(), 'processors |', platform.release(), '|', N, 'rounds')
    want, took = {}, {(l, t): [] for l in langs for t in tasks}
    for t in tasks: p = subprocess.run([d + '/c', t, d + '/' + tasks[t]], capture_output=True, text=True, check=True); want[t] = p.stdout; assert int(want[t]) >= 0
    # The answers of C against ways of their own.
    import zlib; assert want['words'] == f'{len(text.split())}\n' and want['crc32'] == f'{zlib.crc32(text)}\n' and want['sieve'] == '664579\n' and want['fib'] == '2178309\n'
    for _ in range(N):
        order = list(took); r.shuffle(order)
        for l, t in order:
            a = langs[l](t); a.insert(len(H) + 2 if l[:3] == 'Hum' else len(a), d + '/' + tasks[t]); a += ['library'] if l == 'Python, library' else []
            s = time.perf_counter(); p = subprocess.run(a, capture_output=True, text=True); s = time.perf_counter() - s
            assert p.returncode == 0 and p.stdout == want[t], (l, t, p); took[l, t].append(s * 1e3)
    print(f'{"ms":16}' + ''.join(f'{t:>14}' for t in tasks)); q = lambda v: statistics.quantiles(v, n=4) if len(v) > 1 else v * 3
    for l in langs:
        print(f'{l:16}' + ''.join(f'{statistics.median(took[l, t]):14.1f}' for t in tasks)); print(' ' * 16 + ''.join(f'{"%.1f-%.1f" % (q(took[l, t])[0], q(took[l, t])[2]):>14}' for t in tasks))
done(N * len(took), len(took), 'runs, each with the answer C gives')
