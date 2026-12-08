"""Lambda entry points. One handler per consuming product adapter."""

from __future__ import annotations

import json
import os
import time

from still import envelope as envelopes
from still.adapters import axxess
from still.idempotency import AlreadyInProgress, DynamoIdempotency

CONSUMER_AXXESS = "axxess"

_cache: dict = {}


def log(**fields) -> None:
    # Ids and outcomes only: event data can hold names and phone numbers.
    print(json.dumps({"ts": round(time.time(), 3), **fields}))


def _idempotency() -> DynamoIdempotency:
    if "idempotency" not in _cache:
        _cache["idempotency"] = DynamoIdempotency(os.environ["STILL_IDEMPOTENCY_TABLE"])
    return _cache["idempotency"]


def _axxess_client() -> axxess.AxxessMcpClient:
    if "axxess" not in _cache:
        import boto3

        secrets = boto3.client("secretsmanager")
        secret = secrets.get_secret_value(SecretId=os.environ["AXXESS_API_KEY_SECRET_ARN"])["SecretString"]
        bypass_arn = os.environ.get("AXXESS_BYPASS_SECRET_ARN")
        bypass = secrets.get_secret_value(SecretId=bypass_arn)["SecretString"].strip() if bypass_arn else None
        _cache["axxess"] = axxess.AxxessMcpClient(os.environ["AXXESS_MCP_URL"], secret.strip(), bypass_secret=bypass)
    return _cache["axxess"]


def _results_client() -> axxess.AxxessResultsClient | None:
    """The AXXESS stack results route (2026-11-20), or None while it is not configured.
    Off by default: both AXXESS_STACK_RESULTS_URL and STACK_RESULTS_SECRET_ARN must be set."""
    if "results" not in _cache:
        url = os.environ.get("AXXESS_STACK_RESULTS_URL", "").strip()
        secret_arn = os.environ.get("STACK_RESULTS_SECRET_ARN", "").strip()
        if not url or not secret_arn:
            _cache["results"] = None
        else:
            import boto3

            secrets = boto3.client("secretsmanager")
            secret = secrets.get_secret_value(SecretId=secret_arn)["SecretString"].strip()
            bypass_arn = os.environ.get("AXXESS_BYPASS_SECRET_ARN")
            bypass = secrets.get_secret_value(SecretId=bypass_arn)["SecretString"].strip() if bypass_arn else None
            _cache["results"] = axxess.AxxessResultsClient(url, secret, bypass_secret=bypass)
    return _cache["results"]


def axxess_handler(event: dict, context=None) -> dict:
    env = envelopes.from_eventbridge(event)
    ids = {"event_id": env["id"], "source": env["source"], "type": env["type"], "consumer": CONSUMER_AXXESS}

    route = (env["source"], env["type"])
    if route == ("triaxis.callismatic", "call.completed.v1"):
        if _results_client() is not None:
            return _routed_result(env, ids)
        return _agent_call_result(env, ids)
    if route == ("triaxis.omnidamus", "conversation.completed.v1") and env["data"].get("job_id"):
        # Started by an AXXESS job, possibly for a customer: never file it with the Tenant 0 key.
        if _results_client() is None:
            log(outcome="refused_results_route_not_configured", **ids)
            raise axxess.AxxessError("A job result needs the AXXESS stack results route, which is not configured",
                                     retryable=False)
        return _routed_result(env, ids)
    if route == ("triaxis.callismatic", "lead.triaged.v1"):
        if not axxess.wants_task(env["data"]):
            log(outcome="ignored_not_actionable", **ids)
            return {"outcome": "ignored"}
        if axxess.lead_sync_enabled():
            return _callismatic_lead(env, ids)
        arguments = axxess.task_arguments
    elif route == ("triaxis.omnidamus", "conversation.completed.v1"):
        if axxess.lead_sync_enabled():
            return _omnidamus_lead(env, ids)
        arguments = axxess.completion_task_arguments
    else:
        log(outcome="ignored_unknown_type", **ids)
        return {"outcome": "ignored"}

    store = _idempotency()
    try:
        if not store.claim(env["id"], CONSUMER_AXXESS):
            log(outcome="duplicate", **ids)
            return {"outcome": "duplicate"}
    except AlreadyInProgress:
        log(outcome="in_progress_elsewhere", **ids)
        raise

    try:
        payload = _axxess_client().call_tool("create_task", arguments(env), env["id"])
    except axxess.AxxessError as error:
        store.release(env["id"], CONSUMER_AXXESS)
        log(outcome="failed", retryable=error.retryable, error=str(error), **ids)
        raise

    if payload.get("status") == "pending_approval":
        outcome = f"pending_approval:{payload.get('approvalRequestId')}"
    else:
        outcome = f"task:{payload.get('id')}"
    store.complete(env["id"], CONSUMER_AXXESS, outcome)
    log(outcome=outcome, **ids)
    return {"outcome": outcome}


