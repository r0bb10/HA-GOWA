"""Discover independent alert destinations and deliver without retries."""

import logging
import re
from asyncio import timeout
from typing import Any

from homeassistant.components.notify import NotifyEntityFeature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


@callback
def is_alert_destination(hass: HomeAssistant, destination: str) -> bool:
    """Allow Companion App actions and direct external notify entities only."""
    if re.fullmatch(r"action:notify\.mobile_app_[a-z0-9_]+", destination):
        return True
    if not re.fullmatch(r"entity:notify\.[a-z0-9_]+", destination):
        return False
    entity = er.async_get(hass).async_get(destination.removeprefix("entity:"))
    # Groups could route back through GOWA, so only direct destinations are safe.
    return entity is None or entity.platform not in {DOMAIN, "group"}


@callback
def alert_destinations(hass: HomeAssistant) -> dict[str, str]:
    """Map available destination IDs to readable selector labels."""
    destinations = {
        f"action:notify.{service}": (
            f"Companion App — {service.removeprefix('mobile_app_')}"
        )
        for service in hass.services.async_services_for_domain("notify")
        if service.startswith("mobile_app_")
    }
    registry = er.async_get(hass)
    for state in hass.states.async_all("notify"):
        destination = f"entity:{state.entity_id}"
        entity = registry.async_get(state.entity_id)
        if (
            entity
            and not entity.disabled
            and state.state != "unavailable"
            and is_alert_destination(hass, destination)
        ):
            destinations[destination] = f"{state.name} — {state.entity_id}"
    return destinations


async def async_send_alert(
    hass: HomeAssistant,
    destination: str,
    title: str,
    message: str,
    *,
    tag: str | None = None,
) -> None:
    """A failed alert must never break polling or trigger an automatic resend."""
    if not is_alert_destination(hass, destination):
        return
    data: dict[str, Any] = {"title": title, "message": message}
    if destination.startswith("action:"):
        service = destination.removeprefix("action:notify.")
        if tag:
            data["data"] = {"tag": tag}
    else:
        service = "send_message"
        entity_id = destination.removeprefix("entity:")
        data["entity_id"] = entity_id
        state = hass.states.get(entity_id)
        if state and not (
            state.attributes.get("supported_features", 0) & NotifyEntityFeature.TITLE
        ):
            data["message"] = f"{title}\n\n{message}"
            del data["title"]
    try:
        async with timeout(15):
            await hass.services.async_call("notify", service, data, blocking=True)
    except Exception:
        # Isolate third-party providers; their errors can contain private data.
        _LOGGER.warning("Could not deliver a GOWA health alert; no retry attempted")


async def async_clear_alert(hass: HomeAssistant, destination: str, tag: str) -> None:
    """Best-effort removal on Companion App destinations, never a recovery push."""
    if not destination.startswith("action:") or not is_alert_destination(
        hass, destination
    ):
        return
    try:
        async with timeout(15):
            await hass.services.async_call(
                "notify",
                destination.removeprefix("action:notify."),
                {"message": "clear_notification", "data": {"tag": tag}},
                blocking=True,
            )
    except Exception:
        _LOGGER.warning("Could not clear a GOWA health alert; no retry attempted")
