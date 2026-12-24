//! Runs received EH02 code on this processor. Linux on x86-64 only. Used for testing.
#![allow(non_camel_case_types)]
use std::arch::global_asm;
use std::ffi::c_void;

extern "C" {
    fn mmap(a: *mut c_void, n: usize, prot: i32, flags: i32, fd: i32, off: i64) -> *mut c_void;
    fn mprotect(a: *mut c_void, n: usize, prot: i32) -> i32;
    fn munmap(a: *mut c_void, n: usize) -> i32;
    fn madvise(a: *mut c_void, n: usize, advice: i32) -> i32;
    fn sigaction(n: i32, new: *const SigAction, old: *mut c_void) -> i32;
    fn sigaltstack(new: *const AltStack, old: *mut c_void) -> i32;
    fn enter(s: *mut Gate);
    fn faulted();
    fn stopped();
    fn powered();
}
#[repr(C)]
struct SigAction { handler: usize, mask: [u64; 16], flags: i32, restorer: usize }
#[repr(C)]
struct AltStack { sp: *mut c_void, flags: i32, size: usize }

/// What the gate and the code exchange. The offsets are used below.
#[repr(C)]
pub struct Gate {
    arena: *mut u8,   // 0
    code: *const u8,  // 8
    fuel: u64,        // 16
    stack: *mut u8,   // 24
    saved: u64,       // 32
    rax: u64,         // 40
    rdx: u64,         // 48
    how: u64,         // 56: 0 returned, 1 stopped, 2 faulted
}
#[no_mangle]
static mut GATE: *mut Gate = std::ptr::null_mut();

