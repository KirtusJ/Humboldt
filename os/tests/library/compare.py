#!/usr/bin/env python3
"""Compares the libraries of Humboldt OS that calculate with others, on this computer. usage: compare.py HUMBOLDT
Hashes, encryption, signatures and secrets with OpenSSL (package cryptography), pictures with Pillow, packed data with zlib."""
import glob, gzip, hashlib, hmac, io, os, random, shutil, subprocess, sys, tempfile, time, zlib
if not __debug__: sys.exit('Run Python without -O.')
import numpy as np
from PIL import Image, ImageDraw
from cryptography.hazmat.primitives import hashes, serialization as S
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa, utils, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM, ChaCha20Poly1305
H = os.path.abspath(sys.argv[1]); HERE = os.path.dirname(os.path.abspath(__file__)); D = tempfile.mkdtemp(); os.chdir(D)
for f in glob.glob(HERE + '/../../lib/*.txt'): shutil.copy(f, '.')
for t in ('aes', 'crypto', 'deflate', 'inflate', 'picture'):
    shutil.copy(f'{HERE}/{t}.txt', t + '_.txt'); r = subprocess.run([H, 'make', t + '_.txt', t + '.hb'], capture_output=True, text=True); assert r.returncode == 0, r.stderr
def go(program, *a):
    for i, x in enumerate(a):
        if isinstance(x, bytes): open(f'i{i}', 'wb').write(x)
    r = subprocess.run([H, 'run', program + '.hb', *[f'i{i}' if isinstance(x, bytes) else '=' + str(x) for i, x in enumerate(a)], '--memory', '1000000000'], capture_output=True); assert not r.stderr, (program, a[0], r.stderr); return r.stdout
R = random.Random(4); n = 0
for l in list(range(0, 140)) + [1000, 65537]:
    d = R.randbytes(l)
    for k in ('sha256', 'sha512', 'sha384'):
        if l > 130 or R.random() < .35 or l in (55, 56, 63, 64, 111, 112, 119, 120, 127, 128): assert go('crypto', k, d) == hashlib.new(k, d).digest(), (k, l); n += 1
for i in range(20): a, b = R.randbytes(R.randrange(100)), R.randbytes(R.randrange(200)); assert go('crypto', 'hmac', a, b) == hmac.digest(a, b, 'sha256')
print(n, 'hashes and 20 with a key')
for name, program, size, C in (('ChaCha20-Poly1305', 'crypto', 32, ChaCha20Poly1305), ('AES-128-GCM', 'aes', 16, AESGCM)):
    for i in range(60):
        k, no, a, d = R.randbytes(size), R.randbytes(12), R.randbytes(R.choice([0, 5, 13, 16, 40])), R.randbytes(R.choice([0, 1, 15, 16, 17, 63, 64, 65, 200, 1000, 16384])); k = b'\xff' * size if i == 0 else k
        c = C(k).encrypt(no, d, a); assert go(program, 'seal', k + no, a, d) == c, i; assert go(program, 'open', k + no, a, c) == d
        q = bytearray(c); q[R.randrange(len(q))] ^= 1 << R.randrange(8); assert go(program, 'open', k + no, a, bytes(q)) == b'broken'
    print('60 texts sealed and opened with', name + ', and 60 damaged ones refused')
raw = lambda k: k.private_bytes(S.Encoding.Raw, S.PrivateFormat.Raw, S.NoEncryption()); pub = lambda k: k.public_key().public_bytes(S.Encoding.Raw, S.PublicFormat.Raw)
for i in range(60):
    k = x25519.X25519PrivateKey.generate(); o = x25519.X25519PrivateKey.generate()
    if i < 30: assert go('crypto', 'x25519', raw(k), pub(o)) == k.exchange(o.public_key()), i; continue
    u = R.randbytes(32) if i < 50 else (2**255 - 19 + R.randrange(-3, 19)).to_bytes(32, 'little')
    try: w = k.exchange(x25519.X25519PublicKey.from_public_bytes(u))
    except ValueError: w = bytes(32)
    assert go('crypto', 'x25519', raw(k), u) == w, (i, u.hex())
