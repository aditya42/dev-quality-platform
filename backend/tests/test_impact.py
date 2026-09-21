from app.services.impact import _infer_components


def test_component_inference():
    result = _infer_components(["services/payment/card_service.py", "ui/checkout/page.tsx"])
    assert "payment" in result
    assert "checkout" in result
