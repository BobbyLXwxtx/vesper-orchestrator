"""CRM pipeline tracking — stage moves, history, snapshot metrics."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Sequence

from .models import (
    DealStage,
    Opportunity,
    PipelineSnapshot,
    PipelineStageBucket,
    PipelineTransition,
)

STAGE_ORDER: List[DealStage] = [
    DealStage.lead,
    DealStage.outreach,
    DealStage.qualified,
    DealStage.opportunity,
    DealStage.proposal,
    DealStage.negotiation,
    DealStage.contract,
    DealStage.closed_won,
    DealStage.onboarded,
    DealStage.renewal,
    DealStage.expansion,
]

CLOSED_STAGES = {DealStage.closed_won, DealStage.closed_lost}


def stage_index(stage: DealStage) -> int:
    try:
        return STAGE_ORDER.index(stage)
    except ValueError:
        return -1


class PipelineTracker:
    """In-memory opportunity stage history and snapshots."""

    def __init__(self) -> None:
        self.transitions: List[PipelineTransition] = []
        self._by_opp: Dict[str, List[PipelineTransition]] = {}

    def record(
        self,
        opportunity: Opportunity,
        to_stage: DealStage,
        *,
        reason: str = "",
        actor: str = "system",
        allow_backward: bool = True,
    ) -> PipelineTransition:
        from_stage = opportunity.stage
        if from_stage == to_stage:
            raise ValueError(f"opportunity already in stage {to_stage.value}")
        if not allow_backward and stage_index(to_stage) < stage_index(from_stage):
            if to_stage != DealStage.closed_lost:
                raise ValueError(
                    f"backward move {from_stage.value} → {to_stage.value} not allowed"
                )
        tr = PipelineTransition(
            opportunity_id=opportunity.opportunity_id,
            from_stage=from_stage,
            to_stage=to_stage,
            reason=reason,
            actor=actor,
            amount_cents=opportunity.amount_cents,
        )
        opportunity.stage = to_stage
        opportunity.updated_at = datetime.utcnow()
        if to_stage == DealStage.closed_lost and reason:
            opportunity.lost_reason = reason
        self.transitions.append(tr)
        self._by_opp.setdefault(opportunity.opportunity_id, []).append(tr)
        return tr

    def history(self, opportunity_id: str) -> List[PipelineTransition]:
        return list(self._by_opp.get(opportunity_id, []))

    def snapshot(self, opportunities: Sequence[Opportunity]) -> PipelineSnapshot:
        buckets: Dict[DealStage, PipelineStageBucket] = {}
        total_open = 0
        total_open_deals = 0
        weighted = 0
        won = 0
        lost = 0
        for opp in opportunities:
            b = buckets.get(opp.stage)
            if b is None:
                b = PipelineStageBucket(stage=opp.stage)
                buckets[opp.stage] = b
            b.count += 1
            b.amount_cents += opp.amount_cents
            b.opportunity_ids.append(opp.opportunity_id)
            if opp.stage == DealStage.closed_won:
                won += opp.amount_cents
            elif opp.stage == DealStage.closed_lost:
                lost += 1
            elif opp.stage not in CLOSED_STAGES:
                total_open += opp.amount_cents
                total_open_deals += 1
                weighted += int(opp.amount_cents * (opp.win_probability / 100.0))
        ordered = []
        for s in list(STAGE_ORDER) + [DealStage.closed_lost]:
            if s in buckets:
                ordered.append(buckets[s])
        for s, b in buckets.items():
            if b not in ordered:
                ordered.append(b)
        return PipelineSnapshot(
            stages=ordered,
            total_open_cents=total_open,
            total_open_deals=total_open_deals,
            weighted_pipeline_cents=weighted,
            closed_won_cents=won,
            closed_lost_count=lost,
            transitions_recorded=len(self.transitions),
        )

    def board(self, opportunities: Sequence[Opportunity]) -> Dict[str, List[Dict[str, Any]]]:
        board: Dict[str, List[Dict[str, Any]]] = {s.value: [] for s in STAGE_ORDER}
        board.setdefault(DealStage.closed_lost.value, [])
        for opp in opportunities:
            updated = getattr(opp, "updated_at", opp.created_at)
            card = {
                "opportunity_id": opp.opportunity_id,
                "account_id": opp.account_id,
                "amount_cents": opp.amount_cents,
                "win_probability": opp.win_probability,
                "product": opp.product,
                "owner": getattr(opp, "owner", "founder"),
                "next_step": getattr(opp, "next_step", ""),
                "updated_at": updated.isoformat() if hasattr(updated, "isoformat") else str(updated),
            }
            board.setdefault(opp.stage.value, []).append(card)
        return board
