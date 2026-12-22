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
    mov   eax, 318                      # getrandom. It gives at most 32 MiB at once
    syscall
    test  rax, rax
    jle   refuse
    add   rdi, rax
    sub   rsi, rax
    jmp   1b
2:  ret

os_openfile:
    lea   rax, [rip + FLAGS]
    mov   edx, [rax + rdx*4]
    mov   r10d, edx
    and   r10d, 0x40
    neg   r10d
    and   r10d, 0x1b6                   # a new file: read and write for all, less what the user's mask takes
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
# does not need from here on. With edi 1 it can still open files by name.
os_lock:
    mov   ebx, edi
    mov   edi, 38                       # PR_SET_NO_NEW_PRIVS
    mov   esi, 1
    xor   edx, edx
    xor   r10d, r10d
    xor   r8d, r8d
    mov   eax, 157                      # prctl
    syscall
    lea   rax, [rip + FILTER]
    mov   ecx, OFFSET (FILTEREND - FILTER) / 8
    test  ebx, ebx
    jnz   1f
    add   rax, 16
    sub   ecx, 2
1:  push  rax
    push  rcx
    mov   edi, 22                       # PR_SET_SECCOMP
    mov   esi, 2                        # SECCOMP_MODE_FILTER
    mov   rdx, rsp
    mov   eax, 157
    syscall
    add   rsp, 16
    ret
.balign 8
.macro op code yes no k
    .word \code
    .byte \yes, \no
    .long \k
.endm
FILTER:
    op 0x20 0 0 0                       # the number of the call
    op 0x15 13 0 257                    # openat. Without files by name the filter starts behind this
    op 0x20 0 0 4                       # the kind of processor
    op 0x15 0 12 0xc000003e
    op 0x20 0 0 0
    op 0x15 9 0 0                       # read
    op 0x15 8 0 1                       # write
    op 0x15 7 0 3                       # close
    op 0x15 6 0 9                       # mmap
    op 0x15 5 0 10                      # mprotect
    op 0x15 4 0 228                     # clock_gettime
    op 0x15 3 0 231                     # exit_group
    op 0x15 2 0 318                     # getrandom
    op 0x15 1 0 437                     # openat2
    op 0x15 0 1 15                      # rt_sigreturn
    op 0x06 0 0 0x7fff0000              # allowed
    op 0x06 0 0 0x80000000              # end the process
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
