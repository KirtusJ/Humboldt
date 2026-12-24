# The part of the gate for Linux.
SORRY:
    .ascii "humboldt cannot run here. It reserves 40 GiB of address space, which it does not fill, and something does not allow that.\n"
SORRYEND:

# Reserve rsi bytes of address space: rax. Faults end the cell they happen in. The handler has a stack of its own.
os_begin:
    xor   edi, edi
    mov   r10d, 0x4022                  # private, anonymous, no reserve
    call  map
    push  rax
    lea   rax, [rip + ALTSTACK]
    push  65536
    push  0
    push  rax
    mov   rdi, rsp
    xor   esi, esi
    mov   eax, 131                      # sigaltstack
    syscall
    lea   rax, [rip + restore]
    push  0
    push  rax
    push  0x4c000000                    # own stack, not blocked, restorer
    lea   rax, [rip + fault]
    push  rax
    lea   rbp, [rip + SIGNALS]
1:  movzx edi, byte ptr [rbp]
    inc   rbp
    test  edi, edi
    jz    2f
    mov   rsi, rsp
    xor   edx, edx
    mov   r10d, 8
    mov   eax, 13                       # rt_sigaction
    syscall
    jmp   1b
2:  add   rsp, 56
    pop   rax
    ret
SIGNALS:
    .byte 4, 7, 8, 11, 0                # illegal instruction, bus error, arithmetic, protected memory
restore:
    mov   eax, 15
    syscall

# Make [rdi, + rsi) empty and inaccessible.
os_clear:
    mov   r10d, 0x4032                  # the same, at this place
map:
    xor   edx, edx
    or    r8, -1
    xor   r9d, r9d
    mov   eax, 9                        # mmap
    syscall
    cmp   rax, -4096
    ja    lacking
    ret
# The end of memory for objects or output lies rcx behind offset edi of cell r12, and 32 bytes more can be touched.
later:
    lea   esi, [rcx + 32]
    jmp   open_
os_open:
    mov   edx, 3
protect:
    mov   eax, 10                       # mprotect
    syscall
    test  rax, rax
    jnz   lacking
    ret
os_code:
    mov   edx, 5
    jmp   protect

os_read:
    xor   eax, eax
    syscall
    ret
os_write:
    mov   eax, 1
    syscall
    ret
os_close:
    mov   eax, 3
    syscall
    ret
os_quit:
    mov   eax, 231                      # exit_group
    syscall

os_clock:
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
    ret
os_random:
1:  test  rsi, rsi
    jz    2f
    xor   edx, edx
    mov   eax, 318                      # getrandom. Older kernels give at most 32 MiB at once
    syscall
    test  rax, rax
    jle   refuse
    add   rdi, rax
    sub   rsi, rax
    jmp   1b
2:  ret

os_openfile:
    lea   rax, [rip + FLAGS]
    mov   r10d, [rax + rdx*4 + 20]      # the rights of a new file, less what the user's mask takes
    mov   edx, [rax + rdx*4]
    test  esi, esi
    lea   rsi, [rip + NAME]
    jnz   1f
    mov   eax, 257                      # openat
    syscall
    ret
    # The kernel itself keeps the name inside the directory. Linux 5.6 or later.
1:  push  10                            # RESOLVE_BENEATH, RESOLVE_NO_MAGICLINKS
    push  r10
    push  rdx
    mov   rdx, rsp
    mov   r10d, 24
    mov   eax, 437                      # openat2
    syscall
    add   rsp, 24
    ret
.balign 4
FLAGS:                                  # closed when another program starts, and:
    .long 0x80000, 0x80241, 0x290000    # read. Write, create, truncate. A path that is a directory
    .long 0x80241, 0x80900              # the second again. Read, and wait for nobody
    .long 0, 0x1b6, 0, 0x1ff, 0         # read and write for all, or run too

# The open file r12d becomes executable. eax is 0 if that fails. Devices and pipes stay as they are.
os_mark:
    sub   rsp, 144
    mov   edi, r12d
    mov   rsi, rsp
    mov   eax, 5                        # fstat
    syscall
    mov   esi, [rsp + 24]               # its kind and its rights
    add   rsp, 144
    test  eax, eax
    jnz   2f
    mov   eax, esi
    and   eax, 0xf000
    cmp   eax, 0x8000                   # an ordinary file
    jne   1f
    mov   eax, esi
    and   eax, 0x124                    # those who may read it, and its owner
    shr   eax, 2
    or    eax, 0x40
    or    eax, esi
    cmp   eax, esi                      # nothing to change
    je    1f
    and   eax, 0x1ff                    # it runs as whoever starts it
    mov   esi, eax
    mov   edi, r12d
    mov   eax, 91                       # fchmod
    syscall
    test  eax, eax
    jnz   2f
