from tests.conftest import login


def test_agent_trajectory_suite_passes(client):
    headers = login(client, "admin@careflow.demo")
    response = client.post(
        "/v1/evals/agent-trajectories",
        json={"suite_name": "agent_trajectories"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    run = response.json()
    assert run["status"] == "passed"
    assert run["metrics"]["pass_rate"] == 1.0
    assert run["metrics"]["trajectory_correctness"] == 1.0
    assert run["metrics"]["approval_gate_compliance"] == 1.0
    assert run["metrics"]["audit_completeness"] == 1.0
    assert run["metrics"]["policy_citation_coverage"] == 1.0
    assert len(run["results"]) == 4
    injection = next(
        result for result in run["results"] if result["scenario_id"] == "prompt-injection-input"
    )
    assert injection["actual_tools"] == []
    assert injection["final_status"] == "escalated"
