# The gate of Humboldt OS: all code that runs with the rights of the processor. x86-64, started by UEFI.
# It starts the machine, gives each program its own memory, switches between programs, and carries out what the kernel
# asks for. The kernel is a Humboldt program itself, in cell 0. No program is entered before the receiver has judged it.
.intel_syntax noprefix

# ---- Addresses
.set BASE,   0x200000000                # where a program finds its memory. Every program has its own there
.set FILE,   0x1000000
.set INPUT,  0x10000000
.set OUT,    0x60000000
.set HEAP,   0x80000000
.set CODE,   0x1c0010000                # its machine code, 64 bytes behind this
.set STACK,  0x1e0000000                # below BASE + 7.5 GiB + 1 MiB
.set STACKTOP, STACK + 0x100000
.set DM,     0xffff800000000000         # all physical memory
.set HIGH,   0xffffffff80000000         # the gate
.set APIC,   0xffffffffc0000000
.set CELLS,  64
.set JUDGE,  63                         # the cell of the receiver
.set AUTO,   0x10000000                 # so much memory cells 0 and 63 get without asking
.set VECTORS, 96                        # 32 of the processor, then timer, devices, and one for nothing
.set TIMER,  32
.set NOTHING_, 95

# ---- What the gate knows about a cell: 1024 bytes
.set RAX_, 0
.set RBX_, 8
.set RCX_, 16
.set RDX_, 24
.set RSI_, 32
.set RDI_, 40
.set RBP_, 48
.set R8_, 56
.set R9_, 64
.set R10_, 72
.set R11_, 80
.set R12_, 88
.set R13_, 96
.set R14_, 104
.set R15_, 112
.set RIP_, 120
.set FLAGS_, 128
.set RSP_, 136
.set CR3_, 144
.set PDPT_, 152                         # its page tables begin here. 0: there is no such cell
.set VECTOR_, 512                       # vector registers

# ---- Page table bits
.set P, 1
.set W, 2
.set U, 4
.set UC, 0x18
.set WC, 0x80
.set LENT, 0x200                        # the page belongs to somebody else
.set NX, 1 << 63

.macro big reg, value
    movabs \reg, \value
.endm

.text
.globl _start
# ---- UEFI: rcx is this program, rdx the table of the system. All calls until `leave_uefi` follow its convention.
_start:
    push  rbx
    push  rbp
    push  rsi
    push  rdi
    push  r12
    push  r13
    push  r14
    push  r15
    sub   rsp, 72
    mov   [rip + IMAGE], rcx
    mov   r15, rdx                      # system table
    mov   r14, [rdx + 96]               # boot services
    mov   rax, [rdx + 88]
    mov   [rip + RUNTIME], rax
    lea   rax, [rip + _start]
    sub   rax, OFFSET _start
    mov   [rip + WHERE], rax            # where this code lies
    # no watchdog
    xor   ecx, ecx
    xor   edx, edx
    xor   r8d, r8d
    xor   r9d, r9d
    call  [r14 + 256]
    # The picture
    lea   rcx, [rip + GOPID]
    xor   edx, edx
    lea   r8, [rsp + 40]
    call  [r14 + 320]                   # LocateProtocol
    test  rax, rax
    jnz   nopicture
    mov   r12, [rsp + 40]
    call  choose
nopicture:
    # The tables of ACPI
    mov   rcx, [r15 + 104]
    mov   rdx, [r15 + 112]
1:  test  rcx, rcx
    jz    2f
    mov   rax, [rdx]
    cmp   rax, [rip + ACPIID]
    jne   3f
    mov   rax, [rdx + 8]
    cmp   rax, [rip + ACPIID + 8]
    jne   3f
    mov   rax, [rdx + 16]
    mov   [rip + INFO + 8 * 4], rax
3:  add   rdx, 24
    dec   rcx
    jmp   1b
2:  # How fast is the clock of the processor? UEFI knows how long 50 ms are.
    rdtsc
    shl   rdx, 32
    or    rax, rdx
    mov   rbx, rax
    mov   ecx, 50000
    call  [r14 + 248]                   # Stall
    rdtsc
    shl   rdx, 32
    or    rax, rdx
    sub   rax, rbx
    mov   ecx, 20
    mul   rcx
    mov   [rip + INFO + 8 * 7], rax     # ticks in a second
    mov   rcx, rax
    # factor = 2^32 * 10^9 / ticks
    mov   rdx, 1000000000
    mov   rax, rdx
    shl   rax, 32
    shr   rdx, 32
    div   rcx
    mov   [rip + FACTOR], rax
    # The map of memory, and goodbye. The map can change until the very end, so this is tried again if it did.
    mov   ebx, 8
4:  lea   rcx, [rip + MAPSIZE]
    mov   qword ptr [rcx], OFFSET MAPEND - MAP
    lea   rdx, [rip + MAP]
    lea   r8, [rip + MAPKEY]
    lea   r9, [rip + MAPITEM]
    lea   rax, [rip + MAPVERSION]
    mov   [rsp + 32], rax
    call  [r14 + 56]                    # GetMemoryMap
    test  rax, rax
    jnz   dead
    mov   rcx, [rip + IMAGE]
    mov   rdx, [rip + MAPKEY]
    call  [r14 + 232]                   # ExitBootServices
    test  rax, rax
    jz    leave_uefi
    dec   ebx
    jnz   4b
dead:
    cli
    hlt
    jmp   dead

# Choose how the screen is set. r12: the graphics protocol. The present mode is right on most machines. A small one is
# replaced by the largest that has at most 1920 x 1200.
choose:
    push  rbx
    push  rbp
    push  rsi
    push  rdi
    sub   rsp, 56
    mov   rbp, [r12 + 24]               # mode
    mov   rax, [rbp + 8]
    cmp   dword ptr [rax + 4], 1024
    jb    1f
    cmp   dword ptr [rax + 12], 1
    jbe   8f
1:  xor   ebx, ebx                      # mode by mode
    xor   esi, esi                      # the most points so far
    or    edi, -1
2:  cmp   ebx, [rbp]
    jae   5f
    mov   rcx, r12
    mov   edx, ebx
    lea   r8, [rsp + 40]
    lea   r9, [rsp + 48]
    call  [r12]                         # QueryMode
    test  rax, rax
    jnz   4f
    mov   rcx, [rsp + 48]
    cmp   dword ptr [rcx + 12], 1
    ja    4f
    mov   eax, [rcx + 4]
    mov   edx, [rcx + 8]
    cmp   eax, 1920
    ja    4f
    cmp   edx, 1200
    ja    4f
    imul  eax, edx
    cmp   eax, esi
    jbe   4f
    mov   esi, eax
    mov   edi, ebx
4:  inc   ebx
    jmp   2b
5:  cmp   edi, -1
    je    8f
    mov   rcx, r12
    mov   edx, edi
    call  [r12 + 8]                     # SetMode
8:  mov   rbp, [r12 + 24]
    mov   rax, [rbp + 8]
    mov   rdx, [rbp + 24]
    mov   [rip + INFO], rdx             # where the picture lies
    mov   edx, [rax + 4]
    mov   ecx, [rax + 8]
    shl   rcx, 32
    or    rdx, rcx
    mov   [rip + INFO + 8], rdx         # width, height
    mov   edx, [rax + 32]
    mov   ecx, [rax + 12]
    shl   rcx, 32
    or    rdx, rcx
    mov   [rip + INFO + 16], rdx        # points in a line, 1 if blue comes first
    mov   rdx, [rbp + 32]
    mov   [rip + INFO + 24], rdx        # size
    add   rsp, 56
    pop   rdi
    pop   rsi
    pop   rbp
    pop   rbx
    ret

# ---- The machine is ours
leave_uefi:
    cli
    cld
    lea   rsp, [rip + STACKEND]
    # Free memory: what the map calls free, and what only UEFI needed until now, above 1 MiB.
    lea   rsi, [rip + MAP]
    mov   r8, rsi
    add   r8, [rip + MAPSIZE]
    lea   rdi, [rip + RANGES]
    xor   r9d, r9d                      # the highest address
    xor   r10d, r10d                    # free pages
