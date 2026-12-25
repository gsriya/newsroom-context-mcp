"""Synthetic news archive with known facts, so context and claim checks can be scored.

Every story has a first report, later updates that revise its key figure, and
near-duplicate wire copies. All people, places and organisations are invented.
"""
import random
from datetime import date, timedelta

from .models import Article

TOPICS = [
    ("council budget", "{org} has approved a budget of £{n} million for {thing}",
     ["Northbridge Council", "Eastmoor Council", "Kestrel Valley Council", "Harlow Fen Council"],
     ["road repairs", "new school places", "social care", "flood defences"]),
    ("rail strike", "{org} says {n} trains a day will be cancelled during the {thing}",
     ["Southline Rail", "Pennine Express", "Coastway Trains", "Metro North"],
     ["weekend walkout", "overtime ban", "48-hour strike", "signal dispute"]),
    ("science", "Researchers at {org} report that {thing} improved results by {n}%",
     ["the Carrow Institute", "Linden University", "the Marsh Laboratory", "Vale Medical School"],
     ["a new battery coating", "a drought-resistant wheat", "a cheaper solar cell", "an early warning blood test"]),
    ("transfer", "{org} have agreed a £{n} million fee for {thing}",
     ["Ashford Rovers", "Kingsmere United", "Dunmore City", "Halston Athletic"],
     ["their new striker", "a teenage midfielder", "the Brazilian defender", "their reserve goalkeeper"]),
    ("earnings", "{org} reported profits of £{n} million after strong sales of {thing}",
     ["Brightwell Foods", "Orrin Telecom", "Calder Home", "Pellow Motors"],
     ["frozen meals", "broadband plans", "garden furniture", "electric vans"]),
]
FIRST = ["Ada", "Marcus", "Priya", "Tom", "Leila", "Owen", "Grace", "Samir", "Hana", "Felix"]
LAST = ["Finch", "Okafor", "Reyes", "Holloway", "Varga", "Brennan", "Iqbal", "Sato", "Wells", "Mbeki"]
ROLES = ["the council leader", "a union spokesperson", "the lead researcher", "the club chairman", "the chief executive"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
FILLER = [
    "The decision follows months of discussion with local groups.",
    "Critics said the plans did not go far enough.",
    "Officials will publish more detail in the coming weeks.",
    "The announcement was welcomed by most residents who spoke to reporters.",
    "Analysts said the figure was higher than many had expected.",
    "A full report is due to be published later this year.",
]


def fmt_date(d: date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def build_archive(n_stories: int = 60, seed: int = 7):
    """Returns (articles, stories). Each story dict holds its facts per version."""
    rng = random.Random(seed)
    articles, stories = [], []
    start = date(2026, 9, 1)
    aid = 0
    used = set()
    for s in range(n_stories):
        topic, template, orgs, things = TOPICS[s % len(TOPICS)]
        # each (organisation, subject) pair is used once, so every story is distinguishable
        free = [(o, t) for o in orgs for t in things if (o, t) not in used]
        org, thing = rng.choice(free)
        used.add((org, thing))
        person = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
        role = ROLES[s % len(ROLES)]
        day0 = start + timedelta(days=rng.randint(0, 90))
        n = rng.randint(12, 95)
        versions = []
        for v in range(rng.randint(2, 4)):          # first report + revisions
            if v:
                n = max(8, n + rng.choice([-1, 1]) * rng.randint(3, 15))
            d = day0 + timedelta(days=3 * v + rng.randint(0, 2))
            quote = rng.choice([
                f"This is the right figure for {thing}",
                f"We have listened and changed our plans for {thing}",
                f"People will see the difference from {thing} quickly",
                f"Nobody wanted to reach this point over {thing}",
            ])
            versions.append({"n": n, "date": d, "quote": quote})
        story = {"id": s, "topic": topic, "org": org, "thing": thing, "person": person,
                 "role": role, "versions": versions}
        stories.append(story)

        for v, ver in enumerate(versions):
            headline = template.format(org=org, n=ver["n"], thing=thing)
            lead = ("UPDATE: " if v else "") + headline + f", it was announced on {fmt_date(ver['date'])}."
            body = (f"{lead} \"{ver['quote']},\" said {person}, {role}. "
                    + " ".join(rng.sample(FILLER, 3)))
            articles.append(Article(id=f"a{aid}", story_id=s, version=v, date=ver["date"],
                                    source="Newsdesk", headline=headline, body=body))
            aid += 1
            for w in range(rng.randint(0, 2)):        # wire copies: same facts, light rewording
                wire_body = body.replace("it was announced", "officials confirmed").replace(" said ", " told reporters, ")
                articles.append(Article(id=f"a{aid}", story_id=s, version=v, date=ver["date"],
                                        source=f"Wire {w + 1}", headline=headline, body=wire_body))
                aid += 1
    rng.shuffle(articles)
    return articles, stories
