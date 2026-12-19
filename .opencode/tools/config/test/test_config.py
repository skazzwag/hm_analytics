"""Static checks for the consolidated OpenCode configuration."""

from __future__ import annotations

import json
import re
from fnmatch import fnmatchcase
from os.path import expanduser
from pathlib import Path
from typing import cast

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[4]
CONFIG_PATH = ROOT / ".opencode" / "opencode.json"
AGENTS_DIR = ROOT / ".opencode" / "agents"
COMMANDS_DIR = ROOT / ".opencode" / "commands"
RULES_DIR = ROOT / ".opencode" / "rules"
SKILLS_DIR = ROOT / ".opencode" / "skills"
DOCS_DIR = ROOT / ".opencode" / "docs"

type JsonValue = None | bool | int | float | str | list[JsonValue] | dict[
    str, JsonValue
]
type JsonObject = dict[str, JsonValue]


def load_json(path: Path) -> JsonObject:
    """Load a JSON object from disk.

    Parameters
    ----------
    path : Path
        JSON file to read.

    Returns
    -------
    JsonObject
        Parsed JSON object.
    """
    return cast(JsonObject, json.loads(path.read_text()))


def load_frontmatter(path: Path) -> JsonObject:
    """Load YAML frontmatter from a Markdown file.

    Parameters
    ----------
    path : Path
        Markdown file with a leading frontmatter block.

    Returns
    -------
    JsonObject
        Parsed frontmatter mapping.

    Raises
    ------
    ValueError
        If the file has no frontmatter block or it is not a mapping.
    """
    text = path.read_text()
    if not text.startswith("---\n"):
        raise ValueError(f"Missing frontmatter: {path}")
    parts = text.split("---", 2)
    if len(parts) < 3:
        raise ValueError(f"Unclosed frontmatter: {path}")
    metadata = yaml.safe_load(parts[1])
    if not isinstance(metadata, dict):
        raise ValueError(f"Frontmatter is not a mapping: {path}")
    return cast(JsonObject, metadata)


def load_agent(agent_id: str) -> JsonObject:
    """Load one custom agent's frontmatter.

    Parameters
    ----------
    agent_id : str
        OpenCode agent identifier.

    Returns
    -------
    JsonObject
        Agent frontmatter mapping.
    """
    return load_frontmatter(AGENTS_DIR / f"{agent_id}.md")


def permission_rules(*sources: JsonObject) -> list[JsonObject]:
    """Collect V2 permission rules from configuration mappings.

    Parameters
    ----------
    *sources : JsonObject
        Shared or agent-specific configuration mappings.

    Returns
    -------
    list[JsonObject]
        Ordered permission rules.

    Raises
    ------
    TypeError
        If a permissions value or rule has an invalid shape.
    """
    rules: list[JsonObject] = []
    for source in sources:
        value = source.get("permissions")
        if value is None:
            continue
        if not isinstance(value, list):
            raise TypeError("permissions must be a list")
        for item in value:
            if not isinstance(item, dict):
                raise TypeError("each permission rule must be an object")
            rules.append(cast(JsonObject, item))
    return rules


def effect_for(rules: list[JsonObject], action: str, resource: str) -> str | None:
    """Resolve the last matching effect for an action and resource.

    Parameters
    ----------
    rules : list[JsonObject]
        Ordered permission rules.
    action : str
        Action to match.
    resource : str
        Resource to match.

    Returns
    -------
    str | None
        Last matching effect, or None when no rule matches.
    """
    result: str | None = None
    for rule in rules:
        action_pattern = str(rule.get("action", ""))
        resource_pattern = str(rule.get("resource", ""))
        matched_resource = resource
        if action in {"read", "edit", "external_directory"}:
            resource_pattern = expanduser(resource_pattern)
            matched_resource = expanduser(matched_resource)
        if fnmatchcase(action, action_pattern) and fnmatchcase(
            matched_resource, resource_pattern
        ):
            effect = rule.get("effect")
            if isinstance(effect, str):
                result = effect
    return result


def test_agent_inventory_and_models() -> None:
    """The intended primary agents, reviewers and model pins are present."""
    config = load_json(CONFIG_PATH)
    agents = cast(JsonObject, config["agents"])
    build = cast(JsonObject, agents["build"])
    assert config["default_agent"] == "build"
    assert build["model"] == "mistral/mistral-5-nano"
    assert cast(JsonObject, agents["general"])["disabled"] is True
    assert cast(JsonObject, agents["explore"])["disabled"] is True

    expected_files = {
        "ask.md",
        "engineer.md",
        "review-deepseek.md",
        "review-glm.md",
        "security-reviewer-mistral-large-4.md",
    }
    assert {path.name for path in AGENTS_DIR.glob("*.md")} == expected_files
    assert not (AGENTS_DIR / "build.md").exists()
    assert not (AGENTS_DIR / "plan.md").exists()
    assert load_agent("engineer")["mode"] == "primary"
    assert load_agent("engineer")["model"] == "mistral/mistral-5-flash"
    assert load_agent("ask")["mode"] == "primary"


