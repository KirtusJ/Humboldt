# The part of the gate for Windows 10 and later. It uses documented functions of kernel32 and ntdll only.
# Differences to Linux: memory for objects and output is asked for when it is touched first, because Windows counts
# all that is asked for, and links inside a folder are not followed at all.
SORRY:
    .ascii "humboldt cannot run here. It reserves 40 GiB of address space, which it does not fill, and something does not allow that.\r\n"
SORRYEND:

.macro api name
    mov   eax, OFFSET (I_\name - IAT) / 8
    call  function
.endm
# Call a function of the system with rcx, rdx, r8, r9 and, behind them, what MORE holds.
function:
    push  rbp
    mov   rbp, rsp
    and   rsp, -16
    mov   r10d, 7
    lea   r11, [rip + MORE]
1:  push  qword ptr [r11 + r10*8]
    dec   r10d
    jns   1b
    sub   rsp, 32
    lea   r10, [rip + IAT]
    call  [r10 + rax*8]
    mov   rsp, rbp
    pop   rbp
    ret

# Windows reports what went wrong on the stack of the code that did it. So code that uses up its stack in cell r12 has
# to hit something before the end: a page that reports the first touch, and behind it 64 KiB for the report.
cushion:
    movabs rcx, STACK + 0x10000
    add   rcx, r12
    mov   edx, 0x1000
    mov   r8d, 0x104                    # read, write, report once
    lea   r9, [rip + GOT]
    api   VirtualProtect
    ret

# Reserve rsi bytes of address space: rax. Faults end the cell they happen in.
os_begin:
    lea   rbx, [rip + STD]
    xor   ebp, ebp
1:  lea   ecx, [rbp + 10]
    neg   ecx                           # -10, -11, -12
    api   GetStdHandle
    mov   [rbx + rbp*8], rax
    cmp   ebp, 2
    je    2f
    mov   rcx, rax                      # input and output are not for commands that are started here
    mov   edx, 1
    xor   r8d, r8d
    api   SetHandleInformation
2:  inc   ebp
    cmp   ebp, 3
    jb    1b
    api   GetConsoleOutputCP
    mov   [rip + PAGECODE], eax
    mov   ecx, 65001                    # output is UTF-8
    api   SetConsoleOutputCP
    xor   ecx, ecx
    mov   rdx, rsi
    mov   r8d, 0x2000                   # reserve
    mov   r9d, 1                        # no access
    api   VirtualAlloc
    test  rax, rax
    jz    die
    push  rax
    mov   ecx, 1
    lea   rdx, [rip + handler]
    api   AddVectoredExceptionHandler
    pop   rax
    ret

# Windows calls this on the stack of the code that did something wrong. No received code can reach that stack.
handler:
    push  rbx
    mov   rdx, [rcx]                    # what happened
    mov   rbx, [rcx + 8]                # all registers
    mov   eax, [rdx]
    cmp   eax, 0x80000001               # the end of a stack
    je    2f
    sub   eax, 0xc0000005               # from protected memory to a forbidden instruction
    cmp   eax, 0x91
    ja    handler_pass
    # Only if it happened in a cell, in a function behind the last cell, or in the gate itself
2:  mov   r8, [rbx + 0xf8]
    mov   r10, [rip + CELL0]
    movabs r11, CELL * (CELLS + 1)
    mov   r9, r8
    sub   r9, r10
    cmp   r9, r11
    jb    1f
    lea   r9, [rip + _start]
    sub   r8, r9
    cmp   r8, OFFSET GATEEND - _start
    jae   handler_pass
1:  test  eax, eax
    jnz   handler_end
    cmp   qword ptr [rdx + 0x20], 8     # it tried to run what is not code
    je    handler_end
    # Memory of a cell that it may use, but that nobody asked for yet?
    movabs r11, CELL * CELLS
    mov   rcx, [rdx + 0x28]
    mov   rdx, rcx
    sub   rdx, r10
    cmp   rdx, r11
    jae   handler_end
    mov   r8, rdx
    movabs r9, ~(CELL - 1)
    and   r8, r9
    add   r8, r10                       # the cell
    movabs r9, PAGE
    add   r9, r8
    sub   rcx, r8                       # the place in it
    mov   edx, HEAP
    mov   rax, [r9 + MEMORY]
    cmp   rcx, rdx
    jae   2f
    mov   edx, OUT
    mov   rax, [r9 + OUTPUT]
