"""Local English clause grammar. All parser indices are into *original* text.

Identify a predicate before choosing its argument. A stance governs an object,
whereas a descriptive assertion supplies a subject without a directional label.
Neither branch consults the other profiles' issue catalogs or input labels.
"""

import re

from .ingest import stable_hash
from .narrative import (CONDITION, NAME, OPPOSE, PURPOSE_VERBS, QUOTE_AFTER, QUOTE_BEFORE,
                        REPORT, SUPPORT, UNCERTAIN, _entry, _normal, _quote_ranges, _trim)


AUTHOR = ("author", "author")
UNKNOWN = ("unattributed", "unattributed")
SENTENCE = re.compile(
    r"(?<=[.!?])(?<!\bdr\.)(?<!\bmr\.)(?<!\bms\.)(?<!\bmrs\.)(?<!\bhon\.)(?<!\bprof\.)\s+|[;\n]+", re.I)
CONJUNCTION = re.compile(r"\b(?:but|and|while|whereas)\s+", re.I)
SPEAKER = rf"(?i:i|we|he|she|it|they|you|the (?:city|town|local) council)|{NAME}"
COPULA = r"(?:am|are|is|['’](?:m|re))"
FOR = rf"{SUPPORT}|calls? for|propos(?:e|es|ed)|recommend(?:s|ed)?|{COPULA} in favou?r of"
AGAINST = rf"{OPPOSE}|{COPULA} (?:against|opposed to)"
NEUTRAL = (rf"(?:{COPULA}|remains?) (?:undecided|neutral|indifferent) (?:about|on|toward)|"
           r"(?:have|has|take|takes) no position on")
VERB = re.compile(
    r"(?:(?:now|fully|firmly|strongly|personally|also|explicitly)\s+)?"
    r"(?:(?P<modal>would|could|might|will)\s+)?"
    r"(?:(?P<neg>(?:do|does|did|will) not|(?:do|does|did|ca|wo)n['’]t|cannot|never|no longer|not)\s+)?"
    rf"(?:(?P<for>{FOR})|(?P<against>{AGAINST})|(?P<neutral>{NEUTRAL}))\s+", re.I)
ACTOR = re.compile(rf"(?P<who>{SPEAKER})(?:\s+|(?=['’]))")
REPORTER = re.compile(rf"(?:{SPEAKER})\s+(?i:{REPORT})\b[:,]?\s*(?:(?i:that)\s+)?")
REPORTING_TAIL = re.compile(rf"\b(?:{REPORT}|according to)\b", re.I)
# An explicit object of a public inquiry is an issue, even without an opinion.
INQUIRY = re.compile(
    r"(?:[\w’-]+\s+){1,7}(?:(?:has|have)\s+)?(?:launched|opened|announced|began)\s+"
    r"(?:an? |the )?(?:public )?(?:consultation on|review of|inquiry into|investigation into)\s+", re.I)
CONTINUED_CONDITION = re.compile(r"[(\s]*(?:but\s+)?(?:only\s+if|unless|provided\s+that)\b", re.I)
ADVICE = re.compile(
    r"we\s+(?:should|must)\s+(?:(not|never)\s+)?"
    r"(?=(?:ban|build|fund|adopt|require|introduce|enact|allow|protect|limit|expand|increase|reduce|"
    r"open|close|extend|end|abolish|repeal|raise|lower|provide|create|remove|regulate)\s+\S)", re.I)
PREFIX = re.compile(r"[^\w@#>]*(?:(?:correction|however|but|also|and|yet|instead|yes|no)[:,]?\s+)?", re.I)
LEADING_IF = re.compile(r"(?:if|unless|provided|as long as)\b[^,]{1,300},\s*", re.I)
QUALIFIER = re.compile(
    r"[.!]\s+\(?(?:but )?(?:only if|unless|provided)|,(?!\d)|[!?;]|\b(?:because|since|although|unless|(?:but )?(?:only )?(?:if|when)|provided|providing|"
    r"as long as|on condition|in principle|in order to|during|until|today|tomorrow|yesterday|"
    r"for (?:the )?(?:[A-Z][a-z]+ \d{1,2}|\d{4})|in (?:\d{4}|spring|summer|fall|autumn|winter))\b", re.I)
