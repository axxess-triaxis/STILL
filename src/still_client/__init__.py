"""still-client: the STILL event contract for producers and consumers.

    from still_client import emit, validate
    emit("triaxis.callismatic", "lead.triaged.v1", data, key=source_ref)

Holds the envelope, the JSON Schemas, the registry, the id namespace and the
producer helper. Products depend on this package (pinned by tag) instead of
copying still_emit.py or schema fixtures.
"""

from still_client.emit import BUS_ENV, EmitFailed, emit
from still_client.envelope import (InvalidEvent, build, from_eventbridge, is_registered, registry,
                                   validate)
from still_client.ids import ID_NAMESPACE, stable_id

__version__ = "1.0.0"

__all__ = ["BUS_ENV", "ID_NAMESPACE", "EmitFailed", "InvalidEvent", "__version__", "build", "emit",
           "from_eventbridge", "is_registered", "registry", "stable_id", "validate"]
