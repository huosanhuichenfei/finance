"""Tests for the skill-gated data-qa domain routing section in the lead-agent prompt.

The data-qa section renders financial-domain routing instructions only when the
``data-qa`` skill is among the enabled skills, keeping the harness prompt
domain-agnostic for deployments without that skill.
"""

from pathlib import Path
from types import SimpleNamespace

from deerflow.agents.lead_agent import prompt as prompt_module
from deerflow.skills.types import Skill, SkillCategory


def _make_skill(name: str) -> Skill:
    return Skill(
        name=name,
        description=f"{name} test skill",
        license=None,
        skill_dir=Path(f"/mnt/skills/custom/{name}"),
        skill_file=Path(f"/mnt/skills/custom/{name}/SKILL.md"),
        relative_path=Path(name),
        category=SkillCategory.CUSTOM,
        enabled=True,
    )


def _mock_prompt_builders(monkeypatch, *, skills):
    """Mock prompt builders so apply_prompt_template runs without ambient storage/config."""
    config = SimpleNamespace(
        sandbox=SimpleNamespace(mounts=[]),
        skills=SimpleNamespace(container_path="/mnt/skills", use="deerflow.skills.storage.local_skill_storage:LocalSkillStorage", get_skills_path=lambda: Path("/tmp/skills")),
        skill_evolution=SimpleNamespace(enabled=False),
        tool_search=SimpleNamespace(enabled=False),
        memory=SimpleNamespace(enabled=False, injection_enabled=True, max_injection_tokens=2000),
        acp_agents={},
    )
    monkeypatch.setattr(prompt_module, "get_or_new_skill_storage", lambda app_config=None: SimpleNamespace(load_skills=lambda enabled_only=True: []))
    monkeypatch.setattr(prompt_module, "get_or_new_user_skill_storage", lambda user_id, app_config=None: SimpleNamespace(load_skills=lambda *, enabled_only: []))
    monkeypatch.setattr(prompt_module, "get_enabled_skills_for_config", lambda app_config=None, user_id=None: list(skills))
    monkeypatch.setattr(prompt_module, "get_deferred_tools_prompt_section", lambda **kwargs: "")
    monkeypatch.setattr(prompt_module, "_build_acp_section", lambda **kwargs: "")
    monkeypatch.setattr(prompt_module, "get_agent_soul", lambda agent_name=None, **kwargs: "")
    return config


def test_system_prompt_template_contains_data_qa_section_placeholder():
    assert "{data_qa_section}" in prompt_module.SYSTEM_PROMPT_TEMPLATE


def test_build_data_qa_section_empty_when_skill_missing(monkeypatch):
    monkeypatch.setattr(prompt_module, "get_enabled_skills_for_config", lambda app_config=None, user_id=None: [])

    assert prompt_module._build_data_qa_section() == ""


def test_build_data_qa_section_present_when_skill_enabled(monkeypatch):
    monkeypatch.setattr(prompt_module, "get_enabled_skills_for_config", lambda app_config=None, user_id=None: [_make_skill("data-qa")])

    section = prompt_module._build_data_qa_section()

    assert "<data_qa>" in section
    assert "/mnt/fin-data" in section
    assert "QA数据.xlsx" in section
    assert "ask_clarification" in section
    assert "答案 / 计算过程" in section


def test_build_data_qa_section_requires_exact_skill_name(monkeypatch):
    monkeypatch.setattr(prompt_module, "get_enabled_skills_for_config", lambda app_config=None, user_id=None: [_make_skill("data-qa-2"), _make_skill("qa-data")])

    assert prompt_module._build_data_qa_section() == ""


def test_build_data_qa_section_empty_on_lookup_error(monkeypatch):
    def fail_lookup(app_config=None, user_id=None):
        raise RuntimeError("storage unavailable")

    monkeypatch.setattr(prompt_module, "get_enabled_skills_for_config", fail_lookup)

    assert prompt_module._build_data_qa_section() == ""


def test_apply_prompt_template_injects_section_when_skill_enabled(monkeypatch):
    config = _mock_prompt_builders(monkeypatch, skills=[_make_skill("data-qa")])

    prompt = prompt_module.apply_prompt_template(app_config=config)

    assert "<data_qa>" in prompt
    assert "金融数据问答路由规则" in prompt


def test_apply_prompt_template_omits_section_when_skill_missing(monkeypatch):
    config = _mock_prompt_builders(monkeypatch, skills=[_make_skill("code-review")])

    prompt = prompt_module.apply_prompt_template(app_config=config)

    assert "<data_qa>" not in prompt


def test_data_qa_section_renders_before_deferred_tools_and_routing_hints(monkeypatch):
    config = _mock_prompt_builders(monkeypatch, skills=[_make_skill("data-qa")])
    monkeypatch.setattr(prompt_module, "get_deferred_tools_prompt_section", lambda **kwargs: "<available-deferred-tools>marker</available-deferred-tools>")

    prompt = prompt_module.apply_prompt_template(
        app_config=config,
        mcp_routing_hints_section="<mcp_routing_hints>marker</mcp_routing_hints>",
    )

    assert prompt.index("<data_qa>") < prompt.index("<available-deferred-tools>") < prompt.index("<mcp_routing_hints>")
