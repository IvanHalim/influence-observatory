"""Turn bounded model readings into source-verified narrative/2 annotations.

The model never chooses numeric offsets. Resolve one unambiguous passage and
one mention inside it, retaining the original source slices for review.
"""
from copy import deepcopy
import re
import unicodedata

from .ingest import stable_hash
from .narrative import (DIRECT_THIRD, STANCE_LABELS, UNCERTAIN, _entry, _normal,
                        validate_prediction)
from .open_analysis import _signature
from .open_english import (AUTHOR, UNKNOWN, REPORTING_TAIL, _clauses, _fields,
                           _named, _span, _voices)


class GroundingError(ValueError):
    """A reportable error code, without any source or generated text."""

    def __init__(self, category):
        self.category = category
        super().__init__(category)


def _passage(fields, evidence):
    if evidence in ("text", "quoted_text"):
        source = fields.get(evidence)
        if source and source.strip():
            return _span(evidence, source, 0, len(source))
    else:
        match = None
        for field, source in fields.items():
            start = source.find(evidence)
            if start < 0:
                continue
            if match or source.find(evidence, start + 1) >= 0:
                raise GroundingError("invalid_evidence")
            match = _span(field, source, start, start + len(evidence))
        if match:
            return match
    raise GroundingError("invalid_evidence")


def _fold(text):
    """Map each searchable code point back to its source, including expansions."""
    chars, offsets = [], []
    for i, char in enumerate(text):
        for part in unicodedata.normalize("NFKD", char).casefold():
            if part.isspace():
                if chars and chars[-1] == " ":
                    continue
                part = " "
            chars.append(part)
            offsets.append(i)
    return "".join(chars), offsets


def _mention(target, evidence, context, implicit, supplied):
    source = evidence["text"]
    phrase = _fold(target.strip())[0]
    folded, offsets = _fold(source)
    pattern = re.compile(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)")
    match = pattern.search(folded)
    if not match:
        references = [context.get("parent_text"), context.get("quoted_text")]
        references.extend(x.get("text") for x in context.get("linked_context", {}).values())
        if supplied or (implicit and any(pattern.search(_fold(s)[0]) for s in references if s)):
            return None
        raise GroundingError("invalid_evidence")
    start, end = offsets[match.start()], offsets[match.end() - 1] + 1
    if (pattern.search(folded, match.start() + 1) or
            (end < len(source) and unicodedata.combining(source[end])) or
            _normal(source[start:end]) != _normal(target)):
        raise GroundingError("invalid_evidence")
    return {"field": evidence["field"], "text": source[start:end],
            "start": evidence["start"] + start, "end": evidence["start"] + end}


def _speaker(row, evidence, mention, name, stance):
    """Check the full voice surrounding the target, even for a short citation."""
    role = name if name in ("author", "unattributed") else "attributed"
    if stance in ("no_explicit_author_stance", "unclear") and role == "author":
        return name, role
    if role == "unattributed" and stance == "unclear":
        return UNKNOWN
    if stance == "no_explicit_author_stance" or role == "unattributed" or (
            role == "attributed" and _named(name) != (name, role)):
        raise GroundingError("wrong_speaker")
    anchor = mention or evidence
    declared = _normal(row["context"].get("quoted_text", ""))
    for field, source, base, quotes in _fields(row):
        if field != anchor["field"] or quotes is None:
            continue
        if UNCERTAIN.search(source.replace("?", " ")) and stance != "unclear":
            raise GroundingError("unsupported_inference")
        for left, right, voice in _voices(source, quotes, base, declared if field == "text" else ""):
            if not left <= anchor["start"] < anchor["end"] <= right:
                continue
            if voice == UNKNOWN:
                raise GroundingError("wrong_speaker")
            if voice != AUTHOR:
                if (name, role) != voice:
                    raise GroundingError("wrong_speaker")
                return voice
            # The model may quote only the content after "Ann said".
            # Look for reporting cues in the enclosing source clause.
            clause = source[left:right]
            for start, end in _clauses(source, left, right):
                if start <= anchor["start"] < anchor["end"] <= end:
                    clause = source[start:end]
                    break
            if role == "author":
                third = DIRECT_THIRD.match(clause)
                if REPORTING_TAIL.search(clause) or (third and third["name"].casefold() not in {"i", "we"}):
                    raise GroundingError("wrong_speaker")
            elif not re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", clause):
                raise GroundingError("wrong_speaker")
            return name, role
    raise GroundingError("wrong_speaker")


def ground(base, raw, key, *, supplied_target=None):
    """Validate fresh or cached [target, stance, basis, speaker, evidence] lists.

    Rebuild all source data, IDs and grouping keys locally. A malformed
    occurrence invalidates the response instead of publishing a partial prefix.
    """
    supplied = supplied_target is not None
    if not isinstance(raw, list) or len(raw) > (1 if supplied else 8):
        raise GroundingError("malformed_output")
    row = deepcopy(base)
    fields = {"text": row["text"] or "", "quoted_text": row["context"].get("quoted_text", "")}
    targets = {}
    for reading in raw:
        if (not isinstance(reading, list) or len(reading) != 5 or
                not all(isinstance(v, str) and v.strip() for v in reading)):
            raise GroundingError("malformed_output")
        target, label, basis, speaker, quote = reading
        if (len(target) > 160 or len(speaker) > 160 or label not in STANCE_LABELS or
                basis not in {"explicit", "evaluative", "contextual"} or
                (supplied and (target != supplied_target or speaker != "author"))):
            raise GroundingError("malformed_output")
        normalized = _normal(target)
        if (normalized in {"it", "them", "that", "this", "those", "these", "he", "she", "they"}
                and label not in {"unclear", "no_explicit_author_stance"}):
            raise GroundingError("unsupported_inference")
        evidence = _passage(fields, quote)
        mention = _mention(target, evidence, row["context"], basis == "contextual", supplied)
        if (supplied and not mention and not row["context"] and label in {"support", "opposition"}
                and re.fullmatch(r"(?:yes|no|(?:i |we )?(?:agree|disagree|support|oppose)"
                                 r"(?: with)?(?: this| that| it)?)\W*", evidence["text"].strip(), re.I)):
            raise GroundingError("unsupported_inference")
        name, role = _speaker(row, evidence, mention, speaker, label)
        tid = "open-" + stable_hash(normalized)[:24]
        targets[tid] = (normalized, normalized, "")
        extra = {"basis": basis, "target_evidence": mention}
        stance = _entry(row["post_id"], "stance", tid, name, role, label, evidence, targets)
        row["stances"].append({**stance, **extra})
        if label not in ("unclear", "no_explicit_author_stance"):
            claim = _entry(row["post_id"], "claim", tid, name, role, evidence["text"], evidence, targets)
            claim.update(extra, stance=label)
            claim["signature"] = _signature(row, claim)
            row["claims"].append(claim)
    row["topics"] = sorted(value[0] for value in targets.values())
    if not row["claims"]:
        row.update(analysis_status="abstained", abstention_reason="No resolved position in the model response.")
    elif len(row["claims"]) != len(row["stances"]):
        row.update(analysis_status="partial", abstention_reason="Some targets have no resolved position.")
    try:
        validate_prediction(row, base, targets)
    except ValueError as error:
        raise GroundingError("malformed_output") from error
    for item in row["stances"] + row["claims"]:
        kind = item["id"].split("-")[0]
        item["id"] = kind + "-" + stable_hash([key, item])[:24]
    return row, targets
