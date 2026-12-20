/* Offline narrative review. All values from the report and review files are rendered as text. */
function startNarrativeDesk(report) {
  const run = report.narrative;
  if (!run) return;
  const openModel = run.backend?.name === 'open-model';
  const openEnglish = openModel || run.backend?.name === 'open-en';
  const baseline = report.narrative_baseline;
  const STANCES = ['support','opposition','mixed_conditional','explicit_neutrality','no_explicit_author_stance','unclear'];
  const el = id => document.getElementById(id);
  el('narrativeDesk').hidden = false;
  if (el('narrativeLink')) el('narrativeLink').hidden = false;

  const say = (message, error = false) => {
    el('ndMessage').textContent = message;
    el('ndMessage').dataset.error = String(error);
  };
  const words = value => String(value).replaceAll('_', ' ');
  const node = (tag, text, cls) => {
    const item = document.createElement(tag);
    if (text != null) item.textContent = text;
    if (cls) item.className = cls;
    return item;
  };
  const btn = (text, fun, cls) => {
    const item = node('button', text, cls);
    item.type = 'button';
    item.onclick = fun;
    return item;
  };
  const labeled = (title, control) => {
    const label = node('label', title);
    label.append(control);
    return label;
  };
  const pairOptions = (select, entries, all) => {
    const previous = select.value;
    select.replaceChildren();
    if (all !== undefined) select.append(new Option(all, ''));
    for (const [key, label] of entries) select.append(new Option(label, key));
    if ([...select.options].some(option => option.value === previous)) select.value = previous;
    return select;
  };
  function simpleSelect(values) {
    return pairOptions(node('select'), values.map(v => [v, words(v)]));
  }
  const meta = text => node('p', text, 'nd-meta');
  const raw = (title, value) => {
    const details = node('details');
    details.append(node('summary', title), node('pre', JSON.stringify(value, null, 2)));
    return details;
  };
  function compareId(a, b) {
    const x = [...a], y = [...b];
    for (let i = 0; i < Math.min(x.length, y.length); i++) {
      const delta = x[i].codePointAt(0) - y[i].codePointAt(0);
      if (delta) return delta;
    }
    return x.length - y.length;
  }
  function verifiedSpan(record, evidence, fields = {}) {
    const source = evidence?.field === 'text' ? record.text :
      evidence?.field === 'quoted_text' ? record.context?.quoted_text : null;
    if (typeof source !== 'string' || typeof evidence.text !== 'string' || !evidence.text ||
        !Number.isInteger(evidence.start) || !Number.isInteger(evidence.end) ||
        evidence.start < 0 || evidence.end <= evidence.start) return false;
    const chars = fields[evidence.field] ??= [...source];
    return evidence.end <= chars.length && chars.slice(evidence.start, evidence.end).join('') === evidence.text;
  }
  function validateAnnotations(record, profile) {
    const model = profile === 'open-model';
    const checkTarget = model || profile === 'open-en';
    const ids = new Set(), fields = {};
    for (const item of [...record.claims, ...record.stances, ...record.frames]) {
      if (!item.id || ids.has(item.id) || !verifiedSpan(record, item.evidence, fields))
        throw Error('Invalid annotation identifier or evidence span for ' + record.post_id);
      ids.add(item.id);
      const t = item.target_evidence, e = item.evidence;
      if (model && (!['explicit','evaluative','contextual'].includes(item.basis) ||
          !STANCES.includes(item.stance ?? item.label) ||
          !['author','attributed','unattributed'].includes(item.speaker_role)))
        throw Error('Invalid model reading or evidence basis for ' + record.post_id);
      // Only the model can report a contextual target without a mention in the cited field.
      if (model && item.basis === 'contextual' && t === null) continue;
      if (checkTarget && (!verifiedSpan(record,t,fields) || t.field !== e.field || t.start < e.start || t.end > e.end))
        throw Error('Invalid target span for ' + record.post_id);
    }
  }

  try {
    const records = new Map(run.records.map(r => [r.post_id, r]));
    const groups = new Map(run.groups.map(g => [g.id, g]));
    const originals = new Map((report.ingestion?.records || []).map(r => [r.post_id, r]));
    const comparisons = new Map((baseline?.records || []).map(r => [r.post_id, r]));
    const queue = run.queue;
    const scores = new Map(queue.items.map(item => [item.post_id, item]));
    if (!run.run_id || !run.dataset_fingerprint || records.size !== run.records.length ||
        groups.size !== run.groups.length || !run.schema_version) throw Error('Invalid analysis identity or duplicate record IDs.');
    if (openEnglish && (run.schema_version !== 'narrative/2' ||
        baseline?.backend?.name !== (openModel ? 'open-en' : 'civic-patterns') ||
        baseline.schema_version !== (openModel ? 'narrative/2' : 'narrative/1') ||
        baseline.dataset_fingerprint !== run.dataset_fingerprint || comparisons.size !== records.size ||
        comparisons.size !== baseline.records.length))
      throw Error('The comparison is missing or belongs to a different import.');
    const contextFields = ['quoted_text','quoted_speaker','parent_text','parent_speaker','reply_to','quote_of','repost_of'];
    for (const record of records.values()) {
      validateAnnotations(record, run.backend?.name);
      if (openEnglish) {
        const old = comparisons.get(record.post_id), original = originals.get(record.post_id);
        if (!old || !original || [old,record].some(r => r.text !== original.text ||
            contextFields.some(k => r.context[k] !== (original.metadata[k] || undefined))))
          throw Error('The comparison source differs for ' + record.post_id);
        validateAnnotations(old, baseline.backend.name);
      }
      if (record.group_ids.some(id => !groups.has(id))) throw Error('Unknown group reference.');
    }
    for (const g of run.target_groups || []) {
      if (!g.post_ids.every(id => records.get(id)?.stances.some(s => s.target_id === g.id && s.target === g.target)))
        throw Error('Invalid target group for ' + g.id);
    }
    for (const g of groups.values()) {
      if (!g.post_ids.every(id => records.has(id)) || !g.post_ids.includes(g.representative.post_id) ||
          !verifiedSpan(records.get(g.representative.post_id), g.representative.evidence))
        throw Error('Invalid group evidence for ' + g.id);
    }

    const FRAMES = ['problem','cause','evaluation','remedy'];
    const states = ['unreviewed','reviewed','deferred'];
    const storeKey = 'observatory-narrative-review:' + JSON.stringify([run.schema_version, run.dataset_fingerprint, run.run_id]);
    const sessionType = 'influence-observatory/narrative-review/1';
    const subjectKey = (kind, owner, item) => JSON.stringify([kind, owner, item]);
    let events = [], latest = new Map(), weights = {...queue.weights}, validReview = true;
    let order = 'priority', view = 'Overview', page = 0, selected = '', groupId = '', visible = [];
    const pageSize = 15;
    const defaultWorkflow = {status:'unreviewed', bookmarked:false, note:''};
    const last = (kind, owner, item = '') => latest.get(subjectKey(kind, owner, item));
    const workflow = id => last('workflow', id)?.value || defaultWorkflow;
    const str = (s, max = 10000) => typeof s === 'string' && s.length <= max;
    function validEvent(e) {
      if (!e || !str(e.id, 128) || !e.id || !str(e.at, 64) || !Number.isFinite(Date.parse(e.at)) ||
          !str(e.reviewer, 120) || !e.reviewer.trim() || typeof e.item !== 'string') return false;
      if (e.kind === 'label') {
        if (!groups.has(e.owner) || e.item !== '') return false;
      } else if (!records.has(e.owner)) return false;
      const record = records.get(e.owner);
      if (e.kind === 'workflow') return e.item === '' && e.action === 'save' && e.value &&
        states.includes(e.value.status) && typeof e.value.bookmarked === 'boolean' && str(e.value.note);
      if (e.kind === 'manual') {
        if (!/^[0-9a-f]{32}$/.test(e.item)) return false;
        if (e.action === 'reject') return e.value === null;
        const v = e.value;
        return e.action === 'correct' && v && (v.kind === 'stance' ? STANCES.includes(v.label) :
          v.kind === 'frame' && FRAMES.includes(v.label)) && str(v.target,1000) && !!v.target.trim() &&
          str(v.speaker,1000) && !!v.speaker.trim() && ['author','attributed','unattributed'].includes(v.speaker_role) &&
          verifiedSpan(record,v.evidence);
      }
      const lists = {stance:'stances', frame:'frames'};
      if (Object.hasOwn(lists, e.kind)) {
        if (!record[lists[e.kind]].some(a => a.id === e.item)) return false;
      } else if (e.kind === 'target' || e.kind === 'speaker') {
        if (![...record.claims,...record.stances,...record.frames].some(a => a.id === e.item)) return false;
      } else if (e.kind === 'assignment') {
        if (e.item && !record.group_ids.includes(e.item)) return false;
      } else if (e.kind !== 'label') return false;
      if (e.action === 'accept' || e.action === 'reject')
        return e.value === null && (e.kind !== 'assignment' || !!e.item);
      if (e.kind === 'speaker') return e.action === 'correct' && e.value && str(e.value.speaker,1000) &&
        !!e.value.speaker.trim() && ['author','attributed','unattributed'].includes(e.value.speaker_role);
      if (e.action !== 'correct' || !str(e.value, 1000) || !e.value.trim()) return false;
      if (e.kind === 'stance') return STANCES.includes(e.value);
      if (e.kind === 'frame') return FRAMES.includes(e.value);
      if (e.kind === 'assignment') return groups.has(e.value);
      return true;
    }
    function validateSession(s) {
      if (s?.format !== sessionType || s.dataset_fingerprint !== run.dataset_fingerprint ||
          s.run_id !== run.run_id || s.analysis_schema !== run.schema_version)
        throw Error('Reassessment required. Dataset, analysis run or review schema differs. Open the matching report to inspect earlier decisions.');
      if (!Array.isArray(s.events)) throw Error('Missing review history.');
      const ids = new Set();
      for (const event of s.events) {
        if (!validEvent(event) || ids.has(event.id)) throw Error('Invalid or duplicate review event. Reassessment required. Existing history was preserved.');
        ids.add(event.id);
      }
      return s.events;
    }
    function mergeHistories(local, incoming) {
      const byId = new Map(local.map(e => [e.id, e]));
      const bySubject = history => {
        const map = new Map();
        for (const e of history) {
          const key = subjectKey(e.kind, e.owner, e.item);
          if (!map.has(key)) map.set(key, []);
          map.get(key).push(e.id);
        }
        return map;
      };
      const current = bySubject(local);
      for (const e of incoming) {
        const old = byId.get(e.id);
        if (old && JSON.stringify(old) !== JSON.stringify(e)) throw Error('An event ID contains conflicting values.');
      }
      for (const [key, ids] of bySubject(incoming)) {
        const present = current.get(key) || [];
        for (let i = 0; i < Math.min(ids.length, present.length); i++) {
          if (ids[i] !== present[i]) throw Error('Divergent edits to the same item. No events were restored. Export each history for comparison.');
        }
      }
      return [...local, ...incoming.filter(e => !byId.has(e.id))];
    }
    function setEvents(newEvents) {
      events = newEvents;
      latest = new Map(events.map(e => [subjectKey(e.kind, e.owner, e.item), e]));
    }
    function envelope(history = events) {
      return {format:sessionType, analysis_schema:run.schema_version, dataset_fingerprint:run.dataset_fingerprint,
        run_id:run.run_id, aggregate_basis:'original predictions', events:history};
    }
    function persist(next, message) {
      let storage;
      try { storage = window.localStorage; } catch { /* Portable export remains available. */ }
      let saved;
      try { saved = storage?.getItem(storeKey); } catch { storage = null; }
      if (saved) next = mergeHistories(next, validateSession(JSON.parse(saved)));
      setEvents(next);
      validReview = true;
      try {
        if (!storage) throw Error();
        storage.setItem(storeKey, JSON.stringify(envelope()));
        say(message);
      } catch { say('Changes are in this tab. Browser storage is unavailable. Export review history before closing.', true); }
      document.dispatchEvent(new CustomEvent('observatory-narrative-review',{detail:{run_id:run.run_id}}));
    }
    function makeEvent(kind, owner, item, action, value) {
      const random = crypto.getRandomValues(new Uint32Array(4));
      return {id:[...random].map(x => x.toString(16).padStart(8,'0')).join(''), at:new Date().toISOString(),
        reviewer:el('ndReviewer').value.trim() || 'local reviewer', kind, owner, item, action, value};
    }
    function change(kind, owner, item, action, value) {
      try {
        const added = [makeEvent(kind, owner, item, action, value)];
        if (kind !== 'workflow' && kind !== 'label' && workflow(owner).status !== 'reviewed')
          added.push(makeEvent('workflow', owner, '', 'save', {...workflow(owner), status:'reviewed'}));
        if (!added.every(validEvent)) throw Error('Supply a valid correction before saving.');
        persist([...events,...added], 'Review saved. The original prediction and earlier decisions remain in history.');
        draw();
        // Redrawing replaces the active button. Keep the keyboard near the decision.
        const editor = [...el('ndContent').querySelectorAll('[data-review-key]')]
          .find(box => box.dataset.reviewKey === subjectKey(kind,owner,item));
        editor?.querySelector('summary')?.focus();
      } catch (error) { say(error.message, true); }
    }
    try {
      const saved = localStorage.getItem(storeKey);
      if (saved) setEvents(validateSession(JSON.parse(saved)));
    } catch (error) { validReview = false; say('Could not load browser review history. ' + error.message, true); }

    function reviewControl(kind, owner, item, prediction, choices) {
      const box = node('details');
      box.dataset.reviewKey = subjectKey(kind,owner,item);
      const prior = last(kind, owner, item);
      const replacement = prior?.action !== 'correct' ? '' : kind === 'assignment' ? groups.get(prior.value).label :
        kind === 'speaker' ? prior.value.speaker+' ('+prior.value.speaker_role+')' : prior.value;
      const summary = prior ? 'Reviewed ' + kind + ' · ' + words(prior.action) +
        (prior.action === 'correct' ? ' → ' + replacement : '') : 'Review ' + kind;
      box.append(node('summary', summary, prior ? 'nd-overrides' : ''));
      const control = choices ? pairOptions(node('select'), choices) : node('input');
      const initial = prior?.action === 'correct' ? prior.value : prediction;
      if (initial != null) control.value = kind === 'speaker' ? initial.speaker : initial;
      if (!choices) control.maxLength = 1000;
      box.append(labeled('Corrected ' + words(kind), control));
      const role = kind === 'speaker' ? simpleSelect(['author','attributed','unattributed']) : null;
      if (role) { role.value = initial.speaker_role; box.append(labeled('Corrected speaker role',role)); }
      const actions = node('div', null, 'nd-actions');
      if (kind !== 'assignment' || item)
        actions.append(btn('Accept', () => change(kind, owner, item, 'accept', null)),
          btn('Reject', () => change(kind, owner, item, 'reject', null)));
      if (!choices || choices.length) actions.append(btn('Save correction', () => change(kind, owner, item, 'correct',
        role ? {speaker:control.value.trim(),speaker_role:role.value} : control.value.trim())));
      box.append(actions);
      if (prior) box.append(meta('Last edited by ' + prior.reviewer + ' · ' + prior.at));
      return box;
    }

    const quoted = evidence => node('blockquote', evidence.text, 'nd-evidence');
    const spanLabel = e => e.field + ' [' + e.start + ', ' + e.end + ')';
    function passage(item) {
      const e = item.evidence, t = item.target_evidence;
      if (!t) return quoted(e);
      const chars = [...e.text], text = node('blockquote',null,'nd-evidence');
      text.append(chars.slice(0,t.start-e.start).join(''), node('mark',t.text,'nd-target'),
        chars.slice(t.end-e.start).join(''));
      return text;
    }
    function manualEditor(record, prior) {
      const details = node('details',null,'nd-block');
      const v = prior?.value;
      details.append(node('summary',v ? 'Reviewer '+v.kind+' · '+words(v.label)+' · '+v.target : 'Add an evidence-grounded reviewer annotation'));
      if (v) details.append(meta(v.speaker+' ('+words(v.speaker_role)+') · '+prior.reviewer+' · '+prior.at),quoted(v.evidence));
      const fields = node('div',null,'nd-controls');
      const kind = simpleSelect(['stance','frame']), label = node('select');
      kind.value = v?.kind || 'stance';
      function labels() {
        pairOptions(label,(kind.value === 'stance' ? STANCES : FRAMES).map(s => [s,words(s)]));
      }
      labels(); if (v) label.value = v.label;
      kind.onchange = labels;
      const target = node('input'), speaker = node('input'), role = simpleSelect(['author','attributed','unattributed']);
      target.maxLength = speaker.maxLength = 1000; target.value = v?.target || ''; speaker.value = v?.speaker || '';
      role.value = v?.speaker_role || 'author';
      fields.append(labeled('Annotation type',kind),labeled('Reviewer label',label),labeled('Target',target),labeled('Speaker',speaker),labeled('Speaker role',role));
      const sources = ['text',...(record.context?.quoted_text ? ['quoted_text'] : [])], field = simpleSelect(sources);
      field.value = v?.evidence.field || 'text';
      const content = node('textarea');
      content.readOnly = true; content.rows = 4;
      const setContent = () => { content.value = field.value === 'text' ? record.text : record.context.quoted_text; };
      setContent(); field.onchange = setContent;
      // Textarea offsets are UTF-16; preserve original line endings when mapping back to the source field.
      const original = () => field.value === 'text' ? record.text : record.context.quoted_text;
      const prefixUnits = chars => chars.replace(/\r\n?/g,'\n').length;
      if (v) {
        const chars = [...original()];
        content.setSelectionRange(prefixUnits(chars.slice(0,v.evidence.start).join('')),
          prefixUnits(chars.slice(0,v.evidence.end).join('')));
      }
      details.append(fields,labeled('Evidence field',field),labeled('Select the supporting passage in this source text',content));
      const save = btn('Save reviewer annotation', () => {
        const sourceText = original(), chars = [...sourceText];
        let start = -1, end = -1, units = 0;
        for (let i = 0; i <= chars.length; ) {
          if (units === content.selectionStart) start = i;
          if (units === content.selectionEnd) end = i;
          if (i === chars.length) break;
          if (chars[i] === '\r' && chars[i+1] === '\n') { units++; i+=2; }
          else { units+=chars[i].length; i++; }
        }
        if (start < 0 || end <= start || !target.value.trim() || !speaker.value.trim()) {
          say('Supply a target and speaker, then select a nonempty passage in the evidence field.',true);
          return;
        }
        const item = prior?.item || [...crypto.getRandomValues(new Uint8Array(16))].map(x => x.toString(16).padStart(2,'0')).join('');
        change('manual',record.post_id,item,'correct',{kind:kind.value,label:label.value,target:target.value.trim(),
          speaker:speaker.value.trim(),speaker_role:role.value,
          evidence:{field:field.value,start,end,text:chars.slice(start,end).join('')}});
      });
      details.append(save);
      if (v) details.append(btn('Reject this reviewer annotation', () => change('manual',record.post_id,prior.item,'reject',null)));
      return details;
    }
    const kindTitle = {stances:'Stance',frames:'Frame',claims:'Claim'};
    const speakerLabel = item => openEnglish && item.speaker === item.speaker_role ?
      words(item.speaker_role) : item.speaker + ' (' + words(item.speaker_role) + ')';
    function annotation(record, key, a, editable) {
      const block = node('div', null, 'nd-block');
      block.dataset.annotationId = a.id;
      const term = key === 'claims' ? a.target : words(a.label);
      const reportedOnly = key === 'stances' && a.label === 'no_explicit_author_stance' &&
        record.stances.some(s => s.speaker_role !== 'author' && s.target_id === a.target_id &&
          s.evidence.field === a.evidence.field && s.evidence.start === a.evidence.start);
      block.append(node('strong', kindTitle[key] + ' · ' + (term || 'Unspecified')),
        meta((key === 'claims' && a.procedure ? [a.procedure.notice,a.procedure.stage].join(' · ') + '  |  ' : '') +
          (key === 'claims' ? '' : 'Target · ' + (a.target || 'Unspecified') + '  |  ') +
          (reportedOnly ? 'Reported passage shown for context. No separate author position found.' :
            'Speaker · ' + speakerLabel(a)) + (a.basis ? '  |  Evidence basis · ' + words(a.basis) : '')), passage(a),
        meta((a.target_evidence ? 'Marked target ' + spanLabel(a.target_evidence) + ' · Passage ' :
          a.target_evidence === null ? 'No verbatim target mention in this passage · Passage ' : '') +
          spanLabel(a.evidence) + ' · Unicode code points'));
      if (editable) {
        const kind = {stances:'stance',frames:'frame',claims:'target'}[key];
        const options = key === 'stances' ? STANCES : key === 'frames' ? FRAMES : null;
        block.append(reviewControl(kind, record.post_id, a.id, key === 'claims' ? a.target : a.label,
          options?.map(v => [v,words(v)])));
        if (kind !== 'target') block.append(reviewControl('target',record.post_id,a.id,a.target));
        block.append(reviewControl('speaker',record.post_id,a.id,{speaker:a.speaker,speaker_role:a.speaker_role}));
      }
      return block;
    }
    function account(record) {
      const r = originals.get(record.post_id);
      if (!openEnglish || !r?.source_account_id) return record.account_id || 'Unknown account';
      const id = [r.platform_namespace,r.source_account_id].filter(Boolean).join(' / ');
      return r.display_name ? r.display_name + ' · ' + id : id;
    }
    function source(record) {
      const box = node('div');
      box.append(node('h4', record.post_id), meta([account(record),record.timestamp || 'Missing timestamp',
        record.language || 'Unknown language',words(record.post_type || 'unknown')].join(' · ')),
        node('blockquote', record.text || '(No post text supplied)', 'nd-evidence'));
      if (record.analysis_language_basis) box.append(meta(record.analysis_language_basis));
      for (const [key,val] of Object.entries(record.context || {})) {
        if (key === 'linked_context' && val && typeof val === 'object') {
          for (const [relation, linked] of Object.entries(val)) {
            const context = node('details');
            context.append(node('summary', words(relation) + ' · ' + linked.post_id),
              meta('Linked source record · ' + (linked.account_id || 'Unknown account')),
              quoted({text:linked.text || '(No post text supplied)'}));
            box.append(context);
          }
          continue;
        }
        if (!val || typeof val !== 'string') continue;
        if (key === 'quoted_text' || key === 'parent_text') box.append(meta(words(key)), quoted({text:val}));
        else box.append(meta(words(key) + ' · ' + val));
      }
      if (record.source_url) {
        let url;
        try { url = new URL(record.source_url); } catch { /* The raw field remains in provenance. */ }
        if (url && ['http:','https:'].includes(url.protocol) && !url.username && !url.password) {
          const link = node('a','Open original source'); link.href = url.href;
          link.target = '_blank'; link.rel = 'noopener noreferrer'; box.append(link);
        }
      }
      return box;
    }
    const allTargets = r => [...new Set([...r.claims,...r.stances,...r.frames].map(a => a.target).filter(Boolean))];
    const uniq = values => [...new Set(values)].sort(compareId);
    const fields = [
      ['Topic',r => r.topics], ['Group',r => r.group_ids], ['Target',allTargets], ['Stance',r => r.stances.map(a => a.label)],
      ['Frame',r => r.frames.map(a => a.label)], ['Language',r => [r.language || '(unknown)']], ['Analysis',r => [r.analysis_status]]
    ].filter(([name]) => !openEnglish || !['Topic','Frame'].includes(name));
    for (const [name, values] of fields) {
      const s = node('select'); s.id = 'ndFilter' + name;
      const keys = uniq(run.records.flatMap(values));
      pairOptions(s, keys.map(v => [v,name === 'Group' ? groups.get(v).label : name === 'Target' ? v : words(v)]),'All');
      el('ndFilterFields').append(labeled(name === 'Group' ? 'Narrative or claim group' : name, s));
    }
    for (const [id,title,type] of [['Start','From date (UTC)','date'],['End','Through date (UTC)','date'],['Search','Post, account or text','search']]) {
      const input = node('input'); input.type = type; input.id = 'ndFilter' + id;
      el('ndFilterFields').append(labeled(title, input));
    }
    function filtered(r) {
      for (const [name, values] of fields) {
        const filter = el('ndFilter' + name).value;
        if (filter && !values(r).includes(filter)) return false;
      }
      const target = el('ndFilterTarget').value;
      if (target) {
        const stance = el('ndFilterStance').value, frame = el('ndFilterFrame')?.value;
        if (stance && !r.stances.some(a => a.target === target && a.label === stance)) return false;
        if (frame && !r.frames.some(a => a.target === target && a.label === frame)) return false;
      }
      const start = el('ndFilterStart').value, end = el('ndFilterEnd').value;
      const date = r.timestamp?.slice(0,10);
      if ((start || end) && !date || start && date < start || end && date > end) return false;
      const search = el('ndFilterSearch').value.toLowerCase();
      return !search || [r.post_id,r.account_id,account(r),r.text].join(' ').toLowerCase().includes(search);
    }
    const componentNames = Object.keys(queue.weights);
    const defaultWeights = () => componentNames.every(name => weights[name] === queue.weights[name]);
    function weighted(item) {
      let sum = 0, total = 0;
      for (const key of componentNames) { sum += weights[key] * item.components[key]; total += weights[key]; }
      return sum / total;
    }
    function ranked() {
      if (order !== 'priority' || defaultWeights()) return queue.orders[order];
      const sorted = [...scores.values()].sort((a,b) => weighted(b)-weighted(a) || compareId(a.post_id,b.post_id));
      const seen = new Map(), depths = new Map();
      for (const item of sorted) {
        const depth = seen.get(item.family_id) || 0;
        depths.set(item.post_id, depth); seen.set(item.family_id, depth+1);
      }
      return sorted.sort((a,b) => depths.get(a.post_id)-depths.get(b.post_id) ||
        weighted(b)-weighted(a) || compareId(a.post_id,b.post_id)).map(i => i.post_id);
    }
    const preview = (s, n=95) => [...s].length <= n ? s : [...s].slice(0,n).join('') + '…';
    const postTitle = r => r.post_id + ' · ' + preview(r.text || '(No text)', 72);
    const modes = new Map([['replay','Recorded replay'],['cache','Cache reuse'],['fresh','Fresh inference'],
      ['mixed','Mixed inference sources'],['test_double','Test double'],['unavailable','Model unavailable']]);
    function inferenceSummary(info) {
      const parts = [modes.get(info.mode) || words(info.mode)];
      if (Number.isInteger(info.calls)) parts.push(info.calls + (info.calls === 1 ? ' call' : ' calls'));
      if (Number.isFinite(info.seconds)) parts.push(info.seconds.toFixed(2) + ' s');
      if (info.prior_calls && Number.isFinite(info.prior_seconds))
        parts.push('Earlier run · ' + info.prior_calls + (info.prior_calls === 1 ? ' call' : ' calls') +
          ' · ' + info.prior_seconds.toFixed(2) + ' s');
      if (info.error) parts.push(words(info.error));
      return parts.join(' · ');
    }
    function comparison(record) {
      const pair = node('div',null,'nd-pair nd-comparison');
      for (const analysis of [run,baseline]) {
        const card = node('div');
        card.append(node('h4',analysis.backend.name + (analysis === run ? ' · experimental' : ' · baseline')));
        if (openModel) {
          const info = (record || analysis).inference;
          if (analysis === run && info?.mode) card.append(meta(inferenceSummary(info)));
          if (!record) card.append(meta([analysis.backend.model,analysis.backend.revision].filter(Boolean).join(' · ')));
        }
        if (record) {
          const r = analysis === run ? record : comparisons.get(record.post_id);
          card.append(meta(words(r.analysis_status) + (r.abstention_reason ? ' · ' + r.abstention_reason : '')));
          for (const s of r.stances)
            card.append(node('div',s.target + ' · ' + words(s.label)),meta(speakerLabel(s) +
              (s.basis ? ' · ' + words(s.basis) : '') + ' · ' + spanLabel(s.evidence)));
          if (r.stances.length) card.append(raw('Original predictions',{claims:r.claims,stances:r.stances,frames:r.frames}));
        } else {
          const n = analysis.records;
          card.append(node('div',n.filter(r=>r.stances.length).length + ' of ' + n.length +
            ' posts with a target · ' + n.filter(r=>r.claims.length).length + ' with a claim'),
            meta(Object.entries(analysis.scope.status_counts).map(([k,v]) => words(k) + ' ' + v).join(' · ') || 'No records.'));
        }
        pair.append(card);
      }
      return pair;
    }
    function choosePost(id) {
      selected = id; order = 'priority'; el('ndOrder').value = order; el('ndReviewFilter').value = '';
      const shown = new Set(visible.map(r => r.post_id));
      page = Math.max(0,Math.floor(ranked().filter(pid => shown.has(pid)).indexOf(id)/pageSize));
      switchView('Review');
      el('ndPostDetail').focus();
    }
    let selectedTarget = '';
    function selectTarget(control) {
      const shown = new Set(visible.map(r => r.post_id));
      const target = el('ndFilterTarget').value, stance = el('ndFilterStance').value;
      const choices = run.target_groups.filter(g => !target || target === g.target).map(g => ({
        ...g, members:g.post_ids.filter(id => shown.has(id)).map(id => records.get(id))
          .filter(r => !stance || r.stances.some(s => s.target_id === g.id && s.label === stance))
      })).filter(g => g.members.length)
        .sort((a,b) => b.members.length - a.members.length || compareId(a.target,b.target));
      pairOptions(control, choices.map(g => [g.id,g.target + ' · ' + g.members.length + (g.members.length===1?' post':' posts')]));
      if (choices.some(g => g.id === selectedTarget)) control.value = selectedTarget;
      selectedTarget = control.value;
      control.disabled = choices.length === 0;
      return choices.find(g => g.id === control.value)?.members || [];
    }
    function drawTargets() {
      const target = el('ndTarget'), rows = selectTarget(target);
      const list = el('ndTargetList');
      list.replaceChildren();
      if (!rows.length) list.append(meta('No matching target. Check analysis status in the review queue for missing context, language or processing limits.'));
      for (const r of rows) {
        const item = btn(account(r) + ' · ' + r.post_id + ' · ' + (r.timestamp || 'Undated'),
          () => choosePost(r.post_id),'nd-row');
        item.dataset.postId = r.post_id;
        for (const s of r.stances.filter(s => s.target_id === target.value))
          item.append(node('span',s.label === 'no_explicit_author_stance' ? words(s.label) :
            speakerLabel(s) + ' · ' + words(s.label) + ' · ' + preview(s.evidence.text)));
        list.append(item);
      }
    }
    function drawOverview() {
      if (openEnglish) drawTargets();
      const memberIds = new Set(visible.map(r => r.post_id));
      const active = run.groups.filter(g => g.post_ids.some(id => memberIds.has(id)));
      const list = el('ndGroupList');
      list.replaceChildren(node('h3',openEnglish ? 'Recurring claims across filtered posts' : 'Recurring propositions and candidate narratives'),
        meta(openEnglish ? 'Claim groups compare whole passages and their context. Labels and counts use original predictions.' :
          'Topics in this view · ' + (uniq(visible.flatMap(r => r.topics)).join(', ') || 'None identified') +
          (run.backend?.name === 'parliament-business'
            ? '. The baseline includes bill-notice rules and curated case readings. Reviewer decisions appear alongside them.'
            : '. Group labels and counts use original predictions. Reviewer decisions are displayed alongside them.')));
      if (!active.some(g => g.id === groupId)) groupId = active[0]?.id || '';
      for (const g of active) {
        const item = btn(g.label, () => { groupId = g.id; drawOverview(); }, 'nd-row');
        item.setAttribute('aria-pressed', String(g.id === groupId));
        item.append(node('span', words(g.kind) + ' · ' + g.post_ids.filter(id => memberIds.has(id)).length + ' matching posts of ' + g.post_count));
        list.append(item);
      }
      const detail = el('ndGroupDetail'); detail.replaceChildren();
      if (!groupId) { detail.append(meta('No recurring group in this view. Open the review queue to inspect individual and unassigned posts.')); return; }
      const g = groups.get(groupId), rep = records.get(g.representative.post_id);
      if (rep?.reading_basis) detail.append(meta(rep.reading_basis));
      detail.append(node('h4',g.label), meta('Topic · ' + g.topic + '  |  ' + words(g.kind) +
        '  |  Full group · ' + g.post_count + ' posts · ' + g.account_count + ' known accounts'),
        meta('First observed in this dataset · ' + (g.first_observed || 'Undated') + '  |  Last observed · ' + (g.last_observed || 'Undated')),
        node('h4','Representative passage (full group)'), quoted(g.representative.evidence), meta(rep.post_id),
        reviewControl('label',g.id,'',g.label), node('h4','Observed timeline (full group, UTC)'));
      const time = node('div',null,'nd-chips');
      for (const t of g.timeline) time.append(node('span',t.date + ' · ' + t.count));
      if (!g.timeline.length) time.append(meta('No dated evidence.'));
      detail.append(time, node('h4','Related posts matching filters'));
      const listPosts = node('div',null,'nd-list');
      const chron = g.post_ids.filter(id => memberIds.has(id)).map(id => records.get(id)).sort((a,b) =>
        compareId(a.timestamp || '\uffff', b.timestamp || '\uffff') || compareId(a.post_id,b.post_id));
      for (const r of chron) listPosts.append(btn((r.timestamp || 'Undated') + ' · ' + postTitle(r), () => choosePost(r.post_id), 'nd-row'));
      detail.append(listPosts);
    }

    function drawDetail(record) {
      const detail = el('ndPostDetail'); detail.replaceChildren();
      if (!record) { detail.append(meta('Choose a matching post to inspect its evidence.')); return; }
      const id = record.post_id, item = scores.get(id);
      detail.append(node('h3','Post evidence'),source(record));
      if (openEnglish) detail.append(comparison(record));
      else detail.append(meta(words(record.analysis_status) + (record.abstention_reason ? ' · ' + words(record.abstention_reason) : '')));
      if (record.reading_basis) detail.append(meta(record.reading_basis));
      if (item) {
        detail.append(node('h4','Review priority · ' + weighted(item).toFixed(3)));
        const parts = node('div',null,'nd-chips');
        for (const key of componentNames) parts.append(node('span',key + ' ' + item.components[key] + ' × ' + weights[key]));
        detail.append(parts,meta(item.explanation.join(' · ')));
      }
      detail.append(raw('Original record and provenance', originals.get(id) || record),
        node('h4',openEnglish ? 'Review ' + run.backend.name + ' annotations' : 'Predicted annotations'));
      if (openEnglish && record.stances.length)
        detail.append(meta('Target names are normalized. Highlights locate the original words. Check their meaning and speaker in context. Review claims and stances separately.' +
          (report.accounts ? ' Edit a stance to update the reviewed account timeline.' : '')));
      for (const key of ['claims','stances','frames'])
        for (const a of record[key]) detail.append(annotation(record,key,a,true));
      if (!record.claims.length && !record.frames.length && !record.stances.length)
        detail.append(meta(openModel && !['analyzed','partial','abstained'].includes(record.analysis_status)
          ? 'No usable model output. Check the processing status above.' : 'No supported annotation for this post.'));
      for (const e of latest.values()) {
        if (e.kind === 'manual' && e.owner === id && e.action !== 'reject')
          detail.append(manualEditor(record,e));
      }
      if (record.text || record.context?.quoted_text) detail.append(manualEditor(record,null));
      detail.append(node('h4','Narrative and claim-group assignments'));
      const choices = run.groups.map(g => [g.id,g.label]);
      for (const gid of record.group_ids) detail.append(node('p',groups.get(gid).label),
        reviewControl('assignment',id,gid,gid,choices));
      if (!record.group_ids.length) {
        detail.append(meta('Unassigned in the original analysis.'));
        if (choices.length) detail.append(reviewControl('assignment',id,'',choices[0][0],choices));
      }
      detail.append(node('h4','Post review'));
      const w = workflow(id), status = simpleSelect(states), bookmark = node('input'), notes = node('textarea');
      status.id = 'ndPostStatus'; status.value = w.status; bookmark.type = 'checkbox'; bookmark.id = 'ndBookmark';
      bookmark.checked = w.bookmarked; notes.id = 'ndNote'; notes.maxLength = 10000; notes.value = w.note;
      const mark = node('label'); mark.append(bookmark,document.createTextNode(' Bookmark post'));
      detail.append(labeled('Status',status),mark,labeled('Notes and alternative interpretations',notes),
        btn('Save post review', () => change('workflow',id,'','save',{status:status.value,bookmarked:bookmark.checked,note:notes.value})),
        raw('Review history for this post', events.filter(e => e.owner === id && e.kind !== 'label')));
    }
    function drawQueue() {
      const matches = new Set(visible.map(r => r.post_id)), filter = el('ndReviewFilter').value;
      const all = ranked().filter(id => matches.has(id) && (!filter || (filter === 'bookmarked' ? workflow(id).bookmarked : workflow(id).status === filter)));
      page = Math.min(page,Math.max(0,Math.ceil(all.length/pageSize)-1));
      const slice = all.slice(page*pageSize,(page+1)*pageSize);
      if (!slice.includes(selected)) selected = slice[0] || '';
      el('ndQueueCount').textContent = all.length + ' posts · page ' + (page+1) + ' of ' + Math.max(1,Math.ceil(all.length/pageSize)) +
        (order === 'chronological' ? ' · Missing timestamps excluded.' : '') + (order === 'random' ? ' · Seed ' + queue.seed : '');
      const list = el('ndQueueList'); list.replaceChildren();
      for (const id of slice) {
        const r = records.get(id), w = workflow(id);
        const item = btn(preview(r.text || '(No post text)'), () => { selected = id; drawQueue(); el('ndPostDetail').focus(); }, 'nd-row');
        item.dataset.postId = id; item.setAttribute('aria-pressed',String(selected === id));
        item.append(node('span',r.post_id + ' · ' + w.status + (w.bookmarked ? ' · Bookmarked' : '') +
          ' · Review priority ' + weighted(scores.get(id)).toFixed(3))); list.append(item);
      }
      if (!all.length) list.append(meta('No posts match this ordering and filters.'));
      el('ndPrev').disabled = page === 0; el('ndNext').disabled = (page+1)*pageSize >= all.length;
      drawDetail(records.get(selected));
    }
    function compareEvidence(target,id) {
      target.replaceChildren();
      if (!id) { target.append(meta('No matching post available for this comparison.')); return; }
      const record = records.get(id); target.append(source(record));
      if (openEnglish) {
        for (const s of record.stances.filter(s => s.target_id === el('ndCompareTopic').value))
          target.append(annotation(record,'stances',s,false));
      } else {
        if (!record.frames.length) target.append(meta('No frame component extracted · ' + words(record.analysis_status)));
        for (const a of record.frames) target.append(annotation(record,'frames',a,false));
      }
      target.append(btn('Open post in review queue', () => choosePost(id)));
    }
    function drawCompare() {
      const topic = el('ndCompareTopic');
      if (!openEnglish) pairOptions(topic,uniq(visible.flatMap(r => r.topics)).map(t => [t,t]));
      const members = openEnglish ? selectTarget(topic) : visible.filter(r => r.topics.includes(topic.value));
      const left = el('ndLeft'), right = el('ndRight');
      pairOptions(left,members.map(r => [r.post_id,postTitle(r)]));
      const previousRight = right.value;
      pairOptions(right,members.filter(r => r.post_id !== left.value).map(r => [r.post_id,postTitle(r)]));
      if (left.value && right.value !== previousRight) {
        const labels = r => uniq((openEnglish ? r.stances.filter(s=>s.target_id===topic.value) : r.frames).map(f => f.label)).join('|');
        const first = labels(records.get(left.value));
        const other = members.find(r => r.post_id !== left.value && labels(r) && labels(r) !== first);
        if (other) right.value = other.post_id;
      }
      el('ndCompareCount').textContent = members.length + (openEnglish ?
        (members.length === 1 ? ' matching post · Select a target with multiple posts or widen the filters.' :
        ' matching posts · Compare speaker, date and conditions before interpreting a difference.') :
        ' matching posts in this topic · Source passages and original frame predictions');
      compareEvidence(el('ndLeftEvidence'),left.value); compareEvidence(el('ndRightEvidence'),right.value);
    }
    function draw() {
      visible = run.records.filter(filtered);
      el('ndCount').textContent = visible.length + ' of ' + records.size + ' records match the evidence filters · Filters use original predictions.';
      const reviewed = run.records.filter(r => workflow(r.post_id).status === 'reviewed').length;
      const deferred = run.records.filter(r => workflow(r.post_id).status === 'deferred').length;
      el('ndProgress').textContent = reviewed + ' reviewed · ' + deferred + ' deferred · ' + (records.size-reviewed-deferred) + ' unreviewed · full run';
      if (view === 'Overview') drawOverview();
      if (view === 'Review') drawQueue();
      if (view === 'Compare') drawCompare();
    }
    function switchView(next) {
      view = next;
      for (const name of ['Overview','Review','Compare']) {
        el('nd'+name).hidden = view !== name;
        el('nd'+name+'Tab').setAttribute('aria-pressed',String(view === name));
      }
      draw();
    }
    for (const name of ['Overview','Review','Compare']) el('nd'+name+'Tab').onclick = () => switchView(name);
    for (const element of el('ndFilterFields').querySelectorAll('input,select')) {
      element.addEventListener(element.type === 'search' ? 'input' : 'change', () => {page = 0; draw();});
    }
    el('ndClear').onclick = () => {for (const f of el('ndFilterFields').querySelectorAll('input,select')) f.value=''; page=0; draw();};
    el('ndOrder').onchange = () => {order = el('ndOrder').value; page = 0; draw();};
    el('ndReviewFilter').onchange = () => {page = 0; draw();};
    el('ndPrev').onclick = () => {page--; drawQueue();};
    el('ndNext').onclick = () => {page++; drawQueue();};
    for (const id of ['ndCompareTopic','ndLeft','ndRight']) el(id).onchange = () => {
      if (openEnglish) selectedTarget = el('ndCompareTopic').value;
      drawCompare();
    };
    const reviewer = node('input'); reviewer.id = 'ndReviewer'; reviewer.maxLength = 120; reviewer.placeholder = 'local reviewer';
    el('ndProgress').after(labeled('Reviewer name for new decisions',reviewer));
    for (const key of componentNames) {
      const input = node('input'); input.type = 'number'; input.step = 'any'; input.min = '0'; input.max = '100'; input.value = weights[key]; input.id = 'ndWeight'+key;
      const label = labeled(words(key),input); label.append(meta(queue.definitions[key])); el('ndWeights').append(label);
    }
    el('ndApplyWeights').onclick = () => {
      const values = Object.fromEntries(componentNames.map(k => [k,el('ndWeight'+k).valueAsNumber]));
      if (Object.values(values).some(v => !Number.isFinite(v) || v<0 || v>100) || !Object.values(values).some(v => v>0))
        return say('Use weights between 0 and 100, with at least one positive value.',true);
      weights = values; order = 'priority'; el('ndOrder').value = order; page = 0; draw(); say('Updated review priority for the full run.');
    };
    function download(value, filename) {
      const url = URL.createObjectURL(new Blob([JSON.stringify(value,null,2)+'\n'],{type:'application/json'}));
      const link = node('a'); link.href = url; link.download = filename; link.click(); setTimeout(() => URL.revokeObjectURL(url),1000);
    }
    el('ndExportReview').onclick = () => download(envelope(),'narrative-review.json');
    el('ndExportEvidence').onclick = () => download({
      format:'influence-observatory/narrative-evidence/1', export_scope:'all records, original predictions and complete review history',
      aggregate_basis:'original predictions', review_view:{order, weights, seed:queue.seed, full_order:ranked()},
      analysis:run, narrative_baseline:baseline, source_import:report.ingestion, review:envelope()
    },'narrative-evidence.json');
    el('ndRestore').onchange = async event => {
      const input = event.target, file = input.files[0];
      if (!file) return;
      try {
        const imported = validateSession(JSON.parse(await file.text()));
        const next = mergeHistories(events, imported);
        const added = next.length-events.length;
        persist(next, 'Restored compatible history · ' + added + ' new events.'); draw();
      } catch (error) { say('Restore failed. ' + error.message,true); }
      input.value = '';
    };
    const card = report.ingestion?.manifest?.source_card;
    el('ndScope').textContent = (card?.kind === 'fictional' ? 'Fictional fixture · ' : '') +
      (card?.title || report.title || 'Imported dataset') + ' · ' + records.size + ' source records · ' + run.groups.length +
      (run.groups.length === 1 ? ' recurring group. ' : ' recurring groups. ') +
      (openModel ? 'This offline report displays saved results. Opening it never runs inference. Verify the speaker and evidence for each suggested position.' :
        run.backend?.scope || 'Local heuristic analysis of explicitly expressed English policy positions.');
    const provenance = a => ({run_id:a.run_id,dataset_fingerprint:a.dataset_fingerprint,schema_version:a.schema_version,
      backend:a.backend,codebook_version:a.codebook_version,config:a.config,scope:a.scope,cache_stats:a.cache_stats,inference:a.inference});
    el('ndProvenance').textContent = JSON.stringify({...provenance(run),baseline:baseline && provenance(baseline)},null,2);
    if (openEnglish) {
      el('ndCoverage').hidden = false;
      el('ndCoverage').append(comparison(),meta('Full import · Coverage includes uncertain targets. These counts do not measure accuracy. Open the review queue to inspect status and evidence for any post. ' +
        (openModel ? 'Check evaluative or contextual interpretations against the original wording.' : 'The experimental rules skip frame extraction.')));
      el('ndOverviewTab').textContent = 'Targets and claims';
      el('ndCompareTab').textContent = 'Compare positions';
      el('ndCompareTitle').textContent = 'Positions on the same target';
      el('ndCompareLabel').textContent = 'Shared target';
      el('ndTargets').hidden = false;
      el('ndTarget').onchange = () => { selectedTarget = el('ndTarget').value; drawTargets(); };
    }
    globalThis.ObservatoryNarrativeDesk = {
      getReview: () => validReview ? JSON.parse(JSON.stringify(envelope())) : null,
      previewReview(session) {
        return envelope(mergeHistories(events, validateSession(session)));
      },
      restoreReview(session) {
        persist(mergeHistories(events, validateSession(session)), 'Restored compatible narrative history.');
        draw();
      },
      openGroup(id) {
        if (!groups.has(id)) return false;
        for (const field of el('ndFilterFields').querySelectorAll('input,select')) field.value = '';
        groupId = id;
        switchView('Overview');
        el('ndGroupDetail').scrollIntoView({block:'start'}); return true;
      },
      openPost(id) {
        if (!records.has(id)) return false;
        for (const f of el('ndFilterFields').querySelectorAll('input,select')) f.value = '';
        visible = run.records; choosePost(id);
        el('ndPostDetail').scrollIntoView({block:'start'}); return true;
      }
    };
    draw();
  } catch (error) {
    el('ndContent').hidden = true;
    say('Narrative analysis could not be opened. ' + error.message,true);
  }
}
