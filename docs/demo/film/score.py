import numpy as np,json,wave
from scipy.signal import butter,sosfilt,fftconvolve
SR=48000; DUR=106; n=SR*DUR; dry=np.zeros((n,2)); wet=np.zeros((n,2)); bed=np.zeros((n,2)); rng=np.random.default_rng(4)
f=lambda m:440*2**((m-69)/12); lp=lambda x,c:sosfilt(butter(2,c/(SR/2),output='sos'),x,0); hp=lambda x,c:sosfilt(butter(2,c/(SR/2),'high',output='sos'),x,0)
def put(t,s,g=1,pan=0,send=.35,to=None):
    i=int(t*SR); s=s[:max(0,n-i)]; st=np.c_[s*np.cos((pan+1)*np.pi/4),s*np.sin((pan+1)*np.pi/4)]*g
    (dry if to is None else to)[i:i+len(s)]+=st; wet[i:i+len(s)]+=st*send
def pluck(m,d=1.4,b=1.):                      # soft mallet
    t=np.arange(int(d*SR))/SR; w=f(m)*2*np.pi; a=np.minimum(1,t/.004)
    return a*(np.sin(w*t)*np.exp(-t*3.6)+.32*b*np.sin(w*3.93*t)*np.exp(-t*13)+.12*b*np.sin(w*9.2*t)*np.exp(-t*30)+.2*np.sin(2*w*t)*np.exp(-t*6))
def tick(fq=2400,d=.05): t=np.arange(int(d*SR))/SR; return np.sin(2*np.pi*fq*t)*np.exp(-t*110)+.3*rng.normal(size=len(t))*np.exp(-t*400)
def thud(d=.5,a=1): t=np.arange(int(d*SR))/SR; return np.sin(2*np.pi*(48*t+ 9*(1-np.exp(-t*28))))*np.exp(-t*9)*np.minimum(1,t/.003)*a
def whoosh(t0,d,g=.1,lo=300,hi=2600):
    k=int(d*SR); x=rng.normal(size=k); t=np.linspace(0,1,k); e=np.sin(np.pi*t**.8)**2; y=lp(x[:,None],hi)[:,0]*t*e+lp(x[:,None],lo)[:,0]*2*(1-t)*e; put(t0,y,g,0,.5)
def pad(t0,t1,ch,g):
    k=int((t1-t0+1.6)*SR); t=np.arange(k)/SR; e=np.minimum(1,t/1.3)*np.minimum(1,np.maximum(0,(t[-1]-t)/1.6)); L=np.zeros((k,2))
    for m in ch:
        for det,p in((-.06,0),(.05,1),(0,.5)):
            ph=rng.uniform(0,6.28); x=sum(np.sin(2*np.pi*f(m+det)*h*t+ph*h)/h**1.7 for h in range(1,6)); L[:,0]+=x*(1-p*.7);L[:,1]+=x*(.3+p*.7)
    L=lp(L,1500)*e[:,None]*g/len(ch); i=int(t0*SR); L=L[:max(0,n-i)]; bed[i:i+len(L)]+=L; wet[i:i+len(L)]+=L*.25
B=60/96; bar=4*B                                 # 96 bpm, 2.5 s a bar
CH=[[50,57,62,66,69],[47,54,62,66,69],[43,55,59,62,69],[45,52,61,64,69]]        # D, Bm7, Gadd9, A
nb=int(DUR/bar)
for b in range(nb+1):
    t0=b*bar; c=CH[b%4]; quiet=t0<6 or 26<t0<38 or t0>100
    if t0<100: pad(t0,t0+bar,c,.07 if quiet else .13)
    if 6<=t0<100 and not(26<t0<37):                # arpeggio and pulse
        for s in range(16):
            if s%2 and not(40<t0<70 or 70<t0<87): continue
            m=c[1:][[0,2,1,3][s%4]]+(12 if s%8>3 else 0); put(t0+s*B/4,pluck(m,.7,.5),.045*(1.25 if s%4==0 else .8),.35*np.sin(b+s),.5)
        put(t0,pluck(c[0]-12,2.2,.2),.22,0,.05)
        if t0>=37.4:
            for q in range(4): put(t0+q*B,thud(.35),.2 if q%2==0 else .13,0,.03)
            for q in range(8): put(t0+q*B/2+B/4,hp(rng.normal(size=int(.03*SR))*np.exp(-np.arange(int(.03*SR))/SR*130),7000),.018,.3,.1)
