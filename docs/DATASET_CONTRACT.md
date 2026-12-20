# Dataset interchange and the Social Confluence bridge

Run from the repository root. Both imports below work offline. The first uses the checked-in consumer example. The second expects files exported separately by Social Confluence.

```sh
python -m influence_observatory --bundle data/community_demo/manifest.json --out outputs/harbour.html
python -m influence_observatory --bundle exports/export_manifest.json --out outputs/bridge.html
```

Add `--validate-only` to inspect `*_data/capabilities.json`, `quality.json`, `import.json`, `observations.json` and the analytical `posts.csv` before building a report. Keep these results private for sensitive datasets. They can include original text, references and rejected rows. Ordinary `--input posts.csv --communities` and `--input posts.jsonl --communities` retain the existing mappings and also produce capabilities. `--csv` still accepts strict five-column input.

## What works with the current producer

[Social Confluence at 2d5f6c8](https://github.com/IvanHalim/social-confluence/blob/2d5f6c8027417a2017f101685eee083a3ae3ed64/social_confluence/analytics.py) writes `observatory_posts.csv` beside `export_manifest.json`. The columns in order are `post_id,account_id,timestamp,text,url`. The exporter omits deleted and conflicted rows, skips missing authors, empty or oversized content, caps output at 10,000 rows and selects the lexicographically first canonical URL. Very long IDs may already be replaced by producer digests. The sidecar reports skipped counts, rows with multiple links and export policies. It supplies neither a source digest nor a collection completeness guarantee.

Use `--bundle export_manifest.json` to check the header and row count, retain that sidecar and split each pair of platform-prefixed IDs at its first colon. The original CSV fields remain in `raw`. Digests computed on receipt support replay. They cannot authenticate an earlier transfer. Direct CSV imports retain prefixed strings but lack the sidecar and explicit platform projection.

**Verified synthetic export.** [Saved results](../benchmarks/producer_07.json) cover the pinned producer's built-in demo in fresh SQLite storage. All three consumer paths agreed on 53 post IDs across 16 platform accounts. The CLI and API capability reports matched. The Node replay covered four windows and no claim occurrences. All 53 lacked language metadata. Text sharing, dated histories and primary URL comparisons remain usable. Civic extraction and contextual exchanges need additional evidence. No live collection was performed.

To repeat, use a Python environment with the producer's dependencies, a local checkout containing the pinned commit, Git and tar. Node 18+ enables the replay check.

```sh
python tools/check_social_export.py ../social-confluence
```

The script reads a Git archive into temporary storage, runs only the producer's synthetic demo and export, then checks the resulting files. The optional producer Parquet contains more columns, including permalink, all links, last seen and counters. Observatory does not import it directly. The rich format below is implemented and tested on the consumer side. The pinned producer does not emit it.

## Rich manifest, version `observatory-dataset/1`

Use the complete [example manifest](../data/community_demo/manifest.json) and [post records](../data/community_demo/posts.jsonl) as templates. This interchange version is independent of the application and import-result versions. Write UTF-8 JSON and one UTF-8 JSON object per nonblank JSONL line. Use exact bytes when computing hashes, including line endings.

| Manifest key | Type and meaning |
| --- | --- |
| `schema_version`, `dataset_id` | Required literal `observatory-dataset/1` and stable nonempty source identity, up to 200 characters. |
| `files.posts`, `files.observations` | Posts required, observations optional. Each object contains `path` relative to the manifest directory, `bytes` as an integer and `sha256` as lowercase hexadecimal. Use distinct local `.jsonl` files. Absolute paths, URLs, symlinks, backslashes and dot segments are rejected. |
| `producer`, `query`, `provenance`, `redistribution` | Producer object with `name` and `version` strings. Separate text fields describe scope, origin and applicable sharing restrictions. Supply null for unknowns. Never include credentials. Unknown redistribution terms give no assurance that sharing is permitted. |
| `period`, `gaps` | Declared publication scope with inclusive `start` and `end`. Either can be null. Each gap in the array must supply both bounds and a text `reason`. All times use ISO 8601 with Z or a UTC offset. |
| `completeness`, `exclusions` | Producer declaration of `partial`, `complete` within stated scope, or `unknown` by default. A known gap contradicts complete coverage. List omitted populations and skip reasons as strings. An empty list gives no assurance about unreported gaps. |

The consumer rejects unsupported versions, invalid manifest structure, integrity mismatches and unsafe file references. Maximum manifest size is 1 MiB. The dataset fingerprint binds source digests, manifest, observation fingerprint and selection settings. File references in posts and metadata are data only. The importer never requests them or executes source content.

## One row per publication

| Post field | Meaning |
| --- | --- |
| `platform_namespace`, `post_id`, `account_id` | Required namespace and source post ID. Account may be missing for review. Use strings with no surrounding whitespace. Namespace up to 80 characters without colons, combined `namespace:post_id` and account ID each up to 200. Join by platform and ID. Display names carry no identity information. |
| `text`, `links`, `source_url` | Original text up to 20,000 characters and ordered shared HTTP(S) URL strings up to 4,000 each. Provide text or a usable link. The source permalink is separate. The lexicographically first valid shared URL feeds existing single-URL analysis. Other links stay inspectable. No additional posts are created. |
| `timestamp`, `observed_at`, `collected_at` | Publication, observation of the item and collection into the archive, respectively. Explicit ISO 8601 offsets or null. Supply `timestamp_precision` where known. Only publication enters the community clock. Original timestamp literals remain in `raw`. |
| `language`, `display_name`, `post_type` | Optional source language string, display name and publication type such as `original`, `quote`, `reply` or `repost`. Missing language stays unknown. |
| `relations` | Array of objects. Each requires `type` from `reply`, `quote`, `repost`, and target `platform_namespace` and `post_id`. Source is the containing publication. Include `actor_id` in the source namespace and offset-bearing `action_at` only when independently supplied. A target may be outside the dataset. |
| `quoted_text`, `quoted_speaker`, `parent_text`, `parent_speaker` | Optional attributed excerpts. The first same-platform target of each type also populates legacy context references. A quotation alone supplies no author endorsement. |
| `status` | Defaults to `active`. Omit excluded content at source. A minimal tombstone can instead supply key and `deleted`, `suppressed` or `excluded`. Any inactive status suppresses all versions of that key and direct measurements or interactions on it. The consumer counts omissions. A missing item is never itself a tombstone. Producers must remove prohibited excerpts from other records. |

Use the separate [observation schema](OBSERVATION_SCHEMA.md) for dated follow/list snapshots, account/post measurements and explicit interactions. Bundles require a namespace on **every** observation. See [examples](../data/community_demo/observations.jsonl). The post metric of nine reposts is one reading. It supplies no actors or event times. A known repost publication has its own key and publication time. Its relation targets the original and can separately describe an evidenced action. Do not create repost publications or actions from counters or feed appearances.

For rich publications the account action table accepts a single same-platform repost relation with an explicit actor. A missing action time stays unknown, even if publication time is exact. Actor conflicts are disputed. Cross-platform or multiple repost targets stay in the source evidence. The legacy direct-input route keeps its historical repost-publication convention.

Publication filters `--start` and `--end` are inclusive. `--language` selects exact case-folded source values. Observation times retain their independent cutoff semantics. Defaults allow one million scanned post rows, 10,000 retained records, 20,000 observation rows and 32 MiB of observations. Exceeding a budget stops the import. Identical records collapse with all source locations retained. Conflicting selected post versions are excluded from analysis. Missing accounts or publication times remain review-only. Malformed rows enter quality issues. Invalid optional links, relations and auxiliary times are flagged and omitted from their analytical fields.

## Producer implementation checklist

1. Add a separate rich export over the reconciled serving scope. Apply suppression and conflict rules first. Emit source `platform`, `post_id`, `author_id`, `created_at`, `text`, `permalink`, `links` and `observed_at` as `platform_namespace`, `post_id`, `account_id`, `timestamp`, `text`, `source_url`, `links` and `observed_at`. Preserve source IDs consistently across files, with a documented stable alias policy if limits require it.
2. Export dated likes and repost readings only with their retained observation time, definition and stable measurement ID. Leave score and reply aggregates out of the supported metric kinds. Carry separate collection time, language, parent/quote evidence, explicit action history and follow snapshots only where retained. The pinned canonical model does not provide all these fields. Extending producer retention is a separate project.
3. Write the final JSONL bytes first. Compute sizes and SHA-256, then write the manifest with producer version, source query, periods, coverage declarations and publication restrictions. Reconcile admitted and omitted totals against the producer database. Validate the directory with `--bundle manifest.json --validate-only` before distribution.

## Reproduce the consumer example

```sh
python tools/build_community_fixture.py
python -m unittest discover -s tests -p test_bundle.py
```

The deterministic fictional example has 89 scanned rows, 88 retained publications and 87 eligible posts. Four distinct observations survive one duplicate. A declared outage covers the empty fourth week. [Expected memberships and synthetic sharing labels](../tests/fixtures/community_expected.json) are separate test inputs. The consumer never reads them. Reviewer annotations are separate from the source manifest and must be treated as supplied judgments.
