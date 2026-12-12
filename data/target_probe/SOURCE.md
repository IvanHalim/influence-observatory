# Independent English target identification probe

Bar-Haim, Bhattacharya, Dinuzzo, Saha and Slonim (2017) annotated corrected Wikipedia claims in the context of debate motions. The data card identifies the copyright holders as Wikipedia contributors and IBM (2014). The upstream licensing section specifies Creative Commons Attribution-ShareAlike 3.0. This extracted, field-selected JSONL is distributed under those same terms. The Hugging Face metadata badge says CC BY 3.0; retain the copyright section's share-alike condition. [Dataset card and copyright](https://huggingface.co/datasets/ibm-research/claim_stance/blob/ec4e2c2ec3e0c70087c67a28a7bce58b682b8109/README.md) · [License](https://creativecommons.org/licenses/by-sa/3.0/) · [Original study](https://aclanthology.org/E17-1024/)

**Transform.** Select every row of the two environmental motions identified in the protocol, in upstream order. Keep corrected text verbatim and convert existing claim target offsets to integers. Keep IDs and motion text for tracing. An absent span means the original authors marked the claim incompatible with their semantic model. We omit the original uncorrected version and unused fields. This sample has no author IDs, timestamps, threads or quoted-speaker labels. English is declared at the dataset level. The program passes only ID, English language and corrected text to the analyzer. It never transmits these records.

**Provenance.** On 12 December 2026 the pinned CSV contained 1,355 test rows over 30 upstream topic-held-out motions. SHA-256 of the downloaded file is `15d385d505b763eaea7461fcdaa0d00ac687d298701fc17bb8a7513bde8a0aed`. Run the following commands to reproduce the modification. [Pinned file](https://huggingface.co/datasets/ibm-research/claim_stance/resolve/ec4e2c2ec3e0c70087c67a28a7bce58b682b8109/test.csv)

```sh
curl -fLsS https://huggingface.co/datasets/ibm-research/claim_stance/resolve/ec4e2c2ec3e0c70087c67a28a7bce58b682b8109/test.csv -o /tmp/claim-stance-test.csv
python tools/prepare_target_probe.py /tmp/claim-stance-test.csv
```

The 119 rows include 116 usable span judgments. These historical, edited encyclopedia claims differ from local policy posts. Target identification is the only independently labeled diagnostic we perform. This extract provides no independent validation of stance by speaker, frame function, recurring narrative, or benefit to a reviewer.