2:  add   rax, 32 + 4095
    and   rax, -4096
    sub   rcx, rdx
    jb    handler_end
    cmp   rcx, rax
    jae   handler_end
    and   rcx, -0x100000                # a mebibyte, or what is left
    sub   rax, rcx
    mov   r9d, 0x100000
    cmp   rax, r9
    cmova rax, r9
    add   rcx, rdx
    add   rcx, r8
    mov   rdx, rax
    call  commit
    test  rax, rax
    jz    handler_end
    or    eax, -1                       # go on with the same instruction
    pop   rbx
    ret
handler_end:
    lea   rax, [rip + fault]
    mov   [rbx + 0xf8], rax
    or    eax, -1
    pop   rbx
    ret
handler_pass:
    xor   eax, eax
    pop   rbx
    ret

# Memory for rdx bytes at rcx, readable and writable. rax is 0 if there is none.
commit:
    mov   r8d, 0x1000
    mov   r9d, 4
    api   VirtualAlloc
    ret
os_clear:
    mov   rcx, rdi
    mov   rdx, rsi
    mov   r8d, 0x4000                   # give back, stay reserved
    api   VirtualFree
    ret
os_open:
    mov   rcx, rdi
    mov   rdx, rsi
    call  commit
    test  rax, rax
    jz    lacking
later:
    ret
os_code:
    mov   rcx, rdi
    mov   rdx, rsi
    mov   r8d, 0x20                     # read and run
    lea   r9, [rip + GOT]
    api   VirtualProtect
    test  eax, eax
    jz    lacking
    ret

# The handle for edi: 0, 1 and 2 are input, output and errors.
handle:
    mov   ecx, edi
    cmp   edi, 3
    jae   1f
    lea   rax, [rip + STD]
    mov   rcx, [rax + rdi*8]
1:  ret
os_read:
    mov   eax, 0x100000
    cmp   edx, eax
    cmova edx, eax
    push  rdx
    mov   rcx, rsi
    call  commit
    pop   r8
    test  rax, rax
    jz    lacking
    call  handle
    mov   rdx, rsi
    lea   r9, [rip + GOT]
    and   qword ptr [rip + MORE], 0
    api   ReadFile
    test  eax, eax
    mov   eax, [rip + GOT]
    jnz   1f
    api   GetLastError
    cmp   eax, 109                      # the other side of a pipe is gone, so this is the end
    mov   eax, 0
    je    1f
    or    rax, -1
1:  ret
os_write:
    call  handle
    mov   r8d, 0x100000
    cmp   edx, r8d
    cmovb r8d, edx
    mov   rdx, rsi
    lea   r9, [rip + GOT]
    and   qword ptr [rip + MORE], 0
    api   WriteFile
    test  eax, eax
    mov   eax, [rip + GOT]
    jnz   1f
    or    rax, -1
1:  ret
os_close:
    mov   ecx, edi
    api   CloseHandle
    ret
os_quit:
    mov   ecx, [rip + PAGECODE]
    api   SetConsoleOutputCP
    mov   ecx, edi
    api   ExitProcess

os_clock:
    lea   rcx, [rip + GOT]
    api   GetSystemTimeAsFileTime       # tenths of microseconds since 1601
    mov   rax, [rip + GOT]
    xor   edx, edx
    mov   ecx, 10000
    div   rcx
    movabs rcx, 11644473600000
    sub   rax, rcx
    ret
os_random:
    mov   rbx, rsi
    test  rsi, rsi
    jz    1f
    mov   rcx, rdi
    mov   rdx, rsi
    call  commit
    test  rax, rax
    jz    lacking
    lea   rcx, [rip + BCRYPT]
    xor   edx, edx
    mov   r8d, 0x800                    # only from the folder of the system
    api   LoadLibraryExA
    test  rax, rax
    jz    refuse
    mov   rcx, rax
    lea   rdx, [rip + GENRANDOM]
    api   GetProcAddress
    test  rax, rax
    jz    refuse
    xor   ecx, ecx
    mov   rdx, rdi
    mov   r8d, ebx
    mov   r9d, 2                        # the generator of the system
    push  rbp
    mov   rbp, rsp
    and   rsp, -16
    sub   rsp, 32
    call  rax
    mov   rsp, rbp
    pop   rbp
    test  eax, eax
    js    refuse
