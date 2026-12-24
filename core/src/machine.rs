//! The machine. A register holds nothing, a signed 64-bit integer, bytes or a list.
//!
//! An object is its address and its length, held in the register itself. New
//! objects are placed one after another in memory the caller supplies. There is
//! no collector: what a function makes is released when it returns.

use crate::check::{get16, wide};
use crate::{width, Fault, Program, Stop, INPUTS, REGISTERS};

const NIL: u8 = 0;
const INT: u8 = 1;
const BYTES: u8 = 2;
const LIST: u8 = 3;

// Addresses. The program file starts at 0, input i at (i + 1) << 28, and memory at HEAP.
const HEAP: u32 = 1 << 31;
const SPACE: u32 = (1 << 28) - 1;

/// What a program hands to a power.
#[derive(Clone, Copy)]
pub enum Arg<'a> {
    Nil,
    Int(i64),
    Bytes(&'a [u8]),
}
/// What a power answers.
pub enum Reply {
    /// Stops the program.
    Refused,
    Nil,
    Int(i64),
    /// The power put this many bytes at the start of `room`. They become a new object.
    Bytes(usize),
}
pub trait Host {
    /// Take output bytes. `false` stops the program.
    fn put(&mut self, bytes: &[u8]) -> bool;
    /// Take a part of the message with which the program is about to stop itself. `None` says that one begins, and that the
    /// output so far does not count. `false` stops the program at once, for too much output. A host without this ignores
    /// messages, and `run` still says where the program stopped.
    fn message(&mut self, part: Option<&[u8]>) -> bool {
        let _ = part;
        true
    }
    /// Use a power. `room` is the free part of the program's memory.
    fn power(&mut self, n: u8, args: [Arg; 4], room: &mut [u8]) -> Reply;
}

/// A finished run.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Done {
    pub answer: Option<i64>,
    pub steps_left: u64,
}

/// For an object the low half of the word is its address and the high half its length.
#[derive(Clone, Copy, PartialEq, Eq)]
struct Value {
    kind: u8,
    word: u64,
}
const NOTHING: Value = Value { kind: NIL, word: 0 };
fn int(i: i64) -> Value {
    Value { kind: INT, word: i as u64 }
}
fn object(kind: u8, at: u32, n: u32) -> Value {
    Value { kind, word: (n as u64) << 32 | at as u64 }
}
impl Value {
    fn at(self) -> u32 {
        self.word as u32
    }
    fn len(self) -> u32 {
        (self.word >> 32) as u32
    }
    fn is_object(self) -> bool {
        self.kind >= BYTES
    }
}

/// One running function. The caller of `run` supplies as many as calls may nest.
#[derive(Clone, Copy)]
pub struct Frame {
    words: [u64; REGISTERS],
    kinds: [u8; REGISTERS],
    /// Where this function's own objects start.
    base: u32,
    /// Return address, and the function, times 16, with the caller's register for the result.
    back: u16,
    function: u16,
}
pub const FRAME: Frame = Frame { words: [0; REGISTERS], kinds: [NIL; REGISTERS], base: 0, back: 0, function: 0 };

/// Copy `s` into `m` at `to`. Unlike `copy_from_slice` it has no way to panic, and compiles to the same code.
fn copy(m: &mut [u8], to: usize, s: &[u8]) -> Result<(), Stop> {
    let d = m.get_mut(to..to + s.len()).ok_or(Stop::Range)?;
    d.iter_mut().zip(s).for_each(|(d, s)| *d = *s);
    Ok(())
}
/// The same inside one memory, also where the two parts overlap.
fn shift(m: &mut [u8], from: usize, to: usize, n: usize) -> Result<(), Stop> {
    let (low, high) = (from.min(to), from.max(to));
    if n == 0 || high - low >= n {
        // Apart. The second piece of length `high` starts at `high` and holds the later part.
        let mut parts = m.chunks_mut(high.max(1));
        let (Some(a), Some(b)) = (parts.next(), parts.next()) else { return if n == 0 { Ok(()) } else { Err(Stop::Range) } };
        let (a, b) = (a.get_mut(low..low + n).ok_or(Stop::Range)?, b.get_mut(..n).ok_or(Stop::Range)?);
        return if to < from { copy(a, 0, b) } else { copy(b, 0, a) };
    }
    for i in 0..n {
        let i = if to <= from { i } else { n - 1 - i };
        let b = *m.get(from + i).ok_or(Stop::Range)?;
        *m.get_mut(to + i).ok_or(Stop::Range)? = b;
    }
    Ok(())
}
/// The upper half of the product. Made of four small ones, because u128 brings a library of its own to a small chip.
fn high(a: u64, b: u64) -> u64 {
    const LOW: u64 = 0xffff_ffff;
    let one = (a >> 32) * (b & LOW) + ((a & LOW) * (b & LOW) >> 32);
    let two = (a & LOW) * (b >> 32) + (one & LOW);
    (a >> 32) * (b >> 32) + (one >> 32) + (two >> 32)
}
/// Memory an object of `n` bytes takes.
fn round(n: u64) -> u64 {
    (n + 7) & !7
}

