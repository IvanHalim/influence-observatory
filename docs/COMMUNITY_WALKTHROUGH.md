# Who said the park should close?

Open [Community Observatory](../reports/Community_Observatory.html) locally in Chrome. Everything in the harbour study is fictional. The report embeds the evidence and four explicit teaching assignments. No server or model is required.

## Follow the five weeks

1. Expand **Inspect capabilities**. The archive has 89 post rows, one exact duplicate, 88 retained publications and 87 eligible for chronological analysis. One post lacks a usable time. The observation file has five rows and four distinct observations. The measurement of nine reposts supplies a count. It gives no list of actors. Two platforms each use ID A. The two account histories stay separate.
2. In **Communities**, pick **W1 G1**. Open **Supported edges and matched passages**. A, B, C and D share at least two distinct normalized messages within an hour per pair. All eight town accounts repeated a weather bulletin. That alone is one event. Try a minimum of one under **Study settings**, then reset. A graph can change substantially with one defensible threshold choice.
3. Follow **Next** from W1 G1. In week two, AB and CD each retain half the parent membership and all their own members, giving Jaccard 0.5 in both cases. They merge in week three. EF and GH continue separately. Choose week four and inspect the declared outage. The next appearances of EF and GH follow an empty window. No observations establish whether those groups persisted through it.
4. Select **Claims**, **All groups and isolates**, then **Close the park**. The four linked posts come from four of nine observed accounts. A supports closure on May 3. E backs it on May 9 and explicitly replies to A. G opposes it on May 17. On May 18 C quotes A. Use **Left** and **Right** to compare wording, then **Source** to inspect the relation and clock values. An earlier appearance is the first observed in the selected record. Only the supplied relation establishes a reply or quote. Neither timing nor a reply establishes persuasion.
5. Switch to **Predicted** to inspect the original candidates, including uncertain attribution. Return to **Reviewed**. Pick **All readings** and inspect a passage before using **Link a proposition**. Use the same statement only after checking equivalence. The park renovation in `town:park-5` is a different remedy and gets no civic reading. The narrative desk below supports selecting source text and adding a manual stance. **Edit or remove link** preserves earlier decisions in history.
6. Use **Review passage** to correct the speaker, target or stance. The affected link goes stale. Recheck the passage before linking it again. A bookmark or note leaves the analysis unchanged. The original civic run analyzed four eligible posts, abstained on 81 and skipped two for language. Coverage of the four selected readings reflects the supplied teaching decisions. It cannot validate extraction accuracy.
7. In **Reference**, compare eight qualifying account pairs over the entire import to means of 13.63 under the contextual shuffle and 13.05 under the broad shuffle. Both use 19 draws. The reference pools all dates and rematches distinct events. Adding the per-week edge counts would give a different statistic. Browser selections leave this fixed experiment intact. See [what these differences can mean](REFERENCE_EVALUATION.md).

## Save and replay

Use **Export study** for the full study scope, settings, historical decisions, underlying import, occurrences and fixed reference. Treat the file as sensitive. **Restore** checks the run, recomputes against the local source and merges compatible histories. Divergent decisions for the same item require review. Removing a link on purpose is a newer decision. Restoring an older history keeps the newer compatible decision. For an untouched walkthrough use a fresh browser profile. Separate account notes and bookmarks use the existing [account review workflow](WORKFLOWS.md#review-and-restore).

These commands rebuild the prelinked lesson and the [saved results](../benchmarks/harbour_study.json). Node 18+ is needed for `--study` and command-line replay. Omit that option to generate just the offline report with Python.

```sh
python3 tools/build_community_case.py --out outputs/harbour.html --json outputs/harbour.json --study outputs/harbour_study.json
node influence_observatory/community_export.js outputs/harbour.json > outputs/analysis.json
node influence_observatory/community_export.js outputs/harbour.json community-evidence.json > outputs/restored.json
```

For the last command, supply the path to the downloaded export. To try new analytical settings, pass a separate JSON file such as `{"settings":{"days":14,"minimum":3,"basis":"predicted"}}` as the second argument. Only compatible tagged evidence can reproduce a saved revision. The [executed lesson](../notebooks/Communities_Claims_and_Context.ipynb) steps through witnesses, lineage, corrections and sparse reference failures.

## Start from your own evidence

Run the [dataset checks](DATASET_CONTRACT.md) first. Inspect `outputs/check_data/capabilities.json`, `quality.json` and the row issues in `import.json`. Rebuild without `--validate-only` for an interactive report. A plain import starts with **no** teaching assignments. The second example fixes an alternative experiment before inspecting its result.

```sh
python3 -m influence_observatory --bundle data/community_demo/manifest.json --validate-only --out outputs/check.html
python3 -m influence_observatory --bundle data/community_demo/manifest.json --snapshot-days 7 --community-method normalized --community-min-events 3 --community-gap 1800 --permutations 19 --seed 17 --out outputs/study.html
```

For an existing CSV or JSONL use `--input posts.csv --communities` in place of the bundle. If a file comes from a single known platform, supply its actual `--namespace`. To change the full-import reference period use inclusive ISO `--start` and `--end` timestamps with offsets. Select only methods you need with `--methods normalized url` and include the chosen community method. Imports default to 31 draws per family in community mode. Use `--skip-references` to skip both or `--skip-narrative` for sharing only. The separate historic experiment below the desks uses its own statistic. See [matching rules and limits](COMMUNITY_METHODS.md).

## Parliamentary notices

This [documented public sample](../data/parliament_bluesky/SOURCE.md) was selected because two publication bots provide an inspectable alternative explanation for rapid repeated links. The [source notices](DATA_CARD.md#source-notices) and original links apply. Replay uses the ordinary JSONL account importer with the existing parliamentary profile and primary URL method.

```sh
python3 tools/build_community_case.py --parliament --out outputs/parliament.html --json outputs/parliament.json --study outputs/parliament_study.json
```

The [recorded analysis](../benchmarks/parliament_study.json) covers 249 publications from six accounts, December 1–11, 2026 UTC. Seven-day windows contain 153 and 96 posts. Each has one two-member component comprising the Commons Library bots on Bluesky and Mastodon. The two profiles remain distinct. Inspect 46 matched briefing URLs in the first window and 31 in the second. Pooling the full period gives two qualifying account pairs. A second pair can reach the two-event minimum across weeks.

The full-period reference has only 22 movable posts in three contextual strata. Its mean is 1.05 qualifying pairs versus 8.05 under the legacy comparison. The broad shuffle can move a bot announcement onto another platform. Neither simulation represents the editorial process. The sample is a selected archive with incomplete language and thread context, collected later. It gives no population coverage guarantee. The profile includes curated parliamentary readings. No proposition links or new manual reviews were supplied here. The case has no independent detection labels.
