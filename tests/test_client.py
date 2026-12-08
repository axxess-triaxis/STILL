"""still-client is the one copy of the contract; the service imports it in place."""

import importlib

import still_client
from still_client import emit as emit_mod_func
from still_client import envelope, ids


def test_old_service_imports_are_the_client_modules():
    assert importlib.import_module("still.envelope") is importlib.import_module("still_client.envelope")
    assert importlib.import_module("still.emit") is importlib.import_module("still_client.emit")


def test_one_id_namespace():
    emit_mod = importlib.import_module("still_client.emit")
    assert envelope.ID_NAMESPACE is ids.ID_NAMESPACE is emit_mod.ID_NAMESPACE
    assert str(ids.ID_NAMESPACE) == "5f1d6c7e-2b8a-4c43-9d55-7a1e0c3b9f21"


def test_emit_envelope_has_the_same_id_and_validates():
    emit_mod = importlib.import_module("still_client.emit")
    data = {"source_ref": "item-1", "triaged_at": "2026-12-06T10:00:00Z",
            "triage": {"category": "lead", "summary": "s", "key_facts": {}, "needs_decision": False,
                       "urgency": "low"}}
    built = emit_mod.envelope("triaxis.callismatic", "lead.triaged.v1", data, key="item-1")
    assert built["id"] == envelope.stable_id("triaxis.callismatic", "lead.triaged.v1", "item-1")
    envelope.validate(built)


def test_public_api():
    assert still_client.__version__ == "1.0.0"
    assert emit_mod_func is still_client.emit
    for name in still_client.__all__:
        assert hasattr(still_client, name), name


def test_emit_is_a_no_op_without_a_bus():
    assert still_client.emit("triaxis.callismatic", "lead.triaged.v1", {}, key="k") is None
