"""Event ids. Standard library only, so emit stays light."""

from __future__ import annotations

import uuid

# Fixed namespace so the same producer item always yields the same event id,
# which is what makes consumer-side deduplication work across producer retries.
# Defined once here; envelope and emit both use it.
ID_NAMESPACE = uuid.UUID("5f1d6c7e-2b8a-4c43-9d55-7a1e0c3b9f21")


def stable_id(source: str, event_type: str, key: str) -> str:
    return str(uuid.uuid5(ID_NAMESPACE, f"{source}|{event_type}|{key}"))