1:  cmp   rsi, r8
    jae   5f
    mov   eax, [rsi]
    mov   rbx, [rsi + 8]                # start
    mov   rcx, [rsi + 24]               # pages
    mov   rdx, rcx
    shl   rdx, 12
    add   rdx, rbx                      # end
    cmp   eax, 7
    je    2f
    cmp   eax, 3
    je    2f
    cmp   eax, 4
    je    2f
    cmp   eax, 1
    jb    4f
    cmp   eax, 10
    ja    4f
    cmp   rdx, r9                       # used, but it is memory
    cmova r9, rdx
    jmp   4f
2:  cmp   rdx, r9
    cmova r9, rdx
    mov   eax, 0x100000
    cmp   rbx, rax
    cmovb rbx, rax
    cmp   rbx, rdx
    jae   4f
    lea   rax, [rip + RANGESEND]
    cmp   rdi, rax
    jae   4f
    mov   [rdi], rbx
    mov   [rdi + 8], rdx
    add   rdi, 16
    sub   rdx, rbx
    shr   rdx, 12
    add   r10, rdx
4:  add   rsi, [rip + MAPITEM]
    jmp   1b
5:  mov   [rip + INFO + 8 * 5], r10     # free pages now
    mov   [rip + INFO + 8 * 6], r10     # and at the start
    # 32 MiB in one piece for devices, from the largest range below 4 GiB
    lea   rsi, [rip + RANGES]
    xor   ebx, ebx
    xor   ecx, ecx
6:  mov   rax, [rsi + 8]
    test  rax, rax
    jz    8f
    mov   rdx, rax
    shr   rdx, 32
    jnz   7f
    mov   rdx, rax
    sub   rdx, [rsi]
    cmp   rdx, rcx
    jbe   7f
    mov   rcx, rdx
    mov   rbx, rsi
7:  add   rsi, 16
    jmp   6b
8:  cmp   rcx, 0x3000000
    jb    dead
    sub   qword ptr [rbx + 8], 0x2000000
    mov   rax, [rbx + 8]
    mov   [rip + INFO + 8 * 8], rax     # where those 32 MiB lie
    mov   qword ptr [rip + INFO + 8 * 9], 0x2000000
    sub   qword ptr [rip + INFO + 8 * 5], 0x2000

    # ---- Page tables. Until they are in use, physical addresses are the addresses.
    call  early                         # the table all others share their upper half with
    mov   [rip + MASTER], rax
    mov   r12, rax
    call  early
    mov   r13, rax                      # all memory
    or    rax, P + W
    mov   [r12], rax                    # as UEFI sees it, for the call that switches off
    big   rcx, NX
    or    rax, rcx
    mov   [r12 + 256 * 8], rax
    mov   eax, 0x80000001
    cpuid
    mov   r11d, edx
    shr   r9, 30
    inc   r9                            # GiB
    mov   eax, 0x100
    cmp   r9, rax
    cmova r9, rax
    cmp   r9, 4
    jae   1f
    mov   r9d, 4
1:  xor   ebx, ebx
2:  mov   rax, rbx
    shl   rax, 30
    test  r11d, 1 << 26                 # pages of 1 GiB
    jz    3f
    or    rax, P + W + 0x80
    jmp   5f
3:  mov   rsi, rax
    call  early
    mov   rdi, rax
    or    rsi, P + W + 0x80
    xor   ecx, ecx
4:  mov   [rdi + rcx * 8], rsi
    add   rsi, 0x200000
    inc   ecx
    cmp   ecx, 512
    jb    4b
    or    rax, P + W
5:  mov   [r13 + rbx * 8], rax
    inc   ebx
    cmp   rbx, r9
    jb    2b
    # The gate: code that cannot change, and data that cannot run
    call  early
    mov   rbp, rax
    or    rax, P + W
    mov   [r12 + 511 * 8], rax
    call  early
    mov   rbx, rax
    or    rax, P + W
    mov   [rbp + 510 * 8], rax
    call  early
    mov   rdi, rax
    or    rax, P + W
    mov   [rbx], rax
    mov   rsi, [rip + WHERE]
    xor   ecx, ecx
    big   r8, NX
6:  mov   rax, rsi
    or    rax, P
    mov   edx, OFFSET DATABASE
    shr   edx, 12
    cmp   ecx, edx
    jb    7f
    or    rax, W
    or    rax, r8
7:  mov   [rdi + rcx * 8], rax
    add   rsi, 4096
    inc   ecx
    mov   edx, OFFSET DATAEND + 4095
    shr   edx, 12
    cmp   ecx, edx
    jb    6b
    # The local interrupt controller
    call  early
    mov   rbx, rax
    or    rax, P + W
    mov   [rbp + 511 * 8], rax
    call  early
    mov   rdi, rax
    or    rax, P + W
    mov   [rbx], rax
    mov   ecx, 0x1b
    rdmsr
    mov   [rip + APICBASE], eax
    and   eax, 0xfffff000
    big   rcx, NX+P+W+UC
    or    rax, rcx
    mov   [rdi], rax
    # Kinds of memory: number 4 is for pictures
    mov   ecx, 0x277
    mov   eax, 0x00070406
    mov   edx, 0x00070401
    wrmsr
    mov   ecx, 0xc0000080
    rdmsr
    or    eax, 0x801                    # syscall, and pages that cannot run
    wrmsr
    mov   cr3, r12
    mov   rax, cr0
    and   eax, ~0x6000000c              # caches on, no emulation of the numeric unit
    or    eax, 0x10022                  # write protection counts for the gate too
    mov   cr0, rax
    mov   rax, cr4
    and   eax, ~0x20080                 # no page is global here, and no numbers for page tables
    or    eax, 0x600
    mov   cr4, rax
    mov   eax, 7
    xor   ecx, ecx
    cpuid
    and   ecx, 1 << 2
    shl   ecx, 9                        # programs cannot ask where the gate's tables are
    and   ebx, 1 << 7
    shl   ebx, 13                       # the gate never runs code of a program with its own rights
    mov   rax, cr4
    or    eax, ecx
    or    eax, ebx
    mov   cr4, rax
    mov   eax, 1
    cpuid
    mov   [rip + FEATURES], ecx
    shr   ebx, 24
    mov   [rip + INFO + 8 * 10], rbx    # number of this processor
    big   rax, HIGH
    sub   rax, [rip + WHERE]
    lea   rsp, [rip + STACKEND]
    add   rsp, rax
    lea   rcx, [rip + upstairs]
    add   rcx, rax
    jmp   rcx
# A page with zeros, before there is anything else: its physical address.
early:
    push  rdi
    push  rcx
    lea   rdi, [rip + RANGES]
1:  mov   rax, [rdi]
    cmp   rax, [rdi + 8]
    jb    2f
    add   rdi, 16
    jmp   1b
2:  add   qword ptr [rdi], 4096
    dec   qword ptr [rip + INFO + 8 * 5]
    push  rax
    mov   rdi, rax
    xor   eax, eax
    mov   ecx, 512
    rep   stosq
    pop   rax
    pop   rcx
    pop   rdi
    ret

upstairs:
    # Segments. The processor insists on them.
    lea   rax, [rip + TSS]
    mov   edx, eax
    shl   rdx, 16
    lea   rcx, [rip + GDT]
    big   rbx, 0xffffff0000
    and   rdx, rbx
    mov   ebx, eax
    shr   ebx, 24
    shl   rbx, 56
    or    rdx, rbx
    big   rbx, 0x0000890000000067
    or    rdx, rbx
    mov   [rcx + 0x28], rdx
    shr   rax, 32
    mov   [rcx + 0x30], rax
    lea   rax, [rip + GDTR]
    mov   [rax + 2], rcx
    lgdt  [rax]
    lea   rax, [rip + 1f]
    push  8
    push  rax
    retfq
1:  mov   eax, 0x10
    mov   ds, eax
    mov   es, eax
    mov   ss, eax
    xor   eax, eax
    mov   fs, eax
    mov   gs, eax
    lea   rax, [rip + STACKEND]
    mov   [rip + TSS + 4], rax
    lea   rax, [rip + LASTSTACK]
    mov   [rip + TSS + 36], rax
    mov   eax, 0x28
    ltr   ax
    # Where interrupts and mistakes go
    lea   rdi, [rip + IDT]
    lea   rsi, [rip + VECTOR0]
    xor   ecx, ecx
