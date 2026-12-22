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
    play(&hex(&(String::from("48423032 00 00 00") + code + "ff")), input, 0, 10_000).map(|r| r.0).map_err(|f| f.why)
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
    assert_eq!(answer("01 9f1002 11", b""), Err(Stop::Type)); // r2 was never set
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
    let r = play(&hex("48423032 00 00 01 0300 616263 01 5100 61 2241 62 11 ff"), b"", 0, 99).unwrap();
    assert_eq!((r.0, &r.1[..]), (None, &b"abcAabc"[..]));
}
#[test]
fn powers() {
    assert_eq!(play(&hex("48423032 04 00 00 01 2105 f01112 11 ff"), b"", 0, 99).unwrap().0, Some(7));
    let r = play(&hex("48423032 04 00 00 01 f01012 2200 2341 a11203 61 10 ff"), b"abc", 0, 99).unwrap();
    assert_eq!(r.1, b"Abcabc"); // the copy can be changed
}
#[test]
fn kept_state() {
    let f = hex("48423032 00 01 00 01 2100 a02401 d02201 a14102 12 ff");
    let r = play(&f, b"", 9, 99).unwrap();
    assert_eq!((r.0, &r.2[..]), (Some(10), &[10u8][..]));
    assert_eq!(play(&f, b"", 255, 99).unwrap_err().why, Stop::Range);
}
#[test]
fn refusals() {
    let why = |s: &str| play(&hex(s), b"", 0, 99).unwrap_err();
    assert_eq!(why("48423031 000000 01 11 ff").why, Stop::Header);
    assert_eq!(why("48423032 000001 0500 61 01 11 ff").why, Stop::Length);
    assert_eq!(why("48423032 000000 01 05 11 ff"), Fault { why: Stop::Opcode, at: 8 });
    assert_eq!(why("48423032 000000 01 11").why, Stop::End);
    assert_eq!(why("48423032 000000 11 ff").why, Stop::End);
    assert_eq!(why("48423032 000000 01 2100 ff").why, Stop::End);
    assert_eq!(why("48423032 000000 0200 01 11 ff"), Fault { why: Stop::End, at: 7 });
    assert_eq!(why("48423032 000000 01 11 ff ff").why, Stop::End);
    assert_eq!(why("48423032 000000 01 11 12 ff"), Fault { why: Stop::Unreachable, at: 9 });
    assert_eq!(why("48423032 000000 01 0300 ff").why, Stop::Block);
    assert_eq!(why("48423032 000000 01 0201 0300 01 0200 11 ff"), Fault { why: Stop::Block, at: 10 });
    assert_eq!(why("48423032 000000 01 0200 0200 11 ff"), Fault { why: Stop::Block, at: 10 });
    assert_eq!(why("48423032 000000 01 b101 11 ff").why, Stop::Function);
    assert_eq!(why("48423032 000000 01 bd00 11 ff").why, Stop::Operand);
    assert_eq!(why("48423032 000000 01 a61013 11 ff").why, Stop::Operand);
    assert_eq!(why("48423032 000000 01 5100 11 ff").why, Stop::Data);
    assert_eq!(why("48423032 020000 01 11 ff").why, Stop::Power);
    assert_eq!(why("48423032 010000 01 f01112 11 ff").why, Stop::Power);
    // No proper beginning of an accepted program is accepted.
    let g = hex("48423032 000001 0100 ff 01 2103 02c8 3101 d011ff 03c8 0201 11 01 11 ff");
    assert!(play(&g, b"", 0, 99).is_ok());
    (0..g.len()).for_each(|n| assert!(play(&g[..n], b"", 0, 99).unwrap_err().why.refused()));
}
#[test]
fn memory_comes_back() {
    // Function 1 makes 100 bytes and answers a number. Fifty calls fit in 700 bytes.
    assert_eq!(answer("01 2132 0200 b201 d011ff 4100 11 01 2164 8221 8112 11", b""), Ok(Some(0)));
    // It returns its second object. The caller drops each one it gets, but they add up.
    assert_eq!(answer("01 2105 0200 b201 d011ff 4100 11 01 2164 8221 8231 13", b""), Ok(Some(0)));
    assert_eq!(answer("01 2106 0200 b201 d011ff 4100 11 01 2164 8221 8231 13", b""), Err(Stop::Memory));
    // Function 1 stores a new object in the caller's older list. It must survive.
    assert_eq!(answer("01 2101 8351 8065 b601 2300 a04503 a07403 17 01 2103 8221 2300 2409 a12304 a10302 2100 11", b""), Ok(Some(9)));
    // A returned object moves down over the one made before it, and keeps its content.
    let r = play(&hex("48423032 00 00 01 0400 77788081 01 b101 11 01 2108 8221 2304 8243 2500 5600 a54506 14 ff"), b"", 0, 99).unwrap();
    assert_eq!(r.1, b"wx\x80\x81");
}
#[test]
fn time_is_bounded() {
    assert_eq!(answer("01 0200 0300", b""), Err(Stop::Steps));
    assert_eq!(answer("01 b100 11", b""), Err(Stop::Depth));
}

/// Random programs, with every reference checked before every instruction.
#[test]
fn hostile() {
    let mut r = random::Random(0x9e3779b97f4a7c15);
    let (mut finished, mut why) = (0u64, std::collections::BTreeMap::new());
    let rounds = std::env::var("ROUNDS").ok().and_then(|n| n.parse().ok()).unwrap_or(200_000);
    for i in 0..rounds {
        match play(&if i % 3 == 2 { random::bulk(&mut r) } else { random::program(&mut r) }, b"an input, (with) \"marks\"\n", 1, 400) {
            Ok(_) => finished += 1,
            Err(e) => *why.entry(std::format!("{:?}", e.why)).or_insert(0u64) += 1,
        }
    }
    std::println!("{rounds} programs, {finished} finished, {why:?}");
    assert!(finished > rounds / 20);
}
