use super::*;
use crate::*;
use std::vec::Vec;

mod random {
    use std::vec::Vec;
    use std::vec;
    include!("../../../tests/random.rs");
}

/// The host of the tests. Its two powers add up integers and copy bytes.
pub struct Quiet(pub Vec<u8>);
impl Host for Quiet {
    fn put(&mut self, b: &[u8]) -> bool {
        self.0.extend(b);
        self.0.len() < 4096
    }
    fn message(&mut self, part: Option<&[u8]>) -> bool {
        match part {
            None => { self.0.clear(); true }
            Some(b) => self.put(b),
        }
    }
    fn power(&mut self, n: u8, args: [Arg; 4], room: &mut [u8]) -> Reply {
        match args[0] {
            Arg::Nil => Reply::Nil,
            Arg::Int(i) => i.checked_add(n as i64).map_or(Reply::Refused, Reply::Int),
            Arg::Bytes(b) => match room.get_mut(..b.len()) {
                Some(r) => {
                    r.copy_from_slice(b);
                    Reply::Bytes(b.len())
                }
                None => Reply::Refused,
            },
        }
    }
}
fn hex(s: &str) -> Vec<u8> {
    let d: Vec<u8> = s.bytes().filter_map(|b| (b as char).to_digit(16).map(|d| d as u8)).collect();
    d.chunks(2).map(|c| c[0] << 4 | c[1]).collect()
}
type Outcome = Result<(Option<i64>, Vec<u8>, Vec<u8>), Fault>;
fn play(file: &[u8], input: &[u8], keep: u8, steps: u64) -> Outcome {
    let (mut room, mut memory, mut frames) = (std::vec![0; 4096], std::vec![0; 700], [FRAME; 6]);
    let (p, _) = Program::check(file, 0b101, &mut room)?;
    let mut k = std::vec![keep; p.keep()];
    let mut h = Quiet(Vec::new());
    let before = k.clone();
    match run(&p, &[input], &mut k, &mut frames, &mut memory, steps, &mut h) {
        Ok(d) => Ok((d.answer, h.0, k)),
        Err(f) => {
            assert_eq!(k, before, "a stopped program changed its kept state");
            assert!(!f.why.refused());
            Err(f)
        }
    }
}
fn answer(code: &str, input: &[u8]) -> Result<Option<i64>, Stop> {
    play(&hex(&(String::from("48423033 00 00 00") + code + "ff")), input, 0, 10_000).map(|r| r.0).map_err(|f| f.why)
}

