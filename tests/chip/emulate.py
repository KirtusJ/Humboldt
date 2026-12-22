#!/usr/bin/env python3
"""Runs the chip builds in an emulator and compares each answer with the desktop command.

usage: pip install unicorn, then tests/chip/emulate.py OUT, with OUT from build.sh"""
import subprocess,struct,sys,os
from unicorn import *; from unicorn.arm_const import *
from unicorn import riscv_const as RV
R=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))));H=R+'/humboldt';P=R+'/programs/'
def syms(f): return {l.split()[-1]:int(l.split()[0],16) for l in subprocess.run(['nm',f],capture_output=True,text=True).stdout.splitlines() if len(l.split())==3}
def load(uc,f):
    b=open(f,'rb').read();ph=struct.unpack_from('<I',b,28)[0];n=struct.unpack_from('<H',b,44)[0]
    for i in range(n):
        t,o,v,p,fs,ms,fl,al=struct.unpack_from('<8I',b,ph+32*i)
        if t==1 and fs and v>=0x7f00000: uc.mem_write(v,b[o:o+fs])
class Chip:
    def __init__(s,d,arch):
        s.arm=arch!='rv';s.S=syms(d+'/heater.elf')
        if s.arm:
            s.u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS);s.u.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_M4 if arch=='m4' else UC_CPU_ARM_CORTEX_M0)
            s.SP,s.LR,s.A=UC_ARM_REG_SP,UC_ARM_REG_LR,[UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3]
        else:
            s.u=Uc(UC_ARCH_RISCV,UC_MODE_RISCV32);s.SP,s.LR,s.A=RV.UC_RISCV_REG_SP,RV.UC_RISCV_REG_RA,[RV.UC_RISCV_REG_A0+i for i in range(8)]
        s.u.mem_map(0x7f00000,0x200000);s.u.mem_map(0x20000000,0x80000);s.u.mem_map(0x30000000,0x40000);load(s.u,d+'/heater.elf')
        s.n=0;s.low=0
        def hook(u,a,z,x):
            s.n+=1;p=u.reg_read(s.SP);s.low=min(s.low,p)
        s.u.hook_add(UC_HOOK_CODE,hook)
    def call(s,f,*a):
        sp=0x20080000-256;s.n=0;s.low=sp;s.u.reg_write(s.SP,sp)
        k=len(s.A)
        for r,v in zip(s.A,a):s.u.reg_write(r,v&0xffffffff)
        if len(a)>k:s.u.mem_write(sp,struct.pack('<%dI'%len(a[k:]),*a[k:]))
        end=0x8020000;s.u.reg_write(s.LR,end|(1 if s.arm else 0));s.u.emu_start(s.S[f]|(1 if s.arm else 0),end)
        v=s.u.reg_read(s.A[0]);return v-(v>>31<<32),s.n,sp-s.low
    def run(s,file,inp,keep=b'',mem=2048,steps=10**9):
        s.u.mem_write(0x30000000,file);s.u.mem_write(0x30010000,inp or b'\0');s.u.mem_write(0x20020000,keep+b'\0');s.u.mem_write(0x20021000,bytes(16)) # no host callbacks
        R=0x20022000
        _,n,st=s.call('humboldt_run',R,0x30000000,len(file),0x30010000,len(inp),0x20020000,len(keep),0x20030000,mem,steps,0x20021000)
        a,left,at,why,has=struct.unpack('<qIHB?',s.u.mem_read(R,16));return (a if has else None),why,at,n,st,steps-left
if __name__=='__main__':
    if len(sys.argv)!=2:sys.exit(__doc__)
    csv=(b'name,note,n\n'+b'"Ann","said ""hi""\nthen left",3\nBob,plain,14\n'*40)[:1600]
    text=b'the quick brown fox jumps over the lazy dog '*10
    for d,a,nm in(('thumbv7em-none-eabi','m4','Cortex-M4'),('thumbv6m-none-eabi','m0','Cortex-M0+'),('riscv32imc-unknown-none-elf','rv','RISC-V')):
        c=Chip(sys.argv[1]+'/'+d,a);print('==',nm)
        for p,i,k in(('thermostat',struct.pack('<h',150),b'\0\0'),('crc32',text,b''),('words',text,b''),('rows',csv,b'')):
            f=open(P+p+'.hb','rb').read();want=subprocess.run([H,'run',P+p+'.hb','-'],input=i,capture_output=True).stdout.decode().strip()
            v,why,at,n,st,used=c.run(f,i,k);_,_,_,n0,_,_=c.run(f,i,k,steps=0)
            assert str(v)==want
            print(f'{p:11} answer {v} {"as on the desktop" if str(v)==want else "WRONG, the desktop says "+want} instructions {n} of which check {n0}, {n/len(i):.0f} per input byte, stack {st}')
        # a damaged file and a tiny memory
        f=bytearray(open(P+'thermostat.hb','rb').read());f[7]=4;a=c.run(bytes(f),b'ab',b'\0\0');b=c.run(open(P+'thermostat.hb','rb').read(),b'ab',b'\0\0',mem=8);assert a[1:3]==(3,7) and b[1]==11;print('a damaged program and one with too little memory are refused')
        g=open(P+'thermostat.hb','rb').read();c.u.mem_write(0x30000000,g);print('heater_replace',c.call('heater_replace',0x30000000,len(g))[:2],'heater_step(15.0)',c.call('heater_step',150)[:2])
