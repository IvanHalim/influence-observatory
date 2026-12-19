"""Offline English civic-proposal baseline. All locations index the preserved Unicode source."""

from collections import Counter, defaultdict
from copy import deepcopy
import re
import unicodedata

from .core import parse_timestamp
from .ingest import stable_hash


SCHEMA_VERSION = "narrative/1"
CODEBOOK_VERSION = "civic-en/1"
BACKEND = {"name": "civic-patterns", "revision": "0.5.0-r3", "kind": "local deterministic heuristic",
           "score_semantics": "categorical pattern match; no probability or numeric confidence"}
STANCE_LABELS = ("support", "opposition", "mixed_conditional", "explicit_neutrality",
                 "no_explicit_author_stance", "unclear")
FRAME_LABELS = ("problem", "cause", "evaluation", "remedy")
# An action + object or an unambiguous proposal name identifies the target. A broad
# word such as 'park', 'bus' or 'fare' alone does not identify a proposal.
TARGETS = {
    "park-closure": ("park closure", "Park access",
                     r"(?:park (?:closure|shutdown)|clos(?:e|es|ed|ing|ure of) (?:the |our |a )?park|shut(?:ting)? (?:down )?(?:the |our )park)"),
    "bus-lane": ("bus lane", "Street use", r"(?:(?:dedicated |protected )?bus lanes?)"),
    "transit-fare-increase": ("transit fare increase", "Transit fares",
                              r"(?:(?:bus|transit) fare (?:increase|hike)|(?:rais(?:e|ing)|increas(?:e|ing)) (?:the )?(?:bus|transit) fares?)"),
    "library-hours-extension": ("longer library hours", "Library access",
                                r"(?:longer library hours|(?:extend(?:ed|ing)?|expand(?:ed|ing)?) (?:the )?library hours)"),
    "parking-fee": ("parking fee", "Parking policy", r"(?:parking (?:fees?|charges?))"),
}
TARGET_PATTERNS = {key: re.compile(r"\b" + pattern + r"\b", re.I)
                   for key, (_, _, pattern) in TARGETS.items()}
SUPPORT = r"support(?:s|ed)?|back(?:s|ed)?|favo[u]?r(?:s|ed)?|endors(?:e|es|ed)|approv(?:e|es|ed) of"
OPPOSE = r"oppos(?:e|es|ed)|reject(?:s|ed)?|object(?:s|ed)? to"
STANCE_VERB = rf"(?:{SUPPORT}|{OPPOSE})"
REPORT = r"said|says?|wrote|writes?|stated|states?|argued|argues?|reported|reports?|claimed|claims?"
NAME = r"(?:[A-Z][\w’-]{0,50}(?:\s+[A-Z][\w’-]{0,50}){0,3}|(?i:(?:the |a |an )?(?:rangers?|mayor|council|residents?|committee|officials?|advocates?)))"
REPORT_PREFIX = re.compile(rf"^\s*(?P<name>{NAME})\s+(?i:{REPORT})\b[,:]?\s*(?:(?i:that)\s+)?")
DIRECT_THIRD = re.compile(rf"^\s*(?P<name>{NAME})\s+(?=(?i:{STANCE_VERB})\b)")
QUOTE_BEFORE = re.compile(rf"\b(?P<name>{NAME})\s+(?i:{REPORT})\s*[:,]?\s*$")
QUOTE_AFTER = re.compile(rf"^\s*[,—-]?\s*(?:(?i:{REPORT})\s+(?P<a>{NAME})|(?P<b>{NAME})\s+(?i:{REPORT}))\b")
QUOTE_MARK = re.compile(r"""["'“”‘’]""")
QUOTE_CLOSE = {'"': '"', "'": "'", "“": "”", "‘": "’"}
# Split contrasts only with a new explicit subject/action. A dependent condition
# such as "but only if..." must travel with its governing proposition.
BOUNDARY = re.compile(r"(?<=[.!?])\s+|[;\n]+|\b(?:but|while|whereas|and)\s+"
                      rf"(?=(?:I|we|{NAME})\s+(?:(?:do|does)\s+not\s+)?(?:{STANCE_VERB}|{REPORT})\b)", re.I)
