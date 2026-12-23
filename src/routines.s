# The fixed routines at the start of all translated code, in the forms EH02 allows.
#
# These lines describe the bytes. The bytes themselves are the data item HELP of the translator, x64.hn.
# To compare: as --64 routines.s -o r.o && objcopy -O binary -j .text r.o r.bin
#
# Every routine starts by counting a step, and eax holds offset * 256 + 36 until it is done, so that the
# program can stop at any place and say where. rdx and r13 are the arguments, rax the result.
# An object is its place in the low half of a register and its length in the high half.
# r15 the memory, r14 steps left, rbx the frame. From r15: 0 first free place, 8 end of memory, 16 output,
# 24 its end, 40 and 48 to keep registers, 56 one more argument. From rbx: 16 where the function's objects start.
.intel_syntax noprefix
.set STOP, start - 64

# The entry. The translator writes where the program starts.
start:
    {disp32} jmp newb

# New bytes: rdx = how many.
newb:
    sub    r14,0x1
    {disp32} jb STOP
    test   rdx,rdx
    {disp32} js range
    cmp    rdx,0x7fffffff
    {disp32} ja mem
    mov    r13,rdx
    add    r13,0x7
    and    r13,0xfffffffffffffff8
    {disp32} jmp alloc

# A new list: rdx = how many elements. 8 bytes for each value, then one for each kind.
newl:
    sub    r14,0x1
    {disp32} jb STOP
    test   rdx,rdx
    {disp32} js range
    cmp    rdx,0x7fffffff
    {disp32} ja mem
    lea    r13,[rdx+rdx*8+0x7]
    and    r13,0xfffffffffffffff8
    {disp32} jne alloc
    mov    r13d,0x8

# r13 = size, a multiple of 8. Sets all of it to 0, 16 bytes for each step.
alloc:
    mov    [r15+riz+0x28],r12
    {disp8} mov    ecx,DWORD PTR [r15+riz]
    shl    rdx,0x20
    or     rdx,rcx
    {disp8} lea    r12,[rcx+r13]
    mov    [r15+riz+0x30],rdx
    mov    rdx,[r15+riz+0x8]
    cmp    r12,rdx
    {disp32} ja mem
    {disp8} mov    [r15+riz],r12
    {rex} pxor xmm0,xmm0
    xor    r12,r12
    cmp    r13,0x10
    {disp32} jb alloc8
alloc16:
    sub    r14,0x1
    {disp32} jb STOP
    {disp8} movdqu [r15+rcx],xmm0
    {rex} add ecx,0x10
    sub    r13,0x10
    cmp    r13,0x10
    {disp32} jae alloc16
alloc8:
    test   r13,r13
    {disp32} je alloc0
    {disp8} mov    [r15+rcx],r12
alloc0:
    mov    r12,[r15+riz+0x28]
    mov    rax,[r15+riz+0x30]
    ret

# find: rdx = bytes, r13 = where to start, the byte in the argument. The place, or the length.
find:
    sub    r14,0x1
    {disp32} jb STOP
    mov    [r15+riz+0x28],r12
    mov    r12,rdx
    shr    r12,0x20
    cmp    r13,r12
    {disp32} ja range
    mov    [r15+riz+0x30],r13
    mov    r13,[r15+riz+0x38]
    cmp    r13,0xff
    {disp32} ja range
    {rex} mov ecx,0x1010101
    imul   r13d,ecx
    movd   xmm1,r13d
    {rex} pshufd xmm1,xmm1,0x0
    mov    r13,[r15+riz+0x30]
    {disp8} lea    ecx,[rdx+r13]
    mov    rdx,r13
    {disp32} jmp find1
find16:
    sub    r14,0x1
    {disp32} jb STOP
find1:
    {disp8} movdqu xmm0,[r15+rcx]
    {rex} pcmpeqb xmm0,xmm1
    pmovmskb r13d,xmm0
    test   r13,r13
    {disp32} jne hit
    add    rdx,0x10
    {rex} add ecx,0x10
    cmp    rdx,r12
    {disp32} jbe find16
    mov    rax,r12
    mov    r12,[r15+riz+0x28]
    ret
hit:
    tzcnt  r13d,r13d
    add    rdx,r13
    cmp    rdx,r12
    cmova  rdx,r12
    mov    rax,rdx
    mov    r12,[r15+riz+0x28]
    ret

