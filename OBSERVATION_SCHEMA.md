# Optional observation inputs

The account workspace accepts UTF-8 JSONL or CSV files containing five observation kinds. Posts-only reports use the same account workflow. One row represents one supplied observation. Different files can be combined. The machine-readable import format is `account-observations/1`.

## Common fields and identity

| Field | Contract |
| --- | --- |
| `kind` | One of the five names below. Use lowercase as shown. |
| `id` | Required source observation ID. Unique across kinds within its namespace. |
| `namespace` | Optional source platform/dataset namespace. Defaults to the report’s import namespace. All entity references in one row belong to this namespace. |
| `observed_at` | Required measurement or collection time in ISO 8601 with an explicit UTC offset or Z. The normalized record uses UTC. |

Supply account, post, object, event and snapshot IDs as nonempty strings of at most 200 characters. A namespace can contain up to 80 characters. These are original source IDs. For example, the `post_id` in a post measurement refers to the original post’s `source_post_id`. Account joins use the pair of namespace and source account ID. Display names have no role in matching. Additional source columns stay in `raw`.

| Kind | Required additional fields | Optional information |
| --- | --- | --- |
| `follow` | `source_account_id`, `target_account_id`, `snapshot_id` | The source follows the target at this observation. Each direction needs its own record. |
| `list` | `account_id`, `direction` (`followers` or `following`), `snapshot_id`, `scope`, `coverage` | Coverage values are `complete`, `partial`, `unavailable`, and `unknown`. Complete applies only to the supplied collection scope. |
| `interaction` | `actor_id`, `action` (`like` or `repost`), `object_id` | `target_author_id`, `event_id`, `occurred_at`. For a repost, `source_post_id` explicitly identifies its publication in the post input. The object is the original item acted on. |
| `account_metric` | `account_id`, `metric` (`followers` or `following`), `definition` | `value` gives the observed cumulative account count. |
| `post_metric` | `post_id`, `metric` (`likes` or `reposts`), `definition` | `value` gives the cumulative measurement for this individual post. |

Use the same `definition` string only when the metric definition, collection scope and units are comparable. Counts are nonnegative integers, up to 9,007,199,254,740,991 for exact browser representation. JSON null, an absent field and an empty CSV value indicate missing. Zero indicates an observed zero. Observation dates identify when counts or edges were seen. An event time can precede or equal its collection time. Leave it absent if all that is known is collection time.

## Examples

```jsonl
{"kind":"list","id":"L1","account_id":"A","direction":"following","snapshot_id":"wave2","scope":"all public accounts on this platform","coverage":"complete","observed_at":"2026-05-08T12:00:00Z"}
{"kind":"follow","id":"F1","source_account_id":"A","target_account_id":"X","snapshot_id":"wave2","observed_at":"2026-05-08T12:00:00Z"}
{"kind":"interaction","id":"I1","event_id":"like-37","actor_id":"A","action":"like","object_id":"post-9","observed_at":"2026-05-08T12:00:00Z"}
{"kind":"interaction","id":"I2","actor_id":"A","action":"repost","source_post_id":"A-repost-1","object_id":"post-9","target_author_id":"X","occurred_at":"2026-05-07T13:30:00Z","observed_at":"2026-05-08T12:00:00Z"}
{"kind":"account_metric","id":"M1","account_id":"A","metric":"followers","definition":"platform public followers, version 1","value":14,"observed_at":"2026-05-08T12:00:00Z"}
{"kind":"post_metric","id":"M2","post_id":"post-9","metric":"likes","definition":"platform public likes, version 1","value":0,"observed_at":"2026-05-08T12:00:00Z"}
```

A declared complete list with no matching snapshot edges represents an explicitly observed empty list in its scope. Undeclared coverage defaults to unknown. A count alone supplies neither endpoints nor membership. Use a distinct snapshot ID for each collection time. This contract requires one common observation instant per namespace/snapshot ID. Nonaligned collections should be imported as separate snapshots. A list scope or definition can contain up to 1,000 characters.

## Validation and provenance

The importer retains file names, byte counts, SHA-256 source hashes, raw rows, row content hashes, and source line locations. Identical rows with the same namespaced observation ID collapse and retain every origin. Conflicting versions of an observation ID become ineligible, including valid versions that share the ID of a malformed row. Lists with incompatible declarations in a snapshot, conflicting values at an identical entity/metric/definition/measurement time, and incompatible actor/object/event facts under one explicit event or repost publication identity are flagged. Disagreement about a snapshot’s observation time invalidates that snapshot. All conflicting evidence remains in the import or quality issues. The same numeric value reported with two distinct definitions stays separate. Decreases at distinct observation times remain valid measurements.

Default input budgets are 20,000 scanned rows and 32 MiB across all observation files. `import_observations` accepts explicit `max_rows` and `max_source_bytes` bounds up to 100,000 rows and 128 MiB. Exceeding a budget stops the import without a partial result. A missing optional observation file and a supplied empty file have different source manifests. The observation fingerprint binds the schema, source file hashes, namespace default and import budgets.

## Engagement accounting

The cutoff defaults to the selected period end; without either an end or a cutoff the report uses the latest supplied observations. Known action times are placed within the selected inclusive period. A liked-item list with no event time appears in a separate observation-time context when its collection date falls in the period. Unknown times do not create event-time witnesses. The action table counts observed representations after exact-ID reconciliation. Reposts with the same actor, target, and time but no shared event/publication identifier remain separate and are marked as possible duplicates.

