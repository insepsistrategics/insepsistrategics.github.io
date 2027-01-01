# python3 muzik.py -> muzik.wav : original news theme, composed in code to fit cuts.json (120 BPM, D minor)
import json,os,wave,numpy as np
V=os.path.dirname(os.path.abspath(__file__))+'/'
J=json.load(open(V+'cuts.json')); C=[0]+J['cuts'][2:]; KULIT=J['cuts'][1]; L=J['len']; SR=44100; N=int((L+.01)*SR); BT=.5; rng=np.random.default_rng(5)
bus={k:np.zeros((N+SR*4,2)) for k in('dry','wet','pump')}
f=lambda m:440*2**((m-69)/12)
def put(b,t,x,g=1,pan=0):
    i=int(t*SR)
    if i<0: x=x[-i:]; i=0
    x=x[:len(bus[b])-i]; bus[b][i:i+len(x)]+=g*x[:,None]*np.array([np.cos((pan+1)*np.pi/4),np.sin((pan+1)*np.pi/4)])*1.3
def tm(d): return np.arange(int(d*SR))/SR
def band(x,lo,hi):
    X=np.fft.rfft(x); q=np.fft.rfftfreq(len(x),1/SR); return np.fft.irfft(X/(1+(q/hi)**4)**.5*(q/lo)**2/(1+(q/lo)**4)**.5,len(x))
def saw(fr,d,cut,det=(0,),decay=None,top=9000):
    """Band-limited saw; higher partials fade first, which gives a plucked string or a brass bite."""
    t=tm(d); y=np.zeros(len(t))
    for c in det:
        w=fr*2**(c/1200); ph=rng.random()
        for h in range(1,int(min(top,16000)/w)+1):
            a=1/h/(1+(h*w/cut)**2)**.5; y+=a*np.sin(2*np.pi*h*(w*t+ph))*(np.exp(-t*decay*(1+h*.18)) if decay else 1)
    return y/len(det)
def fade(x,a=.004,r=.03):
    n,m=max(1,int(a*SR)),max(1,int(r*SR)); x=x.copy(); x[:n]*=np.linspace(0,1,n); x[-m:]*=np.linspace(1,0,m)**2; return x
cache={}
def note(kind,m,d):
    k=(kind,m,round(d,3))
    if k not in cache:
        if kind=='str': y=fade(saw(f(m),d,2600,(-9,0,8),7),.006,.05)
        if kind=='bass': y=fade(saw(f(m),d,520,(-4,4),3.2,2500)+.7*np.sin(2*np.pi*f(m)*tm(d))*np.exp(-tm(d)*3),.004,.04)
        if kind=='brass':
            t=tm(d); dull=saw(f(m),d,700,(-7,0,6)); bright=saw(f(m),d,3600,(-7,0,6)); e=np.minimum(1,t/.03)*np.exp(-t*1.5); q=np.minimum(1,t/.05)*np.exp(-t*3.2); y=fade(dull*e*(1-q*.5)+bright*q*.75,.008,.15)
        if kind=='pad': t=tm(d); y=fade(saw(f(m),d,900,(-12,-4,5,13),None,5000),.35,.5)
        if kind=='bell': t=tm(d); w=2*np.pi*f(m); y=fade(np.sin(w*t+1.6*np.exp(-t*9)*np.sin(w*3.01*t))*np.exp(-t*6),.002,.05)
        cache[k]=y
    return cache[k]
def kick(): t=tm(.42); return fade(np.sin(2*np.pi*(46*t+5.2*(1-np.exp(-t*34))))*np.exp(-t*8.5)+.25*band(rng.normal(size=len(t)),1500,6000)*np.exp(-t*260),.001)
def snare(): t=tm(.3); return fade(.6*np.sin(2*np.pi*(186*t+.9*(1-np.exp(-t*50))))*np.exp(-t*24)+.55*band(rng.normal(size=len(t)),1400,8500)*np.exp(-t*17),.001)
def hat(d=70): t=tm(.09); return band(rng.normal(size=len(t)),7500,15000)*np.exp(-t*d)
def boom(): t=tm(2.2); return fade(np.sin(2*np.pi*(41*t+3.5*(1-np.exp(-t*11))))*np.exp(-t*2.3)+.35*band(rng.normal(size=len(t)),60,900)*np.exp(-t*9),.001,.3)
def timp(m): t=tm(1.1); w=f(m); return fade(sum(a*np.sin(2*np.pi*w*q*t)*np.exp(-t*k) for q,a,k in((1,1,3.4),(1.5,.5,5),(1.99,.35,6.5),(2.44,.2,8)))+.15*band(rng.normal(size=len(t)),100,1500)*np.exp(-t*60),.002,.2)
def whoosh(d=.95,lo=300,hi=6500):
    n=int(d*SR); x=rng.normal(size=n); t=np.linspace(0,1,n); a=band(x,lo,lo*4); b=band(x,1800,hi); return fade((a*(1-t)+b*t)*np.sin(np.pi*t**1.5)**2,.02,.1)
