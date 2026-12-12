"""Case-specific English codebook for parliamentary business and Commons Library notices."""

import hashlib
import json
from functools import lru_cache
from pathlib import Path
import re


CODEBOOK_VERSION = "uk-parliament-business-en/2"
BACKEND = {
    "name": "parliament-business", "revision": "2", "kind": "procedural rules and curated case readings",
    "score_semantics": "bill-notice template matches and curated, source-anchored interpretations",
    "scope": ("English rules identify named Bills in chamber notices and research briefing links shared by "
              "two unofficial feeds. A scheduled item describes planned business. A reported decision requires "
              "explicit outcome wording. Seven committee and summit posts also carry curated readings of the "
              "speaker, stance or frame. Each reading is identified in the source evidence."),
}
ANALYSIS_LANGUAGE = ("English metadata or, when missing, a matched English notice template or a curated English "
                     "passage checked against the original post. Source language metadata is preserved.")
GROUPING = ("Recurring notices share a named Bill, chamber, procedural status and stage. Briefing links also "
            "require the same publication, session and title qualifier. A curated candidate narrative links two "
            "committee notices through the action of scrutinising AI and the concern about potential risks.")

# Keep the catalog fixed and versioned; e.g. "energy bills" in an agenda is a
# discussion of prices, not a named Bill. Aliases are restricted to observed tags.
BILLS = {
    "Armed Forces Bill": "#ArmedForcesBill",
    "Commonhold and Leasehold Reform Bill": None,
    "Courts and Tribunals Bill": "#CourtsAndTribunalsBill",
    "Cyber Security and Resilience Bill": "#CyberSecurityBill",
    "Energy Independence Bill": None,
    "European Partnership Bill": None,
    "Finance Bill": None,
    "Health Bill": "#HealthBill",
    "Highways (Financing) Bill": None,
    "Malvern Hills Bill": "#MalvernHillsBill",
    "Northern Ireland Troubles Bill": "#NorthernIrelandTroublesBill",
    "Public Office (Accountability) Bill": "#PublicOfficeBill",
    "Railways Bill": "#RailwaysBill",
    "Representation of the People Bill": "#RepresentationOfThePeopleBill",
    "Sporting Events Bill": "#SportingEventsBill",
}
TARGETS = {}
for name, tag in BILLS.items():
    key = "bill-" + "-".join(re.findall(r"[a-z]+", name.lower())[:-1])
    alternatives = "|".join(re.escape(s) for s in (name, tag) if s)
    TARGETS[key] = (name, name, rf"(?<![\w#])(?:{alternatives})(?!\w)")
PATTERNS = {key: re.compile(pattern, re.I) for key, (_, _, pattern) in TARGETS.items()}
TARGETS.update({
    "ai-risk-scrutiny": ("scrutiny of AI risks", "AI risk and oversight", "curated source passages"),
    "early-years-provision": ("consistent, accessible early years provision", "Early years provision", "curated source passages"),
    "ukrainian-sovereignty": ("Ukrainian sovereignty", "Parliamentary summit on Ukraine", "curated source passages"),
})

ACCOUNTS = {
    ("bluesky", "houseoflords.parliament.uk"): "House of Lords",
    ("bluesky", "did:plc:iczpn46pirnk47dplurl6tza"): "House of Lords",
    ("bluesky", "houseofcommons.parliament.uk"): "House of Commons",
    ("bluesky", "did:plc:drahi7mf5vqxcmuablg6azub"): "House of Commons",
    ("bluesky", "commonslibrary.bsky.social"): "Library mirror",
    ("bluesky", "did:plc:e2smljamzhi57im7pnrf6hmi"): "Library mirror",
    ("mastodon", "commonslibrary@mastodon.me.uk"): "Library mirror",
}

LORDS_HEADER = re.compile(r"^[^\w\n]*#HouseOfLords from \d{1,2}(?:[.:]\d{2})?[ap]m includes:[^\S\n]*$", re.I | re.M)
COMMONS_HEADER = re.compile(r"^MPs will be debating:[^\S\n]*$", re.I | re.M)
COMMONS_STAGE = re.compile(r":\s*(first reading|second reading|third reading|report stage|committee(?: stage)?(?: \(day \d+\))?)\.?$", re.I)
BRIEFING = re.compile(
    r"\s*(?:\[HL\]\s+)?(?P<session>\d{4}-\d{2})(?:\s*(?:-|:)\s*(?P<qualifier>Progress of the bill))?\s+"
    r"https://commonslibrary\.parliament\.uk/research-briefings/(?P<publication>cbp-\d+)/?\s*$", re.I)
