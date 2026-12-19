/* Experimental local comparison of published passages. No account-level classification. */
const AccountContradictions = (() => {
  const H=typeof AccountHistory==='undefined'?require('./account_history.js'):AccountHistory;
  const version='contextual-pair/1';
  const revision='0.6.0/2';
  const finePrecision=new Set(['second','millisecond','microsecond']);
  const directional=new Set(['support','opposition']);
  const normalize=s=>s.normalize('NFKC').toLowerCase().replace(/\s+/g,' ').trim();
  const reference=/\b(?:spring|summer|fall|autumn|winter|yesterday|today|tomorrow|last (?:week|year|month)|next (?:week|year|month)|\d{4}-\d{2}-\d{2}|(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+\d{1,2}(?:st|nd|rd|th)?(?:,? \d{4})?)\b/g;
  const fixed=/\b(?:\d{4}-\d{2}-\d{2}|(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+\d{1,2}(?:st|nd|rd|th)?|(?:resolution|ordinance|bill)\s+\d+)\b/;
  function inspect(r,s,ambiguous) {
    const passage=normalize(s.evidence.text);
    const affirmed=passage.match(/^(?:i|we)\s+(?:support|oppose|back|favor|favour|reject|endorse)\s+(?:the\s+)?(.+?)[.!]?$/);
    const context=r.analysis?.context || {};
    return {post_id:r.post_id,source_hash:r.source_hash,timestamp:r.timestamp,timestamp_precision:r.timestamp_precision || 'unknown',text:r.text,
      post_type:r.analysis?.post_type || r.metadata.post_type,annotation_id:s.id,target:s.target,target_id:s.target_id,
      speaker:s.speaker,speaker_role:s.speaker_role,label:s.label,evidence:s.evidence,context,
      original_annotation:r.analysis?.stances.find(a=>a.id===s.id) || null,
      referent:affirmed?affirmed[1].replace(/[.!]+$/,''):null,
      time_references:[...passage.matchAll(reference)].map(m=>m[0]),
      conditional:s.label==='mixed_conditional'||/\b(?:if|unless|provided|would|might|could|hypothetically)\b/.test(passage),
      correction:/^(?:correction\b|i (?:retract|withdraw|correct|no longer)|i(?:'ve| have) changed my (?:view|mind)|i now (?:oppose|support))/.test(passage),
      uncertain:ambiguous||s.label==='unclear'||s.label==='no_explicit_author_stance'||/[?🙄]|\b(?:yeah right|oh great)\b/.test(passage),
      extra_context:normalize(r.text)!==passage || Object.keys(context).length>0};
  }
  function assess(left,right,openModel) {
    const verdict=(relation,reason)=>({relation,reason});
    if([left,right].some(x=>x.speaker_role!=='author' || x.post_type==='repost' || x.evidence.field!=='text' || x.label==='no_explicit_author_stance'))
      return verdict('insufficient_context','At least one passage is reported or shared, or lacks an explicit author position.');
    if(left.correction || right.correction)
      return verdict('changed_or_corrected','The author explicitly marked a correction, retraction or change in the target passage. Check what it updates.');
    if(left.conditional || right.conditional)
      return verdict('different_scope','A conditional or modal position requires comparison of the stated conditions.');
    if(left.time_references.join('|')!==right.time_references.join('|'))
      return verdict('different_scope','The passages use different explicit time references.');
    if(left.uncertain || right.uncertain || !directional.has(left.label) || !directional.has(right.label))
      return verdict('insufficient_context','Attribution, stance, or a contextual qualifier is unresolved.');
    if(!left.referent || !right.referent || left.referent!==right.referent)
      return verdict('insufficient_context','A shared target is present, but the full proposition arguments are not equivalent under this grammar.');
    if(openModel && (left.extra_context || right.extra_context))
      return verdict('insufficient_context','Check the passages and source context before matching a model-discovered target across posts.');
    if(left.label===right.label)
      return verdict('compatible','The same explicit proposition argument carries the same directional position.');
    if(left.extra_context || right.extra_context)
      return verdict('insufficient_context','Additional source context needs review before comparing the opposing passages.');
    const commonYear=H.instant(left.timestamp).slice(0,4)===H.instant(right.timestamp).slice(0,4);
    const explicitYear=/\b\d{4}\b/.test(left.referent);
    if(fixed.test(left.referent) && (commonYear || explicitYear))
      return verdict('comparable_opposition','Opposite author positions cite the same proposition argument and an aligned dated or numbered reference. Human review is required.');
    if(H.instant(left.timestamp)===H.instant(right.timestamp)) {
      if(finePrecision.has(left.timestamp_precision) && finePrecision.has(right.timestamp_precision))
        return verdict('comparable_opposition','Opposite author positions use the same proposition argument at a matching recorded time with second or finer precision. Human review is required.');
      return verdict('insufficient_context','The matching timestamp has coarse or unknown precision on at least one publication. A shared time interval leaves the order and circumstances unresolved.');
    }
    return verdict('insufficient_context','Opposite positions were published at different times without a common fixed reference. The observed sequence alone cannot establish a textual inconsistency.');
  }
  const order=['comparable_opposition','changed_or_corrected','different_scope','insufficient_context','compatible'];
  function discover(bundle,h,accountKey,options={}) {
    const cfg={enabled:bundle.experimental_enabled!==false && options.enabled!==false,
      lookback:options.lookback??8,max_pairs:options.max_pairs??150,basis:options.basis||'predicted'};
    if(!Number.isInteger(cfg.lookback)||cfg.lookback<1||cfg.lookback>32 || !Number.isInteger(cfg.max_pairs)||cfg.max_pairs<1||cfg.max_pairs>500)
      throw Error('Experimental retrieval allows lookback 1–32 and 1–500 evaluated pairs.');
    const coverage={period_posts:0,posts_with_target:0,without_target:0,analysis_unavailable:0,unattributed_or_shared:0,undated_excluded:0,
      target_occurrences:0,possible_within_target:0,within_lookback:0,evaluated:0,outside_lookback:0,over_budget:0};
    const out={schema_version:version,experimental:true,maturity:'Experimental',backend:'local contextual grammar '+revision,
      status:cfg.enabled?'ready':'disabled',account_key:accountKey,scope:h.scope,config:cfg,pairs:[],coverage,
      limitation:'Retrieval compares distinct publications by this account that mention the same annotated target. Review applies only to the two passages and their cited context.'};
    out.run_id='pair-search/'+H.fingerprint([bundle.source_run_id,version,revision,h.scope,accountKey,cfg]);
    if(!cfg.enabled) {out.coverage=null;return out;}
    const inputs=H.inputs(bundle,h,options), buckets=new Map();
    out.annotation_revision=inputs.revision;
    out.run_id='pair-search/'+H.fingerprint([out.run_id,inputs.revision]);
    coverage.undated_excluded=h.undated.filter(r=>r.account_key===accountKey).length;
    for(const r of h.records) {
      if(r.account_key!==accountKey) continue;
      coverage.period_posts++;
      const byTarget=new Map();
      for(const s of inputs.values.get(r.post_id).stances) {
        const id=normalize(s.target); if(!byTarget.has(id)) byTarget.set(id,[]);
        byTarget.get(id).push(s);
      }
      if(!byTarget.size) {
        if (['analyzed','partial','abstained'].includes(r.analysis?.analysis_status)) coverage.without_target++;
        else coverage.analysis_unavailable++;
        continue;
      }
      coverage.posts_with_target++;
      for(const [id,readings] of byTarget) {
        const authored=readings.filter(s=>s.speaker_role==='author' && s.label!=='no_explicit_author_stance' && s.evidence.field==='text');
        const source=(authored.length?authored:readings.filter(s=>s.speaker_role!=='author')).slice()
          .sort((a,b)=>a.evidence.start-b.evidence.start||H.byText(a.id,b.id))[0] || readings[0];
        const statement=inspect(r,source,authored.length>1);
        if(!authored.length || statement.post_type==='repost') coverage.unattributed_or_shared++;
        if(!buckets.has(id)) buckets.set(id,[]);
        buckets.get(id).push(statement);
        coverage.target_occurrences++;
      }
    }
    const indexed=[...buckets].sort((a,b)=>H.byText(a[0],b[0]));
    for(const [,rows] of indexed) {
      rows.sort((a,b)=>H.byText(H.instant(a.timestamp),H.instant(b.timestamp))||H.byText(a.post_id,b.post_id));
      const n=rows.length, d=Math.min(cfg.lookback,Math.max(0,n-1));
      coverage.possible_within_target+=n*(n-1)/2;
      coverage.within_lookback+=d*n-d*(d+1)/2;
    }
    // Interleave targets at each temporal offset. Stop before constructing an
    // unbounded list of pairs, including when several targets share many posts.
    outer:for(let offset=1;offset<=cfg.lookback;offset++) {
      const eligible=indexed.filter(([,rows])=>rows.length>offset);
      for(let i=offset;eligible.length;i++) {
        for(let t=eligible.length-1;t>=0;t--) if(eligible[t][1].length<=i) eligible.splice(t,1);
        for(const [,rows] of eligible) {
          if(out.pairs.length>=cfg.max_pairs) break outer;
          const left=rows[i-offset],right=rows[i], assessment=assess(left,right,bundle.narrative?.backend?.name==='open-model');
          const evidenceKey=s=>[s.source_hash,s.post_id,s.timestamp,s.timestamp_precision,s.annotation_id,s.target,s.label,s.speaker,s.speaker_role,s.evidence,s.context];
          const id='pair/'+H.fingerprint([version,revision,bundle.source_run_id,accountKey,evidenceKey(left),evidenceKey(right),assessment.relation]);
          out.pairs.push({id,target:left.target,left,right,...assessment});
        }
      }
    }
    coverage.evaluated=out.pairs.length;
    coverage.outside_lookback=coverage.possible_within_target-coverage.within_lookback;
    coverage.over_budget=coverage.within_lookback-coverage.evaluated;
    if(coverage.outside_lookback || coverage.over_budget) out.status='limited';
    out.pairs.sort((a,b)=>order.indexOf(a.relation)-order.indexOf(b.relation)||
      H.byText(H.instant(a.right.timestamp),H.instant(b.right.timestamp))||H.byText(a.id,b.id));
    return out;
  }
  return {discover};
})();
if(typeof module!=='undefined' && module.exports) module.exports=AccountContradictions;