def riser(d): n=int(d*SR); t=np.linspace(0,1,n); return fade(band(rng.normal(size=n),1200,9000)*t**3,.05,.01)
# chords: bass, string cell, brass voicing
CH=[(38,[62,69,74,69],[57,62,65,69]),(34,[62,70,74,70],[58,62,65,70]),(41,[60,69,72,69],[57,60,65,69]),(36,[60,67,72,67],[55,60,64,67]),(38,[62,69,77,69],[57,62,65,74]),(43,[62,70,79,70],[58,62,67,74]),(34,[65,70,77,70],[58,65,70,74]),(33,[61,69,76,69],[57,61,64,73])]
end=C[-1]; body=C[2]
def groove(a,b,ch,lev):
    bs,cell,_=ch; n=int(round((b-a)/(BT/4)))
    for i in range(n):
        t=a+i*BT/4; g=(1,.55,.75,.6)[i%4]
        put('pump',t,note('str',cell[(0,0,1,0,2,0,1,3)[i%8]],.2),.34*g*lev,-.35); put('pump',t,note('str',cell[(0,0,1,0,2,0,1,3)[i%8]]-12,.2),.24*g*lev,.35)
        if lev>.6: put('dry',t,hat(50 if i%4==2 else 95),(.08,.035,.115,.035)[i%4],.25)
        if i%2==0 and lev>.6: put('pump',t,note('bass',bs+(12 if i%8==6 else 0),.24),.2)
        if i%4==0 and lev>.6: put('dry',t,kick(),.42)
        if i%8==4 and lev>.6: put('dry',t,snare(),.34); put('wet',t,snare(),.12)
def hit(t,ch,big=1):
    put('wet',t,boom(),.27*big); put('dry',t,timp(ch[0]+12),.24*big,-.1)
    for j,m in enumerate(ch[2]): put('wet',t,note('brass',m,1.1),.25*big,(-.4,-.15,.15,.4)[j]); put('wet',t+.75,note('brass',m,.3),.12*big,(-.4,-.15,.15,.4)[j])
# opening: four-note call, pulse underneath
hit(0,CH[0],.95); groove(0,C[1],CH[0],.55)
for t,m,d in((.5,69,.3),(.75,74,.3),(1,77,.5),(1.5,76,.3),(1.75,74,.3),(2,81,1)): put('wet',t,note('brass',m,d+.15),.34); put('wet',t,note('brass',m-12,d+.15),.12,.2)
put('wet',C[1]-.12,whoosh(),.14); put('wet',KULIT-.12,whoosh(),.14); put('dry',KULIT,timp(50),.22)
# jumble: one stab per word, rising, over rolling drums
groove(C[1],body,CH[1],.55); hit(C[1],CH[1],.7)
for i in range(J['n']):
    t=C[1]+.5+min(i,7)*.25; put('dry',t,timp(50),.17+.02*i,(-.4,.4)[i%2]); put('wet',t,note('bell',74+(0,2,3,5,7,8,10)[i%7],.4),.11,(-.5,.5)[i%2]); put('wet',t,note('str',62+(0,2,3,5,7,8,10)[i%7],.2),.22)
put('wet',body-1.5,riser(1.5),.15)
for i in range(4): put('dry',body-.5+i*.125,snare(),.13+.05*i)
# stories: a new chord, hit and sweep on every cut; telegraph bells on top
for i,a in enumerate(C[2:-1]):
    b=C[3+i]; ch=CH[i%8]; hit(a,ch); put('wet',a-.12,whoosh(),.17,(-.3,.3)[i%2]); groove(a,b,ch,1)
    for m in ch[2][:3]: put('pump',a,note('pad',m,b-a+.3),.085,(m%3-1)*.5)
    for k in range(int((b-a)/BT)-1):
        for q in((0,.25,.375) if k%2 else (0,.125,.25)): put('wet',a+BT*(k+1)+q,note('bell',ch[1][2]+12,.25),.045*(1.3 if q==0 else 1),.5)
    for q in range(3): put('dry',b-.375+q*.125,timp(ch[0]+12),.1+.05*q)
# ending: the opening call again, resolving, then left to ring
put('wet',end-.12,whoosh(),.17); hit(end,CH[6],1); groove(end,end+1,CH[6],1); hit(end+1,CH[7],.7); groove(end+1,end+2,CH[7],1)
for t,m,d in((.5,70,.25),(.75,74,.25),(1,76,.5),(1.5,73,.25),(1.75,76,.25)): put('wet',end+t,note('brass',m,d+.15),.34)
t=end+2; fin=(26+12,None,[57,62,66,69]); put('wet',t,boom(),.38); put('dry',t,timp(50),.4)
for j,m in enumerate([50,57,62,66,69,74,81]): put('wet',t,note('brass',m,2.6),.2,(j-3)*.18)
for m in(50,62,69): put('wet',t-.2,note('pad',m,3.1),.1)
# mix: music dips slightly under each kick; hall made from decaying noise
g=np.ones(len(bus['pump'])); k=int(.22*SR); dip=1-.42*(1-np.linspace(0,1,k))**2
for a,b in((body,end+2),):
    for q in range(int(round((b-a)/BT))): i=int((a+q*BT)*SR); g[i:i+k]*=dip
mix=bus['dry']+bus['wet']+bus['pump']*g[:,None]; t=tm(1.9); send=bus['wet']*.9+bus['pump']*.22*g[:,None]+bus['dry']*.06; n=1<<int(np.ceil(np.log2(len(mix)+len(t))))
for c in(0,1):
    ir=band(rng.normal(size=len(t)),250,5200)*np.exp(-t*3.3); ir[:int(.012*SR)]=0; ir/=np.sqrt((ir**2).sum()); mix[:,c]+=.34*np.fft.irfft(np.fft.rfft(send[:,c],n)*np.fft.rfft(ir,n),n)[:len(mix)]
for c in(0,1): mix[:,c]=band(mix[:,c],38,15000)+.9*band(mix[:,c],1400,9000)
mix=mix[:N]; mix/=np.percentile(np.abs(mix),99.7); mix=np.tanh(mix*.95); m=int(.9*SR); mix[-m:]*=np.linspace(1,0,m)[:,None]**1.5; mix*=.89/np.abs(mix).max()
with wave.open(V+'muzik.wav','wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix*32767).astype('<i2').tobytes())
print('ok',L,C)