P=[62,64,66,69,71,74,76,78,81,83,86,88,90,93]
D=json.load(open('data/scan.json'))
whoosh(6.3,2.4,.09)
for i in range(9): put(7.65+i*.09,pluck(P[i],1),.07,-.3+i*.07)
whoosh(11.5,3.1,.12); put(14.6,pluck(81,1),.14); whoosh(17.5,2.6,.10)
S=[50,52,54,57,59,62,64,66,69,71,74,76,78,81,83,86,88,90,93,95]
for i in range(20):                               # one note per measurement, as the line reaches it
    h=(i+1)*.41+.02; lo,hi=0,1
    for _ in range(30):
        x=(lo+hi)/2; y=x*x*x*(x*(6*x-15)+10)*8.35; lo,hi=(x,hi) if y<h else (lo,x)
    put(20.6+4*lo,pluck(S[i],.9,.7),.09,-.4+i*.04,.5)
pt=[0];path=D['pixel']['path'];q=0
for i in range(len(path)): q+=.95 if i<3 else (.95*.72**(i-2)+.16 if i<len(path)-1 else .5); pt.append(q)
m=62
for i,s in enumerate(path):                       # up for yes, down for no
    m+= 2 if s['yes'] else -1; put(28+pt[i]+(.4 if i<3 else 0),pluck([62,64,66,69,71,74,76,78][max(0,min(7,m-59))],1.2),.13,-.6+i*.09,.5)
put(28+pt[-1],pluck(74,2),.16); put(28+pt[-1],pluck(81,2),.12); whoosh(34.4,1.2,.07)
for i in range(30): put(36+np.hypot(i%10-3,i//10-1)*.1+rng.uniform(0,.03),pluck(P[(i*5)%11],.8,.4),.035,(i%10-4.5)/6,.6)
whoosh(37.2,1.8,.1); put(38.9,thud(1.2),.6,0,.4); whoosh(38.9,4.2,.13,200,3800)
for i in range(70): t=39+4*(i/70)**.75; put(t,pluck(P[rng.integers(4,14)],.6,.4),.018+.018*i/70,rng.uniform(-.8,.8),.6)
whoosh(48,1.7,.08)
for i in range(105): t=50.6+5*((i/104)*.86+.1)/1.05; put(t,pluck([57,55,54,52,50,47,45][i%7]+12,.35,1.4),.028,rng.uniform(-.7,.7),.25)
for i,m in enumerate([62,66,69,74,78]): put(56+i*.07,pluck(m,1.5),.08)
whoosh(57,2,.1); whoosh(61,2,.09,200,2200)
for i in range(10): put(61.1+i*.17,pluck(P[i],.7),.07,-.4+i*.08)
put(62.9,thud(.7),.4,0,.3); [put(62.9,pluck(m,2.2),.1) for m in(62,69,74,78)]
whoosh(64.8,2,.08)
for i in range(5): put(66.95+i*.13,pluck([69,71,74,78,81][i],1.5),.12,-.4+i*.2)
whoosh(69.7,1.1,.08)
for t in(72.0,75.9,81.0,82.2,84.15): put(t,tick(1900),.10,0,.15)
whoosh(86.1,1.2,.08); whoosh(87.4,1,.07)
for i,t in enumerate([90.0,90.45,90.75,91.05,91.35,91.65,91.95]): put(t,pluck(P[i+2],1.1),.13 if i else .2,-.4+i*.12)
whoosh(92.6,1.6,.08); [put(94.5+i*.14,pluck([66,62,59,57,54][i],1),.07) for i in range(5)]
whoosh(98.7,2,.09)
for i in range(9): put(100.35+i*.1,pluck(P[i],1.4),.08,-.3+i*.07)
[put(101.4,pluck(m,4),.12) for m in(38,50,57,62,66,69,74)]; pad(100,104.4,CH[0],.16)
k=int(2.4*SR); t=np.arange(k)/SR; ir=rng.normal(size=(k,2))*np.exp(-t*2.6)[:,None]; ir=lp(hp(ir,250),5200); ir/=np.sqrt((ir**2).sum(0))
rev=np.c_[fftconvolve(wet[:,0],ir[:,0])[:n],fftconvolve(wet[:,1],ir[:,1])[:n]]
mix=dry+bed+rev*.55; mix=hp(mix,28); mix=np.tanh(mix/np.abs(mix).max()*1.25)*.95; e=np.ones(n); e[-int(2.2*SR):]=np.linspace(1,0,int(2.2*SR))**1.5; e[:2400]=np.linspace(0,1,2400); mix*=e[:,None]
mix=mix[int(6.2*SR):]; mix[:int(.4*SR)]*=np.linspace(0,1,int(.4*SR))[:,None]                    # the film starts at 6.2 s
w=wave.open('score.wav','wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix*32000).astype('<i2').tobytes()); w.close()
print('rms per 10 s',[round(20*np.log10(np.sqrt((mix[i*SR:(i+10)*SR]**2).mean())+1e-9),1) for i in range(0,DUR-10,10)],'peak',np.abs(mix).max().round(2))
