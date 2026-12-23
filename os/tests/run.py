#!/usr/bin/env python3
"""The tests of Humboldt OS. usage: tests/run.py TEST [ARGUMENTS], or tests/run.py list

They build the system with small changes, start it in QEMU, and look at it from outside. What each one needs is in README.md.
HUMBOLDT is the command that builds, ../humboldt if nothing else is said."""
import os, random, re, subprocess, sys, threading, time, http.server, zlib
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT); sys.path.insert(0, HERE)
if not __debug__: sys.exit('Run Python without -O.')
from vm import *
HUMBOLDT = os.path.abspath(os.environ.get('HUMBOLDT', ROOT + '/../humboldt')); TMP = 'tests/tmp/'; os.makedirs(TMP, exist_ok=True); PY = sys.executable
def image(name, desk=None, instead={}, add=(), kind=None):
    """Builds the system. desk: a program of tests/programs that runs in place of the desk; instead: other files for parts."""
    out = []
    for l in open('system.txt').read().splitlines():
        w = l.split(' ')
        if desk and l.startswith('program desk '): l = f'program desk tests/programs/{desk}.txt'
        if len(w) > 1 and w[1] in instead: l = f'{w[0]} {w[1]} {instead[w[1]]}'
        if l == '# sources': out += list(add)
        out.append(l)
    out += [f'file {k} {v}' for k, v in instead.items() if k.startswith('new/')]
    open(f'{TMP}{name}.list', 'w').write('\n'.join(out) + '\n'); o = f'{TMP}{name}.' + (kind or 'img')
    r = subprocess.run([HUMBOLDT, 'run', 'build.txt', f'{TMP}{name}.list', *(['=' + kind] if kind else []), '--read', '.', '--allow', 'programs', '--allow', 'log', '--memory', '2147483647', '--steps', '1000000000000', '--output', o], capture_output=True, text=True)
    if r.returncode: sys.exit(r.stderr + r.stdout)
    return o
def wrong(v, more=''):
    """What the system says about programs that stopped, but for those somebody ended (43)"""
    return [l for l in v.log().split('\n') if (' stopped: ' in l and ' stopped: 43' not in l) or 'fault' in l or 'gate is shut' in l or 'does not answer' in l]