PURPOSE = re.compile(r"\bto (?:" + "|".join(PURPOSE_VERBS) + r")\b", re.I)
AUXILIARY = re.compile(r"(?<!\s)\s+(?:is|are|was|were|has|have|had|can|cannot|could|will|would|may|might)\s+\S", re.I)
EFFECT = re.compile(
    r"(?<!\s)(?<!\bto)\s+(?:(?:do|does|did)(?:\s+not|n['’]t)\s+)?(?:"
    r"costs?|causes?|creates?|leads?|results?|provides?|produces?|emits?|consumes?|improves?|reduces?|increases?|"
    r"decreases?|affects?|prevents?|threatens?|requires?|protects?|harms?|makes?)\s+(?!of\b)\S", re.I)
UNCLEAR_ACTOR = re.compile(r"\b(?:he|she|it|they|you|we|i|this|that|who|what|someone|according|author)\b", re.I)
PRONOUN = re.compile(
    r"^(?:i|we|us|it|its|they|he|she|her|him|them|you|your|my|our|that|those|these|this|"
    r"his|hers|their|theirs|some|someone|anything|everyone|everything|nothing|nobody|"
    r"here|there|who|what|which|when|where|why|how|if|but|while|although|because|whether|yes|no|not|so)\b", re.I)
GENERIC = re.compile(
    r"(?:(?:new|proposed|other) )?(?:proposal|plan|bill|motion|idea|policy|issue|change|one|measure|amendment)s?"
    r"|(?:dozen|hundred|thousand|million|billion)s?|many|few|several|all|both|most|much|none", re.I)
# A bare institutional actor or a number seldom identifies an issue.
ACTOR_SUBJECT = re.compile(r"\b(?:committees?|councils?|members?|mps?|officials?|representatives?)$", re.I)
EMBEDDED = re.compile(rf"\b(?:{REPORT}|according to|{SUPPORT}|{OPPOSE}|not|never|or|but|who|"
                      r"which|that|is|are|was|were|should|must)\b", re.I)
ARTICLE = re.compile(r"(?:the|an?)\s+", re.I)
# A repeated determiner supplies evidence for two objects. Keep inseparable
# phrases such as 'health and safety rules' intact.
OBJECT_JOIN = re.compile(r"\band\s+(?=(?:the|an?)\s+)", re.I)


def _named(name):
    if not name or UNCLEAR_ACTOR.search(name):
        return UNKNOWN
    return name.strip(), "attributed"


def _voices(text, quotes, base, declared):
    """Keep quotation delimiters out of the claim, and attribution in the source."""
    cursor = 0
    for i, (start, end) in enumerate(quotes):
        before = QUOTE_BEFORE.search(text, max(cursor, start - 300), start)
        after = QUOTE_AFTER.match(text[end:end + 300])
        # In “A.” Jo said, “B.” the name introduces B. Leave it available
        # to the next iteration, even when the first quote has no speaker.
        if after and after["b"] and i + 1 < len(quotes):
            following = quotes[i + 1][0]
            if text[end + after.end():following].strip() in {"", ",", ":"}:
                after = None
        yield cursor, before.start() if before else start, base
        left = _named(before["name"]) if before else UNKNOWN
        right = _named(after["a"] or after["b"]) if after else UNKNOWN
        voice = left if before else right
        if before and after and left != right:
            voice = UNKNOWN
        # A declared quote already represents this exact quoted passage.
        if not declared or _normal(text[start + 1:end - 1]) != declared:
            yield start + 1, end - 1, voice
        cursor = end + (after.end() if after else 0)
    yield cursor, len(text), base


def _clauses(text, start, end):
    """Split only at an independent actor + predicate, never a bare 'and'."""
    cursor = start
    for boundary in SENTENCE.finditer(text, start, end):
        if CONTINUED_CONDITION.match(text, boundary.end(), end):
            continue
        yield from _positions(text, cursor, boundary.start())
        cursor = boundary.end()
    yield from _positions(text, cursor, end)


def _positions(text, start, end):
    # Preserve the scope of conditions and reports across conjunctions.
    if not CONDITION.search(text, start, end) and not REPORTER.search(text, start, end):
        for join in CONJUNCTION.finditer(text, start, end):
            actor = ACTOR.match(text, join.end(), end)
            if actor and VERB.match(text, actor.end(), end):
                yield _trim(text, start, join.start())
                start = join.end()
    yield _trim(text, start, end)


