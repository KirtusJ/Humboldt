# The gate: everything in the humboldt command that is not a received program.
# It maps memory, enters and leaves code, and carries out powers. Linux on x86-64.
#
# These lines describe the bytes. The bytes themselves are a data item of build.hb.
# Trusted: this code, and the receiver it asks before it enters any other code.
#
# A cell is 8 GiB of address space. Received code reaches less than 6 GiB of it from r15.
#   0          memory of the program. 0 values both sides use, 0x10000 frames,
#              0x1000000 program file, 0x10000000.. four inputs, 0x60000000 output, 0x80000000 heap
#   7 GiB      page of the gate: 0 its stack pointer, 8 powers granted, 16 steps, 24 end of output,
#              32 answer, 40 kind of answer, 48 how it ended: 0 returned, 1 stopped, 2 fault,
#              56 directory for reading files, or -1, 64 the same for writing, 72 whether names must stay in it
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
.set CELLS, 5
.set CODEMAX, 0x1000000
.globl _start
.text
_start:
    mov   rbp, rsp                      # argument count and arguments
    # Reserve all cells.
    xor   edi, edi
    movabs rsi, CELL * CELLS + 4096
    mov   r12, rdi
    call  reserve
    lea   r15, [rax + 4096]             # received code can reach 128 bytes before its cell, where nothing is
    mov   [rip + CELL0], r15
    mov   [rip + ARGS], rbp
    # Faults end the cell they happen in. The handler runs on a stack of its own.
    lea   rdi, [rip + ALT]
    xor   esi, esi
    mov   eax, 131                      # sigaltstack
    syscall
    lea   rbp, [rip + SIGNALS]
1:  movzx edi, byte ptr [rbp]
    inc   rbp
    test  edi, edi
    jz    2f
    lea   rsi, [rip + ACTION]
    xor   edx, edx
    mov   r10d, 8
    mov   eax, 13                       # rt_sigaction
    syscall
    jmp   1b
2:  # The gate's page, exits and stack of every cell.
    mov   ebp, CELLS
    mov   r12, r15
3:  call  furnish
    movabs rax, CELL
    add   r12, rax
    dec   ebp
    jnz   3b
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
    mov   dword ptr [r12 + rbx + 56], -100 # it names files as the user does
    mov   dword ptr [r12 + rbx + 64], -100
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
    cmp   dword ptr [rbx + 48], 0
    jne   die
    mov   edi, [rbx + 32]
    jmp   quit
die:
    mov   edi, 2
    lea   rsi, [rip + SORRY]
    mov   edx, OFFSET SORRYEND - SORRY
    mov   eax, 1
    syscall
    mov   edi, 70
quit:
    mov   eax, 231                      # exit_group
    syscall

# mmap(rdi, rsi) without access. MAP_FIXED if r12 is not 0.
reserve:
    mov   r10d, 0x4022
    test  r12, r12
    jz    1f
    or    r10d, 0x10
1:  xor   edx, edx
map:
    or    r8, -1
    xor   r9d, r9d
    mov   eax, 9                        # mmap
    syscall
    cmp   rax, -4096
    ja    die
    ret

# Make [r12 + rdi, + rsi) readable and writable. The end is rounded up.
open_:
    lea   rdx, [rdi + rsi + 4095]
    and   rdi, -4096
    sub   rdx, rdi
    and   rdx, -4096
    mov   rsi, rdx
    add   rdi, r12
    mov   edx, 3
protect:
    mov   eax, 10                       # mprotect
    syscall
    test  rax, rax
    jnz   die
    ret

furnish:
    movabs rdi, PAGE
    mov   esi, 4096
    call  open_
    movabs rdi, CODE
    mov   esi, 4096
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
    movabs rdi, PAGE
    or    dword ptr [r12 + rdi + 56], -1
    or    dword ptr [r12 + rdi + 64], -1
    movabs rdi, STACK
    mov   esi, 0x100000
    jmp   open_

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
# Parts come in pairs: code, and the program it was made from. Both go to cell r12.
settlepart:
    push  rax
    call  part
    call  settle
    pop   rax
    inc   eax
placepart:
    call  part
    mov   edi, 0x1000000
    jmp   place

# Copy ecx bytes from rsi to offset edi of cell r12, after making room.
place:
    push  rsi
    push  rcx
    push  rdi
    lea   esi, [rcx + 32]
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