1:  ret
BCRYPT:
    .asciz "bcrypt.dll"
GENRANDOM:
    .asciz "BCryptGenRandom"

# The text at rcx, UTF-8 and ended by a zero, becomes UTF-16 at WIDE. eax characters with the zero, or 0.
widen:
    mov   r8, rcx
    mov   ecx, 65001
    mov   edx, 8                        # nothing that is not UTF-8
    or    r9d, -1
    lea   rax, [rip + WIDE]
    mov   [rip + MORE], rax
    mov   qword ptr [rip + MORE + 8], 32767
    api   MultiByteToWideChar
    ret

os_openfile:
    mov   r12d, edx                     # for what. The callers set r12 only after this
    lea   rcx, [rip + NAME]
    call  widen
    test  eax, eax
    jz    openfile_no
    lea   rbx, [rip + ASKED]
    test  esi, esi
    jnz   openfile_inside
    # Any file, as the user names it
    cmp   r12d, 2
    jne   1f
    lea   rcx, [rip + WIDE]
    api   GetFileAttributesW
    cmp   eax, -1
    je    openfile_no
    test  al, 0x10                      # a folder
    jz    openfile_no
1:  lea   rcx, [rip + WIDE]
    mov   edx, [rbx + r12*4]
    mov   r8d, 7                        # others may use it too
    xor   r9d, r9d
    mov   eax, [rbx + r12*4 + 12]
    mov   [rip + MORE], rax
    mov   eax, [rbx + r12*4 + 24]
    mov   [rip + MORE + 8], rax
    mov   [rip + MORE + 16], r9
    api   CreateFileW
    ret
openfile_no:
    or    rax, -1
    ret
openfile_inside:
    # The name must stay in the folder. Windows gives no meaning to .. here, but other file systems may.
    # No part may be empty or end in a dot or a space, which other programs would cut off, or be the name of a device.
    # A colon would name a stream of the file.
    lea   edx, [rax*2 - 2]              # length of the name
    lea   r8, [rip + WIDE]
    mov   r11, r8                       # where the part begins
    mov   r9d, 1                        # nothing yet, or a dot or a space last
1:  movzx eax, word ptr [r8]
    cmp   eax, '/'
    jne   2f
    mov   eax, '\\'
    mov   [r8], ax
2:  add   r8, 2
    cmp   eax, ':'
    je    openfile_no
    cmp   eax, '\\'
    je    3f
    test  eax, eax
    je    3f
    mov   r9d, 1
    cmp   eax, '.'
    je    1b
    cmp   eax, ' '
    je    1b
    xor   r9d, r9d
    jmp   1b
3:  test  r9d, r9d
    jnz   openfile_no
    # con, prn, aux, nul, com0 to com9 and lpt0 to lpt9, alone or before a dot or a space
    mov   r9d, eax
    xor   r10d, r10d
    mov   ecx, 3
4:  movzx eax, word ptr [r11]
    add   r11, 2
    or    eax, 0x20
    shl   r10d, 8
    add   r10d, eax
    dec   ecx
    jnz   4b
    cmp   r10d, 0x636f6d
    je    5f
    cmp   r10d, 0x6c7074
    je    5f
    cmp   r10d, 0x636f6e
    je    6f
    cmp   r10d, 0x70726e
    je    6f
    cmp   r10d, 0x617578
    je    6f
    cmp   r10d, 0x6e756c
    je    6f
    jmp   7f
5:  movzx eax, word ptr [r11]
    add   r11, 2
    sub   eax, '0'
    cmp   eax, 9
    ja    7f
6:  movzx eax, word ptr [r11]
    test  eax, eax
    jz    openfile_no
    cmp   eax, '\\'
    je    openfile_no
    cmp   eax, '/'
    je    openfile_no
    cmp   eax, '.'
    je    openfile_no
    cmp   eax, ' '
    je    openfile_no
