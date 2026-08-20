# Contributing

Issues and pull requests are welcome. Please keep changes focused and include tests for protocol or
behavior changes.

## Setup

```bash
python -m venv .venv
python -m pip install -e ".[dev]"
```

Before opening a pull request, run:

```bash
ruff check .
ruff format --check .
mypy
pytest --cov
python -m build
twine check dist/*
```

Never use real APP credentials or production endpoints in tests, examples, issues, or commits.
Protocol changes should cite the relevant Alibaba Cloud documentation and include a deterministic
`StringToSign` test vector.