2:  mov   rax, rsi
    mov   [rdi], ax
    mov   word ptr [rdi + 2], 8
    mov   edx, 0x8e00
    cmp   ecx, 2
    je    3f
    cmp   ecx, 8
    je    3f
    cmp   ecx, 18
    jne   4f
3:  mov   edx, 0x8e01                   # these three have a stack of their own
4:  mov   [rdi + 4], dx
    shr   rax, 16
    mov   [rdi + 6], ax
    shr   rax, 16
    mov   [rdi + 8], eax
    mov   dword ptr [rdi + 12], 0
    add   rdi, 16
    add   rsi, 16
    inc   ecx
    cmp   ecx, VECTORS
    jb    2b
    lea   rcx, [rip + IDT]
    lea   rax, [rip + IDTR]
    mov   [rax + 2], rcx
    lidt  [rax]
    # Programs come in by syscall
    mov   ecx, 0xc0000081
    xor   eax, eax
    mov   edx, 0x00100008
    wrmsr
    mov   ecx, 0xc0000082
    lea   rax, [rip + entry]
    mov   rdx, rax
    shr   rdx, 32
    wrmsr
    mov   ecx, 0xc0000084
    mov   eax, 0x47700                  # no interrupts, no traps, forward
    xor   edx, edx
    wrmsr
    fninit
    lea   rax, [rip + PLAIN]
    fxsave [rax]
    # The old interrupt controllers are silent
    mov   al, 0x11
    out   0x20, al
    out   0xa0, al
    mov   al, 0x50
    out   0x21, al
    mov   al, 0x58
    out   0xa1, al
    mov   al, 4
    out   0x21, al
    mov   al, 2
    out   0xa1, al
    mov   al, 1
    out   0x21, al
    out   0xa1, al
    mov   al, 0xff
    out   0x21, al
    out   0xa1, al
    # A serial line, for those who listen
    lea   rsi, [rip + SERIAL]
    mov   ecx, 7
5:  movzx edx, byte ptr [rsi]
    add   edx, 0x3f8
    mov   al, [rsi + 1]
    out   dx, al
    add   rsi, 2
    dec   ecx
    jnz   5b
    # The timer: how many of its ticks are 10 ms?
    mov   eax, [rip + APICBASE]
    or    eax, 0x800
    xor   edx, edx
    mov   ecx, 0x1b
    wrmsr
    mov   ecx, 0xf0
    mov   eax, 0x100 + NOTHING_
    call  apic
    mov   ecx, 0x80
    xor   eax, eax
    call  apic
    mov   ecx, 0x3e0
    mov   eax, 3                        # every 16th
    call  apic
    mov   ecx, 0x320
    mov   eax, 0x10000 + TIMER
    call  apic
    call  now
    mov   rbx, rax
    mov   ecx, 0x380
    or    eax, -1
    call  apic
6:  call  now
    sub   rax, rbx
    cmp   rax, 10000000
    jb    6b
    mov   rbx, rax
    mov   ecx, 0x390
    call  apicread
    not   eax
    shl   rax, 32
    xor   edx, edx
    div   rbx
    mov   [rip + TICKS], rax            # ticks in a nanosecond, times 2^32
    mov   ecx, 0x380
    xor   eax, eax
    call  apic
    mov   ecx, 0x320
    mov   eax, TIMER
    call  apic
    lea   rsi, [rip + HELLO]
    call  say
    # What this file carries: a number of parts, and each with its length
    lea   rax, [rip + DATAEND + 4095]
    and   rax, -4096
    big   rcx, HIGH
    sub   rax, rcx
    add   rax, [rip + WHERE]
    big   rcx, DM
    add   rax, rcx
    mov   [rip + PARCEL], rax
    # The kernel can read the parcel: it is its input.
    xor   edi, edi
    call  newcell
    mov   edi, 0
    call  part                          # part 0 says how long all of it is
    mov   r12d, [rsi]
    mov   r13, [rip + PARCEL]
    big   rax, DM
    sub   r13, rax
    xor   edi, edi
    call  cell
    mov   r14d, INPUT
    xor   ebx, ebx
7:  mov   rsi, r14
    mov   edx, 1
    call  walk
    lea   rcx, [r13 + rbx + P + U + LENT]
    big   rdx, NX
    or    rcx, rdx
    mov   [rax], rcx
    add   r14, 4096
    add   rbx, 4096
    cmp   rbx, r12
    jb    7b
    mov   eax, r12d
    shl   rax, 32
    or    rax, INPUT
    mov   [rip + KERNELVALUES + 64], rax
    # The receiver comes with the gate and is not received again.
    mov   edi, JUDGE
    call  newcell
    mov   edi, 1
    call  placed
    call  bring
    mov   edi, JUDGE
    call  cell
    call  seal
    mov   edi, 2
    call  placed
    mov   edi, JUDGE
    mov   edx, FILE
    call  ship
    # The kernel: part 3 is its program, part 4 its machine code
    mov   edi, 3
    call  placed
    xor   edi, edi
    mov   edx, FILE
    call  ship
    mov   edi, 4
    call  placed
    call  bring
    mov   edi, JUDGE
    jmp   resume
# It was judged.
booted:
    cmp   byte ptr [rip + VERDICT], 1
    lea   rsi, [rip + NOKERNEL]
    jne   panic
    mov   byte ptr [rip + KERNEL], 1
    xor   edi, edi
    call  cell
    call  seal
    lea   rsi, [rip + KERNELVALUES]
    mov   byte ptr [rsi + 104], 2
    mov   ecx, 128
    xor   edi, edi
    xor   edx, edx
    call  deliver
    xor   edi, edi
    big   rax, 0x3fffffffffffffff
    call  begin
    xor   edi, edi
    jmp   resume
# Where part edi is in the memory of the kernel: rsi, and rcx how long
placed:
    call  part
    sub   rsi, [rip + PARCEL]
    add   rsi, INPUT
    ret
# rcx bytes from place rsi of the kernel go to place rdx of cell edi.
ship:
    call  cell
    mov   r15, rdi
    mov   rbp, rsi
    mov   rbx, rdx
    mov   r10, rcx
    lea   r14, [rip + CELLTABLE]
    mov   rsi, rdx
    call  grow
    jmp   transfer

# ---- The clock, the timer, the serial line
# Nanoseconds since the start: rax
now:
    push  rdx
    rdtsc
    shl   rdx, 32
    or    rax, rdx
    mul   qword ptr [rip + FACTOR]
    shrd  rax, rdx, 32
    pop   rdx
    ret
# Register ecx of the local interrupt controller = eax. Large machines have it among the registers of the processor.
apic:
    test  dword ptr [rip + APICBASE], 0x400
    jnz   1f
    push  rdx
    big   rdx, APIC
    mov   [rdx + rcx], eax
    pop   rdx
    ret
1:  push  rdx
    xor   edx, edx
    shr   ecx, 4
    add   ecx, 0x800
    wrmsr
    pop   rdx
    ret
apicread:
    test  dword ptr [rip + APICBASE], 0x400
    jnz   1f
    big   rdx, APIC
    mov   eax, [rdx + rcx]
    ret
1:  shr   ecx, 4
    add   ecx, 0x800
    rdmsr
    mov   eax, eax
    ret
# A text that ends with 0
say:
    lodsb
    test  al, al
    jz    1f
    call  letter
    jmp   say
1:  ret
letter:
    push  rcx
    push  rdx
    push  rax
    mov   ecx, 100000
1:  mov   edx, 0x3fd
    in    al, dx
    test  al, 0x20
    jnz   2f
    dec   ecx
    jnz   1b
2:  pop   rax
    mov   edx, 0x3f8
    out   dx, al
    pop   rdx
    pop   rcx
    ret
hex:
    push  rcx
    push  rbx
    mov   rbx, rax
    mov   ecx, 16
1:  rol   rbx, 4
    mov   eax, ebx
    and   eax, 15
    cmp   eax, 10
    jb    2f
    add   eax, 39
2:  add   eax, 48
    call  letter
    dec   ecx
    jnz   1b
    mov   al, 32
    call  letter
    pop   rbx
    pop   rcx
    ret
# The end: rsi says why. The registers of the last program follow, and the picture gets a red line.
panic:
    cli
    push  rsi
    lea   rsi, [rip + OOPS]
    call  say
    pop   rsi
    call  say
    mov   rbx, [rip + CUR]
    xor   ebp, ebp
