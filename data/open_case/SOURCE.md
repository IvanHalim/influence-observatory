# Commons debate and social notice sample

Contains Parliamentary information licensed under the
[Open Parliament Licence v3.0](https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/).
Hansard is an [edited parliamentary record](https://www.parliament.uk/about/how/publications/hansard/).
These are public interventions and notices, with no annotation of correctness.
Each paragraph is an import unit, separate from any social account. Its author
field refers to the member to whom Hansard attributes the contribution. It says
nothing about that person's other statements or private opinions.

## Fixed primary sample

The collection plan predates inference. Choose three Commons bills from a search
for explicit support and opposition. Take the first six matching, named
contribution paragraphs per debate in API order, or all if fewer. Require a
member ID and attribution. Match the case-insensitive words “I support” or
“I oppose”, allowing “strongly” or “do not” after “I”. This deliberately
enriches the sample for the grammar. Keep the first six rows with language
`en` from the [existing social archive](../parliament_bluesky/SOURCE.md) in
file order as an unenriched comparison. Preserve those rows as JSON objects.
No sampling on results. This primary sample was used for development, including
handling announcement objects and suppressing uninformative subjects.

The 15 matching paragraphs come from the
[Crown Estate Bill](https://hansard.parliament.uk/Commons/2025-02-24/debates/6A89E381-4AA6-4FAB-BD36-3470F87A0A90/details) (3),
[Sustainable Aviation Fuel Bill](https://hansard.parliament.uk/Commons/2025-10-15/debates/72CBA6C1-26BC-4EC2-956F-05EC512C11A7/details) (6)
and [Railways Bill](https://hansard.parliament.uk/Commons/2026-06-10/debates/D04D1360-E0F8-4D80-B4B4-E9EF69FA9B39/details) (6).
We used the official Hansard API after HTML and mirror requests failed.
Split the contribution Value on blank lines. Preserve paragraph characters.
IDs combine the external contribution ID and zero-based paragraph index.
A supplied timecode is interpreted as Europe/London and shared by all paragraphs
from that contribution. It is neither a social publication time nor a timestamp
for each sentence. Two primary paragraphs lack timecodes. Keep them undated.
English is declared for these English passages. The bill title, date and names
are kept for readers. The target finder receives no manually specified target.

## Supplemental context rule

The primary demonstration produced singleton targets. After freezing inference,
add a separately identified workflow supplement so readers can compare a proposal
description with a speaker's position. Within the same three debates, collect the
first *other* named contribution paragraph containing a sentence beginning
“New clause N would” for each numbered new clause explicitly supported or opposed
in the primary text of that debate. Require a literal number and use the same
paragraph transformation. Do not condition inclusion on any supplemental
predictions. This is a purposeful follow-up, excluded from the frozen evaluation.

One additional paragraph qualifies, by Ben Spencer in the Railways debate.
Its original API field, including the trailing empty column-number HTML span,
is preserved in `source_value`. The `text` field omits that non-spoken locator.
All evidence refers to exact slices of `text`. The primary 21 rows stay
unchanged in `posts.jsonl`. The extra row in `context.jsonl` is a separate
publication unit for comparison. It supplies no hidden context to the model.

## Recreate the sample

The 19 December 2026 responses are pinned by SHA-256 in the
[selection script](../../tools/prepare_open_case.py). The full transcripts
are unnecessary for offline use and excluded from the archive. To reproduce
the selection from the repository root, download to a fresh folder. If the
API changes any bytes the script stops.

```sh
mkdir -p outputs/hansard
curl -fLsS 'https://hansard-api.parliament.uk/debates/debate/{4a05fe7e-8dad-4d80-be56-e312539ceeec,72CBA6C1-26BC-4EC2-956F-05EC512C11A7,D04D1360-E0F8-4D80-B4B4-E9EF69FA9B39}.json' -o 'outputs/hansard/io-hansard-#1.json'
python tools/prepare_open_case.py outputs/hansard --out outputs/hansard/posts.jsonl
cmp outputs/hansard/posts.jsonl data/open_case/posts.jsonl
cmp outputs/hansard/context.jsonl data/open_case/context.jsonl
```

The [v0.6.6 example review](example_review_066.json) and [v0.6.5 example](example_review_065.json) are automated walkthroughs on the
22-row import. The reviewer IDs and timestamps describe browser tests.
Neither contains independent human judgment.
