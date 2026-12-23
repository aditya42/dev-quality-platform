from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import Repository, TestCase, TestMapping


SEED_TESTS = [
    ("CHK-001", "Checkout happy path", "checkout", "quality/checks.py", ["smoke", "e2e"]),
    ("CHK-002", "Checkout payment decline", "payment", "quality/checks.py", ["regression"]),
    ("CHK-003", "Cart to checkout", "checkout", "quality/checks.py", ["smoke"]),
    ("AUTH-001", "Unauthenticated orders rejected", "auth", "quality/ShopTest.java", ["smoke", "security"]),
    ("INV-001", "Inventory unavailable", "inventory", "quality/checks.py", ["regression"]),
    ("CAT-001", "Product details load", "catalog", "quality/ShopTest.java", ["smoke"]),
]


SEED_MAPPINGS = [
    ("checkout", "backend/quality/ShopTest.java", "auth", "AUTH-001", 1.0),
    ("checkout", "backend/quality/ShopTest.java", "catalog", "CAT-001", 1.0),
    ("checkout", "backend/quality/checks.py", "checkout", "CHK-001", 1.0),
    ("checkout", "backend/quality/checks.py", "checkout", "CHK-003", 1.0),
    ("checkout", "backend/quality/checks.py", "payment", "CHK-002", 1.0),
    ("checkout", "backend/quality/checks.py", "inventory", "INV-001", 1.0),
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
