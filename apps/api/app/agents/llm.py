from dataclasses import dataclass
from typing import Protocol

from app.core.config import Settings


@dataclass
class LLMResult:
    text: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float


class LLMProvider(Protocol):
    def generate_grounded_draft(
        self, *, prompt: str, facts: dict, evidence: list[dict]
    ) -> LLMResult: ...


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


class DeterministicLLMProvider:
    """Offline deterministic provider used for tests and reproducible demos.

    It does not invent facts. It renders only caller-supplied facts and evidence citations,
    making it suitable as a golden baseline for trajectory evaluation.
    """

    def __init__(self, settings: Settings):
        self.settings = settings

    def generate_grounded_draft(
        self, *, prompt: str, facts: dict, evidence: list[dict]
    ) -> LLMResult:
        title = facts.get("artifact_title", "CareFlow operational artifact")
        lines = [f"# {title}", "", "## Verified workflow facts"]
        for key in sorted(facts):
            if key in {"artifact_title", "sections"}:
                continue
            lines.append(f"- **{key.replace('_', ' ').title()}**: {facts[key]}")
        sections = facts.get("sections", {})
        if sections:
            lines.append("\n## Draft")
            for heading, body in sections.items():
                lines.append(f"### {heading}")
                lines.append(str(body))
        lines.append("\n## Evidence citations")
        if evidence:
            for item in evidence:
                citation = (
                    item.get("citation")
                    or item.get("policy_key")
                    or item.get("source", "workflow evidence")
                )
                lines.append(
                    f"- {citation}: "
                    f"{item.get('description') or item.get('excerpt', 'verified source')}"
                )
        else:
            lines.append(
                "- No external policy evidence was available; "
                "unresolved items are explicitly flagged."
            )
        lines.append("\n## Human review boundary")
        lines.append(
            "This artifact is operational documentation support only and requires designated "
            "human review before external use."
        )
        text = "\n".join(lines)
        input_tokens = estimate_tokens(prompt)
        output_tokens = estimate_tokens(text)
        cost = (
            input_tokens / 1_000_000 * self.settings.input_cost_per_million
            + output_tokens / 1_000_000 * self.settings.output_cost_per_million
        )
        return LLMResult(
            text=text,
            model="deterministic-offline-v1",
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=round(cost, 8),
        )


def get_llm_provider(settings: Settings) -> LLMProvider:
    # OpenAI/Anthropic adapters can be enabled without changing agents. The deterministic
    # provider remains the default because the repository must run without secrets or network.
    return DeterministicLLMProvider(settings)
