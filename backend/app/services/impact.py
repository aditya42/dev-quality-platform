from __future__ import annotations

from pathlib import PurePosixPath
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import TestCase, TestMapping
from app.schemas.schemas import ImpactRequest


HIGH_RISK = {"payment", "checkout", "auth", "identity", "security"}
COMPONENT_HINTS = {
    "payment": ["payment", "billing", "card"],
    "checkout": ["checkout", "cart", "order"],
    "auth": ["auth", "login", "ciam", "identity"],
    "catalog": ["catalog", "product", "search", "pdp"],
    "inventory": ["inventory", "stock", "availability"],
    "frontend": ["ui", "web", "frontend", "component", "page"],
}


def _infer_components(changed_files: list[str]) -> list[str]:
    found: set[str] = set()
    for file in changed_files:
        lower = file.lower()
        matched = False
        for component, hints in COMPONENT_HINTS.items():
            if any(hint in lower for hint in hints):
                found.add(component)
                matched = True
        if not matched and len(PurePosixPath(file).parts) > 1:
            found.add(PurePosixPath(file).parts[0].lower())
    return sorted(found or {"unknown"})


def analyze_impact(db: Session, req: ImpactRequest) -> dict:
    changed_files = req.changed_files or ["services/checkout/checkout_service.py"]
    components = _infer_components(changed_files)

    mapped_tests: set[str] = set()
    mappings = db.scalars(select(TestMapping).where(TestMapping.repo_name == req.repository)).all()
    for mapping in mappings:
        if any(mapping.source_path in file or mapping.component in components for file in changed_files):
            mapped_tests.add(mapping.test_external_id)

    if not mapped_tests:
        cases = db.scalars(select(TestCase).where(TestCase.component.in_(components))).all()
        mapped_tests.update(case.external_id for case in cases)

    if not mapped_tests:
        all_cases = db.scalars(select(TestCase)).all()
        mapped_tests.update(case.external_id for case in all_cases if "smoke" in (case.tags or []))

    # A mixed diff must never hide the unmapped portion.
    from quality.catalog import CASES
    fallback = not req.changed_files or any(
        not any(file == m.source_path or file.startswith(m.source_path + "/") for m in mappings)
        for file in changed_files)
    if fallback:
        mapped_tests.update(CASES)
    high_hits = len(set(components) & HIGH_RISK)
    blast = min(len(changed_files) * 7, 35)
    score = min(100, 20 + blast + high_hits * 25 + min(len(mapped_tests), 20))
    risk = "HIGH" if score >= 70 else "MEDIUM" if score >= 40 else "LOW"

    reasons = [
        f"{len(changed_files)} changed file(s) mapped to {len(components)} component(s)",
        f"{len(mapped_tests)} associated test(s) selected",
    ]
    if high_hits:
        reasons.append("Change touches a high-risk transaction/security component")
    if fallback:
        reasons.append("Unmapped or empty diff selected the full checkout catalog")

    return {
        "risk": risk,
        "risk_score": score,
        "recommended_tests": len(mapped_tests),
        "components": components,
        "tests": sorted(mapped_tests),
        "reasons": reasons,
    }