struct Machine<'m> {
    /// The running function, and below it those that wait for it.
    now: Frame,
    frames: &'m mut [Frame],
    depth: usize,
    memory: &'m mut [u8],
    /// Memory in use.
    top: u32,
    inputs: &'m [&'m [u8]],
    file: &'m [u8],
    steps: u64,
}

/// Run a checked program. At most `frames.len()` functions can be active at once.
/// `keep` is state from the last run. It changes only if the program finishes.
///
/// A step is spent on each function and each block entered. An instruction that works
/// through n bytes spends one when its operands have the right kinds, and n / 16 before it
/// does the work. A power counts the bytes it is handed and those it answers with.
pub fn run(program: &Program, inputs: &[&[u8]], keep: &mut [u8], frames: &mut [Frame], memory: &mut [u8], steps: u64, host: &mut dyn Host) -> Result<Done, Fault> {
    let room = Fault { why: Stop::Room, at: 5 };
    let mut m = Machine { now: FRAME, frames, depth: 0, memory, top: round(program.keep() as u64) as u32, inputs, file: program.file, steps };
    if m.memory.len() >= HEAP as usize || m.top as usize > m.memory.len() || keep.len() != program.keep() {
        return Err(room);
    }
    let mut space = 0;
    for (d, (word, kind)) in inputs.iter().take(INPUTS).zip(m.now.words.iter_mut().zip(&mut m.now.kinds)) {
        if d.len() > SPACE as usize {
            return Err(room);
        }
        space += 1 << 28;
        (*word, *kind) = (object(BYTES, space, d.len() as u32).word, BYTES);
    }
    m.now.base = m.top;
    if !keep.is_empty() {
        copy(m.memory, 0, keep).map_err(|_| room)?;
        m.now.set(INPUTS as u8, object(BYTES, HEAP, keep.len() as u32));
    }
    let answer = m.go(program, host)?;
    // The kept state is the first thing in memory and is never released.
    copy(keep, 0, m.memory.get(..keep.len()).ok_or(room)?).map_err(|_| room)?;
    Ok(Done { answer, steps_left: m.steps })
}

impl Frame {
    // These two stay functions of their own. On a Cortex-M4 that saves 500 of 8400 bytes and costs a tenth of the speed.
    #[inline(never)]
    fn get(&self, r: u8) -> Value {
        let r = (r & 15) as usize;
        Value { kind: self.kinds[r], word: self.words[r] }
    }
    #[inline(never)]
    fn set(&mut self, r: u8, v: Value) {
        let r = (r & 15) as usize;
        self.words[r] = v.word;
        self.kinds[r] = v.kind;
    }
    fn int(&self, r: u8) -> Result<i64, Stop> {
        let v = self.get(r);
        if v.kind == INT { Ok(v.word as i64) } else { Err(Stop::Type) }
    }
    fn of(&self, kind: u8, r: u8) -> Result<Value, Stop> {
        let v = self.get(r);
        if v.kind == kind { Ok(v) } else { Err(Stop::Type) }
    }
}
/// The part of `n` elements from `i` on that is `w` long, if there is one.
fn within(n: u32, i: i64, w: u32) -> Result<usize, Stop> {
    match usize::try_from(i) {
        Ok(i) if i as u64 + w as u64 <= n as u64 => Ok(i),
        _ => Err(Stop::Range),
    }
}
fn byte(v: i64) -> Result<u8, Stop> {
    u8::try_from(v).map_err(|_| Stop::Range)
}
/// Where in memory an address lies, if the program may change it.
fn own(a: u32) -> Result<usize, Stop> {
    if a >= HEAP { Ok((a - HEAP) as usize) } else { Err(Stop::Fixed) }
}

