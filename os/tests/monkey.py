# monkey.py ACTIONS SEED: does things at random on the desk and looks whether everything still lives. Needs vm.py beside it.
import sys,os,random,time,re
sys.path.insert(0,os.environ.get('VM','/tmp/t')); src=open(os.environ.get('VM','/tmp/t')+'/vm.py').read().split("if __name__=='__main__':")[0]; exec(src)
N,seed=int(sys.argv[1]),int(sys.argv[2]); R=random.Random(seed)
v=VM('-netdev user,id=n0,restrict=on -device virtio-net-pci,netdev=n0'); v.until('network address'); time.sleep(1.5)
apps=['terminal','files','text','web','pictures','drawing','calculator','clock','thin','system','settings','guide']
keys=['ret','esc','tab','up','down','left','right','pgup','pgdn','home','end','delete','backspace','f5','ctrl-a','ctrl-c','ctrl-v','ctrl-x','ctrl-z','ctrl-f','ctrl-s','ctrl-o','ctrl-d','ctrl-l','alt-tab','alt-f4','meta_l-up','meta_l-down','meta_l-left','meta_l-right','meta_l-l','meta_l-t','meta_l-e','alt-left','shift-left','shift-end','spc']
def alive():
    x,y=v.x,v.y; v.move(300,500); time.sleep(.4); v.shot('m1'); v.move(700,520); time.sleep(.4); v.shot('m2'); return Image.open(OUT+'m1.png').tobytes()!=Image.open(OUT+'m2.png').tobytes()
seen=0; log=[]
for i in range(N):
    a=R.random(); x,y=R.randrange(1280),R.randrange(800)
    if a<.05: log.append('alt-f4'); v.key('alt-f4'); time.sleep(.1); v.key('alt-f4')
    elif a<.15: p=R.choice(apps); log.append(p); v.key('meta_l'); time.sleep(.3); v.type(p[:5]); v.key('ret'); time.sleep(.5)
    elif a<.45:
        if y<500 and x<620 and y>380: y=600       # not the buttons that switch it off
        log.append(f'click {x},{y}'); v.click(x,y); time.sleep(.05)
    elif a<.5: log.append(f'double {x},{y}'); v.click(x,y); v.button(1); v.button(0)
    elif a<.62: X,Y=R.randrange(1280),R.randrange(800); log.append(f'drag {x},{y} {X},{Y}'); v.drag(x,y,X,Y)
    elif a<.7: t=''.join(R.choice('abc 123/.-*(\'"<\n') for _ in range(R.randrange(1,12))); log.append(repr(t)); v.type(t)
    elif a<.75: log.append('right'); v.click(x,y,2)
    elif a<.8: log.append(f'wheel'); v.do('mouse_move 0 0 %d'%R.choice([-3,3]))
    else: k=R.choice(keys); log.append(k); v.key(k)
    if v.p.poll() is not None: print('it is off after',i,log[-5:]); break
    s=[l for l in v.log().split('\n') if ' stopped: ' in l and ' stopped: 43' not in l or 'fault' in l]
    if len(s)>seen: print(i,s[seen:],'after',log[-6:],flush=True); seen=len(s)
    if i%40==39 and not alive(): print('dead after',i,log[-60:]); v.shot('dead'); break
else: print('done',N,'actions,',seen,'stops')
v.shot('monkey'); v.end()
