"""HubSpot CRM API v3 client (private app / service key bearer token).

Env:
  HUBSPOT_ACCESS_TOKEN   required for live calls
  HUBSPOT_PIPELINE_ID    optional (default "default")
  HUBSPOT_STAGE_MAP_JSON optional JSON mapping Vesper stage -> HubSpot dealstage id
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

API_BASE = "https://api.hubapi.com"


class HubSpotError(RuntimeError):
    def __init__(self, message: str, *, status: Optional[int] = None, body: str = "") -> None:
        super().__init__(message)
        self.status = status
        self.body = body


DEFAULT_STAGE_MAP: Dict[str, str] = {
    "lead": "appointmentscheduled",
    "outreach": "appointmentscheduled",
    "qualified": "qualifiedtobuy",
    "opportunity": "qualifiedtobuy",
    "proposal": "presentationscheduled",
    "negotiation": "decisionmakerboughtin",
    "contract": "contractsent",
    "closed_won": "closedwon",
    "closed_lost": "closedlost",
    "onboarded": "closedwon",
    "renewal": "closedwon",
    "expansion": "closedwon",
}


@dataclass
class HubSpotConfig:
    access_token: str = ""
    pipeline_id: str = "default"
    stage_map: Dict[str, str] = field(default_factory=lambda: dict(DEFAULT_STAGE_MAP))
    base_url: str = API_BASE
    timeout_s: float = 30.0

    @classmethod
    def from_env(cls) -> "HubSpotConfig":
        token = os.getenv("HUBSPOT_ACCESS_TOKEN", "").strip()
        pipeline = os.getenv("HUBSPOT_PIPELINE_ID", "default").strip() or "default"
        stage_map = dict(DEFAULT_STAGE_MAP)
        raw = os.getenv("HUBSPOT_STAGE_MAP_JSON", "").strip()
        if raw:
            try:
                override = json.loads(raw)
                if isinstance(override, dict):
                    stage_map.update({str(k): str(v) for k, v in override.items()})
            except json.JSONDecodeError as exc:
                raise HubSpotError("HUBSPOT_STAGE_MAP_JSON is not valid JSON") from exc
        return cls(access_token=token, pipeline_id=pipeline, stage_map=stage_map)

    @property
    def enabled(self) -> bool:
        return bool(self.access_token)


class HubSpotClient:
    """Thin CRM v3 client: contacts, companies, deals, search, associations."""

    def __init__(self, config: Optional[HubSpotConfig] = None) -> None:
        self.config = config or HubSpotConfig.from_env()

    def dealstage_for(self, vesper_stage: str) -> str:
        return self.config.stage_map.get(
            vesper_stage, self.config.stage_map.get("opportunity", "qualifiedtobuy")
        )

    def _request(
        self,
        method: str,
        path: str,
        *,
        body: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, str]] = None,
        require_token: bool = True,
    ) -> Dict[str, Any]:
        if require_token and not self.config.enabled:
            raise HubSpotError("HUBSPOT_ACCESS_TOKEN is not configured")
        if not self.config.enabled:
            return {"skipped": True, "reason": "no_token"}

        url = self.config.base_url.rstrip("/") + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        data = None
        headers = {
            "Authorization": f"Bearer {self.config.access_token}",
            "Content-Type": "application/json",
        }
        if body is not None:
            data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
        try:
            with urllib.request.urlopen(req, timeout=self.config.timeout_s) as resp:
                raw = resp.read().decode("utf-8")
                if not raw:
                    return {}
                parsed = json.loads(raw)
                return parsed if isinstance(parsed, dict) else {"data": parsed}
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")
            raise HubSpotError(
                f"HubSpot {method.upper()} {path} failed: {exc.code}",
                status=exc.code,
                body=err_body,
            ) from exc
        except urllib.error.URLError as exc:
            raise HubSpotError(f"HubSpot connection error: {exc.reason}") from exc

    def create_contact(self, properties: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/crm/v3/objects/contacts", body={"properties": properties})

    def update_contact(self, contact_id: str, properties: Dict[str, Any]) -> Dict[str, Any]:
        return self._request(
            "PATCH", f"/crm/v3/objects/contacts/{contact_id}", body={"properties": properties}
        )

    def get_contact(self, contact_id: str) -> Dict[str, Any]:
        return self._request("GET", f"/crm/v3/objects/contacts/{contact_id}")

    def search_contacts(
        self,
        filters: List[Dict[str, Any]],
        *,
        properties: Optional[List[str]] = None,
        limit: int = 10,
    ) -> Dict[str, Any]:
        body: Dict[str, Any] = {
            "filterGroups": [{"filters": filters}],
            "limit": limit,
        }
        if properties:
            body["properties"] = properties
        return self._request("POST", "/crm/v3/objects/contacts/search", body=body)

    def find_contact_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        result = self.search_contacts(
            [{"propertyName": "email", "operator": "EQ", "value": email}],
            properties=["email", "firstname", "lastname", "company"],
            limit=1,
        )
        results = result.get("results") or []
        return results[0] if results else None

    def upsert_contact(
        self,
        email: str,
        *,
        firstname: str = "",
        lastname: str = "",
        company: str = "",
        phone: str = "",
        lifecyclestage: str = "lead",
        extra: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        props: Dict[str, Any] = {"email": email, "lifecyclestage": lifecyclestage}
        if firstname:
            props["firstname"] = firstname
        if lastname:
            props["lastname"] = lastname
        if company:
            props["company"] = company
        if phone:
            props["phone"] = phone
        if extra:
            props.update(extra)
        existing = self.find_contact_by_email(email)
        if existing and existing.get("id"):
            cid = str(existing["id"])
            updated = self.update_contact(cid, props)
            updated["_vesper_action"] = "updated"
            return updated
        created = self.create_contact(props)
        created["_vesper_action"] = "created"
        return created

    def create_company(self, properties: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/crm/v3/objects/companies", body={"properties": properties})

    def update_company(self, company_id: str, properties: Dict[str, Any]) -> Dict[str, Any]:
        return self._request(
            "PATCH", f"/crm/v3/objects/companies/{company_id}", body={"properties": properties}
        )

    def search_companies(
        self,
        filters: List[Dict[str, Any]],
        *,
        properties: Optional[List[str]] = None,
        limit: int = 10,
    ) -> Dict[str, Any]:
        body: Dict[str, Any] = {
            "filterGroups": [{"filters": filters}],
            "limit": limit,
        }
        if properties:
            body["properties"] = properties
        return self._request("POST", "/crm/v3/objects/companies/search", body=body)

    def find_company_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        result = self.search_companies(
            [{"propertyName": "name", "operator": "EQ", "value": name}],
            properties=["name", "domain"],
            limit=1,
        )
        results = result.get("results") or []
        return results[0] if results else None

    def upsert_company(
        self,
        name: str,
        *,
        domain: str = "",
        industry: str = "",
        extra: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        props: Dict[str, Any] = {"name": name}
        if domain:
            props["domain"] = domain
        if industry:
            props["industry"] = industry
        if extra:
            props.update(extra)
        existing = self.find_company_by_name(name)
        if existing and existing.get("id"):
            cid = str(existing["id"])
            updated = self.update_company(cid, props)
            updated["_vesper_action"] = "updated"
            return updated
        created = self.create_company(props)
        created["_vesper_action"] = "created"
        return created

    def create_deal(self, properties: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/crm/v3/objects/deals", body={"properties": properties})

    def update_deal(self, deal_id: str, properties: Dict[str, Any]) -> Dict[str, Any]:
        return self._request(
            "PATCH", f"/crm/v3/objects/deals/{deal_id}", body={"properties": properties}
        )

    def get_deal(self, deal_id: str) -> Dict[str, Any]:
        return self._request("GET", f"/crm/v3/objects/deals/{deal_id}")

    def create_deal_for_vesper(
        self,
        *,
        dealname: str,
        amount_cents: int = 0,
        vesper_stage: str = "opportunity",
        closedate: Optional[str] = None,
        extra: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        props: Dict[str, Any] = {
            "dealname": dealname,
            "pipeline": self.config.pipeline_id,
            "dealstage": self.dealstage_for(vesper_stage),
        }
        if amount_cents:
            props["amount"] = f"{amount_cents / 100.0:.2f}"
        if closedate:
            props["closedate"] = closedate
        if extra:
            props.update(extra)
        return self.create_deal(props)

    def sync_deal_stage(
        self, deal_id: str, vesper_stage: str, *, amount_cents: Optional[int] = None
    ) -> Dict[str, Any]:
        props: Dict[str, Any] = {"dealstage": self.dealstage_for(vesper_stage)}
        if amount_cents is not None:
            props["amount"] = f"{amount_cents / 100.0:.2f}"
        return self.update_deal(deal_id, props)

    def associate(
        self,
        from_object: str,
        from_id: str,
        to_object: str,
        to_id: str,
        *,
        association_type_id: int,
    ) -> Dict[str, Any]:
        path = (
            f"/crm/v4/objects/{from_object}/{from_id}/associations/"
            f"{to_object}/{to_id}"
        )
        body = [
            {"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": association_type_id}
        ]
        return self._request("PUT", path, body=body)


def client_from_env() -> HubSpotClient:
    return HubSpotClient(HubSpotConfig.from_env())
