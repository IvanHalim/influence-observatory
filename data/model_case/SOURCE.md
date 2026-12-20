# Model review pilot · v0.6.5

[Posts](posts.jsonl) contains 16 fictional English development cases. The first
four adapt the exposed rent-control examples from the project brief. The
remaining examples exercise conditions, negation, consequences, reporting,
a conflict between two speaker names, sarcasm, missing context, an implicit
reply target and quoted speech. Account letters, dates and relationships are
invented. The [additional diagnostic inputs](diagnostic.json) are 15 authored
development requests, including repetitions. They informed prompt selection.
No pilot case establishes independent accuracy.

[Recorded readings](recorded.jsonl) is the actual 16-call journal from the
second prompt trial on Apple M1, 19 December 2026 UTC. The first line records
the model, runtime, prompt hash, decoding and limits. Each following object
binds an ordered input and analysis settings to the raw structured answer or
a failure code, measured cost and checksum. Invalid answers are withheld.
The journal contains no reviews. Use this only with the matching source,
namespace, backend and settings. Its inclusion allows an offline demonstration
without distributing any user cache or model weights.

Run `python tools/build_model_case.py` for recorded replay or use
`python tools/build_model_case.py --model .cache/observatory/Qwen3-4B-Instruct-2507-Q4_K_M.gguf --checkpoint outputs/fresh-pilot.jsonl --out outputs/fresh-pilot.html`
for a new local run using [the optional setup](../../docs/SETUP.md#local-model-setup).
For the diagnostic inputs, make one discovery batch of all texts first.
Only then call the supplied-target operation with the corresponding topic.
Results may vary across runtimes and hardware.

The [independent protocol](../../MODEL_PROTOCOL.md) uses a separate archive and
excludes overlapping texts. Individual study posts and predictions are not
part of this pilot or the release.
