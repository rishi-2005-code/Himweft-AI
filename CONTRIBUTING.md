# Contributing to Himweft

Himweft is a research prototype for hospital operations resilience, not clinical or production decision support. Contributions are welcome: reproducibility, simulation correctness, accessible interfaces, documentation and data provenance are particularly useful.

## Getting started
1. Read [the README](README.md), [architecture](docs/architecture.md) and [verification scope](docs/verification.md).
2. Search existing issues before opening a focused issue describing the problem and proposed change.
3. Fork the repository, create a topic branch and follow the README's Python 3.12 and Node setup.
4. Add regression tests for behavior changes and document assumptions or limitations.
5. Run from the repository root:
   ```sh
   python -m pip install -r requirements.txt -r requirements-dev.txt
   python -m pip check
   python -m pytest tests/ -q
   (cd frontend && npm ci && npm run build)
   ```
6. Open a pull request with the problem, rationale, tests actually run and remaining limitations. Reviewers may request changes. Never claim checks passed if they did not run.

## Research and privacy
Use fictional fixtures or documented, lawfully reusable public aggregate sources. Preserve source links, licenses, units, observation periods and missingness. Separate observed data from simulation assumptions; do not claim clinical efficacy or institutional adoption without independent evidence. Do not submit patient identifiers, credentials or confidential plans.

## Good first contributions
- Reproduce a documented benchmark and report discrepancies with versions and exact commands.
- Add a regression test for invalid inputs, infeasible budgets or missing observations.
- Improve keyboard navigation or document a reproducible local setup issue.

By submitting original code you agree to its distribution under the repository's MIT license. Do not submit material you lack permission to distribute. Third-party material retains its original terms. See [scope and provenance](docs/open_source.md) and [security reporting](SECURITY.md).
