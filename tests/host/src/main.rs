//! hh run PROGRAM.hb [INPUT...]          run with the portable machine
//! hh code PROGRAM.hb CODE.eh [INPUT...] receive machine code for the program and run it
use humboldt::*;
use std::{env, fs, io::Write, process::exit};
mod native;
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
            let mut room = vec![0; 1 << 18];
            let (p, _) = Program::check(&file, 0xff, &mut room).unwrap_or_else(|f| { eprintln!("refused at {}: {}", f.at, f.why.text()); exit(1) });
            let (mut keep, mut memory, mut frames, mut h) = (vec![0; p.keep()], vec![0; mem], vec![FRAME; 1000], Desk(vec![]));
            let i: Vec<&[u8]> = inputs.iter().map(|v| &v[..]).collect();
            let r = run(&p, &i, &mut keep, &mut frames, &mut memory, 1 << 40, &mut h);
            std::io::stdout().write_all(&h.0).unwrap();
            match r {
                Ok(d) => { if let Some(v) = d.answer { println!("{v}") } eprintln!("{} steps", (1u64 << 40) - d.steps_left) }
                Err(f) => { eprintln!("stopped at {}: {}", f.at, f.why.text()); exit(1) }
            }
        }
        Some("code") => {
            let (file, code, inputs) = (load(&a[1]), load(&a[2]), a[3..].iter().map(|p| load(p)).collect::<Vec<_>>());
            if let Err(at) = eh01::receive(&code, &mut vec![0; code.len()]) { eprintln!("not received: offset {at} of {}", code.len()); exit(1) }
            let mut m = native::Arena::new();
            m.load(&code);
            let i: Vec<&[u8]> = inputs.iter().map(|v| &v[..]).collect();
            let t = std::time::Instant::now();
            let (end, left) = m.run(&file, &i, &vec![0; file[5] as usize], mem, 1000, 1 << 40, 1 << 28);
            let t = t.elapsed();
            std::io::stdout().write_all(m.output()).unwrap();
            match end {
                native::End::Returned(v, 1) => println!("{}", v as i64),
                native::End::Returned(..) => {}
                native::End::Stopped(e) => { eprintln!("stopped at {}: reason {}", e >> 8, e & 255); exit(1) }
                native::End::Faulted => { eprintln!("fault"); exit(1) }
            }
            eprintln!("{} steps, {:.3} ms", (1u64 << 40) - left, t.as_secs_f64() * 1e3);
        }
        Some("fuzz") => {
            // hh fuzz TRANSLATOR.hb [COUNT] [SEED]: the portable machine against translated machine code.
            let mut t = trial::Translator::new(load(&a[1]));
            let n: u64 = a.get(2).map_or(20000, |s| s.parse().unwrap());
            let mut r = random::Random(0x9e3779b97f4a7c15 ^ a.get(3).map_or(1, |s| s.parse::<u64>().unwrap()) << 32);
            let mut m = native::Arena::new();
            let mut tally = std::collections::BTreeMap::<String, u64>::new();
            let (mut code, mut file) = (0, 0);
            for i in 0..n {
                let f = if i % 3 == 2 { random::bulk(&mut r) } else { random::program(&mut r) };
                let want = trial::portable(&f);
                let got = trial::native(&mut t, &mut m, &f, &mut code);
                file += f.len();
                if want != got {
                    fs::write("/tmp/different.hb", &f).unwrap();
                    println!("DIFFERENT after {i}\n{}\nportable {want}\nmachine  {got}", trial::hex(&f));
                    exit(1);
                }
                *tally.entry(want.split(' ').take(if want.starts_with('f') { 1 } else { 2 }).collect::<Vec<_>>().join(" ")).or_default() += 1;
            }
            println!("{n} programs, no difference. {:.1} bytes of code for each byte\n{tally:?}", code as f64 / file as f64);
        }
        Some("receivers") => {
            // hh receivers TRANSLATOR.hb EH01.hb [COUNT] [SEED]: both receivers on altered machine code.
            // What they accept is run, whatever it does.
            let mut t = trial::Translator::new(load(&a[1]));
            let e = load(&a[2]);
            let code = t.code(&e, 0, 1).expect("the receiver is refused");
            eh01::receive(&code, &mut vec![0; code.len()]).expect("the receiver's own code");
            let n: u64 = a.get(3).map_or(20000, |s| s.parse().unwrap());
            let mut r = random::Random(0x2545f4914f6cdd1d ^ a.get(4).map_or(1, |s| s.parse::<u64>().unwrap()) << 32);
            let (mut judge, mut cell) = (native::Arena::new(), native::Arena::new());
            judge.load(&code);
            let (mut same, mut accepted, mut ends) = (0u64, 0u64, [0u64; 3]);
            while same < n {
                let f = random::program(&mut r);
                let Ok(image) = t.code(&f, 5, 1) else { continue };
                for _ in 0..40 {
                    let mut c = image.clone();
                    // Most changes go to the program's own part, behind the fixed routines.
                    for _ in 0..r.of(4) {
                        if c.len() < 20 { break }
                        let i = if r.of(4) == 0 || c.len() < 1900 { r.of(c.len() as u64 - 9) } else { 1792 + r.of(c.len() as u64 - 1792) } as usize;
                        match r.of(6) {
                            0 => c[i] = r.of(256) as u8,
                            1 | 2 => c[i] ^= 1 << r.of(8),
                            3 => { let j = r.of(c.len() as u64 - 12) as usize; let k = 1 + r.of(8) as usize; if i + k < c.len() { let s = c[j..j + k].to_vec(); c[i..i + k].copy_from_slice(&s) } }
                            4 => { let k = 1 + r.of(12) as usize; if i + k < c.len() { c.drain(i..i + k); } }
                            _ => c.truncate(i.max(1)),
                        }
                    }
                    let want = eh01::receive(&c, &mut vec![0; c.len()]).map_or_else(|e| -1 - e as i64, |_| 1);
                    let (end, _) = judge.run(&e, &[&c], &[], 1 << 20, 50, 1 << 30, 100);
                    let got = match end { native::End::Returned(v, 1) => v as i64, native::End::Stopped(x) => -1_000_000_000 - x as i64, _ => i64::MIN };
                    if want != got {
                        fs::write("/tmp/different.eh", &c).unwrap();
                        println!("DIFFERENT after {same}: Rust {want}, Humboldt {got}, {} bytes {:02x?}", c.len(), &c[(-1 - want.min(-1)) as usize..].iter().take(24).collect::<Vec<_>>());
                        exit(1);
                    }
                    same += 1;
                    if want == 1 {
                        accepted += 1;
                        cell.load(&c);
                        let (end, _) = cell.run(&f, &[trial::INPUT], &vec![1; f[5] as usize], trial::MEMORY, trial::DEPTH, 20_000, trial::OUTPUT - 1);
                        ends[match end { native::End::Returned(..) => 0, native::End::Stopped(_) => 1, _ => 2 }] += 1;
                        assert!(cell.code_is(&c), "code changed itself");
                    }
                }
            }
            println!("{same} images, no difference. {accepted} accepted and run: {} returned, {} stopped, {} hit protected memory or a fault", ends[0], ends[1], ends[2]);
        }
        Some("forms") => {
            // hh forms TRANSLATOR.hb FORMS.hb: every combination of prefix, REX, operation, register byte and
            // many index bytes. The accepted ones go to a file for tests/decode.py. FORMS.hb is the receiver's text with a main that gives a length for each 16 bytes.
            let mut t = trial::Translator::new(load(&a[1]));
            let e = load(&a[2]);
            let code = t.code(&e, 0, 1).expect("refused");
            eh01::receive(&code, &mut vec![0; code.len()]).expect("not received");
            let mut m = native::Arena::new();
            m.load(&code);
            let (mut n, mut yes, mut kept) = (0u64, 0u64, vec![]);
            let sibs = [0x0f, 0x1f, 0x27, 0x24, 0x00, 0x4c, 0xa7, 0x07, 0x3f, 0x0c, 0xf9, 0x67];
            for prefix in [&[][..], &[0x66], &[0xf3], &[0x49]] {
                for rex in 0x3f..=0x50u8 {
                    let mut many = vec![];
                    for op in 0..512u32 {
                        for modrm in 0..=255u8 {
                            for s in if modrm > 191 { &sibs[..2] } else { &sibs[..] } {
                                let mut c = prefix.to_vec();
                                c.push(rex);
                                if op > 255 { c.push(0x0f) }
                                c.extend([op as u8, modrm, *s, 5, 0, 0, if op & 1 == *s as u32 >> 2 & 1 { 0x80 } else { 0 }, 1]);
                                c.resize(16, 0);
                                many.extend(c);
                            }
                        }
                    }
                    let count = many.len();
                    many.resize(count + 32, 0);
                    let (end, _) = m.run(&e, &[&many], &[], 1 << 24, 50, 1 << 40, 1 << 24);
                    many.truncate(count);
                    assert!(matches!(end, native::End::Returned(_, 1)), "the receiver stopped");
                    for (c, l) in many.chunks(16).zip(m.output()) {
                        n += 1;
                        let want = eh01::length(c).unwrap_or(0);
                        yes += (want > 0) as u64;
                        if want > 0 { kept.extend(&c[..15]); kept.push(want as u8) }
                        if want != (*l & 127) as usize { println!("DIFFERENT: {c:02x?} Rust {want}, Humboldt {l}"); exit(1) }
                    }
                }
            }
            if let Some(p) = a.get(3) { fs::write(p, &kept).unwrap() }
            println!("{n} forms, no difference. {yes} are instructions of the profile");
        }
        Some("texts") => {
            // hh texts TRANSLATOR.hb COMPILER.hb COUNT SEED TEXT...: the compiler on damaged texts. It must
            // name a line, or give a program that the portable checker accepts. It must never stop.
            let mut t = trial::Translator::new(load(&a[1]));
            let make = load(&a[2]);
            let code = t.code(&make, 0, 1).expect("refused");
            eh01::receive(&code, &mut vec![0; code.len()]).expect("not received");
            let mut m = native::Arena::new();
            m.load(&code);
            let n: u64 = a[3].parse().unwrap();
            let mut r = random::Random(0x6a09e667f3bcc909 ^ a[4].parse::<u64>().unwrap() << 32);
            let texts: Vec<Vec<u8>> = a[5..].iter().map(|p| load(p)).collect();
            let tokens: Vec<&[u8]> = b"if else while loop for in break continue return fn code { } ( ) [ ] = == != < <= .. + - * / % & | ^ << >> , : ; not and or nil put len bytes list find count host read keep data const 0 1 -1 255 256 0x7fffffffffffffff \"a\" 'b' x n i main decimal += -= # \n r1 ldi ret bl 3".split(|b| *b == b' ').collect();
            let mut room = vec![0; 1 << 18];
            let (mut good, mut bad) = (0u64, 0u64);
            for i in 0..n {
                let mut c = texts[r.of(texts.len() as u64) as usize].clone();
                if c.len() > 3000 { let k = r.of(c.len() as u64 - 2000) as usize; c = c[k..k + 2000].to_vec() }
                for _ in 0..1 + r.of(4) {
                    if c.is_empty() { break }
                    let at = r.of(c.len() as u64) as usize;
                    match r.of(6) {
                        0 => c[at] = r.of(256) as u8,
                        1 => { let k = (1 + r.of(12) as usize).min(c.len() - at); c.drain(at..at + k); }
                        2 | 3 => { let w = tokens[r.of(tokens.len() as u64) as usize]; let w = [b" ", w, b" "].concat(); c.splice(at..at, w); }
                        4 => { let from = r.of(c.len() as u64) as usize; let k = (r.of(60) as usize).min(c.len() - from); let w = c[from..from + k].to_vec(); c.splice(at..at, w); }
                        _ => c.truncate(at),
                    }
                }
                let (end, _) = m.run(&make, &[&c], &[], 1 << 26, 1000, 1 << 32, 1 << 24);
                let fail = |why: String| -> ! { fs::write("/tmp/different.txt", &c).unwrap(); println!("after {i}: {why}, see /tmp/different.txt"); exit(1) };
                match end {
                    native::End::Returned(v, 1) if (v as i64) < 0 => { if m.output().is_empty() { fail("no message".into()) } bad += 1 }
                    native::End::Returned(v, 1) => match Program::check(&m.output()[..v as usize], 0xff, &mut room) { Ok(_) => good += 1, Err(e) => fail(format!("its program is refused: {e:?}")) },
                    native::End::Stopped(e) => fail(format!("the compiler stopped at {}: reason {}", e >> 8, e & 255)),
                    _ => fail("the compiler faulted".into()),
                }
            }
            println!("{n} damaged texts: {good} became programs the checker accepts, {bad} were refused with a line");
        }
        Some("random") => {
            // For the second implementation: random programs and what the portable machine does with them.
            let n: u64 = a.get(1).map_or(20000, |s| s.parse().unwrap());
            let mut r = random::Random(0x9e3779b97f4a7c15 ^ a.get(2).map_or(1, |s| s.parse::<u64>().unwrap()) << 32);
            let mut o = std::io::BufWriter::new(std::io::stdout());
            for i in 0..n {
                let f = if i % 3 == 2 { random::bulk(&mut r) } else { random::program(&mut r) };
                let x = trial::portable(&f);
                writeln!(o, "{} {x}", trial::hex(&f)).unwrap();
            }
        }
        _ => { eprintln!("usage: see the first lines of host/src/main.rs"); exit(2) }
    }
}
