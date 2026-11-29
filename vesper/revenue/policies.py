"""Approved commercial policy — thresholds, discount bands, no custom pricing."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

from .models import DealStage


@dataclass(frozen=True)
class StageThreshold:
    min_confidence: float
    max_risk: float
    label: str


# Confidence thresholds from the Revenue Swarm spec
STAGE_THRESHOLDS: Dict[DealStage, StageThreshold] = {
    DealStage.lead: StageThreshold(90.0, 20.0, "Lead Creation"),
    DealStage.outreach: StageThreshold(95.0, 10.0, "Outreach"),
    DealStage.qualified: StageThreshold(90.0, 20.0, "Qualification \u2192 Opportunity"),
    DealStage.proposal: StageThreshold(95.0, 15.0, "Proposal"),
    DealStage.negotiation: StageThreshold(90.0, 25.0, "Negotiation"),
    DealStage.contract: StageThreshold(99.0, 5.0, "Contract"),
}


@dataclass(frozen=True)
class DiscountBand:
    max_pct: float
    approver: str  # auto | manager | director | executive


COMMERCIAL_APPROVAL: Tuple[DiscountBand, ...] = (
    DiscountBand(10.0, "auto"),
    DiscountBand(20.0, "manager"),
    DiscountBand(30.0, "director"),
    DiscountBand(100.0, "executive"),
)

# Only approved template IDs may be used for proposals/contracts
APPROVED_PROPOSAL_TEMPLATES = frozenset({"std_proposal_v1", "std_roi_v1", "std_impl_v1"})
APPROVED_CONTRACT_TEMPLATES = frozenset({"msa_v1", "order_form_v1", "dpa_v1"})
APPROVED_PRODUCTS = frozenset({"vesper_pro", "forge_bond", "nexus_capacity"})


def discount_approver(discount_pct: float) -> str:
    pct = max(0.0, float(discount_pct))
    for band in COMMERCIAL_APPROVAL:
        if pct <= band.max_pct:
            return band.approver
    return "executive"


def stage_may_auto(stage: DealStage, confidence: float, risk: float) -> Tuple[bool, str]:
    thr = STAGE_THRESHOLDS.get(stage)
    if thr is None:
        return False, f"no auto policy for stage {stage.value}"
    if confidence >= thr.min_confidence and risk <= thr.max_risk:
        return True, (
            f"{thr.label}: confidence {confidence:.1f}>={thr.min_confidence}, "
            f"risk {risk:.1f}<={thr.max_risk}"
        )
    return (
        False,
        f"{thr.label}: needs confidence>={thr.min_confidence} and risk<={thr.max_risk} "
        f"(got conf={confidence:.1f}, risk={risk:.1f})",
    )
