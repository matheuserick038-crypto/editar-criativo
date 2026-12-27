import subprocess,json,sys,os,numpy as np
SR=48000;B=os.path.expanduser('~/Documents/Ofertas/_biblioteca/audio_bancos/sfx/')
n=sys.argv[1]
def rd(f,ch=1,extra=[]): 
    a=np.frombuffer(subprocess.run(['ffmpeg','-v','error',*extra,'-i',f,'-ac',str(ch),'-ar',str(SR),'-f','f32le','-'],capture_output=True).stdout,np.float32).copy();return a.reshape(-1,ch)
db=lambda x:20*np.log10(x+1e-9)
J=json.load(open(f'v{n}-fx.json'));N=int(J['dur']*SR)
V=np.zeros((N,1),np.float32);v=rd(f'a/v{n}.wav')[:N];V[:len(v)]=v
act=np.sqrt(np.convolve(V[:,0]**2,np.ones(4800)/4800,'same'));vr=np.sqrt(np.mean(V[act>.02]**2))
S={'whoosh':B+'whoosh_simple.mp3','whoosh2':B+'whoosh_short_simple.mp3','pop':B+'pop_clean_minimal.mp3','impacto':B+'impacto_boom_05.mp3','tique':B+'tecla_curta.mp3','impr':'snd/papel_rapido.mp3'}
rel={'whoosh':-9,'whoosh2':-10,'pop':-13,'impacto':-7,'tique':-10,'clique':-8,'lapis':-11,'rabisco':-10,'vira':-9,'vira_grande':-7,'slide':-11,'impr':-8}
c={}
def smp(k):
    if k not in c:
        a=rd(S.get(k,f'snd/{k}.mp3'),2)[:int(1.1*SR)];f=int(.12*SR);a[-f:]*=np.linspace(1,0,f)[:,None]
        e=np.sqrt(np.convolve((a**2).mean(1),np.ones(2400)/2400,'same'));p=int(np.argmax(np.abs(a).max(1)));c[k]=(a/(e.max()+1e-9),p)
    return c[k]
F=np.zeros((N,2),np.float32);last={}
for k,t,g in sorted(J['fx'],key=lambda x:x[1]):
    if t-last.get(k,-9)<.1: continue
    last[k]=t;a,p=smp(k);lv=vr*10**(rel[k]/20)*(.75+.5*min(g,1))*(.7 if k=='slide' else 1)
    s=int(t*SR)-(min(p,int(.12*SR)) if k in('impacto','pop','clique','tique') else 0);s0=max(0,-s);s=max(0,s);m=min(len(a)-s0,N-s)
    if m>0:F[s:s+m]+=a[s0:s0+m]*lv
pk=vr*10**(5/20);F=np.tanh(F/pk)*pk
mus,ini={'1':('m_uku',0),'2':('m_sneak',0),'3':('m_bright',0)}[n]
M=rd(f'snd/{mus}.mp3',2,['-ss',str(ini)])[:N];M=np.vstack([M,np.zeros((N-len(M),2),np.float32)]);M/=np.sqrt(np.mean(M**2))
h=480;sp=(act[::h]>.02).astype(float);g=np.zeros(len(sp));x=0
for i,q in enumerate(sp):
    al=.12 if q>x else .025;x+=al*(q-x);g[i]=x
lv=-9+(-13+9)*g; G=np.interp(np.arange(N),np.arange(len(g))*h,10**(lv/20))*vr
M=M*G[:,None];fo=int(1.0*SR);M[-fo:]*=np.linspace(1,0,fo)[:,None];M[:2400]*=np.linspace(0,1,2400)[:,None]
X=V+F+M
def lufs(a):
    r=subprocess.run(['ffmpeg','-hide_banner','-f','f32le','-ar',str(SR),'-ac','2','-i','-','-af','ebur128=peak=true','-f','null','-'],input=a.astype(np.float32).tobytes(),capture_output=True).stderr.decode(errors='ignore').split('Summary')[-1]
    L=[l.split() for l in r.splitlines()];return [float(l[1]) for l in L if l and l[0]=='I:'][0],[float(l[1]) for l in L if l and l[0]=='Peak:'][0]
I,P=lufs(X);X*=10**((-14-I)/20)
subprocess.run(['ffmpeg','-v','error','-y','-f','f32le','-ar',str(SR),'-ac','2','-i','-','-af','aresample=192000,alimiter=limit=0.8:level=false:attack=2:release=40,aresample=48000','-c:a','pcm_s16le',f'a/mix{n}.wav'],input=X.astype(np.float32).tobytes())
Y=rd(f'a/mix{n}.wav',2);r=lambda z:round(float(db(np.sqrt(np.mean(z[act>.02]**2)))),1)
wf=max(np.sqrt(np.mean(F[i:i+4800]**2)) for i in range(0,N-4800,2400))
print(n,'final',lufs(Y),'voz',r(np.repeat(V,2,1)),'trilha sob voz',r(M),'efeito mais alto',round(float(db(wf)),1),'nfx',len(J['fx']),'dur',N/SR)
