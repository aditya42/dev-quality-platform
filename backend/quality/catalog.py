"""Only reviewed IDs can reach an execution adapter."""
# adapter, method, owning team
CASES = {
    "CHK-001": ("playwright", "test_checkout", "Checkout"),
    "CHK-002": ("pytest", "test_decline", "Payments"),
    "CHK-003": ("playwright", "test_cart", "Checkout"),
    "AUTH-001": ("junit", "requiresLogin", "Identity"),
    "INV-001": ("pytest", "test_no_stock", "Inventory"),
    "CAT-001": ("junit", "catalog", "Catalog"),
}


def gate(expected, results):
    if not expected or len(set(expected)) != len(expected) or not set(expected) <= CASES.keys():
        return "BLOCK"
    if sorted(expected) != sorted(r["id"] for r in results):
        return "BLOCK"
    return "PASS" if all(r["status"] == "PASS" for r in results) else "BLOCK"
