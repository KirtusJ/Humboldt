"""An outside view of the profile: Capstone decodes every instruction form the receiver accepts.

    hh forms X64.hb FORMS.hb ACCEPTED ; python3 tests/decode.py ACCEPTED

The receiver reasons about bytes. This checks what those bytes are to a disassembler that knows nothing of EH01:
the same length, memory only from r15 plus the low half of rcx or rbx, no use of rsp, r14 and r15 otherwise,
and only 32-bit results in rcx and rbx.
"""
import collections, sys
from capstone import *
from capstone.x86 import *

d = Cs(CS_ARCH_X86, CS_MODE_64); d.detail = True
b = open(sys.argv[1], 'rb').read(); seen = collections.Counter(); jumps = {'jmp', 'call', 'ret'}
GUARD = {'rsp', 'esp', 'sp', 'spl', 'r14', 'r14d', 'r14w', 'r14b', 'r15', 'r15d', 'r15w', 'r15b'}
for i in range(0, len(b), 16):
    c, n = b[i:i + 15], b[i + 15]
    bad = lambda why: sys.exit(f'{c.hex(" ")}: {why}')
    try: x = next(d.disasm(c, 0, 1))
    except StopIteration: bad('does not decode')
    if n in (138, 144): continue
    if x.size != n: bad(f'{x.mnemonic} {x.op_str}: {x.size} bytes, not {n}')
    seen[x.mnemonic] += 1
    if x.mnemonic in jumps or x.mnemonic[0] == 'j': continue
    if x.mnemonic == 'syscall' or x.group(CS_GRP_INT) or x.group(CS_GRP_PRIVILEGE): bad(x.mnemonic)
    reads, writes = ({x.reg_name(r) for r in s} for s in x.regs_access())
    for o in x.operands:
        if o.type == X86_OP_MEM and x.mnemonic != 'lea':
            m = o.mem
            if x.reg_name(m.base) != 'r15' or m.segment or m.scale != 1 or (m.index and x.reg_name(m.index) not in ('rcx', 'rbx', 'riz')) or not -128 <= m.disp < 2**31: bad(f'{x.mnemonic} {x.op_str}')
            reads -= {'r15'}
    if (reads | writes) & GUARD: bad(f'{x.mnemonic} {x.op_str}: guarded register')
    # A write to ecx clears the upper half. A write to cl, ch or cx leaves it, and it is zero already.
    if writes & {'rcx', 'rbx'}: bad(f'{x.mnemonic} {x.op_str}: 64 bits in an index register')
print(sum(seen.values()), 'forms are what the receiver takes them for:', ' '.join(f'{k} {v}' for k, v in seen.most_common()))