# Put ecx bytes of code from rsi into cell r12.
settle:
    cmp   ecx, CODEMAX
    ja    die
    push  rcx
    push  rsi
    movabs rdi, CODE
    mov   esi, CODEMAX + 4096
    call  open_
    pop   rsi
    mov   rcx, [rsp]
    movabs rdi, CODE + 64
    add   rdi, r12
    rep   movsb
    pop   rsi
    movabs rdi, CODE
    add   rsi, 64 + 4095
    and   rsi, -4096
    add   rdi, r12
    mov   edx, 5
    jmp   protect

# Ask the receiver about ecx bytes at rsi. If it answers 1, they become the code of cell r12.
# The zero flag says whether that happened.
receive:
    push  r12
    push  rcx
    push  rsi
    mov   r12, [rip + CELL0]
    lea   rsi, [rip + LIMITS]
    call  prepare
    mov   rsi, [rsp]
    mov   rcx, [rsp + 8]
    xor   edi, edi
    call  input
    mov   eax, 1
    call  placepart
    call  enter
    movabs rbx, PAGE
    add   rbx, r12
    pop   rsi
    pop   rcx
    mov   esi, 0x10000000
    add   rsi, r12                      # what was checked, not what was given
    pop   r12
    cmp   dword ptr [rbx + 48], 0
    jne   1f
    cmp   qword ptr [rbx + 32], 1
    jne   1f
    call  settle
    xor   eax, eax
1:  ret

# Give cell r12 fresh memory. rsi: memory, depth, output, steps, powers, 8 bytes each.
prepare:
    push  rbx
    push  rsi
    mov   rdi, r12
    movabs rsi, PAGE
    call  reserve
    pop   rbx
    xor   edi, edi
    mov   esi, 0x1000
    call  open_
    mov   eax, HEAP
    mov   [r12], rax
    mov   ecx, [rbx]
    and   ecx, 0x7fffffff
    add   rax, rcx
    mov   [r12 + 8], rax
    mov   edi, HEAP
    lea   esi, [rcx + 32]
    call  open_
    movzx eax, word ptr [rbx + 8]
    imul  eax, eax, 216
    mov   esi, eax
    add   eax, 0x10080
    mov   [r12 + 32], rax
    mov   edi, 0x10000
    add   esi, 512
    call  open_
    mov   eax, OUT
    mov   [r12 + 16], rax
    mov   ecx, [rbx + 16]
    and   ecx, 0x1fffffff
    add   rax, rcx
    mov   [r12 + 24], rax
    movabs rdx, PAGE
    mov   [r12 + rdx + 24], rax
    mov   rax, [rbx + 24]
    mov   [r12 + rdx + 16], rax
    mov   rax, [rbx + 32]
    mov   [r12 + rdx + 8], rax
    mov   edi, OUT
    lea   esi, [rcx + 32]
    call  open_
    movabs rdx, PAGE
    lea   rbx, [r12 + rdx + 56]
    call  forget
    add   rbx, 8
    call  forget
    pop   rbx
    ret

# Close the directory at rbx.
forget:
    or    edi, -1
    xchg  edi, [rbx]
    test  edi, edi
    js    1f
    mov   eax, 3                        # close
    syscall
1:  ret

# Run the code of cell r12.
enter:
    push  rbx
    push  rbp
    push  r12
    push  r13
    push  r14
    push  r15
    mov   r15, r12
    movabs rdx, PAGE
    mov   [r15 + rdx], rsp
    mov   r14, [r15 + rdx + 16]
    movabs rsp, STACK + 0x100000
    add   rsp, r15
    movabs rax, CODE + 64
    add   rax, r15
    push  rax                           # the program must not learn where it is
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
    mov   [rdi + 16], r14
    mov   [rdi + 32], rax
    mov   [rdi + 40], rdx
    mov   [rdi + 48], rcx
    mov   rsp, [rdi]
    pop   r15
    pop   r14
    pop   r13
    pop   r12
    pop   rbp
    pop   rbx
    ret
fault:
    cld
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
    movabs rax, PAGE
    mov   eax, [r15 + rax + 8]
    mov   edx, edx                      # only 32 bits of it were looked at
    cmp   edx, 7
    ja    refuse
    bt    eax, edx
    jnc   refuse
    lea   rbp, [r15 + rbx + 88]        # arguments, and their kinds at +128
    movzx r8d, byte ptr [rbp + 128]
    xor   ecx, ecx
    xor   esi, esi
    cmp   r8d, 2
    jne   1f
    xor   edi, edi
    call  bytes
1:
    lea   rax, [rip + POWERS]
    movzx edx, word ptr [rax + rdx*2]
    lea   rax, [rip + _start]
    add   rax, rdx
    call  rax                           # answers rax, and its kind in edx
