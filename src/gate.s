# The gate: everything in the humboldt command that is not a received program.
# It maps memory, enters and leaves code, counts what powers cost, and carries them out. For x86-64.
# The first part is the same everywhere. The last one is for Linux, or with WINDOWS=1 for Windows.
#
# These lines describe the bytes. The bytes themselves are data items of build.hb.
# Trusted: this code, and the receiver it asks before it enters any other code.
#
# A cell is 8 GiB of address space. Received code reaches less than 6 GiB of it from r15.
#   0          memory of the program. 0 values both sides use, 0x10000 frames,
#              0x1000000 program file, 0x10000000.. four inputs, 0x60000000 output, 0x80000000 heap
#   7 GiB      page of the gate, below
#   7 GiB+64K  exits and code
#   7.5 GiB    1 MiB of stack, with nothing mapped below it
# Cell 0 belongs to the receiver. Cell 1 is the command, and each started program gets the next one.
.intel_syntax noprefix
.set CELL,  0x200000000
.set PAGE,  0x1c0000000
.set CODE,  0x1c0010000
.set STACK, 0x1e0000000
.set HEAP,  0x80000000
.set OUT,   0x60000000
.set FILE,  0x1000000
.set CELLS, 5
.set CODEMAX, 0x1000000
# Behind the last cell: functions of machine code that something else has checked. Only the command puts them there.
.set PARTS, 8                           # so many parts of the archive are code and, behind each, its program
# The page of a cell
.set SAVED, 0                           # the gate's stack while the cell runs
.set POWERS, 8                          # granted, one bit each
.set STEPS, 16
.set OUTEND, 24
.set ANSWER, 32
.set KIND, 40
.set HOW, 48                            # it ended: 0 returned, 1 stopped, 2 fault
.set DIRS, 56                           # directories for reading and for writing, or -1. -100: any file, as the user names it
.set INSIDE, 72                         # 1 if names have to stay in those
.set READY, 76                          # 1 once the cell has memory for the present owner
.set MEMORY, 80                         # its limits
.set DEPTH, 88
.set OUTPUT, 96
.set SETTLED, 104                       # 1 once it has code for the present owner

.globl _start
.text
_start:
    cld
.ifndef WINDOWS
    mov   [rip + ARGS], rsp             # argument count and arguments
.endif
    movabs rsi, CELL * (CELLS + 1) + 4096
    call  os_begin                      # reserve all cells, catch faults
    lea   r15, [rax + 4096]             # received code can reach 128 bytes before its cell, where nothing is
    mov   [rip + CELL0], r15
    # Page and stack of every cell.
    mov   ebp, CELLS
    mov   r12, r15
1:  movabs rdi, PAGE
    mov   esi, 4096
    call  open_
    movabs rdi, PAGE
    or    qword ptr [r12 + rdi + DIRS], -1
    or    qword ptr [r12 + rdi + DIRS + 8], -1
    movabs rdi, STACK
    mov   esi, 0x100000
    call  open_
.ifdef WINDOWS
    call  cushion
.endif
    movabs rax, CELL
    add   r12, rax
    dec   ebp
    jnz   1b
    # The receiver, and the command. They come with the gate and are not received again.
    mov   r12, r15
    xor   eax, eax
    call  settlepart
    movabs r12, CELL
    add   r12, r15
    lea   rsi, [rip + LIMITS]
    call  prepare
    mov   eax, 2
    call  settlepart
    movabs rbx, PAGE
    mov   dword ptr [r12 + rbx + DIRS], -100
    mov   dword ptr [r12 + rbx + DIRS + 8], -100
    call  enter
    # Its output goes to standard output, its answer is the exit status.
    movabs rbx, PAGE
    add   rbx, r12
    mov   esi, OUT
    mov   edx, [r12 + 16]
    sub   edx, esi
    add   rsi, r12
    mov   edi, 1
    call  writeall
    cmp   dword ptr [rbx + HOW], 0
    jne   1f
    mov   edi, [rbx + ANSWER]
    jmp   os_quit
1:  lea   rsi, [rip + WRONG]
    mov   edx, OFFSET WRONGEND - WRONG
    jmp   2f
die:
    lea   rsi, [rip + SORRY]
    mov   edx, OFFSET SORRYEND - SORRY
2:  mov   edi, 2
    call  os_write
    mov   edi, 70
    jmp   os_quit

# Make [r12 + rdi, + rsi) readable and writable. The end is rounded up.
open_:
    lea   rdx, [rdi + rsi + 4095]
    and   rdi, -4096
    sub   rdx, rdi
    and   rdx, -4096
    mov   rsi, rdx
    add   rdi, r12
    jmp   os_open
