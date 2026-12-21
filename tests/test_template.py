import json
from pathlib import Path
from urllib.parse import urlsplit

from cfnlint.decode import decode

TEMPLATE_PATH = Path(__file__).resolve().parents[1] / "template.yaml"


def template():
    value, problems = decode(str(TEMPLATE_PATH))
    assert not problems
    return value


def walk(node):
    if isinstance(node, dict):
        for key, child in node.items():
            yield key, child
            yield from walk(child)
    elif isinstance(node, list):
        for child in node:
            yield from walk(child)


def test_stage_defaults_to_prod_and_prod_keeps_the_bus_name():
    value = template()
    assert value["Parameters"]["Stage"]["Default"] == "prod"
    assert value["Parameters"]["Stage"]["AllowedValues"] == ["prod", "staging"]
    name = value["Resources"]["EventBus"]["Properties"]["Name"]["Fn::If"]
    assert name[0] == "IsProd" and name[1] == "still"
    assert name[2] == {"Fn::Sub": "still-${Stage}"}


def test_staging_is_refused_for_every_production_axxess_url():
    rule = template()["Rules"]["StagingNeverTargetsProductionAxxess"]
    assert rule["RuleCondition"] == {"Fn::Equals": [{"Ref": "Stage"}, "staging"]}
    urls, target = rule["Assertions"][0]["Assert"]["Fn::Not"][0]["Fn::Contains"]
    assert target == {"Ref": "AxxessMcpUrl"}
    for host in ("landing", "investor", "lite"):
        assert f"https://{host}.triaxisventures.com/api/agents/mcp" in urls


RENDER_STAGING = ("axxess-landing-staging", "axxess-investor-staging", "axxess-lite-staging")


def test_production_is_refused_for_every_render_staging_axxess_url():
    rule = template()["Rules"]["ProductionNeverTargetsStagingAxxess"]
    assert rule["RuleCondition"] == {"Fn::Equals": [{"Ref": "Stage"}, "prod"]}
    mcp_urls, mcp_target = rule["Assertions"][0]["Assert"]["Fn::Not"][0]["Fn::Contains"]
    results_urls, results_target = rule["Assertions"][1]["Assert"]["Fn::Not"][0]["Fn::Contains"]
    assert mcp_target == {"Ref": "AxxessMcpUrl"}
    assert results_target == {"Ref": "AxxessStackResultsUrl"}
    for name in RENDER_STAGING:
        assert f"https://{name}.onrender.com/api/agents/mcp" in mcp_urls
        assert f"https://{name}.onrender.com/api/stack/results" in results_urls


def test_render_staging_hosts_are_not_refused_for_staging():
    rule = template()["Rules"]["StagingNeverTargetsProductionAxxess"]
    for assertion in rule["Assertions"]:
        urls = assertion["Assert"]["Fn::Not"][0]["Fn::Contains"][0]
        assert not any(urlsplit(url).hostname.endswith(".onrender.com") for url in urls)


def test_no_em_dashes_anywhere():
    assert "—" not in TEMPLATE_PATH.read_text(encoding="utf-8")


def test_no_wildcard_iam_resources_or_actions():
    for key, value in walk(template()["Resources"]):
        if key in ("Resource", "Action"):
            values = value if isinstance(value, list) else [value]
            assert "*" not in values


def test_lead_rule_matches_a_boolean_needs_decision_and_is_safe_from_yaml_conversion():
    pattern = template()["Resources"]["AxxessLeadRule"]["Properties"]["EventPattern"]
    assert isinstance(pattern, str)
    assert json.loads(pattern)["detail"]["data"]["triage"]["$or"] == [
        {"category": ["lead"]},
        {"category": ["important"], "needs_decision": [True]},
    ]


def test_every_event_target_has_a_dead_letter_queue_and_retry_policy():
    resources = template()["Resources"]
    rules = [r for r in resources.values() if r["Type"] == "AWS::Events::Rule"]
    assert rules
    for rule in rules:
        for target in rule["Properties"]["Targets"]:
            assert "DeadLetterConfig" in target and "RetryPolicy" in target


def test_every_function_has_an_on_failure_destination():
    resources = template()["Resources"]
    functions = [r for r in resources.values() if r["Type"] == "AWS::Serverless::Function"]
    assert functions
    for function in functions:
        assert function["Properties"]["EventInvokeConfig"]["DestinationConfig"]["OnFailure"]["Type"] == "SQS"


def test_bus_is_archived_for_replay():
    resources = template()["Resources"]
    assert any(r["Type"] == "AWS::Events::Archive" for r in resources.values())


def test_secret_value_is_never_in_the_template():
    secret = template()["Resources"]["AxxessApiKeySecret"]["Properties"]
    assert "SecretString" not in secret
