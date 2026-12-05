"""SQLite persistence for revenue swarm state."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional

from .models import Account, Contact, Lead, Opportunity, RevenueEvent


class SQLiteRevenueStore:
    def __init__(self, db_path: str = "revenue.db") -> None:
        self.db_path = str(db_path)
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS accounts (
                    account_id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS contacts (
                    contact_id TEXT PRIMARY KEY,
                    account_id TEXT,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS leads (
                    lead_id TEXT PRIMARY KEY,
                    account_id TEXT,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS opportunities (
                    opportunity_id TEXT PRIMARY KEY,
                    account_id TEXT,
                    lead_id TEXT,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS events (
                    event_id TEXT PRIMARY KEY,
                    topic TEXT,
                    payload TEXT NOT NULL,
                    timestamp TEXT
                );
                CREATE TABLE IF NOT EXISTS stripe_events (
                    event_id TEXT PRIMARY KEY
                );
                CREATE TABLE IF NOT EXISTS paypal_events (
                    event_id TEXT PRIMARY KEY
                );
                """
            )

    def save_account(self, account: Account) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO accounts(account_id, payload) VALUES (?, ?)",
                (account.account_id, account.model_dump_json()),
            )

    def save_contact(self, contact: Contact) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO contacts(contact_id, account_id, payload) VALUES (?, ?, ?)",
                (contact.contact_id, contact.account_id, contact.model_dump_json()),
            )

    def save_lead(self, lead: Lead) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO leads(lead_id, account_id, payload) VALUES (?, ?, ?)",
                (lead.lead_id, lead.account_id, lead.model_dump_json()),
            )

    def save_opportunity(self, opp: Opportunity) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO opportunities(opportunity_id, account_id, lead_id, payload) VALUES (?, ?, ?, ?)",
                (opp.opportunity_id, opp.account_id, opp.lead_id, opp.model_dump_json()),
            )

    def save_event(self, event: RevenueEvent) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO events(event_id, topic, payload, timestamp) VALUES (?, ?, ?, ?)",
                (
                    event.event_id,
                    event.topic,
                    event.model_dump_json(),
                    event.timestamp.isoformat(),
                ),
            )

    def load_all(self) -> Dict[str, dict]:
        with self._connect() as conn:
            accounts = {
                r["account_id"]: Account.model_validate_json(r["payload"])
                for r in conn.execute("SELECT * FROM accounts")
            }
            contacts = {
                r["contact_id"]: Contact.model_validate_json(r["payload"])
                for r in conn.execute("SELECT * FROM contacts")
            }
            leads = {
                r["lead_id"]: Lead.model_validate_json(r["payload"])
                for r in conn.execute("SELECT * FROM leads")
            }
            opps = {
                r["opportunity_id"]: Opportunity.model_validate_json(r["payload"])
                for r in conn.execute("SELECT * FROM opportunities")
            }
            events = [
                RevenueEvent.model_validate_json(r["payload"])
                for r in conn.execute("SELECT * FROM events ORDER BY timestamp")
            ]
            stripe_events = [r["event_id"] for r in conn.execute("SELECT event_id FROM stripe_events")]
            paypal_events = [r["event_id"] for r in conn.execute("SELECT event_id FROM paypal_events")]
        return {
            "accounts": accounts,
            "contacts": contacts,
            "leads": leads,
            "opportunities": opps,
            "events": events,
            "stripe_events": stripe_events,
            "paypal_events": paypal_events,
        }

    def save_stripe_event(self, event_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO stripe_events(event_id) VALUES (?)",
                (event_id,),
            )

    def save_paypal_event(self, event_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO paypal_events(event_id) VALUES (?)",
                (event_id,),
            )
