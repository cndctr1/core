"""Tests for the Thermostat Control API component."""

from __future__ import annotations

from http import HTTPStatus
from typing import Any
from unittest.mock import patch

import pytest
from aiohttp.test_utils import TestClient

from homeassistant.components.climate import HVACMode
from homeassistant.components.climate.const import (
    ATTR_CURRENT_HUMIDITY,
    ATTR_CURRENT_TEMPERATURE,
    ATTR_FAN_MODE,
    ATTR_FAN_MODES,
    ATTR_HVAC_ACTION,
    ATTR_HVAC_MODES,
    ATTR_MAX_TEMP,
    ATTR_MIN_TEMP,
    ATTR_PRESET_MODE,
    ATTR_PRESET_MODES,
    ATTR_TARGET_TEMP_HIGH,
    ATTR_TARGET_TEMP_LOW,
    DOMAIN as CLIMATE_DOMAIN,
    HVACAction,
)
from homeassistant.components.frontend import DATA_PANELS
from homeassistant.const import ATTR_FRIENDLY_NAME, ATTR_TEMPERATURE
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from tests.typing import ClientSessionGenerator

CLIMATE_ENTITY_ID = "climate.living_room"

CLIMATE_ATTRIBUTES = {
    ATTR_FRIENDLY_NAME: "Living Room Thermostat",
    ATTR_CURRENT_TEMPERATURE: 21.5,
    ATTR_TEMPERATURE: 22.0,
    ATTR_TARGET_TEMP_HIGH: 25.0,
    ATTR_TARGET_TEMP_LOW: 18.0,
    ATTR_CURRENT_HUMIDITY: 45,
    ATTR_HVAC_MODES: [
        HVACMode.OFF,
        HVACMode.HEAT,
        HVACMode.COOL,
        HVACMode.HEAT_COOL,
        HVACMode.AUTO,
    ],
    ATTR_HVAC_ACTION: HVACAction.HEATING,
    ATTR_FAN_MODE: "auto",
    ATTR_FAN_MODES: ["auto", "low", "medium", "high"],
    ATTR_PRESET_MODE: "home",
    ATTR_PRESET_MODES: ["home", "away", "eco", "boost"],
    ATTR_MIN_TEMP: 7,
    ATTR_MAX_TEMP: 35,
}


@pytest.fixture
async def api_client(
    hass: HomeAssistant, hass_client: ClientSessionGenerator
) -> TestClient:
    """Set up thermostat_control component and return authenticated client."""
    await async_setup_component(hass, "thermostat_control", {})
    return await hass_client()


@pytest.fixture
def climate_entity(hass: HomeAssistant) -> None:
    """Create a mock climate entity in the state machine."""
    hass.states.async_set(
        CLIMATE_ENTITY_ID,
        HVACMode.HEAT,
        CLIMATE_ATTRIBUTES,
    )


class TestThermostatListView:
    """Tests for GET /api/thermostat."""

    async def test_list_empty(
        self, hass: HomeAssistant, api_client: TestClient
    ) -> None:
        """Test listing thermostats when none exist."""
        resp = await api_client.get("/api/thermostat")
        assert resp.status == HTTPStatus.OK
        json = await resp.json()
        assert json == []

    async def test_list_thermostats(
        self, hass: HomeAssistant, api_client: TestClient, climate_entity: None
    ) -> None:
        """Test listing all climate entities."""
        resp = await api_client.get("/api/thermostat")
        assert resp.status == HTTPStatus.OK
        json = await resp.json()
        assert len(json) == 1
        thermostat = json[0]
        assert thermostat["entity_id"] == CLIMATE_ENTITY_ID
        assert thermostat["name"] == "Living Room Thermostat"
        assert thermostat["state"] == "heat"
        assert thermostat["current_temperature"] == 21.5
        assert thermostat["target_temperature"] == 22.0
        assert thermostat["hvac_mode"] == "heat"
        assert thermostat["fan_mode"] == "auto"
        assert thermostat["preset_mode"] == "home"
        assert thermostat["min_temp"] == 7
        assert thermostat["max_temp"] == 35

    async def test_list_multiple_thermostats(
        self, hass: HomeAssistant, api_client: TestClient, climate_entity: None
    ) -> None:
        """Test listing multiple climate entities."""
        hass.states.async_set(
            "climate.bedroom",
            HVACMode.COOL,
            {
                ATTR_FRIENDLY_NAME: "Bedroom Thermostat",
                ATTR_CURRENT_TEMPERATURE: 24.0,
                ATTR_TEMPERATURE: 22.0,
                ATTR_HVAC_MODES: [HVACMode.OFF, HVACMode.COOL],
            },
        )
        resp = await api_client.get("/api/thermostat")
        assert resp.status == HTTPStatus.OK
        json = await resp.json()
        assert len(json) == 2


