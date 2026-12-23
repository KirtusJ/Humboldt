# lossy.py LOSS SECONDS SEED: a network between the emulator and Linux that loses, doubles, swaps and damages packets, and
# sends packets of nonsense. Needs a tap device (root). Gives the address itself (DHCP) and serves files over HTTP.
import os,sys,fcntl,struct,socket,random,time,threading,select,http.server,zlib
LOSS,T,SEED=float(sys.argv[1]),float(sys.argv[2]),int(sys.argv[3]); R=random.Random(SEED)
tun=os.open('/dev/net/tun',os.O_RDWR); fcntl.ioctl(tun,0x400454ca,struct.pack('16sH',b'hum0',0x1002)); os.set_blocking(tun,False)
c=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); ad=lambda a:struct.pack('16sHH4s8x',b'hum0',socket.AF_INET,0,socket.inet_aton(a))
fcntl.ioctl(c,0x8916,ad('10.9.0.1')); fcntl.ioctl(c,0x891c,ad('255.255.255.0')); fcntl.ioctl(c,0x8914,struct.pack('16sH14x',b'hum0',0x41))
q=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); q.bind(('127.0.0.1',7000)); q.setblocking(False); VM=('127.0.0.1',7001)
BIG=R.randbytes(1500000)
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(s): s.send_response(200); s.send_header('Content-Length',str(len(BIG))); s.end_headers(); s.wfile.write(BIG)
    def do_POST(s): d=s.rfile.read(int(s.headers['Content-Length'])); b=b'%d %d'%(len(d),zlib.crc32(d)); s.send_response(200); s.send_header('Content-Length',str(len(b))); s.end_headers(); s.wfile.write(b)
    def log_message(s,*a): pass
threading.Thread(target=http.server.ThreadingHTTPServer(('10.9.0.1',8080),H).serve_forever,daemon=True).start()
def sum16(b):
    if len(b)&1: b+=b'\0'
    s=sum(struct.unpack('!%dH'%(len(b)//2),b)); s=(s>>16)+(s&65535); return ~(s+(s>>16))&65535
def udp(dst_mac,src,dst,sp,dp,d):
    u=struct.pack('!4H',sp,dp,8+len(d),0)+d; h=struct.pack('!BBHHHBBH4s4s',69,0,20+len(u),1,0,64,17,0,src,dst); h=h[:10]+struct.pack('!H',sum16(h))+h[12:]
    return dst_mac+b'\2\0\0\0\0\1\x08\0'+h+u
A=lambda s:socket.inet_aton(s); ME,YOU=A('10.9.0.1'),A('10.9.0.2')
def dhcp(f):
    if f[12:14]!=b'\x08\0' or f[23]!=17 or f[36:38]!=b'\0\x43': return False
    d=f[42:]; o=d[240:]; t=0; i=0
    while i<len(o) and o[i]!=255:
        if o[i]==0: i+=1; continue
        if o[i]==53: t=o[i+2]
        i+=2+o[i+1]
    r=b'\2\1\6\0'+d[4:8]+bytes(8)+YOU+ME+bytes(4)+d[28:44]+bytes(192)+b'\x63\x82\x53\x63'+bytes([53,1,2 if t==1 else 5,54,4])+ME+b'\1\4\xff\xff\xff\0\3\4'+ME+b'\6\4'+ME+b'\x33\4\0\1\0\0\xff'
    q.sendto(udp(b'\xff'*6,ME,A('255.255.255.255'),67,68,r),VM); return True
TR=open(os.environ['TRACE'],'w') if 'TRACE' in os.environ else None; t0=time.time(); first={}
def worse(f,send):
    n['all']+=1
    if TR and len(f)>53 and f[23]==6:
        sp,dp,sq,ak=struct.unpack('!HHII',f[34:46]); key=(sp,dp); sq0=first.setdefault(key,sq); ak0=first.setdefault((dp,sp),ak)
        TR.write('%.3f %s %d>%d seq %d len %d ack %d win %d fl %02x\n'%(time.time()-t0,'to vm' if send is to_vm else 'from vm',sp,dp,sq-sq0,len(f)-34-(f[46]>>4)*4,ak-ak0,struct.unpack('!H',f[48:50])[0],f[47])); TR.flush()
    if len(f)<34 or f[12:14]!=b'\x08\0' or f[23]!=6: return send(f)
    a=R.random()
    if a<LOSS: n['lost']+=1; return
    if a<LOSS*1.5: n['twice']+=1; send(f)
    elif a<LOSS*2: n['late']+=1; late.append((time.time()+R.random()*.05,f,send)); return
    elif a<LOSS*2.3: n['damaged']+=1; b=bytearray(f); b[R.randrange(14,len(b))]^=1<<R.randrange(8); f=bytes(b)
    send(f)
FLOOD=int(os.environ.get('FLOOD','1'))
import collections; n=collections.Counter(); late=[]; end=time.time()+T; vm=None; seen=[]
to_vm=lambda f:q.sendto(f,VM); to_us=lambda f:os.write(tun,f)
import signal; signal.signal(signal.SIGTERM,lambda *a:(print(dict(n),flush=True),os._exit(0)))
print('ready',zlib.crc32(BIG),flush=True)
while time.time()<end:
    r,_,_=select.select([tun,q],[],[],.01)
    if tun in r: worse(os.read(tun,2000),to_vm)
    if q in r:
        f=q.recv(4000); vm=f[6:12]
        if not dhcp(f): worse(f,to_us)
    for x in [x for x in late if x[0]<time.time()]: late.remove(x); x[2](x[1])
    for _ in range(FLOOD if vm else 0):
        if R.random()>.2: continue
        # nonsense: half random, or a real packet with several bytes changed
        n['nonsense']+=1
        if seen and R.random()<.7:
            b=bytearray(R.choice(seen)); [b.__setitem__(R.randrange(12,len(b)),R.randrange(256)) for _ in range(R.randrange(1,6))]
            if R.random()<.3: b=b[:R.randrange(14,len(b)+1)]
            if R.random()<.7 and len(b)>=34: b[24:26]=b'\0\0'; b[24:26]=struct.pack('!H',sum16(bytes(b[14:34])))
        else: b=vm+R.randbytes(6)+R.choice([b'\x08\0',b'\x08\6',b'\x86\xdd'])+R.randbytes(R.randrange(0,200))
        to_vm(bytes(b))
    if q in r and len(f)>40 and len(seen)<300: g=bytearray(f); g[0:6]=vm; seen.append(bytes(udp(vm,ME,YOU,53,R.choice([68,5353,1024]),R.randbytes(30)))); seen.append(bytes(vm+f[6:12]+f[12:26]+f[30:34]+f[26:30]+f[36:38]+f[34:36]+f[38:]))
print(dict(n))
