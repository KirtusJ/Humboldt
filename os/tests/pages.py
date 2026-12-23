"""pages.py IMAGE [TIMES]: looks from outside at what each program can reach. While the system is used, the emulator is stopped
several times and all of its memory is read. From there the page tables of every program are followed as the processor would.
At no moment may there be a page that a program can write and run, a page of the gate or a page table that a program can
touch, or a page that two programs see, except where lent sheets lie. It needs as, ld and nm for one address in the gate."""
import collections, mmap, random, struct, subprocess, sys, tempfile
from vm import *
G = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/gate/'
with tempfile.TemporaryDirectory() as d:
    subprocess.run(['as', '--64', G + 'gate.s', '-o', d + '/o'], check=True); subprocess.run(['ld', '--no-warn-rwx-segments', '-z', 'noexecstack', '-e', '0x1000', '-T', G + 'gate.ld', d + '/o', '-o', d + '/elf'], check=True)
    at = {n: int(a, 16) for a, _, n in (l.split() for l in subprocess.run(['nm', d + '/elf'], capture_output=True, text=True).stdout.splitlines())}
HIGH, CELLS, CR3, PDPT, SHEETS = 0xffffffff80000000, 64, 144, 152, range(0x280000000, 0x2a0000000); MEMORY = 768
def look(ram, end):
    """Every cell: its pages as virtual address -> (physical address, a program can use, write, run it), and all page tables"""
    entry = lambda table, i: struct.unpack_from('<Q', ram, (table & 0xffffffffff000) + i * 8)[0]; tables = set()
    def walk(table, level, base, bits, out):
        tables.add(table & 0xffffffffff000)
        for i, e in enumerate(struct.unpack_from('<512Q', ram, table & 0xffffffffff000)):
            if not e & 1: continue
            u, w, x = bits[0] and e >> 2 & 1, bits[1] and e >> 1 & 1, bits[2] and not e >> 63; a = base + (i << 12 + 9 * level)
            if level == 0 or e >> 7 & 1 and level < 3: out.append((a if a < 1 << 47 else a | 0xffff << 48, e & 0xffffffffff000 & -1 << 12 + 9 * level, u, w, x, 1 << 9 * level))
            else: walk(e, level - 1, a, (u, w, x), out)
    def physical(root, a):
        for level in (3, 2, 1, 0):
            root = entry(root, a >> 12 + 9 * level & 511); assert root & 1
            if root >> 7 & 1 and 0 < level < 3: return (root & 0xffffffffff000 & -1 << 12 + 9 * level) + (a & (1 << 12 + 9 * level) - 1)
        return (root & 0xffffffffff000) + (a & 4095)
    where = physical(end, HIGH + at['CELLTABLE']); gate = {physical(end, HIGH + a) for a in range(0x1000, at['DATAEND'], 4096)}; cells = {}
    for c in range(CELLS):
        r = where + c * 1024
        if struct.unpack_from('<Q', ram, r + PDPT)[0]: cells[c] = []; walk(struct.unpack_from('<Q', ram, r + CR3)[0], 3, 0, (1, 1, 1), cells[c])
    return cells, tables, gate
v = VM(disk(sys.argv[1]), name='pages', memory=MEMORY); v.until('ready after'); time.sleep(1); v.open('term'); v.type('run /programs/primes.txt\n'); random.seed(3); bad = collections.Counter(); seen = most = lent = pages = 0; TIMES = int(sys.argv[2]) if len(sys.argv) > 2 else 12
for n in range(TIMES):
    if n < 6: v.open(('clock', 'system', 'files', 'text', 'web', 'pictures')[n])
    for _ in range(random.randrange(20)): random.choice([lambda: v.move(random.randrange(1200), random.randrange(700)), lambda: v.key(random.choice(['a', 'down', 'ret', 'alt-tab'])), lambda: time.sleep(random.random() * .05)])()
    if n % 3 == 2: v.key('meta_l-t'); time.sleep(.4 + random.random() * .3)      # a program starts at this moment
    v.do('stop'); r = v.do('info registers'); f = v.name + '.ram'; v.do(f'pmemsave 0 {MEMORY << 20} "{f}"'); v.do('cont'); reg = lambda k: int(re.search(k + r'=(\w+)', r)[1], 16)
    with open(f, 'rb') as o, mmap.mmap(o.fileno(), 0, prot=mmap.PROT_READ) as ram: cells, tables, gate = look(ram, reg('CR3'))
    os.remove(f); seen += 1; most = max(most, len(cells)); users = collections.defaultdict(list)
    for c, l in cells.items():
        for a, p, u, w, x, size in l:
            if w and x: bad['writable and executable'] += 1; print('writable and executable', c, hex(a))
            if not u: continue
            if a >= 1 << 47: bad['the upper half is open'] += 1
            for q in range(p, p + size * 4096, 4096) if size == 1 else (): users[q].append((c, a, w, x)); pages += 1
            if size > 1 and any(p <= t < p + size * 4096 for t in tables | gate): bad['a large page over the gate or a table'] += 1
    for q, l in users.items():
        if q in tables or q in gate: bad['the gate or a table'] += 1; print('the gate or a table', hex(q), l)
        if len({c for c, *_ in l}) > 1:
            if all(a in SHEETS for _, a, _, _ in l): lent += 1
            else: bad['seen by two'] += 1; print('seen by two', hex(q), [(c, hex(a), w, x) for c, a, w, x in l]) if bad['seen by two'] < 9 else 0
v.end(); print('CR0.WP', reg('CR0') >> 16 & 1, 'SMEP', reg('CR4') >> 20 & 1, 'SMAP', reg('CR4') >> 21 & 1, 'UMIP', reg('CR4') >> 11 & 1, 'NX', reg('EFER') >> 11 & 1)
print(seen, 'moments, up to', most, 'programs,', f'{pages:,} pages of programs looked at,', f'{lent:,} seen by two because they are lent. Wrong:', dict(bad) or 0); sys.exit(bool(bad) or most < 15 or not reg('CR0') >> 16 & 1 or not reg('CR4') >> 20 & 1)
