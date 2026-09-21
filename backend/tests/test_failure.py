from app.services.failure import _heuristic


def test_dependency_failure_classification():
    result = _heuristic("GET /inventory/123 returned 503 Service Unavailable")
    assert result["category"] == "DEPENDENCY_FAILURE"
    assert result["confidence"] >= 0.8


def test_locator_failure_classification():
    result = _heuristic("locator('button') strict mode violation")
    assert result["category"] == "AUTOMATION_LOCATOR"