# There is no memory. If a program asked for it, the program stops.
lacking:
    cmp   byte ptr [rip + RUNNING], 0
    je    die
    jmp   full

# Part eax of the archive: rsi where it is, ecx how long. The archive starts with the number of its parts,
# and each part with its length.
part:
    lea   rsi, [rip + ARCHIVE]
    cmp   eax, [rsi]
    jae   refuse
    add   rsi, 4
1:  mov   ecx, [rsi]
    add   rsi, 4
    dec   eax
    js    2f
    add   rsi, rcx
    jmp   1b
2:  ret
# Code, and behind it the program it was made from. Both go to cell r12.
settlepart:
    push  rax
    call  part
    call  settle
    pop   rax
    inc   eax
placepart:
    call  part
    mov   edi, FILE
    jmp   place

# Copy ecx bytes from rsi to offset edi of cell r12, after making room.
place:
    push  rsi
    push  rcx
    push  rdi
    lea   rsi, [rcx + 32]
    call  open_
    pop   rdi
    pop   rcx
    pop   rsi
    add   rdi, r12
    rep   movsb
    ret

# The same for input edi, 0 to 3, or 4 for the kept state.
input:
    mov   rax, rcx
    shl   rax, 32
    mov   [r12 + rdi*8 + 64], rax
    mov   byte ptr [r12 + rdi + 104], 2
    lea   eax, [rdi + 1]
    shl   eax, 28
    cmp   edi, 4
    jne   1f
    mov   eax, HEAP
    lea   edx, [rcx + 7]
    and   edx, -8
    add   edx, eax
    mov   [r12], rdx
1:  or    [r12 + rdi*8 + 64], rax
    mov   edi, eax
    jmp   place

# Put ecx bytes of code from rsi into cell r12. Nothing of older code stays, and nothing can be written there after.
settle:
    cmp   ecx, CODEMAX
    ja    die
    push  rcx
    push  rsi
    movabs rdi, CODE
    add   rdi, r12
    mov   esi, CODEMAX + 4096
    call  os_clear
    movabs rdi, CODE
    mov   rsi, [rsp + 8]
    add   rsi, 64
    call  open_
    movabs rdi, CODE
    add   rdi, r12
    # At -64 and -48 from the code: jmp to the two ways out.
    mov   word ptr [rdi], 0x25ff
    lea   rax, [rip + stopped]
    mov   [rdi + 6], rax
    mov   word ptr [rdi + 16], 0x25ff
    lea   rax, [rip + power]
    mov   [rdi + 22], rax
    add   rdi, 64
    pop   rsi
    mov   rcx, [rsp]
    rep   movsb
    pop   rsi
    movabs rdi, PAGE
    mov   dword ptr [r12 + rdi + SETTLED], 1
    movabs rdi, CODE
    add   rsi, 64 + 4095
    and   rsi, -4096
    add   rdi, r12
    jmp   os_code

# Ask the receiver about ecx bytes at rsi. If it answers 1, they become the code of cell r12.
# The zero flag says whether that happened. What the receiver counts, the program that asks pays.
receive:
    push  r12
    push  rcx
    push  rsi
    mov   r12, [rip + CELL0]
    lea   rsi, [rip + LIMITS]
    call  prepare
    movabs rbx, PAGE
    add   rbx, r12
    mov   [rbx + STEPS], r14
    mov   rsi, [rsp]
    mov   rcx, [rsp + 8]
    xor   edi, edi
    call  input
    mov   eax, 1
    call  placepart
    call  enter
    pop   rsi
    pop   rcx
    mov   r14, [rbx + STEPS]
    cmp   byte ptr [rbx + ANSWER], 36   # it ran out of steps, and so did the program
    jne   1f
    cmp   dword ptr [rbx + HOW], 1
    je    broke
1:  mov   esi, 0x10000000
    add   rsi, r12                      # what was checked, not what was given
    pop   r12
    cmp   dword ptr [rbx + HOW], 0
    jne   2f
    cmp   qword ptr [rbx + ANSWER], 1
    jne   2f
    call  settle
    xor   eax, eax
2:  ret

