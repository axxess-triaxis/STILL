"""Checks an installed still-client: run it with the venv's python, outside the checkout.

Used by CI after installing the wheel, and after installing from a still-client-v* tag.
"""

import importlib.util
import sys

import still_client
from still_client import envelope

assert "site-packages" in still_client.__file__, still_client.__file__
assert importlib.util.find_spec("still") is None, "the STILL service must not ship in still-client"

expected = {
    ("triaxis.callismatic", "lead.triaged.v1"),
    ("triaxis.callismatic", "call.completed.v1"),
    ("triaxis.omnidamus", "conversation.completed.v1"),
}
for source, event_type in expected:
    assert envelope.is_registered(source, event_type), (source, event_type)
    assert (envelope.SCHEMA_DIR / envelope.schema_path(source, event_type)).is_file(), (source, event_type)

built = still_client.build(
    "triaxis.callismatic", "lead.triaged.v1",
    {"source_ref": "smoke-1", "triaged_at": "2026-12-06T10:00:00Z",
     "triage": {"category": "lead", "summary": "s", "key_facts": {}, "needs_decision": False, "urgency": "low"}},
    key="smoke-1",
)
assert built["id"] == still_client.stable_id("triaxis.callismatic", "lead.triaged.v1", "smoke-1")
assert still_client.emit("triaxis.callismatic", "lead.triaged.v1", {}, key="k") is None  # no bus set
print(f"still-client {still_client.__version__} OK from {still_client.__file__}", file=sys.stderr)