A repost publication and an explicit observation referring to its source post ID can represent a single action. Repeated observations of a platform event can also share an explicit event ID. The workspace checks actor, object, event time, and supplied author facts for consistency. Conflicting representations remain inspectable outside confirmed action totals. These joins use the original namespace and identifiers throughout.

Received engagement is computed only for source posts published in the selected period. A post/metric/definition contributes the value at its most recent collection through the cutoff. Null or conflicting latest measurements stay unresolved. Measurements preceding a post’s publication are excluded and counted. The export preserves distinct dated readings, post age at measurement, the first and latest values and their net change. Metric distributions report their measured-post denominator and how many period posts lack a value. Actor-level incoming actions appear separately and never increase the measured totals. Definitions, age and collection coverage can differ across posts or accounts.

An account-count series includes available measurements in the period through the cutoff, plus its most recent pre-start baseline when available. A baseline carries its date and `before_period` flag. A change requires two compatible, numerically observed readings. Measured declines remain negative. These totals do not identify individual follows or unfollows.

## Independent account layers

The shared Node/browser API is `AccountLayers.run(bundle, history, options)`. Directory search and table pagination leave the analytical population fixed. All layers use deterministic, thresholded positive edges. In each similarity layer, linked components receive hard memberships; isolates remain unassigned. Component labels cite a shared feature of a representative direct edge. Two members can be linked by a path and lack a direct edge. Direct follow connections retain direction and receive no cluster assignment.

| Layer | Input and normalization | Supporting records |
| --- | --- | --- |
| Content | Distinct Unicode-normalized, lowercased source word types partitioned by supplied language, source-grounded topics (weight 4), and recurring claim-group assignments (weight 2). Words of one character and a small English function-word list are omitted. Weighted set Jaccard uses the same selected-period feature basis for every eligible account. | Original publication IDs for each shared feature. The annotation basis (predicted/reviewed) governs recurring assignments. Opposing speakers can share a topical cluster. |
| Sharing | Select specific object, URL domain, reposted author, or liked object. A namespaced repost target is distinct from a shared URL. Domains use the importer’s single canonical shared URL. The source permalink is a separate provenance field. | Post/action IDs, posting or collection times, and named objects. Directed reposting of an author is preserved in performed actions. Similarity joins separate actors who reposted the same author. Likes include observation-time context for collected lists; the diagnostics disclose the number with unknown event time. |
| Timing | Compare exact shared URLs and namespaced repost objects with known event times. Each qualifying distinct object supplies one nearest event pair. The primary count is the number of distinct qualifying objects. The score divides it by the smaller account’s distinct object count. | Both event times, delay in seconds, publication/observation IDs, and object key. Long runs of reposts of one notice count once. Simultaneous appearances have zero gap. Matching posting hours on different objects supplies no evidence. |
| Direct follows | One oriented edge per distinct endpoint pair in one observed snapshot. The reverse must be independently present for reciprocity. | Every matched source observation ID, its snapshot and collection time. Endpoints without posts remain boundary nodes. |
| Shared following / shared followers | In the same snapshot and declared scope, intersect outgoing or incoming neighbor sets, respectively. Unweighted Jaccard is intersection size divided by union size. Show each contributing neighbor and both list sizes. | Per-list status and each shared neighbor’s direct observation IDs. Complete and partial lists can be compared with disclosure. Empty, unavailable and unknown lists return an undefined score. A disjoint pair of sufficiently observed nonempty lists has score zero. |

For content and sharing, each eligible feature receives a rarity multiplier of `1 + log((N + 1) / (df + 1))`, where N is the eligible account count and df counts accounts containing that feature. For a pair, sum the shared feature weights and divide by the sum over the union. Repetition within an account does not increase an object’s weight. Popular features remain descriptive and their account frequencies are available for inspection. Follower data never enters a behavioral representation, candidate set or membership key. Summary prose also supplies no analytical features.

The defaults are minimum support 1, minimum similarity 0.25, minimum timing events 2 and maximum gap 300 seconds. Support counts distinct source publication/action records with a feature; neighbor projections use distinct observed neighbors. Timing requires data with at least second precision. An explicit `occurred_at_precision` on an interaction takes precedence over the input timestamp spelling. Unknown, day, hour and minute precision are excluded. Unknown event times never become timing witnesses. The gap comparison is inclusive and retains microsecond distinctions. For reposts with a known original object, timing uses that object once even when the publication also contains a URL. This distinct-object definition has its own contract; the historical matching and reference analyses are unchanged.

Snapshots are keyed by the pair of namespace and collection ID. The default displays the latest eligible snapshot through the cutoff; the selector can choose another eligible snapshot. Historical snapshots are never unioned. The pair API `AccountLayers.overlap(bundle, history, sourceKey, targetKey, options)` returns coverage, raw intersection, set sizes and a score for the selected projection. Partial coverage and ubiquitous neighbors can distort overlap. Neither network degree in the imported subgraph nor follower counts measure exposure.

The inverted feature index considers only candidate pairs with a shared feature. Per-run guards allow 150,000 feature-to-record references, 250,000 same-feature pair updates and timing cursor advances combined, and 180,000 exported witness references. Crossing a guard returns an explicit limited result without partial edges. Popular-feature diagnostics show up to eight features; the analytical export contains all qualifying edges and contributing references within bounds. The graph and edge table have separate display limits. Derived IDs bind the period, source revision, layer/configuration, applicable annotation or observation inputs, and snapshot. A different ID marks a different analytical run.