# count: rdx = bytes, the byte in the argument. How often it is there.
count:
    sub    r14,0x1
    {disp32} jb STOP
    mov    [r15+riz+0x28],r12
    mov    [r15+riz+0x30],r11
    mov    r13,[r15+riz+0x38]
    cmp    r13,0xff
    {disp32} ja range
    {rex} mov ecx,0x1010101
    imul   r13d,ecx
    movd   xmm1,r13d
    {rex} pshufd xmm1,xmm1,0x0
    {rex} mov ecx,edx
    mov    r12,rdx
    shr    r12,0x20
    xor    rdx,rdx
    cmp    r12,0x10
    {disp32} jb count1
count16:
    sub    r14,0x1
    {disp32} jb STOP
    {disp8} movdqu xmm0,[r15+rcx]
    {rex} pcmpeqb xmm0,xmm1
    pmovmskb r13d,xmm0
    popcnt r13d,r13d
    add    rdx,r13
    {rex} add ecx,0x10
    sub    r12,0x10
    cmp    r12,0x10
    {disp32} jae count16
count1:
    {disp8} movdqu xmm0,[r15+rcx]
    {rex} pcmpeqb xmm0,xmm1
    pmovmskb r13d,xmm0
    mov    ecx,r12d
    mov    r11d,0x1
    shl    r11,cl
    sub    r11,0x1
    and    r13,r11
    popcnt r13d,r13d
    {disp8} lea    rax,[rdx+r13]
    mov    r12,[r15+riz+0x28]
    mov    r11,[r15+riz+0x30]
    ret

# eq: rdx and r13 = bytes. 1 or 0.
same:
    sub    r14,0x1
    {disp32} jb STOP
    {rex} mov ecx,edx
    shr    rdx,0x20
    mov    [r15+riz+0x28],r12
    mov    r12,r13
    shr    r12,0x20
    cmp    rdx,r12
    {disp32} jne no
    mov    r12,rbx
    mov    ebx,r13d
    cmp    rdx,0x10
    {disp32} jae same2
    {disp32} jmp same1
same16:
    sub    r14,0x1
    {disp32} jb STOP
    {rex} add ecx,0x10
    {rex} add ebx,0x10
    sub    rdx,0x10
    cmp    rdx,0x10
    {disp32} jb same1
same2:
    {disp8} movdqu xmm0,[r15+rcx]
    {disp8} movdqu xmm1,[r15+rbx]
    {rex} pcmpeqb xmm0,xmm1
    pmovmskb r13d,xmm0
    cmp    r13,0xffff
    {disp32} je same16
    {disp32} jmp differ
same1:
    {disp8} movdqu xmm0,[r15+rcx]
    {disp8} movdqu xmm1,[r15+rbx]
    {rex} pcmpeqb xmm0,xmm1
    pmovmskb r13d,xmm0
    not    r13d
    {rex} mov ecx,edx
    {rex} mov eax,0x1
    shl    rax,cl
    sub    rax,0x1
    and    r13,rax
    mov    ebx,r12d
    mov    r12,[r15+riz+0x28]
    xor    rax,rax
    test   r13,r13
    {rex} sete al
    ret
differ:
    mov    ebx,r12d
no:
    mov    r12,[r15+riz+0x28]
    xor    rax,rax
    ret

# paste: rdx = to, the index in the argument, r13 = from. The two may overlap.
paste:
    sub    r14,0x1
    {disp32} jb STOP
    {rex} test edx,edx
    {disp32} jns fixed
    mov    [r15+riz+0x28],r12
    mov    [r15+riz+0x30],rbx
    mov    r12,rdx
    shr    r12,0x20
    mov    ecx,DWORD PTR [r15+riz+0x3c]
    {rex} test ecx,ecx
    {disp32} jne range
    mov    ecx,DWORD PTR [r15+riz+0x38]
    cmp    rcx,r12
    {disp32} ja range
    sub    r12,rcx
    {disp8} {rex} lea ebx,[rdx+rcx]
    mov    ecx,r13d
    shr    r13,0x20
    cmp    r13,r12
    {disp32} ja range
    cmp    rbx,rcx
    {disp32} jbe ahead
    mov    rdx,rbx
    sub    rdx,rcx
    cmp    rdx,r13
    {disp32} jb behind
