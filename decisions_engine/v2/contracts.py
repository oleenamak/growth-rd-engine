"""V2 boundaries: tenant-scoped evidence, connector capability, and action intent."""
from __future__ import annotations

from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


ContractVersion = Literal["v2"]
DataLabel = Literal["real", "simulated", "demo"]
ExecutionMode = Literal["simulation", "live"]


class TenantContext(BaseModel):
    """Explicit scope passed from the authenticated boundary into every operation."""

    model_config = ConfigDict(extra="forbid")

    contract_version: ContractVersion = "v2"
    tenant_id: str = Field(min_length=1)
    workspace_id: str = Field(min_length=1)
    actor_id: str = Field(min_length=1)
    environment: ExecutionMode


class EvidenceRecord(BaseModel):
    """Normalized, provenance-bearing evidence; subject keys must be pseudonymous."""

    model_config = ConfigDict(extra="forbid")

    contract_version: ContractVersion = "v2"
    tenant_id: str = Field(min_length=1)
    workspace_id: str = Field(min_length=1)
    source_system: str = Field(min_length=1)
    source_record_id: str = Field(min_length=1)
    source_schema_version: str = Field(min_length=1)
    evidence_type: Literal["event", "aggregate", "research_note"]
    event_name: str = Field(min_length=1)
    observed_at: AwareDatetime
    subject_key: str | None = None
    attributes: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    source_ref: str | None = None
    mapping_version: str = Field(min_length=1)
    data_label: DataLabel


class ConnectorCapabilities(BaseModel):
    """Declared adapter abilities; authorization is checked separately at execution."""

    model_config = ConfigDict(extra="forbid")

    contract_version: ContractVersion = "v2"
    connector_id: str = Field(min_length=1)
    connector_version: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    operations: set[str] = Field(default_factory=set)
    supports_idempotency: bool = False
    supports_reconciliation: bool = False
    simulation_only: bool = True


class ActionIntent(BaseModel):
    """Validated request to perform one adapter operation."""

    model_config = ConfigDict(extra="forbid")

    contract_version: ContractVersion = "v2"
    tenant_id: str = Field(min_length=1)
    workspace_id: str = Field(min_length=1)
    experiment_id: str = Field(min_length=1)
    operation: str = Field(min_length=1)
    idempotency_key: str = Field(min_length=12)
    execution_mode: ExecutionMode
    payload: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    data_label: DataLabel


def assert_tenant_scope(context: TenantContext, record: BaseModel) -> None:
    """Fail closed when a persisted/queued record does not match active tenant scope."""
    record_tenant = getattr(record, "tenant_id", None)
    record_workspace = getattr(record, "workspace_id", None)
    if record_tenant != context.tenant_id or record_workspace != context.workspace_id:
        raise PermissionError("record is outside the active tenant/workspace scope")
