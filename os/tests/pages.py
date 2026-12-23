"""pages.py IMAGE: looks from outside, through the emulator, at what each running program can reach. No page may be both
writable and executable, nothing of the gate may be open to a program, and no program may see the memory of another, but
for what is lent."""
import collections, random, sys
from vm import *
v = VM(disk(sys.argv[1]), name='pages'); v.until('ready after'); time.sleep(1); v.open('term'); v.type('run /programs/primes.txt\n'); [v.open(p) for p in ('clock', 'system', 'files', 'text', 'web')]
seen={}; owner=collections.defaultdict(set); wx=open_=0; e=time.time()+90
while time.time()<e:
    v.do('stop'); r=v.do('info registers'); c=re.search(r'CR3=(\w+)',r).group(1); cr0,cr4,efer=[int(re.search(k+r'=(\w+)',r).group(1),16) for k in('CR0','CR4','EFER')]
    if c not in seen:
        rows=re.findall(r'([0-9a-f]{16}): ([0-9a-f]{16}) (\S+)',v.do('info tlb')); n=collections.Counter()
        for a,p,f in rows:
            u='U' in f; w='W' in f; x=f[0]!='X'; big='P' in f; n[('user ' if u else 'gate ')+('w' if w else 'r')+('x' if x else '-')+(' large' if big else '')]+=1
            if w and x and int(a,16)>=1<<47:
                # a level above can forbid it for all below
                t=int(re.search(r'0x([0-9a-f]{16})',v.do('xp /1gx 0x%x'%(int(c,16)+(int(a,16)>>39&511)*8)).split('\n')[1]).group(1),16)
                if t>>63: x=False; n['gate wx large']-=1; n['gate w- large (above)']+=1
            if w and x: wx+=1; print('writable and executable',a,p,f)
            if u and int(a,16)>=1<<47: open_+=1; print('gate open to programs',a,f)
            if u and w: owner[p].add((c,a))
        seen[c]=n
    v.do('cont'); random.choice([lambda: v.move(random.randrange(1200), random.randrange(700)), lambda: v.key(random.choice(['a', 'down', 'ret', 'alt-tab'])), lambda: time.sleep(random.random() * .02)])()
print('CR0.WP',cr0>>16&1,'SMEP',cr4>>20&1,'SMAP',cr4>>21&1,'UMIP',cr4>>11&1,'NX',efer>>11&1)
for c,n in seen.items(): print(c,dict(n))
two=[p for p,o in owner.items() if len({c for c,_ in o})>1]; print(len(seen),'programs seen;',len(owner),'pages they can write, of these',len(two),'by two of them (lent)')
bad=[(p,o) for p,o in owner.items() if len({c for c,_ in o})>1 and not all(0x280000000<=int(a,16)<0x2a0000000 for _,a in o)]; print(len(bad),'shared outside of the place for sheets',bad[:3]); print('writable and executable:',wx,' gate open:',open_); v.end(); sys.exit(bool(wx or open_ or bad))