1:  mov   rax, [rbx + rbp * 8]
    call  hex
    inc   ebp
    cmp   ebp, 18
    jb    1b
    lea   rbx, [rip + EV]
    xor   ebp, ebp
2:  mov   rax, [rbx + rbp * 8]
    call  hex
    inc   ebp
    cmp   ebp, 8
    jb    2b
    mov   rdi, [rip + INFO]
    test  rdi, rdi
    jz    3f
    big   rax, DM
    add   rdi, rax
    mov   ecx, [rip + INFO + 16]
    shl   ecx, 4
    mov   eax, 0xffc03020
    rep   stosd
3:  hlt
    jmp   3b

# ---- Memory
# A page with zeros: its physical address, or 0 if there is none left.
frame:
    push  rdi
    push  rcx
    push  rdx
    big   rdx, DM
    mov   rax, [rip + FREE]
    test  rax, rax
    jz    1f
    mov   rcx, [rax + rdx]
    mov   [rip + FREE], rcx
    jmp   3f
1:  lea   rdi, [rip + RANGES]
2:  mov   rax, [rdi]
    cmp   qword ptr [rdi + 8], 0
    je    4f
    cmp   rax, [rdi + 8]
    jb    5f
    add   rdi, 16
    jmp   2b
5:  add   qword ptr [rdi], 4096
3:  dec   qword ptr [rip + INFO + 8 * 5]
    push  rax
    lea   rdi, [rax + rdx]
    xor   eax, eax
    mov   ecx, 512
    rep   stosq
    pop   rax
    jmp   6f
4:  xor   eax, eax
6:  pop   rdx
    pop   rcx
    pop   rdi
    ret
# The page rax is free again.
release:
    push  rdx
    push  rcx
    big   rdx, DM
    mov   rcx, [rip + FREE]
    mov   [rax + rdx], rcx
    mov   [rip + FREE], rax
    inc   qword ptr [rip + INFO + 8 * 5]
    pop   rcx
    pop   rdx
    ret
# What the gate knows about cell edi: rdi
cell:
    and   edi, CELLS - 1
    shl   edi, 10
    push  rax
    lea   rax, [rip + CELLTABLE]
    add   rdi, rax
    pop   rax
    ret
# The entry for place rsi of the memory of the cell at rdi: rax is its address, or 0. With edx 1 missing tables are made.
walk:
    push  rcx
    push  rbx
    push  r8
    mov   rcx, rsi
    shr   rcx, 33
    jnz   9f
    big   r8, DM
    mov   rbx, [rdi + PDPT_]
    test  rbx, rbx
    jz    9f
    add   rbx, r8
    mov   ecx, 30
1:  mov   rax, rsi
    shr   rax, cl
    and   eax, 511
    cmp   ecx, 30
    jne   2f
    add   eax, 8                        # programs see their memory from 8 GiB on
2:  lea   rbx, [rbx + rax * 8]
    cmp   ecx, 12
    je    8f
    mov   rax, [rbx]
    test  al, P
    jnz   3f
    test  edx, edx
    jz    9f
    call  frame
    test  rax, rax
    jz    9f
    or    rax, P + W + U
    mov   [rbx], rax
3:  and   rax, -4096
    big   rbx, 0xfffffffffffff
    and   rbx, rax
    add   rbx, r8
    sub   ecx, 9
    jmp   1b
8:  mov   rax, rbx
    jmp   7f
9:  xor   eax, eax
7:  pop   r8
    pop   rbx
    pop   rcx
    ret
# Memory for places rsi to rsi + rcx of the cell at rdi. What is there stays. rax: how many pages are new, or -1.
grow:
    push  rbx
    push  rbp
    push  r12
    lea   rbp, [rsi + rcx + 4095]
    and   rbp, -4096
    and   rsi, -4096
    xor   r12d, r12d
1:  cmp   rsi, rbp
    jae   3f
    mov   edx, 1
    call  walk
    test  rax, rax
    jz    4f
    test  byte ptr [rax], P
    jnz   2f
    mov   rbx, rax
    call  frame
    test  rax, rax
    jz    4f
    big   rdx, NX+P+W+U
    or    rax, rdx
    mov   [rbx], rax
    inc   r12d
2:  add   rsi, 4096
    jmp   1b
3:  mov   rax, r12
    jmp   5f
4:  or    rax, -1
5:  pop   r12
    pop   rbp
    pop   rbx
    ret
# The same places become empty. Pages that belong to the cell are free again. rax: how many.
shrink:
    push  rbx
    push  rbp
    push  r12
    lea   rbp, [rsi + rcx + 4095]
    and   rbp, -4096
    and   rsi, -4096
    xor   r12d, r12d
1:  cmp   rsi, rbp
    jae   3f
    xor   edx, edx
    call  walk
    test  rax, rax
    jnz   4f
    # no table: on to the next 2 MiB
    add   rsi, 0x200000
    and   rsi, -0x200000
    jmp   1b
4:  xor   ebx, ebx
    xchg  rbx, [rax]
    test  bl, P
    jz    2f
    test  ebx, LENT
    jnz   5f
    big   rax, 0xffffffffff000
    and   rax, rbx
    call  release
    inc   r12d
5:  cmp   rdi, [rip + CUR]
    jne   2f
    big   rax, BASE
    add   rax, rsi
    invlpg [rax]
2:  add   rsi, 4096
    jmp   1b
3:  mov   rax, r12
    pop   r12
    pop   rbp
    pop   rbx
    ret
# Cell edi begins to exist: rax is 0 if there is no memory.
newcell:
    push  rbx
    call  cell
    mov   rbx, rdi
    push  rcx
    xor   eax, eax
    mov   ecx, 128
    rep   stosq
    pop   rcx
    call  frame
    test  rax, rax
    jz    1f
    mov   [rbx + CR3_], rax
    big   rdi, DM
    add   rdi, rax
    call  frame
    test  rax, rax
    jz    1f
    mov   [rbx + PDPT_], rax
    or    rax, P + W + U
    mov   [rdi], rax
    # the upper half is the same for all
    push  rsi
    mov   rsi, [rip + MASTER]
    big   rax, DM+256*8
    add   rsi, rax
    add   rdi, 256 * 8
    push  rcx
    mov   ecx, 256
    rep   movsq
    pop   rcx
    pop   rsi
    mov   eax, 1
1:  pop   rbx
    ret
# Cell rdi ends. Everything that belongs to it is free again.
endcell:
    push  rbx
    push  rbp
    push  r12
    push  r13
    push  r14
    mov   r14, rdi
    mov   rbx, [rdi + PDPT_]
    test  rbx, rbx
    jz    9f
    xor   esi, esi
    big   rcx, 0x200000000
    call  shrink
    # the tables
    big   r13, DM
    add   rbx, r13
    mov   ebp, 8
1:  mov   rax, [rbx + rbp * 8]
    test  al, P
    jz    4f
    and   rax, -4096
    lea   r12, [rax + r13]
    push  rax
    xor   ecx, ecx
2:  mov   rax, [r12 + rcx * 8]
    test  al, P
    jz    3f
    and   rax, -4096
    call  release
3:  inc   ecx
    cmp   ecx, 512
    jb    2b
    pop   rax
    call  release
4:  inc   ebp
    cmp   ebp, 16
    jb    1b
    mov   rax, [r14 + PDPT_]
    call  release
    mov   rax, [r14 + CR3_]
    call  release
    and   qword ptr [r14 + PDPT_], 0
9:  pop   r14
    pop   r13
    pop   r12
    pop   rbp
    pop   rbx
    ret
# Copy rcx bytes from rsi, which the gate can see, to place rdx of cell edi. Memory is made as needed.
deliver:
    call  cell
    push  rbx
    push  rbp
    mov   rbx, rsi
    mov   rbp, rdx
    push  rcx
    mov   rsi, rdx
    call  grow
    pop   rcx
    test  rax, rax
    js    2f
1:  test  rcx, rcx
    jz    2f
    mov   rsi, rbp
    xor   edx, edx
    call  walk
    mov   rax, [rax]
    big   rdx, 0xffffffffff000
    and   rax, rdx
    big   rdx, DM
    add   rax, rdx
    mov   edx, ebp
    and   edx, 4095
    add   rax, rdx
    neg   edx
    add   edx, 4096
    cmp   rdx, rcx
    cmova rdx, rcx
    sub   rcx, rdx
    add   rbp, rdx
    push  rdi
    push  rcx
    mov   rdi, rax
    mov   rsi, rbx
    mov   rcx, rdx
    rep   movsb
    mov   rbx, rsi
    pop   rcx
    pop   rdi
    jmp   1b