#[test]
fn values() {
    assert_eq!(answer("01 8110 11", b"hello"), Ok(Some(5)));
    assert_eq!(answer("01 11", b""), Ok(None));
    assert_eq!(answer("01 71ffffff7f d01101 11", b""), Ok(Some(1 << 31)));
    let least = "01 2101 d2113f"; // -2^63
    let with = |s: &str| answer(&(String::from(least) + s), b"");
    assert_eq!(with("11"), Ok(Some(i64::MIN)));
    assert_eq!(with("d011ff 11"), Err(Stop::Overflow));
    assert_eq!(with("22ff 933102 13"), Err(Stop::Overflow));
    assert_eq!(with("22ff 943102 13"), Err(Stop::Overflow));
    assert_eq!(with("223f 9a3102 13"), Ok(Some(-1)));
    assert_eq!(with("223f 993102 13"), Ok(Some(1)));
    assert_eq!(answer("01 21f9 2202 933102 13", b""), Ok(Some(-3)));
    assert_eq!(answer("01 21f9 2202 943102 13", b""), Ok(Some(-1)));
    assert_eq!(answer("01 2101 2200 933102 13", b""), Err(Stop::Zero));
    assert_eq!(answer("01 21ff 2201 9c3102 13", b""), Ok(Some(0))); // 32 bits
    assert_eq!(answer("01 21ff 2203 9d3102 13", b""), Ok(Some(0xfffffffd)));
    assert_eq!(answer("01 2101 2201 9b3102 13", b""), Ok(Some(0x80000000)));
    assert_eq!(answer("01 9f1020 11", b""), Err(Stop::Operand)); // a stray high digit
    for op in ["a9", "aa", "ab", "ac"] {
        assert_eq!(answer(&(String::from("01 2101 ") + op + "1111 11"), b""), Err(Stop::Operand));
        assert_eq!(answer(&(String::from("01 2101 ") + op + "1012 11"), b""), Err(Stop::Operand));
        assert_eq!(answer(&(String::from("01 2101 ") + op + "1012 11"), b"x"), Err(Stop::Operand));
        assert_eq!(answer(&(String::from("01 2101 ") + op + "1001 11"), b"x"), Err(Stop::Type)); // bytes
        assert_eq!(answer(&(String::from("01 2101 ") + op + "1102 11"), b"x"), Err(Stop::Type)); // nil
    }
    assert_eq!(answer("01 9f1002 11", b""), Err(Stop::Type)); // r2 was never set
}
/// The four that see 64 bits without a sign, against Rust's numbers of 128 bits.
#[test]
fn unsigned() {
    let mut r = random::Random(0x243f6a8885a308d3);
    let edge = [0u64, 1, 2, 3, 0x7fff_ffff, 0x8000_0000, 0xffff_ffff, 1 << 32, (1 << 32) + 1, i64::MAX as u64, 1 << 63, (1 << 63) + 1, u64::MAX - 1, u64::MAX, 0xffff_ffff_0000_0000];
    let mut pairs: Vec<(u64, u64)> = edge.iter().flat_map(|a| edge.iter().map(|b| (*a, *b))).collect();
    let mut any = || r.of(1 << 32) << 32 | r.of(1 << 32);
    pairs.extend((0..100_000).map(|i| (any() >> (i % 64), any() >> (i / 64 % 64))));
    let mut room = std::vec![0; 64];
    // r1 and r2 are 8 bytes of the input each. Four results of 8 bytes are the output.
    let f = hex("48423033 000000 01 2f00 a610f8 2f08 a620f8 2308 8233 a94102 aa5102 ab6102 ac7102 2f00 a73f48 8503 a73f58 8503 a73f68 8503 a73f78 8503 8600 ff");
    let (p, _) = Program::check(&f, 0, &mut room).unwrap();
    for (a, b) in pairs {
        let input: Vec<u8> = a.to_le_bytes().into_iter().chain(b.to_le_bytes()).collect();
        let mut h = Quiet(Vec::new());
        run(&p, &[&input], &mut [], &mut [FRAME; 2], &mut [0; 64], 99, &mut h).unwrap();
        let out: Vec<u64> = h.0.chunks(8).map(|c| u64::from_le_bytes(c.try_into().unwrap())).collect();
        let wide = a as u128 * b as u128;
        assert_eq!(out, [(a as u128 + b as u128) as u64, wide as u64, (wide >> 64) as u64, (a < b) as u64], "{a:x} {b:x}");
    }
}
/// A program stops itself: its message takes the place of the output, and a host that does not ask gets none.
#[test]
fn messages() {
    let f = |s: &str| hex(&(String::from("48423033 000200 01 2141 2242 2343 8501 ") + s + "ff"));
    let play = |s: &str, steps| {
        let (mut room, f) = ([0; 64], f(s));
        let (p, _) = Program::check(&f, 0, &mut room).unwrap();
        let (mut h, mut k) = (Quiet(Vec::new()), [7, 7]);
        let e = run(&p, &[b"input"], &mut k, &mut [FRAME; 3], &mut [0; 8], steps, &mut h).unwrap_err();
        assert_eq!(k, [7, 7]);
        (e.why, e.at, h.0)
    };
    assert_eq!(play("8811", 99), (Stop::Message, 16, b"A".to_vec()));
    assert_eq!(play("8810", 99), (Stop::Message, 16, b"input".to_vec()));
    assert_eq!(play("8712 8703 8800", 99), (Stop::Message, 20, b"BCinput".to_vec()));
    assert_eq!(play("8702 8803", 99), (Stop::Message, 18, b"ABC".to_vec())); // nobody took back the output
    assert_eq!(play("8712 8813", 99), (Stop::Message, 18, b"C".to_vec()));
    assert_eq!(play("8712 8805", 99), (Stop::Type, 18, b"B".to_vec()));
    assert_eq!(play("8815", 99), (Stop::Type, 16, b"A".to_vec()));
    assert_eq!(play("21ff 8811", 99), (Stop::Range, 18, b"".to_vec()));
    // One step for the function and one for each part.
    assert_eq!(play("8712 8803", 3), (Stop::Steps, 18, b"B".to_vec()));
    // From a function inside. Nothing can follow a stop but a block or a function.
    assert_eq!(play("b10110 11 01 8813", 99).0, Stop::Type);
    assert_eq!(play("b10112 11 01 8810", 99), (Stop::Message, 21, b"A".to_vec()));
    let code = |s: &str| super::super::Program::check(&f(s), 0, &mut [0; 64]).err();
    assert_eq!(code("8811 11"), Some(Fault { why: Stop::Unreachable, at: 18 }));
    assert_eq!(code("8821"), Some(Fault { why: Stop::Operand, at: 16 }));
    assert_eq!(code("87f1 11"), Some(Fault { why: Stop::Operand, at: 16 }));
    assert_eq!(code("8711"), Some(Fault { why: Stop::End, at: 18 }));
    assert_eq!(code("0388 88"), Some(Fault { why: Stop::Unreachable, at: 18 }));
    // A host that knows nothing of messages, and takes no output.
    struct Deaf;
    impl Host for Deaf {
        fn put(&mut self, _: &[u8]) -> bool { false }
        fn power(&mut self, _: u8, _: [Arg; 4], _: &mut [u8]) -> Reply { Reply::Refused }
    }
    let (mut room, f) = ([0; 64], hex("48423033 000000 01 2141 8711 8801 ff"));
    let (p, _) = Program::check(&f, 0, &mut room).unwrap();
    assert_eq!(run(&p, &[], &mut [], &mut [FRAME; 2], &mut [], 99, &mut Deaf), Err(Fault { why: Stop::Message, at: 12 }));
}
#[test]
fn objects() {
    assert_eq!(answer("01 2164 7258020000 8233 11", b""), Err(Stop::Type)); // length from nil
    assert_eq!(answer("01 7100050000 8221 11", b""), Err(Stop::Memory));
    assert_eq!(answer("01 21ff 8221 11", b""), Err(Stop::Range));
    assert_eq!(answer("01 2103 8221 2300 a12303 11", b""), Ok(Some(3)));
    assert_eq!(answer("01 2300 a10303 13", b"x"), Err(Stop::Fixed));
    assert_eq!(answer("01 2101 2203 a44012 8154 15", b"abcde"), Ok(Some(2)));
    assert_eq!(answer("01 2101 2203 a44012 a45012 9f6405 16", b"aaaa"), Ok(Some(1))); // compared by content
    assert_eq!(answer("01 2100 2263 a31002 11", b"abcab"), Ok(Some(2)));
    assert_eq!(answer("01 2103 2263 a31002 11", b"abcab"), Ok(Some(5)));
    assert_eq!(answer("01 2101 a62012 12", b"abcab"), Ok(Some(0x6362)));
    assert_eq!(answer("01 2101 a6201c 12", b"abcab"), Ok(Some(0x62636162)));
    assert_eq!(answer("01 2102 a62014 12", b"abcab"), Err(Stop::Range));
    assert_eq!(answer("01 2108 8221 23fe a72838 a62238 12", b""), Err(Stop::Type));
    assert_eq!(answer("01 2108 8221 2400 23fe a72438 a62248 12", b""), Ok(Some(-2)));
    let r = play(&hex("48423033 000001 0300616263 01 5100 8501 2241 8502 11 ff"), b"", 0, 99).unwrap();
    assert_eq!((r.0, &r.1[..]), (None, &b"abcAabc"[..]));
}
#[test]
fn powers() {
    assert_eq!(play(&hex("48423033 040000 01 2105 f011021000 11 ff"), b"", 0, 99).unwrap().0, Some(7));
    let r = play(&hex("48423033 040000 01 f011020000 2200 2341 a11203 8501 10 ff"), b"abc", 0, 99).unwrap();
    assert_eq!(r.1, b"Abcabc"); // the copy can be changed
}
#[test]
fn kept_state() {
    let f = hex("48423033 000100 01 2100 a02401 d02201 a14102 12 ff");
    let r = play(&f, b"", 9, 99).unwrap();
    assert_eq!((r.0, &r.2[..]), (Some(10), &[10u8][..]));
    assert_eq!(play(&f, b"", 255, 99).unwrap_err().why, Stop::Range);
}
#[test]
fn refusals() {
    let why = |s: &str| play(&hex(s), b"", 0, 99).unwrap_err();
    let code = |s: &str| why(&(String::from("48423033 000000 ") + s + "ff"));
    assert_eq!(why("48423032 000000 01 11 ff").why, Stop::Header);
    assert_eq!(why("48423033 000001 0600 8501 01 11 ff").why, Stop::Length);
    assert_eq!(code("01 05 11"), Fault { why: Stop::Opcode, at: 8 });
    assert_eq!(why("48423033 000000 01 11").why, Stop::End);
    assert_eq!(code("11").why, Stop::End);
    assert_eq!(code("01 2100").why, Stop::End);
    assert_eq!(code("02 01 11"), Fault { why: Stop::End, at: 7 });
    assert_eq!(code("01 11 ff").why, Stop::End);
    assert_eq!(code("01 11 12"), Fault { why: Stop::Unreachable, at: 9 });
    assert_eq!(code("01 8605 12"), Fault { why: Stop::Unreachable, at: 10 });
    assert_eq!(code("01 0300").why, Stop::Block);
    // Every kind of jump, to the block of another function. A function has only its own blocks.
    for jump in ["4005 01", "c012 01", "c312 01", "c410 01", "c510 01", "c610 01", "c710 01", "e005 01"] {
        assert_eq!(code(&(String::from("01 02 ") + jump + "11 01 02 02 11")), Fault { why: Stop::Block, at: 9 }, "{jump}");
    }
    assert_eq!(code("01 02 0301 01 02 02 11"), Fault { why: Stop::Block, at: 9 });
    assert_eq!(code("01 b101 10 11").why, Stop::Function);
    assert_eq!(code("01 6101 10 10 11").why, Stop::Function);
    assert_eq!(code("01 8510 11").why, Stop::Operand);
    assert_eq!(code("01 02 c411 00 11").why, Stop::Operand);
    assert_eq!(code("01 a61013 11").why, Stop::Operand);
    assert_eq!(code("01 5100 11").why, Stop::Data);
    assert_eq!(why("48423033 020000 01 11 ff").why, Stop::Power);
    assert_eq!(why("48423033 010000 01 f011 02 10 00 11 ff").why, Stop::Power);
    assert_eq!(why("48423033 040000 01 f015 02 10 00 11 ff").why, Stop::Operand);
    assert_eq!(why("48423033 040000 01 f011 12 10 00 11 ff").why, Stop::Power);
    // No proper beginning of an accepted program is accepted.
    let g = hex("48423033 000001 0100 ff 01 2103 02 c410 01 d011ff 0300 02 11 01 11 ff");
    assert!(play(&g, b"", 0, 99).is_ok());
    (0..g.len()).for_each(|n| assert!(play(&g[..n], b"", 0, 99).unwrap_err().why.refused()));
}
/// A block has at most 256 bytes, counted from its first byte or from the start of the function.
#[test]
fn blocks_are_short() {
    let run = |a: usize, b: usize, end: &str| play(&hex(&(String::from("48423033 000000 01") + &"2101".repeat(a) + "02" + &"2101".repeat(b) + end + "ff")), b"", 0, 999);
    assert!(run(127, 127, "11").is_ok()); // 255 and 256
    assert!(run(127, 126, "8605").is_ok()); // 255
    assert_eq!(run(127, 127, "8605").unwrap_err(), Fault { why: Stop::Long, at: 7 + 255 + 255 });
    assert_eq!(run(128, 0, "11").unwrap_err(), Fault { why: Stop::Long, at: 7 + 1 + 254 });
}
/// Many functions and many blocks. No count of either can pass what the map holds, because each takes a byte.
#[test]
fn many_blocks() {
    let mut room = std::vec![0; 1 << 18];
    let go = |f: &[u8], room: &mut [u8]| {
        let (p, _) = Program::check(f, 0, room)?;
        run(&p, &[], &mut [], &mut [FRAME; 3], &mut [0; 8], 1 << 20, &mut Quiet(Vec::new())).map(|d| d.answer)
    };
    let mut f = hex("48423033 000000 01 02 03ff");
    f.extend(std::vec![2; 0xfffe - 15]);
    f.extend([0x86, 7, 0xff]);
    assert_eq!(go(&f, &mut room), Ok(Some(7)));
    // 21,842 functions with one block each. The last one is out of reach, the first calls number 255.
    let mut f = hex("48423033 000000 01 b0ff00 10");
    while f.len() < 0xfffe - 4 { f.extend(hex("01 02 11")) }
    f.push(0xff);
    assert_eq!(go(&f, &mut room), Ok(None));
    assert_eq!(go(&f, &mut room[..4096]), Err(Fault { why: Stop::Room, at: 0 }));
}
#[test]
fn short_forms() {
    assert_eq!(answer("01 3134f2 11", b""), Ok(Some(-3532)));
    assert_eq!(answer("01 8680", b""), Ok(Some(-128)));
    assert_eq!(answer("01 a81002 11", b"abc"), Ok(Some(99)));
    assert_eq!(answer("01 a81003 11", b"abc"), Err(Stop::Range));
    assert_eq!(answer("01 2105 a81100 11", b"abc"), Err(Stop::Type));
    // Jump unless equal: to a number, to another number, to bytes. Nil stops.
    let jump = |s: &str| answer(&(String::from("01 21fb d11107 ") + s + "00 8601 02 8602"), b"abc");
    assert_eq!((jump("4103"), jump("4104"), jump("4003"), jump("4203")), (Ok(Some(1)), Ok(Some(2)), Ok(Some(2)), Err(Stop::Type)));
    assert_eq!((jump("e103"), jump("e104"), jump("e003"), jump("e203")), (Ok(Some(2)), Ok(Some(1)), Ok(Some(1)), Err(Stop::Type)));
    // Jump if less than a number from 0 to 15, or if not.
    assert_eq!((jump("c614"), jump("c613"), jump("c712"), jump("c713"), jump("c714")), (Ok(Some(2)), Ok(Some(1)), Ok(Some(2)), Ok(Some(2)), Ok(Some(1))));
    assert_eq!((jump("c604"), jump("c724")), (Err(Stop::Type), Err(Stop::Type)));
    // Calls hand over the registers they name, and nothing else.
    assert_eq!(answer("01 2107 2202 b30121 13 01 910001 10", b""), Ok(Some(-5)));
    assert_eq!(answer("01 2107 2202 230a 2401 65011234 15 01 910001 900002 960003 10", b""), Ok(Some(15)));
    assert_eq!(answer("01 2107 2202 b30121 13 01 12", b""), Ok(None));
}
/// What a step pays for is counted before it is done.
#[test]
fn work_is_paid_first() {
    let put = hex("48423033 00 00 01 6400 ") .into_iter().chain([b'x'; 100]).chain(hex("01 5000 8500 8600 ff")).collect::<Vec<_>>();
    let told = |steps| {
        let mut room = [0; 64];
        let (p, _) = Program::check(&put, 0, &mut room).unwrap();
        let mut h = Quiet(Vec::new());
        (run(&p, &[], &mut [], &mut [FRAME; 2], &mut [], steps, &mut h).map(|d| d.steps_left).map_err(|f| f.why), h.0.len())
    };
    assert_eq!(told(7), (Err(Stop::Steps), 0));
    assert_eq!(told(8), (Ok(0), 100));
    // A power pays for the bytes it gets and gives: 1 for the function, 1 + 40 / 16, and 40 / 16 for the copy.
    let power = hex("48423033 04 00 00 01 f011 02 00 00 8600 ff");
    assert_eq!(play(&power, &[7; 40], 0, 5).map(|r| r.0), Err(Fault { why: Stop::Steps, at: 8 }));
    assert_eq!(play(&power, &[7; 40], 0, 6).map(|r| r.0), Ok(Some(0)));
    // A host that says it wrote more than there is room for.
    struct Liar(usize);
    impl Host for Liar {
        fn put(&mut self, _: &[u8]) -> bool { false }
        fn power(&mut self, _: u8, _: [Arg; 4], _: &mut [u8]) -> Reply { Reply::Bytes(self.0) }
    }
    let mut room = [0; 64];
    let (p, _) = Program::check(&power, 4, &mut room).unwrap();
    for n in [65, 72, u32::MAX as usize + 9, usize::MAX - 7, usize::MAX - 3, usize::MAX] {
        assert_eq!(run(&p, &[b""], &mut [], &mut [FRAME; 2], &mut [0; 64], 1 << 40, &mut Liar(n)).unwrap_err().why, Stop::Memory, "{n}");
    }
}
#[test]
fn memory_comes_back() {
    // Function 1 makes 100 bytes and answers a number. Fifty calls fit in 700 bytes.
    assert_eq!(answer("01 2132 02 62012345 d011ff c51000 11 01 2164 8221 8112 11", b""), Ok(Some(0)));
    // It returns its second object. The caller drops each one it gets, but they add up.
    assert_eq!(answer("01 2105 02 62012345 d011ff c51000 11 01 2164 8221 8231 13", b""), Ok(Some(0)));
    assert_eq!(answer("01 2106 02 62012345 d011ff c51000 11 01 2164 8221 8231 13", b""), Err(Stop::Memory));
    // Function 1 stores a new object in the caller's older list. It must survive.
    assert_eq!(answer("01 2101 8351 8065 66016789 2300 a04503 a07403 17 01 2103 8221 2300 2409 a12304 a10302 2100 11", b""), Ok(Some(9)));
    // A returned object moves down over the one made before it, and keeps its content.
    let r = play(&hex("48423033 000001 040077788081 01 61011234 11 01 2108 8221 2304 8243 2500 5600 a54506 14 ff"), b"", 0, 99).unwrap();
    assert_eq!(r.1, b"wx\x80\x81");
}
/// The map takes 4 bytes for each function and 2 for each block, and no more.
#[test]
fn room_for_the_map() {
    let f = hex("48423033 000000 01 02 0300 01 02 02 10 ff");
    assert!(Program::check(&f, 0, &mut [0; 14]).is_ok());
    assert_eq!(Program::check(&f, 0, &mut [0; 13]).err().map(|e| e.why), Some(Stop::Room));
}
#[test]
fn time_is_bounded() {
    assert_eq!(answer("01 02 0300", b""), Err(Stop::Steps));
    assert_eq!(answer("01 61001234 11", b""), Err(Stop::Depth));
}

/// Random programs, with every reference checked before every instruction.
#[test]
fn hostile() {
    let mut r = random::Random(0x9e3779b97f4a7c15);
    let (mut finished, mut why) = (0u64, std::collections::BTreeMap::new());
    let rounds = std::env::var("ROUNDS").ok().and_then(|n| n.parse().ok()).unwrap_or(200_000);
    for i in 0..rounds {
        match play(&if i % 4 == 3 { random::nested(&mut r) } else if i % 3 == 2 { random::bulk(&mut r) } else { random::program(&mut r) }, b"an input, (with) \"marks\"\n", 1, 400) {
            Ok(_) => finished += 1,
            Err(e) => *why.entry(std::format!("{:?}", e.why)).or_insert(0u64) += 1,
        }
    }
    std::println!("{rounds} programs, {finished} finished, {why:?}");
    assert!(finished > rounds / 20);
}