impl Machine<'_> {
    fn spend(&mut self, n: u64) -> Result<(), Stop> {
        self.steps = self.steps.checked_sub(n).ok_or(Stop::Steps)?;
        Ok(())
    }
    /// The rest of the cost of working through `n` bytes.
    fn work(&mut self, n: u32) -> Result<(), Stop> {
        self.spend(n as u64 / 16)
    }
    fn make(&mut self, kind: u8, n: i64) -> Result<Value, Stop> {
        self.spend(1)?;
        let n = u64::try_from(n).map_err(|_| Stop::Range)?;
        // A list has eight bytes for each value, and after them one byte for each kind.
        let size = if kind == LIST { round(n.min(1 << 32) * 9).max(8) } else { round(n.min(1 << 32)) };
        if size > (self.memory.len() - self.top as usize) as u64 {
            return Err(Stop::Memory);
        }
        self.work(size as u32)?;
        self.memory.get_mut(self.top as usize..self.top as usize + size as usize).ok_or(Stop::Memory)?.fill(0);
        let v = object(kind, HEAP | self.top, n as u32);
        self.top += size as u32;
        Ok(v)
    }
    fn bytes(&self, v: Value) -> Result<&[u8], Stop> {
        let (space, at) = (v.at() >> 28, (v.at() & SPACE) as usize);
        let from: &[u8] = match space {
            0 => self.file,
            1..=4 => self.inputs.get(space as usize - 1).ok_or(Stop::Type)?,
            _ => return self.memory.get(own(v.at())?..own(v.at())? + v.len() as usize).ok_or(Stop::Range),
        };
        from.get(at..at + v.len() as usize).ok_or(Stop::Range)
    }
    fn item(&self, list: Value, i: usize) -> Result<Value, Stop> {
        let at = own(list.at())?;
        let w = self.memory.get(at + i * 8..at + i * 8 + 8).ok_or(Stop::Range)?;
        let word = w.iter().rev().fold(0, |w, b| w << 8 | *b as u64);
        Ok(Value { kind: *self.memory.get(at + list.len() as usize * 8 + i).ok_or(Stop::Range)?, word })
    }
    fn store(&mut self, x: u8, y: u8, z: u8) -> Result<(), Stop> {
        let (o, i, v) = (self.now.get(x), self.now.int(y), self.now.get(z));
        if o.kind == BYTES {
            let (i, v, at) = (i?, self.now.int(z)?, own(o.at())?);
            *self.memory.get_mut(at + within(o.len(), i, 1)?).ok_or(Stop::Range)? = byte(v)?;
            return Ok(());
        }
        let (i, at) = (self.now.of(LIST, x).and(i)?, own(o.at())?);
        let i = within(o.len(), i, 1)?;
        // A list now holds an object newer than itself. Functions that started after the list was
        // made must leave the object behind when they return. So each of them that would release it
        // releases only what is newer: everything from where the next function that started after
        // the object begins, or from here on. The places where functions begin stay in order.
        if v.is_object() && v.at() > o.at() {
            let mut from = self.top;
            for f in core::iter::once(&mut self.now).chain(self.frames.iter_mut().take(self.depth).rev()) {
                self.steps = self.steps.checked_sub(1).ok_or(Stop::Steps)?;
                if f.base <= o.at() - HEAP {
                    break;
                }
                if f.base <= v.at() - HEAP {
                    f.base = from;
                } else {
                    from = f.base;
                }
            }
        }
        copy(self.memory, at + i * 8, &v.word.to_le_bytes())?;
        *self.memory.get_mut(at + o.len() as usize * 8 + i).ok_or(Stop::Range)? = v.kind;
        Ok(())
    }
    /// Leave the current function. Keep only what can still be reached. `None` ends the program.
    fn leave(&mut self, mut v: Value) -> Result<Option<usize>, Stop> {
        let (base, back, into) = (self.now.base, self.now.back, self.now.function as u8 & 15);
        if v.is_object() {
            self.spend(1)?;
        }
        if v.is_object() && v.at() >= HEAP | base {
            if v.kind == BYTES {
                // Nothing else can reach these bytes now, so they move to where the function started.
                if v.at() != HEAP | base {
                    self.work(v.len())?;
                    shift(self.memory, (v.at() - HEAP) as usize, base as usize, v.len() as usize)?;
                    v = object(BYTES, HEAP | base, v.len());
                }
                self.top = base + round(v.len() as u64) as u32;
            }
        } else {
            self.top = base;
        }
        if self.depth == 0 {
            self.now.words[0] = v.word;
            return Ok(None);
        }
        self.depth -= 1;
        self.now = *self.frames.get(self.depth).ok_or(Stop::Depth)?;
        self.now.set(into, v);
        Ok(Some(back as usize))
    }
    /// Call a function with up to four values, four bits for the register of each. `x` gets the result.
    fn enter(&mut self, x: u8, function: usize, back: usize, values: &[u8]) -> Result<(), Stop> {
        self.spend(1)?;
        if self.depth + 1 >= self.frames.len() {
            return Err(Stop::Depth);
        }
        *self.frames.get_mut(self.depth).ok_or(Stop::Depth)? = self.now;
        let mut g = FRAME;
        for (i, v) in (0u8..).step_by(2).zip(values) {
            g.set(i, self.now.get(v >> 4));
            g.set(i + 1, self.now.get(v & 15));
        }
        (g.base, g.back, g.function) = (self.top, back as u16, (function as u16) << 4 | x as u16);
        self.depth += 1;
        self.now = g;
        Ok(())
    }
    /// Integers by value, bytes by content, lists by identity. Values of different kinds
    /// are never equal. Nil is usually a register nobody set, so it stops the program.
    fn same(&mut self, x: u8, y: u8) -> Result<bool, Stop> {
        let (a, b) = (self.now.get(x), self.now.get(y));
        if a.kind == NIL || b.kind == NIL {
            return Err(Stop::Type);
        }
        if a.kind == BYTES && b.kind == BYTES {
            self.spend(1)?;
            if a.len() != b.len() {
                return Ok(false);
            }
            let (s, t) = (self.bytes(a)?, self.bytes(b)?);
            let n = s.iter().zip(t).position(|(a, b)| a != b);
            self.work(n.map_or(a.len(), |n| n as u32))?;
            return Ok(n.is_none());
        }
        Ok(a == b)
    }
    /// Writes to the output, or to a message, which may begin here.
    fn output(&mut self, v: Value, message: bool, begins: bool, host: &mut dyn Host) -> Result<(), Stop> {
        if v.kind != INT && v.kind != BYTES {
            return Err(Stop::Type);
        }
        if begins && !host.message(None) {
            return Err(Stop::Output);
        }
        self.spend(1)?;
        let one = if v.kind == INT { [byte(v.word as i64)?] } else { [0] };
        self.work(if v.kind == INT { 0 } else { v.len() })?;
        let bytes = if v.kind == INT { &one } else { self.bytes(v)? };
        let taken = if message { host.message(Some(bytes)) } else { host.put(bytes) };
        if taken { Ok(()) } else { Err(Stop::Output) }
    }
    fn arithmetic(&self, op: u8, y: u8, z: u8) -> Result<i64, Stop> {
        let (a, b) = (self.now.int(y)?, self.now.int(z)?);
        let (u, v) = (a as u32, b as u32);
        match op & 31 ^ 16 {
            0 => a.checked_add(b),
            1 => a.checked_sub(b),
            2 => a.checked_mul(b),
            3 | 4 if b == 0 => return Err(Stop::Zero),
            3 => a.checked_div(b),
            4 => a.checked_rem(b),
            5 => Some(a & b),
            6 => Some(a | b),
            7 => Some(a ^ b),
            8 => Some(a.wrapping_shl(v)),
            9 => Some((a as u64).wrapping_shr(v) as i64),
            10 => Some(a.wrapping_shr(v)),
            // The last three work on the low 32 bits. The result is not negative.
            11 => Some(u.rotate_right(v & 31) as i64),
            12 => Some(u.wrapping_add(v) as i64),
            13 => Some(u.wrapping_mul(v) as i64),
            14 => Some((a < b) as i64),
            // 0xa9 to 0xac see all 64 bits without a sign, and always fit.
            25 => Some(a.wrapping_add(b)),
            26 => Some(a.wrapping_mul(b)),
            27 => Some(high(a as u64, b as u64) as i64),
            _ => Some(((a as u64) < b as u64) as i64),
        }
        .ok_or(Stop::Overflow)
    }

    fn go(&mut self, p: &Program, host: &mut dyn Host) -> Result<Option<i64>, Fault> {
        let (mut pc, mut blocks) = p.function(0);
        self.spend(1).map_err(|why| Fault { why, at: pc as u16 - 1 })?;
        loop {
            let at = pc;
            let fail = |why| Fault { why, at: at as u16 };
            // Every instruction of a checked file is followed by at least the final ff.
            let (op, a, b) = match self.file.get(pc..pc + 3) {
                Some(&[op, a, b]) => (op, a, b),
                _ => (self.file.get(pc).copied().unwrap_or(0xff), self.file.get(pc + 1).copied().unwrap_or(0), 0),
            };
            let r = op & 15;
            let (x, y) = (a >> 4, a & 15);
            let (mut jump, mut done) = (None, None);
            #[cfg(test)]
            assert!(self.sound());
            // The high half of the first byte chooses the group.
            match op >> 4 {
                0 if op == 3 => jump = Some(a),
                0 => {
                    self.spend(1).map_err(fail)?;
                    pc += 1;
                }
                1 => done = Some(self.now.get(r)),
                8 if op == 0x86 => done = Some(int(a as i8 as i64)),
                2 => {
                    self.now.set(r, int(a as i8 as i64));
                    pc += 2;
                }
                3 => {
                    self.now.set(r, int(get16(self.file, pc + 1) as i16 as i64));
                    pc += 3;
                }
                5 => {
                    let (s, n) = p.data(a).ok_or(fail(Stop::Data))?;
                    self.now.set(r, object(BYTES, s as u32, n as u32));
                    pc += 2;
                }
                6 | 11 | 15 if op != 0xf0 => {
                    // Four values or two, or four behind a function with a large number.
                    let (from, n) = (if op == 0xf1 { 3 } else { 2 }, width(op));
                    let (into, function) = if op == 0xf1 { wide(self.file, pc) } else { (r, a as usize) };
                    let (start, first) = p.function(function);
                    let values = self.file.get(pc + from..pc + n).ok_or(fail(Stop::Operand))?;
                    self.enter(into, function, pc + n, values).map_err(|why| Fault { why, at: start as u16 - 1 })?;
                    (pc, blocks) = (start, first);
                }
                7 => {
                    let w = get16(self.file, pc + 1) as u32 | (get16(self.file, pc + 3) as u32) << 16;
                    self.now.set(r, int(w as i32 as i64));
                    pc += 5;
                }
                8 => {
                    let v = self.now.get(y);
                    pc += 2;
                    let v = match op {
                        0x85 => {
                            self.output(v, false, false, host).map_err(fail)?;
                            continue;
                        }
                        0x87 | 0x88 => {
                            self.output(v, true, x == 1, host).map_err(fail)?;
                            if op == 0x88 {
                                return Err(fail(Stop::Message));
                            }
                            continue;
                        }
                        0x80 => v,
                        0x81 if v.is_object() => int(v.len() as i64),
                        0x81 => return Err(fail(Stop::Type)),
                        0x84 => int(v.kind as i64),
                        _ => self.now.int(y).and_then(|n| self.make(if op == 0x82 { BYTES } else { LIST }, n)).map_err(fail)?,
                    };
                    self.now.set(x, v);
                }
                9 if r == 15 => {
                    let e = self.same(y, b).map_err(fail)?;
                    self.now.set(x, int(e as i64));
                    pc += 3;
                }
                9 | 10 if op < 0xa0 || op > 0xa8 => {
                    let v = self.arithmetic(op, y, b).map_err(fail)?;
                    self.now.set(x, int(v));
                    pc += 3;
                }
                10 => {
                    self.object_work(op, x, y, b).map_err(fail)?;
                    pc += 3;
                }
                12 => {
                    pc += 3;
                    let take = match op {
                        0xc6 | 0xc7 => (self.now.int(x).map_err(fail)? < y as i64) == (op == 0xc6),
                        0xc4 | 0xc5 => (self.now.int(x).map_err(fail)? == 0) == (op == 0xc4),
                        0xc0 | 0xc1 => {
                            let (i, j) = (self.now.int(x).map_err(fail)?, self.now.int(y).map_err(fail)?);
                            i < j || i == j && op == 0xc1
                        }
                        _ => self.same(x, y).map_err(fail)? == (op == 0xc2),
                    };
                    if take {
                        jump = Some(b);
                    }
                }
                13 => {
                    let v = self.now.int(y).map_err(fail)?;
                    let k = b as i64;
                    let v = match op {
                        0xd0 => v.checked_add(b as i8 as i64),
                        0xd1 => Some(v & k),
                        0xd2 => Some(v.wrapping_shl(b as u32)),
                        0xd3 => Some((v as u64).wrapping_shr(b as u32) as i64),
                        _ => v.checked_mul(k),
                    };
                    self.now.set(x, int(v.ok_or(fail(Stop::Overflow))?));
                    pc += 3;
                }
                4 | 14 => {
                    pc += 3;
                    let v = self.now.get(r);
                    if v.kind == NIL {
                        return Err(fail(Stop::Type));
                    }
                    if (v == int(a as i64)) == (op > 0x4f) {
                        jump = Some(b);
                    }
                }
                15 if r == 0 => {
                    let values = [self.file.get(pc + 3).copied().unwrap_or(0), self.file.get(pc + 4).copied().unwrap_or(0)];
                    let v = self.host(b, &[values[0] >> 4, values[0] & 15, values[1] >> 4, values[1] & 15][..(y & 7).min(4) as usize], host).map_err(fail)?;
                    self.now.set(x, v);
                    pc += 5;
                }
                _ => return Err(fail(Stop::Opcode)),
            }
            if let Some(n) = jump {
                pc = p.block(blocks, n);
            }
            if let Some(v) = done {
                match self.leave(v).map_err(fail)? {
                    Some(back) => {
                        pc = back;
                        blocks = p.function(self.now.function as usize >> 4).1;
                    }
                    None => {
                        if v.is_object() {
                            // The object may have moved.
                            self.output(Value { kind: v.kind, word: self.now.words[0] }, false, false, host).map_err(fail)?;
                        }
                        return Ok((v.kind == INT).then_some(v.word as i64));
                    }
                }
            }
        }
    }

    fn object_work(&mut self, op: u8, x: u8, y: u8, b: u8) -> Result<(), Stop> {
        let (z, w) = (b >> 4, (b & 7) as u32);
        let f = &self.now;
        let v = match op {
            0xa0 | 0xa8 => {
                let (o, i) = (f.get(y), if op == 0xa8 { b as i64 } else { f.int(b)? });
                if !o.is_object() {
                    return Err(Stop::Type);
                }
                let i = within(o.len(), i, 1)?;
                if o.kind == LIST { self.item(o, i)? } else { int(*self.bytes(o)?.get(i).ok_or(Stop::Range)? as i64) }
            }
            0xa1 => return self.store(x, y, b),
            0xa2 | 0xa3 => {
                let (o, want, from) = (f.of(BYTES, y)?, f.int(b)?, if op == 0xa3 { f.int(x)? } else { 0 });
                self.spend(1)?;
                let from = within(o.len(), from, 0)?;
                let want = byte(want)?;
                let s = self.bytes(o)?.get(from..).ok_or(Stop::Range)?;
                let (n, read) = if op == 0xa2 {
                    (s.iter().filter(|c| **c == want).count(), s.len())
                } else {
                    let i = s.iter().position(|c| *c == want).unwrap_or(s.len());
                    (from + i, i)
                };
                self.work(read as u32)?;
                int(n as i64)
            }
            0xa4 => {
                let (o, from, to) = (f.of(BYTES, y)?, f.int(z)?, f.int(b & 15)?);
                let to = within(o.len(), to, 0)?;
                let from = within(to as u32, from, 0)?;
                object(BYTES, o.at() + from as u32, (to - from) as u32)
            }
            0xa5 => {
                let (d, i, s) = (f.of(BYTES, x)?, f.int(y)?, f.of(BYTES, b)?);
                self.spend(1)?;
                let to = own(d.at())? + within(d.len(), i, s.len())?;
                self.work(s.len())?;
                let (space, at) = (s.at() >> 28, (s.at() & SPACE) as usize);
                let source: &[u8] = match space {
                    0 => self.file,
                    1..=4 => self.inputs.get(space as usize - 1).ok_or(Stop::Type)?,
                    _ => return shift(self.memory, own(s.at())?, to, s.len() as usize),
                };
                return copy(self.memory, to, source.get(at..at + s.len() as usize).ok_or(Stop::Range)?);
            }
            0xa6 => {
                // The lowest byte first, or with the top bit of the number the highest.
                let (o, i) = (f.of(BYTES, y)?, f.int(z)?);
                let w = if w == 0 { 8 } else { w };
                let i = within(o.len(), i, w)?;
                let s = self.bytes(o)?.get(i..i + w as usize).ok_or(Stop::Range)?;
                let add = |v: u64, b: &u8| v << 8 | *b as u64;
                int(if b & 15 > 8 { s.iter().fold(0, add) } else { s.iter().rev().fold(0, add) } as i64)
            }
            _ => {
                let (o, i, mut v) = (f.of(BYTES, x)?, f.int(y)?, f.int(z)? as u64);
                let w = if w == 0 { 8 } else { w };
                let i = own(o.at())? + within(o.len(), i, w)?;
                let d = self.memory.get_mut(i..i + w as usize).ok_or(Stop::Range)?;
                let set = |b: &mut u8| {
                    *b = v as u8;
                    v >>= 8;
                };
                if b & 15 > 8 { d.iter_mut().rev().for_each(set) } else { d.iter_mut().for_each(set) }
                return Ok(());
            }
        };
        self.now.set(x, v);
        Ok(())
    }

    fn host(&mut self, n: u8, values: &[u8], host: &mut dyn Host) -> Result<Value, Stop> {
        let mut size = 16;
        for r in values {
            let v = self.now.get(*r);
            match v.kind {
                LIST => return Err(Stop::Type),
                BYTES => size += v.len() as u64,
                _ => {}
            }
        }
        self.spend(size / 16)?;
        let top = self.top as usize;
        if top > self.memory.len() {
            return Err(Stop::Memory);
        }
        let (used, room) = self.memory.split_at_mut(top);
        let (file, inputs) = (self.file, self.inputs);
        let mut args = [Arg::Nil; 4];
        for (a, r) in args.iter_mut().zip(values) {
            let v = self.now.get(*r);
            let (space, at) = (v.at() >> 28, (v.at() & SPACE) as usize);
            *a = match v.kind {
                NIL => Arg::Nil,
                INT => Arg::Int(v.word as i64),
                BYTES => {
                    let (from, at): (&[u8], usize) = match space {
                        0 => (file, at),
                        1..=4 => (inputs.get(space as usize - 1).ok_or(Stop::Type)?, at),
                        _ => (used, own(v.at())?),
                    };
                    Arg::Bytes(from.get(at..at + v.len() as usize).ok_or(Stop::Range)?)
                }
                _ => return Err(Stop::Type),
            };
        }
        let free = room.len();
        Ok(match host.power(n, args, room) {
            Reply::Refused => return Err(Stop::Host),
            Reply::Nil => NOTHING,
            Reply::Int(i) => int(i),
            Reply::Bytes(n) => {
                if n > free || round(n as u64) > free as u64 {
                    return Err(Stop::Memory);
                }
                let v = object(BYTES, HEAP | self.top, n as u32);
                self.top += round(n as u64) as u32;
                self.work(n as u32)?;
                v
            }
        })
    }

    /// Every object a register or list can name lies inside what is in use. Used by the tests.
    #[cfg(test)]
    fn sound(&self) -> bool {
        let ok = |v: Value| {
            let n = if v.kind == LIST { v.len() as u64 * 9 } else { v.len() as u64 };
            !v.is_object() || (v.at() < HEAP && v.kind == BYTES) || (v.at() - HEAP) as u64 + n <= self.top as u64
        };
        let mut lists: Vec<Value> = vec![];
        for f in self.frames[..self.depth].iter().chain([&self.now]) {
            for r in 0..16 {
                let v = f.get(r);
                if !ok(v) || f.base > self.top {
                    return false;
                }
                if v.kind == LIST && !lists.contains(&v) {
                    lists.push(v);
                }
            }
        }
        let mut i = 0;
        while let Some(&l) = lists.get(i) {
            for k in 0..(l.len() as usize).min(64) {
                let v = self.item(l, k).ok().filter(|v| v.kind <= LIST && ok(*v));
                match v {
                    None => return false,
                    Some(v) if v.kind == LIST && !lists.contains(&v) && lists.len() < 64 => lists.push(v),
                    _ => {}
                }
            }
            i += 1;
        }
        true
    }
}

#[cfg(test)]
mod tests;