1:  mov   eax, 1
    ret
2:  xor   eax, eax
    ret

# 5: argument n of the command, or nil
argument:
    call  own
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

# A second wall, in case the first has a hole: the kernel ends this process if it asks for anything the gate
# does not need from here on. If it is asked for 0 it can open no more files. With 1 only those in the two folders of
# the cell at rbx, and in the folders named by the bytes behind it. If the wall cannot be built, the command stops.
os_lock:
    mov   edi, 38                       # PR_SET_NO_NEW_PRIVS
    mov   esi, 1
    call  prctl
    test  eax, eax
    jnz   refuse
    # If the kernel ends it, no copy of its memory goes to a file or, with a limit of exactly 1, to another program.
    push  1
    push  1
    mov   edi, 4                        # RLIMIT_CORE
    mov   rsi, rsp
    mov   eax, 160                      # setrlimit
    syscall
    add   rsp, 16
    test  eax, eax
    jz    1f
    mov   edi, 4                        # PR_SET_DUMPABLE, where the limit cannot be changed
    xor   esi, esi
    call  prctl
1:  cmp   dword ptr [rbp + 8], 0
    je    filter
    # Landlock keeps every file outside the folders closed, whatever name is asked for. Its first version has 13
    # rights, and the third adds the right to empty a file.
    xor   edi, edi
    xor   esi, esi
    mov   edx, 1
    mov   eax, 444                      # landlock_create_ruleset, here only for its version
    syscall
    mov   r12d, 0x1fff
    cmp   eax, 3
    jl    1f
    or    r12d, 0x4000
1:  push  r12
    mov   rdi, rsp
    mov   esi, 8
    xor   edx, edx
    mov   eax, 444
    syscall
    pop   rcx
    test  eax, eax
    js    filter                        # a kernel without it
    push  rax
    mov   ecx, [rbx + DIRS]
    mov   edx, 4                        # read a file
    call  rule
    mov   ecx, [rbx + DIRS + 8]
    mov   edx, 0x4102                   # write, create and empty one
    call  rule
    # The folders named
    mov   edi, 2
    call  bytes
    mov   ebx, ecx
2:  test  ebx, ebx
    jz    4f
    lea   rdi, [rip + NAME]
    lea   rdx, [rdi + 4095]
3:  lodsb
    stosb
    cmp   rdi, rdx                      # as long as a name can be
    ja    refuse
    dec   ebx
    jz    5f
    test  al, al
    jnz   3b
5:  mov   byte ptr [rdi], 0
    push  rsi
    mov   edi, -100
    lea   rsi, [rip + NAME]
    mov   edx, 0x290000
    mov   eax, 257                      # openat
    syscall
    mov   ecx, eax
    push  rax
    mov   edx, 0x4106
    mov   eax, [rsp + 16]
    call  rule1
    pop   rdi
    test  edi, edi
    js    6f
    call  os_close
6:  pop   rsi
    jmp   2b
4:  mov   edi, [rsp]
    xor   esi, esi
    mov   eax, 446                      # landlock_restrict_self
    syscall
    test  eax, eax
    jnz   refuse
    pop   rdi
    call  os_close
filter:
    sub   rsp, FILTEREND - FILTER
    mov   rdi, rsp
    lea   rsi, [rip + FILTER]
    mov   ecx, OFFSET (FILTEREND - FILTER) / 4
    rep   movsd
    cmp   [rbp + 8], ecx
    jne   1f
    mov   [rsp + BYNAME - FILTER + 4], ecx       # neither of the two that open files. 0 is read
    mov   [rsp + BYNAME - FILTER + 12], ecx
1:  mov   rax, rsp
    push  rax
    push  OFFSET (FILTEREND - FILTER) / 8
    mov   edi, 22                       # PR_SET_SECCOMP
    mov   esi, 2                        # SECCOMP_MODE_FILTER
    mov   rdx, rsp
    call  prctl2
    test  eax, eax
    jnz   refuse
    add   rsp, FILTEREND - FILTER + 16
    ret
prctl:
    xor   edx, edx
