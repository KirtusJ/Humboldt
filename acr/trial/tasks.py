"""The eight tasks of the trial, their reference answers and hidden inputs.

The inputs are a second edition. In the first, two tasks (W2, D2) took names from a set, and Python orders sets anew in
each process, so those inputs cannot be made again. A review found that. Here they are sorted, W3 also has the empty
input, and score.py compares all inputs with the digests in INPUTS.txt before it uses them."""
import csv,hashlib,io,json,os,random,re,struct,subprocess,sys,tempfile
HERE=os.path.dirname(os.path.abspath(__file__))
H=os.environ.get('HUMBOLDT') or HERE+'/../../humboldt'
# --- reference answers
def calc(d):return eval(d.decode())
def lookup(d):
    k,o=d.split(b'\n',1);o=json.loads(o);k=k.decode()
    return o[k].encode() if k in o else b'?'
def lsort(d):return b''.join(l+b'\n' for l in sorted(d.split(b'\n')[:-1]))
def unpack(d):
    o=bytearray();i=0
    while i<len(d):
        n=d[i];i+=1
        if n<128:o+=d[i:i+n+1];i+=n+1
        else:
            k=d[i]+1;i+=1
            for _ in range(n-125):o.append(o[-k])
    return bytes(o)
def pack(o,r):
    out=bytearray();i=0;lit=bytearray()
    def flush():
        nonlocal lit
        while lit:out.append(min(128,len(lit))-1);out.extend(lit[:128]);lit=lit[128:]
    while i<len(o):
        best=(0,0)
        for k in range(1,min(256,i)+1):
            n=0
            while i+n<len(o) and n<130 and o[i+n]==o[i+n-k]:n+=1
            if n>best[0]:best=(n,k)
        if best[0]>=3 and r.random()<.95:flush();out+=bytes([best[0]+125,best[1]-1]);i+=best[0]
        else:lit.append(o[i]);i+=1
    flush();return bytes(out)
def fullrows(d):
    q=False;n=0;size=0
    for c in d:
        if c==10 and not q:n+=size>0;size=0
        else:
            size+=1
            if c==34:q=not q
    return n+(size>0)
def heater(ts):
    on=w=0;o=[]
    for x in ts:
        if x<-400 or x>850:on=0
        elif x<50:
            if not on:on=1;w=8
            elif w:w-=1
        elif w:w-=1
        elif x<190 and not on:on=1;w=8
        elif x>210 and on:on=0;w=8
        o.append(on)
    return o
