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
fn dash(b: &[u8]) -> String {
    if b.is_empty() { "-".into() } else { hex(b) }
}
/// The powers of the tests: add the number of the power, or copy bytes.
pub struct Small(pub Vec<u8>);
impl Host for Small {
    fn put(&mut self, b: &[u8]) -> bool {
        self.0.extend(b);
        self.0.len() < OUTPUT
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
        Err(e) => format!("stopped {} {}", e.why as u8, e.at),
    }
}

/// The translator is a Humboldt program itself.
pub struct Translator(Vec<u8>, Option<crate::native::Arena>);
impl Translator {
    /// It translates itself first, so that the many translations of a test run fast.
    pub fn new(f: Vec<u8>) -> Self {
        let mut t = Translator(f, None);
        let code = t.slow(&t.0, 0, 2).expect("the translator refuses itself");
        eh01::receive(&code, &mut vec![0; code.len()]).expect("the translator's own code");
        let mut m = crate::native::Arena::new();
        m.load(&code);
        t.1 = Some(m);
        t
    }
    pub fn code(&mut self, f: &[u8], powers: u8, inputs: u8) -> Result<Vec<u8>, i64> {
        use crate::native::End;
        let keep = f.get(5).map_or(0, |k| (*k > 0) as u8);
        let m = self.1.as_mut().unwrap();
        match m.run(&self.0, &[f, &[powers, inputs, keep]], &[], 1 << 22, 1500, 1 << 30, 1 << 22).0 {
            End::Returned(v, 1) => Err(v as i64),
            End::Returned(..) => Ok(m.output().to_vec()),
            _ => panic!("the translator stopped for {}", hex(f)),
        }
    }
    /// Machine code, or offset * 256 + reason.
    pub fn slow(&self, f: &[u8], powers: u8, inputs: u8) -> Result<Vec<u8>, i64> {
        let mut room = vec![0; 1 << 17];
        let (p, _) = Program::check(&self.0, 0, &mut room).expect("the translator is refused");
        let keep = f.get(5).map_or(0, |k| (*k > 0) as u8);
        let (mut memory, mut frames, mut h) = (vec![0; 1 << 26], vec![FRAME; 1500], Large(vec![]));
        match run(&p, &[f, &[powers, inputs, keep]], &mut [], &mut frames, &mut memory, 1 << 30, &mut h) {
            Ok(d) => d.answer.map_or(Ok(h.0), Err),
            Err(e) => panic!("the translator stopped: {e:?}"),
        }
    }
}
struct Large(Vec<u8>);
impl Host for Large {
    fn put(&mut self, b: &[u8]) -> bool {
        self.0.extend(b);
        true
    }
    fn power(&mut self, _: u8, _: [Arg; 4], _: &mut [u8]) -> Reply {
        Reply::Refused
    }
}
pub fn native(t: &mut Translator, m: &mut crate::native::Arena, f: &[u8], size: &mut usize) -> String {
    use crate::native::{End, HEAP};
    let code = match t.code(f, 5, 1) {
        Ok(c) => c,
        Err(e) => return format!("refused {} {}", e & 255, e >> 8),
    };
    *size += code.len();
    if let Err(at) = eh01::receive(&code, &mut vec![0; code.len()]) {
        std::fs::write("/tmp/different.eh", &code).unwrap();
        return format!("not received at {at} of {}", code.len());
    }
    std::fs::write("/tmp/last.eh", &code).ok();
    m.load(&code);
    let keep = vec![1; f[5] as usize];
    let (end, left) = m.run(f, &[INPUT], &keep, MEMORY, DEPTH, STEPS, OUTPUT - 1);
    match end {
        End::Returned(v, k) => finished((k == 1).then_some(v as i64), m.output(), left, m.read(HEAP, keep.len())),
        End::Stopped(e) => format!("stopped {} {}", e & 255, e >> 8),
        End::Faulted => "faulted".into(),
    }
}