ahead:
    cmp    r13,0x10
    {disp32} jb ahead1
ahead16:
    sub    r14,0x1
    {disp32} jb STOP
    {disp8} movdqu xmm0,[r15+rcx]
    {disp8} movdqu [r15+rbx],xmm0
    {rex} add ecx,0x10
    {rex} add ebx,0x10
    sub    r13,0x10
    cmp    r13,0x10
    {disp32} jae ahead16
ahead1:
    cmp    r13,0x8
    {disp32} jb ahead8x
    {disp8} mov    rdx,[r15+rcx]
    {disp8} mov    [r15+rbx],rdx
    {rex} add ecx,0x8
    {rex} add ebx,0x8
    sub    r13,0x8
ahead8x:
    cmp    r13,0x4
    {disp32} jb ahead4x
    {disp8} mov    edx,DWORD PTR [r15+rcx]
    {disp8} mov    DWORD PTR [r15+rbx],edx
    {rex} add ecx,0x4
    {rex} add ebx,0x4
    sub    r13,0x4
ahead4x:
    cmp    r13,0x2
    {disp32} jb ahead2x
    {disp8} movzx  edx,WORD PTR [r15+rcx]
    {disp8} mov    WORD PTR [r15+rbx],dx
    {rex} add ecx,0x2
    {rex} add ebx,0x2
    sub    r13,0x2
ahead2x:
    cmp    r13,0x1
    {disp32} jb ahead1x
    {disp8} movzx  edx,BYTE PTR [r15+rcx]
    {disp8} mov    BYTE PTR [r15+rbx],dl
    {rex} add ecx,0x1
    {rex} add ebx,0x1
    sub    r13,0x1
ahead1x:
    {disp32} jmp behind1x
behind:
    {disp8} lea    ecx,[rcx+r13]
    {disp8} lea    ebx,[rbx+r13]
    cmp    r13,0x10
    {disp32} jb behind1
behind16:
    sub    r14,0x1
    {disp32} jb STOP
    {rex} sub ecx,0x10
    {rex} sub ebx,0x10
    {disp8} movdqu xmm0,[r15+rcx]
    {disp8} movdqu [r15+rbx],xmm0
    sub    r13,0x10
    cmp    r13,0x10
    {disp32} jae behind16
behind1:
    cmp    r13,0x8
    {disp32} jb behind8x
    {rex} sub ecx,0x8
    {rex} sub ebx,0x8
    {disp8} mov    rdx,[r15+rcx]
    {disp8} mov    [r15+rbx],rdx
    sub    r13,0x8
behind8x:
    cmp    r13,0x4
    {disp32} jb behind4x
    {rex} sub ecx,0x4
    {rex} sub ebx,0x4
    {disp8} mov    edx,DWORD PTR [r15+rcx]
    {disp8} mov    DWORD PTR [r15+rbx],edx
    sub    r13,0x4
behind4x:
    cmp    r13,0x2
    {disp32} jb behind2x
    {rex} sub ecx,0x2
    {rex} sub ebx,0x2
    {disp8} movzx  edx,WORD PTR [r15+rcx]
    {disp8} mov    WORD PTR [r15+rbx],dx
    sub    r13,0x2
behind2x:
    cmp    r13,0x1
    {disp32} jb behind1x
    {rex} sub ecx,0x1
    {rex} sub ebx,0x1
    {disp8} movzx  edx,BYTE PTR [r15+rcx]
    {disp8} mov    BYTE PTR [r15+rbx],dl
    sub    r13,0x1
behind1x:
pasted:
    mov    r12,[r15+riz+0x28]
    mov    ebx,DWORD PTR [r15+riz+0x30]
    ret

# A function that made objects returns one: rdx = object, r13 = kind. Its memory becomes free.
# Bytes of its own move down to where it started. A list of its own keeps everything.
back:
    sub    r14,0x1
    {disp32} jb STOP
    mov    ecx,DWORD PTR [r15+rbx+0x10]
    cmp    r13,0x3
    mov    r13d,edx
    {disp32} je backlist
    cmp    r13,rcx
    {disp32} jb backold
    {disp32} je backstay
    mov    r13d,ecx
    mov    [r15+riz+0x30],rbx
    {rex} mov ebx,ecx
    {rex} mov ecx,edx
    shr    rdx,0x20
    shl    rdx,0x20
    or     r13,rdx
    shr    rdx,0x20
    {disp32} jmp move1
