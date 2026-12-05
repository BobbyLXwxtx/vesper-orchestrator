"""External CRM and SaaS integrations."""

from .hubspot import HubSpotClient, HubSpotError, HubSpotConfig

__all__ = ["HubSpotClient", "HubSpotError", "HubSpotConfig"]