UNCERTAIN = re.compile(r"\?|\b(?:yeah right|oh great|what could possibly go wrong|as if|just what we need|sarcasm)\b|/s\b|🙄", re.I)
CONDITION = re.compile(r"\b(?:if|unless|provided|providing|conditional|on condition|as long as|only when)\b", re.I)
FRAME_RULES = {
    "problem": re.compile(r"\b(?:problem|shortfall|danger|shortage|barrier|risk|loss of|threat to|would cost|will cost|cannot afford|can’t afford)\b", re.I),
    "cause": re.compile(r"\b(?:because(?: of)?|caused? by|causes?|due to|responsible for|leads? to|results? (?:in|from))\b", re.I),
    "evaluation": re.compile(r"\b(?:unfair|fair|inequitable|equitable|unjust|justified|unacceptable|unethical|right to|value of)\b", re.I),
    "remedy": re.compile(rf"\b(?:{SUPPORT}|(?:we|council|city) (?:should|must)|propos(?:e|es|ed)|recommend(?:s|ed)?|call(?:s|ed)? for)\b", re.I),
}
PURPOSE_VERBS = {"protect": "protect", "preserve": "protect", "safeguard": "protect",
                 "reduce": "reduce", "lower": "reduce", "cut": "reduce", "improve": "improve"}
PURPOSE = re.compile(rf"^(?P<subject>i|we) (?:{SUPPORT}) (?P<proposal>[a-z ]{{1,95}}?) (?:in order )?to "
                     rf"(?P<verb>{'|'.join(PURPOSE_VERBS)}) (?P<object>[a-z]+(?: [a-z]+){{0,6}})[.!]?$")
SCOPE_WORDS = re.compile(r"\b(?:and|but|or|not|never|only|as|when|while|before|after|until|during|if|unless|"
                        r"which|because|that|so|to|in|outside|without|except|for|with|under|over|would|could|may)\b")
DEFAULT_CONFIG = {"max_records": 10000, "max_field_chars": 20000, "start": None, "end": None}
STATUS = {"analyzed", "partial", "abstained", "unsupported_language", "conflicting_id", "outside_date_scope"}
ROLES = {"author", "attributed", "unattributed"}


