"""Domain-verified flaw packs — the ``/ee`` flaw library tier.

Packs bundle ``FlawedProposal`` records that have been reviewed against
real domain documents. Each pack declares its verifier and evidence;
installing one requires ``Feature.DOMAIN_VERIFIED_PACKS`` and commits
an audit event, so enterprise entitlements stay on the same
deterministic gates as core actions.
"""
from dataclasses import dataclass

from ee.license import Feature, License, LicenseError, require_feature
from src.engine import Engine
from src.schemas import FlawedProposal, SchemaError


@dataclass(frozen=True)
class DomainPack:
    """A verified bundle of flawed proposals for one domain."""

    key: str
    domain: str
    verified_by: str
    evidence: str
    proposals: tuple[FlawedProposal, ...]

    def __post_init__(self) -> None:
        if not self.key or not self.verified_by or not self.evidence:
            raise SchemaError("pack requires key, verified_by and evidence")
        if not self.proposals:
            raise SchemaError("pack must contain at least one proposal")


def install_pack(
    engine: Engine,
    pack: DomainPack,
    license: License | None,
    *,
    at: str,
    actor: str,
) -> tuple[FlawedProposal, ...]:
    """Register every proposal in ``pack``, gated on entitlement.

    Atomic: either all proposals register or none — a conflict partway
    raises ``EngineError`` before mutating (registration is checked
    first, then applied).
    """
    lic = require_feature(license, Feature.DOMAIN_VERIFIED_PACKS)
    conflicts = [
        p.id
        for p in pack.proposals
        if engine.proposals.get(p.id) is not None
        and engine.proposals[p.id] != p
    ]
    if conflicts:
        raise LicenseError(
            f"pack {pack.key} conflicts on proposal ids {conflicts}"
        )
    for p in pack.proposals:
        engine.register_proposal(p, at=at, actor=actor)
    engine.audit.append(
        at=at,
        actor=actor,
        action="ee.pack.installed",
        entity_type="DomainPack",
        entity_id=pack.key,
        tenant_id="",
        payload={
            "domain": pack.domain,
            "proposals": str(len(pack.proposals)),
            "verified_by": pack.verified_by,
            "licensee": lic.licensee,
        },
    )
    return pack.proposals
