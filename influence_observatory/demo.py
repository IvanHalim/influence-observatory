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


def make_content_demo(seed=17):
    """Multi-month, deliberately confounded fixture; never used to train a model."""
    rng = random.Random(seed)
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    posts, scenarios, positive, similar_posts = [], {}, [], []

    def add(account, days, text, url=""):
        post = Post(f"content_{len(posts)+1:04d}", account,
                    start + timedelta(days=days, seconds=rng.randrange(30)), text, url)
        posts.append(post)
        return post.post_id

    subjects = ["library renovation", "river monitoring", "bus timetable", "park restoration"]
    for scenario, a, b, planted, delay in [
        ("exact_duplication", "copy_A", "copy_B", True, 30/86400),
        ("paraphrase", "rewrite_A", "rewrite_B", True, 2),
        ("independent_convergence", "reader_A", "reader_B", False, 4),
        ("ordinary_reposting", "repost_A", "repost_B", False, 1/24),
        ("shared_news", "news_A", "news_B", False, 10/86400),
        ("opposing_viewpoints", "debate_A", "debate_B", False, 1),
        ("recurring_delayed", "delayed_A", "delayed_B", True, 12),
        ("legitimate_volunteers", "volunteer_A", "volunteer_B", True, 20/86400),
    ]:
        scenarios[scenario] = {"accounts": [a, b], "planted_relationship": planted}
        if planted:
            positive.append([a, b])
        for event, subject in enumerate(subjects):
            day = event * 28
            url = f"https://example.org/{scenario}/{event}"
            left = f"The {subject} project publishes its quarterly schedule for public review."
            right = left
            if scenario == "paraphrase":
                left = f"Residents can review the upcoming {subject} schedule at the town hall."
                right = f"Visit the civic center to inspect plans for next season's {subject}."
            elif scenario == "independent_convergence":
                left = f"We need better {subject} plans and transparent public funding."
                right = f"Transparent public funding and better {subject} plans are needed."
            elif scenario == "ordinary_reposting":
                # Many reposts of one item must still contribute only one event.
                left = right = "Public service reminder: the fictional library is open on weekdays."
                url = "https://example.org/repost/notice"
            elif scenario == "shared_news":
                left = right = f"Breaking public bulletin: a new {subject} schedule was announced today."
            elif scenario == "opposing_viewpoints":
                left = f"I support the proposed {subject} plan because the costs are justified."
                right = f"I oppose the proposed {subject} plan because the costs are not justified."
            elif scenario == "recurring_delayed":
                left = f"Public records about {subject} deserve careful review this quarter."
                right = f"This quarter deserves careful review of public records about {subject}."
            elif scenario == "legitimate_volunteers":
                left = right = f"Volunteer invitation: help explain the {subject} consultation this month."
            pa = add(a, day, left, url)
            pb = add(b, day + delay, right, url if scenario != "paraphrase" else "")
            similar_posts.append([pa, pb])
    # Unrelated vocabulary and known >90-day boundary examples.
    for i in range(12):
        add(f"independent_{i % 4}", rng.randrange(100),
            ["Orchids blossom under glass", "Chess puzzles reward patient calculation",
             "Sourdough needs warmth and water", "Distant galaxies emit radio waves"][i % 4] + f". Journal entry {i}.")
    add("boundary_A", 0, "A distant archive releases a unique historical map.")
    add("boundary_B", 100, "A distant archive releases a unique historical map.")
    truth = {"dataset": "Entirely fictional content and temporal scenarios", "seed": seed,
             "target": "Generator-planted recurring relationships, including legitimate volunteers",
             "coordinated_pairs": positive, "similar_post_pairs": similar_posts,
             "scenarios": scenarios,
             "limitation": "Planted relationships are an evaluation target, not an intent judgment. Independent news and opposing viewpoints can score highly."}
    return sorted(posts, key=lambda p: (p.timestamp, p.post_id)), truth
