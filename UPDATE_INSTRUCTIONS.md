# Apply the v0.6.2 source ZIP

1. Extract the archive into a temporary directory.
2. Copy the contents of `influence-observatory/` into your existing checkout, including `.gitignore` and `.gitattributes`. Keep your existing `.git` directory, local environments, model weights and private data.
3. Open [the UK Parliament workspace](UK_Parliament_Observatory.html) in a browser to explore six public accounts on Bluesky and Mastodon. The [case study](UK_PARLIAMENT_CASE_STUDY.md) walks through the three desks with real records. The [workspace guide](Workspace_Guide.html) also covers the [fictional account workspace](Account_Observatory.html).
4. If you use a local Python environment, reinstall with `python -m pip install -e ".[notebook,dev]"` from the project directory. Run `python -m unittest discover -s tests -v` for the Python checks.
5. To rebuild the parliamentary report, run `python tools/build_parliament_case.py --out outputs/UK_Parliament_Observatory.html`. The builder reads the included snapshot. The [dataset guide](data/parliament_bluesky/SOURCE.md) documents the six accounts, source dates, collection limits and file hashes.
6. To verify a downloaded ZIP, run `python tools/validate_release.py /path/to/Influence_Observatory_v0.6.2.zip`. This checks the archive, hashes and clean offline rebuilds of the two account workspaces. Add `--tests` for Python tests and `--browser` for Chromium checks if your browser validation environment is configured.

The ZIP includes five offline reports, the workspace guide, four executed notebooks and their source material. The [real-world data guide](REAL_WORLD_DATA.md) describes the separate Honduras extract. The [manifest](MANIFEST.json) records the bytes and SHA-256 digest of each distributed file except the manifest itself.
