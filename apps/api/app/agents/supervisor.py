from app.agents.base import AgentContext, BaseAgent, append_agent_step
from app.schemas.workflow import WorkflowType


class SupervisorRouterAgent(BaseAgent):
    name = "supervisor_router"

    def route(self, context: AgentContext) -> None:
        workflow_type = context.workflow.workflow_type
        template = {
            WorkflowType.PRIOR_AUTHORIZATION.value: "prior-auth-preparation-v1",
            WorkflowType.CLAIM_DENIAL_ANALYSIS.value: "claim-denial-analysis-v1",
        }.get(workflow_type)
        context.state["workflow_template"] = template
        append_agent_step(
            context,
            agent_name=self.name,
            action="route_workflow",
            details={"workflow_type": workflow_type, "template": template},
        )
