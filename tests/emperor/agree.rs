//! Emperor's type check and Splendida's agreement check, against one Humboldt program that does both.
//! Every case is a machine-code image, a policy and a state map. All three must give the same verdict.
use humboldt::*;
use std::{collections::BTreeMap, env, fs, path::Path, process::exit, time::*};

struct Nothing;
impl Host for Nothing {
    fn put(&mut self, _: &[u8]) -> bool {
        true
    }
    fn power(&mut self, _: u8, _: [Arg; 4], _: &mut [u8]) -> Reply {
        Reply::Refused
    }
}
type Case = [Vec<u8>; 3];

/// 1 for System V code that agrees with its policy, 2 for Windows code that agrees, 0 for a refusal.
fn theirs([image, policy, map]: &Case) -> i64 {
    use {emperor_fold::Abi as E, splendida::fold::Abi as S};
    for (n, s, e) in [(1, S::SystemV, E::SystemV), (2, S::Windows, E::Windows)] {
        if splendida::fold::check_profile(splendida::fold::Profile::Er01, s, image, policy, map).is_ok() {
            assert!(emperor_fold::register::check(e, image).is_ok(), "Splendida accepts what Emperor refuses");
            return n;
        }
    }
    0
}

fn main() {
    let a: Vec<String> = env::args().collect();
    let [_, program, emperor, huddle, seconds] = &a[..] else { panic!("run this through run.sh") };
    let end = Duration::from_secs(seconds.parse().unwrap());
    let file = fs::read(program).unwrap();
    let mut room = vec![0; 4096];
    let (p, _) = Program::check(&file, 0, &mut room).unwrap();
    let mut memory = vec![0; 65536];

    let mut sets: Vec<(String, Case)> = vec![];
    let mut add = |name: String, d: &Path, f: [&str; 3]| {
        if f.iter().all(|f| d.join(f).exists()) {
            sets.push((name, f.map(|f| fs::read(d.join(f)).unwrap())))
        }
    };
    for d in fs::read_dir(huddle).unwrap() {
        let d = d.unwrap();
        add(format!("huddle {}", d.file_name().to_string_lossy()), &d.path(), ["image.er01", "policy.ft01", "map.sf01"]);
    }
    for d in fs::read_dir(emperor).unwrap() {
        let d = d.unwrap();
        for s in ["sysv", "windows"] {
            add(format!("emperor {} {s}", d.file_name().to_string_lossy()), &d.path(), [&format!("{s}.bin"), "policy.ft01", &format!("{s}.sf01")]);
        }
    }
    sets.sort();

    let (mut cases, mut accepted, mut kinds) = (0u64, 0u64, BTreeMap::<&str, u64>::new());
    let mut compare = |name: &str, c: &Case, what: &'static str| {
        let want = theirs(c);
        let got = run(&p, &[&c[0], &c[1], &c[2]], &mut [], &mut [FRAME; 12], &mut memory, 200_000_000, &mut Nothing);
        if got.map(|d| d.answer) != Ok(Some(want)) {
            println!("DIFFERENT for {name}, {what}: Emperor and Splendida say {want}, Humboldt {got:?}\n{c:02x?}");
            exit(1);
        }
        cases += 1;
        accepted += (want > 0) as u64;
        *kinds.entry(what).or_default() += 1;
        want
    };
    for (n, c) in &sets {
        assert!(compare(n, c, "unchanged") > 0, "{n} is refused as it is");
    }
    let mut z = 88172645463325252u64;
    let mut random = |m: usize| {
        z ^= z << 13;
        z ^= z >> 7;
        z ^= z << 17;
        (z >> 9) as usize % m
    };
    let start = Instant::now();
    while start.elapsed() < end {
        let (n, c) = &sets[random(sets.len())];
        let mut c = c.clone();
        match random(4) {
            // One byte of the image, the policy or the map, or a file cut short.
            0 => {
                let f = random(3);
                let i = random(c[f].len());
                c[f][i] = random(256) as u8;
                compare(n, &c, "one byte");
            }
            1 if random(8) == 0 => {
                let f = random(3);
                let i = random(c[f].len());
                c[f].truncate(i);
                compare(n, &c, "cut short");
            }
            // Several changes inside the loop body: single bits, and pieces of other programs.
            _ => {
                let from = if c[0][..3] == [0x49, 0x89, 0xf9] { 23 } else { 21 };
                for _ in 0..1 + random(4) {
                    let to = from + random(c[0].len() - from - 19);
                    if random(2) == 0 {
                        c[0][to] ^= 1 << random(8);
                        continue;
                    }
                    let other = &sets[random(sets.len())].1[0];
                    let at = 21 + random(other.len() - 45);
                    for k in 0..3 + random(6) {
                        if to + k < c[0].len() - 19 && at + k < other.len() {
                            c[0][to + k] = other[at + k];
                        }
                    }
                }
                compare(n, &c, "several changes");
            }
        }
    }
    println!("{} programs, {cases} cases, {accepted} accepted by all three, no difference\n{kinds:?}", sets.len());
}
