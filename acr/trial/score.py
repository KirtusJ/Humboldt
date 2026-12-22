#!/usr/bin/env python3
"""Runs every answer on the hidden inputs. usage: score.py [ANSWERS]"""
from tasks import *
if not __debug__:sys.exit('Run Python without -O.')
frozen=dict(l.split() for l in open(HERE+'/INPUTS.txt'))
for t in TASKS:
    if digest(t)!=frozen[t]:sys.exit(f'the inputs of {t} are not the ones in INPUTS.txt')
A=(sys.argv[1] if len(sys.argv)>1 else HERE+'/answers')+'/';first=last=total=0
with tempfile.TemporaryDirectory() as tmp:
    f=folder(tmp+'/files')
    for d in sorted(os.listdir(A)):
        o=[]
        for t in TASKS:
            r=[]
            for n in (t+'.first.hn',t+'.hn'):
                if not os.path.exists(A+d+'/'+n):r.append(None);continue
                m=subprocess.run([H,'make',A+d+'/'+n,tmp+'/p.hb'],capture_output=True,text=True)
                r.append(None if m.returncode else (all(same(t,tmp+'/p.hb',i,f) for i in hidden(t)),os.path.getsize(tmp+'/p.hb')))
            a=[bool(x) and x[0] for x in r];total+=1;first+=a[0];last+=a[1]
            o.append(f"{t} {'first try' if a[0] and a[1] else 'repaired' if a[1] else 'wrong'} {r[1][1] if r[1] else 0} B")
        print(f'{d:10}',', '.join(o))
if total!=16 and len(sys.argv)<2:sys.exit(f'only {total} of 16 answers are here')
print(f'{first} of {total} right at the first attempt, {last} of {total} in the end')
