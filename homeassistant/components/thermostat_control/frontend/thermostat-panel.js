/**
 * Thermostat Control Panel for Home Assistant
 *
 * A custom panel web component that displays all climate/thermostat entities
 * and provides controls for temperature, HVAC mode, fan mode, and presets.
 */

const HVAC_MODE_ICONS = {
  heat: "M16.95 16.95L14.83 14.83C15.55 14.1 16 13.1 16 12C16 9.79 14.21 8 12 8V6C15.31 6 18 8.69 18 12C18 13.66 17.33 15.16 16.24 16.24L16.95 16.95ZM20.49 20.49L18.36 18.36C19.93 16.82 21 14.53 21 12C21 7.03 16.97 3 12 3V1C18.08 1 23 5.92 23 12C23 15.09 21.76 17.88 19.78 19.78L20.49 20.49ZM12 14C13.1 14 14 13.1 14 12C14 10.9 13.1 10 12 10V14ZM1.39 4.22L4.27 7.1C4.1 8.02 4 8.99 4 10C4 14.42 6.03 18.18 9 20.5V23H15V20.5C15.77 19.88 16.45 19.18 17.05 18.39L19.78 21.12L21.19 19.71L2.81 1.29L1.39 4.22Z",
  cool: "M22 11H17.83L21.07 7.76L19.66 6.34L15 11H13V9L17.66 4.34L16.24 2.93L13 6.17V2H11V6.17L7.76 2.93L6.34 4.34L11 9V11H9L4.34 6.34L2.93 7.76L6.17 11H2V13H6.17L2.93 16.24L4.34 17.66L9 13H11V15L6.34 19.66L7.76 21.07L11 17.83V22H13V17.83L16.24 21.07L17.66 19.66L13 15V13H15L19.66 17.66L21.07 16.24L17.83 13H22V11Z",
  heat_cool: "M12 2C6.48 2 2 6.48 2 12C2 17.52 6.48 22 12 22C17.52 22 22 17.52 22 12C22 6.48 17.52 2 12 2ZM12 20V4C16.42 4 20 7.58 20 12C20 16.42 16.42 20 12 20Z",
  auto: "M12 2C6.48 2 2 6.48 2 12C2 17.52 6.48 22 12 22C17.52 22 22 17.52 22 12C22 6.48 17.52 2 12 2ZM13 17H11V15H13V17ZM13 13H11V7H13V13Z",
  dry: "M12 2C6.48 2 2 6.48 2 12C2 17.52 6.48 22 12 22C17.52 22 22 17.52 22 12C22 6.48 17.52 2 12 2Z",
  fan_only: "M12 2C6.48 2 2 6.48 2 12C2 17.52 6.48 22 12 22C17.52 22 22 17.52 22 12C22 6.48 17.52 2 12 2Z",
  off: "M12 2C6.48 2 2 6.48 2 12C2 17.52 6.48 22 12 22C17.52 22 22 17.52 22 12C22 6.48 17.52 2 12 2ZM4 12C4 7.58 7.58 4 12 4C13.85 4 15.55 4.63 16.9 5.69L5.69 16.9C4.63 15.55 4 13.85 4 12ZM12 20C10.15 20 8.45 19.37 7.1 18.31L18.31 7.1C19.37 8.45 20 10.15 20 12C20 16.42 16.42 20 12 20Z",
};

const HVAC_MODE_COLORS = {
  heat: "#ff8c00",
  cool: "#2196f3",
  heat_cool: "#ff5722",
  auto: "#4caf50",
  dry: "#795548",
  fan_only: "#607d8b",
  off: "#9e9e9e",
};

const HVAC_ACTION_LABELS = {
  cooling: "Cooling",
  heating: "Heating",
  idle: "Idle",
  off: "Off",
  drying: "Drying",
  fan: "Fan",
  preheating: "Preheating",
  defrosting: "Defrosting",
};

class ThermostatPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._thermostats = [];
    this._loading = true;
    this._error = null;
    this._pollInterval = null;
  }

  set hass(hass) {
    this._hass = hass;
  }

  set panel(panel) {
    this._panel = panel;
  }

  connectedCallback() {
    this._fetchThermostats();
    this._pollInterval = setInterval(() => this._fetchThermostats(), 5000);
  }

  disconnectedCallback() {
    if (this._pollInterval) {
      clearInterval(this._pollInterval);
      this._pollInterval = null;
    }
  }

  async _fetchThermostats() {
    try {
      const resp = await fetch("/api/thermostat", {
        headers: {
          Authorization: `Bearer ${this._getToken()}`,
          "Content-Type": "application/json",
        },
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      this._thermostats = await resp.json();
      this._loading = false;
      this._error = null;
    } catch (err) {
      this._error = err.message;
      this._loading = false;
    }
    this._render();
  }

  _getToken() {
    try {
      const tokens = JSON.parse(
        localStorage.getItem("hassTokens") || "{}"
      );
      return tokens.access_token || "";
    } catch {
      return "";
    }
  }

  async _callApi(entityId, endpoint, body = null) {
    const opts = {
      method: "POST",
      headers: {
        Authorization: `Bearer ${this._getToken()}`,
        "Content-Type": "application/json",
      },
    };
    if (body) opts.body = JSON.stringify(body);
    try {
      const resp = await fetch(`/api/thermostat/${entityId}/${endpoint}`, opts);
      if (!resp.ok) {
        const data = await resp.json();
        throw new Error(data.message || `HTTP ${resp.status}`);
      }
      await this._fetchThermostats();
    } catch (err) {
      this._showToast(`Error: ${err.message}`);
    }
  }

  _showToast(message) {
    const toast = this.shadowRoot.getElementById("toast");
    if (toast) {
      toast.textContent = message;
      toast.classList.add("show");
      setTimeout(() => toast.classList.remove("show"), 3000);
    }
  }

  _handleTempChange(entityId, value) {
    this._callApi(entityId, "temperature", { temperature: parseFloat(value) });
  }

  _handleModeChange(entityId, mode) {
    this._callApi(entityId, "mode", { hvac_mode: mode });
  }

  _handleFanModeChange(entityId, fanMode) {
    this._callApi(entityId, "fan_mode", { fan_mode: fanMode });
  }

  _handlePresetChange(entityId, preset) {
    this._callApi(entityId, "preset", { preset_mode: preset });
  }

  _handlePower(entityId, currentState) {
    if (currentState === "off") {
      this._callApi(entityId, "turn_on");
    } else {
      this._callApi(entityId, "turn_off");
    }
  }

  _render() {
    const styles = `
      :host {
        display: block;
        --primary-color: #03a9f4;
        --text-primary: #212121;
        --text-secondary: #757575;
        --bg-card: #fff;
        --bg-page: #f5f5f5;
        --border-color: #e0e0e0;
        --shadow: 0 2px 6px rgba(0,0,0,0.1);
        --radius: 12px;
      }
      @media (prefers-color-scheme: dark) {
        :host {
          --text-primary: #e0e0e0;
          --text-secondary: #aaa;
          --bg-card: #1e1e1e;
          --bg-page: #121212;
          --border-color: #333;
          --shadow: 0 2px 6px rgba(0,0,0,0.4);
        }
      }
      * { box-sizing: border-box; margin: 0; padding: 0; }
      .panel {
        min-height: 100vh;
        background: var(--bg-page);
        color: var(--text-primary);
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        padding: 24px;
      }
      .header {
        display: flex;
        align-items: center;
        gap: 12px;
        margin-bottom: 24px;
      }
      .header svg {
        width: 32px;
        height: 32px;
        fill: var(--primary-color);
      }
      .header h1 {
        font-size: 24px;
        font-weight: 500;
      }
      .grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(380px, 1fr));
        gap: 20px;
      }
      .card {
        background: var(--bg-card);
        border-radius: var(--radius);
        box-shadow: var(--shadow);
        overflow: hidden;
        transition: box-shadow 0.2s;
      }
      .card:hover {
        box-shadow: 0 4px 12px rgba(0,0,0,0.15);
      }
      .card-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 20px 20px 12px;
      }
      .card-header-left {
        display: flex;
        align-items: center;
        gap: 12px;
      }
      .card-header-left h2 {
        font-size: 18px;
        font-weight: 500;
      }
      .action-badge {
        font-size: 12px;
        padding: 3px 10px;
        border-radius: 12px;
        font-weight: 500;
        text-transform: capitalize;
      }
      .power-btn {
        width: 40px;
        height: 40px;
        border-radius: 50%;
        border: 2px solid var(--border-color);
        background: none;
        cursor: pointer;
        display: flex;
        align-items: center;
        justify-content: center;
        transition: all 0.2s;
      }
      .power-btn:hover {
        border-color: var(--primary-color);
      }
      .power-btn.on {
        border-color: #4caf50;
        background: #e8f5e9;
      }
      .power-btn.off {
        border-color: #9e9e9e;
        background: #fafafa;
      }
      .power-btn svg {
        width: 20px;
        height: 20px;
      }
      .power-btn.on svg { fill: #4caf50; }
      .power-btn.off svg { fill: #9e9e9e; }

      .temp-display {
        text-align: center;
        padding: 16px 20px;
      }
      .current-temp {
        font-size: 56px;
        font-weight: 300;
        line-height: 1;
      }
      .current-temp .unit {
        font-size: 24px;
        vertical-align: super;
        color: var(--text-secondary);
      }
      .temp-label {
        font-size: 13px;
        color: var(--text-secondary);
        margin-top: 4px;
      }

      .temp-control {
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 16px;
        padding: 8px 20px 16px;
      }
      .temp-btn {
        width: 44px;
        height: 44px;
        border-radius: 50%;
        border: 2px solid var(--border-color);
        background: var(--bg-card);
        color: var(--text-primary);
        font-size: 22px;
        cursor: pointer;
        display: flex;
        align-items: center;
        justify-content: center;
        transition: all 0.15s;
        user-select: none;
      }
      .temp-btn:hover {
        border-color: var(--primary-color);
        color: var(--primary-color);
      }
      .temp-btn:active {
        transform: scale(0.92);
      }
      .target-temp {
        font-size: 28px;
        font-weight: 500;
        min-width: 80px;
        text-align: center;
      }

      .controls-section {
        padding: 0 20px 20px;
      }
      .control-group {
        margin-bottom: 14px;
      }
      .control-group:last-child {
        margin-bottom: 0;
      }
      .control-label {
        font-size: 12px;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        color: var(--text-secondary);
        margin-bottom: 8px;
      }
      .mode-buttons {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
      }
      .mode-btn {
        padding: 7px 14px;
        border-radius: 20px;
        border: 1.5px solid var(--border-color);
        background: var(--bg-card);
        color: var(--text-primary);
        font-size: 13px;
        cursor: pointer;
        transition: all 0.15s;
        text-transform: capitalize;
        font-weight: 500;
      }
      .mode-btn:hover {
        border-color: var(--primary-color);
      }
      .mode-btn.active {
        color: #fff;
        border-color: transparent;
      }

      .humidity-row {
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 0 20px 16px;
        font-size: 14px;
        color: var(--text-secondary);
      }
      .humidity-row svg {
        width: 18px;
        height: 18px;
        fill: var(--text-secondary);
      }

      .divider {
        height: 1px;
        background: var(--border-color);
        margin: 0 20px;
      }

      .loading, .error, .empty {
        text-align: center;
        padding: 60px 20px;
        color: var(--text-secondary);
      }
      .error { color: #f44336; }
      .empty svg {
        width: 64px;
        height: 64px;
        fill: var(--text-secondary);
        opacity: 0.4;
        margin-bottom: 16px;
      }
      .empty p {
        font-size: 16px;
        margin-bottom: 8px;
      }
      .empty small {
        font-size: 13px;
        opacity: 0.7;
      }

      #toast {
        position: fixed;
        bottom: 24px;
        left: 50%;
        transform: translateX(-50%) translateY(80px);
        background: #323232;
        color: #fff;
        padding: 12px 24px;
        border-radius: 8px;
        font-size: 14px;
        opacity: 0;
        transition: all 0.3s;
        z-index: 1000;
        pointer-events: none;
      }
      #toast.show {
        opacity: 1;
        transform: translateX(-50%) translateY(0);
      }
    `;

    let content;

    if (this._loading) {
      content = `<div class="loading">Loading thermostats...</div>`;
    } else if (this._error) {
      content = `<div class="error">Error loading thermostats: ${this._escHtml(this._error)}</div>`;
    } else if (this._thermostats.length === 0) {
      content = `
        <div class="empty">
          <svg viewBox="0 0 24 24"><path d="M15 13V5A3 3 0 0 0 9 5V13A5 5 0 1 0 15 13M12 4A1 1 0 0 1 13 5V8H11V5A1 1 0 0 1 12 4Z"/></svg>
          <p>No thermostats found</p>
          <small>Climate entities will appear here once configured</small>
        </div>`;
    } else {
      content = `<div class="grid">${this._thermostats.map((t) => this._renderCard(t)).join("")}</div>`;
    }

    this.shadowRoot.innerHTML = `
      <style>${styles}</style>
      <div class="panel">
        <div class="header">
          <svg viewBox="0 0 24 24"><path d="M15 13V5A3 3 0 0 0 9 5V13A5 5 0 1 0 15 13M12 4A1 1 0 0 1 13 5V8H11V5A1 1 0 0 1 12 4Z"/></svg>
          <h1>Thermostat Control</h1>
        </div>
        ${content}
        <div id="toast"></div>
      </div>
    `;

    this._attachEventListeners();
  }

  _renderCard(t) {
    const isOff = t.state === "off";
    const modeColor = HVAC_MODE_COLORS[t.state] || "#9e9e9e";
    const actionLabel = HVAC_ACTION_LABELS[t.hvac_action] || t.hvac_action || "";
    const currentTemp =
      t.current_temperature != null
        ? `${t.current_temperature}`
        : "--";
    const targetTemp =
      t.target_temperature != null ? t.target_temperature : "--";
    const minTemp = t.min_temp != null ? t.min_temp : 7;
    const maxTemp = t.max_temp != null ? t.max_temp : 35;

    const actionBadgeBg = isOff
      ? "rgba(158,158,158,0.12)"
      : `${modeColor}18`;
    const actionBadgeColor = isOff ? "#9e9e9e" : modeColor;

    let hvacModeBtns = "";
    if (t.hvac_modes && t.hvac_modes.length > 0) {
      hvacModeBtns = t.hvac_modes
        .map((mode) => {
          const active = mode === t.state;
          const bg = active ? HVAC_MODE_COLORS[mode] || "#03a9f4" : "";
          const style = active ? `background:${bg};` : "";
          return `<button class="mode-btn${active ? " active" : ""}" style="${style}" data-entity="${t.entity_id}" data-action="mode" data-value="${mode}">${mode.replace("_", " ")}</button>`;
        })
        .join("");
    }

    let fanModeBtns = "";
    if (t.fan_modes && t.fan_modes.length > 0) {
      fanModeBtns = t.fan_modes
        .map((fm) => {
          const active = fm === t.fan_mode;
          const style = active ? "background:var(--primary-color);" : "";
          return `<button class="mode-btn${active ? " active" : ""}" style="${style}" data-entity="${t.entity_id}" data-action="fan_mode" data-value="${fm}">${fm}</button>`;
        })
        .join("");
    }

    let presetBtns = "";
    if (t.preset_modes && t.preset_modes.length > 0) {
      presetBtns = t.preset_modes
        .map((pm) => {
          const active = pm === t.preset_mode;
          const style = active ? "background:#9c27b0;" : "";
          return `<button class="mode-btn${active ? " active" : ""}" style="${style}" data-entity="${t.entity_id}" data-action="preset" data-value="${pm}">${pm}</button>`;
        })
        .join("");
    }

    return `
      <div class="card">
        <div class="card-header">
          <div class="card-header-left">
            <h2>${this._escHtml(t.name)}</h2>
            ${actionLabel ? `<span class="action-badge" style="background:${actionBadgeBg};color:${actionBadgeColor}">${actionLabel}</span>` : ""}
          </div>
          <button class="power-btn ${isOff ? "off" : "on"}" data-entity="${t.entity_id}" data-action="power" data-state="${t.state}">
            <svg viewBox="0 0 24 24"><path d="M13 3H11V13H13V3ZM17.83 5.17L16.41 6.59C18.05 7.91 19 9.9 19 12C19 15.87 15.87 19 12 19C8.13 19 5 15.87 5 12C5 9.9 5.95 7.91 7.59 6.59L6.17 5.17C4.23 6.82 3 9.26 3 12C3 16.97 7.03 21 12 21C16.97 21 21 16.97 21 12C21 9.26 19.77 6.82 17.83 5.17Z"/></svg>
          </button>
        </div>

        <div class="temp-display">
          <div class="current-temp">${currentTemp}<span class="unit">&deg;</span></div>
          <div class="temp-label">Current Temperature</div>
        </div>

        ${t.current_humidity != null ? `
        <div class="humidity-row">
          <svg viewBox="0 0 24 24"><path d="M12 2C6.48 2 2 6.48 2 12S6.48 22 12 22 22 17.52 22 12 17.52 2 12 2ZM12 20C7.59 20 4 16.41 4 12S7.59 4 12 4 20 7.59 20 12 16.41 20 12 20ZM12.5 7H11V13L16.25 16.15L17 14.92L12.5 12.25V7Z"/></svg>
          Humidity: ${t.current_humidity}%
        </div>
        ` : ""}

        ${targetTemp !== "--" ? `
        <div class="divider"></div>
        <div class="temp-control">
          <button class="temp-btn" data-entity="${t.entity_id}" data-action="temp_down" data-current="${targetTemp}" data-min="${minTemp}">&minus;</button>
          <div class="target-temp">${targetTemp}&deg;</div>
          <button class="temp-btn" data-entity="${t.entity_id}" data-action="temp_up" data-current="${targetTemp}" data-max="${maxTemp}">+</button>
        </div>
        ` : ""}

        <div class="divider"></div>
        <div class="controls-section">
          ${hvacModeBtns ? `
          <div class="control-group">
            <div class="control-label">Mode</div>
            <div class="mode-buttons">${hvacModeBtns}</div>
          </div>
          ` : ""}

          ${fanModeBtns ? `
          <div class="control-group">
            <div class="control-label">Fan</div>
            <div class="mode-buttons">${fanModeBtns}</div>
          </div>
          ` : ""}

          ${presetBtns ? `
          <div class="control-group">
            <div class="control-label">Preset</div>
            <div class="mode-buttons">${presetBtns}</div>
          </div>
          ` : ""}
        </div>
      </div>
    `;
  }

  _attachEventListeners() {
    this.shadowRoot.querySelectorAll("[data-action]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        const el = e.currentTarget;
        const entity = el.dataset.entity;
        const action = el.dataset.action;

        switch (action) {
          case "power":
            this._handlePower(entity, el.dataset.state);
            break;
          case "temp_up": {
            const current = parseFloat(el.dataset.current);
            const max = parseFloat(el.dataset.max);
            const next = Math.min(current + 0.5, max);
            if (next !== current) this._handleTempChange(entity, next);
            break;
          }
          case "temp_down": {
            const current = parseFloat(el.dataset.current);
            const min = parseFloat(el.dataset.min);
            const next = Math.max(current - 0.5, min);
            if (next !== current) this._handleTempChange(entity, next);
            break;
          }
          case "mode":
            this._handleModeChange(entity, el.dataset.value);
            break;
          case "fan_mode":
            this._handleFanModeChange(entity, el.dataset.value);
            break;
          case "preset":
            this._handlePresetChange(entity, el.dataset.value);
            break;
        }
      });
    });
  }

  _escHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
  }
}

customElements.define("thermostat-panel", ThermostatPanel);
