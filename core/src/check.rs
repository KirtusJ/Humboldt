//! One pass to measure, one to find the functions, one to resolve every reference.
//!
//! What it establishes: every instruction is known and complete, every jump
//! names a block of its own function, every call, data item and power exists,
//! no path leaves a function except through `ret`, and nothing is unreachable
//! by position. The machine still checks each access, so a mistake here can
//! give a wrong answer but not an access outside the program's memory.

use crate::{Fault, Stop, HEADER};

/// Length of an instruction from its first byte. 0 means there is no such instruction.
pub fn width(op: u8) -> usize {
    match op {
        0x01 | 0xff | 0x10..=0x1f | 0x60..=0x6f => 1,
        0x02 | 0x03 | 0x20..=0x5f | 0x80..=0x84 | 0xb0..=0xbf => 2,
        0x90..=0xa7 | 0xc0..=0xc3 | 0xd0..=0xd4 | 0xe0..=0xf0 => 3,
        0x70..=0x7f => 5,
        _ => 0,
    }
}

/// A program that passed the check, and the map of its functions and blocks.
#[derive(Clone, Copy)]
pub struct Program<'a> {
    pub(crate) file: &'a [u8],
    code: u16,
    functions: u16,
    map: &'a [u8],
}

fn put16(m: &mut [u8], i: usize, v: u16) {
    if let Some(s) = m.get_mut(i..i + 2) {
        [s[0], s[1]] = v.to_le_bytes();
    }
}
pub(crate) fn get16(m: &[u8], i: usize) -> u16 {
    match m.get(i..i + 2) {
        Some(&[a, b]) => u16::from_le_bytes([a, b]),
        _ => 0,
    }
}
const NONE: u16 = 0xffff;