back:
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
    ret
# Stop the program: reason 39.
refuse:
    mov   eax, 39
halt:
    or    eax, r13d
    jmp   stopped
full:
    mov   eax, 37                       # too little memory
    jmp   halt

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

# Room for a new object. rdi: where it may go, rdx: how much fits.
room:
    mov   edi, [r15]
    mov   edx, [r15 + 8]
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
    sub   rsp, 16
    xor   edi, edi
    mov   rsi, rsp
    mov   eax, 228                      # clock_gettime
    syscall
    imul  rcx, [rsp], 1000
    mov   rax, [rsp + 8]
    xor   edx, edx
    mov   edi, 1000000
    div   rdi
    add   rax, rcx
    add   rsp, 16
    jmp   number
# 1: n random bytes
random:
    cmp   r8d, 1
    jne   refuse
    call  room
    mov   rsi, [rbp]
    cmp   rsi, rdx
    ja    full
    push  rsi
    xor   edx, edx
    mov   eax, 318                      # getrandom
    syscall
    pop   rcx
    cmp   rax, rcx
    jne   refuse
    jmp   object
# 2: a line of log to standard error
log:
    cmp   r8d, 2
    jne   refuse
    mov   edx, ecx
    mov   edi, 2
    call  writeall
    jmp   nothing
# 3: the content of a file by its name, or nil. For the command: what can be read now from input 0
read:
    xor   edi, edi
    cmp   r8d, 1
    jne   1f
    call  own
    jmp   2f
1:  call  name
    xor   edx, edx
    xor   r9d, r9d
    call  openfile
    js    nothing
    mov   edi, eax
2:  mov   r12d, edi
    call  room
    mov   rsi, rdi
    mov   r9, rdi
3:  mov   edi, r12d
    test  edx, edx
    jz    crowded
    xor   eax, eax                      # read
    syscall
    test  rax, rax
    js    5f
    jz    4f
    add   rsi, rax
    sub   edx, eax
    test  r12d, r12d
    jnz   3b
4:  mov   rcx, rsi
    sub   rcx, r9
    call  shut
    jmp   object
5:  call  shut                          # a folder, or a failure while reading
    jmp   nothing
# 4: write bytes to a file by its name, 1 or nil. For the command: to output 1 or 2
write:
    mov   edi, [rbp]
    cmp   r8d, 1
    jne   1f
    call  own
    dec   edi
    cmp   edi, 1
    ja    refuse
    inc   edi
    xor   r12d, r12d
    jmp   2f
1:  call  name
    mov   edx, 0x241                    # write only, create, truncate
    mov   r9d, 1
    call  openfile
    js    nothing
    mov   r12d, eax
2:  push  rdi
    mov   edi, 1
    call  bytes
    pop   rdi
    mov   edx, ecx
    test  r12d, r12d
    cmovnz edi, r12d
    call  writeall
    push  rax
    call  shut
    pop   rax
    jmp   number
# 5: argument n of the command, or nil
argument:
    mov   rdx, [rip + ARGS]
    mov   rax, [rbp]
    cmp   rax, [rdx]
    jae   nothing
    mov   rsi, [rdx + rax*8 + 8]
    or    ecx, -1
1:  inc   ecx
    cmp   byte ptr [rsi + rcx], 0
    jne   1b
    jmp   give
# 6: a program in the next cell. The first argument says what to do.
child:
    mov   eax, [rbp]
    movabs r12, CELL
    add   r12, r15
    mov   rdx, [rip + CELL0]
    movabs rcx, CELL * (CELLS - 1)
    add   rdx, rcx
    cmp   r15, rdx
    jae   refuse                        # no cell is left
    push  rax
    xor   ecx, ecx
    xor   esi, esi
    cmp   eax, 7
    ja    1f
    mov   edi, 1                        # the second argument, bytes
    cmp   byte ptr [rbp + 129], 1
    ja    0f
    cmp   eax, 7
    je    1f
0:  call  bytes
1:  pop   rax
    movabs rdx, PAGE
    add   rdx, r12
    mov   edi, eax
    cmp   eax, 4                        # 0 to 4: an input, or the kept state
    jbe   1f
    cmp   eax, 6
    jb    2f                            # 5: the program file
    je    3f                            # 6: fresh memory, with limits
    cmp   eax, 8
    jb    4f                            # 7: receive this code and run it. Or run a part of the archive, by its number.
                                        # Answers 0, 1 or 2 as above, or 3 if the code is not received
    je    5f                            # 8: its answer, or offset * 256 + reason
    cmp   eax, 10
    jb    6f                            # 9: the steps left
    je    7f                            # 10: its output
    cmp   eax, 12
    je    8f                            # 12: the directory for reading files, or, with 1 behind it, for writing. Names stay in it
    ja    9f                            # 13: a part of the archive
    mov   ecx, [r12 + 100]           # 11: its kept state
    movzx ecx, cl
    mov   esi, HEAP
    add   rsi, r12
    jmp   give