TASKS={
'W1':('Write a program that works out a sum. The input has whole numbers from 0 to 9999, the signs + - *, parentheses and spaces. * comes before + and -, and signs of equal rank go from left to right. A sign always stands between two values. The input is always valid and nests at most 10 deep. No value on the way needs more than 32 bits. Answer with the result as an integer.',calc,['1+2*3','(8 - 3) * (2+ 1)','7','10-4-3','2*(3+(4-1)*5)-6']),
'W2':('Write a program that looks something up. The first input line is a name. After the line break comes one JSON object on one line. Its values are all strings. Names in it are different from each other and contain only letters. A value may contain any characters, among them { } : , and the escapes \\" \\\\ and \\n. There can be spaces between the parts, but not inside names. Write out the value that belongs to the name, with its escapes turned into the characters they stand for. If the name is not in the object, write out a single ?.',lookup,['b\n{"a":"one","b":"two"}','key\n{ "k" : "key", "key" : "a \\"b\\" \\\\ c" }','x\n{"y":"x"}','n\n{"m":"\\"n\\":\\"no\\"","n":"yes\\nyes"}','q\n{}']),
'W3':('Write a program that sorts lines. Every line of the input ends with a line break (10). There are at most 60 lines, and a line can be empty. Write the same lines in ascending order, comparing them byte by byte as unsigned values. A line that is the start of another comes first. Every output line ends with a line break.',lsort,['pear\napple\nfig\n','b\n\nab\na\n','x\n','aa\na\naa\n']),
'W4':('Write a program that unpacks data. The input is a row of pieces. A piece starts with a byte n. If n is below 128, the next n + 1 bytes are copied to the output. If n is 128 or more, one byte k follows, and n - 125 bytes are copied from what has already been written, starting k + 1 bytes before its end. This copy may run into bytes it has just written: with k = 0 the last byte is repeated. The unpacked data is at most 3000 bytes. Write it out.',unpack,[b'\x04hello',b'\x00a\x80\x00',b'\x02abc\x85\x02\x01!?',b'\x01xy\xff\x01']),
'E1':('Change the program so that it does not count empty rows. A row is empty if it has no bytes at all, so a line break at the very start, or right after another line break that ended a row, ends an empty row. A row that holds only a pair of quotes is not empty. Everything else stays the same.',fullrows,['a,b\n\nc\n','\n\n','"x\n\ny"\n\n\nz','""\n\n']),
'E2':('Change the program in two ways. It now waits 8 runs between switches, not 5. And it protects against frost: below 5.0 degrees, with a working sensor, a heater that is off switches on at once even while waiting, and then waits 8 runs as after any switch. Everything else stays the same, so the wait also counts down in runs below 5.0 degrees where the heater is already on.',heater,[[200,180,230,230,230,230,230,230,230,230,230,230],[180,230,230,230,230,230,230,230,230,230,40,230,-500,40,49,50]]),
}
def earlier(t):
    r=random.Random('humboldt-2-'+t);o=[]
    if t=='W1':
        def e(d):
            if d==0 or r.random()<.3:return str(r.choice([r.randrange(10),r.randrange(100),r.randrange(10000)]))
            s=lambda:' '*r.choice([0,0,1])
            return r.choice(['%s'+s()+'%s'+s()+'%s','('+s()+'%s'+s()+'%s'+s()+'%s'+s()+')'])%(e(d-1),r.choice('+-*'),e(d-1))
        def fits(x):
            # no value on the way may leave 32 bits
            m=[0]
            class N:
                def __init__(s,v):s.v=v;m[0]=max(m[0],abs(v))
                def __add__(a,b):return N(a.v+b.v)
                def __sub__(a,b):return N(a.v-b.v)
                def __mul__(a,b):return N(a.v*b.v)
            eval(re.sub(r'\d+',lambda k:'N(%d)'%int(k[0]),x),{'N':N});return m[0]<2**31-1
        while len(o)<60:
            x=re.sub(r'\b0+(?=\d)','',e(r.randrange(1,6)))
            if len(x)<400 and fits(x):o.append(x.encode())
        o.append(b'('*10+b'5'+b')'*10)
    if t=='W2':
        A=list('ab{}:,"\\\n é0 ');w=lambda n:''.join(r.choice('abkeyNx') for _ in range(n))
        for _ in range(60):
            names=sorted({w(r.randrange(1,5)) for _ in range(r.randrange(0,7))});r.shuffle(names)
            obj={n:''.join(r.choice(A) for _ in range(r.choice([0,1,5,12,40]))) for n in names}
            for n in names:
                if r.random()<.2:obj[n]='"'+r.choice(names)+'":"no"'
            s=json.dumps(obj,ensure_ascii=False,separators=r.choice([(',',':'),(', ',': '),(' , ',' : ')]))
            k=r.choice(names) if names and r.random()<.8 else w(3);o.append((k+'\n'+s).encode())
    if t=='W3':
        for _ in range(50):
            a=r.choice([b'ab',b'abcxyz',bytes(i for i in range(256) if i!=10)])
            o.append(b''.join(bytes(r.choice(a) for _ in range(r.choice([0,1,2,3,8,30])))+b'\n' for _ in range(r.choice([1,2,5,20,60]))))
    if t=='W4':
        for _ in range(50):
            b=bytes(r.choice(r.choice([b'ab',b'the ',bytes(range(256))])) for _ in range(r.choice([1,5,40,300])));b=b''.join(r.choice([b,b[:9],bytes([r.randrange(256)])*r.choice([1,9,200])]) for _ in range(r.randrange(1,9)))[:3000]
            o.append(pack(b,r))
    if t=='E1':
        for _ in range(120):o.append(bytes(r.choice(b'a,"\n\n') for _ in range(r.choice([0,1,2,3,6,12,40]))))
    if t=='E2':
        for _ in range(12):
            x=r.randrange(0,300);s=[]
            for _ in range(60):
                x=max(-300,min(400,x+r.choice([-60,-20,-5,5,20,60])))
                s.append(r.choice([-401,851,-32768,32767]) if r.random()<.04 else r.choice([49,50,189,190,210,211,-400,850]) if r.random()<.15 else x)
            o.append(s)
    return o
