# Open-source maintenance and impact evidence

## License and data scope
The root MIT license applies to original software and documentation for which the project copyright holder has authority to grant rights. It does not relicense third-party datasets, dependencies, images, publications, model weights or incorporated material; their original terms and attribution requirements apply. Review each source before redistributing data. See the README's source-specific methodology links. A complete third-party rights inventory is not yet independently verified.

## Measuring reach without misrepresentation
Maintain dated evidence for actual downstream repositories, package dependents/downloads, distinct external contributors with merged PRs, and externally documented use. Use the GitHub dependency graph, package registry analytics if a package is eventually published, and public PR links. Distinguish missing metrics from measured zero. Do not count forks as dependents, internal PRs as external contributions, demo visits as institutional deployments, or simulated outcomes as measured benefit. No package publication or downstream adoption is claimed here.

## OpenSSF criticality
Use the official [OpenSSF Criticality Score tool](https://github.com/ossf/criticality_score) and its documented installation/authentication procedure. Run against https://github.com/rishi-2005-code/Himweft-AI with the default scoring configuration, save the raw output, date, tool version, configuration and data-source coverage. Never commit access tokens. Missing dependency signals must be disclosed. No official score has yet been measured in this change; a security Scorecard is a different metric.

## Reusable package roadmap
Identify a small standalone, tested simulation or dependency-graph API; review imports and data rights, define a stable interface, add packaging metadata and isolated build/install tests, then publish an actual release to a registry only after the maintainer verifies ownership and credentials. Do not publish an empty package to obtain metrics.

## External validation
Invite independent researchers to reproduce the documented benchmarks. Obtain authorized, privacy-preserving pilot data and permission before naming any institution. Record failures and negative findings as well as successes. See [empirical validation](empirical_validation.md).
