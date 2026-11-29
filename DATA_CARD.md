# Demo dataset card

**Version:** 0.1.0. **Generator:** `make_demo(seed=17)`.

Every account, event, message and town name is fictional. All links use the
reserved example domain `example.org`. The timestamps span 12–13 January 2026
in UTC. The dates are synthetic coordinates, not a claim about real events.

The default dataset has 553 posts and 44 accounts. It includes:

| Accounts | Generator mechanism | Evaluation role |
| --- | --- | --- |
| `acct_001`–`acct_030` | Independently sampled posts about shared topics | Negative controls |
| `acct_031`–`acct_036` | Eight distinct shared objects with synchronized timing | Positive coordinated-sharing examples |
| `acct_037`–`acct_040` | Six synchronized volunteer notices | Positive, explicitly legitimate coordination |
| `acct_041`–`acct_044` | Higher-volume independently timed digest posts | Activity-volume controls |
| `acct_001`–`acct_015` | Additionally share one common announcement rapidly | One-off burst counterexample |

Labels describe repeated synchronized sharing. They do not label accounts as bots,
malicious, deceptive, paid, authentic or inauthentic. The first positive group has
no assigned real-world motive or sponsor. All within-group unordered pairs in the
two positive groups form the 21 gold pairs. All other pairs are negative for this
synthetic target, including chance coincidences.

`demo_posts.csv` contains no labels. `demo_truth.json` contains them separately.
Only the evaluator reads them. No detector function receives the generator truth.

The examples are intentionally separable. Fresh seeds vary observation noise but
do not create an independent real-world benchmark. Perfect precision or recall
here must not be reported as general campaign-detection performance.

The real-data importer accepts user-supplied CSVs; it does not infer or invent
ground truth. Record source, collection method, coverage, missingness, timezone
handling and any annotation procedure when using a real dataset.
