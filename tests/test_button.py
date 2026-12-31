"""Tests for the IntesisHome button platform."""

from unittest.mock import MagicMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.components.button import DOMAIN as BUTTON_DOMAIN, SERVICE_PRESS
from homeassistant.const import ATTR_ENTITY_ID, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from . import setup_integration
from .conftest import MOCK_DEVICE, MOCK_DEVICE_ID

RESET_ERROR_ENTITY_ID = "button.mock_device_reset_error"
RESET_FILTER_ENTITY_ID = "button.mock_device_reset_filter"


async def _setup_buttons(
    hass: HomeAssistant,
    mock_controller: MagicMock,
    mock_config_entry: MockConfigEntry,
    **properties: int | None,
) -> None:
    """Set up the button platform for a device with extra datapoints."""
    # A copy, so the shared MOCK_DEVICE (and its snapshots) stays untouched.
    device = {**MOCK_DEVICE, **properties}
    mock_controller.get_devices.return_value = {MOCK_DEVICE_ID: device}
    mock_controller.get_device.return_value = device
    mock_controller._set_value.return_value = True
    with patch("custom_components.intesishome.PLATFORMS", [Platform.BUTTON]):
        await setup_integration(hass, mock_config_entry)


async def _press(hass: HomeAssistant, entity_id: str) -> None:
    """Press a button."""
    await hass.services.async_call(
        BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: entity_id}, blocking=True
    )


@pytest.mark.parametrize("error_code", [0, 36])
async def test_reset_error_created(
    hass: HomeAssistant,
    mock_controller: MagicMock,
    mock_config_entry: MockConfigEntry,
    error_code: int,
) -> None:
    """The button exists when error_code is advertised, whatever its value."""
    await _setup_buttons(
        hass, mock_controller, mock_config_entry, error_code=error_code
    )

    assert hass.states.get(RESET_ERROR_ENTITY_ID) is not None


async def test_reset_error_not_created_without_error_code(
    hass: HomeAssistant, mock_controller: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    """The button is not created when error_code is not advertised."""
    # filter_clean proves the platform loaded, so absence is due to gating.
    await _setup_buttons(hass, mock_controller, mock_config_entry, filter_clean=0)

    assert hass.states.get(RESET_FILTER_ENTITY_ID) is not None
    assert hass.states.get(RESET_ERROR_ENTITY_ID) is None


@pytest.mark.parametrize(
    ("entity_id", "uid", "value"),
    [(RESET_ERROR_ENTITY_ID, 54, 1), (RESET_FILTER_ENTITY_ID, 184, 0)],
)
async def test_press_sends_command(
    hass: HomeAssistant,
    mock_controller: MagicMock,
    mock_config_entry: MockConfigEntry,
    entity_id: str,
    uid: int,
    value: int,
) -> None:
    """A press sends exactly one command with the right uid and value."""
    await _setup_buttons(
        hass, mock_controller, mock_config_entry, error_code=36, filter_clean=1
    )

    await _press(hass, entity_id)

    mock_controller._set_value.assert_awaited_once_with(MOCK_DEVICE_ID, uid, value)


@pytest.mark.parametrize("entity_id", [RESET_ERROR_ENTITY_ID, RESET_FILTER_ENTITY_ID])
async def test_press_raises_when_not_acknowledged(
    hass: HomeAssistant,
    mock_controller: MagicMock,
    mock_config_entry: MockConfigEntry,
    entity_id: str,
) -> None:
    """An unacknowledged command raises and is not retried."""
    await _setup_buttons(
        hass, mock_controller, mock_config_entry, error_code=36, filter_clean=1
    )
    mock_controller._set_value.return_value = False

    with pytest.raises(HomeAssistantError, match="did not acknowledge"):
        await _press(hass, entity_id)

    mock_controller._set_value.assert_awaited_once()
