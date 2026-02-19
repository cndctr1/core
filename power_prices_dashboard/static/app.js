/* ===== US Power Prices Dashboard - Frontend ===== */

let dashboardData = null;
let currentSort = 'price';
let refreshTimer = null;

// Fuel type colors
const FUEL_COLORS = {
    'Solar': '#facc15',
    'Wind': '#38bdf8',
    'Hydro': '#22d3ee',
    'Natural Gas': '#f97316',
    'Nuclear': '#a78bfa',
    'Coal': '#78716c',
    'Oil': '#6b7280',
    'Other': '#94a3b8',
    'Unknown': '#475569',
};

// US map region approximate positions (Albers projection approximation)
const REGION_POSITIONS = {
    'CISO':  { x: 105, y: 290 },
    'NW':    { x: 145, y: 150 },
    'SWPP':  { x: 450, y: 320 },
    'ERCO':  { x: 430, y: 430 },
    'MISO':  { x: 560, y: 240 },
    'PJM':   { x: 720, y: 230 },
    'NYIS':  { x: 780, y: 155 },
    'ISNE':  { x: 845, y: 140 },
    'SE':    { x: 640, y: 360 },
    'FLA':   { x: 700, y: 450 },
    'CAR':   { x: 710, y: 310 },
    'TEN':   { x: 600, y: 310 },
};

/* ===== Initialization ===== */
function initDashboard() {
    drawUSMap();
    setupEventListeners();
    fetchData();

    // Auto-refresh
    if (typeof REFRESH_INTERVAL !== 'undefined') {
        refreshTimer = setInterval(fetchData, REFRESH_INTERVAL);
    }
}

/* ===== Data Fetching ===== */
async function fetchData() {
    updateStatus('loading', 'Fetching data...');

    try {
        const response = await fetch('/api/data');
        if (!response.ok) throw new Error(`HTTP ${response.status}`);

        dashboardData = await response.json();
        renderDashboard(dashboardData);
        updateStatus('live', dashboardData.is_demo ? 'Demo Mode' : 'Live');
    } catch (error) {
        console.error('Error fetching data:', error);
        updateStatus('error', 'Connection error');
    }
}

/* ===== Status Updates ===== */
function updateStatus(state, text) {
    const statusEl = document.getElementById('status');
    const dotEl = statusEl.querySelector('.status-dot');
    const textEl = statusEl.querySelector('.status-text');

    dotEl.className = 'status-dot';
    if (state === 'live') dotEl.classList.add('live');
    else if (state === 'error') dotEl.classList.add('error');

    textEl.textContent = text;

    if (dashboardData) {
        const ts = new Date(dashboardData.timestamp);
        document.getElementById('lastUpdated').textContent =
            `Updated: ${ts.toLocaleTimeString()}`;
    }
}

/* ===== Main Render ===== */
function renderDashboard(data) {
    renderSummary(data.summary);
    renderRegionCards(data.regions);
    renderMapMarkers(data.regions);
    renderPriceChart(data.regions);
    renderDemandChart(data.regions);

    // Show demo banner if needed
    document.getElementById('demoBanner').style.display = data.is_demo ? 'flex' : 'none';
}

/* ===== Summary Bar ===== */
function renderSummary(summary) {
    document.getElementById('avgPrice').textContent = `$${summary.avg_price}`;
    document.getElementById('totalDemand').textContent = summary.total_demand_gw;
    document.getElementById('minPrice').textContent = `$${summary.min_price}`;
    document.getElementById('maxPrice').textContent = `$${summary.max_price}`;
    document.getElementById('cheapestRegion').textContent = summary.cheapest_region;
    document.getElementById('expensiveRegion').textContent = summary.most_expensive_region;
    document.getElementById('totalRegions').textContent = summary.total_regions;
}

