# Release checklist

1. Confirm the final GitHub repository is `sampsonlor/aliyun-api-gateway-python3` and that the
   PyPI Trusted Publisher configuration points to this repository.
2. Confirm the PyPI distribution name `aliyun-api-gateway-python` is still available or owned by
   the maintainer.
3. Configure a PyPI Trusted Publisher with repository owner/name, workflow `publish.yml`, and
   environment `pypi`. No long-lived PyPI token is required.
4. Update `src/aliyun_api_gateway/_version.py` and `CHANGELOG.md`.
5. Run the complete local validation:

   ```bash
   ruff check .
   ruff format --check .
   mypy
   pytest --cov
   python -m build
   twine check dist/*
   ```

6. Commit the release, create an annotated `vX.Y.Z` tag, and push the tag. The `publish.yml`
   workflow builds the distributions and publishes them with OpenID Connect trusted publishing.
7. Verify installation in a clean environment and create GitHub release notes from the changelog.

Do not publish the surrounding C2FO adapter repository. It tracks a business `config.json` with
credential fields and must be handled separately from this clean package directory.
