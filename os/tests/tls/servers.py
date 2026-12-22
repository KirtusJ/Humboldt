# servers for the TLS test: each port has another certificate or another way. Argument: a folder for the certificates; the
# file root.crt there is what the system has to trust (assets/roots for the test). a.test and so on have to lead to this computer.
import datetime,ssl,socket,threading,os,gzip,sys,ipaddress
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes,serialization as S
from cryptography.hazmat.primitives.asymmetric import ec,rsa,padding
os.makedirs(sys.argv[1],exist_ok=True); os.chdir(sys.argv[1]); now=datetime.datetime.now(datetime.timezone.utc); D=datetime.timedelta
def name(n): return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,n)])
def cert(sub,key,iss,ikey,names=(),ca=False,h=hashes.SHA256(),a=-5,b=60,pss=False):
    c=x509.CertificateBuilder().subject_name(name(sub)).issuer_name(name(iss)).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now+D(days=a)).not_valid_after(now+D(days=b)).add_extension(x509.BasicConstraints(ca,None),True)
    if names: c=c.add_extension(x509.SubjectAlternativeName([x509.DNSName(n) for n in names]),False)
    return c.sign(ikey,h)
pem=lambda c:c.public_bytes(S.Encoding.PEM); kpem=lambda k:k.private_bytes(S.Encoding.PEM,S.PrivateFormat.PKCS8,S.NoEncryption())
R1=rsa.generate_private_key(65537,4096); root1=cert('Test Root RSA',R1,'Test Root RSA',R1,ca=True,h=hashes.SHA384())
R2=ec.generate_private_key(ec.SECP384R1()); root2=cert('Test Root EC',R2,'Test Root EC',R2,ca=True,h=hashes.SHA384())
R3=ec.generate_private_key(ec.SECP256R1()); root3=cert('Nobody',R3,'Nobody',R3,ca=True)
open('root.crt','wb').write(pem(root1)+pem(root2))
I1=rsa.generate_private_key(65537,2048); int1=cert('Inter RSA',I1,'Test Root RSA',R1,ca=True,h=hashes.SHA384())
I2=ec.generate_private_key(ec.SECP384R1()); int2=cert('Inter EC',I2,'Test Root EC',R2,ca=True,h=hashes.SHA384())
def leaf(kind,iss,ikey,chain,h=hashes.SHA256(),names=('a.test','*.b.test'),**k):
    key=rsa.generate_private_key(65537,2048) if kind=='rsa' else ec.generate_private_key(ec.SECP256R1() if kind=='p256' else ec.SECP384R1())
    c=cert(names[0],key,iss,ikey,names,h=h,**k); return key,[c]+chain
L={ 1:leaf('p256','Inter EC',I2,[int2],hashes.SHA384()), 2:leaf('rsa','Inter RSA',I1,[int1]), 3:leaf('p384','Test Root EC',R2,[],hashes.SHA384()), 4:leaf('rsa','Test Root RSA',R1,[],hashes.SHA512()),
 5:leaf('p256','Nobody',R3,[root3]), 6:leaf('p256','Inter EC',I2,[int2],hashes.SHA384(),a=-90,b=-1), 7:leaf('p256','Inter EC',I2,[int2],hashes.SHA384(),a=2,b=50), 8:leaf('p256','Inter EC',I2,[],hashes.SHA384()) }
# 9: a leaf that signs another leaf although it may not
k9,c9=L[1]; L[9]=leaf('p256','a.test',k9,[c9[0],int2]); L[10]=L[1]; L[11]=L[1]; L[12]=L[1]
# 13: a certificate whose seal is broken
def serve(n):
    key,chain=L[n if n in L else 1]; f=f'{n}.pem'; open(f,'wb').write(kpem(key)+b''.join(map(pem,chain)))
    x=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); x.load_cert_chain(f); x.minimum_version=ssl.TLSVersion.TLSv1_3
    if n==12: x.set_ecdh_curve('prime256v1')
    if n==10: x.minimum_version=ssl.TLSVersion.TLSv1_2; x.maximum_version=ssl.TLSVersion.TLSv1_2
    s=socket.create_server(('127.0.0.1',9000+n),backlog=20)
    while 1:
        c,_=s.accept(); threading.Thread(target=one,args=(n,x,c),daemon=True).start()
BIG=os.urandom(700000); TEXT=b'<h1>Hello</h1>'+b'Some text that repeats. '*2000
def one(n,x,c):
    try:
        c=x.wrap_socket(c,server_side=True); q=b''
        while b'\r\n\r\n' not in q: q+=c.recv(4096)
        p=q.split()[1].decode()
        if p=='/': r=b'HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: %d\r\n\r\n'%(9+len(str(n)))+b'server %d\r\n'%n
        elif p=='/big': r=b'HTTP/1.1 200 OK\r\nContent-Type: application/x-big\r\nContent-Length: %d\r\n\r\n'%len(BIG)+BIG
        elif p=='/gzip':
            z=gzip.compress(TEXT); r=b'HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nContent-Encoding: gzip\r\nTransfer-Encoding: chunked\r\n\r\n'
            for i in range(0,len(z),77): r+=b'%x\r\n'%len(z[i:i+77])+z[i:i+77]+b'\r\n'
            r+=b'0\r\n\r\n'
        elif p=='/move': r=b'HTTP/1.1 302 Found\r\nLocation: /gzip\r\nContent-Length: 0\r\n\r\n'
        elif p=='/loop': r=b'HTTP/1.1 302 Found\r\nLocation: loop\r\nContent-Length: 0\r\n\r\n'
        elif p=='/cut': r=b'HTTP/1.1 200 OK\r\nContent-Length: 5000\r\n\r\nshort'
        else: r=b'HTTP/1.1 404 Not Found\r\nContent-Length: 4\r\n\r\nnone'
        c.sendall(r); 
        try: c.unwrap()
        except Exception: pass
        c.close()
    except Exception as e: print(n,repr(e)[:150],flush=True)
import zlib
open('sums','w').write(f'{zlib.crc32(BIG)} {zlib.crc32(TEXT)}'); print('ready',flush=True)
for n in range(1,13): threading.Thread(target=serve,args=(n,),daemon=True).start()
threading.Event().wait()
