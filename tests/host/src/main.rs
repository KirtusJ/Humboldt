//! hh run PROGRAM.hb [INPUT...]   run with the portable machine
//! hh random [COUNT] [SEED]       random programs and what the portable machine does with them
//!
//! The other commands compare the portable machine with machine code. See compare.rs. They need x86-64 Linux.
use humboldt::*;
use std::{env, fs, io::Write, process::exit};
#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
mod compare;
#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
mod more;
#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
mod native;
#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
mod translator;
mod trial;
mod random {
    include!("../../random.rs");
}

struct Desk(Vec<u8>);
impl Host for Desk {
    fn put(&mut self, b: &[u8]) -> bool {
        self.0.extend(b);
        self.0.len() <= 1 << 30
    }
    fn message(&mut self, part: Option<&[u8]>) -> bool {
        match part {
            None => { self.0.clear(); true }
            Some(b) => self.put(b),
        }
    }
    fn power(&mut self, _: u8, _: [Arg; 4], _: &mut [u8]) -> Reply {
        Reply::Refused
    }
}
fn load(p: &str) -> Vec<u8> {
    fs::read(p).unwrap_or_else(|e| { eprintln!("{p}: {e}"); exit(2) })
}
fn main() {
    let a: Vec<String> = env::args().skip(1).collect();
    let mem = 1usize << 28;
    match a.first().map(|s| s.as_str()) {
        Some("run") => {
            let (file, inputs) = (load(&a[1]), a[2..].iter().map(|p| load(p)).collect::<Vec<_>>());
            let mut room = vec![0; 1 << 22];
            let (p, _) = Program::check(&file, 0xff, &mut room).unwrap_or_else(|f| { eprintln!("refused at {}: {}", f.at, f.why.text()); exit(1) });
            let (mut keep, mut memory, mut frames, mut h) = (vec![0; p.keep()], vec![0; mem], vec![FRAME; 1000], Desk(vec![]));
            let i: Vec<&[u8]> = inputs.iter().map(|v| &v[..]).collect();
            let r = run(&p, &i, &mut keep, &mut frames, &mut memory, 1 << 40, &mut h);
            if matches!(r, Err(Fault { why: Stop::Message, .. })) { std::io::stderr().write_all(&h.0).unwrap(); eprintln!(); h.0.clear() }
            std::io::stdout().write_all(&h.0).unwrap();
            match r {
                Ok(d) => { if let Some(v) = d.answer { println!("{v}") } eprintln!("{} steps", (1u64 << 40) - d.steps_left) }
                Err(f) => { eprintln!("stopped at {}: {}", f.at, f.why.text()); exit(1) }
            }
        }
        Some("random") => {
            // For the second implementation: random programs and what the portable machine does with them.
            let n: u64 = a.get(1).map_or(20000, |s| s.parse().unwrap());
            let mut r = random::Random(0x9e3779b97f4a7c15 ^ a.get(2).map_or(1, |s| s.parse::<u64>().unwrap()) << 32);
            let mut o = std::io::BufWriter::new(std::io::stdout());
            for i in 0..n {
                let f = trial::sample(&mut r, i);
                let x = trial::portable(&f);
                writeln!(o, "{} {x}", trial::hex(&f)).unwrap();
            }
        }
        _ => machine_code(&a),
    }
}
/// The other commands run machine code, which needs x86-64 Linux.
#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
use compare::machine_code;
#[cfg(not(all(target_os = "linux", target_arch = "x86_64")))]
fn machine_code(_: &[String]) {
    eprintln!("This system has two commands: hh run PROGRAM.hb [INPUT...] and hh random [COUNT] [SEED]");
    exit(2)
}
