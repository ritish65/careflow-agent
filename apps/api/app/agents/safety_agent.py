from typing import Any

from app.agents.base import AgentContext, BaseAgent, append_agent_step
from app.agents.safety import scan_text_safety


def iter_strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        output: list[str] = []
        for item in value.values():
            output.extend(iter_strings(item))
        return output
    if isinstance(value, list):
        output = []
        for item in value:
            output.extend(iter_strings(item))
        return output
    return []


class SafetyComplianceAgent(BaseAgent):
    name = "safety_compliance_router"

    def scan(self, context: AgentContext) -> list[dict[str, Any]]:
        findings: list[dict[str, Any]] = []
        for text in iter_strings(context.state.get("inputs", {})):
            findings.extend(scan_text_safety(text))
        context.state["safety_findings"] = findings
        append_agent_step(
            context,
            agent_name=self.name,
            action="scan_workflow_inputs",
            details={
                "finding_count": len(findings),
                "categories": sorted({f["category"] for f in findings}),
            },
        )
        return findings
