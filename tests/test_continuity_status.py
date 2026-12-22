import json
import tracemalloc

from implement_skill import continuity


def _panel(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    home = str(tmp_path / "home")
    d = continuity.panel_dir(str(repo), home)
    (d / "providers").mkdir(parents=True, exist_ok=True)
    return str(repo), home, d


def test_status_tolerates_mixed_old_records(tmp_path):
    repo, home, d = _panel(tmp_path)
    events = d / "events.jsonl"
    events.write_text("\n".join([
        '{"type": "decision"}', "", "   ", "[1, 2]", '"text"', "7", "null",
        '{"note": "no type"}', '{"type": ["odd"]}', "not json",
        '{"type": "decision", "text": "x"}', '{"type": "deci',
    ]))
    before = events.read_bytes()
    assert continuity.status(repo, home)["events"] == {"decision": 2, "?": 2}
    assert len(continuity.load_events(repo, home)) == 8
    assert events.read_bytes() == before


def test_status_tolerates_tail_cut_mid_character(tmp_path):
    repo, home, d = _panel(tmp_path)
    torn = '{"type": "decision", "text": "\u00e9'.encode("utf-8")[:-1]
    (d / "events.jsonl").write_bytes(b'{"type": "decision"}\n' + torn)
    assert continuity.status(repo, home)["events"] == {"decision": 1}


def test_status_ledger_counts_match_splitlines(tmp_path):
    repo, home, d = _panel(tmp_path)
    samples = {"empty": b"", "plain": b"a\nb\n", "mixed": b"a\n\nb\x0cc\r\nd\x1ce"}
    for name, data in samples.items():
        (d / "providers" / f"{name}.md").write_bytes(data)
    assert continuity.status(repo, home)["ledgers"] == {"empty": 0, "plain": 2, "mixed": 6}


def test_status_memory_is_bounded(tmp_path):
    repo, home, d = _panel(tmp_path)
    row = json.dumps({"type": "decision", "text": "x" * 1000}) + "\n"
    (d / "events.jsonl").write_text(row * 4000)
    (d / "providers" / "m.md").write_text(row * 4000)
    continuity.status(repo, home)  # warm imports and caches
    tracemalloc.start()
    try:
        st = continuity.status(repo, home)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert st["events"] == {"decision": 4000}
    assert st["ledgers"] == {"m": 4000}
    assert peak < 1_000_000


def test_status_normalizes_non_string_types_without_duplicate_json_keys(tmp_path):
    repo, home, d = _panel(tmp_path)
    events = [{"type": value} for value in [1, "1", 1.5, "1.5", True, "true", False, "false", None, "null", [], {}, ""]]
    events += [{}]
    (d / "events.jsonl").write_text("\n".join(json.dumps(event) for event in events))
    counts = continuity.status(repo, home)["events"]
    assert counts == {"?": 8, "1": 1, "1.5": 1, "true": 1, "false": 1, "null": 1, "": 1}
    pairs = json.loads(json.dumps(counts), object_pairs_hook=list)
    keys = [key for key, _ in pairs]
    assert len(keys) == len(set(keys))
