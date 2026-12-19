"""Typed contracts at the agent -> engine boundary. Agents propose JSON; nothing persists until it validates."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Mode = Literal["discovery", "validation", "optimization"]
DataLabel = Literal["real", "simulated", "demo"]


class AgentRun(BaseModel):
    agent: str
    model: str | None = None
    prompt_version: str | None = None
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    cost_usd: float | None = Field(default=None, ge=0)
    cost_is_estimate: bool = True


class HypothesisProposal(BaseModel):
    statement: str = Field(min_length=10)
    mechanism: str = Field(min_length=5, description="why the change should move the metric")
    primary_metric: str
    opportunity_id: str | None = None
    parent_learning_id: str | None = None
    run: AgentRun | None = None


class Guardrail(BaseModel):
    metric: str
    max_increase: float = Field(gt=0, description="absolute increase in a bad-event rate that stops the test")


class Plan(BaseModel):
    """Preregistration. Locked (hashed) when the launch is authorized; edits after that are rejected."""

    objective: str
    hypothesis: str
    mechanism: str
    evidence_mode: Mode
    population: str
    assignment_unit: str = "user"
    control: str
    treatment: str
    primary_metric: str
    direction: Literal["increase", "decrease"] = "increase"
    guardrails: list[Guardrail] = []
    baseline: float = Field(gt=0, lt=1)
    mde: float = Field(description="smallest absolute change worth acting on, e.g. 0.02 = 2 pp")
    alpha: float = Field(default=0.05, gt=0, le=0.2)
    power: float = Field(default=0.8, ge=0.5, le=0.99)
    allocation_ratio: float = Field(default=1.0, gt=0)
    sample_size_method: Literal["pooled", "unpooled", "arcsine"] = "pooled"
    sample_size_per_arm: int = Field(gt=0)
    daily_eligible: float = Field(gt=0)
    maturation_days: int = Field(default=0, ge=0)
    max_duration_days: int = Field(gt=0)
    budget: float = Field(default=0, ge=0)
    stopping_rule: Literal["fixed_horizon"] = "fixed_horizon"
    decision_rule: str = Field(min_length=10)
    equivalence_margin: float | None = Field(default=None, gt=0)
    practical_threshold: float | None = Field(default=None, ge=0)
    success_threshold: float | None = Field(default=None, gt=0, lt=1, description="validation mode: the bar to clear")

    @field_validator("mde")
    @classmethod
    def _mde(cls, v):
        if v == 0 or abs(v) >= 1:
            raise ValueError("mde must be a non-zero absolute difference between -1 and 1")
        return v

    @model_validator(mode="after")
    def _mode_fields(self):
        if self.evidence_mode == "validation" and self.success_threshold is None:
            raise ValueError("validation mode needs success_threshold (the preregistered bar)")
        if not 0 < self.baseline + self.mde < 1:
            raise ValueError("baseline + mde must stay between 0 and 1")
        return self


class ResearchDesign(BaseModel):
    """Preregistered qualitative discovery or demand-validation design (no fake A/B statistics)."""

    objective: str = Field(min_length=3)
    hypothesis: str = Field(min_length=10)
    mechanism: str = Field(min_length=5)
    evidence_mode: Literal["discovery", "validation"]
    method: str = Field(min_length=3, description="interviews, smoke test, concierge, deposit test, etc.")
    population: str = Field(min_length=3)
    primary_metric: str = Field(min_length=2)
    target_sample: int = Field(gt=0)
    daily_eligible: float | None = Field(default=None, gt=0)
    max_duration_days: int = Field(gt=0)
    decision_rule: str = Field(min_length=10)
    success_criteria: str = Field(min_length=3)
    budget: float = Field(default=0, ge=0)
    success_threshold: float | None = Field(default=None, gt=0, lt=1)

    @model_validator(mode="after")
    def _validation_bar(self):
        if self.evidence_mode == "validation" and self.success_threshold is None:
            raise ValueError("demand validation needs a predeclared success threshold")
        if self.evidence_mode == "validation" and self.daily_eligible is None:
            raise ValueError("demand validation needs an estimate of eligible people per day")
        return self


class ArmResult(BaseModel):
    arm: Literal["control", "treatment"]
    assigned: int = Field(ge=0)
    conversions: int = Field(ge=0)
    exposed: int | None = Field(default=None, ge=0)


class LearningProposal(BaseModel):
    expected: str
    actual: str
    conclusion: str = Field(min_length=10)
    applicability: str
    remaining_uncertainty: str
    next_action: str = Field(min_length=5)
    supports_hypothesis: bool | None = None


class ActionRequest(BaseModel):
    """An action an agent wants to take. Risk dimensions are 0, 1 or 2 (see docs/ARCHITECTURE.md)."""

    action_type: str
    experiment_id: str | None = None
    channel: str | None = None
    amount: float = Field(default=0, ge=0)
    payload: dict = {}


class Rubric(BaseModel):
    """Opportunity ratings, 0-5 each, against written anchors (docs/METHODS.md)."""

    strategic_alignment: int = Field(ge=0, le=5)
    commercial_upside: int = Field(ge=0, le=5)
    evidence: int = Field(ge=0, le=5)
    learning_value: int = Field(ge=0, le=5)
    speed_to_signal: int = Field(ge=0, le=5)
    resource_efficiency: int = Field(ge=0, le=5)


class QualityScores(BaseModel):
    """Decision quality, 1-5 per dimension with 1/3/5 anchors. Scored before the outcome is known."""

    framing: int = Field(ge=1, le=5)
    alternatives: int = Field(ge=1, le=5)
    information: int = Field(ge=1, le=5)
    tradeoffs: int = Field(ge=1, le=5)
    reasoning: int = Field(ge=1, le=5)
    commitment: int = Field(ge=1, le=5)
    rationale: str = Field(min_length=10)
