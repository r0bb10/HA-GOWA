"""Constants for the GOWA API integration."""

from datetime import timedelta

from homeassistant.const import Platform

DOMAIN = "gowa"
PLATFORMS = [Platform.BINARY_SENSOR, Platform.NOTIFY, Platform.SENSOR]
UPDATE_INTERVAL = timedelta(seconds=60)
# Three failed polls confirm the outage; the next failure raises alerts.
ALERT_FAILED_POLLS = 4
CONF_DEVICE_ID = "device_id"
CONF_RECIPIENTS = "recipients"
CONF_DEFAULT_COUNTRY = "default_country"
CONF_PHONE = "phone"
CONF_PERSON = "person"
CONF_ALERT_DESTINATIONS = "alert_destinations"
SERVICE_SEND_MESSAGE = "send_message"
SERVICE_SEND_IMAGE = "send_image"
ISSUE_CONNECTION = "connection_problem"
