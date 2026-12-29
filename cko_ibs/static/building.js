// Gebäude-Seite: Gebäude › Etagen › Räume aus dem ETS-Projekt, Räume leuchten bei Busaktivität.
// Klick auf einen Raum öffnet die Raumansicht: erkannte Funktionen als einfache Visu, Abbild der Taster,
// Gruppenadressen und Geräte. Die Funktionserkennung kommt aus cko_ibs/functions.py.
(() => {
  const $ = (id) => document.getElementById(id);
  const esc = (value) => escapeHtml(value ?? "");
  const ROOM_TYPES = new Set(["Room", "Corridor", "Stairway", "DistributionBoard"]);
  const ICONS = [
    [/küche|kueche|kochen/i, "🍳"], [/bad|wc|dusche|toilette/i, "🛁"], [/schlaf|eltern/i, "🛏️"], [/wohn|lounge/i, "🛋️"],
    [/büro|buero|arbeit|office/i, "💻"], [/kind|gäste|gaeste|spiel/i, "🧸"], [/wasch|wäsche|waesche/i, "🧺"],
    [/technik|heiz|keller|lager|haustechnik/i, "⚙️"], [/garage|carport/i, "🚗"], [/flur|korridor|gang|diele|eingang|entrée/i, "🚪"],
    [/treppe/i, "🪜"], [/terrasse|garten|balkon|aussen|außen/i, "🌿"], [/fitness|sport|malen|hobby|gym/i, "🏋️"],
    [/essen|ess/i, "🍽️"], [/dach|estrich/i, "🏠"], [/verteil|schaltschrank/i, "🔌"], [/halle|werkstatt/i, "🏭"],
  ];
  const KIND_OPTIONS = [
    ["licht", "💡 Licht"], ["licht_dimmbar", "🔆 Licht gedimmt"], ["licht_farbe", "🌈 Licht Farbe"], ["licht_tw", "🌗 Tunable White"],
    ["steckdose", "🔌 Steckdose"], ["schalten", "⏻ Schaltkanal"], ["storen", "🪟 Storen / Jalousie"], ["rollladen", "🪟 Rollladen"],
    ["markise", "⛱️ Markise"], ["vorhang", "🪟 Vorhang"], ["heizung", "🔥 Heizung"], ["raumregler", "🌡️ Raumregler"],
    ["temperatur", "🌡️ Temperatur"], ["fenster", "🚪 Fenster-/Türkontakt"], ["praesenz", "🚶 Präsenz"], ["szene", "🎬 Szene"],
    ["wert", "# Wert"],
  ];
  const SHADING = new Set(["storen", "rollladen", "markise", "vorhang", "beschattung"]);
  const MEASURED = new Set(["raumregler", "heizung", "temperatur", "feuchte", "luftqualitaet", "helligkeit", "wind", "energie", "fenster", "praesenz", "wert"]);
  const SWITCHING = new Set(["licht", "licht_dimmbar", "licht_farbe", "licht_tw", "steckdose", "schalten"]);
  const OVERRIDE_STORE = "cko-ibs-function-kinds";

  const state = {
    layout: [], rooms: [], byGa: new Map(), selected: null, loaded: false, view: "house",
    functions: [], buttons: [], fnById: new Map(), fnByGa: new Map(), roomData: {}, project: "",
  };

  const iconFor = (room) => (ICONS.find(([pattern]) => pattern.test(`${room.name} ${room.usage}`)) || [null, "▢"])[1];
  const isRoom = (node) => ROOM_TYPES.has(node.type) || !node.children?.length;
  const flatRooms = (node) => (isRoom(node) ? [node] : node.children.flatMap(flatRooms));

  function floorsOf(building) {
    // Etagen von oben nach unten (Python sortiert UG/EG/OG/DG); Räume ohne Etage in eigener Reihe
    const floors = [];
    const loose = [];
    const walk = (node) => node.children.forEach((child) => {
      if (child.type === "Floor") floors.push(child);
      else if (isRoom(child)) loose.push(child);
      else walk(child);
    });
    walk(building);
    if (loose.length) floors.push({name: "Ohne Etage", type: "Floor", children: loose, synthetic: true});
    return floors;
  }

  // --- Korrekturen des Funktionstyps (pro Projekt auf diesem PC) -------------------------------
  const fnKey = (fn) => fn.group_addresses[0]?.address || fn.name;
  function loadOverrides() {
    try { return JSON.parse(localStorage.getItem(OVERRIDE_STORE) || "{}")[state.project] || {}; } catch { return {}; }
  }
  function saveOverride(fn, kind) {
    try {
      const all = JSON.parse(localStorage.getItem(OVERRIDE_STORE) || "{}");
      all[state.project] = {...(all[state.project] || {}), [fnKey(fn)]: kind};
      localStorage.setItem(OVERRIDE_STORE, JSON.stringify(all));
    } catch { /* ohne Speicher gilt die Korrektur bis zum Schliessen */ }
  }
  function applyKind(fn, kind, manual) {
    const option = KIND_OPTIONS.find(([key]) => key === kind);
    fn.kind = kind;
    if (option) { fn.icon = option[1].split(" ")[0]; fn.kind_label = option[1].split(" ").slice(1).join(" "); }
    if (manual) { fn.manual = true; fn.confidence = 100; }
  }

  // --- Funktionswerte ----------------------------------------------------------------------
  const gaOf = (fn, ...roles) => roles.map((role) => fn.group_addresses.find((ga) => ga.role === role)?.address).find(Boolean);
  const group = (address) => (address ? window.gmApi?.groups.get(address) : null);
  const valueOf = (address) => group(address)?.value;
  const text = (address) => { const g = group(address); return g && window.gmApi ? window.gmApi.valueText(g) : "–"; };

  function fnState(fn) {
    if (SWITCHING.has(fn.kind)) {
      const on = valueOf(gaOf(fn, "status", "schalten"));
      const level = valueOf(gaOf(fn, "wert_status", "wert"));
      const isOn = typeof on === "boolean" ? on : typeof level === "number" ? level > 0 : null;
      return {on: isOn, text: isOn === null ? "–" : isOn ? (typeof level === "number" ? `${Math.round(level)} %` : "Ein") : "Aus", level};
    }
    if (SHADING.has(fn.kind)) {
      const position = valueOf(gaOf(fn, "position_status", "position"));
      const move = valueOf(gaOf(fn, "auf_ab"));
      return {on: typeof position === "number" ? position > 0 : null,
        text: typeof position === "number" ? `${Math.round(position)} % zu` : typeof move === "boolean" ? (move ? "fährt ab ▼" : "fährt auf ▲") : "–", level: position};
    }
    if (fn.kind === "raumregler" || fn.kind === "heizung") {
      const parts = [];
      const actual = gaOf(fn, "istwert", "messwert");
      const setpoint = gaOf(fn, "sollwert");
      const output = gaOf(fn, "stellgroesse", "position", "wert");
      const mode = gaOf(fn, "betriebsart");
      if (actual && valueOf(actual) != null) parts.push(`Ist ${text(actual)}`);
      if (setpoint && valueOf(setpoint) != null) parts.push(`Soll ${text(setpoint)}`);
      if (output && valueOf(output) != null) parts.push(`Stell ${text(output)}`);
      if (mode && valueOf(mode) != null) parts.push(text(mode));
      fn.group_addresses.filter((ga) => ["feuchte", "co2", "helligkeit"].includes(ga.role) && valueOf(ga.address) != null)
        .forEach((ga) => parts.push(`${ga.role === "feuchte" ? "Feuchte" : ga.role === "co2" ? "CO₂" : "Hell"} ${text(ga.address)}`));
      return {on: null, text: parts.join(" · ") || "–"};
    }
    const first = fn.group_addresses[0]?.address;
    return {on: typeof valueOf(first) === "boolean" ? valueOf(first) : null, text: text(first)};
  }

  // --- Haus --------------------------------------------------------------------------------
  function roomSummary(room) {
    const data = state.roomData[room.space_id] || {functions: [], buttons: []};
    const kinds = new Map();
    data.functions.forEach((id) => { const fn = state.fnById.get(id); if (fn) kinds.set(fn.icon, (kinds.get(fn.icon) || 0) + 1); });
    return {count: data.functions.length, icons: [...kinds.entries()].slice(0, 5).map(([icon, n]) => `${icon}${n > 1 ? n : ""}`).join(" ")};
  }

  function renderHouse() {
    const root = $("building-root");
    if (!state.layout?.length) {
      root.innerHTML = `<div class="bd-empty"><span>🏠</span><strong>${state.loaded ? "Im Projekt ist keine Gebäudestruktur angelegt" : "Noch kein ETS-Projekt geladen"}</strong>
        <small>${state.loaded ? "In der ETS unter «Gebäude» Etagen und Räume anlegen und Geräte bzw. Funktionen zuordnen – dann erscheint hier das Haus mit Live-Aktivität je Raum. Alle anderen Funktionen sind davon nicht betroffen." : "Gebäude, Etagen und Räume stammen aus der ETS-Ansicht «Gebäude». Projekt in Schritt 1 laden."}</small>
        <button type="button" class="secondary" data-go-view="project">Zu Schritt 1: Projekt</button></div>`;
      return;
    }
    const roomTile = (room) => {
      const summary = roomSummary(room);
      return `<button type="button" class="bd-room" data-room="${room.id}" title="${esc(room.name)} – ${summary.count} Funktionen · ${room.devices.length} Geräte">
        <span class="bd-icon">${iconFor(room)}</span><strong>${esc(room.name)}</strong>
        <small>${summary.count ? `${summary.count} Funktionen` : `${room.devices.length} Geräte`}</small>
        <span class="bd-kinds">${esc(summary.icons)}</span>
        <em class="bd-last"></em><i class="bd-glow"></i></button>`;
    };
    const unassigned = state.functions.filter((fn) => !fn.room);
    const totals = state.functions.length
      ? `<div class="bd-summary"><span>✨ <b>${state.functions.length}</b> Funktionen erkannt · <b>${state.functions.length - unassigned.length}</b> mit Raum · <b>${state.functions.filter((fn) => fn.confidence < 60).length}</b> zu prüfen · <b>${state.buttons.length}</b> Taster</span>
          ${unassigned.length ? `<button type="button" class="secondary" data-room="unassigned">Zentral &amp; ohne Raum (${unassigned.length})</button>` : ""}
          <button type="button" class="secondary" data-export="csv">⬇ Funktionsliste (CSV)</button></div>`
      : "";
    root.innerHTML = `${totals}<div class="bd-layout"><div class="bd-houses">${state.layout.map(({building, floors}) => `
      <section class="bd-house"><div class="bd-roof"><span>${esc(building.name)}</span><small>${esc(building.type_label)}</small></div>
        <div class="bd-floors">${floors.map(({floor, rooms}) => `<div class="bd-floor"><div class="bd-floor-label"><strong>${esc(floor.name)}</strong><small>${floor.synthetic ? "" : "Etage"} · ${rooms.length} Räume</small></div>
          <div class="bd-rooms">${rooms.map(roomTile).join("") || '<span class="bd-none">keine Räume</span>'}</div></div>`).join("")}</div>
        <div class="bd-ground"></div></section>`).join("")}</div></div>`;
  }

  // --- Raumansicht ---------------------------------------------------------------------------
  function functionTile(fn) {
    const st = fnState(fn);
    const confidence = fn.manual ? "" : fn.confidence < 60 ? '<span class="bd-badge warn" title="Bitte prüfen">prüfen</span>'
      : fn.confidence < 80 ? '<span class="bd-badge" title="wahrscheinlich">~</span>' : "";
    const level = gaOf(fn, "wert");
    const position = gaOf(fn, "position");
    let controls = "";
    if (SWITCHING.has(fn.kind) && gaOf(fn, "schalten")) {
      controls = `<button type="button" class="bd-act" data-act="toggle">${st.on ? "Aus" : "Ein"}</button>`;
    }
    if (fn.kind.startsWith("licht") && level) {
      controls += `<input class="bd-slider" type="range" min="0" max="100" step="1" value="${typeof st.level === "number" ? Math.round(st.level) : 0}" data-act="level" aria-label="Helligkeit" />`;
    }
    if (SHADING.has(fn.kind)) {
      controls = `${gaOf(fn, "auf_ab") ? '<button type="button" class="bd-act" data-act="up" title="Auf">▲</button>' : ""}
        ${gaOf(fn, "stopp") ? '<button type="button" class="bd-act" data-act="stop" title="Stopp">■</button>' : ""}
        ${gaOf(fn, "auf_ab") ? '<button type="button" class="bd-act" data-act="down" title="Ab">▼</button>' : ""}
        ${position ? `<input class="bd-slider" type="range" min="0" max="100" step="1" value="${typeof st.level === "number" ? Math.round(st.level) : 0}" data-act="position" aria-label="Position" />` : ""}`;
    }
    if (fn.kind === "szene" && fn.group_addresses[0]) controls = '<button type="button" class="bd-act" data-act="open">Szene …</button>';
    if (MEASURED.has(fn.kind)) controls += '<button type="button" class="bd-act" data-act="read" title="Aktuelle Werte am Bus abfragen">↻ Lesen</button>';
    const visualClass = SHADING.has(fn.kind) ? "shade" : fn.kind.startsWith("licht") ? "light" : "";
    const shadeFill = SHADING.has(fn.kind) && typeof st.level === "number" ? `style="--shade:${Math.round(st.level)}%"` : "";
    return `<article class="bd-fn ${st.on ? "on" : ""} ${visualClass}" data-fn="${fn.id}" ${shadeFill}>
      <header><span class="bd-fn-icon">${fn.icon}</span><div><strong>${esc(fn.name)}</strong><small>${esc(fn.kind_label)}${fn.central ? " · zentral" : fn.source === "gruppe" ? ` · Gruppe (${fn.channels})` : ""}</small></div>${confidence}
        <button type="button" class="bd-more" data-act="details" title="Details, Typ ändern">⋯</button></header>
      <div class="bd-fn-state">${esc(st.text)}</div>
      ${controls ? `<div class="bd-fn-controls">${controls}</div>` : ""}</article>`;
  }

  const paramRank = (p) => {
    const text = `${p.name}`.toLowerCase();
    if (/szene/.test(text)) return 0;
    if (/funktion|verwendung/.test(text) && !/led/.test(text)) return 1;
    if (/wert|lang/.test(text) && !/led|helligkeit/.test(text)) return 2;
    return /led|farbe|helligkeit/.test(text) ? 9 : 5;
  };

  function buttonPlate(button) {
    const sides = ["links", "rechts", "oben", "unten"];
    const rows = new Map();
    button.keys.forEach((key) => {
      const rowKey = key.number ?? key.label;
      if (!rows.has(rowKey)) rows.set(rowKey, []);
      rows.get(rowKey).push(key);
    });
    const keyCell = (key) => {
      const action = key.actions.find((a) => a.function) || key.actions[0];
      const fn = action?.function ? state.fnById.get(action.function) : null;
      const st = fn ? fnState(fn) : null;
      const missing = key.actions.filter((a) => a.no_actuator);
      const broken = missing.length > 0;
      const brokenText = missing.map((a) => `${(a.action || "Befehl").split(",")[0]} ${a.address}`).join(", ");
      const params = key.parameters || [];
      // die aussagekräftigsten Parameter sichtbar (Szene, Wert, Funktion, langer Druck), alle im Tooltip
      const important = [...params].sort((a, b) => paramRank(a) - paramRank(b)).slice(0, 4);
      const title = [...key.actions.map((a) => `${a.action || "senden"} → ${a.address} ${a.ga_name}${a.no_actuator ? " (kein Empfänger verknüpft)" : ""}`),
        ...(params.length ? ["", "Parameter:", ...params.map((p) => `${p.name}: ${p.value}`)] : [])].join("\n");
      return `<button type="button" class="bd-key ${st?.on ? "on" : ""} ${broken ? "broken" : ""}" data-key-fn="${fn?.id || ""}" data-key-ga="${esc(action?.address || "")}" title="${esc(title)}">
        <small>${esc(key.side ? `${key.label} ${key.side}`.replace(/,.*$/, "") : key.label)}</small>
        <b>${fn ? `${fn.icon} ` : ""}${esc(action?.label || "–")}</b>
        <em>${broken ? `⚠ kein Empfänger: ${esc(brokenText)}` : esc(action?.action || "")}</em>
        ${important.length ? `<span class="bd-key-params">${important.map((p) => `${esc(p.name)}: <b>${esc(p.value)}</b>`).join("<br/>")}</span>` : ""}</button>`;
    };
    const rowsHtml = [...rows.values()].map((keys) => {
      keys.sort((a, b) => sides.indexOf(a.side) - sides.indexOf(b.side));
      return `<div class="bd-key-row cols-${Math.min(keys.length, 2)}">${keys.map(keyCell).join("")}</div>`;
    }).join("");
    const deviceParams = button.parameters || [];
    return `<div class="bd-plate"><div class="bd-plate-head"><b>${esc(button.name)}</b><small>${esc(button.address)}</small></div>
      <div class="bd-plate-face">${rowsHtml}</div>
      ${deviceParams.length ? `<details class="bd-plate-params"><summary>Geräteparameter (${deviceParams.length})</summary>${deviceParams.map((p) => `<div><span>${esc(p.name)}</span><b>${esc(p.value)}</b></div>`).join("")}</details>` : ""}</div>`;
  }

  function roomData(id) {
    if (id === "unassigned") {
      return {room: {name: "Zentral & ohne Raum", usage: "Funktionen ohne erkennbaren Raum", devices: [], group_addresses: [], floor: null, building: null},
        functions: state.functions.filter((fn) => !fn.room), buttons: []};
    }
    const room = state.rooms.find((item) => item.id === id);
    if (!room) return null;
    const data = state.roomData[room.space_id] || {functions: [], buttons: []};
    return {room, functions: data.functions.map((fid) => state.fnById.get(fid)).filter(Boolean),
      buttons: data.buttons.map((bid) => state.buttons.find((b) => b.id === bid)).filter(Boolean)};
  }

  function renderRoom(id) {
    const data = roomData(id);
    if (!data) { state.view = "house"; renderHouse(); return; }
    const {room, functions, buttons} = data;
    const order = (fn) => (fn.kind.startsWith("licht") ? 0 : SHADING.has(fn.kind) ? 1 : fn.kind === "steckdose" || fn.kind === "schalten" ? 2 : fn.kind === "raumregler" || fn.kind === "heizung" ? 3 : 4);
    const sorted = [...functions].sort((a, b) => order(a) - order(b) || a.name.localeCompare(b.name, "de-CH"));
    const api = window.gmApi;
    const gaRow = (address) => {
      const g = api?.groups.get(address);
      return `<button type="button" class="bd-ga" data-ga="${esc(address)}"><span>${esc(address)}</span><b>${esc(g?.name || "")}</b><em>${g ? esc(api.valueText(g)) : "–"}</em></button>`;
    };
    const used = new Set(functions.flatMap((fn) => fn.group_addresses.map((ga) => ga.address)));
    const other = (room.group_addresses || []).filter((address) => !used.has(address));
    const sendHint = api?.sendModeEnabled?.() ? "" : '<p class="bd-hint">Bedienen fragt einmal nach der Sende-Freigabe (30 Minuten). «Status lesen» braucht die Freigabe ebenfalls.</p>';
    $("building-root").innerHTML = `<div class="bd-room-view" data-view-room="${esc(id)}">
      <div class="bd-room-bar"><button type="button" class="secondary" data-act="back">← Haus</button>
        <span class="bd-icon">${iconFor(room)}</span><div><small>${esc(room.building?.name || "")}${room.floor ? ` › ${esc(room.floor.name)}` : ""}</small><h2>${esc(room.name)}</h2></div>
        <div class="bd-room-actions"><button type="button" class="secondary" data-act="read-all">↻ Status lesen</button></div></div>
      ${sendHint}
      <div class="bd-room-grid">
        <section><h3>Funktionen (${functions.length})</h3>
          ${sorted.length ? `<div class="bd-fns">${sorted.map(functionTile).join("")}</div>` : '<p class="bd-hint">Keine Funktionen erkannt. Gruppenadressen und Geräte stehen unten.</p>'}</section>
        ${buttons.length ? `<section><h3>Taster (${buttons.length})</h3><div class="bd-plates">${buttons.map(buttonPlate).join("")}</div>
          <p class="bd-hint">Taste anklicken = dieselbe Funktion bedienen. ⚠ = Taster sendet, aber kein Gerät empfängt diese Gruppenadresse.</p></section>` : ""}
      </div>
      ${other.length ? `<details class="bd-more-box"><summary>Weitere Gruppenadressen der Geräte (${other.length})</summary>${other.slice(0, 120).map(gaRow).join("")}</details>` : ""}
      ${room.devices?.length ? `<details class="bd-more-box"><summary>Geräte im Raum (${room.devices.length})</summary>${room.devices.map((device) => `<div class="bd-device"><span>${esc(device.address)}</span>${esc(device.name)}</div>`).join("")}</details>` : ""}
      <dialog id="bd-fn-dialog" class="bd-fn-dialog"></dialog></div>`;
  }

  function openDetails(fn) {
    const dialog = $("bd-fn-dialog");
    if (!dialog) return;
    const api = window.gmApi;
    dialog.dataset.fn = fn.id;
    dialog.innerHTML = `<form method="dialog"><header><span class="bd-fn-icon">${fn.icon}</span><div><strong>${esc(fn.name)}</strong>
        <small>${esc(fn.kind_label)} · Sicherheit ${fn.confidence} %${fn.manual ? " (von Hand)" : ""}</small></div><button class="bd-more" value="close" title="Schliessen">✕</button></header>
      <p class="bd-hint">Erkannt: ${esc((fn.reasons || []).join(" · "))}<br/>Raum: ${esc(fn.room_reason || "–")}${fn.device ? `<br/>Aktor: ${esc(fn.device.address)} ${esc(fn.device.name)} · ${esc(fn.device.channel)}` : ""}</p>
      <label class="bd-kind">Typ<select id="bd-kind-select">${KIND_OPTIONS.map(([key, label]) => `<option value="${key}"${key === fn.kind ? " selected" : ""}>${label}</option>`).join("")}</select></label>
      <h3>Gruppenadressen</h3>${fn.group_addresses.map((ga) => {
        const g = api?.groups.get(ga.address);
        return `<button type="button" class="bd-ga" data-ga="${esc(ga.address)}"><span>${esc(ga.address)}</span><b>${esc(ga.role_label)} · ${esc(ga.name)}</b><em>${g ? esc(api.valueText(g)) : "–"}</em></button>`;
      }).join("")}
      <p class="bd-hint">Gruppenadresse anklicken, um sie einzeln zu bedienen.</p></form>`;
    if (!dialog.open) dialog.showModal();
  }

  // --- Bedienen ------------------------------------------------------------------------------
  async function act(fn, action, value) {
    const api = window.gmApi;
    if (!api) return;
    const label = `Raum-Visu: ${fn.name}`;
    try {
      if (action === "toggle") {
        const st = fnState(fn);
        await api.writeValue(gaOf(fn, "schalten"), !st.on, label);
      } else if (action === "level") await api.writeValue(gaOf(fn, "wert"), Number(value), label);
      else if (action === "position") await api.writeValue(gaOf(fn, "position"), Number(value), label);
      else if (action === "up") await api.writeValue(gaOf(fn, "auf_ab"), false, label);
      else if (action === "down") await api.writeValue(gaOf(fn, "auf_ab"), true, label);
      else if (action === "stop") await api.writeValue(gaOf(fn, "stopp"), false, label);
      else if (action === "open") api.openControl(fn.group_addresses[0].address);
      else if (action === "read") await readAll([fn]);
    } catch (error) { window.alert(error.message); }
  }

  async function readAll(functions) {
    const api = window.gmApi;
    if (!api) return;
    if (!(await api.ensureSendMode())) return; // einmal fragen, nicht pro Adresse
    const addresses = functions.flatMap((fn) => {
      const readable = fn.group_addresses.filter((ga) => group(ga.address)?.readable === true); // L-Flag im ETS-Projekt
      if (readable.length) return readable.map((ga) => ga.address);
      const status = fn.group_addresses.filter((ga) => /status|istwert|messwert|sollwert|feuchte|co2|helligkeit/.test(ga.role));
      return (status.length ? status : fn.group_addresses.slice(0, 1)).map((ga) => ga.address);
    });
    for (const address of [...new Set(addresses)]) {
      try { await api.readValue(address); } catch { /* einzelne Fehler überspringen */ }
      await new Promise((resolve) => setTimeout(resolve, 60)); // Bus nicht fluten
    }
  }

  function exportCsv() {
    const roomName = new Map(state.rooms.map((room) => [room.space_id, room]));
    const rows = [["Etage", "Raum", "Funktion", "Typ", "Sicherheit", "Quelle", "Gruppenadressen (Rolle=GA)"]];
    state.functions.forEach((fn) => {
      const room = roomName.get(fn.room);
      rows.push([room?.floor?.name || "", room?.name || "", fn.name, fn.kind_label, `${fn.confidence}`, fn.source,
        fn.group_addresses.map((ga) => `${ga.role_label}=${ga.address}`).join(" | ")]);
    });
    const csv = rows.map((row) => row.map((cell) => `"${String(cell).replaceAll('"', '""')}"`).join(";")).join("\r\n");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([`﻿${csv}`], {type: "text/csv;charset=utf-8"}));
    link.download = `${state.project || "Projekt"} – Funktionen.csv`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 2000);
  }

  // --- Projekt laden -------------------------------------------------------------------------
  function index(project) {
    state.loaded = true;
    state.project = project.name || "";
    state.rooms = [];
    state.byGa = new Map();
    const detected = project.detected || {functions: [], buttons: [], rooms: {}};
    state.functions = detected.functions || [];
    state.buttons = detected.buttons || [];
    state.roomData = detected.rooms || {};
    state.fnById = new Map(state.functions.map((fn) => [fn.id, fn]));
    state.fnByGa = new Map();
    const overrides = loadOverrides();
    state.functions.forEach((fn) => {
      if (overrides[fnKey(fn)]) applyKind(fn, overrides[fnKey(fn)], true);
      fn.group_addresses.forEach((ga) => { if (!state.fnByGa.has(ga.address)) state.fnByGa.set(ga.address, []); state.fnByGa.get(ga.address).push(fn); });
    });
    state.layout = (project.buildings || []).map((building) => {
      let floors = floorsOf(building);
      if (!floors.length) floors = [{name: "Räume", type: "Floor", children: building.children, synthetic: true}];
      return {building, floors: floors.map((floor) => ({floor, rooms: (floor.children || []).flatMap(flatRooms).map((node) => {
        const room = {...node, floor: floor.synthetic ? null : floor, building, id: `r${state.rooms.length}`};
        state.rooms.push(room);
        return room;
      })}))};
    });
    state.rooms.forEach((room) => {
      const fnAddresses = (state.roomData[room.space_id]?.functions || []).flatMap((fid) => state.fnById.get(fid)?.group_addresses.map((ga) => ga.address) || []);
      [...room.group_addresses, ...fnAddresses].forEach((address) => {
        if (!state.byGa.has(address)) state.byGa.set(address, []);
        if (!state.byGa.get(address).includes(room)) state.byGa.get(address).push(room);
      });
    });
    state.selected = null;
    state.view = "house";
    renderHouse();
  }

  // --- Ereignisse ----------------------------------------------------------------------------
  $("building-root").addEventListener("click", (event) => {
    const target = event.target;
    if (target.closest("[data-export]")) { exportCsv(); return; }
    const tile = target.closest(".bd-room, [data-room]");
    if (tile && state.view === "house") { state.view = tile.dataset.room; renderRoom(state.view); window.scrollTo({top: 0}); return; }
    const button = target.closest("[data-act]");
    if (button?.dataset.act === "back") { state.view = "house"; renderHouse(); return; }
    if (button?.dataset.act === "read-all") { readAll(roomData(state.view)?.functions || []); return; }
    const fnElement = target.closest("[data-fn]");
    const fn = fnElement ? state.fnById.get(fnElement.dataset.fn) : null;
    if (button && fn && button.tagName === "BUTTON") {
      if (button.dataset.act === "details") openDetails(fn);
      else act(fn, button.dataset.act);
      return;
    }
    const key = target.closest(".bd-key");
    if (key) {
      const keyFn = state.fnById.get(key.dataset.keyFn);
      if (keyFn && SWITCHING.has(keyFn.kind) && gaOf(keyFn, "schalten")) act(keyFn, "toggle");
      else if (key.dataset.keyGa && window.gmApi?.groups.has(key.dataset.keyGa)) window.gmApi.openControl(key.dataset.keyGa);
      return;
    }
    const ga = target.closest(".bd-ga");
    if (ga && window.gmApi?.groups.has(ga.dataset.ga)) {
      $("bd-fn-dialog")?.open && $("bd-fn-dialog").close();
      window.gmApi.openControl(ga.dataset.ga);
    }
  });
  $("building-root").addEventListener("change", (event) => {
    const slider = event.target.closest(".bd-slider");
    if (slider) {
      const fn = state.fnById.get(slider.closest("[data-fn]")?.dataset.fn);
      if (fn) act(fn, slider.dataset.act, slider.value);
      return;
    }
    if (event.target.id === "bd-kind-select") {
      const fn = state.fnById.get($("bd-fn-dialog").dataset.fn);
      if (!fn) return;
      applyKind(fn, event.target.value, true);
      saveOverride(fn, event.target.value);
      $("bd-fn-dialog").close();
      renderRoom(state.view);
    }
  });

  function refreshRoomTiles(address) {
    if (state.view === "house") return;
    (state.fnByGa.get(address) || []).forEach((fn) => {
      const element = document.querySelector(`.bd-fn[data-fn="${fn.id}"]`);
      if (element) element.outerHTML = functionTile(fn);
      document.querySelectorAll(`.bd-key[data-key-fn="${fn.id}"]`).forEach((key) => key.classList.toggle("on", Boolean(fnState(fn).on)));
    });
  }

  window.addEventListener("knx-project", (event) => index(event.detail || {}));
  window.addEventListener("knx-telegram", (event) => {
    const item = event.detail;
    // Der Gruppenmonitor übernimmt den Wert im selben Ereignis – danach die Raumansicht nachführen
    setTimeout(() => refreshRoomTiles(item.destination), 0);
    if (!$("bd-live")?.checked || state.view !== "house") return;
    const rooms = state.byGa.get(item.destination);
    if (!rooms) return;
    const g = window.gmApi?.groups.get(item.destination);
    rooms.forEach((room) => {
      const tile = document.querySelector(`.bd-room[data-room="${room.id}"]`);
      if (!tile) return;
      tile.classList.remove("pulse");
      void tile.offsetWidth;
      tile.classList.add("pulse", "active");
      clearTimeout(room.timer);
      room.timer = setTimeout(() => tile.classList.remove("active"), 8000);
      const last = tile.querySelector(".bd-last");
      const fnName = state.fnByGa.get(item.destination)?.[0]?.name;
      if (last && item.service !== "GroupValueRead") last.textContent = `${fnName || g?.name || item.destination}: ${g ? window.gmApi.valueText(g) : item.value || ""}`;
    });
  });
  renderHouse();
})();
