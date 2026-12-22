#!/usr/bin/env python3
"""Every instruction form, judged by both receivers and by Capstone, a disassembler that knows nothing of EH02.

usage: pip install capstone, then tests/forms.py HH        HH is target/release/hh

`hh forms` tries every combination of prefix, REX byte, operation and register byte with many index bytes on the Rust
receiver and on eh02.hb. For that eh02.hn gets another main, which gives a length for each 16 bytes. Then decode.py asks
Capstone what the accepted ones are."""
import os, re, subprocess, sys, tempfile
if not __debug__ or len(sys.argv) < 2: sys.exit(__doc__)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); hh = os.path.abspath(sys.argv[1])
t = open(ROOT + '/src/eh02.hn').read(); a = t.index('fn main(code) {'); z = t.index('\nfn classes()')
with tempfile.TemporaryDirectory() as d:
    open(d + '/f.txt', 'w').write(t[:a] + '''fn main(c) {
    t = classes()
    n = len(c) / 16 - 2
    o = bytes(n)
    i = 0
    while i < n { o[i] = length(c, i * 16, t); i = i + 1 }
    put(o)
    return 0
}
''' + t[z:])
    subprocess.run([ROOT + '/humboldt', 'make', d + '/f.txt'], check=True, stdout=-3)
    r = subprocess.run([hh, 'forms', ROOT + '/src/x64.hb', d + '/f.hb', d + '/accepted'], capture_output=True, text=True); print(r.stdout.strip())
    n = re.match(r'(\d+) forms, no difference\. (\d+) are', r.stdout); assert r.returncode == 0 and int(n[1]) > 80000000 and int(n[2]) > 100000, r
    r = subprocess.run([sys.executable, ROOT + '/tests/decode.py', d + '/accepted'], capture_output=True, text=True); print((r.stdout + r.stderr).strip()); assert r.returncode == 0 and r.stdout.strip()