def _argument(text, start, end):
    """Return a bounded phrase, never offset a normalized or rewritten string."""
    start, end = _trim(text, start, end)
    article = ARTICLE.match(text, start, end)
    if article:
        start = article.end()
    while end > start and text[end - 1] in ".,?!:; \t":
        end -= 1
    if not 0 < end - start <= 160:
        return None
    phrase = text[start:end]
    if (not any(c.isalpha() for c in phrase) or len(phrase.split()) > 16
            or PRONOUN.match(phrase) or GENERIC.fullmatch(phrase) or EMBEDDED.search(phrase)
            or re.search(r"[<>{}?!,;:=—]|\b(?:a|an|the|of|to|for|and|in|with|as|on)$", phrase, re.I)):
        return None
    return start, end


def _objects(text, start, end):
    qualifier = QUALIFIER.search(text, start, end)
    if qualifier:
        end = qualifier.start()
    goal = PURPOSE.search(text, start, end)
    if goal and _argument(text, start, goal.start()):
        end = goal.start()
    for join in OBJECT_JOIN.finditer(text, start, end):
        yield _argument(text, start, join.start())
        start = join.end()
    yield _argument(text, start, end)


def _polarity(verb):
    if verb["neg"] and not verb["for"]:
        return "unclear"
    if verb["neutral"]:
        return "explicit_neutrality"
    if (verb["modal"] or "").casefold() in ("would", "could", "might"):
        return "mixed_conditional"
    return "support" if verb["for"] and not verb["neg"] else "opposition"


def _read(text, voice):
    """Yield (argument span, speaker, stance) readings within one clause."""
    start = PREFIX.match(text).end()
    leading = LEADING_IF.match(text, start)
    if leading:
        start = leading.end()
    reporter = REPORTER.match(text, start)
    if reporter:
        start = reporter.end()
        # The reporter need not be the subject of the reported assertion.
        voice = UNKNOWN
    actor = ACTOR.match(text, start)
    verb = VERB.match(text, actor.end()) if actor else None
    advice = ADVICE.match(text, start)
    if verb:
        if actor["who"].casefold() not in {"i", "we"}:
            voice = _named(actor["who"])
        label, obj = _polarity(verb), verb.end()
    elif advice:
        label, obj = "opposition" if advice[1] else "support", advice.end()
    else:
        inquiry = INQUIRY.match(text, start)
        if inquiry and voice == AUTHOR and not leading:
            for span in _objects(text, inquiry.end(), len(text)):
                yield span, voice, "no_explicit_author_stance"
            return
        relation = AUXILIARY.search(text, start) or EFFECT.search(text, start)
        if (relation and voice == AUTHOR and not leading and
                not ACTOR_SUBJECT.search(text, start, relation.start())):
            yield _argument(text, start, relation.start()), voice, "no_explicit_author_stance"
        return
    if REPORTING_TAIL.search(text, obj):
        voice = UNKNOWN
    if CONDITION.search(text):
        if label in {"support", "opposition"}:
            label = "mixed_conditional"
    elif verb:
        # Retain the entire sentence as evidence when predicates share an
        # actor ("I back ... but oppose ..."). Never infer an actor across a
        # reason or other subordinate clause.
        for join in CONJUNCTION.finditer(text, obj):
            other = VERB.match(text, join.end())
            if other:
                qualifier = QUALIFIER.search(text, obj, join.start())
                if qualifier and text[qualifier.start():join.start()].strip() != ",":
                    break
                for span in _objects(text, obj, join.start()):
                    yield span, voice, label
                label, obj = _polarity(other), other.end()
    for span in _objects(text, obj, len(text)):
        yield span, voice, label


def _context_texts(context):
    return [context.get("quoted_text"), context.get("parent_text"),
            *(c.get("text") for c in context.get("linked_context", {}).values())]


