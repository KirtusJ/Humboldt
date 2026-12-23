# fat.py make DIR SEED: disks with FAT, and a script of things to do with them. fat.py check DIR: is all as it should be afterwards?
import sys,os,random,subprocess,pickle,struct
D=sys.argv[2]; os.makedirs(D,exist_ok=True)
VOLS=[('SMALL',12,2048,[]),('MIDDLE',16,34000,['-F','16']),('LARGE',32,40000,['-F','32','-s','1']),('PARTED',32,300000,['-F','32','-s','8'])]
def made(n,seed): return b''.join(struct.pack('<Q',(i+1)*seed&(1<<64)-1) for i in range(n//8+1))[:n]
def path(i): return f'{D}/{VOLS[i][0]}.img'
if sys.argv[1]=='make':
    R=random.Random(int(sys.argv[3])); out=[]; models=[]
    for i,(name,bits,kb,opt) in enumerate(VOLS):
        p=path(i); open(p,'wb').truncate(kb*1024)
        if name=='PARTED':
            subprocess.run(['mkfs.vfat','-n',name,*opt,'--offset','2048',p,str(kb-1024)],check=True,capture_output=True)
            with open(p,'r+b') as f: f.seek(446); f.write(bytes([0,0,0,0,0x0c,0,0,0])+struct.pack('<II',2048,kb*2-2048)); f.seek(510); f.write(b'\x55\xaa')
        else: subprocess.run(['mkfs.vfat','-n',name,*opt,p],check=True,capture_output=True)
    pool=['a','B','readme.txt','README.TXT','Long name with spaces.txt','naïve ünïcode €.txt','x.y.z','UPPER.EXT','folder','Another Folder','.hidden','a name that is much longer than thirteen letters, and even longer than twenty-six.dat','12345678.123','123456789.1234']
    def nm():
        # the system takes whole paths of up to 255 bytes
        while 1:
            p='/'.join(R.choice(pool) for _ in range(R.choice([1,1,2,2,3])))
            if len(('/disks/MIDDLE/'+p).encode())<=255: return p
    for i,(name,bits,kb,opt) in enumerate(VOLS):
        F={}   # lower path -> (path as written, None or (n, seed))
        low=lambda p:p.lower()
        par=lambda p:p.rsplit('/',1)[0] if '/' in p else ''
        def folders(p):
            q=par(p)
            if q=='' : return True
            if low(q) in F: return F[low(q)][1] is None
            if not folders(q): return False
            F[low(q)]=(real(q),None); return True
        def real(p):
            q=par(p); return p if q=='' else F[low(q)][0]+'/'+p.rsplit('/',1)[1]
        room=lambda: sum((v[1][0]+8191)//4096*4096 if v[1] else 4096 for v in F.values())
        def do(l,r): out.append(l+'\t'+str(int(r)))
        for _ in range(260):
            a=R.random(); p=nm(); P=f'/disks/{name}/{p}'
            if a<.45:
                n=R.choice([0,1,511,512,513,R.randrange(5000),R.randrange(60000),R.randrange(200000) if bits>12 else 3000]); s=R.randrange(1,1<<31)
                if room()+n>kb*400: continue
                ok=not(low(p) in F and F[low(p)][1] is None) and folders(p)
                if ok: F[low(p)]=(F[low(p)][0] if low(p) in F else real(p),(n,s))
                do(f'W {P}\t{n}\t{s}',ok)
            elif a<.55:
                ok=F[low(p)][1] is None if low(p) in F else folders(p)
                if ok and low(p) not in F: F[low(p)]=(real(p),None)
                do(f'F {P}',ok)
            elif a<.7:
                all_=R.random()<.5; kids=[k for k in F if k.startswith(low(p)+'/')]; ok=low(p) in F and (all_ or not kids)
                if ok: [F.pop(k) for k in kids]; F.pop(low(p))
                do(f'D {P}\t{int(all_)}',ok)
            elif a<.85:
                q=nm()
                if any(len(('/disks/MIDDLE/'+q+k[len(p):]).encode())>255 for k in F if k.startswith(low(p)+'/')): continue
                ok=low(p) in F and (par(q)=='' or low(par(q)) in F and F[low(par(q))][1] is None)
                if ok and low(q)!=low(p) and low(q) in F and (F[low(q)][1] is None or F[low(p)][1] is None): ok=False
                if ok and F[low(p)][1] is None and (low(q)+'/').startswith(low(p)+'/') and low(q)!=low(p): ok=False
                if ok:
                    v=F.pop(low(p)); rq=real(q); kids=[k for k in F if k.startswith(low(p)+'/')]; old=v[0]
                    F[low(q)]=(rq,v[1])
                    for k in kids: w=F.pop(k); F[low(q)+k[len(p):]]=(rq+w[0][len(old):],w[1])
                do(f'R {P}\t/disks/{name}/{q}',ok)
            elif a<.95 and F:
                k=R.choice(sorted(F)); w=F[k]
                if w[1]: do(f'C /disks/{name}/{R.choice([w[0],k])}\t{w[1][0]}\t{w[1][1]}',1); do(f'S /disks/{name}/{w[0]}\t{w[1][0]}\t{w[1][1]}',w[1][0]>=700)
            else:
                k=R.choice(['']+[k for k in sorted(F) if F[k][1] is None]); n=sum(par(x)==k for x in F); do(f'N /disks/{name}'+('/'+k if k else ''),n%10)
        for k,w in sorted(F.items()):
            if w[1]: do(f'C /disks/{name}/{w[0]}\t{w[1][0]}\t{w[1][1]}',1)
        models.append(F)
    open(f'{D}/script','w').write('\n'.join(out)+'\n'); pickle.dump(models,open(f'{D}/models','wb')); print(len(out),'lines')
else:
    bad=0
    for i,(F,(name,bits,kb,opt)) in enumerate(zip(pickle.load(open(f'{D}/models','rb')),VOLS)):
        p=path(i)
        if name=='PARTED': d=open(p,'rb').read()[2048*512:]; p=f'{D}/part.img'; open(p,'wb').write(d)
        r=subprocess.run(['fsck.vfat','-n','-v',p],capture_output=True,text=True); clean=r.returncode==0
        out=f'{D}/out{i}'; subprocess.run(['rm','-rf',out]); os.makedirs(out); subprocess.run(['mcopy','-s','-n','-Q','-i',p,'::*',out],env={**os.environ,'MTOOLS_SKIP_CHECK':'1','LC_ALL':'C.UTF-8'},capture_output=True)
        got={}
        for d,ds,fs in os.walk(out):
            for x in ds: got[os.path.relpath(f'{d}/{x}',out)]=None
            for x in fs: got[os.path.relpath(f'{d}/{x}',out)]=open(f'{d}/{x}','rb').read()
        want={v[0]:made(*v[1]) if v[1] else None for v in F.values()}
        same=got==want; bad+=not(clean and same); print(name,'fsck',clean,'files',len(want),'same',same)
        if not clean: print(r.stdout[-600:])
        if not same: print('missing',[k for k in want if k not in got][:5],'too many',[k for k in got if k not in want][:5],'other',[k for k in want if k in got and got[k]!=want[k]][:5])
    sys.exit(bad)
