// Random programs for the tests. Most are well formed and use registers whose kind fits, so that they run deep.

pub struct Random(pub u64);
impl Random {
    pub fn of(&mut self, n: u64) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        (self.0 >> 11) % n.max(1)
    }
    fn pick(&mut self, s: &[u8]) -> u8 {
        s[self.of(s.len() as u64) as usize]
    }
}
/// What the generator believes a register holds: 0 nil, 1 integer, 2 bytes, 3 list, 4 small integer, 5 bytes that cannot change.
struct Guess([u8; 16]);
impl Guess {
    fn like(&self, r: &mut Random, kind: u8) -> u8 {
        let fit: Vec<u8> = (0..16).filter(|i| self.0[*i as usize] == kind || (kind == 1 && self.0[*i as usize] == 4) || (kind == 6 && self.0[*i as usize] == 2) || (kind == 2 && self.0[*i as usize] == 5)).collect();
        if fit.is_empty() || r.of(90) == 0 { r.of(16) as u8 } else { r.pick(&fit) }
    }
}
pub fn program(r: &mut Random) -> Vec<u8> {
    let keep = r.pick(&[0, 0, 3, 200]);
    let mut f = vec![b'H', b'B', b'0', b'3', 0b101, keep, 2, 4, 0, 9, 8, 7, 6, 17, 0];
    f.extend(b"seventeen 'bytes'");
    let functions = 1 + r.of(4);
    for g in 0..functions {
        f.push(1);
        let mut k = Guess([0; 16]);
        k.0[0] = if g == 0 { 5 } else { r.of(4) as u8 };
        if g == 0 && keep > 0 { k.0[4] = 2 }
        if g > 0 { k.0[1] = r.of(4) as u8 }
        for x in 5..8 {
            let v = if x == 7 { 24 } else { r.of(7) as u8 };
            f.extend([0x20 | x, v]);
            k.0[x as usize] = 4;
        }
        if r.of(3) > 0 { f.extend([0x82, 0x87]); k.0[8] = 2 }
        if r.of(3) > 0 { f.extend([0x83, 0x97]); k.0[9] = 3 }
        f.extend([0x5a, r.of(2) as u8]);
        k.0[10] = 5;
        let blocks = r.of(7);
        for b in 0..=blocks as usize {
            if r.of(3) > 0 {
                // Back to known values, because a jump may have come from anywhere.
                f.extend([0x25, r.of(5) as u8, 0x26, r.of(12) as u8, 0x5b, 1]);
                (k.0[5], k.0[6], k.0[11]) = (4, 4, 5);
                if r.of(2) == 0 { f.extend([0x2c, 20, 0x82, 0xcc]); k.0[12] = 2 }
            }
            for _ in 0..r.of(8) {
                let any = |r: &mut Random| r.of(16) as u8;
                let to = |r: &mut Random, k: &mut Guess, kind: u8| { let x = r.of(16) as u8; k.0[x as usize] = kind; x };
                let (i, j, m) = (k.like(r, 1), k.like(r, 1), k.like(r, 4));
                let (s, t, l, o) = (k.like(r, 2), k.like(r, 2), k.like(r, 3), k.like(r, 6));
                let jump = |r: &mut Random| r.of(blocks) as u8;
                match r.of(if blocks > 0 { 37 } else { 29 }) {
                    0 | 1 => { let v = if r.of(5) == 0 { r.of(256) } else { r.of(9) } as u8; f.extend([0x20 | to(r, &mut k, 4), v]) }
                    2 => { let v = r.of(256) as u8; f.extend([0x70 | to(r, &mut k, 1), v, 0, v / 3, (r.of(2) * 128) as u8]) }
                    3 => { let y = any(r); let kind = k.0[y as usize]; f.extend([0x80, to(r, &mut k, kind) << 4 | y]) }
                    4 => { let o = if r.of(3) == 0 { l } else { s }; f.extend([0x81, to(r, &mut k, 4) << 4 | o]) }
                    5 => f.extend([0x82, to(r, &mut k, 2) << 4 | m]),
                    6 => f.extend([0x83, to(r, &mut k, 3) << 4 | m]),
                    7 => { let y = any(r); f.extend([0x84, to(r, &mut k, 4) << 4 | y]) }
                    8..=11 => { let o = 0x90 | r.of(15) as u8; f.extend([o, to(r, &mut k, if o == 0x9e { 4 } else { 1 }) << 4 | i, j]) }
                    12 => { let (y, z) = if r.of(2) == 0 { (s, t) } else { (i, any(r)) }; f.extend([0x9f, to(r, &mut k, 4) << 4 | y, z]) }
                    13 | 14 => f.extend([0xa0, to(r, &mut k, 4) << 4 | s, m]),
                    15 => { let kind = r.of(4) as u8; f.extend([0xa0, to(r, &mut k, kind) << 4 | l, m]) }
                    16 => f.extend([0xa1, o << 4 | m, k.like(r, 4)]),
                    17 | 18 => { let z = any(r); f.extend([0xa1, l << 4 | m, z]) }
                    19 => f.extend([0xa2, to(r, &mut k, 4) << 4 | s, m]),
                    20 => f.extend([0xa3, m << 4 | s, j]),
                    21 => { let q = k.like(r, 4); let kind = k.0[s as usize]; f.extend([0xa4, to(r, &mut k, kind) << 4 | s, m << 4 | q]) }
                    22 => f.extend([0xa5, o << 4 | m, t]),
                    23 => { let w = r.pick(&[2, 4, 8, 10, 12]); if r.of(2) == 0 { f.extend([0xa6, to(r, &mut k, 1) << 4 | s, m << 4 | w]) } else { f.extend([0xa7, o << 4 | m, j << 4 | w]) } }
                    24 => {
                        // A call with two values or with four.
                        let (x, g, few) = (any(r), r.of(functions) as u8, r.of(2) == 0);
                        let mut v = [0; 4].map(|_| if r.of(3) == 0 { k.like(r, 4) } else { any(r) });
                        if r.of(4) == 0 { v[1] = v[0] }
                        f.extend([if few { 0xb0 } else { 0x60 } | x, g, v[0] << 4 | v[1]]);
                        if !few { f.push(v[2] << 4 | v[3]) }
                        k.0[x as usize] = r.of(4) as u8;
                    }
                    25 => { let o = 0xd0 | r.of(5) as u8; let v = r.of(9) as u8; f.extend([o, to(r, &mut k, 1) << 4 | i, v]) }
                    26 => if r.of(3) == 0 { f.extend([0x85, if r.of(2) == 0 { m } else { s }]) } else {
                        let y = if r.of(2) == 0 { s } else { any(r) };
                        let v = any(r) << 4 | any(r);
                        let kind = if y == s { 2 } else { 1 };
                        f.extend([0xf0, to(r, &mut k, kind) << 4 | r.of(60) as u8 % 5, r.of(2) as u8 * 2, y << 4 | any(r), v])
                    },
                    27 => { let v = r.of(1 << 16) as u16; f.push(0x30 | to(r, &mut k, 1)); f.extend(if r.of(2) == 0 { v } else { v & 0x801f }.to_le_bytes()) }
                    28 => { let o = if r.of(3) == 0 { l } else { s }; let v = r.of(9) as u8; f.extend([0xa8, to(r, &mut k, 4) << 4 | o, v]) }
                    29 => { let n = jump(r); f.extend(if r.of(2) == 0 { [0xc4 | r.of(2) as u8, i << 4, n] } else { [0xc6 | r.of(2) as u8, i << 4 | r.of(16) as u8, n] }) }
                    30 | 31 => { let n = jump(r); f.extend([0xc0 | r.of(2) as u8, i << 4 | j, n]) }
                    32 => { let n = jump(r); let (x, y) = if r.of(3) == 0 { (s, t) } else { (i, any(r)) }; f.extend([0xc2 | r.of(2) as u8, x << 4 | y, n]) }
                    _ => { let n = jump(r); let x = if r.of(2) == 0 { m } else { any(r) }; f.extend([r.pick(&[0x40, 0xe0]) | x, r.of(9) as u8, n]) }
                }
            }
            if b < blocks as usize {
                if r.of(4) == 0 { f.extend([3, r.of(blocks) as u8]) }
                f.push(2);
            }
        }
        let y = r.of(4) as u8;
        if r.of(5) == 0 { f.extend([0x86, r.of(256) as u8]) } else { f.push(0x10 | k.like(r, y)) }
    }
    f.push(0xff);
    if r.of(12) == 0 {
        for _ in 0..1 + r.of(3) {
            let i = r.of(f.len() as u64) as usize;
            f[i] = r.of(256) as u8;
        }
    }
    f
}
/// Programs with few instructions and longer objects, for the instructions that work on many bytes at once.
pub fn bulk(r: &mut Random) -> Vec<u8> {
    let mut f = vec![b'H', b'B', b'0', b'3', 0b100, 0, 1, 90, 0];
    let (few, same) = (r.of(2), r.of(256) as u8);
    f.extend((0..90).map(|_| if few == 0 { same } else { r.of(3) as u8 }));
    for g in 0..2 {
        f.push(1);
        // r1 is a fresh object, r2 a copy of the data, r3 a part of it, r4 nil, a part of the data or of r1.
        // The generator knows their lengths, so that most places fit.
        let mut size = [90, r.of(91), 90, 0, 0];
        f.extend([0x5f, 0, 0x2e, 0, 0x7d, size[1] as u8, 0, 0, 0, 0x82, 0x1d, 0x7d, 90, 0, 0, 0, 0x82, 0x2d, 0xa5, 0x2e, 0x0f]);
        if r.of(2) == 0 { f.extend([0xa4, 0x4f, 0xed, 0xa5, 0x1e, 0x04]) }
        for (to, from) in [(3, 2), (4, r.of(2))] {
            let (i, max) = (r.of(size[from as usize] + 1), size[from as usize]);
            size[to] = if r.of(2) == 0 { max - i } else { r.of(max - i + 1) };
            f.extend([0x7c, i as u8, 0, 0, 0, 0x7d, (i + size[to]) as u8, 0, 0, 0, 0xa4, (to as u8) << 4 | if from == 0 { 15 } else { from as u8 }, 0xcd]);
        }
        for _ in 0..1 + r.of(6) {
            let any = |r: &mut Random| 1 + r.of(4) as u8;
            let (x, mut y) = (any(r), any(r));
            let act = r.of(10);
            let (sx, sy) = (size[x as usize], size[y as usize]);
            if act == 3 && sy > sx { y = x }
            let most = match act { 3 | 4 => (sx + 1).saturating_sub(size[y as usize]).max(1), 0..=2 => sx + 1, _ => sx.max(1) } + (r.of(30) == 0) as u64;
            f.extend([0x7c, r.of(most) as u8, 0, 0, 0, 0x7d, if few == 0 { same } else { r.of(3) as u8 }, 0, 0, 0]);
            match act {
                0 => f.extend([0x9f, 0xb0 | x, y, 0x85, 11]),
                1 => f.extend([0xa2, 0xb0 | x, 13, 0x85, 11]),
                2 => f.extend([0xa3, 0xc0 | x, 13, 0x85, 12]),
                3 | 4 => f.extend([0xa5, x << 4 | 12, y]),
                5 | 6 => f.extend([0x85, x]),
                7 if g == 0 => { f.extend([0xb0 | x, 1, y << 4 | y]); size[x as usize] = 0 }
                8 => f.extend([0xf0, 0x61 + r.of(3) as u8, 2, x << 4 | y, y << 4, 0x85, 6]),
                _ if sx > 0 && x < 4 => f.extend([0xa1, x << 4 | 12, 13]),
                _ => {}
            }
        }
        f.push(0x10 | 1 + r.of(4) as u8);
    }
    f.push(0xff);
    f
}