def _fields(row):
    context = row["context"]
    text = row["text"] or ""
    quoted = context.get("quoted_text")
    if quoted:
        yield "quoted_text", quoted, _named(context.get("quoted_speaker")), _quote_ranges(quoted)
    linked = context.get("linked_context", {})
    normal = _normal(text)
    if not normal or (quoted and normal == _normal(quoted)):
        return
    shared = (row["post_type"] in {"repost", "share", "retweet"}
              or context.get("repost_of") or re.match(r"^\s*(?:RT\b|>)", text, re.I))
    quotes = _quote_ranges(text)
    # Check for pasted first-person speech outside the explicit quote spans.
    copies = _context_texts(context)
    if quotes and any(copies):
        cuts = [0, *(i for pair in quotes for i in pair), len(text)]
        normal = _normal(" ".join(text[i:j] for i, j in zip(cuts[::2], cuts[1::2])))
    copied = any(_normal(item) in normal for item in copies if item and item.strip())
    ambiguous = row["post_type"] == "quote" and not (quoted or quotes or linked.get("quote_of"))
    yield "text", text, UNKNOWN if shared or copied or ambiguous else AUTHOR, quotes


def _span(field, source, start, end):
    return {"field": field, "start": start, "end": end, "text": source[start:end]}


def _readings(text, voice, sarcastic, issues, check_budget):
    """Keep one occurrence per target in this clause with its first target span."""
    uncertain = sarcastic or UNCERTAIN.search(text)
    readings = {}
    for span, actor, label in _read(text, voice):
        check_budget()
        if not span:
            issues.add("A target or its boundaries are unresolved.")
            continue
        target = _normal(text[slice(*span)])
        if actor == UNKNOWN or uncertain:
            label = "unclear"
        if target in readings:
            previous, span, prior_label = readings[target]
            if prior_label != label or previous != actor:
                label = "unclear"
        readings[target] = actor, span, label
        if len(readings) > 64:
            raise TimeoutError("More than 64 target occurrences in one post.")
    if not readings:
        issues.add("A passage lacks a supported explicit predicate or target.")
    return readings.items()


def extract(row, check_budget):
    """Analyze one eligible source. The caller validates, identifies and groups it."""
    issues = set()
    first = {}
    authored = set()
    # An imported parent can retain punctuation stripped from a pasted
    # sentence. Compare whole clauses only, never infer a new speaker.
    copies = {_normal(s).rstrip(".!?") for s in _context_texts(row["context"]) if s}
    for field, source, base, quotes in _fields(row):
        check_budget()
        if quotes is None:
            issues.add("Ambiguous or unbalanced quotation marks.")
            continue
        sarcastic = UNCERTAIN.search(source.replace("?", " "))
        declared = _normal(row["context"].get("quoted_text", "")) if field == "text" else ""
        for left, right, voice in _voices(source, quotes, base, declared):
            for start, end in _clauses(source, left, right):
                check_budget()
                text = source[start:end]
                if not text.strip(" ,:.!?-"):
                    continue
                evidence = _span(field, source, start, end)
                copied = voice == AUTHOR and copies and _normal(text).rstrip(".!?") in copies
                speaker = UNKNOWN if copied else voice
                for target, (actor, span, label) in _readings(text, speaker, sarcastic, issues, check_budget):
                    if len(row["stances"]) >= 64:
                        raise TimeoutError("More than 64 target occurrences in one post.")
                    target_span = _span(field, source, start + span[0], start + span[1])
                    key = "open-" + stable_hash(target)[:24]
                    def entry(kind, value):
                        item = _entry(row["post_id"], kind, key, *actor, value,
                                      evidence, {key: (target, target, "")})
                        return {**item, "target_evidence": target_span}
                    stance = entry("stance", label)
                    row["stances"].append(stance)
                    first.setdefault(key, stance)
                    if actor == AUTHOR:
                        authored.add(key)
                    if label == "unclear":
                        issues.add("Speaker, polarity or literal meaning is uncertain.")
                    else:
                        row["claims"].append({**entry("claim", text), "stance": label})
    # A reported position alone supplies no explicit position of the author.
    for key, item in first.items():
        if key not in authored:
            marker = _entry(row["post_id"], "stance", key, *AUTHOR, "no_explicit_author_stance",
                            item["evidence"], {key: (item["target"], item["target"], "")})
            row["stances"].append({**marker, "target_evidence": item["target_evidence"]})
    row["topics"] = sorted(item["target"] for item in first.values())
    if not row["claims"]:
        row["analysis_status"] = "abstained"
        if not issues:
            issues.add("No supported English passage.")
    elif issues:
        row["analysis_status"] = "partial"
    row["abstention_reason"] = " ".join(sorted(issues)) or None
    return row