move16:
    sub    r14,0x1
    {disp32} jb STOP
move1:
    {disp8} movdqu xmm0,[r15+rcx]
    {disp8} movdqu [r15+rbx],xmm0
    {rex} add ecx,0x10
    {rex} add ebx,0x10
    sub    rdx,0x10
    {disp32} jns move16
    mov    ebx,DWORD PTR [r15+riz+0x30]
    mov    rdx,r13
backstay:
    {rex} mov ecx,edx
    mov    rax,rdx
    shr    rdx,0x20
    {rex} lea ecx,[rcx+rdx+0x7]
    {rex} and ecx,0xfffffff8
    {disp8} mov    [r15+riz],rcx
    ret
backlist:
    cmp    r13,rcx
    {disp32} jae backnone
backold:
    {disp8} mov    [r15+riz],rcx
backnone:
    mov    rax,rdx
    ret

# A list gets a newer object: rdx = list, r13 = object. Every function that started after the list and would
# release the object leaves behind what is older than the next function's own objects, or everything so far. ecx: from where.
pin:
    sub    r14,0x1
    {disp32} jb STOP
    mov    [r15+riz+0x30],rbx
    mov    [r15+riz+0x28],r12
    {rex} mov edx,edx
    mov    r13d,r13d
    {disp8} mov    ecx,DWORD PTR [r15+riz]
    {disp32} jmp pin1
pin16:
    sub    r14,0x1
    {disp32} jb STOP
pin1:
    mov    r12,[r15+rbx+0x10]
    cmp    r12,rdx
    {disp32} jbe pinned
    cmp    r12,r13
    {disp32} ja pin2
    mov    [r15+rbx+0x10],rcx
    {rex} sub ebx,0xd8
    {disp32} jmp pin16
pin2:
    mov    ecx,r12d
    {rex} sub ebx,0xd8
    {disp32} jmp pin16
pinned:
    mov    ebx,DWORD PTR [r15+riz+0x30]
    mov    r12,[r15+riz+0x28]
    ret

# put: rdx = value, r13 = kind.
put:
    sub    r14,0x1
    {disp32} jb STOP
    mov    [r15+riz+0x30],rbx
    mov    [r15+riz+0x28],r12
    mov    ebx,DWORD PTR [r15+riz+0x10]
    mov    r12,[r15+riz+0x18]
    sub    r12,rbx
    cmp    r13,0x1
    {disp32} jne puts
    cmp    rdx,0xff
    {disp32} ja range
    test   r12,r12
    {disp32} je outp
    {disp8} mov    BYTE PTR [r15+rbx],dl
    {rex} add ebx,0x1
    {disp32} jmp putx
puts:
    {rex} mov ecx,edx
    shr    rdx,0x20
    cmp    rdx,r12
    {disp32} ja long
    {disp8} lea    r12,[rbx+rdx]
    {disp32} jmp put1
put16:
    sub    r14,0x1
    {disp32} jb STOP
put1:
    {disp8} movdqu xmm0,[r15+rcx]
    {disp8} movdqu [r15+rbx],xmm0
    {rex} add ecx,0x10
    {rex} add ebx,0x10
    sub    rdx,0x10
    {disp32} jns put16
    mov    ebx,r12d
putx:
    mov    [r15+riz+0x10],rbx
    mov    ebx,DWORD PTR [r15+riz+0x30]
    mov    r12,[r15+riz+0x28]
    ret

# Too long for the output. Its steps are counted before it is refused, as the portable machine does.
long16:
    sub    r14,0x1
    {disp32} jb STOP
    sub    rdx,0x10
long:
    cmp    rdx,0x10
    {disp32} jae long16
    {disp32} jmp outp

# Stops, with the reason in al.
range:
    {rex} add eax,0xfffffffd
    {disp32} jmp STOP
mem:
    {rex} add eax,0x1
    {disp32} jmp STOP
fixed:
    {rex} add eax,0x5
    {disp32} jmp STOP
outp:
    {rex} add eax,0x4
    {disp32} jmp STOP