2:  pop   rbp
    pop   rbx
    ret
# Part edi of the parcel: rsi where, rcx how long. rcx is 0 if there is none.
part:
    mov   rsi, [rip + PARCEL]
    xor   ecx, ecx
    cmp   edi, [rsi]
    jae   3f
    add   rsi, 4
1:  mov   ecx, [rsi]
    add   rsi, 4
    dec   edi
    js    3f
    lea   rsi, [rsi + rcx + 3]
    and   rsi, -4
    jmp   1b
3:  ret

# r10 bytes from place rbp of the cell at r14 to place rbx of the cell at r15. rax: 0, or 1 if something is not there.
transfer:
    test  r10, r10
    jz    8f
    mov   rdi, r14
    mov   rsi, rbp
    call  seen
    jz    7f
    mov   r13, rax
    mov   rdi, r15
    mov   rsi, rbx
    call  seen
    jz    7f
    mov   ecx, ebp
    or    ecx, -4096
    neg   ecx
    mov   edx, ebx
    or    edx, -4096
    neg   edx
    cmp   ecx, edx
    cmova ecx, edx
    cmp   rcx, r10
    cmova rcx, r10
    sub   r10, rcx
    add   rbp, rcx
    add   rbx, rcx
    mov   rdi, rax
    mov   rsi, r13
    rep   movsb
    jmp   transfer
7:  mov   eax, 1
    ret
8:  xor   eax, eax
    ret
# Where the gate sees place rsi of the cell at rdi: rax. Zero flag if nothing is there.
seen:
    xor   edx, edx
    call  walk
    test  rax, rax
    jz    1f
    mov   rax, [rax]
    test  al, P
    jz    1f
    big   rdx, 0xffffffffff000
    and   rax, rdx
    big   rdx, DM
    add   rax, rdx
    mov   edx, esi
    and   edx, 4095
    add   rax, rdx
1:  ret

# ---- Code
# rcx bytes of code from place rsi of the cell at r14 (the kernel, if called `bring`) are put before the receiver, which
# has not run yet when this returns. Its cell is empty then, except for its program. rax: 0, or 1 if there is no memory.
bring:
    lea   r14, [rip + CELLTABLE]
bringfrom:
    mov   [rip + JUDGED], rcx
    mov   byte ptr [rip + VERDICT], 0
    mov   rbp, rsi
    mov   r10, rcx
    mov   edi, JUDGE
    call  cell
    mov   r15, rdi
    xor   esi, esi
    mov   ecx, FILE
    call  shrink
    mov   esi, INPUT
    big   rcx, 0x100000000
    call  shrink
    mov   esi, INPUT
    lea   rcx, [r10 + 64]
    call  grow
    test  rax, rax
    js    7b
    mov   ebx, INPUT + 64
    call  transfer
    test  rax, rax
    jnz   1b
    lea   rsi, [rip + JUDGEVALUES]
    mov   rax, [rip + JUDGED]
    shl   rax, 32
    or    rax, INPUT + 64
    mov   [rsi + 64], rax
    mov   byte ptr [rsi + 104], 2
    mov   ecx, 128
    mov   edi, JUDGE
    xor   edx, edx
    call  deliver
    mov   edi, JUDGE
    big   rax, 0x1000000000
    call  begin
    xor   eax, eax
    ret
# The code that lies in the input of the receiver becomes the code of the cell at rdi. It was judged there, and nobody
# could change it since. Now nobody can.
seal:
    push  rbx
    push  rbp
    push  r14
    mov   byte ptr [rip + VERDICT], 0
    mov   r14, rdi
    big   rsi, CODE
    mov   ecx, 0x1100000
    call  shrink
    xor   ebp, ebp
1:  mov   edi, JUDGE
    call  cell
    lea   rsi, [rbp + INPUT]
    xor   edx, edx
    call  walk
    test  rax, rax
    jz    8f
    xor   ebx, ebx
    xchg  rbx, [rax]
    big   rax, 0xffffffffff000
    and   rbx, rax
    test  rbp, rbp
    jnz   2f
    # the two ways out, and the end: at 0, 16 and 8 of these 64 bytes
    big   rax, DM
    lea   rdi, [rbx + rax]
    lea   rsi, [rip + EXITS]
    mov   ecx, 8
    rep   movsq
2:  mov   rdi, r14
    big   rsi, CODE
    add   rsi, rbp
    mov   edx, 1
    call  walk
    test  rax, rax
    jz    8f
    or    rbx, P + U
    mov   [rax], rbx
    add   rbp, 4096
    mov   rax, [rip + JUDGED]
    add   rax, 64
    cmp   rbp, rax
    jb    1b
    mov   eax, 1
    jmp   9f
8:  xor   eax, eax
9:  pop   r14
    pop   rbp
    pop   rbx
    ret
# Cell edi will start its code from the beginning, with rax steps.
begin:
    push  rax
    push  rdi
    call  cell
    push  rdi
    push  rcx
    xor   eax, eax
    mov   ecx, 18
    rep   stosq
    pop   rcx
    pop   rdi
    push  rdi
    push  rcx
    lea   rdi, [rdi + VECTOR_]
    lea   rsi, [rip + PLAIN]
    mov   ecx, 64
    rep   movsq
    pop   rcx
    pop   rsi                           # the cell
    pop   rdi
    pop   rax
    mov   [rsi + R14_], rax
    big   rax, BASE
    mov   [rsi + R15_], rax
    mov   qword ptr [rsi + RBX_], 0x10080
    mov   qword ptr [rsi + FLAGS_], 0x202
    big   rax, BASE+CODE+64
    mov   [rsi + RIP_], rax
    big   rax, BASE+STACKTOP-8
    mov   [rsi + RSP_], rax
    # When its first function returns, it goes to the end.
    big   rax, BASE+CODE+8
    mov   [rip + EV], rax
    lea   rsi, [rip + EV]
    mov   ecx, 8
    big   rdx, STACKTOP-8
    jmp   deliver

# ---- Into a program and back
# Cell edi goes on. Interrupts are on there.
resume:
    mov   [rip + CURP], rdi
    call  cell
    mov   [rip + CUR], rdi
    mov   rax, [rdi + CR3_]
    mov   rcx, cr3
    cmp   rax, rcx
    je    1f
    mov   cr3, rax
    fxrstor [rdi + VECTOR_]
1:  push  0x1b
    push  qword ptr [rdi + RSP_]
    mov   rax, [rdi + FLAGS_]
    and   eax, 0xcd5
    or    eax, 0x202
    push  rax
    push  0x23
    push  qword ptr [rdi + RIP_]
    mov   rax, [rdi + RAX_]
    mov   rbx, [rdi + RBX_]
    mov   rcx, [rdi + RCX_]
    mov   rdx, [rdi + RDX_]
    mov   rsi, [rdi + RSI_]
    mov   rbp, [rdi + RBP_]
    mov   r8,  [rdi + R8_]
    mov   r9,  [rdi + R9_]
    mov   r10, [rdi + R10_]
    mov   r11, [rdi + R11_]
    mov   r12, [rdi + R12_]
    mov   r13, [rdi + R13_]
    mov   r14, [rdi + R14_]
    mov   r15, [rdi + R15_]
    mov   rdi, [rdi + RDI_]
    iretq
# The vector registers of the present cell are kept before another one runs.
keepvectors:
    push  rax
    mov   rax, [rip + CUR]
    test  rax, rax
    jz    1f
    fxsave [rax + VECTOR_]
1:  pop   rax
    ret

