/* Analytical antenna workbench. Geometry in mm, frequencies in GHz, angles in degrees.
 * See RF.md for equations, validation and scope. Standalone in browser or Node. */
(function (root) {
  "use strict";
  const { PI, sqrt, cos, sin, log, abs, min, max, hypot } = Math;
  const rad = PI / 180, c = 299.792458, epsilon0 = 8.8541878128e-12, eta0 = 376.730313668;
  const inRange = (x, a, b) => Number.isFinite(x) && x >= a && x <= b;
  const base = { kind:"patch", freq:2.45, er:4.4, h:1.6, tanD:.02, z0:50, nx:2, ny:2, scan:0, az:0 };
  const sinc = x => abs(x) < 1e-8 ? 1 : sin(x)/x;
  const dB = r => 20*Math.log10(max(1e-15, abs(r)));
  function validate(p, initial=false) {
    const errors = [];
    if (!p || !["patch","dipole","array"].includes(p.kind)) return ["Unknown antenna type."];
    const check = (key,lo,hi) => {
      if (!inRange(p[key],lo,hi)) errors.push(key+" must be in the range "+lo+" to "+hi+".");
    };
    check("freq",.01,300);
    check("z0",10,200);
    if(p.az!==undefined) check("az",-360,360);
    if (p.kind !== "dipole") {
      check("er",1,30); check("h",.001,100); check("tanD",0,.2);
    }
    if (p.kind === "array") {
      check("nx",1,16); check("ny",1,16); check("scan",-90,90);
      if(p.az===undefined) errors.push("Array azimuth is required.");
      if (![p.nx,p.ny].every(Number.isInteger)) errors.push("Array counts must be integers.");
    }
    if (initial) return errors;
    for (const key of ["W","L","gap"]) check(key,1e-6,1e6);
    if (p.kind === "dipole") {
      if (p.gap >= .2*p.L || p.W >= .2*p.L) errors.push("Dipole width and gap must each be less than 20% of length.");
    } else {
      check("feed",1e-6,1e6); check("margin",1e-6,1e6);
      if (!Number.isFinite(p.inset) || p.inset<0 || p.inset >= p.L/2)
        errors.push("Inset must be at least zero and less than half the patch length.");
      if (p.feed+2*p.gap >= p.W) errors.push("The feed and both gaps must fit inside the patch width.");
      if (p.kind === "array") {
        check("dx",1e-6,1e6); check("dy",1e-6,1e6);
        if (p.dx<=p.W || p.dy<=p.L+p.margin) errors.push("Increase array spacing. Use dx > W and dy > L + margin.");
      }
    }
    return errors;
  }
  function requireValid(p,initial) {
    const errors=validate(p,initial);
    if (errors.length) throw new RangeError(errors.join(" "));
  }
  // Microstrip quasi-static effective permittivity and characteristic impedance.
  function effective(er,u) {
    return (er+1)/2+(er-1)/2*(1/sqrt(1+12/u)+(u<1?.04*(1-u)**2:0));
  }
  function lineZ(er,h,w) {
    const u=w/h;
    return (u<=1?60*log(8/u+u/4):120*PI/(u+1.393+.667*log(u+1.444)))/sqrt(effective(er,u));
  }
  function guided({er,h,W}) {
    const u=W/h, ee=effective(er,u);
    return {ee,dl:.412*h*(ee+.3)*(u+.264)/((ee-.258)*(u+.8))};
  }
  function bisect(fn,lo,hi,n=48) {
    let a=fn(lo);
    for(let i=0;i<n;i++) {
      const mid=(lo+hi)/2, b=fn(mid);
      if (b===0) return mid;
      if ((a<0)===(b<0)) {lo=mid;a=b;} else hi=mid;
    }
    return (lo+hi)/2;
  }
  // First-kind Bessel order zero for the inter-slot radiation coupling integral.
  function j0(x) {
    let v=1, term=1;
    for(let k=1;k<24;k++) {
      term *= -.25*x*x/(k*k);
      v += term;
      if(abs(term)<2e-16) break;
    }
    return v;
  }
  // Integrate even slot functions on 0..1, u=cos(theta).
  function slots(W,L,f0) {
    const a=PI*W*f0/c, b=2*PI*L*f0/c;
    let g1=0,g12=0;
    const n=min(1024,max(64,2*Math.ceil(a*4)));
    for (let i=0;i<=n;i++) {
      const u=i/n, s=1-u*u;
      const w=(i===0||i===n?1:i%2?4:2)*s*(a*sinc(a*u))**2;
      g1+=w; g12+=w*j0(b*sqrt(s));
    }
    const factor=2/(3*n*120*PI*PI);
    return {g1:g1*factor,g12:g12*factor};
  }
  function cavity(p) {
    const {ee,dl}=guided(p), f0=c/(2*(p.L+2*dl)*sqrt(ee));
    const {g1,g12}=slots(p.W,p.L,f0), gr=2*(g1+g12);
    const wc=2*PI*f0*1e9 * epsilon0*p.er*p.L*p.W*1e-3/(2*p.h);
    const gd=wc*p.tanD, rEdge=1/(gr+gd), q=wc*rEdge;
    return {f0,ee,dl,g1,g12,rEdge,q, radiationFraction:gr*rEdge};
  }
  // Si(x), Ci(x) via convergent series near the first resonance, asymptotic outside.
  function integrals(x) {
    if (x>18) {
      let f=1/x,g=f/x,t=f,u=g;
      for(let k=1;2*k+1<x && k<24;k++) {
        t *= -2*k*(2*k-1)/(x*x); u *= -2*k*(2*k+1)/(x*x);
        f+=t; g+=u;
      }
      return [PI/2-f*cos(x)-g*sin(x),f*sin(x)-g*cos(x)];
    }
    let si=x, ci=.5772156649015329+log(x), t=x;
    for (let k=2;k<=90;k+=2) {
      t *= x/k; ci -= t/k;
      t *= -x/(k+1); si += t/(k+1);
      if(abs(t)<1e-17) break;
    }
    return [si,ci];
  }
  function wire(p,f) {
    const x=2*PI*f*p.L/c, a=p.W/4;
    const [s1,c1]=integrals(x),[s2,c2]=integrals(2*x);
    const ca=integrals(2*x*(a/p.L)**2)[1], g=.5772156649015329+log(x);
    const scale=eta0/(4*PI*max(1e-20,sin(x/2)**2));
    const re=scale*(2*(g-c1)+sin(x)*(s2-2*s1)+cos(x)*(g-Math.LN2+c2-2*c1));
    const im=scale*(2*s1+cos(x)*(2*s1-s2)-sin(x)*(2*c1-c2-ca));
    return {re:max(re,0),im};
  }
  function synth(options={}) {
    const p={...base,...options};
    requireValid(p,true);
    const wl=c/p.freq;
    const step=wl>=80?.05:wl>=10?.01:.001;
    const snap=x=>Number((Math.round(x/step)*step).toFixed(6));
    const size=x=>max(step,snap(x));
    if(p.kind==="dipole") {
      p.W=size(.01*wl); p.gap=size(.005*wl);
      p.L=size(bisect(L=>wire({L,W:p.W},p.freq).im,.35*wl,.5*wl));
      p.inset=0; p.margin=0; p.feed=p.W; p.dx=p.dy=wl/2;
      if (options.az==null) p.az=90;
    } else {
      p.W=size(wl/2*sqrt(2/(p.er+1)));
      const {ee,dl}=guided(p);
      p.L=snap(wl/(2*sqrt(ee))-2*dl);
      if (p.L<=0) throw new RangeError("Substrate too thick for this frequency. Reduce h.");
      const w=bisect(width=>lineZ(p.er,p.h,width)-p.z0,1e-9*p.h,200*p.h);
      p.feed=size(w);
      p.gap=size(min(.2*p.h,.012*p.W));
      p.margin=Number((step*Math.ceil(max(3*p.h,.05*wl)/step-1e-10)).toFixed(6));
      const {rEdge}=cavity(p);
      p.inset=min(p.L*.49,snap(p.L/PI*Math.acos(sqrt(min(1,p.z0/rEdge)))));
      p.dx=size(max(.5*wl,p.W+2*p.gap)); p.dy=size(max(.5*wl,p.L+p.margin+2*p.gap));
    }
    requireValid(p);
    return p;
  }
  function reflect(f,re,im,z0) {
    const denom=(re+z0)**2+im*im;
    const gr=(re*re+im*im-z0*z0)/denom, gi=2*z0*im/denom;
    const mag=min(1,hypot(gr,gi));
    return {f,re,im,gr,gi,mag,s11:dB(mag),vswr:(1+mag)/max(1e-15,1-mag)};
  }
  function prepare(input) {
    const p={...input};
    requireValid(p);
    const isWire=p.kind==="dipole";
    const m=isWire?{}:cavity(p);
    const r=isWire?0:m.rEdge*cos(PI*p.inset/p.L)**2;
    const z=isWire?0:lineZ(p.er,p.h,p.feed);
    const phase=isWire?0:2*PI/c*sqrt(effective(p.er,p.feed/p.h))*(p.margin+p.inset);
    const evalAt = f => {
      if (!Number.isFinite(f) || f<=0) throw new RangeError("Frequency must be positive.");
      if (isWire) {
        const {re,im}=wire(p,f);
        return reflect(f,re,im,p.z0);
      }
      const b=m.q*(f/m.f0-m.f0/f), re=r/(1+b*b), im=-re*b;
      // Lossless line ABCD transform of the cavity load to the board launch.
      const a=cos(phase*f), t=sin(phase*f), nr=re*a, ni=im*a+z*t;
      const dr=a-im*t/z, di=re*t/z, den=dr*dr+di*di;
      return reflect(f,max(0,(nr*dr+ni*di)/den),(ni*dr-nr*di)/den,p.z0);
    };
    return Object.assign(evalAt,{...m,feedZ:z,loadR:r});
  }
  function response(p,f=p.freq) {return prepare(p)(f);}
  function factor(n,psi) {
    const a=psi/2;
    return abs(sin(a))<1e-12 ? 1 : abs(sin(n*a)/(n*sin(a)));
  }
  function pattern(p,theta,phi=p.az??0) {
    const u=sin(theta*rad)*cos(phi*rad), v=sin(theta*rad)*sin(phi*rad), k=2*PI*p.freq/c;
    if (p.kind==="dipole") {
      const a=k*p.L/2, den=sqrt(max(0,1-v*v));
      if (den<1e-9) return 0;
      // Normalize current-model field to broadside within the first-mode region.
      return min(1,abs((cos(a*v)-cos(a))/(den*max(1e-12,1-cos(a)))));
    }
    if (cos(theta*rad)<0) return 0;
    const elem=sqrt(max(0,1-u*u))*abs(sinc(k*p.W*u/2)*cos(k*p.L*v/2));
    if (p.kind!=="array") return elem;
    const ux=sin(p.scan*rad)*cos(p.az*rad), uy=sin(p.scan*rad)*sin(p.az*rad);
    return elem*factor(p.nx,k*p.dx*(u-ux))*factor(p.ny,k*p.dy*(v-uy));
  }
  // Directivity uses the whole angular power distribution, not just the displayed cut.
  // The grounded patch model has zero power below the board. A dipole is axially symmetric.
  function directivity(p) {
    requireValid(p);
    const dip=p.kind==="dipole", array=p.kind==="array";
    const phi=dip?90:(p.az??0), cut=t=>pattern(p,t,phi)**2;
    const aperture=max(p.W+(array?(p.nx-1)*p.dx:0),p.L+(array?(p.ny-1)*p.dy:0))*p.freq/c;
    let bestAngle=0, cutMax=cut(0);
    for(let i=-720;i<=720;i++) {
      const val=cut(i/8);
      if (val>cutMax) {cutMax=val; bestAngle=i/8;}
    }
    // Refine the dominant peak before locating its nearest half-power crossings.
    if (array) {
      let lo=max(-90,bestAngle-.125),hi=min(90,bestAngle+.125);
      for(let k=0;k<24;k++) {
        const l=(2*lo+hi)/3, r=(lo+2*hi)/3;
        if(cut(l)>cut(r)) hi=r; else lo=l;
      }
      if(cut((lo+hi)/2)>cutMax) {bestAngle=(lo+hi)/2;cutMax=cut(bestAngle);}
    }
    const bound=dir=>{
      for(let i=1;i<=1440;i++) {
        const edge=dir*90, t=dir*min(90,dir*bestAngle+i/8);
        if(cut(t)<=cutMax/2) return bisect(x=>cut(x)-cutMax/2,t-dir/8,t);
        if(t===edge) return null;
      }
      return null;
    };
    const low=bound(-1), high=bound(1);
    let mean=0, peak=cutMax;
    if (dip) {
      // Uniform sampling in the cosine of the angle to the dipole axis.
      for (let i=0;i<256;i++) mean+=cut(Math.asin((i+.5)/256)/rad)/256;
    } else {
      const nt=min(160,max(36,Math.ceil(8*aperture))), np=nt*4;
      const da=PI/2/nt;
      let bestT=0,bestP=0;
      for(let i=0;i<nt;i++) {
        const t=(i+.5)*da;
        let power=0;
        for(let j=0;j<np;j++) {
          const a=pattern(p,t/rad,j*360/np)**2;
          power+=a;
          if (a>peak) {peak=a;bestT=t/rad;bestP=j*360/np;}
        }
        mean+=power*sin(t)*da/(2*np);
      }
      // The strongest lobe can lie outside the command azimuth cut.
      if (peak>cutMax) {
        for(let step=90/nt;step>1e-5;step/=2) {
          const t=bestT, ph=bestP;
          for(let i=-1;i<=1;i++) for(let j=-1;j<=1;j++) {
            const angle=min(90,max(0,t+i*step)), az=ph+j*step;
            const a=pattern(p,angle,az)**2;
            if (a>peak) {peak=a;bestT=angle;bestP=az;}
          }
        }
      }
    }
    return {dbi:10*Math.log10(max(peak,1e-30)/max(mean,1e-30)),
      beamwidth:low===null||high===null?null:high-low,peakAngle:bestAngle,
      resolved:aperture<=20 && (!dip||aperture<.75) && peak>0 && mean>0};
  }
  function warnings(p,m,f0) {
    const list=[];
    if(abs(p.freq/f0-1)>.15) list.push("Target outside the first-mode model’s recommended ±15% range.");
    if(p.kind==="dipole") {
      if(p.gap>.02*p.L || p.W>.05*p.L) list.push("Large gap or width. Thin-wire approximation may be unreliable.");
      list.push("Free-space dipole with ideal balanced feed. Gap parasitics and supports omitted.");
    } else {
      if (p.h*f0/c>.03 || p.W/p.h<3) list.push("Thick substrate. Use a full-wave solver before relying on this match.");
      if (abs(m.feedZ/p.z0-1)>.05) list.push("Feed impedance differs from the reference by more than 5%.");
      if (p.inset>.45*p.L || p.feed+2*p.gap>.4*p.W) list.push("The notch is large for the simple inset approximation.");
      if (p.margin+1e-10<3*p.h) list.push("Narrow ground margin. Edge effects may shift resonance.");
      if (m.rEdge<p.z0) list.push("The estimated edge resistance is below the requested reference. An inset alone cannot match it.");
      if (p.er>=10 || p.tanD>.04) list.push("High permittivity or loss may compromise the thin-substrate estimate.");
      if (p.kind==="array") {
        list.push("Match is for one isolated element. Independent feeds, no mutual coupling.");
        const u=sin(p.scan*rad)*cos(p.az*rad),v=sin(p.scan*rad)*sin(p.az*rad);
        let grating=false;
        for(let i=-1;i<=1;i++) for(let j=-1;j<=1;j++) {
          if ((!i&&!j) || (i&&p.nx===1) || (j&&p.ny===1)) continue;
          if (hypot(p.nx===1?0:u+i*c/(p.freq*p.dx),p.ny===1?0:v+j*c/(p.freq*p.dy))<=1+1e-12) grating=true;
        }
        if (grating) list.push("Visible grating lobe in the ideal array factor. Reduce spacing or scan.");
      }
      list.push("Single-mode cavity model. Finite ground, notch capacitance and conductor losses omitted.");
    }
    return list;
  }
  function analyze(p) {
    const at=prepare(p), wireMode=p.kind==="dipole";
    const f0=wireMode?bisect(f=>at(f).im,.33*c/p.L,.5*c/p.L):at.f0;
    const center=at(f0), target=at(p.freq), notes=warnings(p,at,f0);
    const lo=f0*.85, hi=f0*1.15;
    // Resolve narrow resonances with a second, local sweep within the full frequency span.
    const points=new Set([f0,p.freq]);
    const left=min(lo,p.freq*.99), right=max(hi,p.freq*1.01);
    for(let i=0;i<=240;i++) points.add(left+(right-left)*i/240);
    const scale=wireMode?.1:min(.12,2/at.q);
    for(let i=-80;i<=80;i++) points.add(f0*(1+scale*i/80));
    const curve=Array.from(points).sort((a,b)=>a-b).filter((f,i,all)=>!i||f-all[i-1]>1e-12*f0).map(at);
    const best=curve.filter(v=>v.f>=lo && v.f<=hi).reduce((a,b)=>a.s11<b.s11?a:b,center);
    let low=null, high=null, bw=0;
    if (best.s11<=-10) {
      const cross = dir => {
        const end=dir<0?lo:hi;
        for (let j=1;j<=300;j++) {
          const f=best.f+(end-best.f)*j/300;
          if (at(f).s11>-10) return bisect(x=>at(x).s11+10,best.f,f);
        }
        return end;
      };
      low=cross(-1); high=cross(1); bw=high-low;
      if(low===lo || high===hi) notes.push("Bandwidth is clipped to the ±15% resonance window.");
    }
    const sampled=Array.from({length:361},(_,i)=>pattern(p,i-180,p.kind==="dipole"?90:p.az));
    const peak=max(...sampled);
    const cut=sampled.map((a,i)=>({angle:i-180,db:max(-80,dB(a/max(peak,1e-15)))}));
    return {f0,s11:center.s11,targetS11:target.s11,zin:center.re,xin:center.im,bw,low,high,
      vswr:target.vswr,target,center,best,warnings:notes,curve,pattern:cut,peakAngle:wireMode?0:sampled.indexOf(peak)-180,
      ...(wireMode?{}:{ee:at.ee,dl:at.dl,g1:at.g1,g12:at.g12,q:at.q,rEdge:at.rEdge,
        loadR:at.loadR,feedZ:at.feedZ,radiationFraction:at.radiationFraction})};
  }
  function geometry(p) {
    requireValid(p);
    const {W,L,h,inset,margin,feed,gap}=p, nx=p.kind==="array"?p.nx:1, ny=p.kind==="array"?p.ny:1;
    const rect=(x0,y0,x1,y1)=>[[x0,y0],[x1,y0],[x1,y1],[x0,y1]];
    const shapes=[], ports=[], excitations=[];
    const add=(layer,id,z,points)=>shapes.push({layer,id,z,points});
    if (p.kind==="dipole") {
      add("copper","arm-1",0,rect(-W/2,-L/2,W/2,-gap/2));
      add("copper","arm-2",0,rect(-W/2,gap/2,W/2,L/2));
      ports.push([0,0,0]);
      return {width:W,height:L,thickness:0,shapes,ports,port:ports[0],excitations:[{id:1,phase:0,amp:1}]};
    }
    const dx=nx>1?p.dx:0, dy=ny>1?p.dy:0;
    const width=W+2*margin+(nx-1)*dx, height=L+2*margin+(ny-1)*dy;
    add("ground","ground",0,rect(-width/2,-height/2,width/2,height/2));
    add("substrate","substrate",0,rect(-width/2,-height/2,width/2,height/2));
    const t=feed/2+gap, scan=p.kind==="array"?p.scan:0;
    for(let j=0;j<ny;j++) for(let i=0;i<nx;i++) {
      const id=j*nx+i+1,x=(i-(nx-1)/2)*dx,y=(j-(ny-1)/2)*dy,b=y-L/2;
      const pts=rect(x-W/2,b,x+W/2,y+L/2);
      if(inset>0) pts.splice(1,0,[x-t,b],[x-t,b+inset],[x+t,b+inset],[x+t,b]);
      add("copper","patch-"+id,h,pts);
      add("feed","feed-"+id,h,rect(x-feed/2,b-margin,x+feed/2,b+inset));
      ports.push([x,b-margin,h]);
      const phase=-360*p.freq/c*sin(scan*rad)*(i*dx*cos((p.az??0)*rad)+j*dy*sin((p.az??0)*rad));
      excitations.push({id,phase:((phase%360)+540)%360-180,amp:1});
    }
    return {width,height,thickness:h,shapes,ports,port:ports[0],excitations};
  }
  const fmt=x=>Number(x.toFixed(9)).toString();
  function svg(p) {
    const g=geometry(p), w=fmt(g.width), h=fmt(g.height);
    const colors={copper:"#c8873d",feed:"#c8873d",ground:"#927040",substrate:"#214b49"};
    const els=g.shapes.map(s=>'<polygon id="'+s.id+'" data-layer="'+s.layer+'" data-z-mm="'+fmt(s.z)+'" fill="'+colors[s.layer]+'" points="'+s.points.map(([x,y])=>fmt(x)+','+fmt(-y)).join(" ")+'"/>');
    return '<svg xmlns="http://www.w3.org/2000/svg" width="'+w+'mm" height="'+h+'mm" viewBox="'+fmt(-g.width/2)+' '+fmt(-g.height/2)+' '+w+' '+h+'">\n<title>Analytical '+p.kind+' layout in millimetres</title>\n'+els.join("\n")+'\n</svg>\n';
  }
  function dxf(p) {
    const g=geometry(p);
    const tags=[0,"SECTION",2,"HEADER",9,"$ACADVER",1,"AC1015",9,"$INSUNITS",70,4,0,"ENDSEC",0,"SECTION",2,"TABLES",
      0,"TABLE",2,"LAYER",5,"2",330,"0",100,"AcDbSymbolTable",70,5];
    let handle=64;
    const next=()=> (handle++).toString(16).toUpperCase();
    for(const [layer,color] of [["0",7],["GROUND",5],["SUBSTRATE",3],["COPPER",30],["FEED",30]]) {
      tags.push(0,"LAYER",5,next(),330,"2",100,"AcDbSymbolTableRecord",100,"AcDbLayerTableRecord",2,layer,70,0,62,color,6,"CONTINUOUS");
    }
    tags.push(0,"ENDTAB",0,"ENDSEC",0,"SECTION",2,"ENTITIES");
    for(const s of g.shapes) {
      tags.push(0,"LWPOLYLINE",5,next(),100,"AcDbEntity",8,s.layer.toUpperCase(),100,"AcDbPolyline",90,s.points.length,70,1,38,fmt(s.z));
      for(const [x,y] of s.points) tags.push(10,fmt(x),20,fmt(y));
    }
    tags.push(0,"ENDSEC",0,"EOF");
    return tags.join("\r\n")+"\r\n";
  }
  function touchstone(p) {
    const a=analyze(p);
    const data=a.curve.map(r=>[r.f,r.gr,r.gi].map(x=>x.toPrecision(14)).join(" "));
    return ["! Analytical estimate only. No measurements or full-wave data.",
      "! "+(p.kind==="dipole"?"Balanced thin-wire dipole":p.kind==="array"?"One isolated patch element, no coupling":"Inset patch, board launch"),
      "! Use near the first mode. f0 = "+a.f0.toPrecision(10)+" GHz", "# GHz S RI R "+p.z0,...data,""].join("\n");
  }
  root.RF=Object.freeze({synth,validate,geometry,analyze,response,prepare,pattern,directivity,lineZ,dxf,svg,touchstone});
  if(typeof module!=="undefined" && module.exports) module.exports=root.RF;
})(globalThis);
