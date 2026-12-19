# Supplement to the English issue discovery protocol

Locked after checking public documentation, file headers and aggregate type counts,
before running either backend on this dataset. This adds a secondary diagnostic.
It does not change any IBM outcome, threshold or eligibility rule.

[Allaway & McKeown's VAST](https://emilyallaway.github.io/papers/allaway2020zeroshotstance.pdf)
provides independently annotated stance toward a topic phrase for a newspaper
comment. Topics can be inferred or paraphrased and are not an exhaustive list of
supported passages. Use only the official unmodified **test** file, including
both seen and unseen upstream topic strata. No model is trained on VAST.
Include all direct human judgments (types 1, 2) of con (0 → opposition)
or pro (1 → support). Exclude neutral (2, not necessarily explicit neutrality),
copied list labels (3) and synthetic construction (4). Count missing fields,
conflicting judgments on the same post and normalized topic, repeated post–topic
keys and near duplicates with exposed texts using the main protocol rule. Exclude
those cases, retaining the first identical judgment. Keep differently worded topics
per comment. Never map the older IBM motion labels to these classes.

Infer once per distinct original comment (`post`), supplied unchanged with an
opaque ID and English declaration, using the same two profiles. Evaluate **only**
the downstream question of recovering the annotated directional position jointly
with its exact topic string. Match `new_topic` by whitespace collapse and casefold.
Count an author direction only if all emitted author stances on that topic agree on
one of these two labels. Other speakers, missing targets, conditional, unclear,
neutral, absent and conflicting author stances do not provide a directional
answer. Count all abstentions in recall and F1. Report reference class counts,
confusion matrix, per-class precision and recall, macro F1, directional coverage,
conditional accuracy, exact topic match count, distinct texts, topics and article
counts. Count answers on topics outside those judged separately without declaring
them false. Scores cannot be compared to the published supplied-topic benchmark.

The unit is a judged comment–topic pair. Comments, topics and readers can recur
within and across articles. Report the article breakdown of answered pairs and
abstentions, not an IID confidence interval. A handful of retained pairs gives no
reliable estimate of directional precision. Neither this nor IBM measures speaker
attribution, temporal changes, pair equivalence or evidence adequacy.
