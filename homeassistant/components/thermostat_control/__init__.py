"""REST API for thermostat control.

Provides dedicated endpoints for managing climate/thermostat entities
including temperature, HVAC mode, fan mode, and preset control.

Endpoints:
    GET  /api/thermostat                        - List all thermostats
    GET  /api/thermostat/{entity_id}            - Get thermostat state
    POST /api/thermostat/{entity_id}/temperature - Set target temperature
    POST /api/thermostat/{entity_id}/mode        - Set HVAC mode
    POST /api/thermostat/{entity_id}/fan_mode    - Set fan mode
    POST /api/thermostat/{entity_id}/preset      - Set preset mode
    POST /api/thermostat/{entity_id}/turn_on     - Turn thermostat on
    POST /api/thermostat/{entity_id}/turn_off    - Turn thermostat off
"""

from __future__ import annotations

from asyncio import shield
from http import HTTPStatus
import logging
from pathlib import Path
from typing import Any

from aiohttp import web
import voluptuous as vol

from homeassistant.components.climate.const import (
    ATTR_CURRENT_HUMIDITY,
    ATTR_CURRENT_TEMPERATURE,
    ATTR_FAN_MODE,
    ATTR_FAN_MODES,
    ATTR_HVAC_ACTION,
    ATTR_HVAC_MODE,
    ATTR_HVAC_MODES,
    ATTR_MAX_TEMP,
    ATTR_MIN_TEMP,
    ATTR_PRESET_MODE,
    ATTR_PRESET_MODES,
    ATTR_TARGET_TEMP_HIGH,
    ATTR_TARGET_TEMP_LOW,
    DOMAIN as CLIMATE_DOMAIN,
    HVACMode,
    SERVICE_SET_FAN_MODE,
    SERVICE_SET_HVAC_MODE,
    SERVICE_SET_PRESET_MODE,
    SERVICE_SET_TEMPERATURE,
)
from homeassistant.components.http import KEY_HASS, HomeAssistantView, StaticPathConfig
from homeassistant.components import panel_custom
from homeassistant.const import (
    ATTR_ENTITY_ID,
    ATTR_FRIENDLY_NAME,
    ATTR_TEMPERATURE,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import (
    DOMAIN,
    URL_API_THERMOSTAT,
    URL_API_THERMOSTAT_ENTITY,
    URL_API_THERMOSTAT_FAN_MODE,
    URL_API_THERMOSTAT_MODE,
    URL_API_THERMOSTAT_PRESET,
    URL_API_THERMOSTAT_TEMPERATURE,
    URL_API_THERMOSTAT_TURN_OFF,
    URL_API_THERMOSTAT_TURN_ON,
)

FRONTEND_DIR = Path(__file__).parent / "frontend"
URL_STATIC = "/thermostat_control_static"

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.empty_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the thermostat control API views and frontend panel."""
    # Register API views
    hass.http.register_view(ThermostatListView)
    hass.http.register_view(ThermostatStateView)
    hass.http.register_view(ThermostatTemperatureView)
    hass.http.register_view(ThermostatModeView)
    hass.http.register_view(ThermostatFanModeView)
    hass.http.register_view(ThermostatPresetView)
    hass.http.register_view(ThermostatTurnOnView)
    hass.http.register_view(ThermostatTurnOffView)

    # Register frontend panel
    await hass.http.async_register_static_paths(
        [StaticPathConfig(URL_STATIC, str(FRONTEND_DIR), cache_headers=False)]
    )

    await panel_custom.async_register_panel(
        hass,
        frontend_url_path="thermostat",
        webcomponent_name="thermostat-panel",
        sidebar_title="Thermostats",
        sidebar_icon="mdi:thermostat",
        module_url=f"{URL_STATIC}/thermostat-panel.js",
        embed_iframe=False,
        require_admin=False,
    )

    return True


def _format_thermostat_state(state: Any) -> dict[str, Any]:
    """Format a climate entity state into a thermostat response dict."""
    attrs = state.attributes
    return {
        "entity_id": state.entity_id,
        "name": attrs.get(ATTR_FRIENDLY_NAME, state.entity_id),
        "state": state.state,
        "current_temperature": attrs.get(ATTR_CURRENT_TEMPERATURE),
        "target_temperature": attrs.get(ATTR_TEMPERATURE),
        "target_temperature_high": attrs.get(ATTR_TARGET_TEMP_HIGH),
        "target_temperature_low": attrs.get(ATTR_TARGET_TEMP_LOW),
        "current_humidity": attrs.get(ATTR_CURRENT_HUMIDITY),
        "hvac_mode": state.state,
        "hvac_modes": attrs.get(ATTR_HVAC_MODES, []),
        "hvac_action": attrs.get(ATTR_HVAC_ACTION),
        "fan_mode": attrs.get(ATTR_FAN_MODE),
        "fan_modes": attrs.get(ATTR_FAN_MODES, []),
        "preset_mode": attrs.get(ATTR_PRESET_MODE),
        "preset_modes": attrs.get(ATTR_PRESET_MODES, []),
        "min_temp": attrs.get(ATTR_MIN_TEMP),
        "max_temp": attrs.get(ATTR_MAX_TEMP),
    }


def _get_climate_entity_id(entity_id: str) -> str:
    """Ensure entity_id has the climate domain prefix."""
    if entity_id.startswith(f"{CLIMATE_DOMAIN}."):
        return entity_id
    return f"{CLIMATE_DOMAIN}.{entity_id}"


class ThermostatListView(HomeAssistantView):
    """View to list all thermostat/climate entities."""

    url = URL_API_THERMOSTAT
    name = "api:thermostat:list"

    async def get(self, request: web.Request) -> web.Response:
        """Return a list of all climate entities and their states."""
        hass = request.app[KEY_HASS]
        climate_states = hass.states.async_all(CLIMATE_DOMAIN)
        result = [_format_thermostat_state(state) for state in climate_states]
        return self.json(result)


class ThermostatStateView(HomeAssistantView):
    """View to get a single thermostat's state."""

    url = URL_API_THERMOSTAT_ENTITY
    name = "api:thermostat:state"

    async def get(self, request: web.Request, entity_id: str) -> web.Response:
        """Return the state of a specific thermostat."""
        hass = request.app[KEY_HASS]
        entity_id = _get_climate_entity_id(entity_id)

        state = hass.states.get(entity_id)
        if state is None:
            return self.json_message(
                f"Thermostat '{entity_id}' not found.", HTTPStatus.NOT_FOUND
            )

        return self.json(_format_thermostat_state(state))


class ThermostatTemperatureView(HomeAssistantView):
    """View to set thermostat target temperature."""

    url = URL_API_THERMOSTAT_TEMPERATURE
    name = "api:thermostat:temperature"

    async def post(self, request: web.Request, entity_id: str) -> web.Response:
        """Set the target temperature for a thermostat.

        Request body (JSON):
            temperature: float         - Target temperature (single setpoint)
            target_temp_high: float    - Upper bound (range mode)
            target_temp_low: float     - Lower bound (range mode)
            hvac_mode: str             - Optional HVAC mode to set simultaneously
        """
        hass = request.app[KEY_HASS]
        entity_id = _get_climate_entity_id(entity_id)

        state = hass.states.get(entity_id)
        if state is None:
            return self.json_message(
                f"Thermostat '{entity_id}' not found.", HTTPStatus.NOT_FOUND
            )

        try:
            data = await request.json()
        except ValueError:
            return self.json_message(
                "Invalid JSON in request body.", HTTPStatus.BAD_REQUEST
            )

        service_data: dict[str, Any] = {ATTR_ENTITY_ID: entity_id}

        if ATTR_TEMPERATURE in data:
            try:
                service_data[ATTR_TEMPERATURE] = float(data[ATTR_TEMPERATURE])
            except (ValueError, TypeError):
                return self.json_message(
                    "Invalid temperature value.", HTTPStatus.BAD_REQUEST
                )

        if ATTR_TARGET_TEMP_HIGH in data:
            try:
                service_data[ATTR_TARGET_TEMP_HIGH] = float(
                    data[ATTR_TARGET_TEMP_HIGH]
                )
            except (ValueError, TypeError):
                return self.json_message(
                    "Invalid target_temp_high value.", HTTPStatus.BAD_REQUEST
                )

        if ATTR_TARGET_TEMP_LOW in data:
            try:
                service_data[ATTR_TARGET_TEMP_LOW] = float(
                    data[ATTR_TARGET_TEMP_LOW]
                )
            except (ValueError, TypeError):
                return self.json_message(
                    "Invalid target_temp_low value.", HTTPStatus.BAD_REQUEST
                )

        if ATTR_HVAC_MODE in data:
            service_data[ATTR_HVAC_MODE] = data[ATTR_HVAC_MODE]

        # Must have at least one temperature value
        has_temp = any(
            k in service_data
            for k in (ATTR_TEMPERATURE, ATTR_TARGET_TEMP_HIGH, ATTR_TARGET_TEMP_LOW)
        )
        if not has_temp:
            return self.json_message(
                "Must provide at least one of: temperature, "
                "target_temp_high, target_temp_low.",
                HTTPStatus.BAD_REQUEST,
            )

        await shield(
            hass.services.async_call(
                CLIMATE_DOMAIN,
                SERVICE_SET_TEMPERATURE,
                service_data,
                blocking=True,
                context=self.context(request),
            )
        )

        updated_state = hass.states.get(entity_id)
        return self.json(_format_thermostat_state(updated_state))


class ThermostatModeView(HomeAssistantView):
    """View to set thermostat HVAC mode."""

    url = URL_API_THERMOSTAT_MODE
    name = "api:thermostat:mode"

    async def post(self, request: web.Request, entity_id: str) -> web.Response:
        """Set the HVAC mode for a thermostat.

        Request body (JSON):
            hvac_mode: str - One of: off, heat, cool, heat_cool, auto, dry, fan_only
        """
        hass = request.app[KEY_HASS]
        entity_id = _get_climate_entity_id(entity_id)

        state = hass.states.get(entity_id)
        if state is None:
            return self.json_message(
                f"Thermostat '{entity_id}' not found.", HTTPStatus.NOT_FOUND
            )

        try:
            data = await request.json()
        except ValueError:
            return self.json_message(
                "Invalid JSON in request body.", HTTPStatus.BAD_REQUEST
            )

        hvac_mode = data.get(ATTR_HVAC_MODE)
        if hvac_mode is None:
            return self.json_message(
                "Must provide 'hvac_mode'.", HTTPStatus.BAD_REQUEST
            )

        valid_modes = [m.value for m in HVACMode]
        if hvac_mode not in valid_modes:
            return self.json_message(
                f"Invalid hvac_mode '{hvac_mode}'. "
                f"Must be one of: {', '.join(valid_modes)}.",
                HTTPStatus.BAD_REQUEST,
            )

        await shield(
            hass.services.async_call(
                CLIMATE_DOMAIN,
                SERVICE_SET_HVAC_MODE,
                {ATTR_ENTITY_ID: entity_id, ATTR_HVAC_MODE: hvac_mode},
                blocking=True,
                context=self.context(request),
            )
        )

        updated_state = hass.states.get(entity_id)
        return self.json(_format_thermostat_state(updated_state))


class ThermostatFanModeView(HomeAssistantView):
    """View to set thermostat fan mode."""

    url = URL_API_THERMOSTAT_FAN_MODE
    name = "api:thermostat:fan_mode"

    async def post(self, request: web.Request, entity_id: str) -> web.Response:
        """Set the fan mode for a thermostat.

        Request body (JSON):
            fan_mode: str - e.g. "auto", "low", "medium", "high", "on", "off"
        """
        hass = request.app[KEY_HASS]
        entity_id = _get_climate_entity_id(entity_id)

        state = hass.states.get(entity_id)
        if state is None:
            return self.json_message(
                f"Thermostat '{entity_id}' not found.", HTTPStatus.NOT_FOUND
            )

        try:
            data = await request.json()
        except ValueError:
            return self.json_message(
                "Invalid JSON in request body.", HTTPStatus.BAD_REQUEST
            )

        fan_mode = data.get(ATTR_FAN_MODE)
        if fan_mode is None:
            return self.json_message(
                "Must provide 'fan_mode'.", HTTPStatus.BAD_REQUEST
            )

        await shield(
            hass.services.async_call(
                CLIMATE_DOMAIN,
                SERVICE_SET_FAN_MODE,
                {ATTR_ENTITY_ID: entity_id, ATTR_FAN_MODE: fan_mode},
                blocking=True,
                context=self.context(request),
            )
        )

        updated_state = hass.states.get(entity_id)
        return self.json(_format_thermostat_state(updated_state))


class ThermostatPresetView(HomeAssistantView):
    """View to set thermostat preset mode."""

    url = URL_API_THERMOSTAT_PRESET
    name = "api:thermostat:preset"

    async def post(self, request: web.Request, entity_id: str) -> web.Response:
        """Set the preset mode for a thermostat.

        Request body (JSON):
            preset_mode: str - e.g. "none", "eco", "away", "boost",
                               "comfort", "home", "sleep", "activity"
        """
        hass = request.app[KEY_HASS]
        entity_id = _get_climate_entity_id(entity_id)

        state = hass.states.get(entity_id)
        if state is None:
            return self.json_message(
                f"Thermostat '{entity_id}' not found.", HTTPStatus.NOT_FOUND
            )

        try:
            data = await request.json()
        except ValueError:
            return self.json_message(
                "Invalid JSON in request body.", HTTPStatus.BAD_REQUEST
            )

        preset_mode = data.get(ATTR_PRESET_MODE)
        if preset_mode is None:
            return self.json_message(
                "Must provide 'preset_mode'.", HTTPStatus.BAD_REQUEST
            )

        await shield(
            hass.services.async_call(
                CLIMATE_DOMAIN,
                SERVICE_SET_PRESET_MODE,
                {ATTR_ENTITY_ID: entity_id, ATTR_PRESET_MODE: preset_mode},
                blocking=True,
                context=self.context(request),
            )
        )

        updated_state = hass.states.get(entity_id)
        return self.json(_format_thermostat_state(updated_state))


class ThermostatTurnOnView(HomeAssistantView):
    """View to turn on a thermostat."""

    url = URL_API_THERMOSTAT_TURN_ON
    name = "api:thermostat:turn_on"

    async def post(self, request: web.Request, entity_id: str) -> web.Response:
        """Turn on a thermostat."""
        hass = request.app[KEY_HASS]
        entity_id = _get_climate_entity_id(entity_id)

        state = hass.states.get(entity_id)
        if state is None:
            return self.json_message(
                f"Thermostat '{entity_id}' not found.", HTTPStatus.NOT_FOUND
            )

        await shield(
            hass.services.async_call(
                CLIMATE_DOMAIN,
                SERVICE_TURN_ON,
                {ATTR_ENTITY_ID: entity_id},
                blocking=True,
                context=self.context(request),
            )
        )

        updated_state = hass.states.get(entity_id)
        return self.json(_format_thermostat_state(updated_state))


class ThermostatTurnOffView(HomeAssistantView):
    """View to turn off a thermostat."""

    url = URL_API_THERMOSTAT_TURN_OFF
    name = "api:thermostat:turn_off"

    async def post(self, request: web.Request, entity_id: str) -> web.Response:
        """Turn off a thermostat."""
        hass = request.app[KEY_HASS]
        entity_id = _get_climate_entity_id(entity_id)

        state = hass.states.get(entity_id)
        if state is None:
            return self.json_message(
                f"Thermostat '{entity_id}' not found.", HTTPStatus.NOT_FOUND
            )

        await shield(
            hass.services.async_call(
                CLIMATE_DOMAIN,
                SERVICE_TURN_OFF,
                {ATTR_ENTITY_ID: entity_id},
                blocking=True,
                context=self.context(request),
            )
        )

        updated_state = hass.states.get(entity_id)
        return self.json(_format_thermostat_state(updated_state))