N = 0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551; P = 0xffffffff00000001000000000000000000000000ffffffffffffffffffffffff
pub = lambda k: k.public_key().public_bytes(S.Encoding.X962, S.PublicFormat.UncompressedPoint)
for i in range(120):
    d = [1, 2, 3, 4, N - 1, N - 2, 2**255, 2**128 - 1, 5, 6][i] if i < 10 else R.randrange(1, N); k = ec.derive_private_key(d, ec.SECP256R1()); b = d.to_bytes(32, 'big'); assert go('crypto', 'point', b, b'') == pub(k), (i, hex(d))
    o = ec.derive_private_key(R.randrange(1, N), ec.SECP256R1()); assert go('crypto', 'point', b, pub(o))[1:33] == k.exchange(ec.ECDH(), o.public_key()), i
    if i < 30: q = bytearray(pub(o)); q[R.randrange(65)] ^= 1 << R.randrange(8); assert go('crypto', 'point', b, bytes(q)) == b'none', i
for q in (b'\4' + bytes(64), b'\4' + b'\xff' * 64, b'\4' + P.to_bytes(32, 'big') + pub(k)[33:], pub(k)[:64], pub(k) + b'\0', b'\0'): assert go('crypto', 'point', b, q) == b'none', q
assert go('crypto', 'point', bytes(32), b'') == b'none' and go('crypto', 'point', N.to_bytes(32, 'big'), pub(o)) == b'none'
print('60 secrets with X25519, 240 points of P-256, and 38 that are no points')
for i in range(40):
    cv, hh, sz = R.choice([(ec.SECP256R1(), hashes.SHA256(), 32), (ec.SECP384R1(), hashes.SHA384(), 48), (ec.SECP256R1(), hashes.SHA384(), 32), (ec.SECP384R1(), hashes.SHA256(), 48)])
    k = ec.generate_private_key(cv); m = R.randbytes(50); r, s = utils.decode_dss_signature(k.sign(m, ec.ECDSA(hh))); h = hashlib.new(hh.name, m).digest(); q = pub(k); g = lambda r, s, h, q: go('crypto', 'ecdsa', q, r.to_bytes(sz, 'big') + s.to_bytes(sz, 'big'), h)
    assert g(r, s, h, q) == b'1', (i, cv.name, hh.name); j = R.randrange(4)
    if j == 0: s ^= 1 << R.randrange(sz * 8 - 1)
    if j == 1: r ^= 1 << R.randrange(sz * 8 - 1)
    if j == 2: h = bytes([h[0] ^ 1]) + h[1:]
    if j == 3: q = q[:-1] + bytes([q[-1] ^ 1])
    assert g(r, s, h, q) == b'0', (i, j)