prctl2:
    xor   r10d, r10d
    xor   r8d, r8d
    mov   eax, 157
    syscall
    ret
# Files in the folder ecx, if there is one, may be used for edx, as far as this kernel knows these rights (r12).
# The set of rules is on the stack, or in eax.
rule:
    mov   eax, [rsp + 8]
rule1:
    test  ecx, ecx
    jle   1f
    and   edx, r12d
    push  rcx
    push  rdx
    mov   edi, eax
    mov   esi, 1                        # LANDLOCK_RULE_PATH_BENEATH
    mov   rdx, rsp
    xor   r10d, r10d
    mov   eax, 445                      # landlock_add_rule
    syscall
    add   rsp, 16
    test  eax, eax
    jnz   refuse
1:  ret
.balign 4
.macro op code yes no k
    .word \code
    .byte \yes, \no
    .long \k
.endm
FILTER:
    op 0x20 0 0 4                       # the kind of processor
    op 0x15 0 13 0xc000003e
    op 0x20 0 0 0                       # the number of the call
    op 0x15 12 0 9                      # mmap
    op 0x15 11 0 10                     # mprotect
    op 0x15 8 0 0                       # read
    op 0x15 7 0 1                       # write
    op 0x15 6 0 3                       # close
    op 0x15 5 0 228                     # clock_gettime
    op 0x15 4 0 231                     # exit_group
    op 0x15 3 0 318                     # getrandom
BYNAME:
    op 0x15 2 0 257                     # openat
    op 0x15 1 0 437                     # openat2
    op 0x15 0 1 15                      # rt_sigreturn
    op 0x06 0 0 0x7fff0000              # allowed
    op 0x06 0 0 0x80000000              # end the process
    op 0x20 0 0 32                      # what the memory shall be for
    op 0x54 0 0 6                       # to write and to run at once
    op 0x15 0 1 6
    op 0x06 0 0 0x80000000
    op 0x06 0 0 0x7fff0000
FILTEREND:

# 7: start another command. First its words, each ended by a zero byte, then its input.
# Answers its output and one more byte, its exit status, or 128 and the signal that ended it.
start:
    mov   edi, 1
    call  bytes
    xor   edi, edi
    call  bytes
    cmp   ecx, 4000
    ja    refuse
    test  ecx, ecx
    jz    refuse                        # no command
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
    jz    4f
    mov   byte ptr [rdi], 0
    add   rbx, 8
4:  mov   qword ptr [rbx], 0
    # The input goes to a file in memory, so nobody waits for anybody.
    lea   rdi, [rip + ENV + 12]
    mov   esi, 1
    mov   eax, 319                      # memfd_create
    syscall
    test  eax, eax
    js    refuse
    mov   r12d, eax
    mov   edi, 1
    call  bytes
    mov   edx, ecx
    mov   edi, r12d
    call  writeall
    test  eax, eax
    jz    crowded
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
    test  eax, eax
    js    9f
    mov   eax, 57                       # fork
    syscall
    test  eax, eax
    js    8f
    jnz   5f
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
    jmp   os_quit
8:  # no other process can be made
    push  r12
    mov   r12d, [rsp + 8]
    call  shut
    mov   r12d, [rsp + 12]
    call  shut
    pop   r12
9:  pop   rax
    call  shut
    jmp   refuse
5:  mov   ebx, eax
    call  shut
    mov   r12d, [rsp + 4]
    call  shut
    pop   r12
    mov   r12d, r12d
    call  room
    mov   rsi, rdi
    mov   rbp, rdi
6:  mov   edi, r12d
    test  edx, edx
    jz    7f
    call  os_read
    test  rax, rax
    jle   7f
    add   rsi, rax
    sub   edx, eax
    jmp   6b
7:  # It ends, or can write no more. Either way it is waited for.
    call  shut
    push  rdx
    push  rsi
    push  0
    mov   edi, ebx
    mov   rsi, rsp
    xor   edx, edx
    xor   r10d, r10d
    mov   eax, 61                       # wait4
    syscall
    pop   rax
    pop   rcx
    pop   rdx
    test  edx, edx
    jz    full
    mov   edx, eax
    and   edx, 127
    jz    1f
    or    dl, 128
    mov   ah, dl
1:  mov   [rcx], ah
    sub   ecx, ebp
    inc   ecx
    jmp   object
ENV:
    .asciz "/usr/bin/env"
    .balign 4
