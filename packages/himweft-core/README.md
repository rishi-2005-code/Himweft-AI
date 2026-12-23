# Himweft Core (alpha)

Standalone, dependency-free Python tools for fixed provider commitments, capacity shortfall, concentration and hourly stress simulation. Adapted from the Himweft research prototype's digital twin, independence and winter simulation modules. This is a new reusable interface, not the full dashboard or solver.

Install from a checkout (not yet published to PyPI):

```sh
python -m pip install ./packages/himweft-core
```

```python
from himweft_core import assess_commitments, simulate_capacity
result = assess_commitments({"a": 50, "b": 40}, [("dept1", "a", 40), ("dept2", "a", 40)])
assert result["coverage_percent"] == 62.5
stress = simulate_capacity(80, 50, [1.10, 1.35, 1.20], [.95, .85, .90])
assert round(stress["covered"], 2) == 135
```

Inputs are nonnegative finite quantities with consistent units. Availability is a fraction from 0 to 1. Each day defaults to 8 operating hours starting at 08:00. Provider requests are fixed; no reallocation, waiting queue, optimization, failure probability or clinical prediction is modeled. Concentration is inverse Herfindahl diversity normalized by distinct positive consumer-provider arrangements. Synthetic examples are not measured hospital results.

Build and test: from this directory, run `python -m build`, install the wheel into a fresh environment, then run `python -m unittest discover -s tests -v`. See the repository's contributing and security policies. MIT license.