DECISION = re.compile(r"(?:The )?(?P<house>House of Lords|House of Commons|Lords|Commons) "
                      r"(?P<verb>passed|rejected|agreed to|did not agree to|voted for|voted against) (?:the )?$", re.I)
# Substitute a token for each matched Bill in a source sentence before parsing
# a closed list of objects. This prevents qualifiers or negations from silently
# entering the same group as an unqualified notice.
OBJECTS = r"(?P<objects>(?:the )?@\d+(?: and (?:the )?@\d+)*)"
SUBJECT = r"(?:In bills, )?(?:members|the (?:Lords|House|Commons)|MPs) "
ACTIVE = re.compile(SUBJECT + r"(?P<verb>will scrutinise|scrutinise|will debate|will consider Commons amendments to) " + OBJECTS, re.I)
PASSIVE = re.compile(r"(?P<verb>further examination of|tidy up of|consideration of Commons amendments to) " + OBJECTS, re.I)
STAGES = {
    "will scrutinise": ("scheduled", "scrutiny"), "scrutinise": ("scrutiny notice", "scrutiny"),
    "will debate": ("scheduled", "debate"), "will consider commons amendments to": ("scheduled", "Commons amendments"),
    "further examination of": ("scheduled", "further examination"), "tidy up of": ("scheduled", "tidy up"),
    "consideration of commons amendments to": ("scheduled", "Commons amendments"),
}


def _publisher(account):
    if not isinstance(account, str):
        return None
    try:
        identity = json.loads(account)
    except ValueError:
        # Non-account-mode imports retain a bare source ID.
        return next((speaker for (_, handle), speaker in ACCOUNTS.items() if handle == account.casefold()), None)
    if not (isinstance(identity, list) and len(identity) == 2 and all(isinstance(s, str) for s in identity)):
        return None
    platform, handle = (s.casefold() for s in identity)
    return ACCOUNTS.get(("bluesky" if platform == "bsky" else platform, handle))


def _bill_matches(text):
    return sorted((m.start(), m.end(), key) for key, pattern in PATTERNS.items() for m in pattern.finditer(text))


def _agenda(text, house):
    header = LORDS_HEADER.match(text) if house == "House of Lords" else COMMONS_HEADER.match(text)
    if not header:
        return
    for line in re.finditer(r"[^\n]+", text[header.end():]):
        item = line.group().strip()
        if not item:
            continue
        if not item.startswith(("🟥", "•")):
            break
        item = item[1:].strip()
        for start, end, key in _bill_matches(item):
            if start:
                continue
            tail = item[end:].strip()
            if tail in ("", "."):
                stage = "agenda listing"
            else:
                match = COMMONS_STAGE.fullmatch(tail)
                if not match:
                    continue
                stage = match[1].lower()
            # Include the scheduling predicate and the target in one verifiable
            # passage. Other list items can occur between them.
            yield key, header.start(), header.end() + line.end(), "scheduled", stage, []


def _proceedings(text, house):
    for sentence in re.finditer(r"[^.!?\n]+(?:[.!?]|$)", text):
        passage = sentence.group().strip()
        if passage.endswith("?"):
            continue
        phrase = passage.removesuffix(".").lstrip("📃 ")
        matches = _bill_matches(phrase)
        if not matches or len({key for _, _, key in matches}) < len(matches):
            continue
        start = sentence.start() + sentence.group().index(phrase)
        end = sentence.end()
        if len(matches) == 1:
            left, right, key = matches[0]
            decision = DECISION.fullmatch(phrase[:left])
            if decision and not phrase[right:] and house.casefold().endswith(decision["house"].casefold()):
                # A recorded result only recurs on the same dated post day;
                # sharing a Bill name does not make two decisions identical.
                yield key, start, end, "reported decision", decision["verb"].lower(), []
                continue
        masked = phrase
        for index in reversed(range(len(matches))):
            left, right, _ = matches[index]
            masked = masked[:left] + f"@{index}" + masked[right:]
        active = ACTIVE.fullmatch(masked)
        if active:
            clauses = [active]
        elif re.search(r" (?:is|are) (?:also )?scheduled$", masked, re.I):
            body = re.sub(r" (?:is|are) (?:also )?scheduled$", "", masked, flags=re.I)
            clauses = [PASSIVE.fullmatch(part) for part in re.split(r", (?:and )?", body)]
            if not all(clauses):
                continue
        else:
            continue
        for clause in clauses:
            status, stage = STAGES[clause["verb"].lower()]
            for i in re.findall(r"@(\d+)", clause["objects"]):
                yield matches[int(i)][2], start, end, status, stage, []


