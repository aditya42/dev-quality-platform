from typing import Any
from pydantic import BaseModel, Field


class ImpactRequest(BaseModel):
    repository: str
    commit: str = "working-tree"
    changed_files: list[str] = Field(default_factory=list)


class ImpactResponse(BaseModel):
    risk: str
    risk_score: int
    recommended_tests: int
    components: list[str]
    tests: list[str]
    reasons: list[str]


class ReserveUserRequest(BaseModel):
    domain: str = "checkout"
    environment: str = "qa"
    ttl_minutes: int = 30


class CreateOrderRequest(BaseModel):
    environment: str = "qa"
    locale: str = "en-US"
    sku: str = "DEMO-SKU-001"
    quantity: int = 1


class EnvCheckRequest(BaseModel):
    environment: str


class RunChangedRequest(ImpactRequest):
    environment: str = "qa"


class FailureSeed(BaseModel):
    test_id: str
    message: str
    evidence: dict[str, Any] = Field(default_factory=dict)


class FailureAnalyzeRequest(BaseModel):
    failures: list[FailureSeed] = Field(default_factory=list)


class CheckRequest(BaseModel):
    repository: str = "checkout"
    commit: str = "working-tree"
    environment: str = "qa"
    changed_files: list[str] = Field(default_factory=list)
