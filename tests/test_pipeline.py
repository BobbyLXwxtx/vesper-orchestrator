from vesper.decision import DecisionAuthority
from vesper.revenue import Account, RevenueSwarm
from vesper.revenue.models import DealStage


def _opp(swarm: RevenueSwarm):
    lead = swarm.create_lead(
        Account(name="Pipeline Co"),
        signals={"growth": 90, "funding": 80, "tech_fit": 90},
    )
    swarm.qualify(lead, budget=True, score=90)
    return swarm.create_opportunity(lead, amount_cents=4900)


def test_move_stage_and_snapshot():
    s = RevenueSwarm(authority=DecisionAuthority())
    opp = _opp(s)
    s.move_stage(opp, DealStage.proposal, reason="demo done", actor="founder")
    assert opp.stage == DealStage.proposal
    hist = s.pipeline_history(opp.opportunity_id)
    assert len(hist) == 1
    assert hist[0]["to_stage"] == "proposal"
    snap = s.pipeline_snapshot()
    assert snap.total_open_deals >= 1
    assert snap.transitions_recorded >= 1
    board = s.pipeline_board()
    assert "proposal" in board
    assert any(c["opportunity_id"] == opp.opportunity_id for c in board["proposal"])


def test_closed_lost_reason():
    s = RevenueSwarm(authority=DecisionAuthority())
    opp = _opp(s)
    s.move_stage(opp, DealStage.closed_lost, reason="no budget")
    assert opp.stage == DealStage.closed_lost
    assert opp.lost_reason == "no budget"
    m = s.metrics()
    assert "pipeline_open_cents" in m


def test_same_stage_rejected():
    s = RevenueSwarm(authority=DecisionAuthority())
    opp = _opp(s)
    s.move_stage(opp, DealStage.proposal)
    try:
        s.move_stage(opp, DealStage.proposal)
        assert False, "expected ValueError"
    except ValueError:
        pass