1:  cmp   ecx, 0x0fffffe0
    ja    full
    call  input
    jmp   nothing
2:  cmp   ecx, 0xffff
    ja    refuse
    mov   edi, 0x1000000
    call  place
    jmp   nothing
3:  cmp   ecx, 40
    jne   refuse
    mov   rax, [rsi + 32]
    movabs rdx, PAGE
    mov   rdx, [r15 + rdx + 8]
    not   rdx
    test  rax, rdx                      # nobody can grant a power it does not have
    jnz   refuse
    call  prepare
    jmp   nothing
4:  test  rsi, rsi
    jnz   1f
    cmp   byte ptr [rbp + 129], 0       # nil: the same code again
    je    2f
    mov   eax, [rbp + 8]
    call  settlepart
    jmp   2f
1:  cmp   ecx, CODEMAX
    ja    refuse
    call  receive
    mov   eax, 3
    jne   number
2:  # Its steps come out of those of the program that starts it.
    movabs rdx, PAGE
    add   rdx, r12
    mov   rax, [rdx + 16]
    cmp   rax, r14
    cmova rax, r14
    mov   [rdx + 16], rax
    push  rax
    call  enter
    movabs rdx, PAGE
    add   rdx, r12
    pop   rax
    sub   rax, [rdx + 16]
    sub   r14, rax
    mov   eax, [rdx + 48]
    jmp   number
5:  cmp   dword ptr [rdx + 48], 0
    mov   rax, [rdx + 32]
    jne   number
    cmp   dword ptr [rdx + 40], 1
    jne   nothing
    jmp   number
6:  mov   rax, [rdx + 16]
    jmp   number
8:  mov   edi, 1
    call  bytes
    mov   r8d, 2
    call  name
    mov   edx, 0x210000                 # O_PATH, O_DIRECTORY
    mov   r9d, [rbp + 16]
    and   r9d, 1
    call  openfile
    js    nothing
    movabs rdx, PAGE
    lea   rbx, [r12 + rdx + 56]
    mov   dword ptr [rbx + 16], 1
    lea   rbx, [rbx + r9*8]
    push  rax
    call  forget
    pop   rax
    mov   [rbx], eax
    mov   eax, 1
    jmp   number
9:  mov   eax, [rbp + 8]
    call  part
    jmp   give
7:  mov   ecx, [r12 + 16]
    cmp   rcx, [rdx + 24]
    ja    refuse
    mov   esi, OUT
    sub   ecx, esi
    jb    refuse
    add   rsi, r12
    jmp   give
# 7: start another command. First its words, each ended by a zero byte, then its input.
# Answers its output and one more byte, its exit status, or 128 and the signal that ended it.
start:
    cmp   r8d, 2
    jne   refuse
    cmp   ecx, 4000
    ja    refuse
    # The words become the arguments of env, which finds the command.
    lea   rdi, [rip + NAME]
    lea   rbx, [rip + WORDS]
    lea   rax, [rip + ENV + 9]
    mov   [rbx], rax
1:  add   rbx, 8
    mov   [rbx], rdi
2:  test  ecx, ecx
    jz    3f
    dec   ecx
    lodsb
    stosb
    test  al, al
    jnz   2b
    jmp   1b
3:  test  al, al                        # the last word may lack its zero byte
    jz    8f
    mov   byte ptr [rdi], 0
    add   rbx, 8
8:  mov   qword ptr [rbx], 0
    # The input goes to a file in memory, so nobody waits for anybody.
    lea   rdi, [rip + ENV + 12]
    mov   esi, 1
    mov   eax, 319                      # memfd_create
    syscall
    mov   r12d, eax
    mov   edi, 1
    call  bytes
    mov   edx, ecx
    mov   edi, r12d
    call  writeall
    mov   edi, r12d
    xor   esi, esi
    xor   edx, edx
    mov   eax, 8                        # lseek
    syscall
    push  rax
    mov   rdi, rsp
    mov   esi, 0x80000
    mov   eax, 293                      # pipe2
    syscall
    mov   eax, 57                       # fork
    syscall
    test  eax, eax
    jnz   4f
    mov   edi, r12d
    xor   esi, esi
    mov   eax, 33                       # dup2
    syscall
    mov   edi, [rsp + 4]
    mov   esi, 1
    mov   eax, 33
    syscall
    lea   rdi, [rip + ENV]
    lea   rsi, [rip + WORDS]
    mov   rdx, [rip + ARGS]
    mov   rax, [rdx]
    lea   rdx, [rdx + rax*8 + 16]
    mov   eax, 59                       # execve
    syscall
    mov   edi, 127
    jmp   quit