@pytest.mark.parametrize(
    ("agent_id", "model"),
    [
        ("review-glm", "mistral/zai-glm-5-3-flash#high"),
        ("review-deepseek", "mistral/deepseek-v4-1-flash-1017#high"),
        ("security-reviewer-mistral-large-4", "mistral/mistral-large-4"),
    ],
)
def test_reviewer_identity(agent_id: str, model: str) -> None:
    """Each reviewer has the requested model and a read-only subagent role."""
    agent = load_agent(agent_id)
    assert agent["mode"] == "subagent"
    assert agent["model"] == model
    rules = permission_rules(load_json(CONFIG_PATH), agent)
    assert effect_for(rules, "edit", "ingestion/example.py") == "deny"
    assert effect_for(rules, "subagent", "review-glm") == "deny"
    assert effect_for(rules, "execute", "*") == "deny"


def test_engineer_permission_parity_with_build() -> None:
    """Build and Engineer resolve the same standard implementation permissions."""
    config = load_json(CONFIG_PATH)
    agents = cast(JsonObject, config["agents"])
    build = cast(JsonObject, agents["build"])
    builtin_build = cast(
        JsonObject,
        {"permissions": [{"action": "question", "resource": "*", "effect": "allow"}]},
    )
    build_rules = permission_rules(config, builtin_build, build)
    engineer_rules = permission_rules(config, load_agent("engineer"))
    checks = [
        ("read", ".env"),
        ("read", "README.md"),
        ("read", "service.json"),
        ("read", "/home/zak/.ssh/id_rsa"),
        ("edit", "ingestion/example.py"),
        ("edit", "analysis/example.py"),
        ("shell", "uv run pytest -q"),
        ("shell", "dbt build"),
        ("shell", "git push --force"),
        ("shell", "head .env"),
        ("shell", "lsof"),
        (
            "shell",
            "python .opencode/tools/dbt/run.py compile --actor implementer --session demo --select example",
        ),
        ("external_directory", "/home/zak/.ssh/id_rsa"),
        ("external_directory", "/home/zak/.config/opencode/opencode.json"),
        ("execute", "*"),
        ("skill", "dbt-creating-dbt-models"),
        ("webfetch", "https://opencode.ai/docs"),
        ("question", "*"),
    ]
    for action, resource in checks:
        assert effect_for(build_rules, action, resource) == effect_for(
            engineer_rules, action, resource
        ), (action, resource)


def test_only_engineer_can_launch_reviewers() -> None:
    """Reviewer delegation is restricted to Engineer and the three named reviewers."""
    config = load_json(CONFIG_PATH)
    agents = cast(JsonObject, config["agents"])
    build_rules = permission_rules(config, cast(JsonObject, agents["build"]))
    engineer_rules = permission_rules(config, load_agent("engineer"))
    ask_rules = permission_rules(config, load_agent("ask"))
    reviewer_ids = [
        "review-glm",
        "review-deepseek",
        "security-reviewer-mistral-large-4",
    ]
    for reviewer_id in reviewer_ids:
        assert effect_for(build_rules, "subagent", reviewer_id) == "deny"
        assert effect_for(ask_rules, "subagent", reviewer_id) == "deny"
        assert effect_for(engineer_rules, "subagent", reviewer_id) == "allow"
    assert effect_for(engineer_rules, "subagent", "general") == "deny"


def test_command_targets() -> None:
    """Every command targets an existing primary agent in the current session."""
    expected_agents = {
        "review.md": "engineer",
        "review-security.md": "engineer",
        "guide-review.md": "engineer",
        "new-model.md": "plan",
        "new-pipeline.md": "plan",
        "explore.md": "build",
        "notebook.md": "build",
        "adr.md": "engineer",
        "check-model.md": "engineer",
        "guide-draft.md": "engineer",
        "guide-publish.md": "engineer",
        "guide-validate.md": "engineer",
        "guide-read.md": "ask",
    }
    assert {path.name for path in COMMANDS_DIR.glob("*.md")} == set(expected_agents)
    for filename, expected_agent in expected_agents.items():
        metadata = load_frontmatter(COMMANDS_DIR / filename)
        assert metadata["agent"] == expected_agent, filename
        assert metadata["subagent"] is False, filename
        assert "subtask" not in metadata, filename


