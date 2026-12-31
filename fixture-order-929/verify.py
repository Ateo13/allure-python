"""Cross-check raw Allure JSON and generated Report 2 against recorded events."""

import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path


def read(p):
    return json.loads(p.read_bytes())


def case(d):
    return re.search(r"test_(c\d{4})", d["fullName"])[1]


def check(folder, baseline=False):
    p = Path(folder)
    data = {}
    for f in p.glob("trace.*"):
        batch = read(f)
        assert not set(data) & set(batch)
        data.update(batch)
    specs = read(Path("ten/cases.json"))
    cases = {
        d["uuid"]: case(d)
        for f in (p / "raw").glob("*-result.json")
        if (d := read(f))["status"] == "passed"
    }
    assert len(cases) == len(data) == 1000
    assert set(cases.values()) == set(data)
    groups = defaultdict(list)
    for f in (p / "raw").glob("*-container.json"):
        g = read(f)
        assert len(g["children"]) == 1
        groups[cases[g["children"][0]]].append(g)
    reports = {
        case(d): d
        for f in (p / "report/data/test-cases").glob("*.json")
        if (d := read(f))["status"] == "passed"
    }
    assert set(reports) == set(data)
    rows = []

    masks = set()
    for key, e in sorted(data.items()):
        spec = specs[key]
        r = reports[key]
        assert len(groups[key]) == 10
        ranks = [v[0] for v in e["before"]]
        assert len(ranks) == len(set(ranks)) == len(e["post"]) == 10
        assert set(ranks) == set(spec["names"])
        assert ranks == e["actual_before"]
        assert e["post"] == e["actual_after"]
        assert [x[0].split("::")[0] for x in e["after"]] == e["post"]
        scopes = [v[1] for v in e["before"]]
        assert scopes == spec["scopes"]
        for i, parents in enumerate(spec["edges"]):
            for j in parents:
                assert ranks.index(spec["names"][j]) < ranks.index(spec["names"][i])
        starts = [v[1] for v in e["raw_before"]]
        mask = sum(1 << j for j in range(9) if starts[j] != starts[j + 1])
        assert starts == [v[2] for v in e["before"]]
        assert mask == spec["mask"], (key, mask, spec["mask"])
        if spec["category"] == "mixed":
            masks.add(mask)
        row = dict(
            case=key,
            scenario=spec["category"],
            scopes=" ".join(scopes),
            dependency_edges=sum(map(len, spec["edges"])),
            start_groups=len(set(starts)),
            raw_start_offsets_ms=" ".join(str(x - starts[0]) for x in starts),
        )
        changes = []
        nested = nonzero = 0
        for phase in ("before", "after"):
            expected = [x[0] for x in e[phase]]
            items = [s for g in groups[key] for s in g.get(phase + "s", [])]
            view = r[phase + "Stages"]
            observed = [x["name"] for x in view]
            samples = e["raw_" + phase]
            assert expected == [x[0] for x in samples]
            assert (
                sorted(observed) == sorted(expected) == sorted(x["name"] for x in items)
            )
            assert len(expected) == 10
            raw = {s[0]: s for s in samples}
            rendered = {s["name"]: s for s in view}
            if not baseline:
                assert len(set(s["start"] for s in items)) == len(items), (
                    key,
                    phase,
                    "ties",
                )
                assert [
                    s["name"] for s in sorted(items, key=lambda x: x["start"])
                ] == expected, (key, phase, "wrong JSON")
            for s in items:
                b = rendered[s["name"]]
                name, x, y, steps = raw[s["name"]]
                assert b["status"] == s["status"] == "passed"
                a = s["start"]
                z = s["stop"]
                assert y - x == z - a == b["time"]["duration"] >= 0
                assert b["time"]["start"] == a and b["time"]["stop"] == z
                changes.append(a - x)
                nonzero += int(y > x)
                assert len(steps) == len(s.get("steps", [])) == len(b.get("steps", []))
                for (nm, t1, t2), step, v in zip(
                    steps, s.get("steps", []), b.get("steps", [])
                ):
                    assert nm == step["name"] == v["name"]
                    assert step["start"] - t1 == step["stop"] - t2 == a - x
                    assert v["time"]["duration"] == t2 - t1
                    nested += 1
            row.update(
                {
                    phase + "_pytest": " ".join(expected),
                    phase + "_report": " ".join(observed),
                    phase + "_ok": expected == observed,
                }
            )
        assert nested == 20
        row.update(
            order_ok=row["before_ok"] and row["after_ok"],
            nonzero_durations=nonzero,
            nested_steps=nested,
            shift_min_ms=min(changes),
            shift_max_ms=max(changes),
        )
        rows.append(row)
    assert masks == set(range(1, 511))
    print(
        folder,
        len(rows),
        "wrong",
        Counter(r["scenario"] for r in rows if not r["order_ok"]),
        "before/after",
        *[sum(not r[k + "_ok"] for r in rows) for k in ("before", "after")],
        "shift",
        min(r["shift_min_ms"] for r in rows),
        max(r["shift_max_ms"] for r in rows),
        "nonzero",
        sum(r["nonzero_durations"] for r in rows),
        "distinct starts",
        Counter(r["start_groups"] for r in rows),
        "5-scope layouts",
        len(set(r["scopes"] for r in rows if r["scenario"] == "scopes")),
    )
    with open(p / "summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
    if not baseline:
        assert all(r["order_ok"] for r in rows)


if __name__ == "__main__":
    check(sys.argv[1], baseline="--baseline" in sys.argv)
