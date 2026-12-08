# AGENTS.md

Guidance for AI coding agents (Claude Code, Codex, Copilot, Cursor and others) working in this repository.

## Purpose

STILL lets Triaxis Ventures' products talk to each other: products publish versioned events to one Amazon EventBridge bus, and small adapters turn them into calls on each receiving product's API. It also ships the `still-client` wheel.

## Repository map

- `src/still/`: bus, envelope, adapters, idempotency
- `src/still_client/`: the published client library (`still-client`)
- `template.yaml`: SAM template for the bus and adapters
- `scripts/`: `send_test_event.py`, `check_client_install.py`
- `tests/`: pytest suites (envelope, idempotency, adapters, client, template)
- `docs/`: `ADDING_A_PRODUCT.md`, `integrations/`

## Commands

```bash
pip install -r requirements-dev.txt
PYTHONPATH=src python -m pytest -q
cfn-lint template.yaml
```

## CI

`ci.yml` calls the shared `axxess-workflows` Python CI (pytest plus `cfn-lint template.yaml`) and builds and installs the `still-client` wheel in a clean venv; CodeQL on push.

## Rules

- The event envelope is a versioned contract used by every product: add fields compatibly, and bump the version for breaking changes.
- Adapters must stay idempotent (see `tests/test_idempotency.py`).
- Requirement files are hash-pinned and compiled from the `.in` files.
- Ask before deploying or changing `template.yaml`.
- Never commit secrets, tokens or `.env` files; document new variables by name only.
- Keep changes small and focused; match the style of the surrounding code.

## Further reading

- `docs/ADDING_A_PRODUCT.md`: how a new product joins the bus
