"""Generate ten-fixture tests. No test parameters or implicit pytest fixtures."""

import itertools
import json
import random
from pathlib import Path

rng = random.Random(929)
levels = ["session", "package", "module", "class", "function"]


def distributions(total):
    return [
        tuple(y - x for x, y in zip((0,) + s, s + (total,)))
        for s in itertools.combinations(range(1, total), 4)
    ]


def layout(k, n):
    if k <= 760:
        return ["function"] * n
    choices = distributions(n)
    return [
        s for s, c in zip(levels, choices[(k - 761) % len(choices)]) for _ in range(c)
    ]


def make_graph(n):
    edges = []
    for i in range(n):
        edges.append([j for j in range(i) if rng.random() < 0.42])
    return edges


def materialize(folder):
    root = Path(folder)
    root.mkdir(exist_ok=True, parents=True)
    (root / "__init__.py").touch()
    specs = {}
    seen = set()
    n = 10
    for k in range(1, 1001):
        category = "tied" if k <= 250 else "mixed" if k <= 760 else "scopes"
        mask = (
            0
            if k <= 250
            else k - 250
            if k <= 760
            else [0, 511, 341, 170, rng.randint(1, 510)][(k - 761) % 5]
        )
        if k == 251:
            mask = 170
        if k == 420:
            mask = 1
        scopes = layout(k, n)
        if k == 761:
            scopes = [x for x in levels for _ in range(2)]
        if (
            k > 761
            and layout(k, n) == [x for x in levels for _ in range(2)]
            and k < 887
        ):
            scopes = layout(761, n)
        while True:
            graph = make_graph(n)
            sig = json.dumps([scopes, graph, mask])
            if sig not in seen:
                break
        seen.add(sig)
        names = [f"fx_{v:02d}" for v in rng.sample(range(1, n + 1), n)]
        key = f"c{k:04d}"
        specs[key] = dict(
            category=category, mask=mask, scopes=scopes, edges=graph, names=names
        )
        lines = ["import pytest", "import allure", "from matrix_clock import stage", ""]
        blocks = []
        for i, name in enumerate(names):
            args = ", ".join(names[j] for j in graph[i])
            blocks.append(
                [
                    f'@pytest.fixture(scope="{scopes[i]}")',
                    f"def {name}({args}):",
                    f'    stage("{key}", "{name}", "before")',
                    f"    yield {i}",
                    f'    stage("{key}", "{name}", "after")',
                    "",
                ]
            )
        rng.shuffle(blocks)
        for block in blocks:
            lines += block
        args = names.copy()
        rng.shuffle(args)
        label = f"{category} {key}"
        lines += [
            "class TestTen:",
            f'    @allure.title("{label}")',
            f"    def test_{key}(self, " + ", ".join(args) + "):",
            "        assert sorted([" + ", ".join(names) + f"]) == list(range({n}))",
        ]
        (root / f"test_{key}.py").write_text("\n".join(lines) + "\n")
    assert len(seen) == 1000
    assert {s["mask"] for s in specs.values() if s["category"] == "mixed"} == set(
        range(1, 511)
    )
    (root / "cases.json").write_text(json.dumps(specs))


if __name__ == "__main__":
    materialize("ten")