7:  mov   r11, r8
    test  r9d, r9d
    mov   r9d, 1
    jnz   1b
    lea   r8, [rip + SCRATCH]
    mov   [r8 + 64], dx                 # the name: length, room, place
    mov   [r8 + 66], dx
    lea   rax, [rip + WIDE]
    mov   [r8 + 72], rax
    mov   qword ptr [r8], 48            # what is asked for: size, folder, name
    mov   eax, edi
    mov   [r8 + 8], rax
    lea   rax, [r8 + 64]
    mov   [r8 + 16], rax
    mov   qword ptr [r8 + 24], 0x1040   # upper and lower case are the same, no links
    xor   eax, eax
    mov   [r8 + 32], rax
    mov   [r8 + 40], rax
    lea   r9, [rip + MORE]
    mov   [r9], rax
    mov   qword ptr [r9 + 8], 0x80
    mov   qword ptr [r9 + 16], 7
    mov   eax, [rbx + r12*4 + 36]
    mov   [r9 + 24], rax
    mov   eax, [rbx + r12*4 + 48]
    mov   [r9 + 32], rax
    xor   eax, eax
    mov   [r9 + 40], rax
    mov   [r9 + 48], rax
    lea   rcx, [rip + GOT]
    mov   edx, [rbx + r12*4]
    or    edx, 0x100000                 # wait for each step
    lea   r9, [r8 + 80]
    api   NtCreateFile
    test  eax, eax
    js    openfile_no
    mov   eax, [rip + GOT]
    ret
.balign 4
ASKED:                                  # for reading, writing, a folder
    .long 0x80000000, 0x40000000, 0x21
    .long 3, 2, 3                       # existing. A new one, or an empty one in its place
    .long 0x80, 0x80, 0x02000000
    .long 1, 5, 1                       # the same for NtCreateFile
    .long 0x60, 0x60, 0x21              # not a folder, not a folder, a folder

# 5: the whole command line as one text if it is asked for -1, otherwise nil. The command finds its words.
argument:
    call  own
    cmp   qword ptr [rbp], -1
    jne   nothing
    call  room
    mov   ebx, 0x20000
    cmp   edx, ebx
    jb    full
    mov   rcx, rdi
    mov   edx, ebx
    call  commit
    test  rax, rax
    jz    full
    api   GetCommandLineW
    mov   r8, rax
    lea   rax, [rip + MORE]
    mov   [rax], rdi
    mov   [rax + 8], rbx
    xor   edx, edx
    mov   [rax + 16], rdx
    mov   [rax + 24], rdx
    mov   ecx, 65001
    or    r9d, -1
    api   WideCharToMultiByte
    test  eax, eax
    jz    nothing
    lea   ecx, [rax - 1]
    jmp   object

# A second wall, in case the first has a hole: this process can start no other, and cannot use the part of the
# system that draws windows. Windows has no way to forbid opening files.
os_lock:
    mov   dword ptr [rip + GOT], 1
    mov   ecx, 13                       # ProcessChildProcessPolicy
    call  1f
    mov   ecx, 4                        # ProcessSystemCallDisablePolicy
1:  lea   rdx, [rip + GOT]
    mov   r8d, 4
    api   SetProcessMitigationPolicy
    ret

# 7: start another command. First its words, each ended by a zero byte, then its input.
# Answers its output and one more byte, its exit status, or 255 if that is larger, or 127 if there is no such command.
start:
    mov   edi, 1
    call  bytes
    xor   edi, edi
    call  bytes
    cmp   ecx, 4000
    ja    refuse
    test  ecx, ecx
    jz    refuse
    mov   edx, ecx
    lea   rdi, [rip + NAME]
    rep   movsb
    mov   byte ptr [rdi], 0             # the last word may lack its zero byte
    # A batch file is run by cmd.exe, which reads its words in a way nobody can quote safely. Dots and spaces
    # at the end of the name do not count.
    lea   rsi, [rip + NAME]
    mov   rdi, rsi
1:  lodsb
    test  al, al
    jz    2f
    cmp   al, '"'
    je    refuse
    cmp   al, '.'
    je    1b
    cmp   al, ' '
    je    1b
    mov   rdi, rsi                      # behind the last other character
    jmp   1b