# Give cell r12 fresh memory. rsi: memory, depth, output, steps, powers, 8 bytes each.
prepare:
    push  rbx
    push  rbp
    mov   rbx, rsi
    mov   rdi, r12
    movabs rsi, PAGE
    call  os_clear
    xor   edi, edi
    mov   esi, 0x1000
    call  open_
    movabs rbp, PAGE
    add   rbp, r12
    mov   eax, HEAP
    mov   [r12], rax
    mov   ecx, [rbx]
    and   ecx, 0x7fffffff
    mov   [rbp + MEMORY], rcx
    add   rax, rcx
    mov   [r12 + 8], rax
    mov   edi, HEAP
    call  later
    movzx eax, word ptr [rbx + 8]
    mov   [rbp + DEPTH], rax
    imul  eax, eax, 216
    lea   esi, [rax + 512]
    add   eax, 0x10080
    mov   [r12 + 32], rax
    mov   edi, 0x10000
    call  open_
    mov   eax, OUT
    mov   [r12 + 16], rax
    mov   edi, eax
    mov   ecx, [rbx + 16]
    and   ecx, 0x1ffffff0
    mov   [rbp + OUTPUT], rcx
    add   rax, rcx
    mov   [r12 + 24], rax
    mov   [rbp + OUTEND], rax
    call  later
    mov   rax, [rbx + 24]
    mov   [rbp + STEPS], rax
    mov   rax, [rbx + 32]
    mov   [rbp + POWERS], rax
    mov   dword ptr [rbp + READY], 1
    xor   eax, eax                      # and it has not run
    mov   [rbp + ANSWER], rax
    mov   [rbp + KIND], rax
    mov   [rbp + HOW], rax
    lea   rbx, [rbp + DIRS]
    call  forget
    add   rbx, 8
    call  forget
    # What an earlier program left in the cell behind this one is not for the new one.
    movabs rax, CELL
    add   rbp, rax
    mov   rdx, [rip + CELL0]
    movabs rcx, CELL * (CELLS - 1)
    add   rdx, rcx
    cmp   r12, rdx
    jae   1f
    mov   dword ptr [rbp + READY], 0
    mov   dword ptr [rbp + SETTLED], 0
1:  pop   rbp
    pop   rbx
    ret

# Close the directory at rbx.
forget:
    or    edi, -1
    xchg  edi, [rbx]
    cmp   edi, -1
    je    1f
    cmp   edi, -100
    jne   os_close
1:  ret

# Run the code of cell r12.
enter:
    push  rbx
    push  rbp
    push  r12
    push  r13
    push  r14
    push  r15
    mov   byte ptr [rip + RUNNING], 1
    mov   r15, r12
    movabs rdx, PAGE
    mov   [r15 + rdx + SAVED], rsp
    mov   r14, [r15 + rdx + STEPS]
    movabs rsp, STACK + 0x100000
    add   rsp, r15
    movabs rax, CODE + 64
    add   rax, r15
    push  rax                           # the program must not learn where it is, or what others left here
    .irp  n, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15
    pxor  xmm\n, xmm\n
    .endr
    xor   eax, eax
    mov   ebx, 0x10080
    xor   ecx, ecx
    xor   edx, edx
    xor   esi, esi
    xor   edi, edi
    xor   ebp, ebp
    xor   r8d, r8d
    xor   r9d, r9d
    xor   r10d, r10d
    xor   r11d, r11d
    xor   r12d, r12d
    xor   r13d, r13d
    call  [rsp]
    xor   ecx, ecx
leave_:
    movabs rdi, PAGE
    add   rdi, r15
    # Counting past the last step leaves a number below zero. It means none are left.
    xor   esi, esi
    test  r14, r14
    cmovs r14, rsi
    mov   [rdi + STEPS], r14
    mov   [rdi + ANSWER], rax
    mov   [rdi + KIND], rdx
    mov   [rdi + HOW], rcx
    mov   rsp, [rdi + SAVED]
    pop   r15
    pop   r14
    pop   r13
    pop   r12
    pop   rbp
    pop   rbx
    ret
fault:
    cld
    # A function from outside may have used the register that says which cell this is.
    mov   rax, [rip + WITHIN]
    test  rax, rax
    cmovnz r15, rax
    mov   qword ptr [rip + WITHIN], 0
.ifdef WINDOWS
    movabs rdi, PAGE
    mov   rsp, [r15 + rdi + SAVED]
    mov   r12, r15
    call  cushion
.endif
    xor   eax, eax
    mov   ecx, 2
    jmp   leave_
stopped:
    mov   ecx, 1
    jmp   leave_

# Received code uses power edx. Its arguments lie in the next frame, and r13 holds the place of the instruction.
# Nothing in its memory can be trusted. Offsets are 32 bits, so they stay inside the cell.
power:
    push  rbx
    push  rbp
    push  rsi
    push  rdi
    push  r8
    push  r9
    push  r10
    push  r11
    push  r12
    push  r13
    # The gate works on its own stack.
    movabs rax, PAGE
    add   rax, r15
    mov   rcx, rsp
    mov   rsp, [rax + SAVED]
    push  rcx
    mov   eax, [rax + POWERS]
    mov   edx, edx                      # only 32 bits of it were looked at
    cmp   edx, 7
    ja    refuse
    bt    eax, edx
    jnc   refuse
    lea   rbp, [r15 + rbx + 88]         # arguments, and their kinds at +128
    # One step, and one more for each 16 bytes it is handed.
    mov   esi, 16
    mov   ecx, 3