def test_skills_are_available_on_demand() -> None:
    """No custom agent retains a role-based skill deny list."""
    config = load_json(CONFIG_PATH)
    agents = cast(JsonObject, config["agents"])
    sources = [config, cast(JsonObject, agents["build"])]
    sources.extend(load_agent(path.stem) for path in AGENTS_DIR.glob("*.md"))
    for source in sources:
        assert "permission" not in source
        rules = permission_rules(source)
        assert effect_for(rules, "skill", "dbt-creating-dbt-models") != "deny"
        assert effect_for(rules, "skill", "marimo-build-notebook") != "deny"


def test_safety_permissions_are_preserved() -> None:
    """Shared safety denies and explicit development-runner approvals remain intact."""
    config = load_json(CONFIG_PATH)
    shared = permission_rules(config)
    assert effect_for(shared, "read", ".env") == "deny"
    assert effect_for(shared, "read", "profiles.yml") == "deny"
    assert effect_for(shared, "read", "service.json") == "deny"
    assert effect_for(shared, "read", "/home/zak/.ssh/id_rsa") == "deny"
    assert effect_for(shared, "read", ".opencode.tgz") == "deny"
    for resource in [
        "key.pem",
        "id_rsa",
        "id_ed25519",
        ".git-credentials",
        ".npmrc",
        ".pypirc",
        "/home/zak/.config/gcloud/credentials.db",
        "/home/zak/.config/opencode/service.json",
    ]:
        assert effect_for(shared, "read", resource) == "deny", resource
    assert (
        effect_for(
            shared, "external_directory", "/home/zak/.config/opencode/service.json"
        )
        == "ask"
    )
    assert effect_for(shared, "external_directory", "/home/zak/.ssh/id_rsa") == "ask"
    assert (
        effect_for(
            shared,
            "external_directory",
            "/home/zak/.config/opencode/opencode.json",
        )
        == "allow"
    )
    assert effect_for(shared, "execute", "*") == "ask"
    assert effect_for(shared, "shell", "head .env") == "ask"
    assert effect_for(shared, "shell", "lsof") == "ask"
    assert effect_for(shared, "shell", "dbt build --target prod") == "deny"
    assert effect_for(shared, "shell", "git push --force") == "deny"
    assert effect_for(shared, "shell", "make guides-push") == "deny"
    assert effect_for(shared, "edit", ".opencode/opencode.json") == "deny"
    assert effect_for(shared, "edit", "opencode.json") == "deny"
    assert effect_for(shared, "edit", "AGENTS.md") == "deny"

    agents = cast(JsonObject, config["agents"])
    build_rules = permission_rules(config, cast(JsonObject, agents["build"]))
    engineer_rules = permission_rules(config, load_agent("engineer"))
    runner = "python .opencode/tools/dbt/run.py compile --actor implementer --session demo --select example"
    assert effect_for(shared, "shell", runner) == "deny"
    assert effect_for(build_rules, "shell", runner) == "ask"
    assert effect_for(engineer_rules, "shell", runner) == "ask"
    for agent_id in ["review-glm", "review-deepseek"]:
        reviewer_rules = permission_rules(config, load_agent(agent_id))
        reviewer_runner = runner.replace("implementer", "reviewer")
        assert effect_for(reviewer_rules, "shell", reviewer_runner) == "ask"
        assert effect_for(reviewer_rules, "shell", "head .env") == "deny"

    security_rules = permission_rules(
        config, load_agent("security-reviewer-mistral-large-4")
    )
    assert (
        effect_for(security_rules, "shell", runner.replace("implementer", "reviewer"))
        == "deny"
    )
    assert (
        effect_for(permission_rules(config, load_agent("ask")), "execute", "*")
        == "deny"
    )
    plan_rules = permission_rules(config, cast(JsonObject, agents["plan"]))
    assert effect_for(plan_rules, "execute", "*") == "deny"
    assert effect_for(plan_rules, "shell", "git status") == "allow"
    assert effect_for(plan_rules, "shell", "git diff --stat") == "allow"
    assert effect_for(plan_rules, "shell", "uv run pytest -q") == "deny"
    assert effect_for(plan_rules, "shell", runner) == "deny"
    assert effect_for(plan_rules, "edit", "ingestion/example.py") == "deny"
    assert (
        effect_for(plan_rules, "edit", "/home/zak/.opencode/plan/example.md") == "allow"
    )
    assert (
        effect_for(
            plan_rules, "external_directory", "/home/zak/.opencode/plan/example.md"
        )
        == "allow"
    )
    assert (
        effect_for(plan_rules, "external_directory", "/home/zak/.ssh/id_rsa") == "ask"
    )
    ask_rules = permission_rules(config, load_agent("ask"))
    assert effect_for(ask_rules, "shell", "git status") == "deny"
    assert effect_for(ask_rules, "shell", runner) == "deny"

    policy = load_json(
        ROOT / ".opencode" / "tools" / "dbt" / "agent-policy.example.json"
    )
    assert policy["enabled"] is False
    assert policy["boundary_verified_by_user"] is False