2:  lea   rax, [rip + NAME + 4]
    cmp   rdi, rax
    jb    3f                            # too short for that
    mov   eax, [rdi - 4]
    or    eax, 0x20202000
    cmp   eax, 0x7461622e               # .bat
    je    refuse
    cmp   eax, 0x646d632e               # .cmd
    je    refuse
3:  # One line from the words, quoted so that programs find the same words in it.
    lea   rsi, [rip + NAME]
    lea   r8, [rsi + rdx]               # the end
    lea   rdi, [rip + LINE]
3:  mov   rdx, rsi
    xor   ebx, ebx                      # needs quotes
    cmp   byte ptr [rsi], 0
    sete  bl
4:  lodsb
    test  al, al
    jz    5f
    cmp   al, ' '
    je    6f
    cmp   al, 9
    je    6f
    cmp   al, '"'
    jne   4b
6:  mov   bl, 1
    jmp   4b
5:  mov   rsi, rdx
    mov   al, '"'
    test  bl, bl
    jz    7f
    stosb
7:  xor   ecx, ecx                      # backslashes just written
8:  lodsb
    test  al, al
    jz    1f
    cmp   al, '"'
    je    9f
    stosb
    cmp   al, 92
    jne   7b
    inc   ecx
    jmp   8b
9:  inc   ecx
    mov   al, 92
    rep   stosb
    mov   al, '"'
    stosb
    jmp   7b
1:  test  bl, bl
    jz    2f
    mov   al, 92
    rep   stosb
    mov   al, '"'
    stosb
2:  mov   al, ' '
    stosb
    cmp   rsi, r8
    jb    3b
    mov   byte ptr [rdi - 1], 0
    lea   rcx, [rip + LINE]
    call  widen
    test  eax, eax
    jz    refuse
    # Its input goes to a file that goes away by itself, so nobody waits for anybody.
    lea   rbx, [rip + SCRATCH]
    lea   rdi, [rbx + 32]
    xor   eax, eax
    mov   ecx, 20
    rep   stosq
    mov   dword ptr [rbx], 24           # who may use a new handle: the other process too
    mov   qword ptr [rbx + 8], 0
    mov   dword ptr [rbx + 16], 1
    mov   ecx, 300
    lea   rdx, [rip + LINE + 0x4000]
    api   GetTempPathW
    dec   eax
    cmp   eax, 298
    ja    refuse
    lea   rcx, [rip + LINE + 0x4000]
    lea   rdx, [rip + PREFIX]
    xor   r8d, r8d
    lea   r9, [rip + LINE + 0x4800]
    api   GetTempFileNameW
    test  eax, eax
    jz    refuse
    lea   rcx, [rip + LINE + 0x4800]
    mov   edx, 0xc0000000
    mov   r8d, 4
    mov   r9, rbx
    mov   qword ptr [rip + MORE], 2
    mov   qword ptr [rip + MORE + 8], 0x04000100
    and   qword ptr [rip + MORE + 16], 0
    api   CreateFileW
    cmp   rax, -1
    je    refuse
    mov   r12d, eax
    mov   edi, 1
    call  bytes
    mov   edx, ecx
    mov   edi, r12d
    call  writeall
    test  eax, eax
    jz    crowded
    mov   ecx, r12d
    xor   edx, edx
    xor   r8d, r8d
    xor   r9d, r9d
    api   SetFilePointer
    lea   rcx, [rip + GOT]              # reading and writing end of a pipe
    lea   rdx, [rip + GOT + 8]
    mov   r8, rbx
    xor   r9d, r9d
    api   CreatePipe
    test  eax, eax
    jz    start_no
    mov   ecx, [rip + GOT]
    mov   edx, 1
    xor   r8d, r8d
    api   SetHandleInformation
    lea   rdi, [rbx + 32]               # how to start it, 104 bytes, and behind it what was started
    mov   dword ptr [rdi], 104
    mov   dword ptr [rdi + 60], 0x100
    mov   eax, r12d
    mov   [rdi + 80], rax
    mov   eax, [rip + GOT + 8]
    mov   [rdi + 88], rax
    mov   rax, [rip + STD + 16]
    mov   [rdi + 96], rax
    lea   rdx, [rip + MORE]
    xor   ecx, ecx
    mov   qword ptr [rdx], 1
    mov   [rdx + 8], rcx
    mov   [rdx + 16], rcx
    mov   [rdx + 24], rcx
    mov   [rdx + 32], rdi
    lea   rax, [rdi + 104]
    mov   [rdx + 40], rax
    lea   rdx, [rip + WIDE]
    xor   r8d, r8d
    xor   r9d, r9d
    api   CreateProcessW
    mov   ebx, eax
    call  shut
    mov   r12d, [rip + GOT + 8]
    call  shut
    mov   r12d, [rip + GOT]
    call  room
    mov   rsi, rdi
    mov   rbp, rdi
    test  ebx, ebx
    jnz   3f
    call  shut
    mov   edi, 127
    jmp   5f
