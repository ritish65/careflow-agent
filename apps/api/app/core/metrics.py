from prometheus_client import Counter, Histogram

HTTP_REQUESTS = Counter(
    "careflow_http_requests_total",
    "HTTP requests",
    ["method", "path", "status"],
)
HTTP_REQUEST_LATENCY = Histogram(
    "careflow_http_request_duration_seconds",
    "HTTP request latency",
    ["method", "path"],
)
WORKFLOW_TRANSITIONS = Counter(
    "careflow_workflow_transitions_total",
    "Workflow state transitions",
    ["workflow_type", "from_status", "to_status"],
)
TOOL_CALLS = Counter(
    "careflow_tool_calls_total",
    "Tool gateway calls",
    ["tool", "status"],
)
TOOL_LATENCY = Histogram(
    "careflow_tool_duration_seconds",
    "Tool gateway latency",
    ["tool"],
)
AGENT_STEP_COST = Counter(
    "careflow_agent_cost_usd_total",
    "Estimated model cost in USD",
    ["agent", "model"],
)
WORKFLOW_EVENTS = Counter(
    "careflow_workflow_events_total",
    "Workflow event count",
    ["event_type"],
)