for i in range(24):
    k = rsa.generate_private_key(65537, R.choice([2048, 3072, 4096, 2048])); m = R.randbytes(80); hh = R.choice([hashes.SHA256(), hashes.SHA384(), hashes.SHA512()]); m_ = k.public_key().public_numbers().n; a = (65537).to_bytes(3, 'big') + m_.to_bytes((m_.bit_length() + 7) // 8, 'big')
    for pss in (0, 1):
        s = k.sign(m, padding.PSS(padding.MGF1(hh), hh.digest_size) if pss else padding.PKCS1v15(), hh); w = ('s' if pss else 'p') + hh.name[3:]; q = bytearray(s); q[R.randrange(len(q))] ^= 1
        assert go('crypto', w, a, s, m) == b'1', (i, pss, hh.name); assert go('crypto', w, a, s, m + b'x') == b'0' and go('crypto', w, a, bytes(q), m) == b'0'
print('40 signatures on curves and 40 wrong ones, 48 with RSA and 96 wrong ones')
W = np.random.default_rng(1)
def art(w, h): im = Image.effect_mandelbrot((w, h), (-2, -1.2, 1, 1.2), 60).convert('RGB').point([i * 3 % 256 for i in range(768)]); ImageDraw.Draw(im).ellipse((w // 5, h // 5, w // 2, h // 2), 'tomato', 'navy', 5); return im
src = art(517, 355)
def packed(im): g = Image.open(io.BytesIO(go('deflate', im.tobytes(), im.width, im.height))); g.load(); return g.tobytes() == im.tobytes()
assert packed(src) and packed(art(1280, 800))
for i in range(300):
    w, h = W.integers(1, 60, 2); a = W.integers(0, W.integers(1, 256), (h, w, 3)).astype('uint8'); a = [np.repeat(a[:, :1], w, 1), np.repeat(a[:1], h, 0), a][i % 3]; assert packed(Image.fromarray(a)), i
print('302 pictures packed as PNG, and Pillow finds every point of them')
n = 0
for i in range(120):
    d = b''.join(R.choice([R.randbytes(R.randrange(300)), bytes([R.randrange(256)]) * R.randrange(900), b'some words again and again ' * R.randrange(30)]) for _ in range(R.randrange(12))); c = zlib.compressobj(R.randrange(10), zlib.DEFLATED, -15, strategy=R.choice([0, 0, 1, 2, 3, 4])); z = c.compress(d) + c.flush(); assert go('inflate', z, 1 << 24) == d, i
    q = bytearray(z)
    if q: q[R.randrange(len(q))] ^= 1 << R.randrange(8); o = zlib.decompressobj(-15)
    try: w = o.decompress(bytes(q), 1 << 24) if q else d; w = w if o.eof or not q else b'damaged'
    except zlib.error: w = b'damaged'
    assert go('inflate', bytes(q), 1 << 24) == w, i; n += w == b'damaged'
print('120 packed texts, and the same 120 damaged:', n, 'refused, by zlib too')
def seen(d, *a):
    r = go('picture', d, *a); return None if r == b'no' else np.array(Image.open(io.BytesIO(r)))
def enc(im, **k): b = io.BytesIO(); im.save(b, **k); return b.getvalue()
for m in ('RGB', 'L', 'P', '1', 'RGBA', 'LA'):
    im = src.convert(m)
    if m == 'RGBA': im.putalpha(Image.linear_gradient('L').resize(im.size))
    w = np.array((Image.alpha_composite(Image.new('RGBA', im.size, 'white'), im.convert('RGBA')) if 'A' in m else im).convert('RGB')); assert np.abs(seen(enc(im, format='PNG')).astype(int) - w).max() <= 1, m
im = src.quantize(7); assert (seen(enc(im, format='PNG', bits=4)) == np.array(im.convert('RGB'))).all(); assert (seen(enc(src, format='BMP')) == np.array(src)).all()
for k in (dict(quality=80), dict(quality=95, subsampling=0), dict(quality=50, subsampling=1), dict(quality=80, restart_marker_blocks=5)):
    for im in (src, src.convert('L')): d = enc(im, format='JPEG', **k); e = np.abs(seen(d).astype(int) - np.array(Image.open(io.BytesIO(d)).convert('RGB'))); assert e.mean() < 1.5, (k, im.mode, e.mean())
assert seen(enc(src, format='JPEG', progressive=True)) is None
n = 0
for i in range(200):
    d = bytearray(enc(src.resize((90, 60)), format=R.choice(['PNG', 'JPEG', 'BMP'])))
    for _ in range(R.randrange(1, 5)): d[R.randrange(len(d))] = R.randrange(256)
    n += seen(bytes(d[:R.randrange(17, len(d))] if R.random() < .3 else d)) is None
print('pictures of 16 kinds as Pillow sees them, and 200 damaged ones,', n, 'of them refused'); shutil.rmtree(D)