class TestThermostatStateView:
    """Tests for GET /api/thermostat/{entity_id}."""

    async def test_get_state(
        self, hass: HomeAssistant, api_client: TestClient, climate_entity: None
    ) -> None:
        """Test getting a specific thermostat state."""
        resp = await api_client.get(f"/api/thermostat/{CLIMATE_ENTITY_ID}")
        assert resp.status == HTTPStatus.OK
        json = await resp.json()
        assert json["entity_id"] == CLIMATE_ENTITY_ID
        assert json["current_temperature"] == 21.5
        assert json["target_temperature"] == 22.0
        assert json["hvac_action"] == "heating"
        assert json["current_humidity"] == 45

    async def test_get_state_without_domain_prefix(
        self, hass: HomeAssistant, api_client: TestClient, climate_entity: None
    ) -> None:
        """Test getting state using just the object_id (without climate. prefix)."""
        resp = await api_client.get("/api/thermostat/living_room")
        assert resp.status == HTTPStatus.OK
        json = await resp.json()
        assert json["entity_id"] == CLIMATE_ENTITY_ID

    async def test_get_state_not_found(
        self, hass: HomeAssistant, api_client: TestClient
    ) -> None:
        """Test getting state for a non-existent thermostat."""
        resp = await api_client.get("/api/thermostat/climate.nonexistent")
        assert resp.status == HTTPStatus.NOT_FOUND


class TestThermostatTemperatureView:
    """Tests for POST /api/thermostat/{entity_id}/temperature."""

    async def test_set_temperature(
        self, hass: HomeAssistant, api_client: TestClient, climate_entity: None
    ) -> None:
        """Test setting target temperature."""
        with patch.object(
            hass.services, "async_call", return_value=None
        ) as mock_call:
            resp = await api_client.post(
                f"/api/thermostat/{CLIMATE_ENTITY_ID}/temperature",
                json={"temperature": 24.0},
            )
            assert resp.status == HTTPStatus.OK
            mock_call.assert_called_once()
            call_args = mock_call.call_args
            assert call_args[0][0] == CLIMATE_DOMAIN
            assert call_args[0][1] == "set_temperature"
            assert call_args[0][2]["temperature"] == 24.0
            assert call_args[0][2]["entity_id"] == CLIMATE_ENTITY_ID

    async def test_set_temperature_range(
        self, hass: HomeAssistant, api_client: TestClient, climate_entity: None
    ) -> None:
        """Test setting temperature range (high/low)."""
        with patch.object(
            hass.services, "async_call", return_value=None
        ) as mock_call:
            resp = await api_client.post(
                f"/api/thermostat/{CLIMATE_ENTITY_ID}/temperature",
                json={"target_temp_high": 26.0, "target_temp_low": 19.0},
            )
            assert resp.status == HTTPStatus.OK
            call_args = mock_call.call_args
            assert call_args[0][2]["target_temp_high"] == 26.0
            assert call_args[0][2]["target_temp_low"] == 19.0

    async def test_set_temperature_with_hvac_mode(
        self, hass: HomeAssistant, api_client: TestClient, climate_entity: None
    ) -> None:
        """Test setting temperature with simultaneous HVAC mode change."""
        with patch.object(
            hass.services, "async_call", return_value=None
        ) as mock_call:
            resp = await api_client.post(
                f"/api/thermostat/{CLIMATE_ENTITY_ID}/temperature",
                json={"temperature": 20.0, "hvac_mode": "cool"},
            )
            assert resp.status == HTTPStatus.OK
            call_args = mock_call.call_args
            assert call_args[0][2]["temperature"] == 20.0
            assert call_args[0][2]["hvac_mode"] == "cool"

    async def test_set_temperature_missing_value(
        self, hass: HomeAssistant, api_client: TestClient, climate_entity: None
    ) -> None:
        """Test setting temperature without any temperature value."""
        resp = await api_client.post(
            f"/api/thermostat/{CLIMATE_ENTITY_ID}/temperature",
            json={"hvac_mode": "heat"},
        )
        assert resp.status == HTTPStatus.BAD_REQUEST

    async def test_set_temperature_invalid_json(
        self, hass: HomeAssistant, api_client: TestClient, climate_entity: None
    ) -> None:
        """Test setting temperature with invalid JSON body."""
        resp = await api_client.post(
            f"/api/thermostat/{CLIMATE_ENTITY_ID}/temperature",
            data="not json",
            headers={"Content-Type": "application/json"},
        )
        assert resp.status == HTTPStatus.BAD_REQUEST

    async def test_set_temperature_not_found(
        self, hass: HomeAssistant, api_client: TestClient
    ) -> None:
        """Test setting temperature for non-existent thermostat."""
        resp = await api_client.post(
            "/api/thermostat/climate.nonexistent/temperature",
            json={"temperature": 22.0},
        )
        assert resp.status == HTTPStatus.NOT_FOUND

    async def test_set_temperature_invalid_value(
        self, hass: HomeAssistant, api_client: TestClient, climate_entity: None
    ) -> None:
        """Test setting temperature with non-numeric value."""
        resp = await api_client.post(
            f"/api/thermostat/{CLIMATE_ENTITY_ID}/temperature",
            json={"temperature": "not_a_number"},
        )
        assert resp.status == HTTPStatus.BAD_REQUEST