def _sync_lead(client: axxess.AxxessMcpClient, env: dict, ids: dict,
               upsert_arguments=axxess.lead_upsert_arguments,
               conversation_arguments=axxess.conversation_arguments) -> str | None:
    """Phase 2: record the contact as an AXXESS lead and the message on its history. Returns the lead id,
    or None when there is no usable contact or AXXESS cannot do lead sync for this key yet."""
    upsert = upsert_arguments(env)
    if upsert is None:
        return None
    lead_id = None
    try:
        lead = client.call_tool("upsert_lead", upsert, f"{env['id']}:lead")
        lead_id = lead.get("leadId")
        if not lead_id:
            raise axxess.AxxessError("AXXESS upsert_lead returned no leadId", retryable=False)
        client.call_tool("log_conversation", conversation_arguments(env, lead_id), f"{env['id']}:conversation")
    except axxess.AxxessError as error:
        if error.code in axxess.LEAD_SYNC_UNAVAILABLE_CODES:
            log(outcome="lead_sync_unavailable", code=error.code, **ids)
            return None
        if error.retryable:
            raise
        # A refusal that a retry would repeat (a bad lead field, say) must not cost the founder the task:
        # log it and go on to create_task, with the lead if upsert_lead got that far.
        log(outcome="lead_sync_refused", code=error.code, error=str(error), **ids)
    return lead_id


def _callismatic_lead(env: dict, ids: dict) -> dict:
    """A Callismatic lead with lead sync on: upsert the lead, log the message, then the founder's task.
    upsert_lead matches by phone and log_conversation is idempotent on externalId, so a retry after a
    failed create_task repeats them without duplicates."""
    return _lead_then_task(env, ids, axxess.lead_upsert_arguments, axxess.conversation_arguments, axxess.task_arguments)


def _omnidamus_lead(env: dict, ids: dict) -> dict:
    """Phase 3: an Omnidamus completed conversation with lead sync on, in the same order as Callismatic."""
    return _lead_then_task(env, ids, axxess.omnidamus_lead_upsert_arguments,
                           axxess.omnidamus_conversation_arguments, axxess.completion_task_arguments)


def _lead_then_task(env: dict, ids: dict, upsert_arguments, conversation_arguments, task_arguments) -> dict:
    store = _idempotency()
    try:
        if not store.claim(env["id"], CONSUMER_AXXESS):
            log(outcome="duplicate", **ids)
            return {"outcome": "duplicate"}
    except AlreadyInProgress:
        log(outcome="in_progress_elsewhere", **ids)
        raise

    client = _axxess_client()
    try:
        lead_id = _sync_lead(client, env, ids, upsert_arguments, conversation_arguments)
        payload = client.call_tool("create_task", task_arguments(env, lead_id), env["id"])
    except axxess.AxxessError as error:
        store.release(env["id"], CONSUMER_AXXESS)
        log(outcome="failed", retryable=error.retryable, error=str(error), **ids)
        raise

    task = f"pending_approval:{payload.get('approvalRequestId')}" if payload.get("status") == "pending_approval" else f"task:{payload.get('id')}"
    outcome = f"lead:{lead_id},{task}" if lead_id else task
    store.complete(env["id"], CONSUMER_AXXESS, outcome)
    log(outcome=outcome, **ids)
    return {"outcome": outcome}


def _agent_call_result(env: dict, ids: dict) -> dict:
    """An AXXESS "Call with agent" job finished: log it, then ask for the demo meeting if one was
    accepted. log_agent_call is idempotent on the job id, so a retry after a failed create_meeting
    does not log the call twice."""
    store = _idempotency()
    try:
        if not store.claim(env["id"], CONSUMER_AXXESS):
            log(outcome="duplicate", **ids)
            return {"outcome": "duplicate"}
    except AlreadyInProgress:
        log(outcome="in_progress_elsewhere", **ids)
        raise

    client = _axxess_client()
    try:
        client.call_tool("log_agent_call", axxess.agent_call_arguments(env), env["id"])
        outcome = f"call_logged:{env['data']['status']}"
        meeting = axxess.demo_meeting_arguments(env)
        if meeting:
            payload = client.call_tool("create_meeting", meeting, f"{env['id']}:meeting")
            if payload.get("status") == "pending_approval":
                outcome += f",meeting_pending_approval:{payload.get('approvalRequestId')}"
            else:
                outcome += f",meeting:{payload.get('id')}"
    except axxess.AxxessError as error:
        store.release(env["id"], CONSUMER_AXXESS)
        log(outcome="failed", retryable=error.retryable, error=str(error), **ids)
        raise

    store.complete(env["id"], CONSUMER_AXXESS, outcome)
    log(outcome=outcome, **ids)
    return {"outcome": outcome}


def _routed_result(env: dict, ids: dict) -> dict:
    """A result for a job that AXXESS started: AXXESS files it into the organization that owns
    the job. The route is idempotent per job, and STILL's claim stops duplicate deliveries here."""
    store = _idempotency()
    try:
        if not store.claim(env["id"], CONSUMER_AXXESS):
            log(outcome="duplicate", **ids)
            return {"outcome": "duplicate"}
    except AlreadyInProgress:
        log(outcome="in_progress_elsewhere", **ids)
        raise

    try:
        reply = _results_client().file_result(axxess.results_payload(env))
    except axxess.AxxessError as error:
        store.release(env["id"], CONSUMER_AXXESS)
        log(outcome="failed", retryable=error.retryable, error=str(error), **ids)
        raise

    outcome = "routed:already_logged" if reply.get("alreadyLogged") else f"routed:{reply.get('status') or 'filed'}"
    if reply.get("taskId"):
        outcome += f",task:{reply['taskId']}"
    data = env["data"]
    # Booking the demo meeting needs approval in the job's organization; the results route does not
    # do that yet, so say so instead of booking it in the wrong organization.
    if env["type"] == "call.completed.v1" and data.get("accepted_slot") and not data.get("opted_out"):
        outcome += ",meeting_not_booked"
    store.complete(env["id"], CONSUMER_AXXESS, outcome)
    log(outcome=outcome, **ids)
    return {"outcome": outcome}
