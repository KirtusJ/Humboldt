//! Humboldt. Checks an HB03 program, then runs it.
//!
//! No unsafe code, no allocation, no dependencies and no standard library.
//! The caller supplies all memory. See `docs/HB03.md` for the format.
#![cfg_attr(not(test), no_std)]
#![forbid(unsafe_code)]

mod check;
mod machine;

pub use check::{width, Program};
pub use machine::{run, Arg, Done, Frame, Host, Reply, FRAME};

/// Why a program was refused or stopped.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum Stop {
    // Refused by the checker. The program never ran.
    Header = 1,
    Length,
    Opcode,
    Operand,
    End,
    Block,
    Function,
    Data,
    Power,
    Unreachable,
    Room,
    Long,
    // Stopped while running. Kept state is unchanged.
    Type = 32,
    Range,
    Zero,
    Overflow,
    Steps,
    Memory,
    Depth,
    Host,
    Output,
    Fixed,
    /// It stopped itself, and its message says why.
    Message,
}

impl Stop {
    /// One sentence for whoever has to repair the program.
    pub fn text(self) -> &'static str {
        match self {
            Stop::Header => "the file does not start with 48 42 30 33 and a complete header",
            Stop::Length => "the file is longer than 262144 bytes or a data item runs past its end",
            Stop::Opcode => "this byte is not an instruction",
            Stop::Operand => "an operand is missing or not allowed here",
            Stop::End => "code must start with 01, every function must end in ret or jmp, and ff must be the last byte",
            Stop::Block => "no block of this function has this number",
            Stop::Function => "there is no function with this number",
            Stop::Data => "there is no data item with this number",
            Stop::Power => "the program uses or declares a power it was not given",
            Stop::Unreachable => "code after ret or jmp needs a block number, or nothing can reach it",
            Stop::Long => "more than 256 bytes without a new block",
            Stop::Room => "the device has too little working memory for this program",
            Stop::Type => "a value has the wrong kind for this instruction",
            Stop::Range => "an index, length or byte value is out of range",
            Stop::Zero => "division by zero",
            Stop::Overflow => "the result does not fit a signed 64-bit integer",
            Stop::Steps => "the step limit was reached",
            Stop::Memory => "the program needs more memory than it was given",
            Stop::Depth => "too many nested calls",
            Stop::Host => "the host refused this use of a power",
            Stop::Output => "the host accepts no more output",
            Stop::Fixed => "inputs, data items and parts of them cannot be changed",
            Stop::Message => "the program stopped itself, and its message says why",
        }
    }
    pub fn refused(self) -> bool {
        (self as u8) < 32
    }
}

/// `at` is an offset in the file.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Fault {
    pub why: Stop,
    pub at: u32,
}

/// Bytes in the header before the data items.
pub const HEADER: usize = 7;
pub const REGISTERS: usize = 16;
pub const INPUTS: usize = 4;
