"""Seeded synthetic evidence sets for testing the DECISION RULES (not real-world accuracy).

Each case has a hidden true label. Independent origins write about it with limited reliability,
some are reprinted on other domains, and the simulated judge sometimes mislabels a passage.
The assumptions below shape every result; change them and the numbers change.
"""
from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass

from tribunal.schemas.domain import Judgment, Passage, Stance, Verdict

LABELS = [Verdict.SUPPORTED, Verdict.CONTRADICTED, Verdict.DISPUTED, Verdict.NOT_ENOUGH]
STRONG = ["strong.example"]

ASSUMPTIONS = {
    "strong_origin_accuracy": 0.92, "weak_origin_accuracy": 0.75, "strong_origin_share": 0.35,
    "origin_silent_rate": 0.20, "max_reprints": 4, "reprint_probability": 0.35,
    "judge_error_rate": 0.06, "max_edited_words_per_reprint": 6, "fabricated_quote_share_of_errors": 0.8,
}


def _reprint(rng: random.Random, text: str) -> str:
    """A copy with a new lead-in and a few edited words, as real syndication does."""
    words = text.split()
    for position in rng.sample(range(len(words)), rng.randint(0, a_edits())):
        words[position] = f"e{rng.randrange(100_000)}"
    return " ".join([*_words(rng, rng.randint(0, 6)).split(), *words])


def a_edits() -> int:
    return int(ASSUMPTIONS["max_edited_words_per_reprint"])


@dataclass(frozen=True)
class Case:
    truth: Verdict
    passages: list[Passage]
    judgments: list[Judgment]


def _words(rng: random.Random, count: int) -> str:
    return " ".join(f"w{rng.randrange(100_000)}" for _ in range(count))


def make_case(seed: int, index: int) -> Case:
    digest = hashlib.sha256(f"{seed}:{index}".encode()).digest()
    rng = random.Random(int.from_bytes(digest[:8], "big"))
    truth = LABELS[index % len(LABELS)]  # balanced classes
    a = ASSUMPTIONS
    if truth is Verdict.NOT_ENOUGH:  # nobody knows; often one rumour that gets copied around
        stances = [Stance.NEUTRAL] * rng.randint(1, 3)
        if rng.random() < 0.7:
            stances.append(rng.choice([Stance.SUPPORTS, Stance.REFUTES]))
        strong_flags = [rng.random() < 0.1 for _ in stances]
        reprint_p = 0.6
    else:
        count = rng.randint(2, 5)
        strong_flags = [rng.random() < a["strong_origin_share"] for _ in range(count)]
        stances = []
        for position, strong in enumerate(strong_flags):
            if truth is Verdict.DISPUTED:
                stance = Stance.SUPPORTS if position % 2 == 0 else Stance.REFUTES
            else:
                right = Stance.SUPPORTS if truth is Verdict.SUPPORTED else Stance.REFUTES
                wrong = Stance.REFUTES if right is Stance.SUPPORTS else Stance.SUPPORTS
                accuracy = a["strong_origin_accuracy" if strong else "weak_origin_accuracy"]
                stance = right if rng.random() < accuracy else wrong
            stances.append(Stance.NEUTRAL if rng.random() < a["origin_silent_rate"] else stance)
        reprint_p = a["reprint_probability"]

    passages, judgments, serial = [], [], 0
    for origin, (stance, strong) in enumerate(zip(stances, strong_flags)):
        text = _words(rng, 40)
        copies = 1 + (rng.randint(1, a["max_reprints"]) if rng.random() < reprint_p else 0)
        for copy in range(copies):
            serial += 1
            host = f"desk{origin}.strong.example" if strong and copy == 0 else f"site{index}-{serial}.example"
            body = text if copy == 0 else _reprint(rng, text)
            pid = f"p{serial}"
            passages.append(Passage(id=pid, url=f"https://{host}/a", text=body))
            label, quote = stance, " ".join(text.split()[:8])
            if rng.random() < a["judge_error_rate"]:
                label = rng.choice([s for s in Stance if s is not stance])
                if rng.random() < a["fabricated_quote_share_of_errors"]:
                    quote = _words(rng, 8)
            judgments.append(Judgment(passage_id=pid, stance=label, quote="" if label is Stance.NEUTRAL else quote))
    order = list(range(len(passages)))
    rng.shuffle(order)
    return Case(truth, [passages[i] for i in order], judgments)
