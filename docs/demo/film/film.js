import * as T from 'three'
const W=1920,H=1080,$=i=>document.getElementById(i)
const cl=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)),lerp=(a,b,k)=>a+(b-a)*k
const io=x=>{x=cl(x);return x<.5?16*x**5:1-(-2*x+2)**5/2},ic=x=>{x=cl(x);return x*x*x*(x*(6*x-15)+10)},out=x=>1-(1-cl(x))**4
const ramp=(t,a,b)=>cl((t-a)/(b-a)),INK='#0f2233',SUN='#ffb21a',CLAY='#cf4a2e',MUTE='#5c6f80',CELL='#24486a'
const D=await(await fetch('data/scan.json')).json(),APP=await(await fetch('app.json')).json()
await document.fonts.load('600 40px IS');await document.fonts.load('450 40px IS')
const img=async u=>{const i=new Image;i.src=u;await i.decode();return i}
const px=async u=>{const i=await img(u),c=new OffscreenCanvas(1000,1000).getContext('2d',{willReadFrequently:true});c.drawImage(i,0,0,1000,1000);return c.getImageData(0,0,1000,1000).data}
// ------------------------------------------------------------ 3D
const R=new T.WebGLRenderer({canvas:$('gl'),antialias:true,preserveDrawingBuffer:true,powerPreference:'high-performance',logarithmicDepthBuffer:false})
R.setSize(W,H,false);R.outputColorSpace=T.LinearSRGBColorSpace;T.ColorManagement.enabled=false;R.setClearColor(0xf2f5f7,1)
{const g=R.getContext(),e=g.getExtension('WEBGL_debug_renderer_info');window.gpu=g.getParameter(e.UNMASKED_RENDERER_WEBGL)}
const S=new T.Scene,cam=new T.PerspectiveCamera(28,W/H,.05,200)
const tex=async u=>{const t=new T.Texture(await img(u));t.flipY=false;t.magFilter=T.NearestFilter;t.minFilter=T.LinearMipmapLinearFilter;t.anisotropy=16;t.needsUpdate=true;return t}
const years=[];for(let i=0;i<8;i++)years.push(await tex(i===7?'data/photo.png':`data/year${i}.jpg`))
const vd=await px('data/votes.png'),bd=await px('data/blobs.png'),N=1000
const v1=new Uint8Array(N*N),info=new Uint8Array(N*N*4)
const rej=D.votes.map((v,i)=>[i,v]).filter(q=>!D.keep[q[0]]).sort((a,b)=>a[1]-b[1]),ord={};rej.forEach((q,k)=>ord[q[0]]=k/(rej.length-1))
const rc=D.rect,ax=[rc[2][0]-rc[1][0],rc[2][1]-rc[1][1]],bx=[rc[1][0]-rc[0][0],rc[1][1]-rc[0][1]],L2=v=>v[0]**2+v[1]**2,longA=L2(ax)>L2(bx)?ax:bx
for(let i=0;i<N*N;i++){v1[i]=vd[i*4];const id=bd[i*4]+256*bd[i*4+1]-1,f=bd[i*4+2],x=i%N,y=i/N|0
 const before=f&1,fin=f>>1&1,p=cl(((x-rc[0][0])*longA[0]+(y-rc[0][1])*longA[1])/L2(longA))
 info[i*4]=id>=0&&!before&&!fin?255:0;info[i*4+1]=fin&&!before?p*255:id>=0?(ord[id]??0)*255:0;info[i*4+2]=before?255:0;info[i*4+3]=fin&&!before?255:0}
const dt=(a,f)=>{const t=new T.DataTexture(a,N,N,f);t.unpackAlignment=1;t.needsUpdate=true;return t}
const tv=dt(v1,T.RedFormat),ti=dt(info,T.RGBAFormat);tv.magFilter=tv.minFilter=T.LinearFilter
const PX=[D.pixel.x+.5,D.pixel.y+.5],w3=(x,y,h=0)=>new T.Vector3((x/N-.5)*10,h,(y/N-.5)*10)
const U={pA:{value:years[7]},pB:{value:years[7]},uWipe:{value:0},tV:{value:tv},tI:{value:ti},uO:{value:new T.Vector2(PX[0]/N,PX[1]/N)},uWave:{value:-9},uBump:{value:0},uBlob:{value:0},uRej:{value:0},uFill:{value:0},uFlat:{value:0},uPale:{value:0},uGrid:{value:0},uKeep:{value:0},uThick:{value:1}}
const HT=`uniform sampler2D pA,pB,tV,tI;uniform vec2 uO;uniform float uWipe,uWave,uBump,uBlob,uRej,uFill,uFlat,uPale,uGrid,uKeep;
float hAt(vec2 u){float v=textureLod(tV,u,0.).r,d=distance(u,uO)*10.;float w=smoothstep(0.,1.5,uWave-d);
 float hv=pow(v,1.25)*2.9*w+uBump*.5*exp(-pow((uWave-d-.35)/.32,2.));vec4 b=textureLod(tI,u,0.);float hb=0.;
 if(b.b>.5)hb=.34;else if(b.a>.5)hb=.34*smoothstep(b.g*.9,b.g*.9+.1,uFill);else if(b.r>.5)hb=.34*(1.-smoothstep(b.g*.86+.05,b.g*.86+.14,uRej));
 return mix(hv,hb,uBlob)*(1.-uFlat);}`
