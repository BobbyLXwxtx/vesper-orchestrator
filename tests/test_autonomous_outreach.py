from vesper.growth import GrowthSwarm
from vesper.growth.autonomous import AutonomousOutreach


def test_disarmed_lists_would_send(monkeypatch):
    monkeypatch.delenv("GROWTH_AUTONOMOUS", raising=False)
    g = GrowthSwarm()
    p = g.add_prospect("Co", email="a@b.com", pain_hint="admin")
    g.create_email_sequence(p, activate=True)
    report = AutonomousOutreach(g).tick()
    assert report.armed is False
    assert report.sent == 0
    assert report.skipped >= 1


def test_force_send_without_smtp_fails_gracefully(monkeypatch):
    monkeypatch.setenv("GROWTH_AUTONOMOUS", "1")
    monkeypatch.delenv("GROWTH_SMTP_HOST", raising=False)
    g = GrowthSwarm()
    p = g.add_prospect("Co", email="a@b.com")
    g.create_email_sequence(p, activate=True)
    report = AutonomousOutreach(g).tick(force=True)
    assert report.failed >= 1 or report.sent == 0


def test_enroll_all_skips_without_email():
    g = GrowthSwarm()
    g.add_prospect("NoEmail")
    g.add_prospect("HasEmail", email="x@y.com")
    auto = AutonomousOutreach(g)
    enrolled = auto.enroll_all_with_email()
    assert len(enrolled) == 1
