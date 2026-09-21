from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import Repository, TestCase, TestMapping


SEED_TESTS = [
    ("CHK-001", "Checkout happy path", "checkout", "tests/checkout/happy.spec.ts", ["smoke", "e2e"]),
    ("CHK-002", "Checkout payment decline", "payment", "tests/payment/decline.spec.ts", ["regression"]),
    ("CHK-003", "Cart to checkout", "checkout", "tests/checkout/cart.spec.ts", ["smoke"]),
    ("AUTH-001", "Authenticated checkout", "auth", "tests/auth/checkout-auth.spec.ts", ["smoke", "security"]),
    ("INV-001", "Inventory unavailable", "inventory", "tests/inventory/unavailable.spec.ts", ["regression"]),
    ("CAT-001", "Product details load", "catalog", "tests/catalog/pdp.spec.ts", ["smoke"]),
]


SEED_MAPPINGS = [
    ("checkout", "services/checkout", "checkout", "CHK-001", 0.98),
    ("checkout", "services/checkout", "checkout", "CHK-003", 0.95),
    ("checkout", "services/payment", "payment", "CHK-002", 0.98),
    ("checkout", "services/auth", "auth", "AUTH-001", 0.95),
    ("checkout", "services/inventory", "inventory", "INV-001", 0.92),
    ("checkout", "services/catalog", "catalog", "CAT-001", 0.90),
]


def seed(db: Session) -> None:
    if not db.scalar(select(Repository).where(Repository.name == "checkout")):
        db.add(Repository(name="checkout", default_branch="main"))
    for external_id, name, component, path, tags in SEED_TESTS:
        if not db.scalar(select(TestCase).where(TestCase.external_id == external_id)):
            db.add(TestCase(external_id=external_id, name=name, component=component, file_path=path, tags=tags))
    db.commit()
    for repo, source, component, test_id, confidence in SEED_MAPPINGS:
        exists = db.scalar(
            select(TestMapping).where(
                TestMapping.repo_name == repo,
                TestMapping.source_path == source,
                TestMapping.test_external_id == test_id,
            )
        )
        if not exists:
            db.add(TestMapping(repo_name=repo, source_path=source, component=component, test_external_id=test_id, confidence=confidence))
    db.commit()
