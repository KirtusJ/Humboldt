//! shelf-test FILES.hb [ROUNDS] [SEED]
//!
//! Runs programs/files.txt in the portable machine with a disk that this program plays. The disk keeps what was written
//! since the last flush in doubt. Now and then the power fails: some of those writes are lost, some arrive in part, and
//! the program starts again with what is left. Then the files have to be those from before the interrupted order or those
//! after it. Without a failure every answer has to be that of a simple model.
use humboldt::*;
use std::collections::{BTreeMap, HashMap};

const BLOCK: usize = 4096;
struct Random(u64);
impl Random {
    fn next(&mut self) -> u64 { self.0 ^= self.0 << 13; self.0 ^= self.0 >> 7; self.0 ^= self.0 << 17; self.0.wrapping_mul(0x2545f4914f6cdd1d) }
    fn below(&mut self, n: usize) -> usize { (self.next() >> 16) as usize % n.max(1) }
}
type Files = BTreeMap<String, Option<Vec<u8>>>; // None is a folder
#[derive(Clone, Debug)]
enum Order { Write(String, Vec<u8>), Read(String), Remove(String, bool), Rename(String, String), Folder(String), List(String), Facts(String) }
#[derive(Clone, Debug, PartialEq)]
enum Answer { Nil, Int(i64), Bytes(Vec<u8>) }

struct World { r: Random, disk: Vec<u8>, doubt: Vec<(usize, Vec<u8>)>, orders: Vec<Order>, at: usize, answers: Vec<Answer>, cut: Option<usize>, clock: i64, writes: usize, said: Vec<u8>, walks: bool }
fn folders(name: &str) -> Vec<String> { name.match_indices('/').skip(1).map(|(i, _)| name[..i].to_string()).collect() }

impl World {
    /// The power fails: each write in doubt is lost, arrives, or arrives in part.
    fn fail(&mut self) {
        for (b, d) in std::mem::take(&mut self.doubt) {
            let n = d.len() / 512;
            match self.r.below(4) {
                0 => {}
                1 => for s in 0..n { if self.r.below(2) == 0 { self.disk[b * BLOCK + s * 512..][..512].copy_from_slice(&d[s * 512..][..512]) } },
                2 => { let k = self.r.below(n + 1) * 512; self.disk[b * BLOCK..][..k].copy_from_slice(&d[..k]) }
                _ => self.disk[b * BLOCK..][..d.len()].copy_from_slice(&d),
            }
        }
    }
    fn message(&self) -> Vec<u8> {
        let mut m = vec![0u8; 64];
        let set = |m: &mut Vec<u8>, i: usize, v: &[u8]| {
            let at = m.len(); m.extend(v); while m.len() % 8 != 0 { m.push(0) }
            m[16 + i * 8..][..8].copy_from_slice(&(at as u64 | (v.len() as u64) << 32).to_le_bytes()); m[40 + i] = 2;
        };
        let w: u64 = match &self.orders[self.at] {
            Order::Write(n, d) => { set(&mut m, 0, n.as_bytes()); set(&mut m, 1, d); 2 }
            Order::Read(n) => { set(&mut m, 0, n.as_bytes()); 1 }
            Order::Remove(n, all) => { set(&mut m, 0, n.as_bytes()); m[24] = *all as u8; m[41] = 1; 4 }
            Order::Rename(a, b) => { set(&mut m, 0, a.as_bytes()); set(&mut m, 1, b.as_bytes()); 5 }
            Order::Folder(n) => { set(&mut m, 0, n.as_bytes()); 6 }
            Order::List(n) => { set(&mut m, 0, n.as_bytes()); 3 }
            Order::Facts(n) => { set(&mut m, 0, n.as_bytes()); 7 }
        };
        m[8..16].copy_from_slice(&w.to_le_bytes());
        let at = m.len(); m.extend([0; 128]);
        m[48..56].copy_from_slice(&(at as u64 | 128 << 32).to_le_bytes());
        m
    }
    fn power_cut(&mut self) -> bool { self.writes += 1; self.cut == Some(self.writes) }
}
impl Host for World {
    fn put(&mut self, _: &[u8]) -> bool { false }
    fn power(&mut self, n: u8, a: [Arg; 4], room: &mut [u8]) -> Reply {
        let int = |i: usize| if let Arg::Int(v) = a[i] { v } else { 0 };
        let give = |room: &mut [u8], b: &[u8]| { room[..b.len()].copy_from_slice(b); Reply::Bytes(b.len()) };
        if n == 0 { self.clock += 1000; return Reply::Int(self.clock) }
        if n == 2 { if let Arg::Bytes(b) = a[0] { self.said.extend(b) } return Reply::Nil }
        match int(0) & 255 {
            2 => { if self.at == self.orders.len() { return Reply::Refused } let m = self.message(); give(room, &m) }
            3 => {
                self.answers.push(match a[2] { Arg::Nil => Answer::Nil, Arg::Int(v) => Answer::Int(v), Arg::Bytes(b) => Answer::Bytes(b.to_vec()) });
                if self.walks {
                    // Everything that is there: each folder that is listed leads to more questions.
                    if let (Order::List(n), Answer::Bytes(b)) = (self.orders[self.at].clone(), self.answers.last().unwrap()) {
                        for (name, kind, _) in entries(b) { if !(n.is_empty() && name == "system") { let p = format!("{n}/{name}"); self.orders.push(if kind == 2 { Order::List(p) } else { Order::Read(p) }) } }
                    }
                }
                self.at += 1;
                Reply::Int(1)
            }
            101 => {
                let (b, n) = (int(1) as usize, int(2) as usize);
                room[..n * BLOCK].copy_from_slice(&self.disk[b * BLOCK..][..n * BLOCK]);
                for (at, d) in &self.doubt { for i in 0..d.len() / BLOCK { if (b..b + n).contains(&(at + i)) { room[(at + i - b) * BLOCK..][..BLOCK].copy_from_slice(&d[i * BLOCK..][..BLOCK]) } } }
                Reply::Bytes(n * BLOCK)
            }
            102 => { let Arg::Bytes(d) = a[2] else { return Reply::Refused }; self.doubt.push((int(1) as usize, d.to_vec())); if self.power_cut() { return Reply::Refused } Reply::Int(1) }
            103 => {
                if self.power_cut() { return Reply::Refused }
                for (b, d) in std::mem::take(&mut self.doubt) { self.disk[b * BLOCK..][..d.len()].copy_from_slice(&d) }
                Reply::Int(1)
            }
            104 => Reply::Int((self.disk.len() / BLOCK) as i64),
            13 => give(room, &[0u8; 8]),
            _ => Reply::Int(1),
        }
    }
}

