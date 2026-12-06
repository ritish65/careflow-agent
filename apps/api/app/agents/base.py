from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.agents.llm import LLMProvider, LLMResult
from app.core.metrics import AGENT_STEP_COST
from app.db.models import Workflow
from app.tools.gateway import ToolGateway


@dataclass
class AgentContext:
    db: Session
    workflow: Workflow
    gateway: ToolGateway
    llm: LLMProvider
    max_revisions: int

    @property
    def state(self) -> dict[str, Any]:
        return self.workflow.state


@dataclass
class AgentResult:
    next_status: str
    state_updates: dict[str, Any]
    findings: list[dict[str, Any]] | None = None


def append_agent_step(
    context: AgentContext,
    *,
    agent_name: str,
    action: str,
    details: dict[str, Any],
    llm_result: LLMResult | None = None,
) -> None:
    step: dict[str, Any] = {
        "agent": agent_name,
        "action": action,
        "details": details,
    }
    if llm_result:
        step["model"] = llm_result.model
        step["input_tokens"] = llm_result.input_tokens
        step["output_tokens"] = llm_result.output_tokens
        step["cost_usd"] = llm_result.cost_usd
        AGENT_STEP_COST.labels(agent=agent_name, model=llm_result.model).inc(llm_result.cost_usd)
        cost = context.state.setdefault(
            "cost", {"total_usd": 0.0, "input_tokens": 0, "output_tokens": 0}
        )
        cost["total_usd"] = round(cost.get("total_usd", 0.0) + llm_result.cost_usd, 8)
        cost["input_tokens"] = cost.get("input_tokens", 0) + llm_result.input_tokens
        cost["output_tokens"] = cost.get("output_tokens", 0) + llm_result.output_tokens
    context.state.setdefault("agent_steps", []).append(step)


class BaseAgent:
    name = "base"

    def run(self, context: AgentContext) -> AgentResult:
        raise NotImplementedError
