"""The adjudicator: clusters sources and applies the verdict rules. Pure and deterministic.

The language model only labels each passage. Everything that decides the verdict is here.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..schemas.domain import (Cluster, Confidence, Evidence, Flip, Judgment, Passage, Ruling,
                              Stance, Verdict)
from .text import containment, is_strong, registrable_domain, shingles
from .validation import quote_in_passage


@dataclass(frozen=True)
class Rules:
    shingle_words: int = 3
    containment: float = 0.4
    min_independent: int = 2
    strong_weight: float = 1.5
    conflict_ratio: float = 0.5
    cluster_duplicates: bool = True
    check_quotes: bool = True
    use_strong_sources: bool = True

    @classmethod
    def from_config(cls, config: dict) -> "Rules":
        return cls(
            shingle_words=int(config["duplicate"]["shingle_words"]),
            containment=float(config["duplicate"]["containment"]),
            min_independent=int(config["verdict"]["min_independent"]),
            strong_weight=float(config["verdict"]["strong_weight"]),
            conflict_ratio=float(config["verdict"]["conflict_ratio"]),
        )


def attach_judgments(passages: list[Passage], judgments: list[Judgment], strong_domains: list[str],
                     rules: Rules) -> list[Evidence]:
    """Join model labels to passages. A label with an unverifiable quote becomes neutral."""
    by_id: dict[str, Judgment] = {}
    for judgment in judgments:
        by_id.setdefault(judgment.passage_id, judgment)  # unknown ids are ignored below
    evidence = []
    for passage in passages:
        judgment = by_id.get(passage.id)
        stance, quote, rejected = Stance.NEUTRAL, "", False
        if judgment and judgment.stance is not Stance.NEUTRAL:
            if not rules.check_quotes or quote_in_passage(judgment.quote, passage.text):
                stance, quote = judgment.stance, judgment.quote
            else:
                rejected = True
        evidence.append(Evidence(
            passage=passage, domain=registrable_domain(passage.url),
            strong=is_strong(passage.url, strong_domains), stance=stance, quote=quote,
            quote_rejected=rejected,
        ))
    return evidence


def cluster_sources(evidence: list[Evidence], rules: Rules) -> list[Cluster]:
    """Union-find: same domain or near-duplicate text counts as one source."""
    parent = list(range(len(evidence)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    if rules.cluster_duplicates:
        sets = [shingles(e.passage.text, rules.shingle_words) for e in evidence]
        for i in range(len(evidence)):
            for j in range(i + 1, len(evidence)):
                same_domain = evidence[i].domain and evidence[i].domain == evidence[j].domain
                if same_domain or containment(sets[i], sets[j]) >= rules.containment:
                    parent[find(j)] = find(i)

    groups: dict[int, list[Evidence]] = {}
    for index, item in enumerate(evidence):
        groups.setdefault(find(index), []).append(item)

    clusters = []
    for number, members in enumerate(groups.values(), start=1):
        sides = {m.stance for m in members} - {Stance.NEUTRAL}
        for member in members:
            member.cluster = number
        clusters.append(Cluster(
            id=number,
            stance=sides.pop() if len(sides) == 1 else Stance.NEUTRAL,
            mixed=len({m.stance for m in members} - {Stance.NEUTRAL}) > 1,
            strong=rules.use_strong_sources and any(m.strong for m in members),
            domains=sorted({m.domain for m in members}),
            passage_ids=[m.passage.id for m in members],
        ))
    return clusters


def adjudicate(clusters: list[Cluster], rules: Rules) -> Ruling:
    support = [c for c in clusters if c.stance is Stance.SUPPORTS]
    refute = [c for c in clusters if c.stance is Stance.REFUTES]
    strong_s, strong_r = any(c.strong for c in support), any(c.strong for c in refute)
    counts = {"support_clusters": len(support), "refute_clusters": len(refute)}

    def ruling(verdict: Verdict, confidence: Confidence, rule: str, reason: str) -> Ruling:
        return Ruling(verdict=verdict, confidence=confidence, rule=rule, reason=reason, **counts)

    def weight(side: list[Cluster]) -> float:
        return sum(rules.strong_weight if c.strong else 1.0 for c in side)

    weight_s, weight_r = weight(support), weight(refute)
    if support and refute and min(weight_s, weight_r) >= rules.conflict_ratio * max(weight_s, weight_r):
        return ruling(Verdict.DISPUTED, Confidence.LOW, "R1-conflict",
                      "Independent sources on both sides disagree.")
    for side, other, own, against, strong, verdict, rule, word in (
        (support, refute, weight_s, weight_r, strong_s, Verdict.SUPPORTED, "R2-support", "support"),
        (refute, support, weight_r, weight_s, strong_r, Verdict.CONTRADICTED, "R3-refute", "contradict"),
    ):
        if len(side) >= rules.min_independent and own > against:
            high = strong and not other
            return ruling(verdict, Confidence.HIGH if high else Confidence.MEDIUM, rule,
                          f"{len(side)} independent sources {word} this"
                          + (", including a strong one, with no opposition." if high else "."))
    reason = (f"Fewer than {rules.min_independent} independent sources take a side." if support or refute
              else "No source clearly supports or contradicts this.")
    return ruling(Verdict.NOT_ENOUGH, Confidence.LOW, "R4-insufficient", reason)


def counterfactuals(clusters: list[Cluster], rules: Rules) -> list[Flip]:
    """Which single source, if removed, would change the verdict."""
    base = adjudicate(clusters, rules).verdict
    flips = []
    for cluster in clusters:
        without = adjudicate([c for c in clusters if c.id != cluster.id], rules).verdict
        if without is not base:
            flips.append(Flip(cluster=cluster.id, verdict=without))
    return flips


_PRIORITY = (Verdict.CONTRADICTED, Verdict.DISPUTED, Verdict.COULD_NOT_CHECK, Verdict.NOT_ENOUGH,
             Verdict.SUPPORTED)
_RANK = {Confidence.LOW: 0, Confidence.MEDIUM: 1, Confidence.HIGH: 2}


def combine(rulings: list[Ruling]) -> tuple[Verdict, Confidence, str]:
    """A multi-part claim is only as good as its worst part."""
    if not rulings:
        return Verdict.COULD_NOT_CHECK, Confidence.LOW, "Nothing could be checked."
    verdict = next(v for v in _PRIORITY if any(r.verdict is v for r in rulings))
    deciding = [r for r in rulings if r.verdict is verdict]
    pick = max if verdict is Verdict.CONTRADICTED else min
    chosen = pick(deciding, key=lambda r: _RANK[r.confidence])
    reason = chosen.reason
    if len(rulings) > 1:
        reason = f"{len(deciding)} of {len(rulings)} parts decide this result. {reason}"
    return verdict, chosen.confidence, reason