3:  mov   edi, r12d
    test  edx, edx
    jz    4f
    push  rdx
    call  os_read
    pop   rdx
    test  rax, rax
    jle   4f
    add   rsi, rax
    sub   edx, eax
    jmp   3b
4:  # It ends, or can write no more. Either way it is waited for.
    push  rdx
    call  shut
    lea   rbx, [rip + SCRATCH + 32 + 104]
    cmp   dword ptr [rsp], 0            # it has more to say than fits, and might never notice
    jne   1f
    mov   rcx, [rbx]
    mov   edx, 1
    api   TerminateProcess
1:  mov   rcx, [rbx]
    or    edx, -1
    api   WaitForSingleObject
    mov   rcx, [rbx]
    lea   rdx, [rip + GOT]
    api   GetExitCodeProcess
    mov   edi, [rbx]
    call  os_close
    mov   edi, [rbx + 8]
    call  os_close
    mov   edi, [rip + GOT]
    mov   eax, 255
    cmp   edi, eax
    cmova edi, eax
    pop   rdx
    test  edx, edx
    jz    full
5:  mov   rcx, rsi
    mov   edx, 1
    call  commit                        # room for one byte more. Every object has 32 behind the end of memory
    mov   [rsi], dil
    mov   rcx, rsi
    sub   ecx, ebp
    inc   ecx
    jmp   object
start_no:
    call  shut
    jmp   refuse
PREFIX:
    .short 'h', 'b', 0
    .balign 4
GATEEND:

# What Windows needs to find those functions. It writes their addresses to IAT when the program starts.
.section .imports, "a"
    .long NAMES32, 0, 0, KERNEL32, IAT
    .long NAMESNT, 0, 0, NTDLL, IATNT
    .long 0, 0, 0, 0, 0
    .long OFFSET IATEND - IAT
.macro imports m
    \m    CloseHandle
    \m    CreateFileW
    \m    CreatePipe
    \m    CreateProcessW
    \m    ExitProcess
    \m    AddVectoredExceptionHandler
    \m    GetCommandLineW
    \m    GetConsoleOutputCP
    \m    GetExitCodeProcess
    \m    GetFileAttributesW
    \m    GetLastError
    \m    GetProcAddress
    \m    GetStdHandle
    \m    GetSystemTimeAsFileTime
    \m    GetTempFileNameW
    \m    GetTempPathW
    \m    LoadLibraryExA
    \m    MultiByteToWideChar
    \m    ReadFile
    \m    SetConsoleOutputCP
    \m    SetFilePointer
    \m    SetHandleInformation
    \m    SetProcessMitigationPolicy
    \m    TerminateProcess
    \m    VirtualAlloc
    \m    VirtualFree
    \m    VirtualProtect
    \m    WaitForSingleObject
    \m    WideCharToMultiByte
    \m    WriteFile
.endm
.macro entry name
I_\name:
    .long N_\name, 0
.endm
.macro again name
    .long N_\name, 0
.endm
.macro called name
N_\name:
    .short 0
    .asciz "\name"
.endm
IAT:
    imports entry
    .quad 0
IATNT:
    entry NtCreateFile
    .quad 0
IATEND:
NAMES32:
    imports again
    .quad 0
NAMESNT:
    again NtCreateFile
    .quad 0
    imports called
    called NtCreateFile
KERNEL32:
    .asciz "KERNEL32.dll"
NTDLL:
    .asciz "ntdll.dll"
    .balign 4
ARCHIVE:
