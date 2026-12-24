//! Tests that go through all cases of something instead of drawing them.
use crate::translator::{self, Translator};
use crate::{native, random, trial};
use humboldt::width;


/// The operands: how to make each one in register x. r14 and r15 serve on the way.
fn values() -> Vec<Box<dyn Fn(u8) -> Vec<u8>>> {
    let mut v: Vec<Box<dyn Fn(u8) -> Vec<u8>>> = vec![Box::new(|_| vec![])]; // nil: never set
    for i in 0..NUMBERS.len() {
        // read 8 bytes of data item 0
        v.push(Box::new(move |x| vec![0x5e, 0, 0x3f, (i * 8) as u8, (i * 8 >> 8) as u8, 0xa6, x << 4 | 14, 0xf8]));
    }
    for n in [0u8, 1, 8, 15, 16, 17, 40] {
        // new bytes with a pattern, cut from the middle of a longer object
        v.push(Box::new(move |x| vec![0x2f, 48, 0x82, 0xef, 0x2f, 3, 0x5d, 1, 0xa5, 0xef, 0x0d, 0x2d, 3 + n, 0xa4, x << 4 | 14, 0xfd]));
    }
    v.push(Box::new(|x| vec![0x80, x << 4])); // the input, which cannot be changed
    v.push(Box::new(|x| vec![0x50 | x, 1])); // a data item
    v.push(Box::new(|x| vec![0x2f, 0, 0x83, x << 4 | 15]));
    v.push(Box::new(|x| vec![0x2f, 3, 0x83, x << 4 | 15, 0x2e, 1, 0xa1, x << 4 | 14, 15, 0x2e, 2, 0xa1, x << 4 | 14, 0])); // nil, 3, the input
    v
}
const NUMBERS: [i64; 28] = [0, 1, -1, 2, 3, 7, 8, 9, 15, 16, 17, 31, 32, 63, 64, 97, 127, 128, 255, 256, -128, i32::MAX as i64, 1 << 31, u32::MAX as i64, 1 << 32, i64::MAX, i64::MIN, 0x9e37_79b9_7f4a_7c15u64 as i64];
const SMALL: [u8; 14] = [0, 1, 2, 3, 7, 8, 15, 16, 31, 32, 63, 64, 128, 255];

