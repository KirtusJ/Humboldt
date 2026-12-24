//! One small run of a program, described in a line that can be compared.
use humboldt::*;

pub const INPUT: &[u8] = b"an input, (with) \"marks\"\n";
pub const MEMORY: usize = 700;
pub const DEPTH: usize = 6;
pub const STEPS: u64 = 400;
pub const OUTPUT: usize = 4096;

pub fn hex(b: &[u8]) -> String {
    b.iter().map(|b| format!("{b:02x}")).collect()
}
pub fn dash(b: &[u8]) -> String {
    if b.is_empty() { "-".into() } else { hex(b) }
}
/// The powers of the tests: add the number of the power, or copy bytes.
pub struct Small(pub Vec<u8>);
impl Host for Small {
    fn put(&mut self, b: &[u8]) -> bool {
        if self.0.len() + b.len() >= OUTPUT { return false }
        self.0.extend(b);
        true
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
pub fn finished(answer: Option<i64>, out: &[u8], left: u64, keep: &[u8]) -> String {
    format!("finished {} {} {left} {}", answer.map_or("None".into(), |v| v.to_string()), dash(out), dash(keep))
}
pub fn portable(f: &[u8]) -> String {
    let mut room = vec![0; 1 << 17];
    let (p, _) = match Program::check(f, 5, &mut room) {
        Ok(p) => p,
        Err(e) => return format!("refused {} {}", e.why as u8, e.at),
    };
    let (mut keep, mut memory, mut frames, mut h) = (vec![1; p.keep()], vec![0; MEMORY], [FRAME; DEPTH], Small(vec![]));
    match run(&p, &[INPUT], &mut keep, &mut frames, &mut memory, STEPS, &mut h) {
        Ok(d) => finished(d.answer, &h.0, d.steps_left, &keep),
        // What it had written when it stopped has to be the same too, except for the piece that was too long.
        Err(e) => format!("stopped {} {} {}", e.why as u8, e.at, dash(&h.0)),
    }
}

/// Programs of the fuzz tests: two of three from one generator, and one from the other. Most random programs stop
/// after a few instructions, so half of them are repaired: where one stops, the instruction becomes a harmless
/// one of the same length, until the program ends in another way.
pub fn sample(r: &mut crate::random::Random, i: u64) -> Vec<u8> {
    if i % 4 == 3 { return crate::random::nested(r) }
    let mut f = if i % 3 == 2 { crate::random::bulk(r) } else { crate::random::program(r) };
    if r.of(2) == 0 {
        for _ in 0..60 {
            let end = portable(&f);
            let mut w = end.split(' ').skip(1).map(|n| n.parse::<usize>().unwrap_or(0));
            let (Some(why), Some(at)) = (w.next(), w.next()) else { break };
            if !end.starts_with("stopped") || !(32..=35).contains(&why) && why != 41 { break }
            let x = r.of(16) as u8;
            match width(f[at]) {
                2 => f[at..at + 2].copy_from_slice(&[0x20 | x, r.of(5) as u8]),
                3 => f[at..at + 3].copy_from_slice(&[0x30 | x, r.of(5) as u8, 0]),
                4 => f[at..at + 4].copy_from_slice(&[0x80, x << 4 | x, 0x20 | x, 1]),
                5 => f[at..at + 5].copy_from_slice(&[0x80, x << 4 | x, 0x30 | x, 2, 0]),
                _ => break,
            }
        }
    }
    f
}
