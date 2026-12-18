const state = { history: null, round: 0, filter: "all", selectedCity: null, routes: false };
const $ = (selector) => document.querySelector(selector);
const status = (message) => { $("#status").textContent = message; };
const esc = (value) => String(value).replace(/[&<>"']/g, (char) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
}[char]));

async function loadRuns() {
  const response = await fetch("/api/runs");
  if (!response.ok) throw new Error("Unable to list saved histories.");
  const runs = await response.json();
  const select = $("#saved-runs");
  select.replaceChildren(new Option("Saved histories…", ""));
  runs.forEach((run) => {
    select.add(new Option(`${run.name} · ${run.run}`, run.path));
  });
}

function installHistory(history) {
  if (!history || !Array.isArray(history.snapshots) || !history.snapshots.length) {
    throw new Error("History file has no round snapshots.");
  }
  state.history = history;
  state.round = 0;
  const slider = $("#round-slider");
  slider.max = String(history.snapshots.length);
  slider.value = "0";
  $("#run-button").disabled = false;
  render();
}

function currentSnapshot() {
  return state.round > 0 ? state.history.snapshots[state.round - 1] : null;
}

function renderPins(snapshot) {
  const pins = $("#city-pins");
  pins.replaceChildren();
  if (!state.history) return;
  state.history.cities.forEach((city, index) => {
    const pin = document.createElement("button");
    pin.className = "city-pin";
    pin.style.left = `${city.x / 12.8}%`;
    pin.style.top = `${city.y / 7.2}%`;
    pin.title = city.name;
    pin.textContent = String(index + 1);
    pin.addEventListener("click", () => {
      state.selectedCity = city.name;
      renderCity(snapshot);
    });
    pins.append(pin);
    const label = document.createElement("span");
    label.className = "city-label";
    label.style.left = `${city.x / 12.8}%`;
    label.style.top = `${city.y / 7.2}%`;
    label.textContent = city.name;
    pins.append(label);
  });
}

function renderCity(snapshot) {
  const panel = $("#city-panel");
  const content = $("#city-content");
  if (!state.selectedCity || !snapshot) {
    panel.classList.add("hidden");
    return;
  }
  const city = snapshot.cities[state.selectedCity];
  if (!city) return;
  panel.classList.remove("hidden");
  const fulfillment = Math.max(0, Math.min(1, city.fulfillment || 0));
  const workshops = city.workshops.map((workshop) =>
    `<div class="workshop"><strong>${esc(workshop.name)}</strong> · L${workshop.level}` +
    ` · quota ${workshop.quota} · upkeep ${workshop.upkeep}` +
    (workshop.last_upgrade ? `<br>Last upgrade: ${workshop.last_upgrade.step1_pct}% / ${workshop.last_upgrade.step2_pct}%` : "") +
    "</div>").join("");
  const config = state.history.config || {};
  const tierMultipliers = {
    raw: config.TIER_MULT_RAW ?? 1,
    primary: config.TIER_MULT_PRIMARY ?? 3,
    final: config.TIER_MULT_FINAL ?? 7,
  };
  const priceMin = config.PRICE_MIN_MULT ?? 0.5;
  const priceMax = config.PRICE_MAX_MULT ?? 2.5;
  const rows = state.history.items.map((item) => {
    const center = city.balance_centers?.[item.name]
      ?? city.population * item.baseBalance * tierMultipliers[item.tier];
    const qty = city.stocks[item.name] || 0;
    const ratio = qty / Math.max(1, center);
    const cls = ratio < 0.9 ? "stock-low" : ratio > 1.3 ? "stock-high" : "stock-balanced";
    const priceMultiplier = Math.min(priceMax, Math.max(priceMin, center / Math.max(1, qty)));
    const localPrice = item.baseValue * priceMultiplier;
    return `<tr><td class="${cls}">${esc(item.name)}</td><td class="${cls}">${qty}</td>` +
      `<td>${localPrice.toFixed(2)}</td></tr>`;
  }).join("");
  const events = (city.events || []).join("\n");
  content.innerHTML = `<h2 class="city-heading">${esc(city.name)} · Round ${state.round}</h2>
    <div class="stat-grid"><span>Wealth</span><strong>${city.wealth.toLocaleString()}</strong>
    <span>Population</span><strong>${city.population.toLocaleString()}</strong>
    <span>PP used / available</span><strong>${city.pp_used} / ${city.pp_available}</strong>
    <span>Essential fulfillment</span><strong>${(fulfillment * 100).toFixed(1)}%</strong></div>
    <div class="fulfillment-track"><div class="fulfillment-fill" style="width:${fulfillment * 100}%"></div></div>
    <h3>Workshops</h3>${workshops}<h3>Inventory</h3>
    <table class="inventory"><thead><tr><th>Item</th><th>Stock</th><th>Local price</th></tr></thead><tbody>${rows}</tbody></table>
    <h3>City event log</h3><div class="event-log">${esc(events || "No events for this city.")}</div>`;
}