const M=500,box=new T.InstancedBufferGeometry,bg=new T.BoxGeometry(1,1,1);box.index=bg.index;box.attributes.position=bg.attributes.position;box.attributes.normal=bg.attributes.normal;box.instanceCount=M*M
const colMat=new T.ShaderMaterial({uniforms:U,vertexShader:HT+`varying vec2 vU,vC;varying vec3 vN,vP;void main(){int i=gl_InstanceID;vec2 c=vec2(float(i%${M}),float(i/${M}));vC=(c+.375)/${M}.;vU=(c+position.xz*1.004+.5)/${M}.;
 float h=hAt(vC);float y=position.y>0.?(normal.y>.5?h:h-.002):-.22;vP=vec3((vU.x-.5)*10.,y,(vU.y-.5)*10.);vN=normal;gl_Position=projectionMatrix*viewMatrix*vec4(vP,1.);}`,
fragmentShader:HT+`varying vec2 vU,vC;varying vec3 vN,vP;void main(){bool top=vN.y>.5;vec2 u=top?vU:vC;
 vec3 a=texture2D(pA,u).rgb,b2=texture2D(pB,u).rgb;float wd=(u.x*.8+u.y*.6)/1.4;vec3 ph=mix(a,b2,uWipe<=0.?0.:uWipe>=1.?1.:smoothstep(wd-.004,wd+.004,uWipe));
 vec3 c=ph;float g=dot(ph,vec3(.3,.59,.11));float d=distance(vC,uO)*10.;float w=smoothstep(0.,1.5,uWave-d);
 float pale=max(uPale,w*(1.-uFlat)*(1.-uBlob));c=mix(c,vec3(.80+.19*g)*vec3(.97,.985,1.),pale*.9);
 vec3 sun=vec3(1.,.698,.102),clay=vec3(.81,.29,.18);float v=textureLod(tV,vC,0.).r;
 c=mix(c,mix(vec3(1.,.86,.55),sun,smoothstep(.2,.6,v)),smoothstep(.05,.3,v)*w*(1.-uBlob)*(1.-uFlat)*.95);
 vec4 b=textureLod(tI,vC,0.);float o=b.g*.86;
 float on=0.;vec3 k=sun;if(b.b>.5)on=1.;else if(b.a>.5)on=smoothstep(b.g*.9,b.g*.9+.05,uFill);else if(b.r>.5){k=mix(sun,clay,smoothstep(o-.05,o+.02,uRej));on=1.-smoothstep(o+.1,o+.15,uRej);}
 c=mix(c,mix(k,k*(.55+.7*g),.45),on*max(uBlob*(1.-uFlat),uKeep)*mix(.92,.5,uKeep));
 if(top&&uGrid>0.){vec2 q=abs(fract(u*1000.)-.5);float e=smoothstep(.5-fwidth(u.x*1000.)*1.6,.5,max(q.x,q.y));c=mix(c,vec3(1.),e*uGrid*.55);}
 float sh=1.;if(!top)sh=abs(vN.x)>.5?(vN.x<0.?.95:.78):.87;
 if(vP.y<-.001&&!top){c=vec3(.97);sh=abs(vN.x)>.5?.88:.95;}
 vec2 L=normalize(vec2(-.75,-.6));float occ=0.;if(vP.y>-.001){for(int s=1;s<=26;s++){float r=float(s)*.045;vec2 q=u+L*r/10.;if(q.x<0.||q.y<0.)break;occ=max(occ,smoothstep(0.,.12,hAt(q)-(vP.y+r*1.15)));}}
 c*=sh*(1.-.24*occ);gl_FragColor=vec4(c,1.);}`})