1:  cmp   byte ptr [rbp + rcx + 128], 2
    jne   2f
    mov   eax, [rbp + rcx*8 + 4]
    add   rsi, rax
2:  dec   ecx
    jns   1b
    call  pay
    lea   rax, [rip + TABLE]
    movzx edx, word ptr [rax + rdx*2]
    lea   rax, [rip + _start]
    add   rax, rdx
    call  rax                           # answers rax, and its kind in edx
    cmp   edx, 2
    jne   3f
    mov   rsi, rax
    shr   rsi, 32
    call  pay
3:  mov   rsp, [rsp]
    pop   r13
    pop   r12
    pop   r11
    pop   r10
    pop   r9
    pop   r8
    pop   rdi
    pop   rsi
    pop   rbp
    pop   rbx
    xor   ecx, ecx
.ifdef WINDOWS
    # Windows may have left something of its own here.
    pxor  xmm0, xmm0
    pxor  xmm1, xmm1
    pxor  xmm2, xmm2
    pxor  xmm3, xmm3
    pxor  xmm4, xmm4
    pxor  xmm5, xmm5
.endif
    ret
# Count a step for each 16 of rsi.
pay:
    shr   rsi, 4
    sub   r14, rsi
    jb    broke
    ret
broke:
    xor   r14d, r14d
    mov   eax, 36
    jmp   halt
full:
    mov   eax, 37                       # too little memory
    jmp   halt
# Stop the program: reason 39.
deep:
    mov   eax, 38
    jmp   halt
refuse:
    mov   eax, 39
halt:
    or    eax, r13d
    jmp   stopped

# Argument edi must be bytes: rsi where they are, ecx how many. All of it lies below 4 GiB.
bytes:
    cmp   byte ptr [rbp + rdi + 128], 2
    jne   refuse
    mov   esi, [rbp + rdi*8]
    mov   ecx, [rbp + rdi*8 + 4]
    lea   rax, [rsi + rcx]
    shr   rax, 32
    jnz   refuse
    add   rsi, r15
    ret
crowded:
    call  shut
    jmp   full
number:
    mov   edx, 1
    ret
nothing:
    xor   eax, eax
    xor   edx, edx
    ret

# Room for a new object. rdi: where it may go, rdx: how much fits. The program says where, but not beyond its limit.
room:
    movabs rax, PAGE
    mov   eax, [r15 + rax + MEMORY]
    add   eax, HEAP
    mov   edi, [r15]
    mov   edx, [r15 + 8]
    cmp   edx, eax
    ja    full
    cmp   edi, HEAP
    jb    full
    sub   edx, edi
    jb    full
    add   rdi, r15
    ret
# The ecx bytes at the free place become an object.
object:
    mov   edi, [r15]
    mov   eax, ecx
    shl   rax, 32
    or    rax, rdi
    lea   edx, [rcx + 7]
    and   edx, -8
    add   rdx, rdi
    mov   esi, [r15 + 8]
    cmp   rdx, rsi
    ja    full
    mov   [r15], rdx
    mov   edx, 2
    ret
# Copy ecx bytes from rsi to a new object.
give:
    call  room
    cmp   ecx, edx
    ja    full
    mov   edx, ecx
    rep   movsb
    mov   ecx, edx
    jmp   object

# 0: milliseconds since 1970
clock:
    call  os_clock
    jmp   number
# 1: n random bytes
random:
    cmp   byte ptr [rbp + 128], 1
    jne   refuse
    call  room
    mov   rsi, [rbp]
    cmp   rsi, rdx
    ja    full
    push  rsi
    call  os_random                     # rsi bytes to rdi
    pop   rcx
    jmp   object
# 2: a line of log to standard error
log:
    xor   edi, edi
    call  bytes
    mov   edx, ecx
    mov   edi, 2
    call  writeall
    jmp   nothing
# 3: the content of a file by its name, or nil. For the command: what can be read now from input 0
read:
    xor   r12d, r12d
    cmp   byte ptr [rbp + 128], 1
    jne   1f
    call  own
    jmp   2f
1:  call  room                          # nothing stays open if there is none
    xor   edi, edi
    xor   edx, edx
    xor   ebx, ebx
    call  openfile
    js    nothing
    mov   r12d, eax
2:  call  room
    xor   ebx, ebx
    cmp   byte ptr [rbp + 129], 1       # at most so many bytes
    jne   6f
    mov   eax, [rbp + 8]
    cmp   edx, eax
    seta  bl                            # more than that is not a lack of memory
    cmova edx, eax