def done(ok, text): print(('good: ' if ok else 'WRONG: ') + text, flush=True); sys.exit(0 if ok else 1)
def seen(v, name):
    """What there is to see of a machine that does not do what it should. SHOW also writes the picture into the log."""
    im = v.picture(); im.save(OUT + name.replace(' ', '-') + '.png'); at = []
    for _ in range(12): r = v.do('info registers'); at.append(re.search(r'RIP=(\w+)', r)[1][-9:] + ':' + re.search(r'CPL=(\d)', r)[1] + ':' + re.search(r'CR3=(\w+)', r)[1][-8:] + ':HLT=' + re.search(r'HLT=(\d)', r)[1]); time.sleep(.05)
    print('processor', *at)
    for c in ('info pic', 'info irq', 'info lapic', 'i /1bx 0x64', 'info mice'): print(c, v.do(c))
    v.key('meta_l'); time.sleep(1); print('after the key', v.picture().tobytes() != im.tobytes(), v.do('i /1bx 0x64')); v.move(300, 300); time.sleep(.5); print('after the mouse', v.picture().tobytes() != im.tobytes(), v.do('info pic'))
    if 'SHOW' in os.environ: import base64, io; b = io.BytesIO(); im.convert('RGB').resize((im.width // 2, im.height // 2)).save(b, 'JPEG', quality=50); print('picture', base64.b64encode(b.getvalue()).decode())
def start(n=1):
    """Starts the system as it is and says how long it takes to the desk, and how much memory it uses."""
    i = image('start'); t = []
    for _ in range(int(n)):
        v = VM(disk(i)); v.until('ready after') or done(False, 'no desk\n' + v.log()); t.append(int(re.search(r'ready after (\d+)', v.log()).group(1))); time.sleep(1); bad = wrong(v); v.end()
    done(not bad, f'the desk is ready {sorted(t)[len(t) // 2]} ms after the gate opens, {len(t)} times')
def machines(only=''):
    """Different processors, disks, cards, screens and amounts of memory. Each time: the desk appears, the network has an address, and a command typed into the terminal switches the machine off."""
    i = image('machines'); k = '-device qemu-xhci,id=y -device usb-kbd,bus=y.0 -device usb-mouse,bus=y.0'; net = lambda c: f'-netdev user,id=n0 -device {c},netdev=n0'
    T = [(f'processor {c}', dict(cpu=c)) for c in ('qemu64', 'Nehalem', 'Haswell', 'Skylake-Client', 'EPYC', 'max')] + [(f'memory {m} MiB', dict(memory=m)) for m in (256, 512, 3000, 6000)] + [(f'disk {d}', dict(disk=disk(i, d))) for d in ('virtio', 'nvme', 'ahci', 'usb')]
    T += [(f'card {c}', dict(more=net(c))) for c in ('virtio-net-pci', 'e1000', 'e1000e')] + [('no card', dict(more='-nic none'))] + [(f'screen {g}', dict(vga=g)) for g in ('std', 'virtio', 'qxl', 'vmware', 'cirrus')] + [('machine pc', dict(machine='pc')), ('keyboard and mouse on USB', dict(more=USER + ' ' + k)), ('two processors', dict(more=USER + ' -smp 2'))]
    bad = 0
    for name, a in T:
        if only not in name: continue
        v = VM(**{'disk': disk(i), **a}); why = []; card = 'none' not in a.get('more', '')
        if not v.until('ready after', 90): why.append('no desk')
        else:
            if card and not v.until('network address', 20): why.append('no address')
            v.open('term'); v.type('off\n'); end = time.time() + 15
            while v.on() and time.time() < end: time.sleep(.1)
            if v.on(): why.append('it does not go off'); seen(v, name)
            if not re.search('[Aa] (new )?shelf|shelf of', v.log()): why.append('no shelf')
        why += wrong(v); v.end(); bad += bool(why); print(f'{name:28}', '; '.join(why) or 'good', flush=True)
        if why: print(v.log()[-1500:])
    done(not bad, f'{len([1 for n, _ in T if only in n])} machines, {bad} of them wrong')
def fat(seed=1):
    """FAT12, FAT16 and FAT32 on virtio and USB: a random script, then fsck and mtools look at the result"""
    d = OUT + 'fat'; subprocess.run([PY, 'tests/fat.py', 'make', d, str(seed)], check=True); shutil.copy(d + '/script', TMP + 'script'); i = image('fat', 'fattest', add=[f'file script {TMP}script'])
    o = '-device qemu-xhci,id=x' + ''.join(f' -drive format=raw,file={d}/{n}.img,if=none,id={n} -device virtio-blk-pci,drive={n}' for n in ('SMALL', 'MIDDLE', 'LARGE')) + f' -drive format=raw,file={d}/PARTED.img,if=none,id=P -device usb-storage,bus=x.0,drive=P'
    v = VM(disk(i), o); v.until('end of test|desk stopped', 900); time.sleep(.5); print(v.log()[-600:]); bad = wrong(v); v.end(); r = subprocess.run([PY, 'tests/fat.py', 'check', d])
    done(not r.returncode and not bad, f'FAT with seed {seed} {bad or ""}')
def attack(limit=900):
    """120 rounds of a program that asks every server for nonsense"""
    i = image('attack', 'attacks', add=['program attack tests/programs/attack.txt', 'program watch tests/programs/watch.txt']); v = VM(disk(i)); v.until('end of test|gate is shut|stopped too often', float(limit)); time.sleep(.5); l = v.log(); print(l[-1500:]); v.end()
    bad = [x for x in l.split('\n') if re.search('other processes|has changed|odd answer|takes too long|gate is shut|too often|could not be started', x)]; done('end of test' in l and not bad, f'attacks {bad or ""}')
def stuck():
    """The network hangs for ever. It has to be replaced, and the desk stays usable."""
    i = image('stuck', instead={'net': 'tests/programs/hangtest.txt'}); v = VM(disk(i)); v.until('ready after'); time.sleep(8); t = time.time(); a = v.picture(); v.key('meta_l'); time.sleep(1); b = v.picture(); seen = v.until('net does not answer', 60)
    v.end(); done(a.tobytes() != b.tobytes() and seen, 'the list of programs opens beside a server that hangs, and the server is replaced')
def late():
    """The disk answers three seconds later than others, as slow ones do. The desk has to hear the keys afterwards."""
    d = open('programs/disk.txt').read(); assert d.count('    serve(DISK)\n') == 1; open(TMP + 'late.txt', 'w').write(d.replace('    serve(DISK)\n', '    sleep(3000000000)\n    serve(DISK)\n'))
    v = VM(disk(image('late', instead={'disk': TMP + 'late.txt'}))); v.until('disk 0'); time.sleep(1); v.move(300, 300); v.until('ready after'); v.until('network address'); v.open('term'); v.type('off\n'); end = time.time() + 15
    while v.on() and time.time() < end: time.sleep(.1)
    off = not v.on(); bad = wrong(v); off or seen(v, 'late'); v.end(); done(off and not bad, f'the desk hears keys after a slow start {bad or ""}')
def wheel():
    """The wheel of an old mouse turns a page down and up again, and does nothing else"""
    v = VM(disk(image('wheel'))); v.until('ready after'); time.sleep(1); v.open('guide'); v.move(760, 420); time.sleep(1); seen_ = lambda: v.picture().crop((0, 40, 1280, 800)).tobytes(); turn = lambda n: ([(v.do(f'mouse_move 0 0 {n}'), time.sleep(.1)) for _ in range(4)], time.sleep(1))
    a = seen_(); turn(-1); b = seen_(); turn(1); c = seen_(); v.end(); done(a != b and a == c, 'down and up again')
def lossy(loss=.03, seed=1, seconds=240):
    """A network that loses, doubles, changes the order of and damages packets, and sends nonsense. FLOOD=60 sends much of it. Needs root for a tap device."""
    i = image('lossy', 'losstest'); n = subprocess.Popen([PY, 'tests/lossy.py', str(loss), str(seconds), str(seed)]); time.sleep(1)
    v = VM(disk(i), '-netdev dgram,id=n0,local.type=inet,local.host=127.0.0.1,local.port=7001,remote.type=inet,remote.host=127.0.0.1,remote.port=7000 -device virtio-net-pci,netdev=n0'); v.until('end of test', float(seconds)); time.sleep(.3); print(v.log()[-700:]); ok = 'end of test 6' in v.log(); bad = wrong(v); v.end(); n.terminate(); n.wait()
    done(ok and not bad, f'6 transfers with {float(loss) * 100:g} % loss {bad or ""}')
def web_server(port=8098):
    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(s, *a, **k): super().__init__(*a, directory=HERE + '/web', **k)
        def log_message(s, *a): pass
    http.server.ThreadingHTTPServer.allow_reuse_address = True; s = http.server.ThreadingHTTPServer(('127.0.0.1', port), H); threading.Thread(target=s.serve_forever, daemon=True).start()
def damaged():
    """Damaged pages are laid out. None may stop the program or take long."""
    R = random.Random(1); big = open(HERE + '/web/test2.html').read(); body = big[big.index('<body'):]; open(TMP + 'big.html', 'w').write(big + ''.join(body[a:a + R.randrange(9000)] for a in (R.randrange(len(body)) for _ in range(180))))
    web_server(); os.path.exists(HERE + '/web/big.html') and os.remove(HERE + '/web/big.html'); os.link(TMP + 'big.html', HERE + '/web/big.html')
    try: i = image('damaged', 'pagetest'); v = VM(disk(i)); v.until('end of test|desk stopped', 500); print(v.log()[-300:]); m = re.search(r'(\d+) pages, the longest took (\d+)', v.log()); v.end()
    finally: os.remove(HERE + '/web/big.html')
    done(bool(m), f'{m and m.group(0)} ms')
def tls():
    """The browser's connection against servers that are right and servers that are not. Needs the packages cryptography and tlslite-ng, and openssl."""
    d = OUT + 'tls'; os.makedirs(d, exist_ok=True); P = [subprocess.Popen([PY, HERE + '/tls/servers.py', d], stdout=subprocess.PIPE, text=True)]; P[0].stdout.readline(); subprocess.run([PY, 'tests/library/roots.py', TMP + 'roots', d + '/root.crt'], check=True)
    open(TMP + 'names', 'w').write(''.join(f'10.0.2.2 {n}\n' for n in ('a.test', 'c.test', 'x.b.test', 'x.y.b.test'))); time.sleep(1)
    subprocess.run(['bash', HERE + '/tls/openssl.sh', d], check=True); q = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    P += [subprocess.Popen([PY, HERE + '/tls/keys.py', d, '9018', 'K'], **q), subprocess.Popen([PY, HERE + '/tls/keys.py', d, '9019', 'k', '-ciphersuites', 'TLS_AES_128_GCM_SHA256'], **q), subprocess.Popen([PY, HERE + '/tls/again.py', d], **q), subprocess.Popen([PY, HERE + '/tls/flip.py'], **q)]
    try: i = image('tls', 'tlstest', instead={'roots': TMP + 'roots', 'new/settings/names': TMP + 'names'}); v = VM(disk(i)); v.until('end of test', 240); l = v.log(); v.end()
    finally: [p.kill() for p in P]; subprocess.run(['pkill', '-f', '^openssl s_server -accept 127.0.0.1:901[3-9]'])
    got = {a: int(b) for a, b in re.findall(r'(https://\S+) -> (\d+)', l)}; a = 'https://a.test:'; good = [1, 2, 3, 4, 11, 12, 13, 14, 15, 18, 19, 20]; crc = open(d + '/sums').read().split()
    want = {**{f'{a}{9000 + n}/': 200 * (n in good) for n in range(1, 21)}, 'https://x.b.test:9001/': 200, 'https://x.y.b.test:9001/': 0, 'https://c.test:9001/': 0, a + '9001/big': 200, a + '9002/gzip': 200, a + '9002/move': 200, a + '9002/loop': 0, a + '9002/cut': 0, a + '9002/nothing': 404, 'https://nowhere.test:9002/': 0}
    bad = [(k, w, got.get(k)) for k, w in want.items() if got.get(k) != w]; bad += [] if l.count(crc[0]) == 1 and l.count(crc[1]) == 2 else ['the sums']; bad += [] if 'that were taken: 0' in l else ['a damaged beginning']
    print(l[-4500:]) if bad else 0; done(not bad, f'{len(want)} addresses and 60 damaged beginnings {bad or ""}')
def pages():
    """Looks from outside at the page tables of every running program"""
    done(not subprocess.run([PY, 'tests/pages.py', image('pages')]).returncode, 'page tables')
def desk(rounds=1, first=1, actions=600):
    """Random clicks, keys and moves"""
    i = image('desk'); bad = 0
    for s in range(int(first), int(first) + int(rounds)): bad += bool(subprocess.run([PY, 'tests/desk.py', i, str(actions), str(s)]).returncode)
    done(not bad, f'{rounds} rounds of {actions} actions')
def shelf(rounds=300, seed=1):
    """The file system with every write cut off, against a model"""
    done(not subprocess.run(['sh', 'tests/shelf/run.sh', HUMBOLDT, str(rounds), str(seed)]).returncode, 'the shelf')
def itself():
    """The system builds itself: the file made inside is the same as the one made here, and starts."""
    want = open(image('itself', kind='efi'), 'rb').read(); i = image('itself'); v = VM(disk(i, keep=True), name='itself'); v.until('ready after'); v.open('term'); v.type('build\nboot /new.efi\noff\n'); end = time.time() + 1500
    while v.on() and time.time() < end and not wrong(v): time.sleep(1)
    off = not v.on(); bad = wrong(v); v.end(); off or done(False, f'it did not come to an end {bad}')
    f = OUT + 'got.efi'; subprocess.run(['mcopy', '-o', '-i', f'{i}@@1M', '::/EFI/BOOT/BOOTX64.EFI', f], check=True); g = open(f, 'rb').read(); subprocess.run(['mdir', '-i', f'{i}@@1M', '::/EFI/BOOT'])
    v = VM(disk(i), name='itself'); again = v.until('ready after'); v.end(); done(g == want and again and not bad, f'{len(g):,} bytes, {"the same" if g == want else "different"}, and it starts {bad or ""}')
def library():
    """The parts that calculate, on this computer, against OpenSSL, Pillow and zlib"""
    done(not subprocess.run([PY, 'tests/library/compare.py', HUMBOLDT]).returncode, 'the library')
if __name__ == '__main__':
    T = {f.__name__: f for f in (start, machines, desk, attack, stuck, late, wheel, pages, shelf, fat, library, tls, lossy, damaged, itself)}
    if len(sys.argv) < 2 or sys.argv[1] not in T: print(__doc__ + '\n\n' + '\n'.join(f'{k:10}{" ".join(f"[{a}]" for a in f.__code__.co_varnames[:f.__code__.co_argcount]):28}{f.__doc__}' for k, f in T.items())); sys.exit(len(sys.argv) > 1 and sys.argv[1] != 'list')
    T[sys.argv[1]](*sys.argv[2:])