const cols=new T.Mesh(box,colMat);cols.frustumCulled=false;S.add(cols)
const shMat=new T.ShaderMaterial({transparent:true,depthWrite:false,vertexShader:'varying vec2 p;void main(){p=position.xy;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:'varying vec2 p;void main(){vec2 q=abs(p-vec2(.35,-.45))-vec2(4.5);float d=length(max(q,0.))+min(max(q.x,q.y),0.);gl_FragColor=vec4(.06,.13,.2,.30*pow(1.-smoothstep(-.6,2.1,d),2.));}'})
const shp=new T.Mesh(new T.PlaneGeometry(18,18),shMat);shp.rotation.x=-Math.PI/2;shp.position.y=-.24;S.add(shp)
const sheets=[];for(let i=0;i<20;i++){const t=await tex(`data/clue${String(i).padStart(2,'0')}.png`);t.magFilter=T.LinearFilter;const m=new T.Mesh(new T.PlaneGeometry(10,10),new T.MeshBasicMaterial({map:t,transparent:true,side:T.DoubleSide}));
 const uv=m.geometry.attributes.uv;for(let k=0;k<4;k++)uv.setY(k,1-uv.getY(k));m.rotation.x=-Math.PI/2;m.renderOrder=5+i;S.add(m);sheets.push(m)}
// ------------------------------------------------------------ camera: target px,py,height, dist, azimuth, elevation, shift
const K=[[0,500,500,0,25,0,90,.2],[6.2,500,500,0,23.4,0,90,.2],[8.8,500,500,0,27,-34,33,.2],[11.4,500,500,0,26.4,-25,33,.2],[14.7,PX[0],PX[1],0,1.0,-9,58,.2],[17,PX[0],PX[1],0,.86,-4,60,.2],
[20.8,500,500,3.8,38,-40,20,.085],[27.2,500,500,3.8,37,-31,22,.085],[27.21,500,520,.2,25,-34,40,.17],[38,500,520,.2,25,-34,40,.17],[43.4,500,520,.3,22,-14,28,.19],[47.6,500,520,.3,21.5,-6,26,.19],[50.4,500,510,0,24.5,-22,46,.19],[56.6,500,510,0,24,-14,48,.19],
[59.2,388,745,0,4.5,-14,56,.2],[64.2,388,745,0,4.2,-6,60,.2],[67,500,500,0,24.06,0,90,.2],[86.6,500,500,0,24.06,0,90,.2],[88.4,392,748,0,5.6,0,90,.2],[92.4,392,748,0,5.3,0,90,.2],[94.2,548,225,0,5.6,-6,66,.2],[98.2,548,225,0,5.2,0,68,.2],[101.2,500,500,0,30,-30,35,.24],[107,500,500,0,29,-20,35,.24]]
function camera(t){let i=0;while(i<K.length-2&&t>=K[i+1][0])i++;const a=K[i],b=K[i+1],k=(b[0]-a[0]>1.5&&Math.abs(Math.log(a[4]/b[4]))<.12&&Math.abs(a[6]-b[6])<8)?ramp(t,a[0],b[0]):ic(ramp(t,a[0],b[0]))
 const g=j=>lerp(a[j],b[j],k),big=Math.abs(Math.log(a[4]/b[4]))>1.2,d=Math.exp(lerp(Math.log(a[4]),Math.log(b[4]),k));let kx=k
 if(big){const den=1/b[4]-1/a[4];kx=(1/d-1/a[4])/den;kx=lerp(k,kx,b[4]<a[4]?-0:0);kx=b[4]<a[4]?1-(d-b[4])/(a[4]-b[4]):(d-a[4])/(b[4]-a[4])}
 const p=w3(lerp(a[1],b[1],kx),lerp(a[2],b[2],kx),g(3)),az=g(5)*Math.PI/180,el=Math.min(89.99,g(6))*Math.PI/180
 cam.position.set(p.x+d*Math.cos(el)*Math.sin(az),p.y+d*Math.sin(el),p.z+d*Math.cos(el)*Math.cos(az));cam.lookAt(p);cam.near=d*.05;cam.far=d*5+30;cam.setViewOffset(W,H,-g(7)*W,0,W,H);cam.updateMatrixWorld()}
const pr=v=>{const q=v.clone().project(cam);return[(q.x+1)*W/2,(1-q.y)*H/2]}
// ------------------------------------------------------------ 2D overlay
const X=$('ov').getContext('2d');const F=(s,w=600)=>{X.font=`${w} ${s}px IS`;X.letterSpacing=(-s*.022)+'px'}
const line=(P,w,c,close)=>{X.beginPath();P.forEach((p,i)=>i?X.lineTo(...p):X.moveTo(...p));close&&X.closePath();X.lineWidth=w;X.strokeStyle=c;X.lineJoin=X.lineCap='round';X.stroke()}
const part=(P,k)=>{if(k>=1)return P;let L=0;const s=P.slice(1).map((p,i)=>{const d=Math.hypot(p[0]-P[i][0],p[1]-P[i][1]);L+=d;return d});let r=L*k;const o=[P[0]];for(let i=0;i<s.length;i++){if(r>s[i]){o.push(P[i+1]);r-=s[i]}else{const q=r/s[i];o.push([lerp(P[i][0],P[i+1][0],q),lerp(P[i][1],P[i+1][1],q)]);break}}return o}
const dot=(x,y,r,c)=>{X.beginPath();X.arc(x,y,Math.max(0,r),0,7);X.fillStyle=c;X.fill()}
const txt=(s,x,y,c=INK,al='left')=>{X.fillStyle=c;const j=s.indexOf('²');if(j<0){X.textAlign=al;X.fillText(s,x,y);return}
 const f=X.font,z=+f.match(/([\d.]+)px/)[1],a=s.slice(0,j),b=s.slice(j+1),w=X.measureText(a).width,sf=f.replace(/[\d.]+px/,z*.62+'px');X.font=sf;const w2=X.measureText('2').width;X.font=f;if(al==='center')x-=(w+w2+X.measureText(b).width)/2
 X.textAlign='left';X.fillText(a,x,y);X.fillText(b,x+w+w2+1,y);X.font=sf;X.fillText('2',x+w+1,y-z*.32);X.font=f}
const pill=(s,x,y,k)=>{if(k<=0)return;X.save();X.translate(x,y);X.scale(k,k);F(24);const w=X.measureText(s).width+28;X.shadowColor='#0f223344';X.shadowBlur=14;X.shadowOffsetY=4;X.fillStyle='#fff';X.beginPath();X.roundRect(-w/2,-21,w,42,11);X.fill();X.shadowColor='#0000';txt(s,0,8.5,INK,'center');X.restore()}
const nf=n=>Math.round(n).toLocaleString('en-US'),mix=(a,b,k)=>{const h=s=>[1,3,5].map(i=>parseInt(s.slice(i,i+2),16)),p=h(a),q=h(b);return`rgb(${p.map((v,i)=>Math.round(lerp(v,q[i],k)))})`}
const vcol=p=>p<.5?mix(CELL,'#b9b08f',p*2):mix('#b9b08f',SUN,(p-.5)*2)
const rnd=s=>()=>(s=Math.imul(s^s>>>15,2246822519)+1013|0,((s^s>>>13)>>>0)/4294967296)
function logo(x,y,s,k){for(let i=0;i<9;i++){const q=out(k*2.2-i*.13);const c=s*.27*q,cx=x+(i%3)*s*.35+s*.135,cy=y+(i/3|0)*s*.35+s*.135;X.fillStyle=[4,5,8].includes(i)?SUN:CELL;X.beginPath();X.roundRect(cx-c/2,cy-c/2,c,c,c*.22);X.fill()}}
// the real path of the real tree for this pixel
const path=D.pixel.path,PT=[0];{let q=0;path.forEach((_,i)=>{q+=i<3?.95:i<path.length-1?.95*Math.pow(.72,i-2)+.16:.5;PT.push(q)})}
const NP=[[170,590]];path.forEach((s,i)=>NP.push([170+(i+1)*(1560/path.length),NP[i][1]+(s.yes?-44:44)]));{const my=Math.min(...NP.map(p=>p[1])),My=Math.max(...NP.map(p=>p[1])),o=640-(my+My)/2;NP.forEach(p=>p[1]+=o)}
function curve(a,b,k){const P=[];for(let i=0;i<=16;i++){const u=i/16*k,e=u*u*(3-2*u);P.push([lerp(a[0],b[0],u),lerp(a[1],b[1],e)])}return P}
function twig(x,y,ang,len,dep,r,k,w,leaf){if(k<=0)return;const q=cl(k),x2=x+Math.cos(ang)*len*q,y2=y+Math.sin(ang)*len*q;line([[x,y],[x2,y2]],w,'#b8c5cf');if(dep===0){dot(x2,y2,leaf[1]*cl(k),leaf[0]);return}
 const sp=.36+r()*.2;twig(x2,y2,ang-sp,len*(.7+r()*.12),dep-1,r,k-.55,w*.72,leaf);twig(x2,y2,ang+sp,len*(.7+r()*.12),dep-1,r,k-.55,w*.72,leaf)}
function trees(t){const e=t-28;if(e<0||t>38.8)return;const zo=io(ramp(e,6.5,7.6)),fade=1-ic(ramp(t,38,38.6));X.save();X.globalAlpha=fade
 // forest
 const slot=i=>[230+(i%10)*162,540+(i/10|0)*205]
 const me=13;if(e>6.7){for(let i=0;i<30;i++){const[x,y]=slot(i),r=rnd(i*97+11),dl=Math.hypot(i%10-3,(i/10|0)-1)*.1,k=(e-6.95-dl)*3.4,v=i===me?D.pixel.trees[D.pixel.tree]:D.pixel.trees[i===D.pixel.tree?me:i];const lit=ic(ramp(e,8.0+dl,8.4+dl));twig(x,y,-Math.PI/2,47,4,r,k,5,[mix('#c9d4dc','#c9d4dc',0)&&(lit>0?mixv(v,lit):'#c9d4dc'),5.4+lit*2.2]);F(19,550);X.globalAlpha=fade*lit;txt(Math.round(v*100)+'%',x,y+27,MUTE,'center');X.globalAlpha=fade}}
 // one path
 if(zo<1){X.save();const[sx,sy]=slot(me);const sc=lerp(1,.05,zo);X.globalAlpha=fade*(1-ic(ramp(zo,.7,1)));X.translate(lerp(0,sx-960*.05,zo),lerp(0,sy-40-640*.05,zo));X.scale(sc,sc)
  let cur=0;while(cur<path.length&&e>=PT[cur+1])cur++
  for(let i=0;i<=Math.min(cur,path.length-1);i++){const k=out(ramp(e,PT[i]+(i<3?.4:0),PT[i+1])),a=NP[i],b=NP[i+1],s=path[i],r=rnd(i*31+5);twig(a[0],a[1],s.yes?.75:-.75,46,3,r,(e-PT[i])*4-.4,4,['#c9d4dc',4]);line(curve(a,b,k),11,vcol(s.panel))
   if(k>0&&k<1){const q=curve(a,b,k).at(-1);dot(...q,17,SUN);dot(...q,8,'#fff')}}
  for(let i=0;i<=Math.min(cur,path.length);i++){const p=i<path.length?out(ramp(e,PT[i],PT[i]+.3)):0;dot(...NP[i],15*p,'#fff');dot(...NP[i],10*p,i?vcol(path[i-1].panel):CELL)}
  if(cur>=path.length){const q=out(ramp(e,PT.at(-1),PT.at(-1)+.4));dot(...NP.at(-1),34*q,SUN);F(30);txt(Math.round(D.pixel.leaf*100)+'%',NP.at(-1)[0],NP.at(-1)[1]-54,INK,'center')}
  X.restore()
  const i=Math.min(cur,path.length-1),s=path[i],a=(1-ramp(e,6.2,6.5));X.save();X.globalAlpha=a*fade;F(44,600);const q=`${s.clue} up to ${s.cut.toFixed(2)}?`;txt(q,110,290);const w=X.measureText(q).width;F(44,600);const k=out(ramp(e,PT[i]+(i<3?.32:0),PT[i]+(i<3?.6:.1)));X.globalAlpha=a*k*fade;txt(`${s.value.toFixed(2)}, ${s.yes?'yes':'no'}`,110+w+22,290,s.yes?'#1d5c94':CLAY);X.restore()}
 X.restore()}
function mixv(v,l){const c=v<.5?[CELL,'#b9b08f',v*2]:['#b9b08f',SUN,(v-.5)*2];const h=s=>[1,3,5].map(i=>parseInt(s.slice(i,i+2),16)),p=h(c[0]),q=h(c[1]),b=h('#c9d4dc');return`rgb(${p.map((x,i)=>Math.round(lerp(b[i],lerp(x,q[i],c[2]),l)))})`}
// ------------------------------------------------------------ words
const C=[
[.35,4.9,300,'Spot the solar panels.','You have four seconds.'],[5.05,6.7,300,'Tricky, from up here.'],
[8,11.5,470,['SolarScope',138],'Automated detection of solar panel installations using high-resolution satellite images'],
[13.4,17.3,330,'A photo is only squares of colour.','Each square here covers 30 cm of ground.'],
[18.6,27.1,270,'So we measure each one 20 ways.','Colour, texture, lines, and what surrounds it.',560],
[27.35,34.3,130,'A decision tree asks one question at a time.',null,1500],
[35,38.4,130,`Thirty trees vote: ${Math.round(D.pixel.vote*100)}% panel.`,'One pixel done.',1500],
[39,43.2,300,'Now ask a million pixels.','Taller means more trees said panel.',620],
[43.5,47.7,300,'Shadows and roof edges fool it.','On our test photo, only 12% of its detections were right.',600],
[48.6,57,270,'So a second forest checks the shape.','Is it the right size? Is the outline clean? Does it sit in tidy rows?',640],
[58.6,64.4,270,'Panels come in rectangles.','So each array is filled out towards its full outline.',620],
[66.2,70,270,'Five arrays, measured.','About 242 kW, estimated from the area.',640],
[88.3,92.6,250,'Now go back in time.',null,640],
[94,98.5,270,'Not perfect yet.','On our test photo, 60% of detections are right, up from 12%. It still misses about half the arrays, like the small ones on this red roof.',650],
[100.6,108,430,['SolarScope',138],'Machine learning written from scratch in NumPy: decision trees, random forests, K-means, hill climbing and simulated annealing.',720]]
const capt=[[70.9,74.6,'Pick a place. The scan takes seconds.'],[74.8,78.2,'Click a pixel to see how all 30 trees voted.'],[78.4,81.8,'Train a tree or a whole forest, live.'],[82,86,'Hill climbing gets stuck. Simulated annealing gets out.']]
const words=(p,s,sz)=>{const d=document.createElement('div');d.className=sz?'h':'s';if(sz)d.style.fontSize=sz+'px';d.innerHTML=s.split(' ').map(w=>`<span class=w><i>${w}&nbsp;</i></span>`).join('');p.append(d);return[...d.querySelectorAll('i')]}
const mk=(a,b,y,h,s,w,x)=>{const e=document.createElement('div');e.className='c';e.style.top=y+'px';if(w)e.style.width=w+'px';if(x!=null)e.style.left=x+'px';const A=words(e,Array.isArray(h)?h[0]:h,Array.isArray(h)?h[1]:78),B=s?words(e,s,0):[];$('txt').append(e);return{a,b,e,A,B}}
const L=C.map(c=>mk(...c));capt.forEach(([a,b,s])=>{const l=mk(a,b,952,[s,46],null,1500,210);L.push(l)})
{const n=mk(101.6,108,798,['Rayyan Shaikh, Pooja Nagesh, Aiman Suhana',29],null,800);const g=mk(102,108,846,['github.com/TheClazer/SolarScope',29],null,800);const q=mk(95,98.5,905,['Scores: one RVCE photo, with outlines drafted by AI and not yet checked.',21],null,680);n.e.style.color=g.e.style.color=q.e.style.color='#45596b';L.push(n,g,q)}
function text(t){for(const l of L){const on=t>=l.a&&t<l.b;l.e.style.opacity=on?1:0;if(!on)continue;const x=l.b>107?0:io(ramp(t,l.b-.4,l.b));l.A.forEach((e,i)=>e.style.transform=`translateY(${(1-out(ramp(t,l.a+i*.055,l.a+.75+i*.055)))*112-x*112}%)`);l.B.forEach((e,i)=>e.style.transform=`translateY(${(1-out(ramp(t,l.a+.45+i*.018,l.a+1.1+i*.018)))*125-x*125}%)`)}}
// ------------------------------------------------------------ recorded app
const mk0=APP.marks,CL=[[69.4,71.3,0,0],[71.3,74.9,mk0.scan-1.25,1.72],[74.9,78.4,mk0.mapstill-.05,1.12],[78.4,80.2,mk0.lab+1.3,1],[80.2,82,mk0.forest-.8,1.25],[82,83.8,mk0.search-.3,2.1],[83.8,86.3,mk0.anneal-.7,2.9],[86.3,99,0,0]]
const seen=new Map,shotAt=async(c,t)=>{if(!c[3])return[mapImg,'M'];const src=c[2]+(Math.min(t,c[1])-c[0])*c[3],f=APP.frames;let lo=0,hi=f.length-1;while(lo<hi){const m=lo+hi+1>>1;f[m]<=src?lo=m:hi=m-1}if(!seen.has(lo)){seen.set(lo,await img(`app/${String(lo).padStart(5,'0')}.jpg`));if(seen.size>6)seen.delete(seen.keys().next().value)}return[seen.get(lo),lo]}
const ax2=$('app').getContext('2d');let shown=-1
async function app(t){const w=$('win');if(t<69.4||t>87.7){w.style.opacity=0;return}
 const i=Math.max(0,CL.findIndex(c=>t<c[1])),c=CL[i],back=t>86.1,[im,key]=await shotAt(c,t),q=i?ic(ramp(t,c[0],c[0]+.3)):1
 if(key!==shown||q<1){if(q<1){ax2.globalAlpha=1;ax2.drawImage((await shotAt(CL[i-1],c[0]))[0],0,0,1920,1080)}ax2.globalAlpha=q;ax2.drawImage(im,0,0,1920,1080);ax2.globalAlpha=1;shown=q<1?-1:key}
 // the photo inside the window lands exactly on the 3D photo
 const tl=pr(w3(0,0)),br=pr(w3(1000,1000)),s0=(br[0]-tl[0])/AR[2],k=back?1-io(ramp(t,86.15,87.2)):io(ramp(t,69.75,70.9)),s=lerp(s0,1500/1440,k),x=lerp(tl[0]-AR[0]*s0,210,k),y=lerp(tl[1]-AR[1]*s0,58,k)
 w.style.opacity=back?1-ramp(t,87.2,87.6):ramp(t,69.4,69.75);w.style.transform=`translate(${x}px,${y}px) scale(${s})`}
const mapImg=await img('app_map.png');const AR=[210.6,76,638.6]
// ------------------------------------------------------------ frame
function overlay(t){X.clearRect(0,0,W,H)
 // sun timer
 if(t<5.6){const k=ramp(t,.9,4.9),q=1-io(ramp(t,5.05,5.5)),a=out(ramp(t,.3,.9))*q,A=u=>{const g=Math.PI*(1-u);return[370+Math.cos(g)*260,800-Math.sin(g)*150]};const P=[];for(let i=0;i<=60;i++)P.push(A(i/60));X.globalAlpha=a;line(P,4,'#d3dde4');line(part(P,Math.max(.001,k)),4,SUN);line([[80,800],[660,800]],4,INK);X.save();X.beginPath();X.rect(0,0,900,798);X.clip();dot(...A(k),36,SUN);X.restore();X.globalAlpha=1}
 if(t>7.6&&t<11.6){X.globalAlpha=1-ramp(t,11.1,11.5);logo(114,330,112,ramp(t,7.6,9));X.globalAlpha=1}
 if(t>100.3)logo(114,290,112,ramp(t,100.3,101.7))
 // chosen pixel
 if(t>14.2&&t<18.6){const k=out(ramp(t,14.4,15.1)),x=D.pixel.x,y=D.pixel.y,g=lerp(3,0,k);X.globalAlpha=k*(1-ramp(t,18,18.6));line([[x-g,y-g],[x+1+g,y-g],[x+1+g,y+1+g],[x-g,y+1+g]].map(p=>pr(w3(...p))),5,SUN,1);X.globalAlpha=1}
 // needle and layer names
 if(t>18.4&&t<28){const f=1-ic(ramp(t,26.8,27.3)),h=ic(ramp(t,20.6,24.6))*8.35;X.globalAlpha=f*ramp(t,18.4,18.9);const b=pr(w3(...PX,0)),e=pr(w3(...PX,h));line([b,e],4,SUN);dot(...b,8,SUN)
  sheets.forEach((m,i)=>{const y=m.position.y;const k=out(ramp(h,y-.05,y+.4));if(h<(i+1)*.41-.03)return;const p=pr(w3(...PX,y));dot(...p,7*k,'#fff');dot(...p,4.5*k,SUN);const c=[[0,0],[N,0],[N,N],[0,N]].map(q=>pr(w3(...q,y))).sort((a,b)=>b[0]-a[0])[0];X.globalAlpha=f*k;F(19,550);txt(D.names[i],c[0]+16,c[1]+6,INK);X.textAlign='right';F(19,500);txt(D.raw[i].toFixed(2),c[0]+232,c[1]+6,'#1d5c94','right');X.globalAlpha=f});X.globalAlpha=1}
 trees(t)
 if(t>39.4&&t<43.2){X.globalAlpha=ramp(t,39.4,39.9)*(1-ramp(t,42.8,43.2));F(58,600);txt(nf(1e6*Math.pow(ic(ramp(t,39.4,42.6)),2)),110,640,'#b87700');X.globalAlpha=1}
 if(t>49.4&&t<57){const k=U.uRej.value,left=110-rej.filter((_,i)=>i/(rej.length-1)*.86+.02<k).length;X.globalAlpha=ramp(t,49.4,49.9)*(1-ramp(t,56.6,57));F(120,600);txt(String(left),104,760,left===5?'#b87700':INK);const w=X.measureText(String(left)).width;F(31,450);txt(left===5?'shapes kept':'shapes left',122+w,760,'#45596b');X.globalAlpha=1}
 if(t>59.4&&t<65){const k=ic(ramp(t,59.6,60.9)),P=[...D.rect,D.rect[0]].map(p=>pr(w3(...p,.36)));X.globalAlpha=(1-ramp(t,64.2,64.7));X.setLineDash([16,13]);line(part(P,Math.max(k,.001)),5,INK);X.setLineDash([]);F(120,600);X.globalAlpha*=ramp(t,59.4,59.9);const s=nf(lerp(542.8,676.4,cl(U.uFill.value)));txt(s,104,760,INK);const w=X.measureText(s).width;F(31,450);txt('m² on this roof',122+w,760,'#45596b');X.globalAlpha=1}
 const o=ramp(t,65.8,67.6);if(t>65.8&&t<69.8||t>100.2){const f=t<70?1-ramp(t,69.4,69.8):ramp(t,100.6,101.6);D.arrays.forEach((a,i)=>{X.globalAlpha=f;const k=t<70?ic(ramp(t,65.9+i*.13,66.9+i*.13)):1;a.rings.forEach(r=>k>0&&line(part(r.map(p=>pr(w3(...p,.005))),k),4,SUN));if(t<70){const c=pr(w3((a.bbox[0]+a.bbox[2])/2,a.bbox[1]));X.globalAlpha=f;pill(nf(a.area)+' m²',c[0],c[1]-34,out(ramp(t,66.9+i*.13,67.4+i*.13)))}});X.globalAlpha=1}
 if(t>66.6&&t<70){X.globalAlpha=ramp(t,66.6,67)*(1-ramp(t,69.6,70));F(120,600);const s=nf(1209*out(ramp(t,66.6,68.2)));txt(s,104,760);const w=X.measureText(s).width;F(31,450);txt('m² of panels',122+w,760,'#45596b');X.globalAlpha=1}
 // years
 if(t>87.9&&t<92.9){const f=ramp(t,88.2,88.6)*(1-ramp(t,92.3,92.7));X.globalAlpha=f;const y=YR(t);if(y.i&&y.k<.8)y.i--;const n=[2017,2018,2019,2022,2023,2024,2025,2026];F(210,600);txt(String(n[y.i]),96,690);const s=y.i===0?'Bare roof':'Solar panels';F(31,450);txt(s,114,750,y.i?'#b87700':'#45596b');n.forEach((q,i)=>{const x=118+i*78;if(i)line([[x-78,830],[x,830]],3,i<=y.i?SUN:'#d3dde4');});n.forEach((q,i)=>dot(118+i*78,830,i===y.i?14:7,i<=y.i?SUN:'#c4d0d8'));line([...D.rect,D.rect[0]].map(p=>pr(w3(...p,.005))),4,SUN);X.globalAlpha=1}
 // missed panels
 if(t>94&&t<99){D.rejected.filter(r=>{const p=r.rings[0][0];const Q=[[575,122],[650,195],[505,330],[450,275]];return Q.every((a,i)=>{const b=Q[(i+1)%4];return(b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])>0})}).forEach((r,i)=>{const k=ic(ramp(t,94.4+i*.05,95.1+i*.05));X.globalAlpha=1-ramp(t,98.2,98.7);r.rings.forEach(q=>k>0&&line(part(q.map(p=>pr(w3(...p,.005))),k),4.5,'#ff5a38'))});X.globalAlpha=1}}
const YT=[88.3,89.8,90.35,90.65,90.95,91.25,91.55,91.85];function YR(t){let i=0;while(i<7&&t>=YT[i+1])i++;return{i,k:ic(ramp(t,YT[i],YT[i]+(i<2?.5:.26)))}}
window.DUR=106
window.seek=async t=>{camera(t);const u=U
 u.uWave.value=t<38.4?-9:lerp(0,15,Math.pow(ramp(t,38.9,43),1.35));u.uBump.value=ramp(t,38.6,39.2)*(1-ramp(t,42.4,43.2))
 u.uBlob.value=ic(ramp(t,48.2,49.6));u.uRej.value=lerp(0,1.05,ramp(t,50.6,55.6));u.uFill.value=1.05*ic(ramp(t,61,62.9));u.uFlat.value=t>70?1:ic(ramp(t,64.6,66.3))
 u.uPale.value=t<48?0:t<70?ic(ramp(t,48.2,49.6))*(1-ic(ramp(t,64.4,66))):0
 u.uKeep.value=t>64?(t<88?ic(ramp(t,64.6,66)):t>100?ic(ramp(t,100,101.4)):0)*(1-ramp(t,86.6,87.4)*(t<88?1:0)):0
 u.uGrid.value=ramp(t,13.6,14.6)*(1-ramp(t,17.2,18));u.uFill.value=u.uFill.value>1?1.05:u.uFill.value
 let a=7,b=7,wp=0;if(t>87.4&&t<93.2){if(t<88.3){a=7;b=0;wp=ic(ramp(t,87.5,88.3))*1.02}else{const y=YR(t);a=y.i?y.i-1:0;b=y.i;wp=y.i?y.k*1.02:1}}u.pA.value=years[a];u.pB.value=years[b];u.uWipe.value=wp
 sheets.forEach((m,i)=>{const s0=19.2+(19-i)*.06,k=ic(ramp(t,s0,s0+1.6));m.visible=t>s0&&t<27.5;m.position.y=.02+(i+1)*.41*k;m.material.opacity=ramp(t,s0,s0+.35)})
 const vis=t<27.3||t>37.9;$('gl').style.opacity=t>70&&t<87.1?0:t<30?1-ic(ramp(t,26.6,27.15)):ic(ramp(t,38,38.7));if(vis)R.render(S,cam)
 overlay(t);text(t);await app(t);{const q=(a,b,c,d)=>io(ramp(t,a,b))*(1-io(ramp(t,c,d)));$('side').style.transform=`translateX(${-900*(1-Math.max(q(12.3,13.3,19.2,20.5),q(57.6,58.7,64.9,66),q(87.3,88.3,98.7,99.9)))}px)`}$('cred').style.opacity=t>27.2&&t<38?0:t>70&&t<87.6?0:1}
await window.seek(0);window.ready=true
