from datetime import timedelta

from vesper.growth import GrowthSwarm
from vesper.growth.sequences import mark_sent, steps_due


def test_build_and_activate_sequence():
    g = GrowthSwarm()
    p = g.add_prospect(
        "ABC Law",
        decision_maker="Jane Partner",
        email="jane@example.com",
        pain_hint="high intake costs",
    )
    seq = g.create_email_sequence(p, activate=True)
    assert seq.status.value == "active"
    assert len(seq.steps) == 3
    assert "ABC Law" in seq.steps[0].subject
    assert "STOP" in seq.steps[0].body or "opt-out" in seq.steps[0].body.lower()


def test_due_steps_progression():
    g = GrowthSwarm()
    p = g.add_prospect("Co", email="a@b.com", pain_hint="paperwork")
    seq = g.create_email_sequence(p, activate=True)
    start = seq.steps[0].due_at
    due0 = steps_due(seq, now=start)
    assert len(due0) == 1
    mark_sent(seq.steps[0], when=start)
    later = start + timedelta(days=10)
    due_later = steps_due(seq, now=later)
    assert len(due_later) >= 1


def test_process_dry_run_no_smtp():
    g = GrowthSwarm()
    p = g.add_prospect("Co2", email="x@y.com")
    g.create_email_sequence(p, activate=True)
    results = g.process_due_emails(send=False)
    assert results
    assert results[0]["status"] == "due_preview"
