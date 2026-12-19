# Explore UK Parliament across two platforms

Open [UK_Parliament_Observatory.html](../reports/UK_Parliament_Observatory.html) in a browser. The single offline file includes all three workspaces. **Explore the Parliament records** opens specific posts, comparisons and review screens. Only opening an external source link requires internet access.

The snapshot covers **249 publications from six accounts on 1–11 December 2026 UTC**. It includes both chambers, UK Parliament, Commons committees and two unofficial Commons Library announcement feeds. The central Parliament and committee posts are editorial selections. All 77 Library publication URLs occur on both platforms. The underlying records, selection rules and capture receipts are included. [Source guide](../data/parliament_bluesky/SOURCE.md) · [Parliament’s directory of publication bots](https://ukparliament.github.io/ontologies/meta/bots/)

## Account Observatory

1. Choose **Compare chamber histories**. The Commons has 63 publications in the sample and the Lords has 13. Open a date or post to see what contributes to a difference between their histories.
2. Choose **Inspect Parliament’s engagement**. Under **Performed actions**, find the central account’s two reposts of Commons announcements of Prime Minister’s Questions, on 2 and 9 December. Under received engagement, inspect a post’s likes and repost totals. These counters were read on 12 December. If you set an earlier publication end date, enter **12 December 2026** in **Measurements as of (UTC)** to bring that snapshot into scope. [2 December announcement](https://bsky.app/profile/houseofcommons.parliament.uk/post/3n3oo4ekaw22h) · [9 December announcement](https://bsky.app/profile/houseofcommons.parliament.uk/post/3n4abmcfnrk2d)
3. Open **Groups and networks** with **Full history**. The direct-follow layer has nine observed links within the five Bluesky accounts. In the shared-following view, Commons Committees and the Commons follow two of the same accounts out of three distinct neighbors combined. Inspect the listed neighbors to reproduce the overlap of two thirds. The Mastodon account has publication and engagement evidence but no follow snapshot. [Observation coverage](../data/parliament_bluesky/SOURCE.md)
4. With UK Parliament selected, open **Experimental comparisons**. The six comparison rows for the summit are marked **Insufficient context**. Inspect the speakers and dates before recording a judgment. This snapshot supplies no verified contradiction.

## Narrative Observatory

| Choose in the tour | What to inspect |
| --- | --- |
| **Read the two agenda notices** | On 1 and 7 December, the Lords listed the Courts and Tribunals Bill. The procedural reading identifies a scheduled item. Open the dated sources to see what else was on each agenda. [1 December](https://bsky.app/profile/houseoflords.parliament.uk/post/3n3lw3cpi4m2a) · [7 December](https://bsky.app/profile/houseoflords.parliament.uk/post/3n433gkjodw2h) |
| **Inspect problem and remedy** | Inspect the committee account’s description of a complex early years system, the Education Committee’s finding about variation in access, and the call for consistent, accessible provision. The speaker and exact passage are attached to each reading. [Committee post](https://bsky.app/profile/hoccommittees.parliament.uk/post/3n3p3gdea3k2f) |
| **Compare the AI notices** | One notice announces tomorrow’s session and the other announces its start. Both describe scrutiny of the potential risks of increasingly capable AI. The curated candidate narrative links that recurring concern and preserves each notice’s timing. [Advance notice](https://bsky.app/profile/hoccommittees.parliament.uk/post/3n3mcho57zs2y) · [Session notice](https://bsky.app/profile/hoccommittees.parliament.uk/post/3n3ohkm3pw62l) |

The case has **36 source-linked claims across 24 posts**, five recurring bill or briefing groups and one curated candidate narrative. Seventeen posts matched procedural rules. Seven committee and summit posts have curated readings checked against their exact source texts. For example, UK Parliament used first-person wording before the summit and later reported a position held by delegates. The other 225 posts have no assigned claim. [First-person statement](https://bsky.app/profile/ukparliament.parliament.uk/post/3n3u5icpve22t) · [Report about delegates](https://bsky.app/profile/ukparliament.parliament.uk/post/3n46da2sqm223)

Open a source in the review queue to record an alternative reading or mark it reviewed. Select **Apply reviewer decisions** in the Account workspace to see the effect on its profile. **Export review history** in the Narrative workspace and **Export account reviews** in the Account workspace save the two review histories separately.

## Influence Observatory

Choose **Inspect the shared briefing**. The two Library feeds linked the European Partnership Bill briefing on 1 December at **15:01:11.000 UTC** on Bluesky and **15:01:17.951 UTC** on Mastodon. These are the platform timestamps. The linked Library page displays a publication date of 3 December. The shortcut sets **Shared links** and a **one-minute** gap. The two feeds shared 57 distinct publication URLs within that interval. Their stated function of announcing the same research explains why these matches recur. [Bluesky post](https://bsky.app/profile/commonslibrary.bsky.social/post/3n3mja2mx4d2k) · [Mastodon post](https://mastodon.me.uk/@commonslibrary/117711652647698722) · [Briefing](https://commonslibrary.parliament.uk/research-briefings/cbp-12329/)

Choose **Explore near matches** to set Jaccard word overlap to **45 ≤ score < 100**, a seven-day gap and at least one matching event. The Library pair now has **49 distinct matched events**. Some matches pair different publications with similar titles or shared URL words. Compare titles and destinations before counting them as the same story. Check **Include maximum score** to bring perfect word-overlap matches back. **Export selected pairs** saves the current settings and evidence IDs.

To compare meaning as well as words, switch **Similarity method** to **Semantic · local embeddings**. The report includes a pinned MiniLM model’s scores for the saved posts. Compare a semantic match with **TF–IDF** or **Jaccard**, and read both passages for differences in speaker, topic and wording. The three scores have different definitions. [Model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/blob/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/README.md)

For a worked example, set the semantic minimum to **78**, keep the maximum exclusive at **100**, and use the seven-day gap. Select the Bluesky Library feed and the House of Commons. The Library’s 1 December briefing title and the Commons’ 7 December invitation to read about the European Partnership Bill score **78.72** semantically. Their Jaccard word overlap is **25**, below this report’s export floor of 30. The sources refer to the same bill and link to different destinations. [Library announcement](https://bsky.app/profile/commonslibrary.bsky.social/post/3n3mja2mx4d2k) · [Commons post](https://bsky.app/profile/houseofcommons.parliament.uk/post/3n43f5qck4s2e)

Open **Experiment** to inspect the two seeded, 19-shuffle reference runs. Their labels give the fixed settings. The score and timing controls elsewhere in the report change the interactive graph independently. The references describe this six-account sample. A single capture of follows and counters cannot measure audience change or establish who influenced whom.

## Rebuild from the frozen inputs

From the checkout or extracted release, run this with Python 3.10 or newer. The default output is the ready-to-open HTML at the project root. Use the optional JSON output to inspect all posts, annotations, observation timestamps, model provenance and comparison evidence.

```sh
python tools/build_parliament_case.py --out outputs/parliament/UK_Parliament_Observatory.html --json outputs/parliament/report.json
```

The offline builder verifies the source hashes and looks up the saved 384-dimensional vectors by normalized post text. The [optional encoding script](../tools/encode_parliament_case.py) records how to regenerate them with the pinned model files. The HTML and the normal rebuild both work without installing a model.

Contains Parliamentary information licensed under the Open Parliament Licence v3.0. [Open Parliament Licence](https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/)