def _normal(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def _trim(source, start, end):
    while start < end and source[start].isspace():
        start += 1
    while end > start and source[end - 1].isspace():
        end -= 1
    return start, end


def _pieces(source, start, end):
    cursor = start
    for sep in BOUNDARY.finditer(source, start, end):
        left, right = _trim(source, cursor, sep.start())
        if left < right:
            yield left, right
        cursor = sep.end()
    left, right = _trim(source, cursor, end)
    if left < right:
        yield left, right


def _speaker_name(name):
    # First-person reporting locates the quoted statement at the author. A direct
    # quotation is evidence of that quoted position, not proof it is still held.
    return name.strip() if name and name.casefold() not in {"i", "we", "they", "he", "she", "it", "the"} else None


def _voice(text, speaker=None, role="author"):
    report = REPORT_PREFIX.match(text)
    if report:
        reported = text[report.end():]
        if re.match(r"(?:he|she|they|it|i|we|you)\b", reported, re.I):
            return "unattributed", "unattributed", text
        name = _speaker_name(report["name"])
        return name or "unattributed", "attributed" if name else "unattributed", reported
    third = DIRECT_THIRD.match(text)
    if third and third["name"].casefold() not in {"i", "we"}:
        name = _speaker_name(third["name"])
        return name or "unattributed", "attributed" if name else "unattributed", text[third.end():]
    if role == "author" and re.search(rf"\b(?:{REPORT}|according to)\b", text, re.I):
        return "unattributed", "unattributed", text
    return speaker or "author", role, text


def _quote_ranges(source):
    """One pass over delimiters. Nested or ambiguous styles abstain for the field."""
    ranges = []
    expected = None
    start = 0
    for match in QUOTE_MARK.finditer(source):
        index, mark = match.start(), match[0]
        before = source[index - 1] if index else ""
        after = source[index + 1:index + 2]
        if mark in {"'", "’"} and before.isalnum() and after.isalnum():
            continue  # Apostrophe inside a word.
        if expected is None:
            if mark not in QUOTE_CLOSE or before.isalnum() or not after or after.isspace():
                return None
            start, expected = index, QUOTE_CLOSE[mark]
        else:
            if mark != expected or before.isspace() or after.isalnum() or index == start + 1:
                return None
            ranges.append((start, index + 1))
            expected = None
    return ranges if expected is None else None


def _units(source, quotes, default_speaker, default_role):
    """Preserve inline quotation boundaries, including anonymous quoted material."""
    cursor = 0
    for start_quote, end_quote in quotes:
        # Only an adjacent attribution is recognized. Bound lookaround even when
        # a source contains many quoted passages.
        after = QUOTE_AFTER.match(source[end_quote:end_quote + 300])
        before = QUOTE_BEFORE.search(source, max(cursor, start_quote - 300), start_quote)
        name = _speaker_name(before["name"] if before else (after["a"] or after["b"]) if after else None)
        # A recognized reporting preamble/tail belongs to this quote, not to an
        # adjacent statement with a different target or speaker.
        left_end = before.start() if before else start_quote
        for start, end in _pieces(source, cursor, left_end):
            yield start, end, *_voice(source[start:end], default_speaker, default_role)
        for start, end in _pieces(source, start_quote + 1, end_quote - 1):
            yield start, end, name or "unattributed", "attributed" if name else "unattributed", source[start:end]
        cursor = end_quote + (after.end() if after and not before else 0)
    for start, end in _pieces(source, cursor, len(source)):
        yield start, end, *_voice(source[start:end], default_speaker, default_role)


def _position(body, role, keys, *, parse_condition=True):
    body = body.casefold().replace("’", "'")
    if UNCERTAIN.search(body):
        return "unclear"
    if re.search(r"\b(?:undecided|neutral|indifferent|of two minds|no position)\b", body):
        neutral = re.match(r"^\W*(?:i(?: am|'m| remain)|we(?: are|'re| remain)) (?:undecided|neutral|indifferent|of two minds) (?:about|on|toward) |"
                           r"^\W*(?:i|we) (?:have|take) no position on ", body)
        if neutral and _direct_object(body[neutral.end():], keys):
            return "explicit_neutrality"
        return "unclear"
    # Direct predicate + target. Unrecognized embeddings ("they think I ...",
    # "do they support ...") receive no directional label.
    if parse_condition and CONDITION.search(body):
        governing = re.match(r"^\W*(?:if|unless|provided(?: that)?)\b[^,;]+,\s*(.+)$", body, re.S)
        predicate = governing[1] if governing else body
        predicate = re.sub(r"^(i|we) (?:would|will|could) ", r"\1 ", predicate)
        if predicate != body and _position(predicate, role, keys, parse_condition=False) in {"support", "opposition", "mixed_conditional"}:
            return "mixed_conditional"
    first = r"(?:i |we )"
    subject = first if role == "author" else rf"(?:{first})?"
    qualified = r"(?:(?:strongly|fully|firmly|personally|explicitly) )?"
    pred = re.match(rf"^\W*{subject}{qualified}(?P<neg>(?:(?:do|does|did) not |don't |doesn't |didn't |never ))?"
                    rf"(?P<verb>{STANCE_VERB})\b", body)
    if pred:
        if not _direct_object(body[pred.end():], keys):
            return "unclear"
        if re.search(rf"\b(?:and|or|but)\s+(?:{STANCE_VERB})\b|\b(?:not only|used to)\b", body):
            return "unclear"
        if re.search(r"\bnot\b", body[pred.end():]):
            return "unclear"
        if CONDITION.search(body):
            return "mixed_conditional"
        supporting = re.fullmatch(SUPPORT, pred["verb"]) is not None
        if pred["neg"]:
            return "opposition" if supporting else "unclear"
        return "support" if supporting else "opposition"
    if keys == ["park-closure"] and re.match(r"^\W*(?:we|the council|the city) (?:should|must) (?:close|shut) (?:the |our )?park\b", body):
        return "mixed_conditional" if CONDITION.search(body) else "support"
    if keys == ["park-closure"] and re.match(r"^\W*(?:we|the council|the city) (?:should|must) (?:not|never) (?:close|shut) (?:the |our )?park\b", body):
        return "opposition"
    if re.search(rf"\b(?:{STANCE_VERB}|should|must|undecided)\b", body):
        return "unclear"
    return "no_explicit_author_stance" if role == "author" else "unclear"


def _direct_object(tail, keys):
    """The matched verb must govern this proposal, not a petition against it."""
    tail = re.sub(r"^\s*(?:(?:the|this|a|our)\s+)?(?:proposed\s+)?", "", tail)
    if len(keys) != 1:
        return False
    target = TARGET_PATTERNS[keys[0]].match(tail)
    if not target and keys[0] == "park-closure":
        target = re.match(r"closure\b", tail)
    if not target:
        return False
    # A following noun can reverse the object ("the park closure opponents").
    return re.match(r"^(?:\s*$|[.,!?;]|\s+(?:to|as|unless|only|if|for|because|due|when|on|provided|in order|but|during|until)\b)",
                    tail[target.end():]) is not None


def _target_keys(body, context_keys):
    found = [key for key, pattern in TARGET_PATTERNS.items() if pattern.search(body)]
    if not found and context_keys == {"park-closure"} and re.search(r"\b(?:the|this|that) closure\b(?!\s+of\b)", body, re.I):
        found = ["park-closure"]
    return found


def _entry(post_id, kind, key, speaker, role, label, evidence, targets=TARGETS):
    return {"id": kind + "-" + stable_hash([post_id, kind, key, speaker, role, label, evidence])[:24],
            "label": label, "target_id": key, "target": targets[key][0],
            "speaker": speaker, "speaker_role": role, "evidence": evidence}


def _signature(body, target, stance, role, speaker):
    """Use a closed paraphrase grammar, otherwise equality of whole propositions."""
    if stance == "unclear":
        return None
    voice = "author" if role == "author" else [role, speaker]
    normalized = _normal(body)
    relation = PURPOSE.fullmatch(normalized) if stance == "support" else None
    if relation and not SCOPE_WORDS.search(relation["object"]):
        proposal = relation["proposal"]
        # Match the entire target argument. Qualifiers like "support studying
        # the park closure" or a second target prevent this equivalence.
        bare = proposal.removeprefix("the ")
        if TARGET_PATTERNS[target].fullmatch(bare):
            if target == "park-closure" and proposal in {"park closure", "the park closure", "closing the park"}:
                proposal = "park closure"
            return ["action-purpose", target, stance, voice, relation["subject"], proposal,
                    PURPOSE_VERBS[relation["verb"]], relation["object"]]
    return ["whole-passage", target, stance, voice, normalized]


def _prepare(record, config, *, allow_missing=False, limit_status="abstained"):
    meta = record.get("metadata", {})
    post_type = meta.get("post_type") or "unknown"
    if post_type == "unspecified":
        post_type = "unknown"
    context = {k: meta[k] for k in ("quoted_text", "quoted_speaker", "parent_text", "parent_speaker",
                                     "reply_to", "quote_of", "repost_of", "linked_context") if meta.get(k)}
    row = {k: deepcopy(record.get(k)) for k in ("post_id", "source_post_id", "account_id", "timestamp", "text",
                                                 "url", "language", "origins", "metadata", "quality_flags")}
    row.update(post_type=post_type, context=deepcopy(context), topics=[], claims=[], stances=[], frames=[], group_ids=[],
               analysis_status="analyzed", abstention_reason=None,
               missing={k: not bool(record.get(k)) for k in ("account_id", "timestamp", "language")},
               source_url=meta.get("source_url"), raw_record_ref=record["post_id"])
    def abstain(status, reason):
        row.update(analysis_status=status, abstention_reason=reason)
        return row
    if "conflicting_id" in (row["quality_flags"] or []):
        return abstain("conflicting_id", "The importer quarantined conflicting versions of this post ID.")
    stamp = parse_timestamp(row["timestamp"]) if row["timestamp"] else None
    if ("time_filter_unresolved" in (row["quality_flags"] or []) or
            config["start"] and (not stamp or stamp < parse_timestamp(config["start"])) or
            config["end"] and (not stamp or stamp > parse_timestamp(config["end"]))):
        return abstain("outside_date_scope", "The source timestamp falls outside the requested dates or is missing.")
    language = (row["language"] or "").casefold().replace("_", "-").split("-")[0]
    if language not in {"en", "eng", "english"} and not (allow_missing and not language):
        return abstain("unsupported_language", "The baseline requires explicit English language metadata.")
    text = row["text"] or ""
    sources = {"text": text}
    if context.get("quoted_text"):
        sources["quoted_text"] = context["quoted_text"]
    if any(len(s) > config["max_field_chars"] for s in sources.values()):
        return abstain(limit_status, "A source field exceeds the analysis character limit. No passage was truncated.")
    return row


def _analyze_one(record, config, analyze_content=None):
    row = _prepare(record, config, allow_missing=analyze_content is not None)
    if row["analysis_status"] != "analyzed":
        return row
    if analyze_content is not None:
        result = analyze_content(row, _entry)
        if not row["language"]:
            if not result["claims"]:
                row["topics"] = []
                row.update(analysis_status="unsupported_language",
                           abstention_reason="Source language is missing and no registered English notice matched.")
                return row
            result["analysis_language_basis"] = ("An English passage was reviewed in the saved case reading; source language was missing."
                                                 if result.get("reading_basis") else
                                                 "Matched an English notice template with a named Bill; source language was missing.")
        return result
    text, context, post_type = row["text"] or "", row["context"], row["post_type"]
    sources = {"text": text}
    if context.get("quoted_text"):
        sources["quoted_text"] = context["quoted_text"]
    context_keys = {key for source in sources.values() for key, pat in TARGET_PATTERNS.items() if pat.search(source)}
    other_closure = re.compile(r"\b(?!(?:park|the|this|that)\b)\w+ closure\b|\bclosure of (?!the park\b|our park\b)", re.I)
    if any(other_closure.search(source) for source in sources.values()):
        context_keys = set()  # An unqualified closure no longer identifies a unique proposal.
    target_evidence = {}
    issues = set()
    unresolved_author_reply = False
    for field, source in sources.items():
        linked = context.get("linked_context", {}).get("quote_of", {})
        repeated_quote = (field == "text" and source and
                          source in (context.get("quoted_text"), linked.get("text")))
        is_shared = (field == "quoted_text" or repeated_quote or post_type in {"repost", "retweet", "share"} or
                     re.match(r"^\s*RT\s+@", source))
        named = context.get("quoted_speaker") if field == "quoted_text" or repeated_quote else None
        role = ("attributed" if named else "unattributed") if is_shared else "author"
        speaker = (named or "unattributed") if is_shared else "author"
        quotes = _quote_ranges(source)
        if quotes is None:
            issues.add("Ambiguous, nested or unbalanced quotation marks leave speaker boundaries unresolved.")
            continue
        sarcasm_marker = re.search(r"(?:/s|🙄)\s*$", source)
        for start, end, voice, role, body in _units(source, quotes, speaker, role):
            keys = _target_keys(body, context_keys)
            if not keys:
                if re.search(rf"\b(?:agree|disagree|{STANCE_VERB})\b", body, re.I) or other_closure.search(body):
                    issues.add("A passage mentions an unrecognized or unresolved target.")
                if field == "text" and role == "author" and re.fullmatch(
                        rf"\W*(?:I|we) (?:disagree|agree|{STANCE_VERB})(?: (?:it|this|that))?[.!]?", body, re.I):
                    unresolved_author_reply = True
                continue
            evidence = {"field": field, "start": start, "end": end, "text": source[start:end]}
            label = _position(body, role, keys)
            if role == "author" and sarcasm_marker:
                label = "unclear"
            if len(keys) > 1:
                label = "unclear"
                issues.add("Multiple targets occur under an unresolved predicate.")
            if role == "unattributed":
                issues.add("The source does not identify the quoted or reported speaker.")
            if label == "unclear":
                issues.add("A position or its scope could not be resolved.")
            for key in keys:
                target_evidence.setdefault(key, evidence)
                def entry(kind, value):
                    return _entry(record["post_id"], kind, key, voice, role, value, evidence)
                row["stances"].append(entry("stance", label))
                if label == "unclear" or role == "unattributed" or len(keys) > 1:
                    continue
                # A source passage may express an observation without endorsing a policy.
                if label == "no_explicit_author_stance" and not re.search(
                        r"\b(?:is|are|was|were|has|have|costs?|would|will|could|may|means?|causes?|creates?)\b", body, re.I):
                    continue
                claim = entry("claim", evidence["text"])
                claim["stance"] = label
                claim["signature"] = _signature(body, key, label, role, voice)
                row["claims"].append(claim)
                for function, pattern in FRAME_RULES.items():
                    if not pattern.search(body):
                        continue
                    if function == "remedy" and label not in {"support", "mixed_conditional"}:
                        continue
                    row["frames"].append(entry("frame", function))
    for key, evidence in target_evidence.items():
        if not any(s["target_id"] == key and s["speaker_role"] == "author" for s in row["stances"]):
            # This locates the attributed material being reported. Absence of a
            # separate explicit author predicate is a property of the inspected text.
            label = "no_explicit_author_stance"
            if unresolved_author_reply:
                label = "unclear"
                issues.add("The author's response lacks an explicit target.")
            row["stances"].append(_entry(record["post_id"], "stance", key, "author", "author", label, evidence))
    row["topics"] = sorted({TARGETS[key][1] for key in target_evidence})
    if not row["stances"]:
        if not issues:
            if not text.strip() or re.fullmatch(r"\s*https?://\S+\s*", text):
                issues.add("Bare share or empty commentary. The author's stance and target are unavailable.")
            else:
                issues.add("No explicit target from the civic-proposal codebook was located.")
        row["analysis_status"] = "abstained"
    elif issues:
        row["analysis_status"] = "partial" if row["claims"] else "abstained"
    row["abstention_reason"] = " ".join(sorted(issues)) or None
    return row


def validate_prediction(row, source, targets=TARGETS):
    """Reject malformed evidence or prediction structures, including corrupt cache entries.

    This verifies locations, label vocabulary and source identity. Human review of
    the interpretation is a separate operation.
    """
    if not isinstance(row, dict) or row.get("post_id") != source["post_id"] or row.get("analysis_status") not in STATUS:
        raise ValueError("Invalid prediction identity or analysis status")
    original_fields = {"text": source.get("text") or "",
                       "quoted_text": (source.get("metadata") or {}).get("quoted_text") or ""}
    if (not isinstance(row.get("context"), dict) or
            any(row.get(k) != source.get(k) for k in ("text", "account_id", "timestamp", "metadata", "language",
                                                       "source_post_id", "quality_flags", "origins", "url")) or
            row["context"].get("quoted_text", "") != original_fields["quoted_text"]):
        raise ValueError("Prediction source text differs from the import")
    ids = set()
    for kind, singular in (("claims", "claim"), ("stances", "stance"), ("frames", "frame")):
        items = row.get(kind)
        if not isinstance(items, list):
            raise ValueError(f"Invalid prediction collection {kind}")
        for item in items:
            if not isinstance(item, dict):
                raise ValueError("Invalid annotation object")
            key, role, voice = item.get("target_id"), item.get("speaker_role"), item.get("speaker")
            if (not isinstance(key, str) or key not in targets or item.get("target") != targets[key][0]
                    or not isinstance(role, str) or role not in ROLES or not isinstance(voice, str) or not voice):
                raise ValueError("Invalid annotation target or speaker")
            evidence = item.get("evidence")
            if not isinstance(evidence, dict) or evidence.get("field") not in original_fields:
                raise ValueError("Unknown evidence source")
            contents = original_fields[evidence["field"]]
            start, end = evidence.get("start"), evidence.get("end")
            if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(contents):
                raise ValueError("Evidence offsets are outside the Unicode source")
            if contents[start:end] != evidence.get("text"):
                raise ValueError("Evidence does not reconstruct the source passage")
            label = item.get("label")
            if kind == "stances" and label not in STANCE_LABELS or kind == "frames" and label not in FRAME_LABELS:
                raise ValueError("Unknown annotation label")
            if kind == "claims" and (label != evidence["text"] or item.get("stance") not in STANCE_LABELS or
                                     not isinstance(item.get("signature"), list)):
                raise ValueError("Invalid extractive claim or grouping signature")
            expected = _entry(source["post_id"], singular, key, voice, role, label, evidence, targets)["id"]
            if item.get("id") != expected or expected in ids:
                raise ValueError("Invalid or duplicate annotation ID")
            ids.add(expected)


def _groups(rows, targets=TARGETS, group_label=None):
    buckets = defaultdict(list)
    for row in rows:
        for claim in row["claims"]:
            if claim["signature"]:
                buckets[stable_hash(claim["signature"])].append((row, claim))
    groups = []
    for key, occurrences in sorted(buckets.items()):
        members = {r["post_id"]: r for r, claim in occurrences}
        if len(members) < 2:
            continue
        gid = "group-" + key[:24]
        ordered = sorted(occurrences, key=lambda rc: (not rc[0]["timestamp"], rc[0]["timestamp"] or "",
                                                      rc[0]["post_id"], rc[1]["evidence"]["start"], rc[1]["id"]))
        representative_row, exemplar = ordered[0]
        is_narrative = (exemplar["signature"][0] == "action-purpose" and
                        len({_normal(claim["label"]).rstrip(".!") for _, claim in ordered}) >= 2)
        times = sorted(parse_timestamp(r["timestamp"]) for r in members.values() if r["timestamp"])
        dates = Counter(t.date().isoformat() for t in times)
        for row in members.values():
            row["group_ids"].append(gid)
        for _, claim in ordered:
            claim["group_id"] = gid
        groups.append({"id": gid, "label": group_label(exemplar) if group_label else exemplar["label"], "kind": "candidate_narrative" if is_narrative else "claim_group",
                       "topic": targets[exemplar["target_id"]][1], "target": exemplar["target"],
                       "representative": {"post_id": representative_row["post_id"], "evidence": exemplar["evidence"]},
                       "post_ids": list(dict.fromkeys(row["post_id"] for row, _ in ordered)),
                       "claim_ids": [claim["id"] for _, claim in ordered], "post_count": len(members),
                       "account_count": len({r["account_id"] for r in members.values() if r["account_id"]}),
                       "first_observed": times[0].isoformat() if times else None,
                       "last_observed": times[-1].isoformat() if times else None,
                       "undated_post_count": len(members) - len(times),
                       "timeline": [{"date": day, "count": count} for day, count in sorted(dates.items())]})
    return sorted(groups, key=lambda g: (-g["post_count"], g["id"]))


def analyze_narratives(records, dataset_fingerprint, *, config=None, cache=None, profile="civic", model_session=None):
    """Analyze all selected import records. An optional mapping caches validated per-post output.

    Cache keys bind the entire source record and context to the dataset, target catalog,
    backend revision, taxonomy, scope and parse configuration. Grouping is recomputed
    on every call. Changing these conditions invalidates portable review restoration.
    """
    if not isinstance(dataset_fingerprint, str) or not dataset_fingerprint:
        raise ValueError("A nonempty dataset fingerprint is required")
    defaults = DEFAULT_CONFIG
    if model_session is not None and profile != "open-model":
        raise ValueError("Model inference requires the open-model profile")
    if profile == "open-model":
        from .local_model import ModelSession, run
        defaults = {**DEFAULT_CONFIG, "max_field_chars": 4000}
    if profile == "open-en":
        from . import open_analysis
        defaults = {**DEFAULT_CONFIG, **open_analysis.LIMITS}
    if config is not None and (not isinstance(config, dict) or config.keys() - defaults.keys()):
        raise ValueError("Unknown analysis configuration")
    settings = {**defaults, **(config or {})}
    for name, hard_limit in (("max_records", 100000), ("max_field_chars", 20000)):
        if type(settings[name]) is not int or not 1 <= settings[name] <= hard_limit:
            raise ValueError(f"{name} must be an integer in 1..{hard_limit}")
    first = parse_timestamp(settings["start"]) if settings["start"] else None
    last = parse_timestamp(settings["end"]) if settings["end"] else None
    if first and last and first > last:
        raise ValueError("start must not be after end")
    settings["start"] = first.isoformat() if first else None
    settings["end"] = last.isoformat() if last else None
    if profile == "open-model":
        if settings["max_field_chars"] > 4000:
            raise ValueError("open-model accepts at most 4000 characters per field")
        return run(records, dataset_fingerprint, settings, model_session or ModelSession(None), cache)
    if profile == "open-en":
        return open_analysis.run(records, dataset_fingerprint, settings, cache)
    backend, version, targets = BACKEND, CODEBOOK_VERSION, TARGETS
    analyze_content = group_label = None
    analysis_language = "English, explicitly identified in source metadata"
    grouping = "hash-indexed whole propositions or a closed action/purpose paraphrase grammar"
    if profile == "parliament-business":
        from . import parliament_business
        backend, version, targets = parliament_business.BACKEND, parliament_business.CODEBOOK_VERSION, parliament_business.TARGETS
        analyze_content, group_label = parliament_business.analyze_content, parliament_business.group_label
        grouping = parliament_business.GROUPING
        analysis_language = parliament_business.ANALYSIS_LANGUAGE
    elif profile != "civic":
        raise ValueError(f"Unknown narrative profile: {profile}")
    provenance = {"schema_version": SCHEMA_VERSION, "backend": dict(backend), "codebook_version": version,
                  "dataset_fingerprint": dataset_fingerprint, "config": settings,
                  "target_catalog": {k: {"target": label, "topic": topic, "pattern": pattern}
                                     for k, (label, topic, pattern) in targets.items()}}
    prefix = stable_hash(provenance)
    rows, source_hashes, seen = [], [], set()
    hits = 0
    for source in records:
        if len(rows) >= settings["max_records"]:
            raise ValueError("Narrative analysis record limit exceeded. Narrow the scope or raise max_records.")
        pid = source.get("post_id")
        if not isinstance(pid, str) or not pid or pid in seen:
            raise ValueError("Narrative analysis requires unique nonempty imported post IDs")
        seen.add(pid)
        key = stable_hash([prefix, source])
        source_hashes.append(key)
        if cache is not None and key in cache:
            row = deepcopy(cache[key])
            validate_prediction(row, source, targets)
            if row.get("group_ids") != [] or any("group_id" in c for c in row["claims"]):
                raise ValueError("A cached post may not carry assignments from an earlier grouping run")
            hits += 1
        else:
            row = _analyze_one(source, settings, analyze_content)
            validate_prediction(row, source, targets)
            if cache is not None:
                cache[key] = deepcopy(row)
        rows.append(row)
    rows.sort(key=lambda r: r["post_id"])
    groups = _groups(rows, targets, group_label)
    return {**provenance, "run_id": "run-" + stable_hash([prefix, sorted(source_hashes)]),
            "records": rows, "groups": groups,
            "scope": {"record_count": len(rows), "sampled": False, "truncated": False,
                      "analysis_language": analysis_language,
                      "status_counts": dict(sorted(Counter(r["analysis_status"] for r in rows).items())),
                      "aggregation": "original predictions within the imported corpus and date scope",
                      "offsets": "zero-based Unicode code points; end exclusive, indexed in the named source field",
                      "grouping": grouping,
                      "pairwise_comparisons": 0},
            "cache_stats": {"enabled": cache is not None, "hits": hits, "misses": len(rows) - hits}}
