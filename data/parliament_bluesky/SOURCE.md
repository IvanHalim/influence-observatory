# UK Parliament notices on Bluesky and Mastodon

This static sample follows parliamentary business and the publication of Commons Library research. It covers 1–11 December 2026 UTC. The six platform accounts published 246 original or reply records in the selection. Three in-scope reposts bring the publication table to 249 rows. The source services returned the underlying records on 12 December 2026, between 02:07:42 and 02:08:37 UTC.

| Account | Platform | Publications in this sample |
| --- | --- | ---: |
| House of Commons | Bluesky | 63 |
| House of Lords | Bluesky | 13 |
| UK Parliament | Bluesky | 6 |
| House of Commons Committees | Bluesky | 13 |
| Second Reading, the Commons Library publication bot | Bluesky | 77 |
| Commons Library publication bot | Mastodon | 77 |

The two Library profiles describe themselves as unofficial bots announcing new research. Parliament’s list of bots links both feeds. The other four profiles use handles under Parliament’s domain. The actor table in [source.json](source.json) records handles, DIDs, profile URLs and the Mastodon numeric account ID. [Parliamentary bots](https://ukparliament.github.io/ontologies/meta/bots/) · [Library feeds](https://api.parliament.uk/library-feeds/) · [Commons committees’ directory](https://www.parliament.uk/get-involved/committees/select-committee-social-media/)

## A record you can verify

On 1 December the two bot accounts linked to the same briefing on the European Partnership Bill. The Bluesky post carries a publication time of 15:01:11 UTC and the Mastodon post carries 15:01:17.951 UTC. The 6.951-second interval illustrates how a single publication sent to two platforms can appear in the timing analysis. All 77 distinct briefing URLs appear once on each bot during this sample. For 57 of the URLs the timestamps fall within 60 seconds of one another. [Briefing](https://commonslibrary.parliament.uk/research-briefings/cbp-12329/) · [Bluesky notice](https://bsky.app/profile/commonslibrary.bsky.social/post/3n3mja2mx4d2k) · [Mastodon notice](https://mastodon.me.uk/@commonslibrary/117711652647698722)

The UK Parliament account also reposted the Commons announcement of Prime Minister’s Questions on 2 and 9 December. Its Bluesky repository contains a separate repost URI, target URI and creation time for each action. The third included action was a House of Lords repost of UK Parliament’s parliamentary summit announcement on 4 December. [2 December announcement](https://bsky.app/profile/houseofcommons.parliament.uk/post/3n3oo4ekaw22h) · [9 December announcement](https://bsky.app/profile/houseofcommons.parliament.uk/post/3n4abmcfnrk2d) · [Summit announcement](https://bsky.app/profile/ukparliament.parliament.uk/post/3n3u5ibvqgs2t)

## Selection and normalization

- **Publication window.** Include source timestamps from 00:00 UTC on 1 December up to, and excluding, 00:00 UTC on 12 December. On Bluesky inspect the 100 most recent entries in each account’s author feed at capture. Every page reaches before the start date. Retain the account’s own authored posts and replies. Handle reposts separately using repository records. On Mastodon inspect two pages of 40 public statuses from the Library account, requesting that boosts be excluded. The second page reaches 30 November.
- **Selection within the window.** Retain all returned, in-window authored records from both chambers and both Library accounts. For UK Parliament retain the four records about the Fifth Parliamentary Summit of the International Crimea Platform. For Commons Committees retain 13 specific public inquiry and evidence notices. The record keys for both fixed editorial selections are in [provenance.json](provenance.json). Neither selection represents that body’s total output. Replies may point beyond the sample.
- **Text and links.** Bluesky publication rows preserve source text, including truncated link display text. Mastodon rows decode HTML entities and strip markup from status content. The separate URL field uses the first explicit Bluesky link facet, falling back to the external embed’s URI, or the Mastodon anchor destination. The additional shared URLs field preserves multiple destinations when present. The post permalink is a separate field. All photos, individual reactions, link card descriptions and embedded third-party material are omitted. The importer can resolve a reply’s parent if its URI also appears in this sample.
- **Identifiers and time.** Bluesky source post IDs are AT URIs. The content identifier (CID) identifies the version returned by the service. Mastodon source post IDs are ActivityPub status URIs with the local status ID also retained. Each platform has its own namespace. The timestamp comes from the source record, and its precision follows the supplied representation. Publication time describes what the platform reports about a record’s creation. It does not measure delivery time to an audience.
- **Reposts.** Inspect one repository page of up to 100 records in each Bluesky account’s public like and repost collections. Include in-window actions whose target URI and target CID match a selected authored record. Every included repost has a publication row and an interaction row joined by the repost AT URI. The displayed repost text is the target author’s text. The source URL on a repost opens the repository’s record endpoint. Subsequent pages, removed records and actions involving targets outside the selected sample are outside coverage. All retrieved actor-created like records predated the window.
- **Metrics.** For each of the 246 original and reply records, retain the service’s incoming like and repost counts at the time of its feed response. Bluesky supplies likeCount and repostCount. Mastodon supplies favourites_count and reblogs_count from the hosting instance. Federation can limit the counts visible to an instance. Capture follower and following counts from one profile response per account. These measurements provide a snapshot for each entity. They do not establish a trend or identify the individual accounts contributing to a total.
- **Follow lists.** For each of the five Bluesky accounts, the public outgoing list response returned its final page. Retain the nine edges between members of this five-account group. The incoming list for a member is determined by reversing the retained outgoing edges of the group. Both directions are complete only within the named Bluesky group. Use the last follow response time, 02:07:48 UTC, as the group snapshot timestamp, with the component response times and hashes in provenance. Following dates and the historical graph on the date of a post are unknown. Mastodon follow lists were not collected.

## Files and audit trail

| File | Contents |
| --- | --- |
| [posts.jsonl](posts.jsonl) | Source IDs, timestamps, text, shared URL, source URL, receipt keys and repost or reply references. |
| [observations.jsonl](observations.jsonl) | 492 post counts, 12 account counts, 9 directed follows, 10 list-coverage declarations and 3 repost interactions. |
| [source.json](source.json) | Dataset card, account mappings, summary counts, UTC boundaries and SHA-256 hashes of the two imports and provenance manifest. |
| [provenance.json](provenance.json) | Exact request URLs, server response dates, response-body SHA-256 hashes and curated Bluesky record keys. |

The two JSONL files are the frozen analytical inputs. Their hashes can be verified locally with `shasum -a 256 posts.jsonl observations.jsonl provenance.json` from this folder. Each receipt key points to the response used for that row. An incoming coverage declaration lists all five contributing outgoing receipts. The live APIs can return different data later as posts, counters, account handles and relationships change. Complete network responses contain records outside the selected scope and are excluded from this release.

Contains Parliamentary information licensed under the Open Parliament Licence v3.0. This applies to the parliamentary material. The sample contains publicly reported platform metadata and excludes third-party media. [Parliamentary copyright](https://www.parliament.uk/site-information/copyright-parliament/) · [Open Parliament Licence v3.0](https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/)