class TestThermostatModeView:
    """Tests for POST /api/thermostat/{entity_id}/mode."""

    async def test_set_mode(
        self, hass: HomeAssistant, api_client: TestClient, climate_entity: None
    ) -> None:
        """Test setting HVAC mode."""
        with patch.object(
            hass.services, "async_call", return_value=None
        ) as mock_call:
            resp = await api_client.post(
                f"/api/thermostat/{CLIMATE_ENTITY_ID}/mode",
                json={"hvac_mode": "cool"},
            )
            assert resp.status == HTTPStatus.OK
            mock_call.assert_called_once()
            call_args = mock_call.call_args
            assert call_args[0][0] == CLIMATE_DOMAIN
            assert call_args[0][1] == "set_hvac_mode"
            assert call_args[0][2]["hvac_mode"] == "cool"

    async def test_set_mode_off(
        self, hass: HomeAssistant, api_client: TestClient, climate_entity: None
    ) -> None:
        """Test setting HVAC mode to off."""
        with patch.object(
            hass.services, "async_call", return_value=None
        ) as mock_call:
            resp = await api_client.post(
                f"/api/thermostat/{CLIMATE_ENTITY_ID}/mode",
                json={"hvac_mode": "off"},
            )
            assert resp.status == HTTPStatus.OK

    async def test_set_mode_missing(
        self, hass: HomeAssistant, api_client: TestClient, climate_entity: None
    ) -> None:
        """Test setting mode without providing hvac_mode."""
        resp = await api_client.post(
            f"/api/thermostat/{CLIMATE_ENTITY_ID}/mode",
            json={},
        )
        assert resp.status == HTTPStatus.BAD_REQUEST

    async def test_set_mode_invalid(
        self, hass: HomeAssistant, api_client: TestClient, climate_entity: None
    ) -> None:
        """Test setting an invalid HVAC mode."""
        resp = await api_client.post(
            f"/api/thermostat/{CLIMATE_ENTITY_ID}/mode",
            json={"hvac_mode": "turbo"},
        )
        assert resp.status == HTTPStatus.BAD_REQUEST

    async def test_set_mode_not_found(
        self, hass: HomeAssistant, api_client: TestClient
    ) -> None:
        """Test setting mode for non-existent thermostat."""
        resp = await api_client.post(
            "/api/thermostat/climate.nonexistent/mode",
            json={"hvac_mode": "heat"},
        )
        assert resp.status == HTTPStatus.NOT_FOUND


class TestThermostatFanModeView:
    """Tests for POST /api/thermostat/{entity_id}/fan_mode."""

    async def test_set_fan_mode(
        self, hass: HomeAssistant, api_client: TestClient, climate_entity: None
    ) -> None:
        """Test setting fan mode."""
        with patch.object(
            hass.services, "async_call", return_value=None
        ) as mock_call:
            resp = await api_client.post(
                f"/api/thermostat/{CLIMATE_ENTITY_ID}/fan_mode",
                json={"fan_mode": "high"},
            )
            assert resp.status == HTTPStatus.OK
            mock_call.assert_called_once()
            call_args = mock_call.call_args
            assert call_args[0][0] == CLIMATE_DOMAIN
            assert call_args[0][1] == "set_fan_mode"
            assert call_args[0][2]["fan_mode"] == "high"

    async def test_set_fan_mode_missing(
        self, hass: HomeAssistant, api_client: TestClient, climate_entity: None
    ) -> None:
        """Test setting fan mode without value."""
        resp = await api_client.post(
            f"/api/thermostat/{CLIMATE_ENTITY_ID}/fan_mode",
            json={},
        )
        assert resp.status == HTTPStatus.BAD_REQUEST

    async def test_set_fan_mode_not_found(
        self, hass: HomeAssistant, api_client: TestClient
    ) -> None:
        """Test setting fan mode for non-existent thermostat."""
        resp = await api_client.post(
            "/api/thermostat/climate.nonexistent/fan_mode",
            json={"fan_mode": "low"},
        )
        assert resp.status == HTTPStatus.NOT_FOUND


