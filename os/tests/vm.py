"""An emulated computer that is watched and used from outside, through QEMU's monitor.

As a program: vm.py IMAGE [--opt "more for QEMU"] ACTION...
  wN wait N seconds    r:REGEX wait for a line on the serial port    k:KEY    t:TEXT type    s:NAME a picture, NAME.png
  m:X,Y move    c:X,Y click    d:X,Y double click    g:X,Y,X,Y drag    b:N state of the buttons
WAIT is how long r waits, OUT the folder for pictures and the log."""
import atexit, os, re, shutil, socket, subprocess, sys, tempfile, time
OUT = os.environ.get('OUT', tempfile.gettempdir() + '/humboldt-os') + '/'
os.makedirs(OUT, exist_ok=True)
def firmware():
    """OVMF without Secure Boot: from the package ovmf of Debian, or from QEMU itself."""
    for code, vars in (('/usr/share/OVMF/OVMF_CODE_4M.fd', '/usr/share/OVMF/OVMF_VARS_4M.fd'), ('/usr/share/OVMF/OVMF_CODE.fd', '/usr/share/OVMF/OVMF_VARS.fd'), ('/usr/share/qemu/edk2-x86_64-code.fd', '/usr/share/qemu/edk2-i386-vars.fd')):
        if os.path.exists(code) and os.path.exists(vars): return code, vars
    sys.exit('no UEFI firmware was found. On Debian and Ubuntu it is in the package ovmf')
def disk(image, how='virtio', keep=False):
    """The option for QEMU: the disk the machine starts from. Without keep, what is written to it is thrown away."""
    f = f'-drive format=raw,file={image},if=none,id=d0' + ('' if keep else ',snapshot=on')
    return f + {'virtio': ' -device virtio-blk-pci,drive=d0,bootindex=0', 'nvme': ' -device nvme,serial=1,drive=d0,bootindex=0', 'ahci': ' -device ahci,id=a0 -device ide-hd,bus=a0.0,drive=d0,bootindex=0',
                'usb': ' -device qemu-xhci,id=x -device usb-storage,bus=x.0,drive=d0,bootindex=0'}[how]
USER = ' -netdev user,id=n0 -device virtio-net-pci,netdev=n0'
class VM:
    def __init__(s, disk, more=USER, machine='q35', cpu='max', memory=1024, vga='std', name='vm'):
        s.name = OUT + name; code, vars = firmware(); shutil.copy(vars, s.name + '.vars'); s.serial = s.name + '.log'
        for f in (s.name + '.mon', s.serial):
            if os.path.exists(f): os.remove(f)
        s.p = subprocess.Popen(f'qemu-system-x86_64 -machine {machine} -m {memory} -cpu {cpu} -drive if=pflash,format=raw,readonly=on,file={code} -drive if=pflash,format=raw,file={s.name}.vars -display none -vga {vga} -serial file:{s.serial} -monitor unix:{s.name}.mon,server,nowait -no-reboot {disk} {more}'.split(), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE); atexit.register(lambda: s.on() and s.p.kill())
        for _ in range(200):
            try: s.m = socket.socket(socket.AF_UNIX); s.m.connect(s.name + '.mon'); break
            except OSError: time.sleep(.05)
            if s.p.poll() is not None: sys.exit(s.p.stderr.read().decode())
        s.m.settimeout(30); s.x, s.y = 640, 400; s.said()
    def said(s):
        b = b''
        while not b.endswith(b'(qemu) '):
            d = s.m.recv(65536)
            if not d: raise EOFError
            b += d
        return b.decode(errors='replace')
    def do(s, c): s.m.send(c.encode() + b'\n'); return s.said()
    def log(s): return open(s.serial, 'rb').read().decode('utf8', 'replace').split('The gate is open.')[-1] if os.path.exists(s.serial) else ''
    def on(s): return s.p.poll() is None
    def until(s, r, t=60):
        end = time.time() + float(os.environ.get('WAIT', t))
        while time.time() < end:
            if re.search(r, s.log()): return True
            if not s.on(): return bool(re.search(r, s.log()))
            time.sleep(.1)
        return False
    def move(s, x, y):
        while (x, y) != (s.x, s.y): dx = max(-100, min(100, x - s.x)); dy = max(-100, min(100, y - s.y)); s.do(f'mouse_move {dx} {dy}'); s.x += dx; s.y += dy; time.sleep(.02)
    def button(s, b): s.do(f'mouse_button {b}'); time.sleep(.08)
    def click(s, x=None, y=None, b=1):
        if x is not None: s.move(x, y); time.sleep(.1)
        s.button(b); s.button(0)
    def drag(s, x0, y0, x1, y1):
        s.move(x0, y0); time.sleep(.1); s.button(1)
        for i in range(1, 9): s.move(x0 + (x1 - x0) * i // 8, y0 + (y1 - y0) * i // 8)
        time.sleep(.1); s.button(0)
    def key(s, k): s.do(f'sendkey {k} 30'); time.sleep(.05)
    def type(s, t):
        N = {' ': 'spc', '\n': 'ret', '.': 'dot', ',': 'comma', '-': 'minus', '=': 'equal', '/': 'slash', ';': 'semicolon', "'": 'apostrophe', '[': 'bracket_left', ']': 'bracket_right', '\\': 'backslash', '`': 'grave_accent', '\t': 'tab'}
        S = {'!': '1', '@': '2', '#': '3', '$': '4', '%': '5', '^': '6', '&': '7', '*': '8', '(': '9', ')': '0', '_': 'minus', '+': 'equal', '{': 'bracket_left', '}': 'bracket_right', ':': 'semicolon', '"': 'apostrophe', '<': 'comma', '>': 'dot', '?': 'slash', '|': 'backslash', '~': 'grave_accent'}
        for c in t: s.key(N[c] if c in N else 'shift-' + S[c] if c in S else 'shift-' + c.lower() if c.isupper() else c)
    def open(s, name): s.key('meta_l'); time.sleep(.5); s.type(name); s.key('ret'); time.sleep(1.5)
    def picture(s):
        from PIL import Image
        f = s.name + '.ppm'; s.do('screendump ' + f)
        for _ in range(100):
            try: im = Image.open(f); im.load(); return im
            except Exception: time.sleep(.05)
    def end(s):
        try: s.m.send(b'quit\n')
        except OSError: pass
        try: s.p.wait(10)
        except Exception: s.p.kill()
if __name__ == '__main__':
    a = sys.argv[1:]; image = a.pop(0); more = USER
    if a[:1] == ['--opt']: more = a[1]; a = a[2:]
    v = VM(disk(image, os.environ.get('DISK', 'virtio'), 'KEEP' in os.environ), more)
    for x in a:
        k, _, z = x.partition(':'); n = [int(i) for i in z.split(',')] if k in 'mcdgb' and z else []
        if x[0] == 'w' and x[1:].replace('.', '').isdigit(): time.sleep(float(x[1:]))
        elif k == 'k': v.key(z)
        elif k == 't': v.type(z)
        elif k == 'm': v.move(*n)
        elif k == 'b': v.button(*n)
        elif k == 'c': v.click(*n)
        elif k == 'd': v.click(*n); v.click()
        elif k == 'g': v.drag(*n)
        elif k == 's': v.picture().save(OUT + (z or 'shot') + '.png')
        elif k == 'r': v.until(z) or print('NOT SEEN:', z)
    v.end(); print(v.log()[-3000:])