/* ===== Region Cards ===== */
function renderRegionCards(regions) {
    const grid = document.getElementById('regionsGrid');
    const regionList = Object.values(regions);

    // Sort
    regionList.sort((a, b) => {
        if (currentSort === 'price') return (b.price_per_mwh || 0) - (a.price_per_mwh || 0);
        if (currentSort === 'demand') return (b.demand_mw || 0) - (a.demand_mw || 0);
        return a.name.localeCompare(b.name);
    });

    grid.innerHTML = regionList.map(region => {
        const price = region.price_per_mwh;
        const priceClass = getPriceClass(price);
        const change = region.price_change_pct;
        const changeClass = change > 1 ? 'up' : change < -1 ? 'down' : 'flat';
        const changeArrow = change > 1 ? '&#9650;' : change < -1 ? '&#9660;' : '&#9644;';

        return `
            <div class="region-card ${priceClass}" onclick="showRegionDetail('${region.id}')" tabindex="0">
                <div class="region-card-header">
                    <div>
                        <div class="region-name">${region.name}</div>
                        <div class="region-full-name">${region.full_name}</div>
                    </div>
                    <div>
                        <div class="region-price ${priceClass}">
                            ${price != null ? '$' + price.toFixed(2) : 'N/A'}
                            <span class="region-price-unit">/MWh</span>
                        </div>
                        ${change != null ? `<div class="price-change ${changeClass}">${changeArrow} ${Math.abs(change).toFixed(1)}%</div>` : ''}
                    </div>
                </div>
                <div class="region-stats">
                    <div class="region-stat">
                        <span class="region-stat-label">Demand</span>
                        <span class="region-stat-value">${formatMW(region.demand_mw)}</span>
                    </div>
                    <div class="region-stat">
                        <span class="region-stat-label">Generation</span>
                        <span class="region-stat-value">${formatMW(region.generation_mw)}</span>
                    </div>
                    <div class="region-stat">
                        <span class="region-stat-label">Net Interchange</span>
                        <span class="region-stat-value">${formatMW(region.interchange_mw, true)}</span>
                    </div>
                    <div class="region-stat">
                        <span class="region-stat-label">Forecast</span>
                        <span class="region-stat-value">${formatMW(region.demand_forecast_mw)}</span>
                    </div>
                </div>
                <div class="sparkline-container">
                    <canvas id="spark-${region.id}" width="260" height="40"></canvas>
                </div>
            </div>
        `;
    }).join('');

    // Render sparklines after DOM update
    requestAnimationFrame(() => {
        regionList.forEach(region => {
            if (region.history && region.history.length > 0) {
                drawSparkline(`spark-${region.id}`, region.history);
            }
        });
    });
}

/* ===== Sparkline Drawing ===== */
function drawSparkline(canvasId, history) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    const rect = canvas.parentElement.getBoundingClientRect();
    canvas.width = rect.width * 2;
    canvas.height = 80;
    ctx.scale(2, 2);

    const w = rect.width;
    const h = 40;
    const prices = history.map(h => h.price || 0);
    const min = Math.min(...prices);
    const max = Math.max(...prices);
    const range = max - min || 1;

    ctx.clearRect(0, 0, w, h);

    // Gradient fill
    const gradient = ctx.createLinearGradient(0, 0, 0, h);
    gradient.addColorStop(0, 'rgba(59, 130, 246, 0.3)');
    gradient.addColorStop(1, 'rgba(59, 130, 246, 0.0)');

    ctx.beginPath();
    ctx.moveTo(0, h);

    prices.forEach((price, i) => {
        const x = (i / (prices.length - 1)) * w;
        const y = h - ((price - min) / range) * (h - 4) - 2;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
    });

    // Fill area
    const lastX = w;
    ctx.lineTo(lastX, h);
    ctx.lineTo(0, h);
    ctx.fillStyle = gradient;
    ctx.fill();

    // Draw line
    ctx.beginPath();
    prices.forEach((price, i) => {
        const x = (i / (prices.length - 1)) * w;
        const y = h - ((price - min) / range) * (h - 4) - 2;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
    });
    ctx.strokeStyle = '#3b82f6';
    ctx.lineWidth = 1.5;
    ctx.stroke();

    // Current price dot
    const lastPrice = prices[prices.length - 1];
    const lastY = h - ((lastPrice - min) / range) * (h - 4) - 2;
    ctx.beginPath();
    ctx.arc(w, lastY, 3, 0, Math.PI * 2);
    ctx.fillStyle = '#3b82f6';
    ctx.fill();
}