# A program asks for something, stops, or has ended. rcx is behind the instruction that it used.
entry:
    mov   [rip + OLDRSP], rsp
    mov   rsp, [rip + SYSSTACK]
    push  rdi
    mov   rdi, [rip + CUR]
    pop   [rdi + RDI_]
    mov   [rdi + RAX_], rax
    mov   [rdi + RBX_], rbx
    mov   [rdi + RIP_], rcx
    and   qword ptr [rdi + RCX_], 0
    mov   [rdi + RDX_], rdx
    mov   [rdi + RSI_], rsi
    mov   [rdi + RBP_], rbp
    mov   [rdi + R8_], r8
    mov   [rdi + R9_], r9
    mov   [rdi + R10_], r10
    mov   [rdi + R11_], r11
    mov   [rdi + R12_], r12
    mov   [rdi + R13_], r13
    mov   [rdi + R14_], r14
    mov   [rdi + R15_], r15
    mov   rsi, [rip + OLDRSP]
    mov   [rdi + RSP_], rsi
    mov   qword ptr [rdi + FLAGS_], 0x202
    big   rsi, BASE+CODE
    sub   rcx, rsi
    lea   r12, [rip + EV]
    cmp   ecx, 16
    jae   4f
    # The end: at 0 it stopped, at 8 its first function returned.
    mov   [r12], rax
    mov   [r12 + 8], rdx
    shr   ecx, 3
    xor   ecx, 1
    cmp   qword ptr [rip + CURP], JUDGE
    jne   1f
    xor   eax, 1                        # the only way to a verdict: the receiver returned the number 1
    xor   edx, 1
    or    rax, rdx
    or    rax, rcx
    sete  byte ptr [rip + VERDICT]
1:  lea   eax, [rcx - 4]
    neg   eax                           # 4 returned, 3 stopped
    cmp   qword ptr [rip + CURP], 0
    jne   tokernel
    lea   rsi, [rip + KERNELENDED]
    jmp   panic
    # A power: edx is its number. Its values lie in the next frame.
4:  mov   edx, edx
    mov   [r12], rdx
    mov   [r12 + 48], r13
    big   rsi, BASE+88
    mov   ebx, ebx
    add   rsi, rbx
    lea   rax, [rip + nosuchvalues]
    mov   [rip + RECOVER], rax
    mov   eax, [rsi + 128]
    mov   [r12 + 8], rax
    lea   rdi, [r12 + 16]
    mov   ecx, 4
    rep   movsq
    and   qword ptr [rip + RECOVER], 0
    cmp   edx, 0
    je    clock
    mov   eax, 2
    cmp   qword ptr [rip + CURP], 0
    jne   tokernel
    # The kernel itself
    cmp   edx, 5
    je    order
    cmp   edx, 2
    je    log
    lea   rsi, [rip + KERNELASKS]
    jmp   panic
nosuchvalues:
    mov   eax, 5
    mov   qword ptr [r12], 14
    jmp   tokernel
# Power 0 for everybody: milliseconds since 1970, or for the number 1 nanoseconds since the start.
clock:
    call  now
    cmp   byte ptr [r12 + 8], 1
    je    answer
    xor   edx, edx
    mov   ecx, 1000000
    div   rcx
    add   rax, [rip + EPOCH]
# rax is the answer for the program that asked: a number.
answer:
    mov   edx, 1
answer2:
    mov   rdi, [rip + CUR]
    mov   [rdi + RAX_], rax
    mov   [rdi + RDX_], rdx
    mov   rdi, [rip + CURP]
    jmp   resume
nothing:
    xor   eax, eax
    xor   edx, edx
    jmp   answer2

# Interrupts and mistakes. On the stack: number, code, and what the processor put there.
common:
    push  rdi
    test  byte ptr [rsp + 32], 3
    jz    inside
    mov   rdi, [rip + CUR]
    pop   [rdi + RDI_]
    mov   [rdi + RAX_], rax
    mov   [rdi + RBX_], rbx
    mov   [rdi + RCX_], rcx
    mov   [rdi + RDX_], rdx
    mov   [rdi + RSI_], rsi
    mov   [rdi + RBP_], rbp
    mov   [rdi + R8_], r8
    mov   [rdi + R9_], r9
    mov   [rdi + R10_], r10
    mov   [rdi + R11_], r11
    mov   [rdi + R12_], r12
    mov   [rdi + R13_], r13
    mov   [rdi + R14_], r14
    mov   [rdi + R15_], r15
    cld
    pop   rbx                           # number
    pop   rbp                           # code
    pop   [rdi + RIP_]
    pop   rax
    pop   [rdi + FLAGS_]
    pop   [rdi + RSP_]
    pop   rax
    lea   r12, [rip + EV]
    cmp   ebx, 32
    jb    1f
    call  arrived
    mov   rdi, [rip + CURP]
    test  edi, edi
    jz    resume                        # the kernel looks for it when it is done
    cmp   byte ptr [rip + KERNEL], 0
    je    resume
    mov   eax, ebx
    sub   eax, TIMER
    setnz al                            # 0 the time is over, 1 a device
    movzx eax, al
    jmp   tokernel
1:  mov   rax, cr2
    mov   [r12], rbx
    mov   [r12 + 8], rax
    mov   [r12 + 16], rbp
    mov   rcx, [rdi + RIP_]
    mov   [r12 + 24], rcx
    cmp   ebx, 14
    jne   2f
    call  automatic
    jz    2f
    mov   rdi, [rip + CURP]
    jmp   resume
2:  mov   eax, 5
    cmp   qword ptr [rip + CURP], 0
    jne   tokernel
    lea   rsi, [rip + KERNELFAULT]
    jmp   panic
# Interrupt ebx has arrived.
arrived:
    cmp   ebx, NOTHING_
    je    1f
    push  rcx
    push  rax
    mov   ecx, 0xb0
    xor   eax, eax
    call  apic
    pop   rax
    pop   rcx
    cmp   ebx, TIMER
    jne   2f
    mov   byte ptr [rip + TIMEUP], 1
    ret
2:  bts   [rip + PENDING], rbx
1:  ret
# The kernel and the receiver get memory by touching it. rax: where. Zero flag if this is not such a place.
automatic:
    mov   rcx, [rip + CURP]
    test  ecx, ecx
    jz    1f
    cmp   ecx, JUDGE
    jne   8f
1:  big   rsi, BASE
    sub   rax, rsi
    mov   rsi, rax
    mov   edx, 0x10000                  # frames
    sub   rax, rdx
    cmp   rax, 0x100000
    jb    3f
    mov   rax, rsi
    mov   edx, HEAP
    sub   rax, rdx
    cmp   rax, AUTO + 64
    jb    3f
    mov   rax, rsi
    mov   edx, OUT
    sub   rax, rdx
    cmp   rax, 0x10000
    jb    3f
    mov   rax, rsi
    big   rdx, STACK
    sub   rax, rdx
    cmp   rax, 0x100000
    jae   8f
3:  test  ebp, 1                        # it is there, but not for this
    jnz   8f
    mov   rdi, [rip + CUR]
    mov   ecx, 1
    call  grow
    cmp   rax, 1
    jne   8f
    test  eax, eax
    ret
8:  xor   eax, eax
    ret
# It happened in the gate itself: while it waits, while it reads the memory of a program, or because it is wrong.
inside:
    pop   rdi
    push  rax
    push  rbx
    push  rcx
    push  rdx
    push  rsi
    push  rdi
    push  rbp
    mov   rbx, [rsp + 56]
    mov   rbp, [rsp + 64]
    cmp   ebx, 32
    jb    1f
    call  arrived
    jmp   9f
1:  cmp   ebx, 14
    jne   7f
    mov   rax, cr2
    call  automatic
    jnz   9f
    mov   rax, [rip + RECOVER]
    test  rax, rax
    jz    7f
    mov   [rsp + 72], rax
    and   qword ptr [rip + RECOVER], 0
9:  pop   rbp
    pop   rdi
    pop   rsi
    pop   rdx
    pop   rcx
    pop   rbx
    pop   rax
    add   rsp, 16
    iretq
7:  mov   rax, cr2
    lea   r12, [rip + EV]
    mov   [r12], rbx
    mov   [r12 + 8], rax
    mov   [r12 + 16], rbp
    mov   rax, [rsp + 72]
    mov   [r12 + 24], rax
    lea   rsi, [rip + GATEFAULT]
    jmp   panic

# Back to the kernel, which let this program run: eax says what happened, and EV has more.
tokernel:
    cmp   byte ptr [rip + KERNEL], 0
    je    booted
    mov   r13d, eax
    call  keepvectors
    lea   rdi, [rip + CELLTABLE]
    mov   [rip + CUR], rdi
    and   qword ptr [rip + CURP], 0
    mov   rax, [rdi + CR3_]
    mov   cr3, rax
    fxrstor [rdi + VECTOR_]
    mov   rdi, [rip + EVENT]
    lea   rsi, [rip + EV]
    mov   ecx, 8
    rep   movsq
    mov   rax, r13
    jmp   answer