/// What the model answers, and what it is like after that. None: it depends on how much is free.
fn model(f: &mut Files, o: &Order) -> Answer {
    let is_folder = |f: &Files, n: &str| n.is_empty() || matches!(f.get(n), Some(None));
    let ways = |f: &mut Files, n: &str| { for p in folders(n) { if let Some(Some(_)) = f.get(&p) { return false } f.insert(p, None); } true };
    match o {
        Order::Write(n, d) => { if is_folder(f, n) { return Answer::Nil } if !ways(f, n) { return Answer::Nil } f.insert(n.clone(), Some(d.clone())); Answer::Int(1) }
        Order::Read(n) => match f.get(n) { Some(Some(d)) => Answer::Bytes(d.clone()), _ => Answer::Nil },
        Order::Folder(n) => { if let Some(Some(_)) = f.get(n) { return Answer::Nil } if !ways(f, n) { return Answer::Nil } f.insert(n.clone(), None); Answer::Int(1) }
        Order::Remove(n, all) => {
            if !f.contains_key(n) { return Answer::Nil }
            let below: Vec<String> = f.keys().filter(|k| k.starts_with(&format!("{n}/"))).cloned().collect();
            if !below.is_empty() && !all { return Answer::Nil }
            for k in below { f.remove(&k); }
            f.remove(n); Answer::Int(1)
        }
        Order::Rename(a, b) => {
            if !f.contains_key(a) { return Answer::Nil }
            if a == b { return Answer::Int(1) }
            if b.starts_with(&format!("{a}/")) || is_folder(f, b) || f.contains_key(b) && is_folder(f, a) || !ways(f, b) { return Answer::Nil }
            let all: Vec<String> = f.keys().filter(|k| *k == a || k.starts_with(&format!("{a}/"))).cloned().collect();
            for k in all { let v = f.remove(&k).unwrap(); f.insert(format!("{b}{}", &k[a.len()..]), v); }
            Answer::Int(1)
        }
        Order::List(n) => {
            if !is_folder(f, n) { return Answer::Nil }
            let mut o: Vec<(String, u8, u64)> = f.iter().filter(|(k, _)| k.starts_with(&format!("{n}/")) && !k[n.len() + 1..].contains('/')).map(|(k, v)| (k[n.len() + 1..].to_string(), if v.is_some() { 1 } else { 2 }, v.as_ref().map_or(0, |d| d.len() as u64))).collect();
            if n.is_empty() { o.push(("system".into(), 2, 0)) }
            o.sort();
            Answer::Bytes(format!("{o:?}").into_bytes())
        }
        Order::Facts(n) => match f.get(n) { Some(v) => { let mut b = vec![if v.is_some() { 1 } else { 2 }]; b.extend((v.as_ref().map_or(0, |d| d.len()) as u64).to_le_bytes()); Answer::Bytes(b) } None if n.is_empty() => Answer::Bytes(vec![2, 0, 0, 0, 0, 0, 0, 0, 0]), None => Answer::Nil },
    }
}
/// The answer of the program in the form of the model: lists sorted, no times
fn plain(o: &Order, a: &Answer) -> Answer {
    match (o, a) {
        (Order::List(_), Answer::Bytes(b)) => {
            let mut v = entries(b);
            v.sort();
            Answer::Bytes(format!("{v:?}").into_bytes())
        }
        (Order::Facts(_), Answer::Bytes(b)) => Answer::Bytes(b[..9].to_vec()),
        _ => a.clone(),
    }
}
fn name(r: &mut Random) -> String {
    let mut s = String::new();
    for _ in 0..1 + r.below(3) { s += &format!("/{}", ["a", "b", "cc", "long name with spaces", "é", "f1", "f2", "f3"][r.below(8)]) }
    s
}
fn order(r: &mut Random, large: bool) -> Order {
    match r.below(20) {
        0..=8 => {
            let n = match if large && r.below(2) == 0 { 2 } else { r.below(12) } { 0 => 0, 1 => BLOCK, 2 => 1 + r.below(300_000), 3 => (1 << 20) + r.below(700_000), _ => r.below(20_000) };
            let k = r.next();
            Order::Write(name(r), (0..n).map(|i| (k.wrapping_mul(i as u64 | 1) >> 29) as u8).collect())
        }
        9..=11 => Order::Read(name(r)),
        12..=13 => Order::Remove(name(r), r.below(2) == 0),
        14..=15 => Order::Rename(name(r), name(r)),
        16 => Order::Folder(name(r)),
        17..=18 => Order::List(if r.below(3) == 0 { String::new() } else { name(r) }),
        _ => Order::Facts(name(r)),
    }
}
fn go(p: &Program, w: &mut World, memory: &mut [u8], frames: &mut [Frame]) -> Fault {
    w.at = 0; w.answers.clear(); w.writes = 0; w.said.clear();
    run(p, &[], &mut [], frames, memory, 1 << 50, w).err().expect("it does not return")
}
/// Everything that is there, by its own answers
fn look(p: &Program, w: &mut World, memory: &mut [u8], frames: &mut [Frame]) -> Files {
    w.cut = None;
    w.orders = vec![Order::List(String::new())];
    w.walks = true;
    let e = go(p, w, memory, frames);
    w.walks = false;
    assert!(!String::from_utf8_lossy(&w.said).contains("missing"), "{}", String::from_utf8_lossy(&w.said));
    assert!(w.answers.len() == w.orders.len(), "it stopped at {} ({}) after {} answers. {}", e.at, e.why.text(), w.answers.len(), String::from_utf8_lossy(&w.said));
    let mut f = Files::new();
    for (o, a) in w.orders.iter().zip(&w.answers) {
        match (o, a) {
            (Order::List(n), Answer::Bytes(_)) => { if !n.is_empty() { f.insert(n.clone(), None); } }
            (Order::Read(n), Answer::Bytes(d)) => { f.insert(n.clone(), Some(d.clone())); }
            _ => panic!("{o:?} cannot be answered. {}", String::from_utf8_lossy(&w.said)),
        }
    }
    f
}
/// The entries of a list: name, kind, size
fn entries(b: &[u8]) -> Vec<(String, u8, u64)> {
    let (mut v, mut i) = (vec![], 0);
    while i < b.len() { let n = b[i] as usize | (b[i + 1] as usize) << 8; v.push((String::from_utf8(b[i + 19..][..n].to_vec()).unwrap(), b[i + 2], u64::from_le_bytes(b[i + 3..][..8].try_into().unwrap()))); i += 19 + n }
    v
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let file = std::fs::read(&a[0]).unwrap();
    let (rounds, seed) = (a.get(1).map_or(200, |s| s.parse::<u64>().unwrap()), a.get(2).map_or(1, |s| s.parse::<u64>().unwrap()));
    let mut room = vec![0; 1 << 18];
    let (p, _) = Program::check(&file, 0xff, &mut room).unwrap();
    let (mut memory, mut frames) = (vec![0u8; 80 << 20], vec![FRAME; 1000]);
    let (mut cuts, mut done, mut before, mut full) = (0, 0u64, 0, 0);
    let mut kinds: HashMap<&str, usize> = HashMap::new();
    for i in a.get(3).map_or(0, |s| s.parse::<u64>().unwrap())..rounds {
        let mut r = Random((seed << 32 | i).wrapping_mul(0x9e3779b97f4a7c15) | 1);
        let blocks = 1100 + r.below(1200);
        let mut w = World { r: Random(r.next() | 1), disk: vec![0; blocks * BLOCK], doubt: vec![], orders: vec![], at: 0, answers: vec![], cut: None, clock: 1_700_000_000_000, writes: 0, said: vec![], walks: false };
        let mut f = Files::new();
        for n in ["/notes", "/programs", "/pictures", "/settings"] { f.insert(n.into(), None); }
        for part in 0..6 {
            // More than one table of all files has to be written, so some rounds are long.
            w.orders = (0..if r.below(4) == 0 { 400 } else { 30 }).map(|_| order(&mut r, i % 4 == 3)).collect();
            w.cut = if part == 0 && r.below(3) > 0 { None } else { Some(1 + r.below(w.orders.len() * 4)) };
            let orders = w.orders.clone();
            let e = go(&p, &mut w, &mut memory, &mut frames);
            let answers = std::mem::take(&mut w.answers);
            assert!(answers.len() == orders.len() || w.cut == Some(w.writes), "round {i}: it stopped at {} ({}) after {} answers: {:?}", e.at, e.why.text(), answers.len(), orders.get(answers.len()));
            for (o, got) in orders.iter().zip(&answers) {
                let mut g = f.clone();
                let want = model(&mut g, o);
                let got = plain(o, got);
                *kinds.entry(match o { Order::Write(..) => "write", Order::Read(_) => "read", Order::Remove(..) => "remove", Order::Rename(..) => "rename", Order::Folder(_) => "folder", Order::List(_) => "list", Order::Facts(_) => "facts" }).or_default() += 1;
                if let (Order::Write(n, d), Answer::Nil) = (o, &got) {
                    // It may refuse a file for which there is no room. The folders for it can exist then.
                    let used: usize = f.values().flatten().map(|d| d.len().div_ceil(BLOCK)).sum();
                    if want != Answer::Nil { assert!(used + d.len().div_ceil(BLOCK) + 258 + 2 * (blocks / 16) + 100 > blocks, "round {i}: {n} refused, though there is room"); full += 1; for x in folders(n) { f.insert(x, None); } continue }
                }
                assert!(got == want, "round {i}: {} gave {} and not {}. Before: {:?}", short(o), short(&got), short(&want), f.iter().map(|(k, v)| (k, v.as_ref().map(|d| d.len()))).collect::<Vec<_>>());
                f = g; done += 1;
            }
            let interrupted = orders.get(answers.len()).filter(|_| w.cut == Some(w.writes));
            if w.cut == Some(w.writes) { cuts += 1; w.fail() } else if w.r.below(2) == 0 { w.fail() }
            let now = look(&p, &mut w, &mut memory, &mut frames);
            if now == f { before += 1; continue }
            let o = interrupted.unwrap_or_else(|| panic!("round {i}: files changed without an order: {:?}. The last ones: {:?}", differences(&f, &now), orders.iter().zip(&answers).rev().take(12).map(|(o, a)| (short(o), short(a))).collect::<Vec<_>>()));
            let mut g = f.clone();
            model(&mut g, o);
            if now != g {
                // Several files at once: each of them is in one of the two states.
                match o {
                    Order::Remove(..) | Order::Rename(..) => for n in f.keys().chain(g.keys()).chain(now.keys()) {
                        let (x, y, z) = (f.get(n), g.get(n), now.get(n));
                        assert!(z == x || z == y || matches!(z, Some(None)), "round {i}: {n} after {o:?} is neither old nor new");
                    },
                    Order::Write(n, _) | Order::Folder(n) => { let mut h = f.clone(); let mut ok = false; for x in folders(n) { h.insert(x, None); ok |= h == now } assert!(ok, "round {i}: after {o:?}: {:?}", differences(&g, &now)) }
                    _ => panic!("round {i}: {o:?} changed files"),
                }
                // Nothing is lost by a new name: every content is still somewhere.
                if let Order::Rename(a, b) = o { for (n, d) in &f { if d.is_some() && n != b && !n.starts_with(&format!("{b}/")) { assert!(now.values().any(|v| v == d), "round {i}: the content of {n} is lost after {a} became {b}. Before and now: {:?}. After it and now: {:?}", differences(&f, &now), differences(&g, &now)) } } }
            }
            f = now;
        }
        if i % 100 == 99 { eprintln!("{} rounds", i + 1) }
    }
    println!("{rounds} disks, {done} orders as the model says {kinds:?}, {full} refused because the disk was full. {cuts} power cuts, {before} times all was as before the interrupted order.");
}
fn differences(a: &Files, b: &Files) -> Vec<String> {
    a.keys().chain(b.keys()).filter(|k| a.get(*k) != b.get(*k)).map(|k| { let s = |x: Option<&Option<Vec<u8>>>| match x { None => "nothing".into(), Some(None) => "folder".into(), Some(Some(d)) => format!("{} bytes", d.len()) }; format!("{k}: {} / {}", s(a.get(k)), s(b.get(k))) }).collect()
}
fn short(x: &impl std::fmt::Debug) -> String { format!("{x:?}").chars().take(90).collect() }
