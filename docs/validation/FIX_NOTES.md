# Major audit fixes — Influence Observatory v0.3.0

Prepared 2 December 2026 for manual repository update. Base commit:
`b2eb14812efd3f6e2427ec15be8a1f2a264a1a1d`.

## Changes

**M1 — Source release contents.** The ZIP builder now uses an explicit, reviewed
`RELEASE_FILES` list instead of collecting every unignored file. Caches, model
weights, virtual environments, private exports and other unlisted files cannot
enter this archive, whether or not Git tracks them. Missing required source files
and symlinked source files/directories stop the build. The source ZIP and manifest
use LF-normalized UTF-8 bytes; repackaging an extracted ZIP does not require Git.
The ignore file also covers default cache/model paths. When adding new source
files, deliberately add them to the release list.

**M2 — Comparison limits.** The requested limit now reaches legacy evidence,
the observed reference calculations and every shuffled reference calculation,
as well as the new content analyses. Same-account candidates no longer consume
the legacy budget. Each collector invocation has its own budget; it is not a
combined report-wide allowance. Fixed references retain their documented windows,
so narrowing the export window does not narrow the reference experiment. Exceeding
the limit still fails explicitly without silently dropping evidence.

The notebook was regenerated from the corrected functions and executed again.
The source archive manifest was regenerated for this delivery, resolving the old
checksum mismatches as part of producing a consistent archive. The separate minor
finding about the CSV's missing minimum-event parameter is outside these two fixes
and remains unchanged. No UI, scoring definition or experimental threshold was changed.

## Validation

Validation details are recorded in `benchmarks/audit_fix_validation.json`.
All 64 automated tests passed in the working checkout and again from the extracted
source ZIP, including 14 new regression tests. All 52 notebook code cells passed
in both project and standalone modes; its 34 shared definitions match the source.
The 240 lightweight experiment configurations, reference randomizations and fixture
data reproduce the previous results. Wheel and source-distribution builds passed;
the installed wheel passed the demo and the audited 2,001-post CLI case.
The tests include the exact 2,001-post CLI failure from the audit, budget limits
inside both reference pipelines, and release-content checks with runtime files
present. The package-absent notebook environment is separate from the development
installation.

External Jupyter socket transport and browser interaction remain subject to the
environment limitations recorded in the audit. This update does not claim those
checks were rerun successfully. The new notebook run uses Jupyter's in-process
kernel protocol in fresh processes.

The original `docs/validation/VALIDATION_REPORT.md` and most benchmark records describe the earlier
v0.3 implementation. Use this note and the audit-fix validation record for the
current corrections.

## Update your checkout

1. Extract the ZIP into a temporary folder.
2. Copy the **contents** of its `influence-observatory/` folder into your existing
   repository, replacing matching files and including `.gitignore` and `.gitattributes`.
3. Keep your existing `.git` directory, personal data, model files and environments.
   The ZIP contains no Git metadata and requires no file deletions.
4. Review the diff, then run `python -m unittest discover -s tests -v` in your normal
   development environment before committing and pushing it yourself.

No push, pull request or remote repository change was performed for this delivery.
