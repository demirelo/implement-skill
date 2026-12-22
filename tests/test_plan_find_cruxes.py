"""find_cruxes: the title index must match the pairwise scan it replaced, including ordering."""
import random

from implement_skill import plan
from implement_skill.plan import Crux, Proposal, Slice, find_cruxes


def _proposal(architect, *titles):
    return Proposal(architect=architect,
                    slices=[Slice(id=f"s{i}", title=t) for i, t in enumerate(titles)])


def _pairwise(proposals):
    # the original default implementation, kept as the reference
    def same(a, b):
        return plan._norm(a.title) == plan._norm(b.title)

    cruxes, seen = [], []
    for s in [s for p in proposals for s in p.slices]:
        if any(same(s, t) for t in seen):
            continue
        seen.append(s)
        present = [p.architect for p in proposals if any(same(s, ps) for ps in p.slices)]
        if len(present) != len(proposals):
            absent = [p.architect for p in proposals if p.architect not in present]
            cruxes.append(Crux(topic=f"include slice {s.title!r}?",
                               positions={**{a: "include" for a in present},
                                          **{a: "omit" for a in absent}}))
    return cruxes


def test_index_matches_pairwise_scan_byte_for_byte():
    rng = random.Random(0)
    titles = ["Add cache", "add  CACHE", " Add Cache ", "Add API", "add\tapi", "Docs", "docs", "", "  "]
    for _ in range(300):
        proposals = [_proposal(rng.choice("abc"), *rng.choices(titles, k=rng.randrange(6)))
                     for _ in range(rng.randrange(5))]
        # repr also pins list order, displayed titles and positions insertion order
        assert repr(find_cruxes(proposals)) == repr(_pairwise(proposals))


def test_order_and_first_seen_title_are_preserved():
    p1 = _proposal("claude", "Zeta  Step", "Shared")
    p2 = _proposal("glm", "shared", "Alpha")
    p3 = _proposal("gpt", "ALPHA", "zeta step", "SHARED")
    cruxes = find_cruxes([p1, p2, p3])
    assert [c.topic for c in cruxes] == ["include slice 'Zeta  Step'?", "include slice 'Alpha'?"]
    assert list(cruxes[0].positions.items()) == [
        ("claude", "include"), ("gpt", "include"), ("glm", "omit")]
    assert list(cruxes[1].positions.items()) == [
        ("glm", "include"), ("gpt", "include"), ("claude", "omit")]


def test_duplicate_titles_within_one_proposal_count_once():
    p1 = _proposal("claude", "Add cache", "add CACHE")
    p2 = _proposal("glm")
    assert find_cruxes([p1, p2]) == [
        Crux(topic="include slice 'Add cache'?", positions={"claude": "include", "glm": "omit"})]


def test_duplicate_architect_names_keep_include_position():
    # two proposals share a name and only one has the slice: still a crux, with no "omit" entry
    proposals = [_proposal("claude"), _proposal("claude", "Add cache")]
    assert find_cruxes(proposals) == [
        Crux(topic="include slice 'Add cache'?", positions={"claude": "include"})]


def test_custom_comparator_is_still_used():
    p1 = _proposal("claude", "Cache: redis")
    p2 = _proposal("glm", "Cache: memcached", "Docs")
    cruxes = find_cruxes([p1, p2], same_slice=lambda a, b: a.title[:5] == b.title[:5])
    assert cruxes == [
        Crux(topic="include slice 'Docs'?", positions={"glm": "include", "claude": "omit"})]


def test_default_path_normalizes_each_title_once(monkeypatch):
    calls = []
    norm = plan._norm
    monkeypatch.setattr(plan, "_norm", lambda title: calls.append(title) or norm(title))
    find_cruxes([_proposal(f"a{i}", *(f"Step {j}" for j in range(20))) for i in range(5)])
    assert len(calls) == 100
