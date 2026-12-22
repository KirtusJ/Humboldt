# a server that asks to begin again with P-256 and gives a cookie. Needs tlslite-ng; argument: the folder of servers.py
import socket,sys,threading
from tlslite.api import *
D=sys.argv[1]+'/'; pem=open(D+'2.pem').read(); chain=X509CertChain(); chain.parsePemList(pem); key=parsePEMKey(pem,private=True)
h=HandshakeSettings(); h.minVersion=(3,4); h.eccCurves=['secp256r1']; h.keyShares=['secp256r1']; h.dhGroups=[]
s=socket.create_server(('127.0.0.1',9020),backlog=20); print('ready',flush=True)
def one(c):
    t=TLSConnection(c)
    try:
        t.handshakeServer(certChain=chain,privateKey=key,settings=h,alpn=[bytearray(b'http/1.1')]); q=b''
        while b'\r\n\r\n' not in q: q+=t.read(min=1,max=4096)
        t.write(b'HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: 6\r\n\r\ncookie'); t.close()
    except Exception as e: import traceback; traceback.print_exc()
while 1: c,_=s.accept(); threading.Thread(target=one,args=(c,),daemon=True).start()