impl<'a> Program<'a> {
    /// Check `file`. `granted` has a bit for each power the host allows.
    /// The map is written to the start of `room`. The rest of it comes back.
    pub fn check(file: &'a [u8], granted: u8, room: &'a mut [u8]) -> Result<(Self, &'a mut [u8]), Fault> {
        let no = |why, at: usize| Err(Fault { why, at: at as u16 });
        if file.len() >= NONE as usize {
            return no(Stop::Length, 0);
        }
        let [b'H', b'B', b'0', b'2', powers, _keep, items, ..] = *file else {
            return no(Stop::Header, 0);
        };
        if powers & !granted != 0 {
            return no(Stop::Power, 4);
        }
        let mut code = HEADER;
        for _ in 0..items {
            if code + 2 > file.len() {
                return no(Stop::Length, code);
            }
            let next = code + 2 + get16(file, code) as usize;
            if next > file.len() {
                return no(Stop::Length, code);
            }
            code = next;
        }

        // Measure. Every byte after this loop is known to belong to a whole instruction.
        let (mut functions, mut slots, mut most, mut at) = (0usize, 0usize, 0usize, code);
        let mut closed = true; // the last instruction was ret or jmp
        loop {
            let Some(&op) = file.get(at) else { return no(Stop::End, at) };
            let n = width(op);
            if n == 0 {
                return no(Stop::Opcode, at);
            }
            let Some(bytes) = file.get(at..at + n) else { return no(Stop::Operand, at) };
            match op {
                0x01 | 0xff if !closed || (op == 0xff && functions == 0) => return no(Stop::End, at),
                0x01 => {
                    functions += 1;
                    slots += most;
                    most = 0;
                }
                0xff => {
                    if at + 1 != file.len() {
                        return no(Stop::End, at);
                    }
                    slots += most;
                    break;
                }
                _ if functions == 0 => return no(Stop::End, at),
                0x02 => most = most.max(bytes.last().map_or(0, |n| *n as usize) + 1),
                _ if closed && at != code => {
                    // The first instruction of a function follows `fn`, which leaves `closed` false.
                    return no(Stop::Unreachable, at);
                }
                _ => {}
            }
            let bad = match *bytes {
                [0x90..=0xa3 | 0xa5, _, z] => z > 15,
                [0xb0..=0xbf, _] => op & 15 > 12,
                // The number of bytes to read or write.
                [0xa6 | 0xa7, _, w] => !matches!(w & 15, 2 | 4 | 8 | 10 | 12),
                [0xf0, y, h] => {
                    // How many values it hands over, and the power.
                    if h >> 4 > 4 || (y & 15) + (h >> 4) > 16 {
                        return no(Stop::Operand, at);
                    }
                    let h = h & 15;
                    if h > 7 || powers >> h & 1 == 0 {
                        return no(Stop::Power, at);
                    }
                    false
                }
                [0x50..=0x5f, d] => {
                    if d >= items {
                        return no(Stop::Data, at);
                    }
                    false
                }
                _ => false,
            };
            if bad {
                return no(Stop::Operand, at);
            }
            closed = matches!(op, 0x03 | 0x10..=0x1f);
            at += n;
        }

        // Four bytes for each function: its code, and one more than its highest block. Then two for each block number.
        let base = functions * 4;
        let size = base + slots * 2;
        if size > room.len() {
            return no(Stop::Room, 0);
        }
        let (map, rest) = room.split_at_mut(size);
        map.fill(0xff);
        // Place the functions and blocks.
        let (mut f, mut first, mut most, mut at) = (0usize, 0usize, 0usize, code);
        while let Some(&op) = file.get(at) {
            if op == 0x01 {
                put16(map, f * 4, at as u16 + 1);
                first += most;
                put16(map, f * 4 + 2, first as u16);
                most = 0;
                f += 1;
            } else if op == 0x02 {
                let n = file.get(at + 1).copied().unwrap_or(0) as usize;
                let i = base + (first + n) * 2;
                if get16(map, i) != NONE {
                    return no(Stop::Block, at);
                }
                put16(map, i, at as u16);
                most = most.max(n + 1);
            }
            at += width(op).max(1);
        }
        // Resolve every reference.
        let (mut f, mut here, mut next, mut at) = (0usize, 0usize, 0usize, code);
        while let Some(&op) = file.get(at) {
            let n = width(op).max(1);
            let last = file.get(at + n - 1).copied().unwrap_or(0) as usize;
            match op {
                0x01 => {
                    here = base + get16(map, f * 4 + 2) as usize * 2;
                    f += 1;
                    next = if f < functions { base + get16(map, f * 4 + 2) as usize * 2 } else { size };
                }
                0x03 | 0x30..=0x4f | 0xc0..=0xc3 | 0xe0..=0xef => {
                    let i = here + last * 2;
                    if i >= next || get16(map, i) == NONE {
                        return no(Stop::Block, at);
                    }
                }
                0xb0..=0xbf if last >= functions => return no(Stop::Function, at),
                _ => {}
            }
            at += n;
        }
        let p = Program { file, code: code as u16, functions: functions as u16, map: &*map };
        Ok((p, rest))
    }

    /// First instruction of function `f`, and the map index of its block 0. A block's entry is the offset of its `bl`.
    pub(crate) fn function(&self, f: usize) -> (usize, usize) {
        (get16(self.map, f * 4) as usize, self.functions as usize * 4 + get16(self.map, f * 4 + 2) as usize * 2)
    }
    pub(crate) fn block(&self, base: usize, n: u8) -> usize {
        get16(self.map, base + n as usize * 2) as usize
    }
    /// Start and length of a data item.
    pub fn data(&self, n: u8) -> Option<(usize, usize)> {
        if n >= *self.file.get(6)? {
            return None;
        }
        let mut at = HEADER;
        for _ in 0..n {
            at += 2 + get16(self.file, at) as usize;
        }
        Some((at + 2, get16(self.file, at) as usize))
    }
    /// The powers the program declares, one bit each.
    pub fn powers(&self) -> u8 {
        self.file.get(4).copied().unwrap_or(0)
    }
    /// How many bytes of state it keeps between runs.
    pub fn keep(&self) -> usize {
        self.file.get(5).copied().unwrap_or(0) as usize
    }
    pub fn functions(&self) -> usize {
        self.functions as usize
    }
    /// Where the code starts in the file.
    pub fn code(&self) -> usize {
        self.code as usize
    }
    /// Working memory used by the map.
    pub fn map_size(&self) -> usize {
        self.map.len()
    }
}