6:  mov   rsi, rdi
    mov   rbp, rdi
3:  mov   edi, r12d
    test  edx, edx
    jnz   7f
    test  ebx, ebx
    jnz   4f
    jmp   crowded
7:
    push  rdx
    call  os_read
    pop   rdx
    test  rax, rax
    js    5f
    jz    4f
    add   rsi, rax
    sub   edx, eax
    test  r12d, r12d
    jnz   3b
4:  mov   rcx, rsi
    sub   rcx, rbp
    call  shut
    jmp   object
5:  call  shut                          # a folder, or a failure while reading
    jmp   nothing
# 4: write bytes to a file by its name, 1 or nil. For the command: to output 1 or 2
write:
    mov   edi, 1                        # both arguments are looked at before a file changes
    call  bytes
    xor   r12d, r12d
    mov   eax, [rbp]
    cmp   byte ptr [rbp + 128], 1
    jne   1f
    call  own
    lea   ecx, [rax - 1]
    cmp   ecx, 1
    ja    refuse
    mov   ebx, eax
    jmp   2f
1:  mov   edx, 1
    mov   ebx, edx
    cmp   [rbp + 130], dl               # with a third value a new file can be run. Only the command asks for that
    jne   3f
    call  own
.ifndef WINDOWS
    mov   edx, 3
.endif
3:  xor   edi, edi
    call  openfile
    js    nothing
    mov   r12d, eax
    mov   ebx, eax
2:  mov   edi, 1
    call  bytes
    mov   edx, ecx
    mov   edi, ebx
    call  writeall
    push  rax
    call  shut
    pop   rax
    jmp   number
# 6: a program in the next cell. The first argument says what to do.
child:
    cmp   byte ptr [rbp + 128], 1
    jne   refuse
    movabs r12, CELL
    add   r12, r15
    mov   rdx, [rip + CELL0]
    movabs rcx, CELL * (CELLS - 1)
    add   rdx, rcx
    cmp   r15, rdx
    jae   refuse                        # no cell is left
    movabs rbx, PAGE
    add   rbx, r12
    mov   rdx, [rbp]
    cmp   rdx, 18
    ja    refuse
    cmp   edx, 6
    je    1f
    cmp   edx, 13
    jae   1f
    cmp   dword ptr [rbx + READY], 0    # the cell has nothing of this program
    je    refuse
1:  lea   rax, [rip + CHILD]
    movzx eax, word ptr [rax + rdx*2]
    lea   rcx, [rip + _start]
    add   rax, rcx
    jmp   rax
# 0 to 4: an input, or the kept state
childinput:
    mov   edi, 1
    call  bytes
    mov   edi, [rbp]
    cmp   edi, 4
    jne   1f
    cmp   ecx, 255                      # no program keeps more
    ja    refuse
1:  cmp   ecx, 0x0fffffe0
    ja    full
    # Only the command can hand over more than the other may use itself.
    movabs rax, PAGE
    cmp   dword ptr [r15 + rax + DIRS], -100
    je    2f
    mov   eax, ecx
    cmp   rax, [rbx + MEMORY]
    ja    full
2:  call  input
    jmp   nothing
# 5: the program file. None is longer than 256 KiB
childfile:
    mov   edi, 1
    call  bytes
    cmp   ecx, 0x40000
    ja    refuse
    mov   edi, FILE
    call  place
    jmp   nothing
# 6: fresh memory, with limits. None is higher than its own, and nobody can grant a power it does not have.
childfresh:
    mov   edi, 1
    call  bytes
    cmp   ecx, 40
    jne   refuse
    movabs rdx, PAGE
    add   rdx, r15
    mov   rax, [rdx + POWERS]
    not   rax
    test  [rsi + 32], rax
    jnz   refuse
    push  qword ptr [rsi + 32]
    push  qword ptr [rsi + 24]
    mov   ecx, 2
2:  mov   rax, [rsi + rcx*8]
    cmp   rax, [rdx + rcx*8 + MEMORY]
    cmova rax, [rdx + rcx*8 + MEMORY]
    push  rax
    dec   ecx
    jns   2b
    mov   rsi, rsp
    call  prepare
    add   rsp, 40
    jmp   nothing
# 7: receive this code and run it. Or run code of the archive, by the number of its part. Or with nil the same again.
# Answers how it ended, or 3 if the code is not received.
childstart:
    cmp   byte ptr [rbp + 129], 1
    jb    4f
    je    3f
    mov   edi, 1
    call  bytes
    cmp   ecx, CODEMAX
    ja    refuse
    push  rbx
    call  receive
    pop   rbx
    mov   eax, 3
    jne   number
    jmp   4f