/// Every instruction with every combination of operands, twice: with its registers in memory and in machine registers.
pub fn matrix(t: &mut Translator, dump: &[u8], part: u64, parts: u64) {
    let v = values();
    let mut m = native::Arena::new();
    let (mut n, mut code, mut ends) = (0u64, 0usize, std::collections::BTreeMap::<String, u64>::new());
    let mut head = vec![b'H', b'B', b'0', b'3', 0b101, 0, 2, NUMBERS.len() as u8 * 8, 0];
    NUMBERS.iter().for_each(|i| head.extend(i.to_le_bytes()));
    head.extend([40, 0]);
    head.extend((0..40).map(|i| if i % 5 == 4 { 97 } else { i as u8 * 7 }));
    // What follows the instruction: r1, r2 and r3 are written, with their kinds.
    let mut tail = vec![0xb5, 1, 0x11, 0xb5, 1, 0x22, 0xb5, 1, 0x33, 0x86, 0, 1];
    tail.extend(dump);
    tail.push(0xff);
    let mut go = |make: &[Vec<u8>], op: &[u8]| {
        for busy in [false, true] {
            n += 1;
            if n % parts != part { continue }
            let mut f = head.clone();
            f.push(1);
            make.iter().for_each(|b| f.extend(b));
            // Used often, a register becomes one of the machine.
            if busy { for x in [1u8, 2, 3] { for _ in 0..3 { f.extend([0x84, 0xf0 | x]) } } }
            // A jump leads over a first output.
            let jump = matches!(op[0], 0x40..=0x4f | 0xc0..=0xc7 | 0xe0..=0xef);
            f.extend(op);
            if jump { f.extend([0x2f, 74, 0x85, 15, 2]) }
            // Nothing comes behind a stop. The block is for the rest.
            if op[0] == 0x88 { f.push(2) }
            if op[0] & 0xf0 == 0x10 { f.push(1); f.extend(dump); f.push(0xff) } else { f.extend(&tail) }
            let want = trial::portable(&f);
            let got = translator::native(t, &mut m, &f, &mut code);
            if want != got {
                std::fs::write("/tmp/different.hb", &f).unwrap();
                println!("DIFFERENT {op:02x?} busy {busy}\n{}\nportable {want}\nmachine  {got}", trial::hex(&f));
                std::process::exit(1);
            }
            assert!(!want.starts_with("refused"), "{op:02x?} {want}");
            *ends.entry(want.split(' ').take(if want.starts_with('f') { 1 } else { 2 }).collect::<Vec<_>>().join(" ")).or_default() += 1;
        }
    };
    let set = |x: usize, i: usize| v[i](x as u8);
    for a in 0..v.len() {
        let one = [set(2, a)];
        for op in 0x80..=0x84 { go(&one, &[op, 0x12]); go(&one, &[op, 0x22]) }
        go(&one, &[0x85, 2]);
        for op in [0x87, 0x88] { go(&one, &[op, 2]); go(&one, &[op, 0x12]) }
        go(&one, &[0x12]);
        for k in SMALL {
            for op in 0xd0..=0xd4 { go(&one, &[op, 0x12, k]); go(&one, &[op, 0x22, k]) }
            go(&one, &[0xa8, 0x12, k]);
            go(&one, &[0xa8, 0x22, k]);
            for op in [0x42, 0xe2] { go(&one, &[op, k, 0]) }
        }
        for op in [0xc4, 0xc5] { go(&one, &[op, 0x20, 0]) }
        for k in 0..16 { for op in [0xc6, 0xc7] { go(&one, &[op, 0x20 | k, 0]) } }
        for p in [0, 2] { go(&one, &[0xf0, 0x11, p, 0x20, 0]); go(&one, &[0xf0, 0x23, p, 0x22, 0x20]) }
        for b in 0..v.len() {
            let two = [set(2, a), set(3, b)];
            for op in (0x90..=0x9f).chain(0xa9..=0xac) { go(&two, &[op, 0x12, 3]); go(&two, &[op, 0x22, 3]); go(&two, &[op, 0x32, 3]) }
            for op in [0xa0, 0xa2] { go(&two, &[op, 0x12, 3]); go(&two, &[op, 0x22, 3]) }
            for op in 0xc0..=0xc3 { go(&two, &[op, 0x23, 0]) }
            for c in 0..v.len() {
                let three = [set(1, a), set(2, b), set(3, c)];
                go(&three, &[0xa1, 0x12, 3]);
                go(&three, &[0xa3, 0x12, 3]);
                go(&three, &[0xa4, 0x11, 0x23]);
                go(&three, &[0xa5, 0x12, 3]);
                for w in [2, 4, 8, 10, 12] {
                    if c < 2 { go(&three, &[0xa6, 0x31, 0x20 | w]) }
                    go(&three, &[0xa7, 0x12, 0x30 | w]);
                }
            }
        }
    }
    println!("{n} cases of single instructions, {} here, no difference: {ends:?}", ends.values().sum::<u64>());
}

