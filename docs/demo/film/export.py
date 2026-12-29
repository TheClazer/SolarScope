import sys,json,numpy as np
sys.path.insert(0,'../../..')
from PIL import Image
from solarscope import scan as C, shape as S, explore as X
from solarscope.features import NAMES,GROUPS
out=sys.argv[1]
lat,lon=map(float,sys.argv[2:4])
s=C.open_place(lat,lon,'RVCE campus',print)
H,W=s.prob.shape; print('size',H,W,s.meta.get('captured'))
Image.fromarray(s.image).save(out+'/photo.png')
Image.fromarray((s.prob*255).astype('uint8')).save(out+'/votes.png')
plain=np.zeros(s.lab.max()+1,bool); plain[1:]=s.votes>=s.cut
before=plain[s.lab]
# R: blob id low, G: blob id high, B: flags kept-before 1, final 2
im=np.zeros((H,W,3),'uint8'); im[...,0]=s.lab%256; im[...,1]=s.lab//256; im[...,2]=before*1+s.mask*2
Image.fromarray(im).save(out+'/blobs.png')
strip=[]
for i,n in enumerate(NAMES):
    Image.fromarray(s.layer(n)[...,:3]).resize((512,512),Image.LANCZOS).save(f'{out}/clue{i:02d}.png')
area=lambda m:float(m.sum()*C.GSD**2)
from scipy import ndimage as ndi
a=s.arrays[0]; x0,y0,x1,y1=a['bbox']; p=60
print('main before',area(before[y0:y1,x0:x1]),'after',area(s.mask[y0:y1,x0:x1]),a['bbox'])
def pick():
    ys,xs=np.nonzero(before[y0:y1,x0:x1]); v=s.prob[y0:y1,x0:x1][ys,xs]
    print('vote range on main roof',np.percentile(v,[0,25,50,75,90,99,100]).round(2))
    c=[]
    for i in np.argsort(-v)[:160:2]:
        q=s.pixel(int(xs[i]+x0),int(ys[i]+y0)); c.append((len(q['path']),-q['vote'],int(xs[i]+x0),int(ys[i]+y0),q))
    c.sort(key=lambda t:t[:4]); return c[0][0],c[0][2],c[0][3],c[0][4]
n,xx,yy,q=pick(); print('pixel',xx,yy,q['vote'],n)
for z in q['path']: print(z)
d=dict(size=W,arrays=s.arrays,rejected=s.rejected,votes=s.votes.tolist(),keep=s.keep.tolist(),cut=float(s.cut),pixel=q,names=list(NAMES),groups=list(GROUPS),
 areaBefore=area(before),areaAfter=area(s.mask),captured=s.meta.get('captured'))
d['raw']=[float(v) for v in s.feats[yy,xx]]
best=None; ys,xs=np.nonzero(s.mask[y0:y1,x0:x1]); P=np.c_[xs+x0+.8,ys+y0+.8]                 # smallest rectangle round the main roof
for t in np.radians(np.arange(0,90,.25)):
    R=np.array([[np.cos(t),np.sin(t)],[-np.sin(t),np.cos(t)]]); r=P@R.T; lo,hi=np.percentile(r,.6,0)-.4,np.percentile(r,99.4,0)+.4
    if best is None or np.prod(hi-lo)<best[0]: best=(np.prod(hi-lo),R,lo,hi)
_,R,lo,hi=best; d['rect']=(np.array([[lo[0],lo[1]],[hi[0],lo[1]],[hi[0],hi[1]],[lo[0],hi[1]]])@R).round(1).tolist()
for i,fr in enumerate(X.history(lat,lon)): Image.fromarray(fr['image']).save(f'{out}/year{i}.jpg',quality=92)
json.dump(d,open(out+'/scan.json','w'),default=lambda o:o.item() if hasattr(o,'item') else o.tolist())
print([(round(a['area']),a['bbox'],a['facing']) for a in s.arrays]); print('rejected',len(s.rejected),'blobs',len(s.votes),'plain',plain.sum(),'keep',s.keep.sum(),'total',d['areaBefore'],d['areaAfter'])
print(list(zip(NAMES,GROUPS)))
