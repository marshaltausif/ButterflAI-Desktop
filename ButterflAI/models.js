/* All spatial coordinates are in mm. These are geometric starting points. */
const catalog=['Wire dipole','Inset patch','Coplanar Vivaldi','Bowtie','Yagi–Uda','Axial helix','Rectangular loop','Grounded monopole','Circular patch','Archimedean spiral','Folded dipole','Microstrip line','Planar patch array','Linear dipole array','Pyramidal horn','Log-periodic dipole array','Inverted F','Blank project'];
function model(index=0,f=1,er=4.4,h=1.6,n=3,rows=2){
 if(![index,f,er,h,n,rows].every(Number.isFinite)||!catalog[index]||f<.01||f>300||er<1||er>30||h<.001||h>100||!Number.isInteger(n)||!Number.isInteger(rows)||n<1||n>16||rows<1||rows>16)throw Error('Check frequency, dielectric and array inputs. Counts must be integers from 1 to 16.');
 const d={name:catalog[index],freq:f,span:.4,res:18,steps:12000,z0:50,active:1,objects:[]},l=299.792458/f,r=l*.002,g=l*.0065;
 const add=(name,type,params)=>d.objects.push({name,type,er:0,...params}),
 box=(name,a,b,er=0)=>add(name,'box',{a,b,er}),
 port=(a,b)=>add('Lumped port','port',{a,b}),
 wire=(name,pts)=>add(name,'wire',{pts,r}),
 poly=(name,pts,z=0)=>add(name,'polygon',{pts,z,h:0}),
 ground=(w,t)=>box('Ground',[-w,-t,0],[w,t,0]),
 dip=(x=0,y=0)=>{for(let i of [-1,1])wire('Arm '+i,[[x,y,i*g],[x,y,i*l*.24]]);port([x,y,-g],[x,y,g])},
 ring=(rad,N=72)=>Array.from({length:N},(_,i)=>[rad*Math.cos(2*Math.PI*i/N),rad*Math.sin(2*Math.PI*i/N)]),
 board=(w,t)=>{box('Dielectric',[-w,-t,0],[w,t,h],er);ground(w,t)};
 switch(index){
 case 0:dip();break;
 case 1:case 12:{
   const p=RF.synth({kind:index===1?'patch':'array',freq:f,er,h,nx:n,ny:rows});
   const geometry=RF.geometry(p);
   if(geometry.ports.length>32)throw Error('Reduce the array to 32 ports or fewer.');
   board(geometry.width/2,geometry.height/2);
   for(const o of geometry.shapes.slice(2))poly(o.id,o.points,h);
   for(const [x,y] of geometry.ports)port([x,y,0],[x,y,h]);break
 }
 case 2:{
   const A=l*.265,B=l*.45,T=l*.003;
   box('Substrate',[-A,-B,0],[A,B,h],er);
   for(const s of [-1,1]){
     const pts=[[s*T,-B],[s*A,-B],[s*A,B]];
     for(let i=50;i>=0;i--){const u=i/50;pts.push([s*(T+(.95*A-T)*Math.expm1(3.6*u)/Math.expm1(3.6)),B*(1.84*u-.84)])}
     poly('Flare '+s,pts,h)
   }
   port([-T,-B*.84,h],[T,-B*.84,h]);break
 }
 case 3:for(const s of [-1,1])poly('Triangle '+s,[[s*g,-g],[s*l*.235,-l*.115],[s*l*.235,l*.115],[s*g,g]]);port([-g,0,0],[g,0,0]);break;
 case 4:dip();for(let i=-1;i<=n;i++)if(i){const z=i<0?.26:.226-.001*i;wire(i<0?'Reflector':'Director '+i,[[i*l*.19,0,-l*z],[i*l*.19,0,l*z]])}break;
 case 5:{ground(l*.35,l*.35);const x=l/(2*Math.PI);wire('Helix',Array.from({length:n*32+1},(_,i)=>[x*Math.cos(i*Math.PI/16),x*Math.sin(i*Math.PI/16),2*g+i*l*.23/32]));port([x,0,0],[x,0,2*g]);break}
 case 6:case 10:{const X=index===6?.125*l:.24*l,Y=index===6?X:.024*l;
 wire('Bent wire',[[-g,-Y,0],[-X,-Y,0],[-X,Y,0],[X,Y,0],[X,-Y,0],[g,-Y,0]]);port([-g,-Y,0],[g,-Y,0]);break}
 case 7:ground(l*.31,l*.31);wire('Whip',[[0,0,2*g],[0,0,l*.24]]);port([0,0,0],[0,0,2*g]);break;
 case 8:{const a=l*.293/Math.sqrt(er);board(a*1.45,a*1.45);poly('Disk',ring(a),h);port([a*.33,0,0],[a*.33,0,h]);break}
 case 9:for(const s of [-1,1])wire('Spiral '+s,Array.from({length:n*40+1},(_,i)=>{let a=s*(g+.25*l*i/(40*n));return [a*Math.cos(i*Math.PI/20),a*Math.sin(i*Math.PI/20),0]}));port([-g,0,0],[g,0,0]);break;
 case 11:{const L=l*.23,W=RF.synth({freq:f,h,er}).feed/2;board(W+5*h,L);box('Strip',[-W,-L,h],[W,L,h]);for(const s of [-1,1])port([0,L*s,0],[0,L*s,h]);break}
 case 13:for(let i=0;i<n;i++)dip((i-(n-1)/2)*l*.5);break;
 case 14:{
   const X=.37*l,Y=.18*l,t=l*.008;
   box('Backshort',[-X,-Y,0],[X,Y,0]);
   const section=(x,y,a,b)=>{for(const s of [-1,1]){
      box('Sidewall',[s*x-t,-y,a],[s*x+t,y,b]);
      box('Broad wall',[-x-t,s*y-t,a],[x+t,s*y+t,b])
   }};
   section(X,Y,0,.56*l);
   for(let i=0;i<12;i++){
     const u=X+.044*l*i,v=Y+.031*l*i,x=u+.044*l,y=v+.031*l,z=(.56+i*.09)*l
     for(const side of [-1,1]){
       box('Flare shoulder',[side*(u-t),-v+t,z],[side*(x+t),v-t,z])
       box('Flare shoulder',[-x-t,side*(v-t),z],[x+t,side*(y+t),z])
     }
     section(x,y,z,(.56+(i+1)*.09)*l)
   }
   d.expectedPEC=2;
   wire('Probe',[[0,-Y+2*g,.32*l],[0,-Y+.215*l,.32*l]]);port([0,-Y+t,.32*l],[0,-Y+2*g,.32*l]);break
 }
 case 15:{
   let x=0,limit=Math.max(4,n),t=.013*l;
   for(let j=0;j<limit;j++){
     let len=l*.26*.86**j;
     for(let s of [-1,1])wire('Element '+(1+j),[[x,0,s*t],[x,s*(j%2?1:-1)*len,s*t]]);
     if(j!==limit-1)x+=.4*len
   }
   for(let s of [-1,1])wire('Boom',[[0,0,s*t],[x,0,s*t]]);
   port([x,0,-t],[x,0,t]);break
 }
 case 16:ground(.23*l,.15*l);wire('Shorted arm',[[-.1*l,0,0],[-.1*l,0,.05*l],[.09*l,0,.05*l]]);port([-.07*l,0,0],[-.07*l,0,.05*l]);break
 }
 if(index<17)d.recipe={index,frequencyGHz:f,epsilon:er,thicknessMM:h,count:n,rows};
 if([1,8,12].includes(index)){
  d.steps=40000;for(const o of d.objects)if(o.er>1)o.loss=er>=4?.02:er===2.33?.0012:er===2.2?.0009:.003;
 }
 if(index===4)d.steps=50000; if(index===14){d.steps=50000;d.fields=true}
 return JSON.parse(JSON.stringify(d,(k,v)=>typeof v==='number'?+v.toFixed(7):v))
}
function interpret(s,settings){
 const t=s.toLowerCase(),k=[/wire dipole|dipole/,/patch/,/vivaldi/,/bow[ -]?tie/,/yagi/,/helix|helical/,/loop/,/monopole/,/circular patch|disk/,/spiral/,/folded/,/microstrip line|transmission line/,/array/,/dipole array/,/horn/,/log[ -]?periodic|lpda/,/inverted[ -]?f/,/blank/].reduce((j,re,i)=>re.test(t)?i:j,-1);
 if(k<0||/antipodal|fractal|slot(ed|ted)? patch|sierpinski|parabolic/.test(t))throw Error('No exact family match. Try the primitive editor or an optional local model.');
 const f=t.match(/([\d.]+)\s*(ghz|mhz)/),size=t.match(/(\d+)\s*[×x]\s*(\d+)/),num=t.match(/(\d+)\s*(?:turn|element|director)/);
 if(f)settings[0]=Number(f[1])/(f[2]==='mhz'?1000:1);
 if(size){settings[3]=+size[1];settings[4]=+size[2]}else if(num)settings[3]=+num[1];
 for(const [key,e,h] of [['5880',2.2,1.575],['5870',2.33,3.175],['4003',3.55,.813],['fr4',4.4,1.6]])if(t.includes(key)){settings[1]=e;settings[2]=h}
 return model(k,...settings)
}
if(typeof module!=='undefined')module.exports={model,catalog,interpret};