global_asm!(r#"
.globl enter, faulted, stopped, powered
enter:
  push rbx; push rbp; push r12; push r13; push r14; push r15
  mov [rip+GATE], rdi
  mov [rdi+32], rsp
  mov r15, [rdi]; mov r14, [rdi+16]; mov rsp, [rdi+24]; mov rax, [rdi+8]
  xor ecx, ecx; mov ebx, 0x10080; xor edx, edx; xor esi, esi; xor ebp, ebp
  xor r8d, r8d; xor r9d, r9d; xor r10d, r10d; xor r11d, r11d; xor r12d, r12d; xor r13d, r13d; xor edi, edi
  call rax
  xor ecx, ecx
leave_:
  mov rdi, [rip+GATE]
  mov [rdi+40], rax; mov [rdi+48], rdx; mov [rdi+16], r14; mov [rdi+56], rcx
  mov rsp, [rdi+32]
  pop r15; pop r14; pop r13; pop r12; pop rbp; pop rbx
  ret
faulted:
  mov ecx, 2; jmp leave_
powered:
  push rbx; push rbp; push rsi; push rdi; push r8; push r9; push r10; push r11; push r12; push r13
  mov rdi, [rip+GATE]; mov esi, ebx; mov [rdi+16], r14
  mov rbp, rsp; and rsp, -16
  call {power}
  mov rsp, rbp
  pop r13; pop r12; pop r11; pop r10; pop r9; pop r8; pop rdi; pop rsi; pop rbp; pop rbx
  mov rcx, [rip+GATE]; mov r14, [rcx+16]
  xor ecx, ecx
  test edx, edx; js 1f
  ret
1: or eax, r13d; jmp stopped
stopped:
  mov ecx, 1; jmp leave_
"#, power = sym power);

/// A power of the tests, called from machine code. The arguments lie in the next frame.
/// Returns a value and its kind, or a reason and a negative kind. The host counts the steps of a power:
/// one, and one for each 16 bytes it is handed or gives.
#[repr(C)]
struct Pair(u64, i64);
extern "C" fn power(g: *mut Gate, frame: u32, n: u32) -> Pair {
    unsafe {
        let m = (*g).arena;
        let at = |i: usize| m.add(frame as usize + 88 + i);
        let (v, kind) = (*(at(0) as *const u64), *at(128));
        let handed: u64 = (0..4).filter(|i| *at(128 + i) == 2).map(|i| *(at(i * 8) as *const u64) >> 32).sum();
        let pay = |n: u64| (*g).fuel.checked_sub(n).map(|f| (*g).fuel = f).is_some();
        if !pay(1 + handed / 16) { return Pair(36, -1) }
        match kind {
            0 => Pair(0, 0),
            1 => (v as i64).checked_add(n as i64).map_or(Pair(39, -1), |v| Pair(v as u64, 1)),
            _ => {
                let (top, end) = (m as *mut u64, *(m.add(8) as *const u64));
                let len = v >> 32;
                if *top + len > end { return Pair(39, -1) }
                if *top + ((len + 7) & !7) > end { return Pair(37, -1) }
                std::ptr::copy(m.add(v as u32 as usize), m.add(*top as usize), len as usize);
                let r = Pair(len << 32 | *top, 2);
                *top += (len + 7) & !7;
                if !pay(len / 16) { return Pair(36, -1) }
                r
            }
        }
    }
}

pub const HEAP: usize = 1 << 31;
const SPAN: usize = 7 << 30;
const STACK: usize = 1 << 20;

pub struct Arena { base: *mut u8, code: *mut u8, stack: *mut u8, room: usize,
    soil: u64 }
pub enum End { Returned(u64, u64), Stopped(u32), Faulted }

extern "C" fn on_fault(_: i32, _: *mut c_void, ctx: *mut c_void) {
    // Continue in `faulted`: the saved RIP is general register 16 of the context.
    unsafe { *(ctx as *mut u64).add(5 + 16) = faulted as *const () as u64; }
}
const CODE: usize = 1 << 24;
impl Arena {
    pub fn new() -> Self {
        unsafe {
            let none = 0x4022; // private, anonymous, no reserve
            let m = mmap(std::ptr::null_mut(), SPAN + CODE + STACK + 0x4000, 0, none, -1, 0) as *mut u8;
            assert!(m as isize != -1);
            let alt = Box::leak(vec![0u8; 65536].into_boxed_slice());
            sigaltstack(&AltStack { sp: alt.as_mut_ptr() as *mut c_void, flags: 0, size: alt.len() }, std::ptr::null_mut());
            for s in [11, 7, 8, 4] {
                sigaction(s, &SigAction { handler: on_fault as *const () as usize, mask: [0; 16], flags: 0x4 | 0x08000000 | 0x40000000, restorer: 0 }, std::ptr::null_mut());
            }
            let stack = m.add(SPAN + CODE + 0x2000);
            // Addresses can lie up to 128 bytes before the arena, where nothing may be.
            let m = m.add(4096);
            let a = Arena { base: m, code: m.add(SPAN), stack: stack.add(STACK), room: 0, soil: 0 };
            mprotect(stack as *mut c_void, STACK, 3);
            a.map(0, 0x1000);
            a.map(0x10000, 0xff0000);
            a
        }
    }
    fn map(&self, at: usize, n: usize) {
        let n = n + (at & 4095);
        unsafe { assert!(mprotect(self.base.add(at & !4095) as *mut c_void, (n + 4095) & !4095, 3) == 0) }
    }
    fn wipe(&self, at: usize, n: usize) {
        unsafe { madvise(self.base.add(at) as *mut c_void, (n + 4095) & !4095, 4); }
    }
    pub fn write(&mut self, at: usize, b: &[u8]) {
        self.map(at, b.len() + 32);
        unsafe { std::ptr::copy_nonoverlapping(b.as_ptr(), self.base.add(at), b.len()) }
    }
    pub fn read(&self, at: usize, n: usize) -> &[u8] {
        unsafe { std::slice::from_raw_parts(self.base.add(at), n) }
    }
    pub fn poke(&mut self, at: usize, v: u64) { self.write(at, &v.to_le_bytes()) }
    pub fn peek(&self, at: usize) -> u64 { u64::from_le_bytes(self.read(at, 8).try_into().unwrap()) }
    /// `code` must have passed the receiver.
    pub fn load(&mut self, code: &[u8]) {
        assert!(code.len() + 64 < CODE);
        unsafe {
            mprotect(self.code as *mut c_void, CODE, 3);
            // At offset -64: jmp [rip], and the address.
            let mut stub = vec![0xff, 0x25, 0, 0, 0, 0];
            stub.extend((stopped as *const () as u64).to_le_bytes());
            std::ptr::copy_nonoverlapping(stub.as_ptr(), self.code, 14);
            // At offset -48: the same for powers.
            let mut stub = vec![0xff, 0x25, 0, 0, 0, 0];
            stub.extend((powered as *const () as u64).to_le_bytes());
            std::ptr::copy_nonoverlapping(stub.as_ptr(), self.code.add(16), 14);
            std::ptr::copy_nonoverlapping(code.as_ptr(), self.code.add(64), code.len());
            mprotect(self.code as *mut c_void, CODE, 5);
        }
    }
    pub fn code_is(&self, c: &[u8]) -> bool {
        unsafe { std::slice::from_raw_parts(self.code.add(64), c.len()) == c }
    }
    /// Run a translated program. Returns how it ended, its output and the steps left.
    pub fn run(&mut self, file: &[u8], inputs: &[&[u8]], keep: &[u8], memory: usize, depth: usize, steps: u64, output: usize) -> (End, u64) {
        if self.room > 0 { self.wipe(HEAP, self.room + 4096) }
        self.wipe(0x10000, (depth + 1) * 216 + 128);
        self.wipe(0, 0x1000);
        self.map(HEAP, memory + 4096);
        self.map(0x6000_0000, output + 4096);
        self.room = memory;
        if depth < 100 && memory < 1 << 16 {
            // Small runs find rubbish where a real gate gives zeros, so that code which relies on something it never
            // wrote is noticed: kinds and plausible values in the frames, and more in the memory for objects.
            self.soil += 1;
            let mut x = self.soil.wrapping_mul(0x9e3779b97f4a7c15) | 1;
            let mut rubbish = |n: usize| (0..n).map(|_| { x ^= x << 13; x ^= x >> 7; x ^= x << 17; (x >> 32) as u8 & 3 }).collect::<Vec<u8>>();
            let (values, frames, heap) = (rubbish(24), rubbish((depth + 1) * 216 + 128), rubbish(memory));
            self.write(40, &values);
            self.write(0x10000, &frames);
            self.write(HEAP, &heap);
        }
        self.write(0x0100_0000, file);
        for i in 0..4 {
            let d = inputs.get(i);
            if let Some(d) = d { self.write((i + 1) << 28, d) }
            self.poke(64 + i * 8, d.map_or(0, |d| (d.len() as u64) << 32 | ((i as u64 + 1) << 28)));
            self.poke(104 + i, d.map_or(0, |_| 2));
        }
        self.write(HEAP, keep);
        self.poke(96, (keep.len() as u64) << 32 | HEAP as u64);
        self.poke(108, if keep.is_empty() { 0 } else { 2 });
        self.poke(0, (HEAP + ((keep.len() + 7) & !7)) as u64); // top
        self.poke(8, (HEAP + memory) as u64); // end of memory
        self.poke(16, 0x6000_0000); // output
        self.poke(24, 0x6000_0000 + output as u64); // end of output
        self.poke(32, 0x10080 + depth as u64 * 216); // end of frames
        let mut g = Gate { arena: self.base, code: unsafe { self.code.add(64) }, fuel: steps, stack: self.stack, saved: 0, rax: 0, rdx: 0, how: 0 };
        unsafe { enter(&mut g) };
        (match g.how { 0 => End::Returned(g.rax, g.rdx), 1 => End::Stopped(g.rax as u32), _ => End::Faulted }, g.fuel)
    }
    pub fn output(&self) -> &[u8] { self.read(0x6000_0000, (self.peek(16) - 0x6000_0000) as usize) }
}
impl Drop for Arena {
    fn drop(&mut self) { unsafe { munmap(self.base.sub(4096) as *mut c_void, SPAN + CODE + STACK + 0x4000); } }
}
