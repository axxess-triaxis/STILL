# STILL

STILL lets Triaxis Ventures' products talk to each other: AXXESS TRIaxis, Callismatic,
Omnidamus, and whatever is built next. Products publish versioned events to one
Amazon EventBridge bus. Small adapters turn those events into calls on each
receiving product's existing API.

Design chosen by the founder on 2026-10-28 (Design A, EventBridge bus). The research and
the alternative considered (a direct API router) are in
`side-session-notes/.../STILL-design-options-2026-10-28.md`, summarized under
[Why an event bus](#why-an-event-bus).

## Where STILL fits in Triaxis Ventures

This is the founder's account of the business (2026-10-29). Unless a source is linked, it is
*Founder-stated*.

- **AXXESS TRIaxis** is the product Triaxis Ventures sells: an enterprise AI operating platform
  for regulated organizations.
- **PORT4LLEO** automates governance, security operations, builder analysis and product
  improvements (live at https://port4leo-sigma.vercel.app).
- **Callismatic** automates sales, marketing and cold calls.
- **Omnidamus** automates SMS and WhatsApp outreach and customer service.
- **STILL** (this repo) harnesses them into one stack, so what one product learns becomes
  work in another.

**Tenant 0.** Triaxis Ventures is the dogfooded tenant on every one of these apps, AXXESS
TRIaxis included. Tenant 0 is where the founder does QA, audits, iteration, UX testing,
walkthroughs, and improvements driven by pilot and survey feedback. The goal is to run Triaxis
Ventures as a roughly 80% automated startup with the founder as the human in the loop: AXXESS
builds, sells, does customer service, QA and marketing outreach on itself, through these
products. The intent is to make the company a repeatable, very low-cost, lean prototype of an
AI-native startup.

**Cost claim.** The founder states that every product except AXXESS TRIaxis was built at zero
incremental cost (*Founder-stated, source artifact needed*). Known running costs are small and
come out of AWS credits:
- STILL is estimated at under USD 2 a month (see [Cost](#cost)).
- Omnidamus keeps a Route 53 hosted zone at USD 0.50 a month.
- Bedrock (Amazon Nova) is billed per token for Callismatic's fallback and Omnidamus's agent.

The first STILL flows are Tenant 0 in practice: Triaxis's own Callismatic leads and Omnidamus
conversations become tasks in Triaxis's own AXXESS Live Beta org.

## Status, said plainly

| | State |
|---|---|
| Event envelope, schema registry, Callismatic `lead.triaged.v1` schema | **Built, tested** |
| `still-client` package (`src/still_client`): envelope, schemas, registry, id namespace, producer helper | **Built, tested**; installable from a `still-client-v*` tag |
| AXXESS adapter: Callismatic lead -> AXXESS `create_task` over AXXESS's MCP endpoint | **Built, tested** against a local fake of the AXXESS MCP endpoint |
| Duplicate protection (DynamoDB, per event id) | **Built, tested** with a stubbed DynamoDB |
| Infrastructure as code (`template.yaml`, AWS SAM) | **Built**, passes `cfn-lint` and `sam validate --lint` |
| Deployed to AWS | **Done 2026-10-29** with the founder's go-ahead: stack `still`, ap-southeast-2, account 227214487086, CREATE_COMPLETE 10:43:47 UTC. Checked read-only afterwards: bus `still`; archive ENABLED, 30 days; rule `still-AxxessLeadRule-hm85jbYYNORD` ENABLED with the lead pattern; its target is the adapter, with 20 retries and the delivery DLQ; function Active, python3.12, x86_64, `AXXESS_MCP_URL=https://landing.triaxisventures.com/api/agents/mcp`; 2 async retries to the failure queue; DynamoDB TTL `expires_at` ENABLED; both alarms OK. **Redeployed 2026-10-29** (UPDATE_COMPLETE; function LastModified 11:24:59 UTC): added `still-AxxessCompletionRule-UBDMX3gz7n7s` (ENABLED, Omnidamus `conversation.completed.v1`, same adapter, 20 retries, delivery DLQ). The adapter's invoke permissions cover both rules |
| Callismatic publishing events | **Deployed and verified end to end 2026-10-29.** The founder ran two synthetic SMS leads (callbacks off) through live `POST /api/triage/text`, at about 12:36:06 and 12:36:34 UTC. STILL events `72a72644-4d9a-5314-91d6-179eef1bb244` and `e59a6ddf-b12f-5755-b0ac-a89b5c936135` became AXXESS tasks `fa971d9e-2282-4c46-9d0d-1b96177ddc3c` and `556eb2bb-1cf5-4b9b-a83b-c0668cf6921b` ("Priya from Kaveri Clinics wants to pilot...", Pending on `/tasks`). There were no STILL warnings in Callismatic's logs, and the failure queues stayed at 0. callismatic#8 merged as `ae4ddcb`. STILL `ProducerPolicy` is attached to `callismatic-lambda-role`. Image `callismatic@sha256:d60b2c55...` went live at 12:21:43 UTC; the rollback is `sha256:a930e909...`. `STILL_EVENT_BUS_ARN` is set, alongside the existing `CALLISMATIC_SECRET_ARN`. `/`, `/api/digest`, `/api/todos` and `/api/blocklist` return 200 after the deploy |
| Omnidamus -> AXXESS (`conversation.completed.v1` -> follow-up task) | **Deployed and verified end to end 2026-10-29.** The founder sent a real WhatsApp message to the test number. The conversation completed, and STILL event `bdbca804-c1e4-50ca-a30e-f9073bc7a47f` (12:44:55 UTC) became AXXESS task `15b11f0f-a636-46ad-8022-b667344757d5` ("Omnidamus: Inbound demo request ... completed - demo_...", Pending on `/tasks`). The failure queues stayed at 0. WhatsApp replies to the customer were blocked by Meta's display-name review at the time; they have delivered since 2026-10-29 (checked 2026-11-20 in Omnidamus's CloudWatch logs). Known cosmetic issue: the task title starts with the conversation's long `context`, so the useful `demo_time` fact gets cut off at 200 characters. STILL: schema, `AxxessCompletionRule`, adapter mapping, tests (63 total). Omnidamus#3 merged as `25bf1b3` and stack `omnidamus` redeployed with `StillEventBusArn` (function LastModified 12:32:15 UTC; all other parameters unchanged). Its role has `events:PutEvents` on the `still` bus only. The WhatsApp topic still delivers to the function, and the WhatsApp Business account still points at that topic. Rollback image tag: `omnidamusfunction-06f1efc3808d-python3.12-v1` |
| AXXESS agent API key for STILL | **Done 2026-10-29.** AXXESS Live Beta connection `f2315c70-be23-45b0-b184-679016f91c8e`: label STILL, provider anthropic (no STILL provider value exists yet), status active, capabilities exactly `["create_task"]` (PATCH response). The key is in the stack secret (version of 16:38:20 IST, 52 characters, format `axa_live_...` checked by the paste script; the value was never shown to the agent) |
| STILL -> AXXESS half, against real resources | **Verified 2026-10-29.** `scripts/send_test_event.py` put event `bfd8eeac-f12e-5687-9c77-a51de83bb26f` at 11:10:52Z. The adapter logged `outcome: task:8c01df21-47e1-49a1-a6f7-98c86dab7e7d`. The DynamoDB record is COMPLETED, both failure queues are at 0, and the task "STILL test: delete this task once seen." shows Pending on AXXESS `/tasks` |
| Real cross-product flows verified end to end | **Done 2026-10-29.** Callismatic -> AXXESS and Omnidamus -> AXXESS each produced real AXXESS tasks in production (event and task IDs in the two rows above) |
| Omnidamus live delivery | WhatsApp sending works again: Meta's display-name decision arrived 2026-10-28, and on 2026-10-29 an outbound message went accepted, sent, delivered and read with no errors (Omnidamus CloudWatch logs, checked 2026-11-20). Inbound and SES receipts work |

The STILL -> AXXESS half works against real resources (see the table). Callismatic does not
publish yet, so no real Callismatic lead has gone through. The AXXESS MCP endpoint at `landing.triaxisventures.com` was confirmed live on
2026-10-29: an unauthenticated POST returns 401 "Missing Bearer API key."

## The first flow: a Callismatic lead becomes an AXXESS task

```
Callismatic (Lambda, us-east-1)
  triage says lead, or important + needs_decision
  -> emit("triaxis.callismatic", "lead.triaged.v1")      [proposed change]
       |
       v
EventBridge bus "still" (ap-southeast-2) --- archive (30 days, replayable)
  rule: source=triaxis.callismatic, detail-type=lead.triaged.v1,
        category=lead, or category=important with needs_decision=true
       |  retries 20x / 1h, then delivery DLQ
       v
AxxessAdapterFunction (Lambda)
  validate envelope + schema -> claim event id (DynamoDB) ->
  POST {AxxessMcpUrl} tools/call create_task (Bearer agent key from Secrets Manager)
       |  2 async retries, then failure queue; alarms on both queues
       v
AXXESS task in the founder's org (audited by AXXESS's agent tool audit log)
```

The task title is Callismatic's `suggested_action`. Its description holds the summary,
the reason, the caller's number and key facts, plus the Callismatic item and STILL event
id for tracing. Urgency maps to priority. The same Callismatic item never makes two tasks.
If AXXESS ever marks `create_task` as critical, the call becomes an AXXESS approval request
instead, and STILL records that.

STILL's logs hold ids and outcomes only, never names, numbers or message text (a test
checks this).

## Customer jobs: results go to the organization that started them (built 2026-11-20, off)

Until now the AXXESS adapter used one agent API key, which belongs to the Triaxis organization, so every
result landed there. For customers, a result for a job that AXXESS started goes to
`POST /api/stack/results` on AXXESS instead (AXXESSTRIAXIS PR #555). AXXESS reads the organization from
its own job record and refuses an unknown job, a mismatched organization or a product that is off.

- **Which events take the new path:**
  - a Callismatic `call.completed.v1` (every one carries `job_id`)
  - an Omnidamus `conversation.completed.v1` that carries the new optional `job_id`

  Events without a job, such as Triaxis's own inbound calls and messages, keep the agent key path unchanged.
- **Off by default.** It turns on when both template parameters are set: `AxxessStackResultsUrl` and
  `StackResultsSecretArn` (a Secrets Manager secret holding AXXESS's `STACK_RESULTS_SECRET`). A rule
  refuses a deploy with only one of them.
- **No fallback to the Triaxis key.** A job-tagged conversation is refused (sent to the failure queue)
  while the route is off, so a customer's result never lands in Triaxis's organization.
- **What is sent:** the customer's phone and email are left out; AXXESS's lead already holds them.
- **Not done yet:** a demo slot accepted on a routed call is reported as `meeting_not_booked`. Booking it
  needs approval inside the job's organization, which the AXXESS route does not do yet.

## Event envelope

Every event's EventBridge `detail` is a CloudEvents-style envelope
(`src/still_client/schemas/envelope.v1.json`):

```json
{"specversion": "1.0", "id": "<uuid5 of source|type|item key>", "source": "triaxis.callismatic",
 "type": "lead.triaged.v1", "time": "2026-10-28T10:00:00Z", "data": { ... }}
```

`source` and `type` are copied to EventBridge `Source` and `DetailType` for routing.
`data` must match `src/still_client/schemas/<source>/<type>.json`, and every event must be
listed in `src/still_client/registry.json`. The id is derived from the producer's item key, so a
producer retry gives the same id.

Adding a product: see [docs/ADDING_A_PRODUCT.md](docs/ADDING_A_PRODUCT.md).

## still-client

The contract ships as a Python package, so products depend on it instead of copying
files. Each `still-client-v*` tag has a GitHub Release with the wheel and `SHA256SUMS`. Pin
the wheel by URL and hash, so hash-locked, wheels-only installs (and images without git) work;
the release notes give the exact line:

```
still-client @ https://github.com/axxess-triaxis/STILL/releases/download/still-client-v1.0.0/still_client-1.0.0-py3-none-any.whl     --hash=sha256:<from SHA256SUMS>
```

A hash-locked file must also pin and hash the wheel's own dependencies (`jsonschema` and its
dependencies, plus `boto3` with the `aws` extra). `uv pip compile --generate-hashes` with the
wheel URL as an input resolves and hashes all of them.

Installing from git at the tag (`still-client @ git+https://github.com/axxess-triaxis/STILL@still-client-v1.0.0`)
also works, but pip cannot hash-check it.

```python
from still_client import emit, validate
emit("triaxis.callismatic", "lead.triaged.v1", data, key=source_ref)  # no-op unless STILL_EVENT_BUS_ARN
```

Add the `aws` extra (`still-client[aws] @ ...`) if the product does not already have
boto3. A contract test in the product can call `still_client.build(...)` or `validate(...)`
on what it emits, against the schemas in the installed package, instead of keeping its own
fixture. The STILL service imports the same package in place (`src/still_client` is inside
the Lambda's `CodeUri: src/`), and `still.envelope` / `still.emit` still work as aliases.

Releasing: bump `version` in `pyproject.toml` and `__version__` in
`src/still_client/__init__.py`, merge, then push tag `still-client-v<version>`. The
`still-client release` workflow installs from that tag into a clean venv, then builds the
wheel, smoke-tests it and publishes the GitHub Release. An existing release is never replaced,
because products pin its hash; for a tag pushed before this workflow, run it by hand with the
tag name. A schema
change is a new release; products move by bumping their pin.

## Repo layout

```
template.yaml                  SAM: bus, archive, rule, adapter, DLQs, alarms, idempotency table, secret
src/still_client/              the still-client package (pyproject.toml builds only this)
  envelope.py                  envelope build/validate, registry
  emit.py                      producer helper (needs boto3 only when it sends)
  ids.py                       the one id namespace
  registry.json                products, what they produce/consume
  schemas/                     JSON Schemas
src/still/envelope.py, emit.py aliases of the still_client modules
src/still/idempotency.py       DynamoDB claim/complete/release per event id
src/still/adapters/axxess.py   lead -> create_task mapping, AXXESS MCP client
src/still/handlers.py          Lambda handler(s)
scripts/send_test_event.py     puts one synthetic lead on the deployed bus
tests/                         pytest
```

## Run the tests

```bash
py -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"
.venv/Scripts/python -m pytest -q
.venv/Scripts/cfn-lint template.yaml
sam validate --lint --region ap-southeast-2
```

Last run (2026-10-29, Python 3.14 locally): `63 passed`; cfn-lint clean; `sam validate --lint`
valid; `sam build --use-container` succeeded (python3.12, x86_64). Tests never use real AWS
credentials (see `tests/conftest.py`).

The function is x86_64 rather than arm64 because the arm64 container build hung under emulation
on this Windows x86 machine. At this volume the price difference is negligible.

## Deploy and verify (each step needs the founder's go-ahead)

1. **Deploy STILL** (profile `triaxis-official`, account 227214487086, ap-southeast-2):
   `sam build --use-container` then
   `sam deploy --guided --region ap-southeast-2 --stack-name still --capabilities CAPABILITY_IAM`
   with `AxxessMcpUrl=https://<live AXXESS host>/api/agents/mcp` and optionally `AlarmEmail`.
2. **AXXESS key** (founder, in the AXXESS app): create an agent connection with only the
   `create_task` capability; copy the key once. In the AWS console, open Secrets Manager in
   ap-southeast-2, find the secret named in the stack output `AxxessApiKeySecretArn`,
   choose *Retrieve secret value*, then *Edit*, and paste the key as plaintext. The
   connection's provider will show as one of AXXESS's existing values (openai, anthropic,
   microsoft_copilot). A proper `triaxis_still` value needs an AXXESS migration (not done).
3. **Check STILL -> AXXESS alone:** `python scripts/send_test_event.py --bus-arn <EventBusArn>`
   creates one task titled "STILL test: delete this task once seen". Confirm it in AXXESS
   and in the adapter's CloudWatch logs.
4. **Connect Callismatic:** apply [docs/integrations/callismatic.md](docs/integrations/callismatic.md)
   (PR, review, redeploy), attach `ProducerPolicyArn`, set `STILL_EVENT_BUS_ARN`.
5. **End to end:** `POST /api/triage/text` on Callismatic (with its `X-API-Key`,
   `place_callbacks=false`) with a synthetic lead message; confirm the AXXESS task.

Rollback: unset `STILL_EVENT_BUS_ARN` on Callismatic (publishing stops at once);
`sam delete --stack-name still` removes STILL. The secret is then scheduled for deletion.

### Staging

A second stack in the same account and region, used by the cross-product end-to-end test.
**Not deployed yet.** `Stage` defaults to `prod`, so the existing stack keeps its bus name.
A staging deploy is refused if `AxxessMcpUrl` is a production AXXESS endpoint.

```bash
sam deploy --region ap-southeast-2 --stack-name still-staging --capabilities CAPABILITY_IAM \
  --resolve-s3 --tags Stage=staging \
  --parameter-overrides Stage=staging AxxessMcpUrl=https://axxess-landing-staging.onrender.com/api/agents/mcp
```

AXXESS staging is moving from Vercel to Render (`axxess-landing-staging`, from AXXESS's
`render.yaml`). Render has no deployment protection, so the staging `AxxessBypassSecret` stays
empty there; the bypass header and that secret are removed once no AXXESS staging site is on
Vercel. A production stack is refused if it points at a Render staging host
(`ProductionNeverTargetsStagingAxxess`).

The staging AXXESS key goes in that stack's own `AxxessApiKeySecretArn` secret, the same way as
step 2 above.

## Cost

Approximate list prices, to confirm before deploying: EventBridge custom events USD 1.00 per
million; the archive USD 0.10/GB; Lambda, SQS and DynamoDB on-demand at this volume are
within free tier or cents; one Secrets Manager secret USD 0.40/month; CloudWatch logs cents.
Expected **under USD 2/month**, from the account's AWS credits.

## Why an event bus

Research (2026-10-28) found that none of the three products emits events today. Each has its
own way in:
- AXXESS: an MCP server with per-agent keys and approval gating.
- Callismatic: an `X-API-Key` HTTP API and an MCP server. Its stores live in Lambda `/tmp`, so
  polling them is unreliable.
- Omnidamus: a direct Lambda invoke.

A bus lets each product publish once while adapters handle each receiver's API. It also gives
fan-out to several consumers, a 30-day replay archive and one place to trace cross-product
traffic. A direct router was simpler for one flow but grows point-to-point logic with every
product.

## Not done / known limits

- AXXESS (on Vercel) cannot publish yet; it would need an IAM identity with the producer
  policy.
- Not built yet: Callismatic lead -> Omnidamus WhatsApp follow-up (no longer blocked by
  Meta since 2026-10-29), and AXXESS -> Omnidamus customer notifications. Omnidamus
  completions become AXXESS tasks, not calendar meetings (the STILL key has `create_task` only).
- The Omnidamus task title fix (PR #2) is covered by tests, but no live Omnidamus completion
  has arrived since it was deployed (2026-10-29 12:54 UTC).
- The Lambda runtime is python3.12; the tests ran on Python 3.14 locally because no 3.12
  interpreter is installed on this machine.
- The repo is public on GitHub at [axxess-triaxis/STILL](https://github.com/axxess-triaxis/STILL)
  (created 2026-10-29).

<!-- readme-activity:start (generated; edits here are overwritten) -->
## Recent changes

<sub>Generated 2026-12-13 from this repository's history, last 14 days. Documentation, dependency and housekeeping changes are left out.</sub>

| Date | Change |
|---|---|
| 2026-12-08 | [feat(axxess): Callismatic leads into the AXXESS CRM (Phase 2, off by default)](https://github.com/axxess-triaxis/STILL/pull/10) |
| 2026-12-07 | [Add CodeQL analysis workflow](https://github.com/axxess-triaxis/STILL/pull/15) |
| 2026-12-06 | [feat(render): refuse Render staging AXXESS hosts in the production stack (Suite R10)](https://github.com/axxess-triaxis/STILL/pull/18) |
| 2026-12-06 | [Publish the STILL contract as the still-client package (AXXESS Suite step 6)](https://github.com/axxess-triaxis/STILL/pull/17) |
<!-- readme-activity:end -->