/// Machine code without calls, built from additions, counts and jumps, some of it long. Both receivers have to say what a
/// third way to find the longest path says.
pub fn ways(t: &mut Translator, receiver: &[u8], count: u64, seed: u64) {
    let own = t.code(receiver, 0, 1).expect("the receiver is refused");
    let mut judge = native::Arena::new();
    judge.load(&own);
    // Every number a count can have, in both forms, with its jump to the right place and beside it. Only 1 to 127 count down.
    for form in [&[][..], &[0x40, 0xb8, 1, 2, 3, 4]] {
        for n in 0..=255u8 {
            for (op, off) in [(0x82, 0), (0x82, 1), (0x82, -1), (0x82, 64), (0x83, 0), (0x72, 0)] {
                let mut c = [form, &[0x49, 0x83, 0xee, n, 0x0f, op]].concat();
                c.extend((-64 - c.len() as i32 - 4 + off).to_le_bytes());
                c.push(0xc3);
                let fine = op == 0x82 && off == 0 && (1..128).contains(&n);
                let rust = eh02::receive(&c, &mut vec![0u16; c.len()]).is_ok();
                let (end, _) = judge.run(receiver, &[&c], &[], 1 << 20, 50, 1 << 30, 100);
                let humboldt = matches!(end, native::End::Returned(1, 1));
                if (rust, humboldt) != (fine, fine) { println!("DIFFERENT: {c:02x?} should be {fine}, Rust {rust}, Humboldt {humboldt}"); std::process::exit(1) }
            }
        }
    }
    // Ways that jump forward to a count: the bytes of the count belong to them. n additions, a jump over a return, a count.
    for n in (10600..10670).chain([1, 2]) {
        for more in 0..3 {
            let mut c = [0x48, 1, 0xc0].repeat(n);
            c.extend([0x48, 0x83, 0xc0, 1].repeat(more));
            c.extend([0xe9, 1, 0, 0, 0, 0xc3, 0x49, 0x83, 0xee, 1, 0x0f, 0x82]);
            c.extend((-64 - c.len() as i32 - 4).to_le_bytes());
            c.push(0xc3);
            let fine = n * 3 + more * 4 + 5 + 10 <= eh02::LONGEST as usize;
            let rust = eh02::receive(&c, &mut vec![0u16; c.len()]).is_ok();
            let (end, _) = judge.run(receiver, &[&c], &[], 1 << 20, 50, 1 << 40, 100);
            let humboldt = matches!(end, native::End::Returned(1, 1));
            if (rust, humboldt) != (fine, fine) { println!("DIFFERENT: {n} additions and {more} before a jump to a count should be {fine}, Rust {rust}, Humboldt {humboldt}"); std::process::exit(1) }
        }
    }
    let mut r = random::Random(0x452821e638d01377 ^ seed << 32);
    let (mut accepted, mut long) = (0, 0);
    for i in 0..count {
        // Pieces first, then where they lie, then the distances.
        #[derive(Clone, Copy)]
        enum Piece { Add, Count, Jump(bool), Return }
        let total = 1 + r.of(if i % 4 == 0 { 40000 } else { 300 }) as usize;
        let rare = 1 + r.of(if i % 2 == 0 { 40000 } else { 400 });
        let mut p: Vec<Piece> = (0..total).map(|_| match r.of(rare + 8) { 0 | 1 => Piece::Count, 2 => Piece::Jump(false), 3 | 4 => Piece::Jump(true), 5 if i % 3 == 0 => Piece::Return, _ => Piece::Add }).collect();
        p.push(Piece::Return);
        let size = |p: &Piece| match p { Piece::Add => 3, Piece::Count => 10, Piece::Jump(false) => 5, Piece::Jump(true) => 6, Piece::Return => 1 };
        let at: Vec<usize> = p.iter().scan(0, |a, p| { let s = *a; *a += size(p); Some(s) }).collect();
        let (mut c, mut to) = (vec![], vec![0usize; p.len()]);
        for (i, q) in p.iter().enumerate() {
            match q {
                Piece::Add => c.extend([0x48, 1, 0xc0]),
                Piece::Count => { c.extend([0x49, 0x83, 0xee, 1, 0x0f, 0x82]); c.extend((-64 - at[i] as i32 - 10).to_le_bytes()) }
                Piece::Return => c.push(0xc3),
                Piece::Jump(when) => {
                    // Mostly forward. Backward only to a count, or it would be refused at once.
                    let back: Vec<usize> = if r.of(5) == 0 { (0..i).filter(|k| matches!(p[*k], Piece::Count)).collect() } else { vec![] };
                    let reach = 1 + r.of(4000);
                    to[i] = if back.is_empty() { i + 1 + r.of(((p.len() - i - 1) as u64).min(reach)) as usize } else { back[r.of(back.len() as u64) as usize] };
                    if *when { c.extend([0x0f, 0x84]) } else { c.push(0xe9) }
                    c.extend((at[to[i]] as i32 - (at[i] + size(q)) as i32).to_le_bytes());
                }
            }
        }
        // From the last piece to the first: the longest way from the start of each until steps are counted.
        let mut far = vec![0usize; p.len() + 1];
        for i in (0..p.len()).rev() {
            let on = |k: usize| if k > i { far[k] } else { 0 };
            far[i] = size(&p[i]) + match p[i] { Piece::Add => far[i + 1], Piece::Return => 0, Piece::Jump(false) => on(to[i]), Piece::Jump(true) => far[i + 1].max(on(to[i])),
                // The count itself is part of the way to it, but what follows starts anew.
                Piece::Count => 0 };
        }
        let mut fine = far[0] <= eh02::LONGEST as usize;
        for (i, q) in p.iter().enumerate() { if matches!(q, Piece::Count | Piece::Return | Piece::Jump(false)) { fine &= far[i + 1] <= eh02::LONGEST as usize } }
        // Code that nothing reaches is measured from its start, so that the receiver needs to know no more than the way.
        let rust = eh02::receive(&c, &mut vec![0u16; c.len()]);
        let (end, _) = judge.run(receiver, &[&c], &[], 1 << 24, 50, 1 << 40, 100);
        let humboldt = match end { native::End::Returned(v, 1) => v as i64, _ => i64::MIN };
        if rust.is_ok() != fine || humboldt != rust.map_or_else(|e| -1 - e as i64, |_| 1) {
            std::fs::write("different.eh", &c).unwrap();
            println!("DIFFERENT after {i}: {} bytes, reference {fine}, Rust {rust:?}, Humboldt {humboldt}", c.len());
            std::process::exit(1);
        }
        accepted += fine as u64;
        long += (c.len() > eh02::LONGEST as usize) as u64;
    }
    assert!(accepted > count / 10 && long > count / 20 && accepted < count - count / 20, "{accepted} {long}");
    println!("{count} images of up to 400,000 bytes, {long} of them longer than one way can be, no difference. {accepted} accepted");
}

