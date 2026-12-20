/* Scope-aware observation accounting, shared by browser, notebook and Node exports. */
const AccountEngagement = (() => {
  const H = typeof AccountHistory === 'undefined' ? require('./account_history.js') : AccountHistory;
  const tuple = (...parts) => JSON.stringify(parts);
  const within = (when, scope) => (!scope.start || when >= scope.start) && (!scope.end || when <= scope.end);
  const before = (when, cutoff) => !cutoff || when <= cutoff;

  function actions(bundle, history) {
    const scope = history.scope, pieces = [], parents = [], index = new Map();
    const validPosts = bundle.records.filter(r => !r.quality_flags.some(f => f === 'conflicting_id' || f === 'time_filter_unresolved'));
    const posts = new Map(validPosts.map(r => [H.key(r.platform_namespace, r.source_post_id), r]));
    function root(i) {
      while (parents[i] !== i) { parents[i] = parents[parents[i]]; i = parents[i]; }
      return i;
    }
    function add(piece, refs) {
      const i = pieces.length;
      pieces.push(piece); parents.push(i);
      for (const ref of refs) {
        if (index.has(ref)) parents[root(i)] = root(index.get(ref));
        else index.set(ref, i);
      }
    }
    for (const r of validPosts) {
      const type = r.analysis?.post_type || r.metadata.post_type;
      if (type !== 'repost' || !r.account_key) continue;
      // Rich bundles distinguish publications from actions. Only one explicit,
      // same-platform repost with a known actor fits this account layer.
      const links = r.relations?.filter(link => link.type === 'repost');
      const link = links?.[0];
      if (links && (links.length !== 1 || !link.actor_id || link.platform_namespace !== r.platform_namespace)) continue;
      const stamp = H.instant(link ? link.action_at : r.timestamp);
      const seen = link ? H.instant(r.observed_at) : null;
      if ([stamp,seen,H.instant(r.timestamp)].some(t=>t && !before(t, scope.as_of))) continue;
      const object = link ? link.post_id : r.metadata.repost_of;
      const cited = posts.get(H.key(r.platform_namespace, object));
      const original = cited?.timestamp && stamp && H.instant(cited.timestamp)<=stamp ? cited : null;
      add({namespace:r.platform_namespace, actor_id:link?.actor_id || r.source_account_id, action:'repost',
        object_id:object || null, target_author_id:r.repost_author_id || original?.source_account_id || null,
        source_post_id:r.source_post_id, occurred_at:stamp,
        precision:(link ? link.action_precision : r.timestamp_precision) || 'unknown',
        observed_at:seen, post_id:r.post_id, observation_id:null,
        conflict:Boolean(link && (link.actor_id !== r.source_account_id || (stamp && seen && stamp > seen)))},
        [tuple(r.platform_namespace,'publication',r.source_post_id)]);
    }
    for (const o of history.observations) {
      if (o.kind !== 'interaction') continue;
      const refs = [];
      if (o.event_id) refs.push(tuple(o.namespace,'event',o.event_id));
      if (o.source_post_id) refs.push(tuple(o.namespace,'publication',o.source_post_id));
      const cited = o.source_post_id && posts.get(H.key(o.namespace, o.source_post_id));
      const linked = cited?.timestamp && before(H.instant(cited.timestamp),scope.as_of) ? cited : null;
      const linkedType = linked && (linked.analysis?.post_type || linked.metadata.post_type);
      add({namespace:o.namespace, actor_id:o.actor_id, action:o.action, object_id:o.object_id,
        target_author_id:o.target_author_id, source_post_id:o.source_post_id, occurred_at:H.instant(o.occurred_at),
        observed_at:H.instant(o.observed_at), precision:o.occurred_at_precision || 'unknown', post_id:null, observation_id:o.id,
        conflict:Boolean(linked && (linkedType !== 'repost' || linked.source_account_id !== o.actor_id))}, refs);
    }
    const groups = new Map(), output = [], disputed = [];
    pieces.forEach((piece,i) => { const k = root(i); if (!groups.has(k)) groups.set(k, []); groups.get(k).push(piece); });
    for (const members of groups.values()) {
      const first = members[0], record = {namespace:first.namespace};
      let conflict = members.some(m => m.conflict);
      for (const field of ['actor_id','action','object_id','target_author_id','source_post_id','occurred_at']) {
        const values = [...new Set(members.map(r => r[field]).filter(Boolean))];
        if (values.length > 1) conflict = true;
        record[field] = values[0] || null;
      }
      record.post_ids = [...new Set(members.map(r => r.post_id).filter(Boolean))].sort();
      record.observation_ids = [...new Set(members.map(r => r.observation_id).filter(Boolean))].sort();
      record.observation_times = [...new Set(members.map(r => r.observed_at).filter(Boolean))].sort();
      record.precisions = [...new Set(members.filter(r=>r.occurred_at).map(r=>r.precision))].sort();
      record.actor_key = H.key(record.namespace,record.actor_id);
      record.evidence_id = tuple(record.namespace,record.post_ids,record.observation_ids);
      record.reconciliation = members.length > 1 ? 'matched explicit source identity' : 'single publication or observation';
      if (conflict) {
        if (members.some(m => (m.occurred_at && within(m.occurred_at,scope)) || (m.observed_at && within(m.observed_at,scope)))) {
          disputed.push({...record, reason:'Conflicting actor, object, time or repost publication; excluded from action counts.',
            actor_keys:[...new Set(members.map(m=>H.key(m.namespace,m.actor_id)))]});
        }
        continue;
      }
      // Unknown event times belong to an observation-time context listing. An
      // undated publication with no collection time has no selected-period placement.
      if (record.occurred_at ? !within(record.occurred_at,scope) :
          !record.observation_times.some(t=>within(t,scope)) && (scope.start || scope.end)) continue;
      output.push(record);
    }
    const resembling = new Map();
    for (const a of output) {
      if (!a.object_id || !a.occurred_at) continue;
      const k = tuple(a.actor_key,a.action,a.object_id,a.occurred_at);
      if (!resembling.has(k)) resembling.set(k, []);
      resembling.get(k).push(a);
    }
    for (const items of resembling.values()) if (items.length > 1) {
      for (const item of items) item.reconciliation = 'same actor/object/time without a shared identity; kept separate';
    }
    output.sort((a,b)=>H.byText(a.occurred_at || '~', b.occurred_at || '~') || H.byText(a.evidence_id,b.evidence_id));
    return {actions:output, disputed};
  }

  function series(rows, scope, publication) {
    const dates = new Map();
    for (const o of rows) {
      const time = H.instant(o.observed_at);
      if (!before(time,scope.as_of) || (publication && time < publication)) continue;
      if (!dates.has(time)) dates.set(time, []);
      dates.get(time).push(o);
    }
    const times = [...dates.keys()].sort();
    let selected = times;
    if (!publication && scope.start) {
      const prior = times.filter(t => t < scope.start).slice(-1);
      selected = [...prior,...times.filter(t => t >= scope.start)];
    }
    const readings = selected.map(observed_at => {
      const entries = dates.get(observed_at);
      const values = [...new Set(entries.map(r=>r.value).filter(v=>v != null))];
      const conflict = entries.some(r => !r.eligible) || values.length > 1;
      return {observed_at, value:!conflict && values.length ? values[0] : null,
        status:conflict ? 'conflict' : values.length ? 'measured' : 'missing',
        observation_ids:entries.map(r=>r.id).sort(), before_period:Boolean(scope.start && observed_at<scope.start)};
    });
    if (!readings.length) return null;
    const first = readings[0], last = readings[readings.length - 1];
    return {...last, readings, first_at:first.observed_at, first_value:first.value,
      change:readings.length > 1 && first.value != null && last.value != null ? last.value-first.value : null,
      post_age_days:publication ? (Date.parse(last.observed_at)-Date.parse(publication))/86400000 : null};
  }

  function summary(bundle, history, accountKey) {
    const [namespace, account] = JSON.parse(accountKey);
    const all = actions(bundle, history);
    const own = all.actions.filter(r=>r.actor_key === accountKey);
    const by_action = {};
    for (const event of own) by_action[event.action] = (by_action[event.action] || 0) + 1;
    const performed = {actions:own, by_action, known_time_count:own.filter(e=>e.occurred_at).length,
      unknown_time_count:own.filter(e=>!e.occurred_at).length,
      disputed:all.disputed.filter(d=>d.actor_keys.includes(accountKey))};
    const periodPosts = history.records.filter(r=>r.account_key === accountKey);
    const posts = new Map(periodPosts.map(r=>[r.source_post_id,r]));
    const buckets = new Map(), account_metrics = [], measurements = [];
    let before_publication = 0;
    for (const o of bundle.observations) {
      if (o.namespace !== namespace || !before(H.instant(o.observed_at),history.scope.as_of)) continue;
      if (!(o.eligible || o.flags.some(f=>f === 'measurement_conflict' || f === 'conflicting_id'))) continue;
      if (o.kind === 'post_metric') {
        if (!posts.has(o.post_id)) continue;
        if (H.instant(o.observed_at) < H.instant(posts.get(o.post_id).timestamp)) { before_publication++; continue; }
      } else if (o.kind !== 'account_metric' || o.account_id !== account) continue;
      const k = tuple(o.kind, o.post_id || o.account_id, o.metric, o.definition);
      if (!buckets.has(k)) buckets.set(k, []);
      buckets.get(k).push(o);
    }
    for (const rows of buckets.values()) {
      const first = rows[0];
      const publication = first.kind === 'post_metric' ? posts.get(first.post_id) : null;
      const values = series(rows, history.scope, publication ? H.instant(publication.timestamp) : null);
      if (!values) continue;
      const item = {namespace, metric:first.metric, definition:first.definition, ...values};
      if (publication) measurements.push({...item, post_id:publication.post_id, source_post_id:first.post_id,
        published_at:H.instant(publication.timestamp)});
      else account_metrics.push({...item,account_key:accountKey});
    }
    measurements.sort((a,b)=>H.byText(tuple(a.post_id,a.metric,a.definition),tuple(b.post_id,b.metric,b.definition)));
    account_metrics.sort((a,b)=>H.byText(tuple(a.metric,a.definition),tuple(b.metric,b.definition)));
    const aggregates = new Map();
    for (const m of measurements) {
      const k = tuple(m.metric,m.definition);
      if (!aggregates.has(k)) aggregates.set(k,{metric:m.metric,definition:m.definition,values:[]});
      if (m.value != null) aggregates.get(k).values.push(m.value);
    }
    const metrics = [...aggregates.values()].map(({metric,definition,values})=>{
      values.sort((a,b)=>a-b);
      const n = values.length, total = values.reduce((a,b)=>a+b,0);
      const middle = Math.floor(n/2);
      return {metric,definition,measured_posts:n,period_posts:posts.size,unmeasured_posts:posts.size-n,
        min:n ? values[0] : null,max:n ? values[n-1] : null,
        median:n ? n%2 ? values[middle] : values[middle-1]/2 + values[middle]/2 : null,
        total:n && Number.isSafeInteger(total) ? total : null};
    });
    const incoming = all.actions.filter(a=>a.namespace===namespace && posts.has(a.object_id));
    return {schema_version:'engagement/1', account_key:accountKey, cutoff:history.scope.as_of, performed,
      received:{measurements,metrics,incoming_actions:incoming,period_posts:posts.size,before_publication},
      account_metrics, notes:['Unknown event times are shown by collection date and excluded from event-time history.',
        'Each measured post contributes its latest compatible value at the cutoff. Definitions are separate.',
        'Account count changes use the latest snapshot before the start as a baseline when supplied. Post age is measured at collection.',
        'Actor observations are separate from received count measurements. Coverage of collected actions and counts can differ.']};
  }
  return {actions,summary};
})();
if (typeof module !== 'undefined' && module.exports) module.exports = AccountEngagement;
