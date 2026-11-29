"""Fictional, reproducible data with deliberately separate generator labels."""

from datetime import datetime, timedelta, timezone
from itertools import combinations
import random

from .core import Post


def make_demo(seed=17):
    rng = random.Random(seed)
    start = datetime(2026, 1, 12, 0, 0, tzinfo=timezone.utc)
    posts = []

    def add(account, seconds, text, url):
        posts.append(Post(f"post_{len(posts)+1:04d}", f"acct_{account:03d}",
                          start + timedelta(seconds=seconds), text, url))

    topics = ["library hours", "river measurements", "bus timetable", "park maintenance", "weather"]
    # Independent accounts: heterogeneous posting volume, shared popular topics.
    for account in range(1, 31):
        for index in range(rng.randint(7, 14)):
            story = rng.randrange(40)
            topic = topics[story % len(topics)]
            add(account, rng.randrange(36*3600), f"Reading about {topic}; note {account}-{index}.",
                f"https://example.org/stories/{story}")
    for account in range(41, 45):
        for index in range(30):
            add(account, rng.randrange(36*3600), f"Weather digest {account}-{index}.",
                f"https://example.org/weather/{rng.randrange(12)}")

    # Eight repeated objects, six synchronized accounts: mechanical coordination.
    for event in range(8):
        seconds = (3 + 3*event) * 3600 + 600
        for account in range(31, 37):
            add(account, seconds + rng.randint(0, 25),
                f"Harborbridge river report {event}: read the published measurements.",
                f"https://example.org/river/{event}?utm_source=account{account}")

    # Legitimate volunteer notices also produce coordination. Same detector!
    for event in range(6):
        seconds = (2 + 4*event) * 3600 + 900
        for account in range(37, 41):
            add(account, seconds + rng.randint(0, 35),
                f"Community volunteers: park cleanup notice {event}. Everyone is welcome.",
                f"https://example.org/volunteers/{event}")

    # One popular announcement is shared quickly by many independent accounts.
    for account in range(1, 16):
        add(account, 12*3600 + rng.randint(0, 40),
            "The fictional library announced new opening hours today.",
            "https://example.org/library-hours")
    # One person repeating it does not create extra distinct shared objects.
    for index in range(5):
        add(1, 12*3600 + index*3, "Library hours reminder for readers.",
            "https://example.org/library-hours")

    groups = {"synchronized_example": [f"acct_{i:03d}" for i in range(31,37)],
              "legitimate_volunteers": [f"acct_{i:03d}" for i in range(37,41)]}
    pairs = [list(pair) for members in groups.values() for pair in combinations(members, 2)]
    truth = {"dataset": "Entirely synthetic; no real accounts or events", "seed": seed,
             "groups": groups, "coordinated_pairs": pairs,
             "target": "Repeated synchronized sharing, including legitimate coordination",
             "limitation": "Generator labels do not measure deception, intent, sponsorship or impact."}
    return sorted(posts, key=lambda p: (p.timestamp, p.post_id)), truth
