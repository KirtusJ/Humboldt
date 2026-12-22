# between client and server: one bit of what the server says first is changed
import socket,threading,random,sys
R=random.Random(5); s=socket.create_server(('127.0.0.1',9021),backlog=50); N=[0]
def pipe(a,b,f):
    first=1
    try:
        while 1:
            d=a.recv(65536)
            if not d: break
            if f and first:
                d=bytearray(d); i=R.randrange(5,min(len(d),5+(d[3]<<8|d[4]))); d[i]^=1<<R.randrange(8); first=0; N[0]+=1
            b.sendall(d)
    except OSError: pass
    for x in (a,b):
        try: x.shutdown(2)
        except OSError: pass
while 1:
    c,_=s.accept(); u=socket.create_connection(('127.0.0.1',9015 if N[0]%2 else 9013)); threading.Thread(target=pipe,args=(c,u,0),daemon=True).start(); threading.Thread(target=pipe,args=(u,c,1),daemon=True).start()