/* ===== US Map ===== */
function drawUSMap() {
    const svg = document.getElementById('usMap');

    // Simplified US outline path
    const usOutline = `M 120 130 L 140 100 L 200 80 L 260 75 L 300 90 L 340 85
        L 380 80 L 420 85 L 460 90 L 500 85 L 540 90 L 580 95 L 620 90
        L 660 85 L 700 90 L 740 100 L 780 110 L 820 120 L 860 130 L 870 150
        L 860 170 L 850 190 L 840 200 L 830 220 L 820 240 L 810 250
        L 800 260 L 790 280 L 780 300 L 770 310 L 760 320 L 750 340
        L 740 350 L 730 370 L 720 390 L 710 410 L 705 430 L 710 450
        L 700 470 L 680 480 L 660 470 L 640 460 L 620 450 L 600 440
        L 560 430 L 520 435 L 480 440 L 460 450 L 440 460 L 420 470
        L 400 475 L 380 470 L 350 460 L 320 455 L 290 460 L 260 465
        L 230 460 L 200 455 L 170 450 L 140 440 L 120 430 L 100 410
        L 90 380 L 85 350 L 80 320 L 82 290 L 85 260 L 90 230
        L 95 200 L 100 170 L 110 150 Z`;

    svg.innerHTML = `
        <defs>
            <filter id="glow">
                <feGaussianBlur stdDeviation="4" result="coloredBlur"/>
                <feMerge>
                    <feMergeNode in="coloredBlur"/>
                    <feMergeNode in="SourceGraphic"/>
                </feMerge>
            </filter>
            <radialGradient id="markerGradient" cx="50%" cy="50%" r="50%">
                <stop offset="0%" style="stop-color:rgba(255,255,255,0.3)"/>
                <stop offset="100%" style="stop-color:rgba(255,255,255,0)"/>
            </radialGradient>
        </defs>
        <g class="us-outline">
            <path d="${usOutline}" fill="rgba(30,41,59,0.5)" stroke="#475569" stroke-width="1.5"/>
        </g>
        <!-- Grid lines for visual reference -->
        <g class="grid-lines" opacity="0.1">
            ${[200, 300, 400, 500].map(y => `<line x1="60" y1="${y}" x2="900" y2="${y}" stroke="#64748b" stroke-dasharray="4"/>`).join('')}
            ${[200, 400, 600, 800].map(x => `<line x1="${x}" y1="60" x2="${x}" y2="520" stroke="#64748b" stroke-dasharray="4"/>`).join('')}
        </g>
        <g id="mapMarkers"></g>
    `;
}

function renderMapMarkers(regions) {
    const markersGroup = document.getElementById('mapMarkers');
    if (!markersGroup) return;

    let html = '';
    for (const [id, region] of Object.entries(regions)) {
        const pos = REGION_POSITIONS[id];
        if (!pos) continue;

        const price = region.price_per_mwh;
        const color = getPriceColor(price);
        const radius = Math.max(18, Math.min(35, (region.demand_mw || 20000) / 2000));

        html += `
            <g class="map-region" onclick="showRegionDetail('${id}')" transform="translate(${pos.x}, ${pos.y})">
                <circle r="${radius + 8}" fill="${color}" opacity="0.15" filter="url(#glow)"/>
                <circle r="${radius}" fill="${color}" opacity="0.8" stroke="rgba(255,255,255,0.3)" stroke-width="1.5"/>
                <text class="map-label" y="-2">${region.name}</text>
                <text class="map-price-label" y="12">${price != null ? '$' + price.toFixed(0) : 'N/A'}</text>
            </g>
        `;
    }
    markersGroup.innerHTML = html;
}

