"""Funktionserkennung aus dem ETS-Projekt – ohne Namenskonvention.

Aus Verknüpfungen, Datentypen, Flags und Geräten wird erkannt, was eine Gruppenadresse schaltet
(Licht geschaltet/gedimmt, Steckdose, Storen, Rollladen, Markise, Heizung, Messwerte …), welche
Adressen zusammen eine Funktion bilden (Schalten + Status + Dimmen + Wert) und in welchem Raum sie
liegt. Vom Namen wird nur die im Raum eindeutige Bezeichnung gebraucht.

Reihenfolge:
1. ETS6-Funktionen (Gebäude › Raum › Funktion) – Raum, Name und Typ stehen direkt im Projekt.
2. Aktorkanäle – alle Objekte eines Kanals (z. B. «Ausgang C») bilden eine Funktion. Zentral-GAs,
   die an vielen Kanälen hängen, gehören zu keiner einzelnen Funktion.
3. Sensorwerte ohne Aktor (Temperatur, Präsenz, Fensterkontakt …) vom Gerät im Raum.

Den Raum liefert der Taster/Sensor im Raum, der dieselbe GA sendet (Aktoren sitzen im Verteiler),
ersatzweise Raumnummer/-name in den GA-Namen.

Ausserdem: Abbild der Taster je Raum – welche Taste welche Funktion bedient.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Any

# --- Funktionstypen ------------------------------------------------------------------------

KINDS: dict[str, tuple[str, str]] = {
    "licht": ("Licht", "💡"),
    "licht_dimmbar": ("Licht gedimmt", "🔆"),
    "licht_farbe": ("Licht Farbe", "🌈"),
    "licht_tw": ("Licht Tunable White", "🌗"),
    "steckdose": ("Steckdose", "🔌"),
    "schalten": ("Schaltkanal", "⏻"),
    "storen": ("Storen / Jalousie", "🪟"),
    "rollladen": ("Rollladen", "🪟"),
    "markise": ("Markise", "⛱️"),
    "vorhang": ("Vorhang", "🪟"),
    "beschattung": ("Beschattung", "🪟"),
    "heizung": ("Heizung", "🔥"),
    "raumregler": ("Raumregler", "🌡️"),
    "temperatur": ("Temperatur", "🌡️"),
    "helligkeit": ("Helligkeit", "☀️"),
    "feuchte": ("Feuchte", "💧"),
    "luftqualitaet": ("Luftqualität", "🍃"),
    "wind": ("Wind", "🌬️"),
    "fenster": ("Fenster-/Türkontakt", "🚪"),
    "praesenz": ("Präsenz", "🚶"),
    "szene": ("Szene", "🎬"),
    "energie": ("Energie / Zähler", "⚡"),
    "wert": ("Wert", "#"),
}

# ETS-Funktionstypen (Id aus knx_master.xml oder übersetzter Text)
ETS_TYPES = {
    "FT-1": "licht", "FT-2": "licht_dimmbar", "FT-6": "licht_dimmbar", "FT-3": "beschattung", "FT-7": "beschattung",
    "FT-4": "heizung", "FT-5": "heizung", "FT-8": "heizung", "FT-9": "heizung",
}
ETS_TYPE_TEXT = [
    (r"dimm", "licht_dimmbar"), (r"licht|light", "licht"), (r"sonnenschutz|sun ?protection|beschattung|jalousie", "beschattung"),
    (r"heiz|heating", "heizung"),
]

# --- Rollen einer Gruppenadresse in der Funktion -------------------------------------------

ROLE_LABELS = {
    "schalten": "Schalten", "status": "Status", "dimmen": "Dimmen", "wert": "Wert", "wert_status": "Wert Status",
    "auf_ab": "Auf/Ab", "stopp": "Stopp/Schritt", "position": "Position", "position_status": "Position Status",
    "lamelle": "Lamelle", "lamelle_status": "Lamelle Status", "farbe": "Farbe", "farbe_status": "Farbe Status",
    "farbtemperatur": "Farbtemperatur", "istwert": "Istwert", "sollwert": "Sollwert", "stellgroesse": "Stellgrösse",
    "betriebsart": "Betriebsart", "messwert": "Messwert", "szene": "Szene", "sperre": "Sperre", "alarm": "Alarm",
    "feuchte": "Feuchte", "co2": "CO₂ / Luftqualität", "helligkeit": "Helligkeit",
    "anderes": "Weitere",
}

ACTUATOR_DEVICE = re.compile(
    r"aktor|actuator|dimmer|dali|jalousie|rollladen|rolladen|storen|blind|shutter|schaltausgang|heizungs|"
    r"stellantrieb|ventilantrieb|valve|switch ?act|lichtsteuer|gateway", re.IGNORECASE)
SENSOR_DEVICE = re.compile(
    r"taster|tastsensor|push ?button|bedien|binär|binaer|binary|präsenz|praesenz|presence|bewegung|motion|pir|"
    r"melder|wetter|weather|sensor|raumregler|thermostat|display|touch|panel|schnittstelle|tasterschnitt|"
    r"universal|edizio|light ?switch|raumcontroller|room ?controller", re.IGNORECASE)

LIGHT_WORDS = re.compile(r"(?:^|[\s_|/+-])(?:le|ld|li)(?:[\s_|+]|$)|licht|light|leucht|lampe|spot|downlight|led|"
                         r"beleucht|deckenl|wandl|pendel|stehl|band|strahler|ambient|lüster|luester", re.IGNORECASE)
SOCKET_WORDS = re.compile(r"(?:^|[\s_|/+-])(?:st|sd|stk)(?:[\s_|+]|$)|steckdose|socket|outlet", re.IGNORECASE)
SHADE_WORDS = re.compile(r"(?:^|[\s_|/-])(?:ja|jal)(?:[\s_|]|$)|jalousie|storen|store\b|raff|lamelle|behang|blind", re.IGNORECASE)
ROLLER_WORDS = re.compile(r"rollladen|rolladen|rollo|shutter|rolltor", re.IGNORECASE)
AWNING_WORDS = re.compile(r"markise|awning|sonnensegel", re.IGNORECASE)
CURTAIN_WORDS = re.compile(r"vorhang|gardine|curtain", re.IGNORECASE)
HEAT_WORDS = re.compile(r"(?:^|[\s_|/-])(?:hlk|hz)(?:[\s_|]|$)|heiz|stellgr|ventil|valve|heating|fussboden|radiator", re.IGNORECASE)
ROOM_CONTROLLER = re.compile(r"\brth\b|raumregler|raumtemperaturregler|thermostat|raumbedien|room ?controller|"
                             r"temperaturregler|raumcontroller|klimaregler", re.IGNORECASE)
HVAC_TEXT = re.compile(r"temperatur|sollwert|istwert|betriebsart|stellgr|heiz|kühl|kuehl|komfort|nacht|frost|hvac", re.IGNORECASE)
STATUS_WORDS = re.compile(r"status|rückmeld|rueckmeld|\brm\b|feedback|zustand|_st\b|meldung", re.IGNORECASE)

# Rollen-/Befehlswörter, die im Anzeigenamen nichts verloren haben
NAME_NOISE = re.compile(
    r"\b(?:status|rückmeldung|rueckmeldung|rm|feedback|e/a|ea|ein/aus|on/off|s-ea|s-wer|s-hoeh|wert|value|dimm|dimmen|"
    r"dim|helligkeit(?:swert)?|position|pos|lamelle[n]?|lamellen|slat|step|stop|stopp|schritt|move|fahr|fahren|auf/ab|"
    r"auf / ab|auf-ab|wink|hoehe|höhe|schalten|switch|istwert|sollwert|basissollwert|betriebsart|"
    r"betriebsartvorwahl|aktuelle|aktuell|wer|ab|auf|e|a|ein|aus)\b", re.IGNORECASE)
PREFIX_NOISE = re.compile(r"^(?:le|ld|li|st|sd|ja|jal|hlk|hz|lü|lue|ma|mm|al|ld)\b[\s_|+-]*", re.IGNORECASE)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "").replace("_", " ").replace("|", " ")).strip()


def _dpt_of(main: Any, sub: Any) -> str | None:
    if main is None:
        return None
    return f"{int(main)}.{int(sub):03d}" if sub is not None else str(int(main))


def _ga_dpt(group_address: dict[str, Any], objects: list[dict[str, Any]]) -> str | None:
    dpt = group_address.get("dpt")
    if isinstance(dpt, dict) and dpt.get("main") is not None:
        found = _dpt_of(dpt.get("main"), dpt.get("sub"))
        if found and "." in found:
            return found
    candidates = [_dpt_of(d.get("main"), d.get("sub")) for obj in objects for d in (obj.get("dpts") or [])]
    detailed = [c for c in candidates if c and "." in c]
    if detailed:
        return Counter(detailed).most_common(1)[0][0]
    if isinstance(dpt, dict) and dpt.get("main") is not None:
        return str(int(dpt["main"]))
    return next((c for c in candidates if c), None)


def _size_bits(objects: list[dict[str, Any]], dpt: str | None) -> int | None:
    main = int(dpt.split(".")[0]) if dpt else None
    if main in (1, 2):
        return 1
    if main == 3:
        return 4
    if main in (5, 6, 17, 18, 20):
        return 8
    for obj in objects:
        size = str(obj.get("object_size") or "").lower()
        match = re.match(r"(\d+)\s*(bit|byte)", size)
        if match:
            return int(match.group(1)) * (8 if match.group(2) == "byte" else 1)
    return None


# --- Projektindex ---------------------------------------------------------------------------


class _Index:
    """Schneller Zugriff auf GAs, Objekte, Geräte und Räume."""

    def __init__(self, project: dict[str, Any]) -> None:
        self.gas: dict[str, dict[str, Any]] = project.get("group_addresses") or {}
        self.objects: dict[str, dict[str, Any]] = project.get("communication_objects") or {}
        self.devices: dict[str, dict[str, Any]] = project.get("devices") or {}
        self.functions: dict[str, dict[str, Any]] = project.get("functions") or {}
        self.ranges: dict[str, str] = {}
        self._walk_ranges(project.get("group_ranges") or {})

        # Räume (ohne Verteiler) und der Raum jedes Geräts
        self.rooms: dict[str, dict[str, Any]] = {}
        self.device_room: dict[str, str] = {}
        self.board_devices: set[str] = set()
        for space in (project.get("locations") or {}).values():
            self._walk_space(space, None, None)

        self.ga_objects: dict[str, list[str]] = defaultdict(list)
        for object_id, obj in self.objects.items():
            for address in obj.get("group_address_links") or []:
                self.ga_objects[str(address)].append(object_id)
        self.device_class = {address: self._classify_device(device) for address, device in self.devices.items()}
        # «Taste 1: {{0}}» – Platzhalter mit dem Textparameter füllen («Zusätzlicher Name» = «I»), wie die ETS
        for obj in self.objects.values():
            for key in ("text", "name", "function_text"):
                if "{{" in str(obj.get(key) or ""):
                    value = str((obj.get("text_parameter") or {}).get("value") or "")
                    filled = re.sub(r"\{\{0(?::[^}]*)?\}\}", value, str(obj[key]))
                    obj[key] = re.sub(r"\s+", " ", filled).strip(" :")

    def _walk_ranges(self, ranges: dict[str, Any], prefix: str = "") -> None:
        for key, item in ranges.items():
            self.ranges[str(key)] = str(item.get("name") or "")
            self._walk_ranges(item.get("group_ranges") or {})

    def _walk_space(self, space: dict[str, Any], floor: str | None, room: str | None) -> None:
        space_type = str(space.get("type") or "")
        identifier = str(space.get("identifier") or id(space))
        name = str(space.get("name") or "")
        if space_type == "Floor":
            floor = name
        is_room = space_type in ("Room", "Corridor", "Stairway") or (
            space_type not in ("Building", "BuildingPart", "Floor", "DistributionBoard") and not space.get("spaces"))
        if space_type == "DistributionBoard":
            self.board_devices.update(str(device) for device in space.get("devices") or [])
        elif is_room:
            room = identifier
            number = str(space.get("number") or "")
            self.rooms[identifier] = {"id": identifier, "name": name, "number": number, "floor": floor}
        for device in space.get("devices") or []:
            if space_type != "DistributionBoard" and room:
                self.device_room.setdefault(str(device), room)
        for child in (space.get("spaces") or {}).values():
            self._walk_space(child, floor, room)

    @staticmethod
    def _classify_device(device: dict[str, Any]) -> str:
        text = f"{device.get('name') or ''} {device.get('hardware_name') or ''} {device.get('description') or ''}"
        if SENSOR_DEVICE.search(text) and not re.search(r"aktor|actuator|dimmer", text, re.IGNORECASE):
            return "sensor"
        if ACTUATOR_DEVICE.search(text):
            return "actuator"
        return "unknown"

    def object_side(self, obj: dict[str, Any]) -> str:
        """«actuator» (empfängt Befehl / meldet Status), «sensor» (sendet Befehl/Messwert) oder «unknown»."""
        device_class = self.device_class.get(str(obj.get("device_address")), "unknown")
        if device_class != "unknown":
            return device_class
        flags = obj.get("flags") or {}
        if flags.get("write") and not flags.get("transmit"):
            return "actuator"
        if flags.get("transmit") and flags.get("read") and not flags.get("write"):
            mains = {d.get("main") for d in obj.get("dpts") or []}
            text = f"{obj.get('function_text') or ''} {obj.get('text') or ''}"
            if mains & {9, 12, 13, 14} or re.search(r"temperatur|feucht|co2|lux|helligkeit|wind|messwert", text, re.IGNORECASE):
                return "sensor"  # Messwert eines unbekannten Geräts, kein Aktorstatus
            return "actuator"  # Statusobjekt
        if flags.get("transmit"):
            return "sensor"
        return "unknown"

    def channel_key(self, obj: dict[str, Any]) -> tuple[str, str]:
        """(Kanal-Schlüssel, Kanalname) eines Objekts – Kanal aus der ETS, sonst Objekttext («Ausgang C»)."""
        device = self.devices.get(str(obj.get("device_address"))) or {}
        channel = obj.get("channel")
        if channel and channel in (device.get("channels") or {}):
            name = str(device["channels"][channel].get("name") or channel)
            return f"ch:{channel}", name
        text = str(obj.get("text") or obj.get("name") or "").strip()
        # «Taste 1, links» → Kanal «Taste 1»; «Ausgang C» bleibt
        base = re.split(r",|\s-\s|:", text)[0].strip() or f"Objekt {obj.get('number')}"
        return f"tx:{base.lower()}", base


# --- Rollen -------------------------------------------------------------------------------


def _role(dpt: str | None, bits: int | None, texts: str, status: bool, shading: bool) -> str:
    main = int(dpt.split(".")[0]) if dpt else None
    sub = int(dpt.split(".")[1]) if dpt and "." in dpt else None
    t = texts.lower()
    suffix = "_status" if status else ""
    if shading and (bits == 1 or main == 1) and not status:
        if re.search(r"stop|step|schritt|lamellenverst|kurzzeit", t):
            return "stopp"
        if re.search(r"auf.?ab|auf / ab|fahren|move|up.?down|langzeit", t):
            return "auf_ab"
    if main == 1 and sub == 8:
        return "auf_ab"
    if main == 1 and sub == 7:
        return "stopp"
    if main == 3:
        return "dimmen"
    if main in (232, 251) or "farbe" in t or "rgb" in t:
        return "farbe" + suffix
    if main == 7 and sub == 600 or "farbtemp" in t:
        return "farbtemperatur"
    if main == 20:
        return "betriebsart"
    if re.search(r"szene|scene", t) and main in (None, 5, 17, 18) and bits in (None, 8):
        return "szene"  # «8-Bit-Szene» ohne DPT oder als Zähler 5.010 geführt
    if main == 17 or main == 18:
        return "szene"
    measured = main in (9, 12, 13, 14) or (bits or 0) >= 16
    if measured and (main == 9 and sub == 7 or re.search(r"feucht|humid|% ?rf|g/m", t)):
        return "feuchte"  # relative (9.007) und absolute Feuchte (g/m³)
    if measured and (main == 9 and sub == 8 or re.search(r"co2|co₂|luftqual|ppm", t)):
        return "co2"
    if measured and (main == 9 and sub == 4 or re.search(r"\blux\b|helligkeit", t)):
        return "helligkeit"
    if main == 9 or (bits == 16 and re.search(r"temp|soll|ist", t)):
        if re.search(r"soll|setpoint", t):
            return "sollwert"
        return "istwert" if sub in (None, 1) and re.search(r"ist|temp|aktuell|actual", t) else "messwert"
    if bits == 8 or main == 5:
        if re.search(r"stellgr|ventil|valve|heiz|kühl|kuehl", t) and not shading:
            return "stellgroesse"
        if re.search(r"lamelle|slat|louvre|wink", t):
            return "lamelle" + suffix
        if shading or re.search(r"position|höhe|hoehe|behang", t):
            return "position" + suffix
        return "wert" + suffix
    if bits == 1 or main == 1:
        if re.search(r"sperr|lock|disable", t):
            return "sperre"
        if re.search(r"alarm|wind|regen|frost", t) and shading:
            return "alarm"
        return "status" if status else "schalten"
    return "anderes"


# --- Klassifizierung ----------------------------------------------------------------------


def _classify(dpts: set[str], text: str, names: str, device_text: str, hints: str = "") -> tuple[str, int, list[str]]:
    """Funktionstyp, Sicherheit (0–100) und Begründungen aus Datentypen, Objekttexten, Gerät und Namen.
    `hints` (Mittelgruppe, Kanalname) zählt nur, wenn die GA-Namen selbst nichts hergeben."""
    mains = {d.split(".")[0] for d in dpts}
    has = lambda *items: any(item in dpts for item in items)
    all_text = f"{text} {names}"
    reasons: list[str] = []

    shading_dpt = has("1.008", "1.007")
    shading_text = re.search(r"auf.?ab|up.?down|lamelle|louvre|slat|jalousie|blind|shutter|rollladen|rolladen|behang|store|markise|beschattung", text, re.IGNORECASE)
    shading_device = re.search(r"jalousie|rollladen|rolladen|storen|blind|shutter|markise", device_text, re.IGNORECASE)
    if shading_dpt or shading_text or shading_device:
        reasons.append("Datentyp Auf/Ab" if shading_dpt else "Beschattungsaktor" if shading_device else "Objekttext Beschattung")
        if AWNING_WORDS.search(all_text):
            return "markise", 85, [*reasons, "«Markise» im Namen"]
        if CURTAIN_WORDS.search(all_text):
            return "vorhang", 80, [*reasons, "«Vorhang» im Namen"]
        if re.search(r"lamelle|slat|louvre|wink", text, re.IGNORECASE) or re.search(r"lamelle", names, re.IGNORECASE):
            return "storen", 92, [*reasons, "Lamellenverstellung vorhanden"]
        if ROLLER_WORDS.search(all_text) and not re.search(r"jalousie", text, re.IGNORECASE):
            return "rollladen", 82, [*reasons, "«Rollladen» in Text/Namen"]
        if SHADE_WORDS.search(names) or re.search(r"jalousie", text, re.IGNORECASE):
            return "storen", 78, reasons
        return "beschattung", 70, reasons

    if has("232.600", "251.600") or re.search(r"\brgb|farbe\b|colou?r", text, re.IGNORECASE):
        return "licht_farbe", 88, ["Farb-Datentyp / Objekt"]
    if has("7.600") or re.search(r"farbtemp|tunable|kelvin", text, re.IGNORECASE):
        return "licht_tw", 85, ["Farbtemperatur-Objekt"]

    dim_device = re.search(r"dimm|dali|lichtsteuer", device_text, re.IGNORECASE)
    if "3" in mains or dim_device or re.search(r"dimm|helligkeitswert", text, re.IGNORECASE):
        reasons.append("Dimmaktor" if dim_device else "Dimmobjekt (DPT 3)")
        if SOCKET_WORDS.search(names):
            return "steckdose", 55, [*reasons, "aber «Steckdose» im Namen – prüfen"]
        return "licht_dimmbar", 95 if dim_device and ("3" in mains or "5" in mains) else 85, reasons

    heat_device = re.search(r"heiz|stellantrieb|ventil|valve|heating|fussboden", device_text, re.IGNORECASE)
    if heat_device or re.search(r"stellgr|ventil|valve|heiz", text, re.IGNORECASE):
        return "heizung", 88 if heat_device else 75, ["Heizungsaktor" if heat_device else "Objekttext Heizung/Stellgrösse"]
    if "20" in mains and "9" in mains:
        return "raumregler", 80, ["Betriebsart + Temperatur"]

    if mains <= {"1"} or not mains:
        for source, confidence, where in ((names, 78, "im Namen"), (hints, 62, "in Mittelgruppe/Kanal")):
            light = LIGHT_WORDS.search(source)
            socket = SOCKET_WORDS.search(source)
            if socket and not light:
                return "steckdose", confidence, ["Schaltkanal", f"«Steckdose» {where}"]
            if light and not socket:
                return "licht", confidence, ["Schaltkanal", f"«{light.group(0).strip(' _|')}» {where}"]
            if light and socket:
                return "schalten", 45, ["Schaltkanal", f"Licht und Steckdose {where} – prüfen"]
        if LIGHT_WORDS.search(device_text):
            return "licht", 60, ["Schaltkanal eines Lichtaktors"]
        return "schalten", 40, ["Schaltkanal ohne Hinweis auf Licht oder Steckdose – prüfen"]
    return "wert", 40, ["kein eindeutiges Muster"]


def _sensor_kind(dpt: str | None, text: str) -> str | None:
    t = text.lower()
    if dpt == "9.001" or (dpt and dpt.startswith("9") and "temp" in t):
        return "temperatur"
    if dpt == "9.004" or "lux" in t or "helligkeit" in t and dpt and dpt.startswith("9"):
        return "helligkeit"
    if dpt == "9.007" or "feucht" in t:
        return "feuchte"
    if dpt == "9.008" or "co2" in t or "co₂" in t or "luftqual" in t:
        return "luftqualitaet"
    if dpt == "9.005" or "wind" in t:
        return "wind"
    if dpt == "1.019" or re.search(r"fenster|tür|tuer|kontakt|window|door", t):
        return "fenster"
    if dpt == "1.018" or re.search(r"präsenz|praesenz|presence|bewegung|motion|anwesen", t):
        return "praesenz"
    if dpt and dpt.split(".")[0] in ("17", "18") or "szene" in t or "scene" in t:
        return "szene"
    if dpt and dpt.split(".")[0] in ("13", "14") and re.search(r"energie|leistung|zähler|zaehler|kwh|power|energy", t):
        return "energie"
    return None


# --- Name ---------------------------------------------------------------------------------


def _clean_name(name: str, room: dict[str, Any] | None) -> str:
    """Anzeigename: Raum, Etage, Gewerk-Kürzel und Befehlswörter aus dem GA-Namen entfernen."""
    text = _norm(name)
    if room:
        for part in sorted({room.get("name") or "", room.get("number") or "", *_room_tokens(room)}, key=len, reverse=True):
            if len(part) >= 2:
                text = re.sub(re.escape(part), " ", text, flags=re.IGNORECASE)
        if room.get("floor"):
            text = re.sub(re.escape(str(room["floor"])), " ", text, flags=re.IGNORECASE)
    text = re.sub(r"(?:^|\s)-?\d+\s*\.\s*(?:ug|og|eg|dg)\b|\b(?:ug|og|eg|dg|zentral)\b", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"(?:^|\s)[A-Z]?-?\d+(?:\.\d+)+\.?(?=\s|$)", " ", text)  # Raumnummern wie -1.9, S1.05, 02.04
    text = PREFIX_NOISE.sub("", text.strip())
    for _ in range(2):
        text = NAME_NOISE.sub(" ", text)
    text = re.sub(r"\s*[|/+-]\s*$|^\s*[|/+-]\s*", "", re.sub(r"\s+", " ", text)).strip(" .,:;-_|/")
    return text


def _room_tokens(room: dict[str, Any]) -> list[str]:
    """Raumnummer und Raumname getrennt («02.04 Büro 1» → «02.04», «Büro 1»)."""
    name = str(room.get("name") or "")
    match = re.match(r"^\s*([A-Z]?-?\d+(?:\.\d+)*\.?)\s+(.+)$", name)
    tokens = [str(room.get("number") or "")]
    if match:
        tokens += [match.group(1), match.group(2)]
    return [token for token in tokens if token]


# --- Raum aus Namen (Fallback) ------------------------------------------------------------


class _RoomMatcher:
    def __init__(self, rooms: dict[str, dict[str, Any]]) -> None:
        self.entries: list[tuple[re.Pattern[str], str, int]] = []
        names = Counter(_room_tokens(room)[-1].lower() if _room_tokens(room) else room["name"].lower() for room in rooms.values())
        for room_id, room in rooms.items():
            tokens = _room_tokens(room)
            full = room["name"]
            # «_» zählt als Trenner (GA-Namen wie «LE_1.UG_-1.9_Lager»)
            before, after = r"(?<![A-Za-zÄÖÜäöü0-9.])", r"(?![A-Za-zÄÖÜäöü0-9])"
            if len(full) >= 3:
                self.entries.append((re.compile(before + re.escape(full) + after, re.IGNORECASE), room_id, 100))
            for token in tokens:
                number = re.match(r"^([A-Z]?)(-?)(\d+(?:\.\d+)+)\.?$", token, re.IGNORECASE)
                if number:
                    # Führende Nullen egal: Raum «-01.09» passt zu «-1.9» und «-01.09»
                    parts = r"\.".join(rf"0*{int(part)}" for part in number.group(3).split("."))
                    pattern = rf"{before}{re.escape(number.group(1))}{re.escape(number.group(2))}{parts}(?![0-9]|\.[0-9])"
                    self.entries.append((re.compile(pattern, re.IGNORECASE), room_id, 70))
                elif len(token) >= 4 and names[token.lower()] == 1:
                    self.entries.append((re.compile(before + re.escape(token) + after, re.IGNORECASE), room_id, 50))

    def match(self, text: str) -> tuple[str | None, int]:
        scores: Counter[str] = Counter()
        for pattern, room_id, weight in self.entries:
            if pattern.search(text):
                scores[room_id] = max(scores[room_id], weight)
        if not scores:
            return None, 0
        best = scores.most_common(2)
        if len(best) > 1 and best[0][1] == best[1][1]:
            return None, 0
        return best[0]


# --- Hauptfunktion ------------------------------------------------------------------------


def detect_functions(project: dict[str, Any]) -> dict[str, Any]:
    """Erkannte Funktionen und Taster je Raum.

    Rückgabe: {"functions": [...], "buttons": [...], "rooms": {raum_id: {"functions": [ids], "buttons": [ids]}}}
    """
    index = _Index(project)
    matcher = _RoomMatcher(index.rooms)
    functions: list[dict[str, Any]] = []
    ga_function: dict[str, str] = {}

    # Gruppen-/Zentral-GAs: an Aktorobjekten in mehr als einem Kanal
    ga_channels: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for object_id, obj in index.objects.items():
        if index.object_side(obj) != "actuator":
            continue
        key = (str(obj.get("device_address")), index.channel_key(obj)[0])
        for address in obj.get("group_address_links") or []:
            ga_channels[str(address)].add(key)
    central = {address for address, channels in ga_channels.items() if len(channels) > 1}

    def ga_info(address: str, *, shading: bool = False, status_hint: bool | None = None) -> dict[str, Any]:
        group = index.gas.get(address) or {}
        objects = [index.objects[o] for o in index.ga_objects.get(address, []) if o in index.objects]
        dpt = _ga_dpt(group, objects)
        bits = _size_bits(objects, dpt)
        actuator_objects = [o for o in objects if index.object_side(o) == "actuator"]
        texts = " ".join(f"{o.get('function_text') or ''} {o.get('text') or ''}" for o in actuator_objects or objects)
        if status_hint is None:
            flags = [o.get("flags") or {} for o in actuator_objects]
            status = bool(flags) and all(f.get("transmit") and not f.get("write") for f in flags)
            status = status or bool(STATUS_WORDS.search(f"{group.get('name') or ''} {texts}"))
        else:
            status = status_hint
        role = _role(dpt, bits, f"{texts} {group.get('name') or ''}", status, shading)
        return {"address": address, "name": str(group.get("name") or ""), "dpt": dpt, "role": role,
                "role_label": ROLE_LABELS.get(role, role)}

    def sensor_rooms(addresses: list[str]) -> Counter[str]:
        votes: Counter[str] = Counter()
        for address in addresses:
            for object_id in index.ga_objects.get(address, []):
                obj = index.objects.get(object_id) or {}
                device = str(obj.get("device_address"))
                if index.object_side(obj) == "actuator" or device in index.board_devices:
                    continue
                room = index.device_room.get(device)
                if room:
                    votes[room] += 1
        return votes

    def place(addresses: list[str], names: list[str]) -> tuple[str | None, str, int]:
        votes = sensor_rooms(addresses)
        if votes:
            (room, _count), *rest = votes.most_common()
            if not rest:
                return room, "Taster/Sensor im Raum", 95
            return room, f"Taster/Sensor in {len(votes)} Räumen – häufigster gewählt", 60
        room, weight = matcher.match(" | ".join(names))
        if room:
            return room, "Raumname/-nummer im GA-Namen", 50 + weight // 3
        return None, "kein Raum erkannt", 0

    def add(function: dict[str, Any]) -> None:
        function["id"] = f"f{len(functions)}"
        label, icon = KINDS.get(function["kind"], (function["kind"], "•"))
        function["kind_label"] = label
        function["icon"] = icon
        functions.append(function)
        for ga in function["group_addresses"]:
            ga_function.setdefault(ga["address"], function["id"])

    # 1. ETS6-Funktionen
    space_functions: dict[str, str] = {}

    def walk_functions(space: dict[str, Any], room_id: str | None) -> None:
        identifier = str(space.get("identifier") or "")
        current = identifier if identifier in index.rooms else room_id
        for function_id in space.get("functions") or []:
            space_functions[str(function_id)] = current or ""
        for child in (space.get("spaces") or {}).values():
            walk_functions(child, current)

    for space in (project.get("locations") or {}).values():
        walk_functions(space, None)

    for function_id, ets in index.functions.items():
        addresses = [str(ref.get("address")) for ref in (ets.get("group_addresses") or {}).values() if ref.get("address")]
        if not addresses:
            continue
        type_text = str(ets.get("function_type") or "")
        kind = ETS_TYPES.get(type_text) or next((k for pattern, k in ETS_TYPE_TEXT if re.search(pattern, type_text, re.IGNORECASE)), None)
        objects = [index.objects[o] for a in addresses for o in index.ga_objects.get(a, []) if o in index.objects]
        device_text = " ".join(f"{(index.devices.get(str(o.get('device_address'))) or {}).get('hardware_name') or ''}" for o in objects)
        text = " ".join(f"{o.get('function_text') or ''} {o.get('text') or ''}" for o in objects)
        dpts = {d for d in (ga_info(a)["dpt"] for a in addresses) if d}
        detected, confidence, reasons = _classify(dpts, text, f"{ets.get('name') or ''} {ets.get('usage_text') or ''}", device_text)
        if kind == "beschattung" and detected in ("storen", "rollladen", "markise", "vorhang"):
            kind = detected
        if kind == "licht" and detected in ("licht_dimmbar", "licht_farbe", "licht_tw"):
            kind = detected
        room_id = space_functions.get(str(function_id)) or str(ets.get("space_id") or "") or None
        if room_id not in index.rooms:
            room_id = None
        shading = (kind or detected) in ("storen", "rollladen", "markise", "vorhang", "beschattung")
        add({
            "name": str(ets.get("name") or "Funktion"), "kind": kind or detected,
            "confidence": 98 if kind else confidence, "source": "ets",
            "reasons": ["ETS-Funktion" + (f" «{type_text}»" if type_text else ""), *([] if kind else reasons)],
            "room": room_id, "room_reason": "ETS-Funktion im Raum" if room_id else "ETS-Funktion ohne Raum",
            "group_addresses": [ga_info(a, shading=shading) for a in addresses],
        })

    # 2a. Raumregler / Raumbediengeräte: Ist-, Sollwert, Betriebsart und Stellgrösse als eine Funktion
    for device_address, device in index.devices.items():
        device_text = f"{device.get('name') or ''} {device.get('hardware_name') or ''}"
        room_id = index.device_room.get(str(device_address))
        if not room_id or not ROOM_CONTROLLER.search(device_text):
            continue
        addresses: list[str] = []
        for object_id in device.get("communication_object_ids") or []:
            obj = index.objects.get(object_id) or {}
            text = f"{obj.get('function_text') or ''} {obj.get('text') or ''} {obj.get('name') or ''}"
            dpts = {_dpt_of(d.get("main"), d.get("sub")) for d in obj.get("dpts") or []}
            climate = any(d and d.split(".")[0] in ("9", "20") for d in dpts) or HVAC_TEXT.search(text)
            if not climate:
                continue
            for address in obj.get("group_address_links") or []:
                address = str(address)
                if address not in central and address not in ga_function and address not in addresses:
                    addresses.append(address)
        if not addresses:
            continue
        infos = [ga_info(a) for a in addresses]
        add({
            "name": "Raumklima", "kind": "raumregler", "confidence": 90, "source": "raumregler",
            "reasons": [f"Raumregler {device.get('name') or device_address}"], "room": room_id,
            "room_reason": "Raumregler im Raum", "room_confidence": 95,
            "device": {"address": str(device_address), "name": str(device.get("name") or ""), "channel": ""},
            "group_addresses": infos,
        })

    # 2b. Aktorkanäle
    channel_function: dict[tuple[str, str], str] = {}
    channels: dict[tuple[str, str], dict[str, Any]] = {}
    for object_id, obj in index.objects.items():
        if index.object_side(obj) != "actuator" or not obj.get("group_address_links"):
            continue
        device = str(obj.get("device_address"))
        key, channel_name = index.channel_key(obj)
        entry = channels.setdefault((device, key), {"device": device, "channel": channel_name, "objects": []})
        entry["objects"].append(obj)

    for (device_address, channel_id), entry in sorted(channels.items(), key=lambda item: item[0]):
        device = index.devices.get(device_address) or {}
        objects = sorted(entry["objects"], key=lambda o: int(o.get("number") or 0))
        addresses: list[str] = []
        for obj in objects:
            for address in obj.get("group_address_links") or []:
                address = str(address)
                if address in central or address in ga_function or address in addresses:
                    continue
                addresses.append(address)
        if not addresses:
            continue
        # Allgemeine Objekte (Windalarm, Sperren für alle Ausgänge …) sind keine eigene Funktion
        if re.search(r"allgemein|general|a-x|alle ausg|zentral", entry["channel"], re.IGNORECASE):
            continue
        text = " ".join(f"{o.get('function_text') or ''} {o.get('text') or ''}" for o in objects)
        names = [str((index.gas.get(a) or {}).get("name") or "") for a in addresses]
        middle = " ".join(index.ranges.get("/".join(a.split("/")[:2]), "") for a in addresses)
        device_text = f"{device.get('name') or ''} {device.get('hardware_name') or ''}"
        dpts = {d for d in (ga_info(a)["dpt"] for a in addresses) if d}
        kind, confidence, reasons = _classify(dpts, text, " ".join(names), device_text, f"{middle} {entry['channel']}")
        shading = kind in ("storen", "rollladen", "markise", "vorhang", "beschattung")
        infos = [ga_info(a, shading=shading) for a in addresses]
        commands = [i["address"] for i in infos if not i["role"].endswith("status") and i["role"] != "status"] or addresses
        room_id, room_reason, room_confidence = place(commands, names)
        main = next((i for i in infos if i["role"] in ("schalten", "auf_ab", "dimmen", "position", "wert")), infos[0])
        room = index.rooms.get(room_id) if room_id else None
        name = _clean_name(main["name"], room) or _clean_name(entry["channel"], room)
        if not name or re.fullmatch(r"(?:ausgang|kanal|channel|output)\s*\w{0,3}", name, re.IGNORECASE):
            name = ""
        add({
            "name": name, "kind": kind, "confidence": confidence, "source": "kanal",
            "reasons": reasons, "room": room_id, "room_reason": room_reason, "room_confidence": room_confidence,
            "device": {"address": device_address, "name": str(device.get("name") or ""), "channel": entry["channel"]},
            "group_addresses": infos,
        })
        channel_function[(device_address, channel_id)] = functions[-1]["id"]

    # 2c. Gruppen- und Zentralfunktionen: GAs, die an mehreren Kanälen hängen. GAs, die genau dieselben
    #     Kanäle erreichen, bilden eine Funktion (z. B. «Rollos Ost» = 3 Motoren mit Auf/Ab, Stopp, Position).
    by_id = {function["id"]: function for function in functions}
    groups: dict[frozenset[tuple[str, str]], list[str]] = defaultdict(list)
    for address in sorted(central, key=lambda a: [int(x) if x.isdigit() else 0 for x in a.split("/")]):
        if any(c in channel_function for c in ga_channels[address]):
            groups[frozenset(ga_channels[address])].append(address)
    removed: set[str] = set()
    merged: dict[tuple[str | None, str, str], dict[str, Any]] = {}
    for reached, addresses in groups.items():
        members = [by_id[channel_function[c]] for c in reached if c in channel_function]
        kinds = Counter(member["kind"] for member in members)
        kind = kinds.most_common(1)[0][0]
        infos_probe = [ga_info(a) for a in addresses]
        if all(i["role"] == "szene" for i in infos_probe):
            kind = "szene"
        shading = kind in ("storen", "rollladen", "markise", "vorhang", "beschattung")
        infos = [ga_info(a, shading=shading) for a in addresses]
        names = [str((index.gas.get(a) or {}).get("name") or "") for a in addresses]
        if len(sensor_rooms(addresses)) > 2:  # z. B. «Alles aus» im ganzen Gebäude – keinem Raum zuordnen
            room_id, room_reason, room_confidence = None, "Gebäudezentral", 0
        else:
            room_id, room_reason, room_confidence = place(addresses, names)
        # Kanäle dieser Gruppe ohne eigenen Befehl (nur Status) gehen in der Gruppe auf
        for member in members:
            if member["room"] in (room_id, None) and all("status" in g["role"] for g in member["group_addresses"]):
                infos.extend(member["group_addresses"])
                removed.add(member["id"])
        main = next((i for i in infos if i["role"] in ("schalten", "auf_ab", "dimmen", "position", "wert", "szene")), infos[0])
        base = _clean_name(main["name"], index.rooms.get(room_id) if room_id else None)
        small = len(reached) <= 8 and room_id is not None
        if not base:
            base = "Gruppe" if small else "Zentral"
        elif not small and not re.search(r"zentral|alle|gruppe", base, re.IGNORECASE):
            base = f"{base} (Zentral)"
        family = "licht" if kind.startswith("licht") else kind
        merge_key = (room_id, family, base.lower())
        if merge_key in merged:  # z. B. «Belvedere Zentral» Schalten und Dimmen erreichen andere Kanäle
            target = merged[merge_key]
            known = {g["address"] for g in target["group_addresses"]}
            target["group_addresses"].extend(i for i in infos if i["address"] not in known)
            target["channels"] = max(target["channels"], len(reached))
            if kind.startswith("licht_") and target["kind"] == "licht":
                target["kind"] = kind
                target["kind_label"], target["icon"] = KINDS[kind]
            continue
        add({
            "name": base, "kind": kind, "confidence": 72 if small else 65, "source": "gruppe" if small else "zentral",
            "central": not small, "channels": len(reached),
            "reasons": [f"{'Gruppen' if small else 'Zentral'}-GA für {len(reached)} Kanäle"
                        + (f" ({', '.join(f'{c} × {KINDS.get(k, (k,))[0]}' for k, c in kinds.items())})" if len(kinds) > 1 else "")],
            "room": room_id, "room_reason": room_reason, "room_confidence": room_confidence, "group_addresses": infos,
        })
        merged[merge_key] = functions[-1]
    if removed:
        functions[:] = [f for f in functions if f["id"] not in removed]

    # 3. Sensorwerte ohne Aktor
    for address, group in index.gas.items():
        address = str(address)
        if address in ga_function or address in central:
            continue
        objects = [index.objects[o] for o in index.ga_objects.get(address, []) if o in index.objects]
        senders = [o for o in objects if index.object_side(o) == "sensor"]
        if not senders:
            continue
        text = " ".join(f"{o.get('function_text') or ''} {o.get('text') or ''} {group.get('name') or ''}" for o in senders)
        info = ga_info(address, status_hint=False)
        kind = _sensor_kind(info["dpt"], text)
        if not kind:
            continue
        room_id, room_reason, room_confidence = place([address], [str(group.get("name") or "")])
        # ohne Raum trotzdem aufnehmen – erscheint unter «Zentral & ohne Raum» statt zu verschwinden
        if kind == "szene":
            info["role"] = "szene"
        elif info["role"] not in ("feuchte", "co2", "helligkeit", "istwert"):
            info["role"] = "messwert"
        info["role_label"] = ROLE_LABELS[info["role"]]
        add({
            "name": _clean_name(str(group.get("name") or ""), index.rooms.get(room_id) if room_id else None),
            "kind": kind, "confidence": 80 if room_id else 60,
            "source": "sensor", "reasons": ["Sensorwert" + (" von Gerät im Raum" if room_id else "")], "room": room_id,
            "room_reason": room_reason,
            "room_confidence": room_confidence, "group_addresses": [info],
        })

    # IDs neu vergeben (nach dem Zusammenfassen) und GA → Funktion neu aufbauen
    ga_function.clear()
    for number, function in enumerate(functions):
        function["id"] = f"f{number}"
        for ga in function["group_addresses"]:
            ga_function.setdefault(ga["address"], function["id"])

    # Eindeutige Namen je Raum
    by_room: dict[str | None, list[dict[str, Any]]] = defaultdict(list)
    for function in functions:
        by_room[function["room"]].append(function)
    for room_functions in by_room.values():
        counts: Counter[str] = Counter()
        for function in room_functions:
            function["name"] = function["name"] or function["kind_label"]
            counts[function["name"].lower()] += 1
        seen: Counter[str] = Counter()
        for function in room_functions:
            key = function["name"].lower()
            if counts[key] > 1:
                seen[key] += 1
                function["name"] = f"{function['name']} {seen[key]}"
                function["name_duplicate"] = True

    buttons = _buttons(index, ga_function, {f["id"]: f for f in functions})
    rooms: dict[str, dict[str, list[str]]] = defaultdict(lambda: {"functions": [], "buttons": []})
    for function in functions:
        if function["room"]:
            rooms[function["room"]]["functions"].append(function["id"])
    for button in buttons:
        rooms[button["room"]]["buttons"].append(button["id"])
    return {"functions": functions, "buttons": buttons, "rooms": dict(rooms), "central": sorted(central)}


# --- Taster-Abbild ------------------------------------------------------------------------

_KEY = re.compile(r"(?:taste|key|button|wippe|rocker|kanal|eingang|input|channel)\s*(\d+)", re.IGNORECASE)
_SIDE = re.compile(r"\b(links|rechts|oben|unten|left|right|top|bottom|li|re)\b", re.IGNORECASE)
_SIDE_NORMAL = {"li": "links", "left": "links", "re": "rechts", "right": "rechts", "top": "oben", "bottom": "unten"}


PUSH_DEVICE = re.compile(
    r"taster|tastsensor|push ?button|edizio|schalter|binär|binaer|binary|universal|schnittstelle|wippe|"
    r"präsenz|praesenz|presence|bewegung|motion|pir|melder|panel|touch|display|bedienelement", re.IGNORECASE)


def _is_command(obj: dict[str, Any]) -> bool:
    """Befehlsobjekt (Schalten, Dimmen, Storen, Wert, Szene) statt Messwert."""
    mains = {d.get("main") for d in obj.get("dpts") or []}
    text = f"{obj.get('function_text') or ''} {obj.get('text') or ''}"
    measured = re.search(r"temperatur|istwert|feuchte|lux|helligkeit|co2|messwert|zähler|status|rückmeld", text, re.IGNORECASE)
    return not (mains & {9, 12, 13, 14, 16} or measured)


def _receives(index: _Index, obj: dict[str, Any], sender: str) -> bool:
    """Empfängt ein Objekt eines anderen Geräts die GA? Schreiben-Flag oder Aktorobjekt – das Flag allein
    reicht nicht: bei manchen Applikationen (z. B. ABB JA/S8.230.1M) kommt es im Projekt nicht als
    «Schreiben» an, obwohl die ETS «S» anzeigt."""
    if not obj or str(obj.get("device_address")) == sender:
        return False
    return bool((obj.get("flags") or {}).get("write")) or index.object_side(obj) == "actuator"


def _buttons(index: _Index, ga_function: dict[str, str], functions: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Taster im Raum: Tasten/Wippen und welche Funktion sie bedienen."""
    result = []
    for device_address, device in index.devices.items():
        room = index.device_room.get(str(device_address))
        if not room or index.device_class.get(device_address) != "sensor" or device_address in index.board_devices:
            continue
        device_text = f"{device.get('name') or ''} {device.get('hardware_name') or ''}"
        if not PUSH_DEVICE.search(device_text):  # Raumregler, Wetterstation, Kombisensor: kein Taster
            continue
        keys: dict[str, dict[str, Any]] = {}
        for object_id in device.get("communication_object_ids") or []:
            obj = index.objects.get(object_id) or {}
            links = [str(a) for a in obj.get("group_address_links") or []]
            flags = obj.get("flags") or {}
            if not links or not flags.get("transmit"):
                continue
            text = f"{obj.get('text') or ''} {obj.get('name') or ''}"
            key_match = _KEY.search(text)
            side_match = _SIDE.search(text)
            label = re.split(r",|\s-\s", str(obj.get("text") or obj.get("name") or ""))[0].strip(" :") or f"Objekt {obj.get('number')}"
            key = key_match.group(1) if key_match else label
            side = side_match.group(1).lower() if side_match else ""
            side = _SIDE_NORMAL.get(side, side)
            sending = links[0]
            function_id = ga_function.get(sending) or next((ga_function[a] for a in links if a in ga_function), None)
            function = functions.get(function_id) if function_id else None
            action = str(obj.get("function_text") or "").strip()
            # «Taste 2, Doppelklick» / «Taste 1, lang» – Bedienart zur Aktion schreiben, Seite steht schon in der Taste
            rest = re.split(r",|\s-\s", str(obj.get("text") or obj.get("name") or ""))[1:]
            variant = " ".join(re.sub(r"[()]", "", _SIDE.sub("", part)).strip() for part in rest)
            variant = re.sub(r"\s+", " ", variant).strip()
            if variant:
                action = f"{variant}: {action}" if action else variant
            group = index.gas.get(sending) or {}
            entry = keys.setdefault(f"{key}|{side}", {
                "key": key, "number": int(key) if str(key).isdigit() else None, "side": side, "label": label,
                "actions": [], "modules": [],
            })
            module = re.search(r"(MD-\d+_M-\d+_MI-\d+)_", str(object_id))  # Parameterblock modularer Applikationen
            if module and module.group(1) not in entry["modules"]:
                entry["modules"].append(module.group(1))
            entry["actions"].append({
                "action": action, "address": sending, "ga_name": str(group.get("name") or ""),
                "label": function["name"] if function else (_clean_name(str(group.get("name") or ""), index.rooms.get(room))
                                                            or str(group.get("name") or sending)),
                "function": function_id, "function_name": function["name"] if function else None,
                "function_kind": function["kind"] if function else None,
                # Taster sendet einen Befehl, aber kein anderes Gerät empfängt die GA – typischer
                # Verknüpfungsfehler bei der IBS. Messwerte (Temperatur, Lux …) gehen oft nur an die Visu.
                "no_actuator": _is_command(obj) and not any(
                    _receives(index, index.objects.get(o) or {}, str(device_address))
                    for o in index.ga_objects.get(sending, [])),
            })
        if not keys:
            continue
        ordered = sorted(keys.values(), key=lambda k: (k["number"] is None, k["number"] or 0, k["label"], k["side"]))
        result.append({
            "id": f"t{len(result)}", "room": room, "address": str(device_address), "name": str(device.get("name") or ""),
            "hardware": str(device.get("hardware_name") or ""), "keys": ordered,
        })
    return result
