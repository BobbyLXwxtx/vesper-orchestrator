import json
from unittest.mock import patch

import pytest

from vesper.integrations.hubspot import (
    DEFAULT_STAGE_MAP,
    HubSpotClient,
    HubSpotConfig,
    HubSpotError,
)


def test_config_from_env(monkeypatch):
    monkeypatch.setenv("HUBSPOT_ACCESS_TOKEN", "pat-test")
    monkeypatch.setenv("HUBSPOT_PIPELINE_ID", "default")
    monkeypatch.setenv(
        "HUBSPOT_STAGE_MAP_JSON",
        json.dumps({"proposal": "presentationscheduled"}),
    )
    cfg = HubSpotConfig.from_env()
    assert cfg.enabled
    assert cfg.pipeline_id == "default"
    assert cfg.stage_map["proposal"] == "presentationscheduled"


def test_disabled_without_token(monkeypatch):
    monkeypatch.delenv("HUBSPOT_ACCESS_TOKEN", raising=False)
    cfg = HubSpotConfig.from_env()
    assert cfg.enabled is False
    client = HubSpotClient(cfg)
    with pytest.raises(HubSpotError, match="HUBSPOT_ACCESS_TOKEN"):
        client.create_contact({"email": "a@b.com"})


def test_dealstage_mapping():
    client = HubSpotClient(HubSpotConfig(access_token="x", stage_map=dict(DEFAULT_STAGE_MAP)))
    assert client.dealstage_for("closed_won") == "closedwon"
    assert client.dealstage_for("proposal") == "presentationscheduled"


def test_upsert_contact_creates_when_missing():
    client = HubSpotClient(HubSpotConfig(access_token="tok"))
    with patch.object(client, "find_contact_by_email", return_value=None), patch.object(
        client, "create_contact", return_value={"id": "1", "properties": {"email": "a@b.com"}}
    ) as create:
        out = client.upsert_contact("a@b.com", firstname="A", company="Co")
        assert out["_vesper_action"] == "created"
        create.assert_called_once()


def test_upsert_contact_updates_when_found():
    client = HubSpotClient(HubSpotConfig(access_token="tok"))
    with patch.object(
        client, "find_contact_by_email", return_value={"id": "99", "properties": {}}
    ), patch.object(client, "update_contact", return_value={"id": "99"}) as update:
        out = client.upsert_contact("a@b.com", firstname="A")
        assert out["_vesper_action"] == "updated"
        update.assert_called_once()


def test_create_deal_for_vesper_amount():
    client = HubSpotClient(HubSpotConfig(access_token="tok", pipeline_id="default"))
    with patch.object(client, "create_deal", return_value={"id": "d1"}) as create:
        client.create_deal_for_vesper(
            dealname="Acme", amount_cents=4900, vesper_stage="proposal"
        )
        props = create.call_args[0][0]
        assert props["amount"] == "49.00"
        assert props["dealstage"] == "presentationscheduled"