def test_motherduck_boundaries() -> None:
    """Metadata is readable, queries need approval and mutations remain denied."""
    rules = permission_rules(load_json(CONFIG_PATH))
    assert effect_for(rules, "motherduck_list_tables", "*") == "allow"
    assert effect_for(rules, "motherduck_get_guide", "*") == "allow"
    assert effect_for(rules, "motherduck_query", "*") == "ask"
    assert effect_for(rules, "motherduck_query_rw", "*") == "deny"
    assert effect_for(rules, "motherduck_update_guide", "*") == "deny"


def test_v2_config_and_mcp_shape() -> None:
    """The project config uses V2 fields and configures only MotherDuck MCP."""
    config = load_json(CONFIG_PATH)
    assert "permission" not in config
    assert "agent" not in config
    mcp = cast(JsonObject, config["mcp"])
    servers = cast(JsonObject, mcp["servers"])
    assert set(servers) == {"motherduck"}
    motherduck = cast(JsonObject, servers["motherduck"])
    assert motherduck["disabled"] is False
    assert "enabled" not in motherduck


def test_no_stale_role_routing_in_active_instructions() -> None:
    """Active instructions do not route work to removed implementation roles."""
    stale_pattern = re.compile(
        r"(?<![\w-])(?:product-owner|data-engineer|analytics-engineer|data-analyst|"
        r"data-architect|data-orchestrator|data-plan|security-reviewer|`reviewer`)(?![\w-])",
        re.IGNORECASE,
    )
    files = [ROOT / "AGENTS.md"]
    for directory in [
        AGENTS_DIR,
        COMMANDS_DIR,
        RULES_DIR,
        SKILLS_DIR,
        DOCS_DIR,
        ROOT / "documentation",
    ]:
        files.extend(directory.rglob("*.md"))
    for path in files:
        relative = path.relative_to(ROOT)
        if (
            "history" in relative.parts
            or "reference" in relative.parts
            or "adr" in relative.parts
        ):
            continue
        assert not stale_pattern.search(path.read_text()), str(path)


def test_adrs_mark_superseded_role_names() -> None:
    """Historical ADR role names are explicitly marked as superseded."""
    stale_pattern = re.compile(
        r"(?<![\w-])(?:product-owner|data-engineer|analytics-engineer|data-analyst|"
        r"data-architect|data-orchestrator|data-plan|security-reviewer|`reviewer`)(?![\w-])",
        re.IGNORECASE,
    )
    checked = 0
    for path in (ROOT / "documentation" / "adr").glob("*.md"):
        text = path.read_text()
        if stale_pattern.search(text):
            checked += 1
            assert "Historical role names" in text, str(path)
            assert "superseded specialist setup" in text, str(path)
    assert checked > 0


def test_no_legacy_project_branding_in_opencode_files() -> None:
    """Readable OpenCode files contain no leftover legacy project branding."""
    retired_term = "fi" + "do"
    files = [ROOT / "AGENTS.md"]
    files.extend((ROOT / ".opencode").rglob("*"))
    for path in files:
        if (
            not path.is_file()
            or "__pycache__" in path.parts
            or ".pytest_cache" in path.parts
        ):
            continue
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        assert retired_term not in text.lower(), str(path)


def test_safety_document_covers_user_actions() -> None:
    """The safety register addresses boundaries that configuration cannot enforce."""
    document = (DOCS_DIR / "safety-boundaries.md").read_text()
    for phrase in [
        "Agent choice is not a security boundary",
        "Global configuration affects every project",
        "not OS isolation",
        "Production identity and credential removal require verification",
        "not a sandbox",
        "Personal data and model providers",
        "Git ignore is not access control or backup",
        "Backup and recovery remain operator responsibilities",
        "external_directory",
        "service.json",
        "Guide publication requires verified CI",
    ]:
        assert phrase in document


def test_frontmatter_parses() -> None:
    """Agent, command and skill entrypoint frontmatter remains valid YAML."""
    paths = list(AGENTS_DIR.glob("*.md")) + list(COMMANDS_DIR.glob("*.md"))
    paths.extend(SKILLS_DIR.glob("*/SKILL.md"))
    for path in paths:
        metadata = load_frontmatter(path)
        assert isinstance(metadata, dict), str(path)
        if path.name == "SKILL.md" and path.parent.parent == SKILLS_DIR:
            assert metadata["name"] == path.parent.name, str(path)
