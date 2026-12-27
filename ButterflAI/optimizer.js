/* Local, sequential Bayesian optimization of the inexpensive RF.js model.
 * See ML.md for the objective, operating limits and validation procedure.
 * No network, model downloads, training data or dependencies other than RF.js.
 */
(() => {
  'use strict';

  const presets = Object.freeze({
    // [resonance error, reflected power at target, mean power at ±1%, footprint]
    balanced: [0.20, 0.36, 0.39, 0.05],
    match:    [0.20, 0.80, 0.00, 0.00],
    compact:  [0.24, 0.32, 0.12, 0.32]
  });

  const clip = (x, lo=0, hi=1) => Math.max(lo, Math.min(hi, x));
  const sum = a => a.reduce((x,y) => x+y,0);
  const sq = x => x*x;
  const lerp = (a,b,x) => a+(b-a)*x;
  function rng(seed) {
    // A deterministic 32-bit generator (Mulberry32) for reproducible experiments.
    let x = seed >>> 0;
    return () => {
      x = (x+0x6D2B79F5) >>> 0;
      let t = Math.imul(x ^ (x >>> 15), x | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function distance2(x,y) {
    let r2=0;
    for(let j=0;j<x.length;j++) r2 += sq(x[j]-y[j]);
    return r2;
  }
  function matern52(x,y,scale) {
    const t = Math.sqrt(5*distance2(x,y))/scale;
    return (1+t+t*t/3)*Math.exp(-t);
  }

  // Scalar-output GP with a constant mean, standardized observations, and
  // Cholesky solves. A small numerical nugget protects against nearly equal x.
  class GaussianProcess {
    constructor(X,Y,scale=0.4) {
      const n = X.length;
      if(!n || n!==Y.length || !X[0].length || !(scale>0) ||
        !X.every(x=>x.length===X[0].length && x.every(Number.isFinite)) ||
        !Y.every(Number.isFinite)) throw new RangeError('Invalid GP training data.');
      this.X=X;
      this.scale=scale;
      this.mean=sum(Y)/n;
      this.sd=Math.max(1e-8,Math.sqrt(sum(Y.map(y=>sq(y-this.mean)))/n));
      const L = this.L=Array.from({length:n}, (_,i)=>new Float64Array(i+1));
      const a = this.alpha=new Float64Array(n);
      let logDetHalf=0, norm2=0;
      for(let i=0;i<n;i++) {
        for(let j=0;j<=i;j++) {
          let v = matern52(X[i],X[j],scale)+(i===j ? 1e-8 : 0);
          for(let k=0;k<j;k++) v-=L[i][k]*L[j][k];
          if(i===j && !(v>0)) throw new RangeError('GP covariance lost positive definiteness.');
          L[i][j] = i===j ? Math.sqrt(v) : v/L[j][j];
        }
        let v=(Y[i]-this.mean)/this.sd;
        for(let j=0;j<i;j++) v-=L[i][j]*a[j];
        a[i]=v/L[i][i];
        norm2+=a[i]*a[i];
        logDetHalf+=Math.log(L[i][i]);
      }
      // Log marginal likelihood up to the common constant -n log(2π)/2.
      this.evidence=-.5*norm2-logDetHalf;
      for(let i=n-1;i>=0;i--) {
        for(let j=i+1;j<n;j++) a[i]-=L[j][i]*a[j];
        a[i]/=L[i][i];
      }
      this.tmp=new Float64Array(n);
    }
    predict(x) {
      const {X,L,alpha,tmp,scale}=this;
      if(x.length!==X[0].length || !x.every(Number.isFinite))
        throw new RangeError('Invalid GP input.');
      let mean=0,variance=1;
      for(let i=0;i<X.length;i++) {
        let v=matern52(x,X[i],scale);
        mean+=v*alpha[i];
        for(let j=0;j<i;j++) v-=L[i][j]*tmp[j];
        tmp[i]=v/L[i][i];
        variance-=tmp[i]*tmp[i];
      }
      return {mean:this.mean+this.sd*mean, sigma:this.sd*Math.sqrt(Math.max(0,variance))};
    }
  }

  // Normal CDF approximation (Abramowitz & Stegun, 26.2.17).
  function improvement(incumbent,mu,sigma) {
    const d=incumbent-mu;
    if(sigma<1e-14) return Math.max(0,d);
    const z=d/sigma, pdf=Math.exp(-.5*z*z)/Math.sqrt(2*Math.PI);
    const t=1/(1+.2316419*Math.abs(z));
    const tail=pdf*t*(.319381530+t*(-.356563782+t*(1.781477937+t*(-1.821255978+t*1.330274429))));
    return Math.max(0,d*(z<0?tail:1-tail)+sigma*pdf);
  }

  function area(p) {
    if(p.kind==='dipole') return p.W*p.L;
    const array=p.kind==='array';
    return (p.W+2*p.margin+(array?(p.nx-1)*p.dx:0))*
           (p.L+2*p.margin+(array?(p.ny-1)*p.dy:0));
  }
  function evaluate(RF,p,weights,referenceArea) {
    const m=RF.analyze(p);
    const resonanceGHz=m.f0;
    const s11dB=m.targetS11;
    const response=RF.prepare(p);
    const edgeS11dB=[.99,1.01].map(k=>response(k*p.freq).s11);
    const areaMM2=area(p);
    if(![resonanceGHz,s11dB,...edgeS11dB,areaMM2].every(Number.isFinite) ||
       resonanceGHz<=0 || areaMM2<=0)
      throw new RangeError('RF model returned a non-finite or nonphysical result.');
    const errorPct=100*Math.abs(resonanceGHz/p.freq-1);
    const power=db=>10**(db/10);
    const terms=[sq(errorPct)/(sq(errorPct)+2.25),power(s11dB),
                 sum(edgeS11dB.map(power))/2,areaMM2/referenceArea];
    const score=sum(terms.map((t,i)=>t*weights[i]));
    if(!Number.isFinite(score)) throw new RangeError('Non-finite optimization objective.');
    return {params:{...p},score,resonanceGHz,s11dB,edgeS11dB,errorPct,areaMM2,
            warnings:[...m.warnings]};
  }

  // Construct a local box around synthesis for the requested target. Preserve
  // user-specified stack, feed, clearance, gap, margins and array configuration.
  // If an edited design is outside this box it is still scored as the incumbent.
  function searchSpace(RF,p) {
    const dip=p.kind==='dipole', array=p.kind==='array';
    let nominal;
    try { nominal=RF.synth({...p}); } catch { nominal=p; }
    const eps=1e-7;
    const minW=dip ? 0 : (p.feed+2*p.gap)*(1+eps);
    const maxW=array ? p.dx*(1-eps) : Infinity;
    const minL=dip ? 5*p.gap*(1+eps) : 0;
    const maxL=array ? (p.dy-p.margin)*(1-eps) : Infinity;
    let W=clip(nominal.W,minW,maxW), L=clip(nominal.L,minL,maxL);
    if(dip) W=Math.min(W,L*.19);
    const u=dip?0:clip(nominal.inset/nominal.L,0,.495);
    const ref={...p,W,L,...(dip?{}:{inset:u*L})};
    const limits=[
      [Math.max(minW,W*(dip ? .55 : .70)),Math.min(maxW,W*(dip ? 2 : 1.30))],
      [Math.max(minL,L*(dip ? .965 : .98)),Math.min(maxL,L*(dip ? 1.035 : 1.02))]
    ];
    if(!dip) limits.push([Math.max(0,u-.09),Math.min(.495,u+.09)]);
    const encode=q=>[q.W,q.L,...(dip?[]:[q.inset/q.L])].map((v,i)=>
      (v-limits[i][0])/(limits[i][1]-limits[i][0]));
    const decode=x=>{
      const [W,L,r]=x.map((v,i)=>lerp(limits[i][0],limits[i][1],v));
      return {...p,W,L,...(dip?{}:{inset:L*r})};
    };
    const referenceArea=area(ref);
    if(!(referenceArea>0) || limits.some(([a,b])=>!(b>a)))
      throw new RangeError('No search region around these geometry constraints.');
    return {encode,decode,center:encode(ref),referenceArea,limits};
  }

  class Optimizer {
    constructor(params,{objective='balanced',budget=24,seed=42,method='gp',weights}={}) {
      const RF=this.RF=globalThis.RF;
      if(!RF) throw new Error('Load rf.js before constructing the optimizer.');
      if(!Number.isInteger(budget)||budget<4||budget>100)
        throw new RangeError('Evaluation budget must be an integer from 4 to 100.');
      if(!Number.isInteger(seed)) throw new RangeError('Seed must be an integer.');
      if(!['gp','random'].includes(method)) throw new RangeError('Unknown search method.');
      if(!Object.prototype.hasOwnProperty.call(presets,objective)) throw new RangeError('Unknown objective.');
      const w=weights??presets[objective];
      if(!Array.isArray(w)||w.length!==4||!w.every(t=>Number.isFinite(t)&&t>=0) ||
         !(sum(w)>0) || !Number.isFinite(sum(w))) throw new RangeError('Expected four nonnegative weights with a positive sum.');
      const errors=RF.validate(params);
      if(errors.length) throw new RangeError(errors.join(' '));
      this.params={...params};
      this.space=searchSpace(RF,this.params);
      this.weights=w.map(t=>t/sum(w));
      this.objective=objective;
      this.seed=seed;
      this.rng=rng(seed);
      this.budget=budget;
      this.method=method;
      this.baseline=this.best=null;
      this.history=[];
      this.inputs=[];
      this.done=false;
    }

    _valid(x) {
      if(this.inputs.some(y=>distance2(x,y)<1e-10)) return false;
      return !this.RF.validate(this.space.decode(x)).length;
    }

    _uniform() {
      for(let i=0;i<512;i++) {
        const x=this.space.center.map(()=>this.rng());
        if(this._valid(x)) return x;
      }
      throw new RangeError('No further valid candidate geometry found.');
    }

    _bayes() {
      const X=this.inputs, Y=this.history.map(h=>h.score);
      // Type-II ML on a small grid, in unit-box coordinates.
      const gp=[.15,.3,.55,.95,1.6].map(s=>new GaussianProcess(X,Y,s))
        .reduce((a,b)=>a.evidence>b.evidence?a:b);
      const current=this.space.encode(this.best.params).map(v=>clip(v));
      let bestEI=-1, choice;
      const offer=x=>{
        if(!this._valid(x)) return;
        const {mean,sigma}=gp.predict(x);
        const ei=improvement(this.best.score,mean,sigma);
        if(ei>bestEI) {
          bestEI=ei;
          choice={x,predictedScore:mean,sigma,expectedImprovement:ei,lengthScale:gp.scale};
        }
      };
      for(let i=0;i<480;i++) {
        // Include global coverage, local perturbations, and coordinate moves.
        const radius=10**(-2*this.rng());
        if(i<160) offer(current.map(()=>this.rng()));
        else if(i<320) offer(current.map(v=>clip(v+(2*this.rng()-1)*radius)));
        else {
          const pos=i%current.length;
          offer(current.map((v,j)=>j===pos?clip(v+(2*this.rng()-1)*radius):v));
        }
      }
      return choice||{x:this._uniform()};
    }

    // One call performs one RF objective evaluation. The UI owns the clock.
    step() {
      if(this.done) return this.last;
      const i=this.history.length;
      const {center,encode,decode,referenceArea}=this.space;
      let phase,x,metadata={};
      if(!i) { phase='baseline'; x=encode(this.params); }
      else if(i===1 && this._valid(center)) { phase='seed'; x=center; }
      else if(i<Math.min(5,Math.ceil(this.budget/2))) { phase='seed'; x=this._uniform(); }
      else if(this.method==='random') {phase='explore'; x=this._uniform();}
      else { phase='bayes'; ({x,...metadata}=this._bayes()); }
      const p=i===0?this.params:decode(x);
      const result=evaluate(this.RF,p,this.weights,referenceArea);
      const candidate={...result,...metadata,iteration:i+1,phase};
      this.inputs.push(x);
      this.history.push(candidate);
      if(!this.baseline) this.baseline=candidate;
      if(!this.best||candidate.score<this.best.score) this.best=candidate;
      this.done=this.history.length===this.budget;
      this.last={iteration:i+1,budget:this.budget,done:this.done,candidate,
        best:this.best,baseline:this.baseline,method:this.method,phase};
      return this.last;
    }
  }
  Optimizer.GaussianProcess=GaussianProcess;
  Optimizer.expectedImprovement=improvement;
  globalThis.Optimizer=Optimizer;
  if(typeof module!=='undefined' && module.exports) module.exports=Optimizer;
})();
