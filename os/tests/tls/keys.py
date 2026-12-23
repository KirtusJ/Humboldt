# Arguments: folder, port 9018 or 9019, K (ours too) or k (only theirs), more for OpenSSL
# a server that changes its keys in the middle of an answer, and asks for ours
import subprocess,time,sys
port,how=sys.argv[2:4]
while 1:
    p=subprocess.Popen(['openssl','s_server','-accept','127.0.0.1:'+port,'-cert','1.pem','-cert_chain','1.pem','-key','1.pem','-tls1_3','-naccept','1']+sys.argv[4:],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,cwd=sys.argv[1])
    b=b''
    while b'Host:' not in b:
        c=p.stdout.read1(4096)
        if not c: break
        b+=c
    w=lambda s:(p.stdin.write(s),p.stdin.flush(),time.sleep(.3))
    try:
        w(b'HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: 30\r\n\r\n'); w(b'0123456789'+b'01234\r\n'[:0]+b'\n'); w(how.encode()+b'\n'); w(b'abcdefghi\n'); w(how.encode()+b'\n'); w(b'ABCDEFGHI'); w(b'\n')
    except Exception as e: print(e)
    time.sleep(1); p.kill(); p.wait()