def _briefing(text):
    matches = _bill_matches(text)
    if len(matches) != 1:
        return
    left, right, key = matches[0]
    suffix = BRIEFING.fullmatch(text[right:])
    if suffix and text[:left].strip().casefold() in ("", "the"):
        detail = [suffix["publication"].lower(), suffix["session"], (suffix["qualifier"] or "").lower()]
        yield key, left, len(text.rstrip()), "briefing link", "research briefing", detail


def group_label(claim):
    if claim["signature"][0] == "action-purpose":
        return "Committee scrutiny of potential risks from increasingly capable AI systems"
    _, key, publisher, status, stage, detail = claim["signature"]
    title = TARGETS[key][0]
    if status == "briefing link":
        return f"{title} · shared Commons Library briefing {detail[0].upper()}"
    return f"{title} · {publisher} · {status} · {stage}"


@lru_cache(maxsize=1)
def _case_readings():
    return json.loads(Path(__file__).with_name("parliament_readings.json").read_text(encoding="utf-8"))


def _apply_reading(row, entry):
    reading = _case_readings().get(row["source_post_id"])
    if not reading:
        return False
    identity = row["account_id"]
    expected = json.dumps(["bluesky", reading["account"]], separators=(",", ":"))
    if identity not in (reading["account"], expected) or not row["post_id"].startswith("bluesky:"):
        return False
    if row["post_type"] not in {"original", "reply"} or hashlib.sha256(row["text"].encode()).hexdigest() != reading["sha256_utf8"]:
        return False
    row["reading_basis"] = "Curated case reading. The source account, record and exact text were checked against the frozen snapshot."
    for item in reading["passages"]:
        start, end = item["span"]
        passage = row["text"][start:end]
        if passage != item["passage"]:
            raise ValueError("The curated evidence span differs from the saved passage")
        evidence = {"field": "text", "start": start, "end": end, "text": passage}
        key, speaker, stance = item["target"], item["speaker"], item["stance"]
        role = "author" if speaker == "author" else "attributed"
        def annotation(kind, label):
            return entry(row["post_id"], kind, key, speaker, role, label, evidence, TARGETS)
        claim = annotation("claim", passage)
        signature = ["action-purpose", key, speaker, item["thread"]] if "thread" in item else []
        claim.update(stance=stance, signature=signature)
        row["topics"].append(TARGETS[key][1])
        row["claims"].append(claim)
        row["stances"].append(annotation("stance", stance))
        row["frames"].extend(annotation("frame", label) for label in item["frames"])
    row["topics"] = sorted(set(row["topics"]))
    return True


def analyze_content(row, entry):
    text = row["text"] or ""
    if _apply_reading(row, entry):
        return row
    publisher = _publisher(row["account_id"])
    shared = row["post_type"] in {"repost", "retweet", "share", "quote"} or bool(
        row["context"].get("quote_of") or row["context"].get("quoted_text"))
    if any(mark in text for mark in ('"', '“', '”')):
        row.update(analysis_status="abstained", abstention_reason="Quoted passages are outside the chamber-notice templates.")
        return row
    if not publisher or shared:
        row.update(analysis_status="abstained", abstention_reason="Outside the registered chamber and briefing-feed author templates.")
        return row
    matches = _bill_matches(text)
    row["topics"] = sorted({TARGETS[key][1] for _, _, key in matches})
    if publisher == "Library mirror":
        events = _briefing(text)
    else:
        events = [*_agenda(text, publisher), *_proceedings(text, publisher)]
    for key, start, end, status, stage, detail in events:
        evidence = {"field": "text", "start": start, "end": end, "text": text[start:end]}
        stance = "no_explicit_author_stance"
        claim = entry(row["post_id"], "claim", key, "author", "author", evidence["text"], evidence, TARGETS)
        if status == "reported decision":
            detail = [(row["timestamp"] or "")[:10] or row["post_id"]]
        claim.update(stance=stance, signature=["parliament-notice", key, publisher, status, stage, detail],
                     procedure={"notice": status, "stage": stage})
        row["claims"].append(claim)
        row["stances"].append(entry(row["post_id"], "stance", key, "author", "author", stance, evidence, TARGETS))
    if not row["claims"]:
        reason = ("A cataloged Bill is mentioned without a recognized procedural or briefing statement." if matches
                  else "No named Bill from the parliamentary codebook was found.")
        row.update(analysis_status="abstained", abstention_reason=reason)
    return row
