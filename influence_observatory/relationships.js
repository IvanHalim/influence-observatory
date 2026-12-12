/* Exact browser counterpart of content.relationship_pairs. No network or DOM. */
(function(root) {
  'use strict';
  const cmp = (a,b) => {
    if(typeof a === 'number') return a-b;
    const x=Array.from(String(a),c=>c.codePointAt(0)),y=Array.from(String(b),c=>c.codePointAt(0));
    for(let i=0;i<Math.min(x.length,y.length);i++)if(x[i]!==y[i])return x[i]-y[i];
    return x.length-y.length;
  };
  const tupleCmp=(a,b)=>{for(let i=0;i<a.length;i++){const c=cmp(a[i],b[i]);if(c)return c;}return 0;};
  const rank=e=>[-e.similarity,e.delta_seconds,Math.max(e.time_a,e.time_b),e.post_a,e.post_b];
  function distinctMatches(evidence) {
    const best=new Map(),adjacent=new Map();
    for(const e of evidence){
      const key=JSON.stringify([e.event_a,e.event_b]),old=best.get(key);
      if(!old||tupleCmp(rank(e),rank(old))<0)best.set(key,e);
    }
    for(const e of best.values()){
      if(!adjacent.has(e.event_a))adjacent.set(e.event_a,[]);
      adjacent.get(e.event_a).push(e.event_b);
    }
    for(const [left,rights] of adjacent)rights.sort((a,b)=>tupleCmp(rank(best.get(JSON.stringify([left,a]))),rank(best.get(JSON.stringify([left,b]))))||cmp(a,b));
    const leftMatch=new Map(),rightMatch=new Map();
    for(const first of [...adjacent.keys()].sort(cmp)){
      const queue=[first],seen=new Set([first]),parents=new Map();let head=0,free=null;
      while(head<queue.length&&free===null){
        const left=queue[head++];
        for(const right of adjacent.get(left)){
          if(parents.has(right))continue;
          parents.set(right,left);
          if(!rightMatch.has(right)){free=right;break;}
          const other=rightMatch.get(right);
          if(!seen.has(other)){seen.add(other);queue.push(other);}
        }
      }
      while(free!==null){
        const left=parents.get(free),previous=leftMatch.has(left)?leftMatch.get(left):null;
        leftMatch.set(left,free);rightMatch.set(free,left);free=previous;
      }
    }
    return [...leftMatch].map(([l,r])=>best.get(JSON.stringify([l,r])))
      .sort((a,b)=>tupleCmp([Math.max(a.time_a,a.time_b),a.post_a,a.post_b],[Math.max(b.time_a,b.time_b),b.post_a,b.post_b]));
  }
  function relationships(evidence,minimum=3,similarity=70,seconds=86400,start=null,end=null,maxSimilarity=100,includeMaximum=true){
    if(!Number.isInteger(minimum)||minimum<1||!Number.isFinite(similarity)||similarity<0||similarity>100||!Number.isFinite(seconds)||seconds<0||
      !Number.isFinite(maxSimilarity)||maxSimilarity<similarity||maxSimilarity>100||typeof includeMaximum!=='boolean'||
      (start!==null&&!Number.isFinite(start))||(end!==null&&!Number.isFinite(end))||(start!==null&&end!==null&&start>end))throw new Error('Invalid analysis parameters');
    const groups=new Map();
    for(const e of evidence){
      if(e.similarity<similarity||e.similarity>maxSimilarity||(!includeMaximum&&e.similarity===maxSimilarity))continue;
      if(e.delta_seconds>seconds||(start!==null&&Math.min(e.time_a,e.time_b)<start)||(end!==null&&Math.max(e.time_a,e.time_b)>end))continue;
      const key=JSON.stringify([e.a,e.b]);if(!groups.has(key))groups.set(key,[]);groups.get(key).push(e);
    }
    const result=[];
    for(const rows of groups.values()){
      const events=distinctMatches(rows);
      if(events.length>=minimum)result.push({a:rows[0].a,b:rows[0].b,matching_events:events.length,evidence:events,candidate_witnesses:rows.length});
    }
    return result.sort((a,b)=>b.matching_events-a.matching_events||cmp(a.a,b.a)||cmp(a.b,b.b));
  }
  const api={relationships,distinctMatches};
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else root.Observatory=api;
})(globalThis);