3:  mov   rax, [rbp + 8]
    cmp   rax, PARTS
    jae   refuse
    test  al, 1                         # a program is not code
    jnz   refuse
    call  settlepart
4:  cmp   dword ptr [rbx + SETTLED], 0  # the same again, but there is none
    je    refuse
    # Its steps come out of those of the program that starts it.
    mov   rax, [rbx + STEPS]
    cmp   rax, r14
    cmova rax, r14
    mov   [rbx + STEPS], rax
    push  rax
    call  enter
    pop   rax
    sub   rax, [rbx + STEPS]
    sub   r14, rax
    mov   eax, [rbx + HOW]
    jmp   number
# 8: its answer, or offset * 256 + reason
childanswer:
    cmp   dword ptr [rbx + HOW], 0
    mov   rax, [rbx + ANSWER]
    jne   number
    cmp   dword ptr [rbx + KIND], 1
    jne   nothing
    jmp   number
# 9: the steps left
childsteps:
    mov   rax, [rbx + STEPS]
    jmp   number
# 10: its output
childoutput:
    mov   ecx, [r12 + 16]
    cmp   rcx, [rbx + OUTEND]
    ja    refuse
    mov   esi, OUT
    sub   ecx, esi
    jb    refuse
    add   rsi, r12
    jmp   give
# 11: its kept state
childstate:
    mov   ecx, [r12 + 100]
    movzx ecx, cl
    mov   esi, HEAP
    add   rsi, r12
    jmp   give
# 12: the directory for reading files, or, with 1 behind it, for writing. Names stay in it
childfolder:
    push  rbx
    mov   edi, 1
    mov   edx, 2
    mov   ebx, [rbp + 16]
    and   ebx, 1
    push  rbx
    call  openfile
    pop   rcx
    pop   rbx
    js    nothing
    mov   dword ptr [rbx + INSIDE], 1
    lea   rbx, [rbx + rcx*8 + DIRS]
    push  rax
    call  forget
    pop   rax
    mov   [rbx], eax
    mov   eax, 1
    jmp   number
# 13: a part of the archive
childpart:
    mov   rax, [rbp + 8]
    cmp   rax, 255
    ja    refuse
    call  part
    jmp   give
# 14: a second wall. From now on this process starts no other and opens no files, or with 1 only those in the folders of
# the next cell and those named, each ended by a zero byte. Only for the command.
childlock:
    call  own
    call  os_lock
    jmp   nothing
# 15: a file by its name, if there is one, becomes executable: whoever may read it may run it. 0 if that fails. Only for
# the command, and before the second wall, which allows nothing of this. Windows has no such mark.
childmark:
    call  own
    mov   eax, 1
.ifndef WINDOWS
    mov   edi, eax
    xor   ebx, ebx
    mov   edx, 4
    call  openfile
    mov   r12d, eax
    jns   1f
    cmp   eax, -2                       # there is none. The new one will be a command from the beginning
    mov   eax, 0
    sete  al
    jmp   number
1:  call  os_mark
    call  shut
.endif
    jmp   number

# 16: functions of machine code, and before them the table that says what each is given. Only for the command: it has to know that they
# touch nothing but the memory they are given, keep the registers a function has to keep, and end.
childfunctions:
    call  own
    mov   edi, 1
    call  bytes
    cmp   ecx, CODEMAX
    ja    refuse
    push  rcx
    push  rsi
    mov   r12, [rip + CELL0]
    movabs rax, CELL * CELLS
    add   r12, rax
    movabs rdi, CODE
    add   rdi, r12
    mov   esi, CODEMAX + 4096
    call  os_clear
    pop   rsi
    mov   rcx, [rsp]
    movabs rdi, CODE
    call  place
    pop   rsi
    movabs rdi, CODE
    add   rdi, r12
    mov   [rip + FUNCTIONS], rdi
    add   rsi, 32 + 4095
    and   rsi, -4096
    call  os_code
    jmp   nothing
# 17: call the one at a place there. With its registers, 8 bytes for each of six and 8 whose lowest bits say which of them count from
# the start of the memory, and with this memory. It lies at a page of its own during the call and comes back changed. Only for the command.
childcall:
    call  own
    mov   edi, 3
    call  bytes
    mov   eax, HEAP
    cmp   [rbp + 24], eax               # part of the command does not change
    jb    refuse
    mov   r12, [rip + CELL0]
    movabs rax, CELL * CELLS
    add   r12, rax
    push  rsi
    push  rcx
    mov   edi, HEAP
    push  rdi
    push  rcx
    push  rsi
    add   rdi, r12
    lea   rsi, [rcx + 4096 + 32 + 4095]
    and   rsi, -4096
    call  os_clear
    pop   rsi
    pop   rcx
    pop   rdi
    call  place
    mov   edi, 2
    call  bytes
    cmp   ecx, 56
    jne   refuse
    mov   edi, HEAP
    add   rdi, r12
    push  rdi
    mov   edx, 6
    mov   r8, [rsi + 48]