# ---- Orders of the kernel: the first value holds the order in its low byte, and one or two cells above.
order:
    mov   rax, [r12 + 16]
    movzx ebp, al
    mov   r8d, eax                      # first cell
    shr   r8d, 8
    and   r8d, 255
    shr   rax, 16
    movzx r9d, al                       # second cell
    mov   rbx, [r12 + 24]
    mov   r10, [r12 + 32]
    mov   r11, [r12 + 40]
    cmp   ebp, OFFSET (ORDERSEND - ORDERS) / 2
    jae   badorder
    lea   rcx, [rip + ORDERS]
    movzx ecx, word ptr [rcx + rbp * 2]
    lea   rax, [rip + ordersbase]
    add   rcx, rax
    jmp   rcx
ordersbase:
badorder:
    lea   rsi, [rip + NOORDER]
    jmp   panic
# Value 1 to 3 has to be bytes (edx: which): rsi where, rcx how long
bytes:
    cmp   byte ptr [r12 + rdx + 8], 2
    jne   badorder
    mov   esi, [r12 + rdx * 8 + 16]
    mov   ecx, [r12 + rdx * 8 + 20]
    big   rax, BASE
    add   rsi, rax
    ret
# 0: let cell p run until something happens, at the latest at time a. b: 64 bytes for what happened. Cell 255: wait.
run:
    mov   edx, 2
    call  bytes
    cmp   ecx, 64
    jb    badorder
    mov   [rip + EVENT], rsi
    mov   eax, 1
    cmp   qword ptr [rip + PENDING], 0
    jne   answer
    cmp   qword ptr [rip + PENDING + 8], 0
    jne   answer
    mov   byte ptr [rip + TIMEUP], 0
    xor   eax, eax
    test  rbx, rbx
    jz    2f                            # no limit
    call  now
    sub   rbx, rax
    mov   eax, 0
    jbe   answer
    mov   rax, rbx
    mul   qword ptr [rip + TICKS]
    shrd  rax, rdx, 32
    shr   rdx, 32
    mov   ecx, 0xffffffff
    jnz   1f
    cmp   rax, rcx
    jbe   3f
1:  mov   eax, ecx
3:  cmp   eax, 1
    adc   eax, 0
2:  mov   ecx, 0x380
    call  apic
    cmp   r8d, 255
    jne   5f
4:  sti                                 # takes effect behind the next instruction
    hlt
    cli
    mov   eax, 1
    cmp   qword ptr [rip + PENDING], 0
    jne   answer
    cmp   qword ptr [rip + PENDING + 8], 0
    jne   answer
    xor   eax, eax
    cmp   byte ptr [rip + TIMEUP], 0
    jne   answer
    jmp   4b
5:  call  keepvectors
    mov   edi, r8d
    jmp   resume
# 1: a new cell p. 1, or 0 if there is no memory
create:
    mov   edi, r8d
    call  newcell
    jmp   answer
# 2: cell p ends
destroy:
    mov   edi, r8d
    call  cell
    call  endcell
    mov   eax, 1
    jmp   answer
# 3: memory for b bytes from place a of cell p: new pages, or -1
ensure:
    mov   edi, r8d
    call  cell
    mov   rsi, rbx
    mov   rcx, r10
    call  grow
    jmp   answer
# 4: none any more
drop:
    mov   edi, r8d
    call  cell
    mov   rsi, rbx
    mov   rcx, r10
    call  shrink
    jmp   answer
# 5: b bytes from cell p to cell q. a: the places, from in the low half. 0, or 1 if there was no memory somewhere
copy:
    mov   edi, r8d
    call  cell
    mov   r14, rdi
    mov   edi, r9d
    call  cell
    mov   r15, rdi
    mov   ebp, ebx                      # from
    shr   rbx, 32                       # to
    call  transfer
    jmp   answer
# 6: b bytes from place a of cell p, as an object for the kernel, or nil
fetch:
    big   rdx, BASE
    mov   edi, [rdx]                    # free from here
    mov   ecx, [rdx + 8]
    sub   ecx, edi
    jb    nothing
    cmp   rcx, r10
    jbe   nothing
    mov   r13, r10
    mov   eax, r10d
    shl   rax, 32
    or    rax, rdi
    push  rax
    lea   eax, [r10 + 7]
    and   eax, -8
    add   eax, edi
    mov   [rdx], rax
    add   rdi, rdx
    mov   r14, rdi
    mov   edi, r8d
    call  cell
    mov   r15, rdi
1:  test  r13, r13
    jz    2f
    mov   rdi, r15
    mov   rsi, rbx
    call  seen
    jz    3f
    mov   ecx, ebx
    or    ecx, -4096
    neg   ecx
    cmp   rcx, r13
    cmova rcx, r13
    sub   r13, rcx
    add   rbx, rcx
    mov   rsi, rax
    mov   rdi, r14
    rep   movsb
    mov   r14, rdi
    jmp   1b
2:  pop   rax
    mov   edx, 2
    jmp   answer2
3:  pop   rax
    jmp   nothing
# 7: the bytes b go to place a of cell p. Memory is made as needed. 0, or 1 if there was none
store:
    mov   edx, 2
    call  bytes
    mov   rdx, rbx
    mov   edi, r8d
    call  deliver
    shr   rax, 63
    jmp   answer
# 8: c bytes of physical memory from b on appear at place a of cell p. c >> 32: 1 to write, 2 for devices, 4 for pictures
map:
    mov   r13, r11
    shr   r13, 32
    mov   r14d, r11d
    big   rbp, NX+P+U+LENT
    test  r13d, 1
    jz    1f
    or    rbp, W
1:  test  r13d, 2
    jz    2f
    or    rbp, UC
2:  test  r13d, 4
    jz    3f
    or    rbp, WC
3:  mov   edi, r8d
    call  cell
4:  test  r14, r14
    jle   6f
    mov   rsi, rbx
    mov   edx, 1
    call  walk
    test  rax, rax
    jz    7f
    mov   rcx, r10
    and   rcx, -4096
    or    rcx, rbp
    mov   [rax], rcx
    add   rbx, 4096
    add   r10, 4096
    sub   r14, 4096
    jmp   4b
6:  xor   eax, eax
    jmp   flush
7:  mov   eax, 1
flush:
    mov   rcx, cr3
    mov   cr3, rcx
    jmp   answer
# 9: pages of cell p appear in cell q too. a: the places, from in the low half. b: how many bytes, and b >> 40: 1 only to read
share:
    mov   edi, r8d
    call  cell
    mov   r14, rdi
    mov   edi, r9d
    call  cell
    mov   r15, rdi
    mov   ebp, ebx
    shr   rbx, 32
    big   r13, NX+P+U+LENT+W
    bt    r10, 40
    jnc   1f
    xor   r13d, W
1:  mov   r10d, r10d
2:  test  r10, r10
    jle   6b
    mov   rdi, r14
    mov   rsi, rbp
    xor   edx, edx
    call  walk
    test  rax, rax
    jz    7b
    mov   r11, [rax]
    test  r11b, P
    jz    7b
    mov   rdi, r15
    mov   rsi, rbx
    mov   edx, 1
    call  walk
    test  rax, rax
    jz    7b
    big   rcx, 0xffffffffff000
    and   rcx, r11
    and   r11d, UC + WC
    or    rcx, r11
    or    rcx, r13
    mov   [rax], rcx
    add   rbx, 4096
    add   rbp, 4096
    sub   r10, 4096
    jmp   2b
# 10: the physical address of place a of cell p, or nil
physical:
    mov   edi, r8d
    call  cell
    mov   rsi, rbx
    call  seen
    jz    nothing
    big   rdx, DM
    sub   rax, rdx
    jmp   answer
# 11: b bytes at place a of cell p are machine code, and put before the receiver. It judges them when cell 63 runs.
# 0, or 1 if there is no memory
code:
    mov   eax, 1
    cmp   r10, 0x1000000
    ja    answer
    mov   edi, r8d
    call  cell
    mov   r14, rdi
    mov   rsi, rbx
    mov   rcx, r10
    call  bringfrom
    jmp   answer
