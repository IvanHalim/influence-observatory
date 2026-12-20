# Apply the v0.7.1 source ZIP

1. Extract `Influence_Observatory_v0.7.1.zip` into a new folder. The project root is `influence-observatory/`. Preserve your existing checkout, environments, private inputs, checkpoints, reports and portable review histories. Compare local changes before merging files, including hidden configuration files.
2. Follow the [quick start](../README.md#quick-start) from the new source root. In the activated [environment](SETUP.md) use `influence-observatory analyze` and choose **Try an example**. Compare with the [desktop screenshot](images/overview-desktop.png). The [workspace guide](../reports/Workspace_Guide.html) covers the advanced examples.
3. Keep old English grammar reviews with their old reports. For a new review use [the current comparison](../reports/Open_Narrative_Observatory.html) with [its example correction](../data/open_case/example_review_066.json). Civic and model identities have not changed. The installation version alone does not invalidate compatible histories.
4. From the extracted root run `python3 tools/validate_release.py /path/to/Influence_Observatory_v0.7.1.zip`. This checks the [manifest](../MANIFEST.json), historical evidence, source hashes and five offline rebuilds. The manifest excludes itself. For the additional `--tests`, `--browser` or `--packages dist` options, see [development checks](../CONTRIBUTING.md).

Keep community exports with their matching source reports. [Restore instructions](COMMUNITY_WALKTHROUGH.md#save-and-replay) cover evidence compatibility and review history.

The [documentation index](README.md) covers eight self-contained examples, the guide, six lessons and the historical protocols. Keep third-party [source notices](DATA_CARD.md#source-notices) with those materials.