1:  mov   rax, [rsi + rdx*8 - 8]
    lea   ecx, [rdx - 1]
    bt    r8, rcx
    jnc   2f
    add   rax, rdi
2:  push  rax
    dec   edx
    jnz   1b
    mov   eax, [rbp + 8]
    call  outside
    pop   rsi
    pop   rcx
    pop   rdi
    rep   movsb
    jmp   number
# 18: what the processor says about itself: which question, and which of its four answers
childknows:
    call  own
    mov   eax, [rbp + 8]
    xor   ecx, ecx
    cpuid
    push  rdx
    push  rcx
    push  rbx
    push  rax
    mov   eax, [rbp + 16]
    and   eax, 3
    mov   eax, [rsp + rax*8]
    add   rsp, 32
    jmp   number

# 5: for the command one of its arguments. For others such a function, by its name, with up to three values. The table has 80 bytes for
# each: 4 its place, 3 for the values, 1 for the result, 1 the length of its name and the name, up to 63 bytes. At 72, 74 and 76 fixed
# numbers of elements. The last one has no name.
# A value: 0 none. 1 a number, and 16 * k more: of 8 * 2^k bits, or with k from 4 on of so many with a sign less 4. 2 bytes to read,
# 3 bytes to change, and 16 * k more for elements of 2^k bytes. Bytes become two registers, where they are and how many elements. With 4
# more there is a fixed number of elements at least, and they become one register.
# So a function asks for nothing that could be missing.
guest:
    movabs rcx, PAGE
    cmp   dword ptr [r15 + rcx + DIRS], -100
    je    argument
    mov   rbx, [rip + FUNCTIONS]
    test  rbx, rbx
    jz    refuse
    xor   edi, edi
    call  bytes
    mov   r8, rsi
    mov   edx, ecx
1:  movzx ecx, byte ptr [rbx + 8]
    test  ecx, ecx
    jz    refuse                        # there is none with this name
    cmp   ecx, edx
    jne   2f
    lea   rdi, [rbx + 9]
    mov   rsi, r8
    repe  cmpsb
    je    3f
2:  add   rbx, 80
    jmp   1b
3:  sub   rsp, 48
    mov   r9, rsp                       # the registers it will get
    mov   edi, 1
guestvalue:
    movzx r8d, byte ptr [rbx + rdi + 3]
    movzx eax, byte ptr [rbp + rdi + 128]
    mov   edx, r8d
    and   edx, 15
    cmp   edx, 1
    ja    guestbytes
    cmp   eax, edx                      # nothing where nothing belongs, and a number where one does
    jne   unlike
    test  eax, eax
    jz    guestready
    mov   eax, r8d
    shr   eax, 4
    and   eax, 3
    mov   edx, 8
    mov   ecx, eax
    shl   edx, cl
    mov   ecx, 64
    sub   ecx, edx
    mov   rax, [rbp + rdi*8]
    mov   rdx, rax
    shl   rdx, cl
    test  r8d, 64
    jnz   1f
    shr   rdx, cl
    jmp   2f
1:  sar   rdx, cl
2:  cmp   rdx, rax                      # it needs more bits than the function looks at
    jne   beyond
    mov   [r9], rax
    add   r9, 8
    jmp   guestnext
guestbytes:
    cmp   eax, 2
    jne   unlike
    call  bytes
    mov   r10d, ecx
    test  r8d, 1
    jz    1f
    mov   eax, HEAP                     # an input or a part of the program does not change
    cmp   [rbp + rdi*8], eax
    jb    fixed
1:  mov   ecx, r8d
    shr   ecx, 4
    mov   eax, 1
    shl   eax, cl
    dec   eax
    mov   edx, esi
    or    edx, r10d
    test  edx, eax                      # whole elements, at a multiple of their size
    jnz   beyond
    mov   [r9], rsi
    add   r9, 8
    mov   eax, r10d
    shr   eax, cl
    test  r8d, 4
    jz    2f
    movzx edx, word ptr [rbx + rdi*2 + 70]
    cmp   eax, edx
    jb    beyond
    jmp   3f
2:  mov   [r9], rax
    add   r9, 8
3:
    # What is changed does not lie in another value.
    mov   edx, edi
