import pytest

from independent_reports import PAIRS
from tribunal.core.engine import Rules, adjudicate, attach_judgments, cluster_sources, combine, counterfactuals
from tribunal.schemas.domain import Judgment, Passage, Ruling, Stance

RULES = Rules()


@pytest.mark.parametrize("sides, verdict, confidence", [
    ([("supports", True), ("supports", False)], "supported", "high"),
    ([("supports", False), ("supports", False)], "supported", "medium"),
    ([("refutes", True), ("refutes", False)], "contradicted", "high"),
    ([("supports", True)], "not_enough_evidence", "low"),
    ([("supports", True), ("refutes", True)], "disputed", "low"),
    ([("supports", False)] * 2 + [("refutes", False)] * 2, "disputed", "low"),
    ([("supports", False)] * 2 + [("refutes", True)], "disputed", "low"),
    ([("supports", False)] * 2 + [("refutes", False)], "disputed", "low"),
    ([("supports", False)] * 3 + [("refutes", False)], "supported", "medium"),
    ([("supports", False), ("refutes", False)], "disputed", "low"),
    ([("neutral", True)], "not_enough_evidence", "low"),
    ([], "not_enough_evidence", "low"),
])
def test_verdict_table(cluster, sides, verdict, confidence):
    ruling = adjudicate([cluster(s, strong) for s, strong in sides], RULES)
    assert (ruling.verdict.value, ruling.confidence.value) == (verdict, confidence)


WIRE = "the lakeside library will close permanently next month because its funding has ended"


def _passages(texts):
    return [Passage(id=f"p{i}", url=f"https://site{i}.example/x", text=t) for i, t in enumerate(texts)]


def _judge(passages, stance=Stance.SUPPORTS):
    return [Judgment(passage_id=p.id, stance=stance, quote="library will close permanently") for p in passages]


def test_reprints_on_different_domains_count_once():
    passages = _passages([WIRE, "Breaking " + WIRE, WIRE + " share this"])
    clusters = cluster_sources(attach_judgments(passages, _judge(passages), [], RULES), RULES)
    assert len(clusters) == 1
    assert adjudicate(clusters, RULES).verdict.value == "not_enough_evidence"


def test_same_domain_counts_once():
    passages = [Passage(id=str(i), url=f"https://news.site.co.uk/{i}", text=t)
                for i, t in enumerate(["first account of the library will close permanently story here",
                                       "entirely different words saying the library will close permanently soon"])]
    assert len(cluster_sources(attach_judgments(passages, _judge(passages), [], RULES), RULES)) == 1


def test_invented_quote_is_discarded():
    passages = _passages([WIRE])
    judged = [Judgment(passage_id="p0", stance=Stance.SUPPORTS, quote="the mayor confirmed every word of this")]
    evidence = attach_judgments(passages, judged, [], RULES)
    assert evidence[0].stance is Stance.NEUTRAL and evidence[0].quote_rejected


def test_unknown_passage_ids_are_ignored():
    evidence = attach_judgments(_passages([WIRE]), [Judgment(passage_id="zz", stance=Stance.REFUTES, quote=WIRE)], [], RULES)
    assert evidence[0].stance is Stance.NEUTRAL


def test_counterfactual_names_the_load_bearing_source(cluster):
    clusters = [cluster("supports", True), cluster("supports"), cluster("neutral")]
    flips = counterfactuals(clusters, RULES)
    assert {f.cluster for f in flips} == {clusters[0].id, clusters[1].id}
    assert all(f.verdict.value == "not_enough_evidence" for f in flips)


@pytest.mark.parametrize("parts, expected", [
    (["supported", "contradicted"], "contradicted"), (["supported", "disputed"], "disputed"),
    (["supported", "could_not_check"], "could_not_check"), (["supported", "not_enough_evidence"], "not_enough_evidence"),
    (["supported", "supported"], "supported"), ([], "could_not_check"),
])
def test_worst_part_decides(parts, expected):
    rulings = [Ruling(verdict=v, confidence="medium", rule="x", reason="r") for v in parts]
    assert combine(rulings)[0].value == expected


def test_lightly_edited_copy_is_still_one_source():
    edited = WIRE.replace("permanently", "for good").replace("funding", "money")
    passages = _passages([WIRE, edited])
    assert len(cluster_sources(attach_judgments(passages, _judge(passages), [], RULES), RULES)) == 1


@pytest.mark.parametrize("first, second", PAIRS)
def test_separately_written_reports_stay_separate(first, second):
    passages = _passages([first, second])
    assert len(cluster_sources(attach_judgments(passages, _judge(passages), [], RULES), RULES)) == 2