class TestThermostatPresetView:
    """Tests for POST /api/thermostat/{entity_id}/preset."""

    async def test_set_preset(
        self, hass: HomeAssistant, api_client: TestClient, climate_entity: None
    ) -> None:
        """Test setting preset mode."""
        with patch.object(
            hass.services, "async_call", return_value=None
        ) as mock_call:
            resp = await api_client.post(
                f"/api/thermostat/{CLIMATE_ENTITY_ID}/preset",
                json={"preset_mode": "eco"},
            )
            assert resp.status == HTTPStatus.OK
            mock_call.assert_called_once()
            call_args = mock_call.call_args
            assert call_args[0][0] == CLIMATE_DOMAIN
            assert call_args[0][1] == "set_preset_mode"
            assert call_args[0][2]["preset_mode"] == "eco"

    async def test_set_preset_missing(
        self, hass: HomeAssistant, api_client: TestClient, climate_entity: None
    ) -> None:
        """Test setting preset without value."""
        resp = await api_client.post(
            f"/api/thermostat/{CLIMATE_ENTITY_ID}/preset",
            json={},
        )
        assert resp.status == HTTPStatus.BAD_REQUEST

    async def test_set_preset_not_found(
        self, hass: HomeAssistant, api_client: TestClient
    ) -> None:
        """Test setting preset for non-existent thermostat."""
        resp = await api_client.post(
            "/api/thermostat/climate.nonexistent/preset",
            json={"preset_mode": "away"},
        )
        assert resp.status == HTTPStatus.NOT_FOUND


class TestThermostatTurnOnView:
    """Tests for POST /api/thermostat/{entity_id}/turn_on."""

    async def test_turn_on(
        self, hass: HomeAssistant, api_client: TestClient, climate_entity: None
    ) -> None:
        """Test turning on a thermostat."""
        with patch.object(
            hass.services, "async_call", return_value=None
        ) as mock_call:
            resp = await api_client.post(
                f"/api/thermostat/{CLIMATE_ENTITY_ID}/turn_on",
            )
            assert resp.status == HTTPStatus.OK
            mock_call.assert_called_once()
            call_args = mock_call.call_args
            assert call_args[0][0] == CLIMATE_DOMAIN
            assert call_args[0][1] == "turn_on"
            assert call_args[0][2]["entity_id"] == CLIMATE_ENTITY_ID

    async def test_turn_on_not_found(
        self, hass: HomeAssistant, api_client: TestClient
    ) -> None:
        """Test turning on a non-existent thermostat."""
        resp = await api_client.post(
            "/api/thermostat/climate.nonexistent/turn_on",
        )
        assert resp.status == HTTPStatus.NOT_FOUND


class TestThermostatTurnOffView:
    """Tests for POST /api/thermostat/{entity_id}/turn_off."""

    async def test_turn_off(
        self, hass: HomeAssistant, api_client: TestClient, climate_entity: None
    ) -> None:
        """Test turning off a thermostat."""
        with patch.object(
            hass.services, "async_call", return_value=None
        ) as mock_call:
            resp = await api_client.post(
                f"/api/thermostat/{CLIMATE_ENTITY_ID}/turn_off",
            )
            assert resp.status == HTTPStatus.OK
            mock_call.assert_called_once()
            call_args = mock_call.call_args
            assert call_args[0][0] == CLIMATE_DOMAIN
            assert call_args[0][1] == "turn_off"
            assert call_args[0][2]["entity_id"] == CLIMATE_ENTITY_ID

    async def test_turn_off_not_found(
        self, hass: HomeAssistant, api_client: TestClient
    ) -> None:
        """Test turning off a non-existent thermostat."""
        resp = await api_client.post(
            "/api/thermostat/climate.nonexistent/turn_off",
        )
        assert resp.status == HTTPStatus.NOT_FOUND


class TestFrontendPanel:
    """Tests for the thermostat frontend panel registration."""

    async def test_panel_registered(
        self, hass: HomeAssistant, api_client: TestClient
    ) -> None:
        """Test that the thermostat panel is registered in the frontend."""
        panels = hass.data[DATA_PANELS]
        assert "thermostat" in panels
        panel = panels["thermostat"]
        assert panel.component_name == "custom"
        assert panel.sidebar_title == "Thermostats"
        assert panel.sidebar_icon == "mdi:thermostat"
        assert panel.require_admin is False

    async def test_panel_static_js_served(
        self, hass: HomeAssistant, api_client: TestClient
    ) -> None:
        """Test that the panel JS file is accessible via HTTP."""
        resp = await api_client.get(
            "/thermostat_control_static/thermostat-panel.js"
        )
        assert resp.status == HTTPStatus.OK
        body = await resp.text()
        assert "thermostat-panel" in body
        assert "customElements.define" in body