2:  dec   edx
    jz    guestnext
    movzx eax, byte ptr [rbx + rdx + 3]
    test  al, 2
    jz    2b
    or    eax, r8d
    test  al, 1
    jz    2b
    mov   eax, [rbp + rdx*8]
    mov   ecx, [rbp + rdx*8 + 4]
    add   rcx, rax
    mov   r11d, [rbp + rdi*8]
    cmp   rcx, r11
    jbe   2b
    add   r11, r10
    cmp   rax, r11
    jae   2b
    jmp   beyond
guestnext:
    inc   edi
    cmp   edi, 3
    jbe   guestvalue
guestready:
    mov   eax, [rbx]
    call  outside
    movzx ecx, byte ptr [rbx + 7]       # 0 nothing, or 128 + how many bits do not count + 64 for a sign
    test  ecx, ecx
    jz    nothing
    shl   rax, cl
    test  cl, 64
    jz    1f
    sar   rax, cl
    jmp   number
1:  shr   rax, cl
    jmp   number
unlike:
    mov   eax, 32
    jmp   halt
beyond:
    mov   eax, 33
    jmp   halt
fixed:
    mov   eax, 41
    jmp   halt
# The function at place eax, with the six registers that lie on the stack. They are taken from there. It gets the stack of the cell,
# below what the program has there: up to 64 KiB, and 72 KiB more stay free for Windows, which keeps a cushion.
outside:
    pop   r12
    pop   rdi
    pop   rsi
    pop   rdx
    pop   rcx
    pop   r8
    pop   r9
    push  r12
    add   rax, [rip + FUNCTIONS]
    movabs r10, PAGE
    mov   r10, [r15 + r10 + SAVED]
    mov   r10, [r10 - 8]
    movabs r11, STACK + 0x22000
    add   r11, r15
    cmp   r10, r11
    jb    deep
    mov   [rip + WITHIN], r15
    mov   r12, rsp
    lea   rsp, [r10 - 128]
    and   rsp, -16
    call  rax
    mov   rsp, r12
    mov   qword ptr [rip + WITHIN], 0
    .irp  n, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15
    pxor  xmm\n, xmm\n
    .endr
    ret

# Argument edi is a name. Open its file for reading, writing or as a folder: edx 0, 1 or 2. Or for the command: 3 to write
# one that can be run if it is new, and 4 to look at one.
# ebx says which of the two directories limits it. The sign says whether that worked.
openfile:
    push  rdx
    call  bytes
    cmp   ecx, 4095
    ja    refuse
    mov   edx, ecx
    lea   rdi, [rip + NAME]
    rep   movsb
    mov   byte ptr [rdi], 0
    # A zero byte inside would hide what follows it.
    lea   rdi, [rip + NAME]
    mov   ecx, edx
    xor   eax, eax
    inc   ecx
    repne scasb
    test  ecx, ecx
    jnz   refuse
    pop   rdx
    movabs rax, PAGE
    add   rax, r15
    mov   edi, [rax + rbx*8 + DIRS]
    cmp   edi, -1
    je    refuse
    mov   esi, [rax + INSIDE]
    call  os_openfile                   # directory edi, limited if esi, for what in edx
    test  rax, rax
    ret
# Stop unless this is the command.
own:
    movabs rcx, PAGE
    cmp   dword ptr [r15 + rcx + DIRS], -100
    jne   refuse
    ret
# Close r12d, unless it is 0. Keeps rax and rcx.
shut:
    mov   edi, r12d
    test  edi, edi
    jz    1f
    push  rcx
    push  rax
    call  os_close
    pop   rax
    pop   rcx
1:  ret
# Write edx bytes at rsi to edi. Answers 1, or 0 if that fails.
writeall:
    test  edx, edx
    jz    1f
    push  rdx
    call  os_write
    pop   rdx
    test  rax, rax
    jle   2f
    add   rsi, rax
    sub   edx, eax
    jmp   writeall
1:  mov   eax, 1
    ret
2:  xor   eax, eax
    ret

WRONG:
    .ascii "humboldt has a mistake: the command itself stopped.\n"
WRONGEND:
.balign 2
TABLE:
    .word clock - _start, random - _start, log - _start, read - _start, write - _start, guest - _start, child - _start, start - _start
CHILD:
    .rept 5
    .word childinput - _start
    .endr
    .word childfile - _start, childfresh - _start, childstart - _start, childanswer - _start, childsteps - _start
    .word childoutput - _start, childstate - _start, childfolder - _start, childpart - _start, childlock - _start, childmark - _start
    .word childfunctions - _start, childcall - _start, childknows - _start
.balign 8
LIMITS: # of the command and the receiver
    .quad 0x40000000, 4000, 0x1ffffff0, 0x7fffffffffffffff, 0xff
.ifdef WINDOWS
.include "windows.s"
.else
.include "linux.s"
.endif
