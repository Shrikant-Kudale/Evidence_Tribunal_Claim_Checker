"""Simple deciders the full rule set is compared against, plus one-change ablations."""
from __future__ import annotations

from collections import Counter
from dataclasses import replace

from tribunal.core.engine import Rules, adjudicate, attach_judgments, cluster_sources
from tribunal.schemas.domain import Stance, Verdict

from .simulator import STRONG, Case

FULL = Rules()


def majority_class(case: Case) -> Verdict:
    """Trivial: always the same answer (classes are balanced, so any one will do)."""
    return Verdict.SUPPORTED


def page_vote(case: Case) -> Verdict:
    """Simple: count pages per side, no clustering, quote check or source strength."""
    stances = Counter(j.stance for j in case.judgments)
    support, refute = stances[Stance.SUPPORTS], stances[Stance.REFUTES]
    if support == refute:
        return Verdict.NOT_ENOUGH if not support else Verdict.DISPUTED
    return Verdict.SUPPORTED if support > refute else Verdict.CONTRADICTED


def version_1(case: Case) -> Verdict:
    """The first release: 5-word duplicates at 0.6, Disputed only for strong-vs-strong or two per side."""
    evidence = attach_judgments(case.passages, case.judgments, STRONG, FULL)
    clusters = cluster_sources(evidence, replace(FULL, shingle_words=5, containment=0.6))
    support = [c for c in clusters if c.stance is Stance.SUPPORTS]
    refute = [c for c in clusters if c.stance is Stance.REFUTES]
    strong_s, strong_r = any(c.strong for c in support), any(c.strong for c in refute)
    if (strong_s and strong_r) or (len(support) >= 2 and len(refute) >= 2):
        return Verdict.DISPUTED
    if len(support) >= 2 and not strong_r and len(refute) < 2:
        return Verdict.SUPPORTED
    if len(refute) >= 2 and not strong_s and len(support) < 2:
        return Verdict.CONTRADICTED
    return Verdict.NOT_ENOUGH


def by_rules(rules: Rules):
    def decide(case: Case) -> Verdict:
        evidence = attach_judgments(case.passages, case.judgments, STRONG, rules)
        return adjudicate(cluster_sources(evidence, rules), rules).verdict
    return decide


LADDER = {"Majority class": majority_class, "Page vote": page_vote, "Version 1 rules": version_1,
          "Tribunal rules": by_rules(FULL)}
ABLATIONS = {
    "Full rules": by_rules(FULL),
    "Without duplicate clustering": by_rules(replace(FULL, cluster_duplicates=False)),
    "Without quote check": by_rules(replace(FULL, check_quotes=False)),
    "Without strong sources": by_rules(replace(FULL, use_strong_sources=False)),
}
