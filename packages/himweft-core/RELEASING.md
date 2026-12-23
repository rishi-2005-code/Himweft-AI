# Releasing Himweft Core

No package publication is claimed until the registry actually accepts the distributions. First verify that the package name is available, the original software can be distributed under MIT, and the version is not already published. Review the current CI results and the source distribution/wheel contents; no hospital datasets or private information belong in the package.

## One-time maintainer setup

1. Sign into an authorized PyPI account with two-factor authentication.
2. Use [PyPI pending Trusted Publishers](https://pypi.org/manage/account/publishing/) if creating a new project. For an existing project, only its authorized owner can configure a publisher.
3. Register the intended project name `himweft-core`, owner `rishi-2005-code`, repository `Himweft-AI`, workflow filename `publish-himweft-core.yml`, environment `pypi`.
4. Configure the repository's GitHub Actions environment `pypi` to restrict deployments to main and require maintainer review where supported. No long-lived PyPI token is needed.
5. After review and successful package CI, manually run the Publish reviewed Himweft Core release workflow on main, enter the exact version from pyproject.toml and explicitly approve publication.
6. Verify the public PyPI project page and install the exact released version in a fresh environment. Record the registry URL, run URL and artifact hashes in the release tracking issue.

See [PyPI's official guide](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/). Do not create repeat uploads, artificial download activity or empty releases. Publishing a package is not proof of downstream adoption.
