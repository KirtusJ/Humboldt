#!/usr/bin/env python3
"""Makes assets/roots from certificates in PEM form: usage: roots.py OUT FILE.crt...
For each root 2 bytes length of its name, 2 bytes length of its key, then both as they are in the certificate."""
import base64, re, struct, sys
def der(b, i):
    n = b[i + 1]; j = i + 2
    if n > 127: k = n & 127; n = int.from_bytes(b[j:j + k], 'big'); j += k
    return b[i], j, j + n
out = b''; seen = set()
for f in sorted(sys.argv[2:]):
    for p in re.findall(r'-----BEGIN CERTIFICATE-----(.*?)-----END', open(f).read(), re.S):
        b = base64.b64decode(p); _, a, _ = der(b, 0); _, i, e = der(b, a); parts = []
        while i < e: t, _, j = der(b, i); parts.append((t, b[i:j])); i = j
        if parts[0][0] == 0xa0: parts.pop(0)
        name, key = parts[4][1], parts[5][1]
        if (name, key) not in seen: seen.add((name, key)); out += struct.pack('<HH', len(name), len(key)) + name + key
open(sys.argv[1], 'wb').write(out); print(len(seen), 'roots,', len(out), 'bytes')
