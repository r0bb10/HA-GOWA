"""Poll GOWA and expose actionable health without managing the server."""

import logging
from asyncio import Lock
from dataclasses import dataclass

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .alerts import alert_destinations, async_clear_alert, async_send_alert
from .api import (
    API_ERROR_MESSAGES,
    GowaApiError,
    GowaAuthError,
    GowaClient,
    GowaConnectionError,
    GowaStatus,
)
from .const import (
    ALERT_FAILED_POLLS,
    CONF_ALERT_DESTINATIONS,
    DOMAIN,
    ISSUE_CONNECTION,
    UPDATE_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)

_HEALTH_ERROR_MESSAGES = {
    **API_ERROR_MESSAGES,
    "not_logged_in": "The WhatsApp account is not logged in.",
    "disconnected": "The WhatsApp account is disconnected.",
    "authentication_failed": "GOWA rejected the username or password.",
    "unreachable": "GOWA could not be reached.",
    "api_error": "GOWA returned an unexpected response.",
}

_HEALTH_GUIDANCE = {
    "authentication_failed": "Update the integration credentials.",
    "not_logged_in": "Pair the WhatsApp account again in GOWA.",
}


@dataclass(frozen=True)
class GowaHealth:
    """Unknown session state is distinct from a confirmed disconnected session."""

    reachable: bool
    authenticated: bool | None
    status: str
    session: GowaStatus | None = None
    account_error: str | None = None

    @property
    def healthy(self) -> bool:
        return self.status == "healthy"

    @property
    def problem(self) -> str | None:
        """Return the reason for the connection repair, or None after recovery."""
        if not self.healthy:
            return self.status
        if self.account_error:
            return self.account_error
        if self.session is None:
            return "api_error"
        if not self.session.logged_in:
            return "not_logged_in"
        if not self.session.connected:
            return "disconnected"
        return None


class GowaCoordinator(DataUpdateCoordinator[GowaHealth]):
    """Keep diagnostic entities alive even when the API is unavailable."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, client: GowaClient
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=UPDATE_INTERVAL,
            always_update=False,
        )
        self.client = client
        self.entry = entry
        # Options/reconfigure reloads must not bypass an in-flight send's lock.
        locks = hass.data.setdefault(DOMAIN, {}).setdefault("send_locks", {})
        self.send_lock = locks.setdefault(entry.entry_id, Lock())
        self.server_version: str | None = None
        self._notification_status: str | None = None
        alerted = hass.data[DOMAIN].setdefault("alerted_destinations", {})
        self._alerted_destinations: set[str] = alerted.setdefault(entry.entry_id, set())
        self._failed_polls = 0
        self._outage = object()
        alert_locks = hass.data[DOMAIN].setdefault("alert_locks", {})
        self._alert_locks: dict[str, Lock] = alert_locks.setdefault(entry.entry_id, {})
        devices = dr.async_get(hass)
        if (
            device := devices.async_get_device_by_identifier(
                (DOMAIN, entry.entry_id), entry.entry_id
            )
        ) and device.configuration_url == client.base_url:
            self.server_version = device.sw_version

    async def _async_update_data(self) -> GowaHealth:
        try:
            version = await self.client.async_server_info()
        except GowaAuthError:
            health = GowaHealth(True, False, "authentication_failed")
        except GowaConnectionError:
            health = GowaHealth(False, None, "unreachable")
        except GowaApiError as err:
            health = GowaHealth(True, None, err.code or "api_error")
        else:
            if version:
                self._update_version(version)
            try:
                session = await self.client.async_status()
            except GowaAuthError:
                health = GowaHealth(True, False, "authentication_failed")
            except GowaConnectionError:
                health = GowaHealth(True, True, "healthy", account_error="unreachable")
            except GowaApiError as err:
                health = GowaHealth(
                    True, True, "healthy", account_error=err.code or "api_error"
                )
            else:
                health = GowaHealth(True, True, "healthy", session)

        issue_id = f"{ISSUE_CONNECTION}_{self.entry.entry_id}"
        status = health.problem
        if status is None:
            self._failed_polls = 0
            self._outage = object()
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            persistent_notification.async_dismiss(self.hass, f"{DOMAIN}_{issue_id}")
            self._notification_status = None
            for destination in self._alerted_destinations:
                self.entry.async_create_background_task(
                    self.hass,
                    self._async_clear_alert(destination),
                    "GOWA health alert cleanup",
                )
            self._alerted_destinations.clear()
        else:
            self._failed_polls = min(self._failed_polls + 1, ALERT_FAILED_POLLS)
            if self._failed_polls < ALERT_FAILED_POLLS:
                return health
            if status == "authentication_failed":
                self.entry.async_start_reauth(self.hass)
            reason = _HEALTH_ERROR_MESSAGES.get(status, "GOWA needs attention.")
            guidance = _HEALTH_GUIDANCE.get(status, "Check your GOWA server.")
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=ISSUE_CONNECTION,
                translation_placeholders={"status": reason, "guidance": guidance},
            )
            if status != self._notification_status:
                persistent_notification.async_create(
                    self.hass,
                    f"{reason} WhatsApp notifications may be unavailable.\n\n"
                    f"{guidance} This alert clears automatically on recovery.",
                    title=f"GOWA needs attention — {self.entry.title}",
                    notification_id=f"{DOMAIN}_{issue_id}",
                )
                self._notification_status = status
            configured = self.entry.options.get(CONF_ALERT_DESTINATIONS, [])
            if configured:
                available = alert_destinations(self.hass)
                for destination in configured:
                    if (
                        destination in self._alerted_destinations
                        or destination not in available
                    ):
                        continue
                    self._alerted_destinations.add(destination)
                    self.entry.async_create_background_task(
                        self.hass,
                        self._async_send_alert(
                            destination,
                            f"{reason} WhatsApp notifications may be unavailable. "
                            f"{guidance}",
                            self._outage,
                        ),
                        "GOWA health alert",
                    )
        return health

    async def _async_send_alert(
        self, destination: str, message: str, outage: object
    ) -> None:
        """Skip stale queued alerts and order clearing after in-flight delivery."""
        async with self._alert_locks.setdefault(destination, Lock()):
            if outage is not self._outage:
                return
            await async_send_alert(
                self.hass,
                destination,
                f"GOWA needs attention — {self.entry.title}",
                message,
                tag=f"{DOMAIN}_{ISSUE_CONNECTION}_{self.entry.entry_id}",
            )

    async def _async_clear_alert(self, destination: str) -> None:
        """Do not let a slow delivery arrive after its recovery clear command."""
        async with self._alert_locks.setdefault(destination, Lock()):
            await async_clear_alert(
                self.hass,
                destination,
                f"{DOMAIN}_{ISSUE_CONNECTION}_{self.entry.entry_id}",
            )

    def _update_version(self, version: str) -> None:
        """Refresh device metadata from the health probe, without another request."""
        if version == self.server_version:
            return
        self.server_version = version
        devices = dr.async_get(self.hass)
        if device := devices.async_get_device_by_identifier(
            (DOMAIN, self.entry.entry_id), self.entry.entry_id
        ):
            devices.async_update_device(device.id, sw_version=version)
