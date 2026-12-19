"""Deterministic, synthetic Ledgerly reference data for v2 development."""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


Scenario = Literal["positive", "null", "harmful", "tracking_gap"]


class SyntheticAssignment(BaseModel):
    """One pseudonymous assignment and its observed events; never a real user record."""

    model_config = ConfigDict(extra="forbid")

    tenant_id: str = "tenant_ledgerly_demo"
    workspace_id: str = "workspace_growth"
    experiment_id: str = "exp_first_invoice_guided_setup"
    account_key: str = Field(pattern=r"^acct_[0-9]{6}$")
    arm: Literal["control", "treatment"]
    assigned_at: AwareDatetime
    exposed: bool
    converted: bool
    data_label: Literal["simulated"] = "simulated"


class SimulationTruth(BaseModel):
    """Evaluator-only ground truth. Never include this object in agent context."""

    scenario: Scenario
    baseline_rate: float
    treatment_effect: float
    seed: int
    sample_size_per_arm: int


class LedgerlyFixture(BaseModel):
    """Observations and evaluator-only truth are separate fields by design."""

    model_config = ConfigDict(extra="forbid")

    company_id: str = "ledgerly_demo"
    company_label: Literal["fictional"] = "fictional"
    source_system: str = "ledgerly_synthetic"
    mapping_version: str = "ledgerly-events-v1"
    generated_at: AwareDatetime
    observations: list[SyntheticAssignment]
    truth: SimulationTruth


def generate_ledgerly_fixture(
    *,
    seed: int = 20261219,
    sample_size_per_arm: int = 6510,
    scenario: Scenario = "positive",
) -> LedgerlyFixture:
    """Generate reproducible experiment evidence with known, evaluator-only truth.

    The baseline, detectable effect, and sample-size assumptions mirror the
    existing README demo. All emitted records are synthetic and contain no PII.
    """
    if sample_size_per_arm < 1:
        raise ValueError("sample_size_per_arm must be positive")

    effect_by_scenario: dict[Scenario, float] = {
        "positive": 0.035,
        "null": 0.0,
        "harmful": -0.02,
        "tracking_gap": 0.035,
    }
    baseline = 0.20
    effect = effect_by_scenario[scenario]
    rng = random.Random(seed)
    generated_at = datetime(2026, 12, 19, tzinfo=timezone.utc)
    observations: list[SyntheticAssignment] = []

    for arm_index, arm in enumerate(("control", "treatment")):
        probability = baseline + (effect if arm == "treatment" else 0.0)
        for index in range(sample_size_per_arm):
            account_number = arm_index * sample_size_per_arm + index
            assigned_at = generated_at - timedelta(days=rng.randrange(0, 21))
            converted = rng.random() < probability
            exposed = True
            if scenario == "tracking_gap" and arm == "treatment":
                # Simulate dropped exposure logging while conversion logging remains.
                exposed = rng.random() >= 0.10
            observations.append(
                SyntheticAssignment(
                    account_key=f"acct_{account_number:06d}",
                    arm=arm,
                    assigned_at=assigned_at,
                    exposed=exposed,
                    converted=converted,
                )
            )

    return LedgerlyFixture(
        generated_at=generated_at,
        observations=observations,
        truth=SimulationTruth(
            scenario=scenario,
            baseline_rate=baseline,
            treatment_effect=effect,
            seed=seed,
            sample_size_per_arm=sample_size_per_arm,
        ),
    )