function renderEconomy(snapshot) {
  const panel = $("#economy-panel");
  if (!snapshot) {
    $("#economy-content").textContent = "Run or load a simulation to inspect the market.";
    return;
  }
  const roundStats = snapshot.global_items;
  const historyByItem = new Map(state.history.global_history
    .filter((row) => row.round <= state.round)
    .map((row) => [`${row.round}:${row.item}`, row]));
  const items = state.history.items.filter((item) =>
    state.filter === "all" || item.tier === state.filter);
  const rows = items.map((item) => {
    const stats = roundStats[item.name];
    let cumulativeProduced = 0;
    let cumulativeConsumed = 0;
    const nativeGeneration = item.tier === "raw"
      ? state.history.cities.reduce(
        (total, city) => total + (city.rawGeneration?.[item.name] || 0), 0,
      )
      : 0;
    for (let round = 1; round <= state.round; round += 1) {
      const history = historyByItem.get(`${round}:${item.name}`);
      if (history) {
        cumulativeProduced += Math.max(history.produced, nativeGeneration);
        cumulativeConsumed += history.consumed;
      }
    }
    const producedThisRound = Math.max(stats.produced, nativeGeneration);
    const productionCoverage = Math.min(
      1,
      cumulativeProduced / Math.max(1, cumulativeConsumed),
    );
    const ratio = stats.avg_tx_price == null ? "—" : (stats.avg_tx_price / item.baseValue).toFixed(2);
    return `<tr><td>${esc(item.name)}</td><td>${stats.stock}</td><td>+${producedThisRound}</td>
      <td>−${stats.consumed}</td><td>${productionCoverage.toFixed(2)}</td><td>${ratio}</td></tr>`;
  }).join("");
  $("#economy-content").innerHTML = `<p>Round ${state.round} · stock / produced / consumed / cumulative P:C coverage (0–1) / price ratio</p>
    <div class="tabs">${["all", "raw", "primary", "final"].map((filter) =>
      `<button data-filter="${filter}" class="${state.filter === filter ? "active" : ""}">${filter}</button>`
    ).join("")}</div>
    <table class="economy-table"><thead><tr><th>Item</th><th>Stock</th><th>Prod</th><th>Cons</th><th>P:C (0–1)</th><th>Price</th></tr></thead>
    <tbody>${rows}</tbody></table>`;
  $("#economy-content").querySelectorAll("[data-filter]").forEach((button) => {
    button.addEventListener("click", () => {
      state.filter = button.dataset.filter;
      renderEconomy(snapshot);
    });
  });
  panel.classList.toggle("collapsed", false);
}

function renderRoutes(snapshot) {
  const layer = $("#route-layer");
  layer.replaceChildren();
  if (!state.routes || !snapshot) return;
  const cityMap = Object.fromEntries(state.history.cities.map((city) => [city.name, city]));
  snapshot.trades.forEach((trade) => {
    const from = cityMap[trade.seller];
    const to = cityMap[trade.buyer];
    if (!from || !to) return;
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    const midX = (from.x + to.x) / 2;
    const midY = (from.y + to.y) / 2 - 30;
    path.setAttribute("d", `M ${from.x} ${from.y} Q ${midX} ${midY} ${to.x} ${to.y}`);
    path.setAttribute("class", "route");
    path.setAttribute("stroke-width", String(Math.min(7, 1 + Math.log1p(trade.qty * trade.unit_tx_price) / 3)));
    const title = document.createElementNS("http://www.w3.org/2000/svg", "title");
    title.textContent = `${trade.seller} → ${trade.buyer}: ${trade.qty} ${trade.item}`;
    path.append(title);
    layer.append(path);
  });
}

function render() {
  if (!state.history) return;
  const snapshot = currentSnapshot();
  $("#round-label").value = state.round ? `${state.round} / ${state.history.rounds}` : "Start";
  $("#round-label").textContent = $("#round-label").value;
  status(`${state.history.name} · seed ${state.history.seed}`);
  renderPins(snapshot);
  renderCity(snapshot);
  renderEconomy(snapshot);
  renderRoutes(snapshot);
  const disabled = !snapshot;
  $("#prev").disabled = disabled || state.round <= 1;
  $("#start").disabled = state.round <= 1;
  $("#next").disabled = state.round >= state.history.rounds;
  $("#end").disabled = state.round >= state.history.rounds;
}

$("#run-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = $("#run-button");
  button.disabled = true;
  status("Running…");
  try {
    const response = await fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: $("#sim-name").value,
        rounds: Number($("#round-count").value),
        seed: Number($("#seed").value),
      }),
    });
    const body = await response.json();
    if (!response.ok) throw new Error(body.error || "Simulation failed.");
    installHistory(body.history);
    await loadRuns();
    status(`Saved ${body.saved}`);
  } catch (error) {
    status(error.message);
    button.disabled = false;
  }
});

$("#saved-runs").addEventListener("change", async (event) => {
  if (!event.target.value) return;
  status("Loading saved history…");
  try {
    const response = await fetch(`/api/history?path=${encodeURIComponent(event.target.value)}`);
    const body = await response.json();
    if (!response.ok) throw new Error(body.error || "Unable to load history.");
    installHistory(body.history);
    status(`Loaded ${body.saved}`);
  } catch (error) {
    status(error.message);
  }
});

$("#round-slider").addEventListener("input", (event) => {
  state.round = Number(event.target.value);
  render();
});
$("#start").addEventListener("click", () => { state.round = 1; $("#round-slider").value = "1"; render(); });
$("#prev").addEventListener("click", () => { state.round = Math.max(1, state.round - 1); $("#round-slider").value = String(state.round); render(); });
$("#next").addEventListener("click", () => { state.round = Math.min(state.history.rounds, state.round + 1); $("#round-slider").value = String(state.round); render(); });
$("#end").addEventListener("click", () => { state.round = state.history.rounds; $("#round-slider").value = String(state.round); render(); });
$("#close-city").addEventListener("click", () => { state.selectedCity = null; $("#city-panel").classList.add("hidden"); });
$("#toggle-economy").addEventListener("click", () => $("#economy-panel").classList.toggle("collapsed"));
$("#routes-toggle").addEventListener("click", (event) => {
  state.routes = !state.routes;
  event.currentTarget.textContent = `Trade routes: ${state.routes ? "on" : "off"}`;
  event.currentTarget.setAttribute("aria-pressed", String(state.routes));
  renderRoutes(currentSnapshot());
});
loadRuns().catch((error) => status(error.message));
