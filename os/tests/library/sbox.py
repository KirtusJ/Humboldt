# Checks the circuit for the S-box of AES and writes it as a Humboldt function with few registers
import re,random
C='''y14=x3^x5 y13=x0^x6 y9=x0^x3 y8=x0^x5 t0=x1^x2 y1=t0^x7 y4=y1^x3 y12=y13^y14 y2=y1^x0 y5=y1^x6 y3=y5^y8 t1=x4^y12 y15=t1^x5 y20=t1^x1 y6=y15^x7 y10=y15^t0 y11=y20^y9 y7=x7^y11 y17=y10^y11 y19=y10^y8 y16=t0^y11 y21=y13^y16 y18=x0^y16
t2=y12&y15 t3=y3&y6 t4=t3^t2 t5=y4&x7 t6=t5^t2 t7=y13&y16 t8=y5&y1 t9=t8^t7 t10=y2&y7 t11=t10^t7 t12=y9&y11 t13=y14&y17 t14=t13^t12 t15=y8&y10 t16=t15^t12 t17=t4^t14 t18=t6^t16 t19=t9^t14 t20=t11^t16 t21=t17^y20 t22=t18^y19 t23=t19^y21 t24=t20^y18
t25=t21^t22 t26=t21&t23 t27=t24^t26 t28=t25&t27 t29=t28^t22 t30=t23^t24 t31=t22^t26 t32=t31&t30 t33=t32^t24 t34=t23^t33 t35=t27^t33 t36=t24&t35 t37=t36^t34 t38=t27^t36 t39=t29&t38 t40=t25^t39
t41=t40^t37 t42=t29^t33 t43=t29^t40 t44=t33^t37 t45=t42^t41 z0=t44&y15 z1=t37&y6 z2=t33&x7 z3=t43&y16 z4=t40&y1 z5=t29&y7 z6=t42&y11 z7=t45&y17 z8=t41&y10 z9=t44&y12 z10=t37&y3 z11=t33&y4 z12=t43&y13 z13=t40&y5 z14=t29&y2 z15=t42&y9 z16=t45&y14 z17=t41&y8
t46=z15^z16 t47=z10^z11 t48=z5^z13 t49=z9^z10 t50=z2^z12 t51=z2^z5 t52=z7^z8 t53=z0^z3 t54=z6^z7 t55=z16^z17 t56=z12^t48 t57=t50^t53 t58=z4^t46 t59=z3^t54 t60=t46^t57 t61=z14^t57 t62=t52^t58 t63=t49^t58 t64=z4^t59 t65=t61^t62 t66=z1^t63 s0=t59^t63 s6=t56^~t62 s7=t48^~t60 t67=t64^t65 s3=t53^t66 s4=t51^t66 s5=t47^t65 s1=t64^~s3 s2=t55^~t67'''.split()
def table():
    p=q=1; s=[0]*256
    while 1:
        p=(p^(p<<1)^(0x11b if p&128 else 0))&255
        for k in(1,2,4): q^=(q<<k)&255
        if q&128: q^=9
        x=q; r=0
        for i in range(5): r^=((x<<i)|(x>>(8-i)))&255
        s[p]=r^0x63
        if p==1: break
    s[0]=0x63; return s
S=table()
def run(x):
    v={f'x{i}':x>>(7-i)&1 for i in range(8)}
    for c in C: a,b=c.split('='); v[a]=eval(b.replace('~','1^'),{},v)&1
    return sum(v[f's{i}']<<(7-i) for i in range(8))
bad=[x for x in range(256) if run(x)!=S[x]]; print('wrong for',len(bad))
# registers: R names; the farthest next use leaves. x_i is q[7-i], s_i goes there too
R=list('abcdefghijk'); ops=[(c.split('=')[0],re.findall(r'[a-z]\d+',c.split('=')[1]),'&' if '&' in c else '^','~' in c) for c in C]
use={}
for i,(d,a,_,_) in enumerate(ops):
    for n in a: use.setdefault(n,[]).append(i)
out=[]; reg={}; mem={f'x{i}':(7-i)*8 for i in range(8)}; free=[k*8 for k in range(8,60)][::-1]
def nxt(n,i): return next((u for u in use.get(n,[]) if u>=i),10**9)
def get(i,keep):
    r=[x for x in R if x not in reg.values()]
    if r: return r[0]
    n=max((n for n in reg if n not in keep),key=lambda n:nxt(n,i)); 
    if nxt(n,i)<10**9 and n not in mem: mem[n]=free.pop(); out.append(f'set8(q, {mem[n]}, {reg[n]})')
    return reg.pop(n)
def drop(i):
    for n in [n for n in reg if nxt(n,i)==10**9 and not re.match('s[0-7]$',n)]: reg.pop(n)
    for n in [n for n in mem if nxt(n,i)==10**9 and n[0] not in 'xs']: free.append(mem.pop(n))
top=0
for i,(d,a,o,neg) in enumerate(ops):
    for n in a:
        if n not in reg: r=get(i,a); reg[n]=r; out.append(f'{r} = get8(q, {mem[n]})')
    A,B=reg[a[0]],reg[a[1]]; drop(i+1); r=get(i+1,[]); reg[d]=r; out.append(f'{r} = {A} {o} {B}'+(' ^ -1' if neg else '')); 
    top=max(top,max(mem.values()))
# the results: all of x is read before any is written, since s0 comes after the last use of x
last=max(use[f'x{i}'][-1] for i in range(8)); 
for n in [f's{i}' for i in range(8)]:
    r=reg.get(n)
    if r is None: raise SystemExit('spilled '+n)
for i in range(8): out.append(f'set8(q, {(7-i)*8}, {reg["s%d"%i]})')
print('memory up to',top+8,'lines',len(out)); lines=[]; cur='   '
for s in out:
    if len(cur)+len(s)>118: lines.append(cur); cur='   '
    cur+=' '+s
lines.append(cur); print('\n'.join(lines))