def words(d):return set(re.findall(rb'[a-z]+',d.lower()))
FILES={}
def files(d):
    o=b'';a=set()
    for n in d.split(b'\n')[:-1]:
        if n in FILES:w=words(FILES[n]);a|=w;o+=n+b' %d\n'%len(w)
        else:o+=n+b' ?\n'
    return o+b'total %d\n'%len(a)
def tojson(d):
    r=list(csv.reader(io.StringIO(d.decode(),newline='')));h=r[0]
    return json.dumps([dict(zip(h,x)) for x in r[1:]],ensure_ascii=False,separators=(',',':')).encode()+b'\n'
r0=random.Random('humboldt-files')
V=[''.join(r0.choice('abcdefgh') for _ in range(r0.choice([1,2,3,5]))) for _ in range(300)]
for k in range(12):FILES[b'f%d.txt'%k]=''.join(r0.choice([w,w.upper(),w.title()])+r0.choice([' ','\n',', ','-','7','. ','é']) for w in r0.choices(V[:r0.choice([3,40,300])],k=r0.choice([0,1,30,400]))).encode()
FILES[b'one.txt']=b'The cat and the dog.\nThe END'
FILES[b'two.txt']=b'A dog, a bird-song.'
TASKS['D1']=('Write a program that counts words in files. Every line of the input is the name of a file and ends with a line break. There are at most 20 files of at most 4000 bytes. A word is a run of the letters a to z and A to Z, and case does not matter: "The" and "the" are the same word. Any other byte ends a word. For each file write its name, a space and how many different words it has. If the file cannot be read, write a ? in place of the number. Then write total, a space and how many different words there are in all files together. Every output line ends with a line break. The program may read files (--read files).',files,['one.txt\ntwo.txt\n','no.txt\ntwo.txt\n','']) 
TASKS['D2']=('Write a program that turns CSV into JSON. The first row holds names. Fields stand between commas and rows end with a line break. A field in quotes can hold commas, line breaks and, written twice, quotes. Every row has as many fields as the first. Names are different from each other. Write one JSON array with an object for each further row, all values as strings, with no spaces between the parts, then a line break. In JSON strings write a quote as \\", a backslash as \\\\ and a line break as \\n. All other bytes stay as they are, and none of them is below 32.',tojson,['a,b\n1,2\n3,x\n','n,"q ""x"""\n"a,b","line\nbreak"\n','k\n"back\\slash"\n""\n','a,b\n'])
def hidden(t):
    if t not in('D1','D2'):return earlier(t)
    r=random.Random('humboldt-3-'+t);o=[]
    if t=='D1':
        for _ in range(40):o.append(b''.join(r.choice(list(FILES)+[b'missing',b'f99.txt'])+b'\n' for _ in range(r.randrange(0,21))))
    else:
        for _ in range(80):
            n=r.randrange(1,5);f=io.StringIO(newline='');w=csv.writer(f,lineterminator='\n',quoting=r.choice([csv.QUOTE_MINIMAL,csv.QUOTE_ALL]))
            g=lambda:''.join(r.choice(r.choice(['ab ','",\\\n','é{}[]:'])) for _ in range(r.choice([1,2,5,20])))
            h=set()
            while len(h)<n:h.add(g())
            w.writerow(sorted(h))
            for _ in range(r.randrange(0,9)):w.writerow([g() if r.random()<.9 else ('' if n>1 else 'x') for _ in range(n)])
            o.append(f.getvalue().encode())
    if t=='W3':o.append(b'')
    return o
def digest(t):return hashlib.sha256(repr(hidden(t)).encode()).hexdigest()
def want(t,d):return TASKS[t][1](d if isinstance(d,(bytes,list)) else d.encode())
def run(p,d,*a):
    r=subprocess.run([H,'run',p,'-','--steps','200000000',*a],input=d,capture_output=True)
    # An answer counts only if the program ended well.
    return r.stdout if r.returncode==0 else None
def same(t,p,d,folder):
    """Does the program give what the task asks for this input?"""
    if t=='E2':
        k=p+'.keep'
        if os.path.exists(k):os.remove(k)
        return [run(p,struct.pack('<h',x),'--keep',k) for x in d]==[b'%d\n'%x for x in want(t,d)]
    d=d if isinstance(d,bytes) else d.encode();g=run(p,d,*(['--read',folder] if t=='D1' else []));w=want(t,d)
    return g==(b'%d\n'%w if isinstance(w,int) else w)
def folder(p):
    os.makedirs(p,exist_ok=True)
    for n,b in FILES.items():open(os.path.join(p,n.decode()),'wb').write(b)
    return p