/* ===== Charts ===== */
function renderPriceChart(regions) {
    const canvas = document.getElementById('priceChart');
    const ctx = canvas.getContext('2d');

    // Set up high-DPI rendering
    const rect = canvas.parentElement.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    canvas.width = (rect.width - 40) * dpr;
    canvas.height = 300 * dpr;
    canvas.style.width = (rect.width - 40) + 'px';
    canvas.style.height = '300px';
    ctx.scale(dpr, dpr);

    const w = rect.width - 40;
    const h = 300;
    const padding = { top: 20, right: 20, bottom: 40, left: 50 };
    const chartW = w - padding.left - padding.right;
    const chartH = h - padding.top - padding.bottom;

    ctx.clearRect(0, 0, w, h);

    // Collect regions with history
    const regionList = Object.values(regions).filter(r => r.history && r.history.length > 0);
    if (regionList.length === 0) {
        ctx.fillStyle = '#64748b';
        ctx.font = '14px sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('No historical data available', w / 2, h / 2);
        return;
    }

    // Find global min/max
    let allPrices = [];
    regionList.forEach(r => r.history.forEach(h => allPrices.push(h.price)));
    const minPrice = Math.min(...allPrices) * 0.9;
    const maxPrice = Math.max(...allPrices) * 1.1;
    const priceRange = maxPrice - minPrice || 1;

    // Draw background grid
    ctx.strokeStyle = 'rgba(100, 116, 139, 0.2)';
    ctx.lineWidth = 1;
    for (let i = 0; i <= 5; i++) {
        const y = padding.top + (chartH / 5) * i;
        ctx.beginPath();
        ctx.moveTo(padding.left, y);
        ctx.lineTo(padding.left + chartW, y);
        ctx.stroke();

        // Y-axis labels
        const priceLabel = maxPrice - (priceRange / 5) * i;
        ctx.fillStyle = '#64748b';
        ctx.font = '11px sans-serif';
        ctx.textAlign = 'right';
        ctx.fillText('$' + priceLabel.toFixed(0), padding.left - 8, y + 4);
    }

    // X-axis labels
    const timePoints = regionList[0].history.length;
    for (let i = 0; i < timePoints; i += 4) {
        const x = padding.left + (i / (timePoints - 1)) * chartW;
        const time = regionList[0].history[i]?.time || '';
        const hour = time.split('T')[1] || `${i}:00`;
        ctx.fillStyle = '#64748b';
        ctx.font = '11px sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText(hour, x, h - padding.bottom + 20);
    }

    // Draw lines for top 6 regions by price
    const topRegions = regionList
        .sort((a, b) => (b.price_per_mwh || 0) - (a.price_per_mwh || 0))
        .slice(0, 6);

    const lineColors = ['#3b82f6', '#ef4444', '#22c55e', '#eab308', '#a78bfa', '#f97316'];

    topRegions.forEach((region, idx) => {
        const color = lineColors[idx % lineColors.length];
        ctx.strokeStyle = color;
        ctx.lineWidth = 2;
        ctx.beginPath();

        region.history.forEach((point, i) => {
            const x = padding.left + (i / (region.history.length - 1)) * chartW;
            const y = padding.top + chartH - ((point.price - minPrice) / priceRange) * chartH;
            if (i === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
        });
        ctx.stroke();

        // Label at end
        const lastPoint = region.history[region.history.length - 1];
        const lastY = padding.top + chartH - ((lastPoint.price - minPrice) / priceRange) * chartH;
        ctx.fillStyle = color;
        ctx.font = 'bold 10px sans-serif';
        ctx.textAlign = 'left';
        ctx.fillText(region.name, padding.left + chartW + 4, lastY + 3);
    });
}

function renderDemandChart(regions) {
    const canvas = document.getElementById('demandChart');
    const ctx = canvas.getContext('2d');

    const rect = canvas.parentElement.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    canvas.width = (rect.width - 40) * dpr;
    canvas.height = 300 * dpr;
    canvas.style.width = (rect.width - 40) + 'px';
    canvas.style.height = '300px';
    ctx.scale(dpr, dpr);

    const w = rect.width - 40;
    const h = 300;
    const padding = { top: 20, right: 20, bottom: 60, left: 55 };
    const chartW = w - padding.left - padding.right;
    const chartH = h - padding.top - padding.bottom;

    ctx.clearRect(0, 0, w, h);

    const regionList = Object.values(regions)
        .filter(r => r.demand_mw && r.generation_mw)
        .sort((a, b) => b.demand_mw - a.demand_mw);

    if (regionList.length === 0) {
        ctx.fillStyle = '#64748b';
        ctx.font = '14px sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('No demand data available', w / 2, h / 2);
        return;
    }

    const maxVal = Math.max(...regionList.map(r => Math.max(r.demand_mw, r.generation_mw))) * 1.1;
    const barWidth = chartW / regionList.length / 2.5;

    regionList.forEach((region, i) => {
        const groupX = padding.left + (i + 0.5) * (chartW / regionList.length);

        // Demand bar
        const demandH = (region.demand_mw / maxVal) * chartH;
        ctx.fillStyle = 'rgba(59, 130, 246, 0.7)';
        ctx.fillRect(groupX - barWidth - 1, padding.top + chartH - demandH, barWidth, demandH);

        // Generation bar
        const genH = (region.generation_mw / maxVal) * chartH;
        ctx.fillStyle = 'rgba(34, 197, 94, 0.7)';
        ctx.fillRect(groupX + 1, padding.top + chartH - genH, barWidth, genH);

        // Label
        ctx.fillStyle = '#94a3b8';
        ctx.font = '10px sans-serif';
        ctx.textAlign = 'center';
        ctx.save();
        ctx.translate(groupX, h - padding.bottom + 12);
        ctx.rotate(-Math.PI / 6);
        ctx.fillText(region.name, 0, 0);
        ctx.restore();
    });

    // Y-axis
    for (let i = 0; i <= 5; i++) {
        const y = padding.top + (chartH / 5) * i;
        const val = maxVal - (maxVal / 5) * i;

        ctx.strokeStyle = 'rgba(100, 116, 139, 0.15)';
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(padding.left, y);
        ctx.lineTo(padding.left + chartW, y);
        ctx.stroke();

        ctx.fillStyle = '#64748b';
        ctx.font = '10px sans-serif';
        ctx.textAlign = 'right';
        ctx.fillText(formatMW(val), padding.left - 6, y + 3);
    }

    // Legend
    const legendY = h - 12;
    ctx.fillStyle = 'rgba(59, 130, 246, 0.7)';
    ctx.fillRect(w / 2 - 80, legendY - 8, 10, 10);
    ctx.fillStyle = '#94a3b8';
    ctx.font = '11px sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText('Demand', w / 2 - 66, legendY);

    ctx.fillStyle = 'rgba(34, 197, 94, 0.7)';
    ctx.fillRect(w / 2 + 10, legendY - 8, 10, 10);
    ctx.fillStyle = '#94a3b8';
    ctx.fillText('Generation', w / 2 + 24, legendY);
}

/* ===== Region Detail Modal ===== */
function showRegionDetail(regionId) {
    if (!dashboardData || !dashboardData.regions[regionId]) return;

    const region = dashboardData.regions[regionId];
    const overlay = document.getElementById('modalOverlay');
    const modal = document.getElementById('regionModal');

    document.getElementById('modalTitle').textContent = region.name;
    document.getElementById('modalSubtitle').textContent = region.full_name;

    const price = region.price_per_mwh;
    const priceColor = getPriceColor(price);

    let bodyHTML = `
        <div class="modal-stats">
            <div class="modal-stat">
                <div class="modal-stat-label">Price</div>
                <div class="modal-stat-value" style="color:${priceColor}">
                    ${price != null ? '$' + price.toFixed(2) : 'N/A'}
                </div>
            </div>
            <div class="modal-stat">
                <div class="modal-stat-label">Demand</div>
                <div class="modal-stat-value">${formatMW(region.demand_mw)}</div>
            </div>
            <div class="modal-stat">
                <div class="modal-stat-label">Generation</div>
                <div class="modal-stat-value">${formatMW(region.generation_mw)}</div>
            </div>
            <div class="modal-stat">
                <div class="modal-stat-label">Interchange</div>
                <div class="modal-stat-value">${formatMW(region.interchange_mw, true)}</div>
            </div>
            <div class="modal-stat">
                <div class="modal-stat-label">Forecast</div>
                <div class="modal-stat-value">${formatMW(region.demand_forecast_mw)}</div>
            </div>
            <div class="modal-stat">
                <div class="modal-stat-label">Price Change</div>
                <div class="modal-stat-value">${region.price_change_pct != null ? (region.price_change_pct > 0 ? '+' : '') + region.price_change_pct.toFixed(1) + '%' : 'N/A'}</div>
            </div>
        </div>
    `;

    // Fuel mix
    if (region.fuel_mix) {
        const total = Object.values(region.fuel_mix).reduce((s, v) => s + v, 0);
        if (total > 0) {
            bodyHTML += `<div class="modal-fuel-mix"><h3>Generation Mix</h3><div class="fuel-bar-container">`;
            for (const [fuel, value] of Object.entries(region.fuel_mix).sort((a, b) => b[1] - a[1])) {
                const pct = (value / total) * 100;
                const color = FUEL_COLORS[fuel] || '#475569';
                bodyHTML += `<div class="fuel-bar-segment" style="width:${pct}%;background:${color}" title="${fuel}: ${pct.toFixed(1)}%"></div>`;
            }
            bodyHTML += `</div><div class="fuel-legend">`;
            for (const [fuel, value] of Object.entries(region.fuel_mix).sort((a, b) => b[1] - a[1])) {
                const pct = (value / total) * 100;
                const color = FUEL_COLORS[fuel] || '#475569';
                bodyHTML += `<div class="fuel-legend-item"><span class="fuel-legend-dot" style="background:${color}"></span>${fuel} ${pct.toFixed(1)}%</div>`;
            }
            bodyHTML += `</div></div>`;
        }
    }

    // Period info
    if (region.period) {
        bodyHTML += `<div style="margin-top:16px;color:#64748b;font-size:0.8rem;">Data period: ${region.period}</div>`;
    }

    document.getElementById('modalBody').innerHTML = bodyHTML;
    overlay.style.display = 'flex';
}

function closeModal() {
    document.getElementById('modalOverlay').style.display = 'none';
}

/* ===== Event Listeners ===== */
function setupEventListeners() {
    // Modal close
    document.getElementById('modalClose').addEventListener('click', closeModal);
    document.getElementById('modalOverlay').addEventListener('click', (e) => {
        if (e.target === e.currentTarget) closeModal();
    });

    // Escape key
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') closeModal();
    });

    // Sort buttons
    document.querySelectorAll('.sort-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.sort-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            currentSort = btn.dataset.sort;
            if (dashboardData) renderRegionCards(dashboardData.regions);
        });
    });

    // Window resize
    let resizeTimeout;
    window.addEventListener('resize', () => {
        clearTimeout(resizeTimeout);
        resizeTimeout = setTimeout(() => {
            if (dashboardData) {
                renderPriceChart(dashboardData.regions);
                renderDemandChart(dashboardData.regions);
            }
        }, 250);
    });
}

/* ===== Utility Functions ===== */
function getPriceClass(price) {
    if (price == null) return '';
    if (price < 30) return 'price-low';
    if (price < 50) return 'price-medium';
    if (price < 75) return 'price-high';
    return 'price-very-high';
}

function getPriceColor(price) {
    if (price == null) return '#64748b';
    if (price < 30) return '#22c55e';
    if (price < 50) return '#eab308';
    if (price < 75) return '#f97316';
    return '#ef4444';
}

function formatMW(value, showSign) {
    if (value == null) return 'N/A';
    const absVal = Math.abs(value);
    let formatted;
    if (absVal >= 1000) {
        formatted = (absVal / 1000).toFixed(1) + ' GW';
    } else {
        formatted = Math.round(absVal).toLocaleString() + ' MW';
    }
    if (showSign && value !== 0) {
        return (value > 0 ? '+' : '-') + formatted;
    }
    return formatted;
}