4:  mov   ebx, eax
    call  shut
    mov   r12d, [rsp + 4]
    call  shut
    pop   r12
    mov   r12d, r12d
    call  room
    mov   rsi, rdi
    mov   r9, rdi
5:  mov   edi, r12d
    test  edx, edx
    jz    crowded
    xor   eax, eax                      # read
    syscall
    test  rax, rax
    jle   6f
    add   rsi, rax
    sub   edx, eax
    jmp   5b
6:  call  shut
    push  rsi
    push  r9
    push  0
    mov   edi, ebx
    mov   rsi, rsp
    xor   edx, edx
    xor   r10d, r10d
    mov   eax, 61                       # wait4
    syscall
    pop   rax
    pop   r9
    pop   rcx
    mov   edx, eax
    and   edx, 127
    jz    7f
    or    dl, 128
    mov   ah, dl
7:  mov   [rcx], ah                     # there is room: every object has 32 bytes after the end of memory
    sub   ecx, r9d
    inc   ecx
    jmp   object
ENV:
    .asciz "/usr/bin/env"

# Copy a name to the gate's own memory and end it with a zero byte.
name:
    cmp   r8d, 2
    jne   refuse
    cmp   ecx, 4095
    ja    refuse
    lea   rdi, [rip + NAME]
    rep   movsb
    mov   byte ptr [rdi], 0
    ret
# Open the file with this name, edx says for what. Directory r9 limits where it can be.
openfile:
    movabs rax, PAGE
    add   rax, r15
    mov   edi, [rax + 56 + r9*8]
    test  edi, edi
    jns   1f
    cmp   edi, -100                     # AT_FDCWD: only the command has it
    jne   refuse
1:  or    edx, 0x80000                  # close on exec
    mov   r10d, edx
    and   r10d, 0x40
    neg   r10d
    and   r10d, 0x1b6                   # a new file: read and write for all, less what the user's mask takes
    lea   rsi, [rip + NAME]
    cmp   dword ptr [rax + 72], 0
    jne   2f
    mov   eax, 257                      # openat
    jmp   3f
    # The kernel itself keeps the name inside the directory. Linux 5.6 or later.
2:  push  10                            # RESOLVE_BENEATH, RESOLVE_NO_MAGICLINKS
    push  r10
    push  rdx
    mov   rdx, rsp
    mov   r10d, 24
    mov   eax, 437                      # openat2
    syscall
    add   rsp, 24
    test  rax, rax
    ret
3:  syscall
    test  rax, rax
    ret
# Stop unless this is the command.
own:
    movabs rax, PAGE
    cmp   dword ptr [r15 + rax + 56], -100
    jne   refuse
    ret
shut:
    mov   edi, r12d
    test  edi, edi
    jz    1f
    push  rcx
    mov   eax, 3                        # close
    syscall
    pop   rcx
1:  ret
# Write edx bytes at rsi to edi. Answers 1, or 0 if that fails.
writeall:
    test  edx, edx
    jz    1f
    mov   eax, 1                        # write
    syscall
    test  rax, rax
    jle   2f
    add   rsi, rax
    sub   edx, eax
    jmp   writeall
1:  mov   eax, 1
    ret
2:  xor   eax, eax
    ret

SORRY:
    .ascii "humboldt cannot run here. It needs Linux on x86-64 and reserves 40 GiB of address space, which it does not fill.\n"
SORRYEND:
POWERS:
    .word clock - _start, random - _start, log - _start, read - _start, write - _start, argument - _start, child - _start, start - _start
SIGNALS:
    .byte 4, 7, 8, 11, 0                # illegal instruction, bus error, arithmetic, protected memory
.balign 8
ACTION:
    .quad fault, 0x4c000000, restore, 0 # own stack, not blocked, restorer
restore:
    mov   eax, 15
    syscall
.balign 8
ALT:
    .quad ALTSTACK
    .quad 0
    .quad 65536
LIMITS: # of the command and the receiver
    .quad 0x40000000, 1000, 0x1ffffff0, 0x7fffffffffffffff, 0xff
ARCHIVE:
