//! A C interface to Humboldt. The only unsafe code in this repository is here:
//! it turns the pointers C gives into slices. `humboldt.h` states what C must promise.
#![cfg_attr(target_os = "none", no_std)]

use core::{ffi::c_void, ptr, slice};
use humboldt::{run, Arg, Fault, Host, Program, Reply, Stop, FRAME};

/// How deep calls may nest. Each level takes 160 bytes of stack.
const FRAMES: usize = 8;

/// A value on its way to or from a power. The kinds are those of the format: 0 nil, 1 integer, 2 bytes.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Value {
    number: i64,
    bytes: *const u8,
    length: usize,
    kind: u8,
}
const NOTHING: Value = Value { number: 0, bytes: ptr::null(), length: 0, kind: 0 };
#[repr(C)]
pub struct Callbacks {
    put: Option<unsafe extern "C" fn(*mut c_void, *const u8, usize) -> bool>,
    power: Option<unsafe extern "C" fn(*mut c_void, u8, *const Value, *mut u8, usize, *mut Value) -> bool>,
    me: *mut c_void,
    powers: u8,
    message: Option<unsafe extern "C" fn(*mut c_void, *const u8, usize) -> bool>,
}
#[repr(C)]
pub struct Outcome {
    answer: i64,
    steps_left: u32,
    at: u32,
    why: u8,
    has_answer: bool,
}

impl Host for &Callbacks {
    fn put(&mut self, b: &[u8]) -> bool {
        // SAFETY: the slice is valid for the whole call.
        self.put.is_some_and(|f| unsafe { f(self.me, b.as_ptr(), b.len()) })
    }
    fn message(&mut self, part: Option<&[u8]>) -> bool {
        let (at, n) = part.map_or((ptr::null(), 0), |b| (b.as_ptr(), b.len()));
        // SAFETY: the slice is valid for the whole call.
        self.message.map_or(true, |f| unsafe { f(self.me, at, n) })
    }
    fn power(&mut self, n: u8, args: [Arg; 4], room: &mut [u8]) -> Reply {
        let values = args.map(|a| match a {
            Arg::Nil => NOTHING,
            Arg::Int(i) => Value { number: i, kind: 1, ..NOTHING },
            Arg::Bytes(b) => Value { bytes: b.as_ptr(), length: b.len(), kind: 2, ..NOTHING },
        });
        let mut answer = NOTHING;
        // SAFETY: values and room are valid for the whole call. C promises to write only to room and answer.
        match self.power {
            Some(f) if unsafe { f(self.me, n, values.as_ptr(), room.as_mut_ptr(), room.len(), &mut answer) } => match answer.kind {
                0 => Reply::Nil,
                1 => Reply::Int(answer.number),
                2 => Reply::Bytes(answer.length),
                _ => Reply::Refused,
            },
            _ => Reply::Refused,
        }
    }
}

unsafe fn read<'a>(p: *const u8, n: usize) -> &'a [u8] {
    if p.is_null() || n == 0 { &[] } else { slice::from_raw_parts(p, n) }
}
unsafe fn write<'a>(p: *mut u8, n: usize) -> &'a mut [u8] {
    if p.is_null() || n == 0 { &mut [] } else { slice::from_raw_parts_mut(p, n) }
}

/// # Safety
/// Each pointer with its length must name memory C owns, `keep` and `memory`
/// must overlap nothing else, and `host` must point to a complete structure.
#[no_mangle]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn humboldt_run(file: *const u8, file_length: usize, input: *const u8, input_length: usize, keep: *mut u8, keep_length: usize, memory: *mut u8, memory_length: usize, steps: u32, host: *const Callbacks) -> Outcome {
    let stop = |f: Fault| Outcome { answer: 0, steps_left: 0, at: f.at, why: f.why as u8, has_answer: false };
    if host.is_null() || host.align_offset(core::mem::align_of::<Callbacks>()) != 0 {
        return stop(Fault { why: Stop::Host, at: 0 });
    }
    // No object of C is longer than this, and Rust must not be told otherwise.
    if [file_length, input_length, keep_length, memory_length].iter().any(|n| *n > isize::MAX as usize) {
        return stop(Fault { why: Stop::Length, at: 0 });
    }
    let mut host = &*host;
    let (program, rest) = match Program::check(read(file, file_length), host.powers, write(memory, memory_length)) {
        Ok(p) => p,
        Err(f) => return stop(f),
    };
    if steps == 0 {
        return Outcome { answer: 0, steps_left: 0, at: 0, why: 0, has_answer: false };
    }
    match run(&program, &[read(input, input_length)], write(keep, keep_length), &mut [FRAME; FRAMES], rest, steps as u64, &mut host) {
        Ok(d) => Outcome { answer: d.answer.unwrap_or(0), steps_left: d.steps_left as u32, at: 0, why: 0, has_answer: d.answer.is_some() },
        Err(f) => stop(f),
    }
}

#[cfg(target_os = "none")]
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    // The core has no path that reaches this. The device test checks that it is not linked in.
    loop {}
}