/// The longest way without counting steps in received code.
pub fn longest(code: &[u8]) -> usize {
    let mut m = vec![0u16; code.len()];
    if let Err(at) = eh02::receive(code, &mut m) { println!("NOT RECEIVED at {at} of {}", code.len()); return usize::MAX }
    let (mut at, mut way, mut most) = (0, 0, 0);
    while at < code.len() {
        let n = eh02::length(&code[at..]).unwrap();
        // The receiver leaves 1 + the way to a place, and 32,001 more where steps are counted.
        if m[at] as usize > eh02::LONGEST as usize + 1 { way = 0 } else { way = way.max(m[at] as usize - 1) + n; most = most.max(way) }
        if matches!(code[at], 0xe9 | 0xc3) { way = 0 }
        at += n;
    }
    most
}

/// Programs whose blocks are as long as they may be, filled with one kind of instruction or with many, on registers whose
/// kinds the translator cannot know. The machine code of each has to be received: no block may become longer than a way.
pub fn blocks(t: &mut Translator, count: u64, seed: u64) {
    let mut r = random::Random(0x13198a2e03707344 ^ seed << 32);
    let ops: Vec<u8> = (0..=255u8).filter(|b| width(*b) > 0 && !matches!(b, 1 | 2 | 3 | 0x10..=0x1f | 0x86 | 0x88 | 0xff)).collect();
    let (mut most, mut worst, mut size) = (0, 0, 0);
    for i in 0..count {
        let mut f = vec![b'H', b'B', b'0', b'3', 0xff, 0, 1, 1, 0, 7];
        // Function 0 hands every kind of value to function 1, which finds more of them in a list.
        f.extend([1, 0x25, 16, 0x83, 0x65, 0x27, 9, 0x21, 0, 0xa1, 0x61, 7, 0x21, 1, 0xa1, 0x61, 0, 0x21, 2, 0xa1, 0x61, 6]);
        f.extend([0x68, 1, 0x60, 0x79, 0x68, 1, 0x76, 0x09, 0x68, 1, 0x97, 0x60, 0x68, 1, 0x09, 0x76, 0x86, 0, 1]);
        f.extend((4..16).flat_map(|x| [0xa8, x << 4, x]));
        // One way out before all of it, or a call would never return.
        f.extend([0xea, 7, 12]);
        let one = if i < ops.len() as u64 { Some(ops[i as usize]) } else { None };
        for _ in 0..12 {
            f.push(2);
            let mut left = 255;
            loop {
                let b = one.unwrap_or_else(|| ops[r.of(ops.len() as u64) as usize]);
                let n = width(b);
                if n > left { break }
                left -= n;
                f.push(b);
                // Registers with a role, so that no instruction is sure to stop: numbers, bytes, a list, anything, results.
                let mut one = |s: &[u8]| s[r.of(s.len() as u64) as usize];
                let (i, j, k) = (one(&[4, 5, 6]), one(&[4, 5, 6]), one(&[4, 5, 6]));
                let (s, t, o, any, too) = (one(&[7, 8]), one(&[7, 8]), one(&[7, 8, 9]), one(&[10, 11]), one(&[4, 7, 10, 11]));
                let (to, n) = (one(&[12, 13, 14, 15]), one(&[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]));
                *f.last_mut().unwrap() = match b >> 4 { 2 | 3 | 5 | 6 | 7 | 11 => b & 0xf0 | to, 4 | 14 => b & 0xf0 | any, _ => b };
                match b {
                    0x40..=0x4f | 0xe0..=0xef => f.extend([n, n]),
                    0x60..=0x6f => f.extend([1, any << 4 | too, s << 4 | i]),
                    0xb0..=0xbf => f.extend([1, any << 4 | too]),
                    0x50..=0x5f => f.push(0),
                    0x80 | 0x84 => f.push(to << 4 | any),
                    0x81 => f.push(to << 4 | o),
                    0x82 | 0x83 => f.push(to << 4 | i),
                    0x85 => f.push(s),
                    0x87 => f.push((n & 1) << 4 | s),
                    0x90..=0x9e | 0xa9..=0xac => f.extend([to << 4 | i, j]),
                    0x9f => f.extend([to << 4 | any, too]),
                    0xa0 => f.extend([to << 4 | o, i]),
                    0xa1 => f.extend([o << 4 | i, if o == 9 { any } else { j }]),
                    0xa2 => f.extend([to << 4 | s, i]),
                    0xa3 => f.extend([i << 4 | s, j]),
                    0xa4 => f.extend([to << 4 | s, i << 4 | j]),
                    0xa5 => f.extend([s << 4 | i, t]),
                    0xa6 => f.extend([to << 4 | s, i << 4 | [2, 4, 8, 10, 12][n as usize % 5]]),
                    0xa7 => f.extend([s << 4 | i, k << 4 | [2, 4, 8, 10, 12][n as usize % 5]]),
                    0xa8 => f.extend([to << 4 | o, n]),
                    0xc0 | 0xc1 => f.extend([i << 4 | j, n]),
                    0xc2 | 0xc3 => f.extend([any << 4 | too, n]),
                    0xc4 | 0xc5 => f.extend([i << 4, n]),
                    0xc6 | 0xc7 => f.extend([i << 4 | n, n]),
                    0xd0..=0xd4 => f.extend([to << 4 | i, n]),
                    0xf1 => f.extend([to << 4, 1, any << 4 | too, s << 4 | i]),
                    0xf0 => f.extend([to << 4 | n % 5, n % 8, any << 4 | s, i << 4 | too]),
                    _ => (1..width(b)).for_each(|_| f.push(n)),
                }
            }
        }
        f.extend([2, 0x86, 0, 0xff]);
        let code = t.code(&f, 0xff, 1).unwrap_or_else(|e| panic!("refused: {} at {}\n{}", e & 255, e >> 8, trial::hex(&f)));
        let w = longest(&code);
        size += code.len();
        if w == usize::MAX { println!("{one:02x?}\n{}", trial::hex(&f)); std::process::exit(1) }
        if w > most { (most, worst) = (w, one.unwrap_or(0)) }
    }
    assert!(most > 1000 && most < eh02::LONGEST as usize, "the longest way cannot have {most} bytes");
    assert!(size as u64 > count * 15000, "the blocks were not translated: {size}");
    println!("{count} programs with the longest blocks, all received. The longest way without counting is {most} of {} bytes ({worst:02x})", eh02::LONGEST);
}
