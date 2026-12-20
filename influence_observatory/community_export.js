/* Replay the HTML workspace's analytical settings and reviews without a DOM. */
'use strict';
const fs = require('node:fs');
const study = require('./communities.js');
const read = path => JSON.parse(fs.readFileSync(path,'utf8'));
try {
  if (process.argv.length < 3 || process.argv.length > 4)
    throw Error('Usage: node community_export.js REPORT.json [QUERY.json]');
  const report = read(process.argv[2]);
  const query = process.argv[3] ? read(process.argv[3]) : {};
  if (!report.community) throw Error('Rebuild with --communities or --bundle.');
  if (!query || typeof query!=='object' || Array.isArray(query) ||
      (Object.hasOwn(query,'format') ? query.format!=='influence-observatory/community-evidence/1' || !query.settings || !query.links :
       Object.keys(query).some(k=>!['settings','links','review'].includes(k))))
    throw Error('Supply a community evidence export or a query with settings, links and/or review.');
  const result = study.analyze(report,query.settings ?? {},query.review ?? null,
                               query.links ?? report.community.links ?? null);
  if (query.format && result.run_id!==query.analysis?.run_id)
    throw Error('Study revision, settings or source changed. Reassessment required.');
  process.stdout.write(JSON.stringify(result)+'\n');
} catch (error) {
  console.error(error.message);
  process.exitCode = 2;
}