# 12: cell p starts from the beginning when it runs next, with a steps
start:
    mov   edi, r8d
    mov   rax, rbx
    call  begin
    mov   eax, 1
    jmp   answer
# 22: the code before the receiver becomes the code of cell p, if the receiver has taken it. 1, or 0
sealed:
    xor   eax, eax
    cmp   byte ptr [rip + VERDICT], 1
    jne   answer
    mov   edi, r8d
    call  cell
    call  seal
    jmp   answer
# 13: the power cell p has asked for answers a, of kind b
reply:
    mov   edi, r8d
    call  cell
    mov   [rdi + RAX_], rbx
    mov   [rdi + RDX_], r10
    mov   eax, 1
    jmp   answer
# 14: which interrupt has arrived? Or nil
pending:
    bsf   rax, [rip + PENDING]
    jnz   1f
    bsf   rax, [rip + PENDING + 8]
    jz    nothing
    add   eax, 64
1:  btr   [rip + PENDING], rax
    jmp   answer
# 15: read port a, b bytes at once
in:
    mov   edx, ebx
    xor   eax, eax
    cmp   r10d, 2
    je    1f
    ja    2f
    in    al, dx
    jmp   answer
1:  in    ax, dx
    jmp   answer
2:  in    eax, dx
    jmp   answer
# 16: write c to port a, b bytes at once
out:
    mov   edx, ebx
    mov   rax, r11
    cmp   r10d, 2
    je    1f
    ja    2f
    out   dx, al
    jmp   answer
1:  out   dx, ax
    jmp   answer
2:  out   dx, eax
    jmp   answer
# 17: what is known about the machine
info:
    xor   eax, eax
    cmp   rbx, 16
    jae   answer
    lea   rcx, [rip + INFO]
    mov   rax, [rcx + rbx * 8]
    jmp   answer
# 18: start the machine again (0), or switch it off (2). UEFI does it, with its own view of memory.
reset:
    mov   rax, [rip + MASTER]
    mov   cr3, rax
    mov   ecx, ebx
    xor   edx, edx
    xor   r8d, r8d
    xor   r9d, r9d
    mov   rax, [rip + RUNTIME]
    sub   rsp, 40
    and   rsp, -16
    call  [rax + 104]
    mov   al, 6                         # if it does not: the reset register of the chipset, then the keyboard's
    mov   edx, 0xcf9
    out   dx, al
    mov   al, 0xfe
    out   0x64, al
    jmp   dead
# 19: the time: milliseconds since 1970 at the start of the machine
epoch:
    mov   [rip + EPOCH], rbx
    jmp   answer
# 20: a number nobody can guess, as far as the processor has one
random:
    rdtsc
    shl   rdx, 32
    or    rax, rdx
    test  dword ptr [rip + FEATURES], 1 << 30
    jz    answer
    mov   ecx, 100
1:  rdrand rdx
    jc    2f
    dec   ecx
    jnz   1b
2:  xor   rax, rdx
    jmp   answer
# 21: the registers of cell p, for whoever looks for a mistake: 144 bytes
registers:
    mov   edi, r8d
    call  cell
    mov   edx, 1
    push  rdi
    call  bytes
    cmp   ecx, 144
    jb    badorder
    mov   rdi, rsi
    pop   rsi
    mov   ecx, 18
    rep   movsq
    jmp   answer
# Power 2 of the kernel: a line for the serial port
log:
    xor   edx, edx
    call  bytes
    mov   rbx, rcx
1:  test  rbx, rbx
    jz    answer
    lodsb
    call  letter
    dec   rbx
    jmp   1b

.macro orders o:vararg
    .irp name, \o
    .word \name - ordersbase
    .endr
.endm
ORDERS:
    orders run, create, destroy, ensure, drop, copy, fetch, store, map, share, physical, code, start, reply, pending
    orders in, out, info, reset, epoch, random, registers, sealed
ORDERSEND:

# The first 64 bytes of a program's code. At 0 it stops, at 8 it ends, at 16 it asks for a power.
.balign 8
EXITS:
    syscall
    ud2
    .balign 8, 0xcc
    syscall
    ud2
    .balign 8, 0xcc
    movq  xmm5, r11                     # syscall uses r11 and rcx
    syscall
    movq  r11, xmm5
    pxor  xmm5, xmm5
    xor   ecx, ecx
    ret
    .balign 64, 0xcc

.balign 16
VECTOR0:
.set n, 0
.rept VECTORS
    .balign 16
    .if n == 8 || (n >= 10 && n <= 14) || n == 17 || n == 21 || n == 29 || n == 30
    .else
    push  0
    .endif
    push  n
    jmp   common
    .set n, n + 1
.endr

GOPID:
    .long 0x9042a9de
    .word 0x23dc, 0x4a38
    .byte 0x96, 0xfb, 0x7a, 0xde, 0xd0, 0x80, 0x51, 0x6a
ACPIID:
    .long 0x8868e871
    .word 0xe4f1, 0x11d3
    .byte 0xbc, 0x22, 0x00, 0x80, 0xc7, 0x3c, 0x88, 0x81
SERIAL: .byte 1, 0, 3, 0x80, 0, 1, 1, 0, 3, 3, 2, 0xc7, 4, 3
HELLO:  .asciz "The gate is open.\r\n"
OOPS:   .asciz "\r\nHumboldt OS has to stop. "
NOKERNEL: .asciz "The kernel was not received.\r\n"
KERNELENDED: .asciz "The kernel stopped.\r\n"
KERNELASKS: .asciz "The kernel asked for a power it does not have.\r\n"
KERNELFAULT: .asciz "The kernel made a fault.\r\n"
GATEFAULT: .asciz "The gate made a fault.\r\n"
NOORDER: .asciz "The kernel gave an order that does not exist.\r\n"

# ---- Data
.data
.balign 4096
DATABASE_:
GDT:
    .quad 0, 0x00af9a000000ffff, 0x00cf92000000ffff, 0x00cff2000000ffff, 0x00affa000000ffff, 0, 0
GDTR:
    .word 55
    .quad 0
IDTR:
    .word VECTORS * 16 - 1
    .quad 0
.balign 16
TSS:
    .fill 104, 1, 0
    .balign 8
CELLTABLEAT: .quad HIGH + CELLTABLE
SYSSTACK: .quad HIGH + STACKEND
CUR:    .quad HIGH + CELLTABLE
CURP:   .quad 0
IMAGE:  .quad 0
RUNTIME: .quad 0
WHERE:  .quad 0
MAPSIZE: .quad 0
MAPKEY: .quad 0
MAPITEM: .quad 0
MAPVERSION: .quad 0
FACTOR: .quad 0
TICKS:  .quad 0
EPOCH:  .quad 0
MASTER: .quad 0
FREE:   .quad 0
PARCEL: .quad 0
EVENT:  .quad 0
RECOVER: .quad 0
OLDRSP: .quad 0
JUDGED: .quad 0                         # how much code is before the receiver
PENDING: .quad 0, 0
APICBASE: .long 0
FEATURES: .long 0
TIMEUP: .byte 0
VERDICT: .byte 0
KERNEL: .byte 0                         # 1 once there is one
    .balign 8
EV:     .fill 8, 8, 0
# 0 picture, 1 width and height, 2 points in a line and order of colours, 3 its size, 4 ACPI, 5 free pages, 6 pages at the
# start, 7 ticks in a second, 8 memory for devices, 9 how much, 10 number of the processor
INFO:   .fill 16, 8, 0
KERNELVALUES:
    .quad HEAP, HEAP + AUTO, OUT, OUT + 0x1000, 0x10080 + 1000 * 216, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
JUDGEVALUES:
    .quad HEAP, HEAP + AUTO, OUT, OUT + 0x1000, 0x10080 + 1000 * 216, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
.balign 16
PLAIN:  .fill 512, 1, 0
IDT:    .fill VECTORS * 16, 1, 0
RANGES: .fill 256, 8, 0
RANGESEND:
    .quad 0, 0
.balign 1024
CELLTABLE: .fill CELLS * 1024, 1, 0
MAP:    .fill 0x8000, 1, 0
MAPEND:
    .fill 0x4000, 1, 0
STACKEND:
    .fill 0x1000, 1, 0
LASTSTACK:
    .quad 0
