"""Read-only ETS project import."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from xknxproject import XKNXProj
from xknxproject.models import MEDIUM_TYPES
from xknxproject.zip.extractor import extract

from cko_ibs.functions import detect_functions
from cko_ibs.group_monitor import range_names
from cko_ibs.parameters import attach_parameters, read_parameters


def _name(value: Any, fallback: str) -> str:
    if isinstance(value, dict):
        return str(value.get("name") or value.get("description") or fallback)
    return str(getattr(value, "name", None) or fallback)


def _format_dpt(dpt: Any) -> str | None:
    if not isinstance(dpt, dict) or dpt.get("main") is None:
        return None
    main = int(dpt["main"])
    sub = dpt.get("sub")
    return str(main) if sub is None else f"{main}.{int(sub):03d}"


def _device_kind(name: str) -> str:
    """Classify non-physical ETS placeholders that must not be bus-tested."""
    return "dummy" if "dummy" in name.casefold() else "physical"


def _full_line_address(area_address: str, line_address: str) -> str:
    """Return an unambiguous KNX line address (eg. area 1 + line 0 -> 1.0)."""
    return line_address if "." in line_address else f"{area_address}.{line_address}"


def _medium_name(reference: str | None) -> str:
    if not reference:
        return "Unbekannt"
    suffix = reference.rsplit("_", maxsplit=1)[-1]
    return MEDIUM_TYPES.get(suffix, reference)


def _parse_segments(tree: ElementTree.ElementTree) -> dict[str, list[dict[str, Any]]]:
    """Read ETS 6 line segments which xknxproject currently flattens into a line."""
    result: dict[str, list[dict[str, Any]]] = {}
    for area in tree.findall(".//{*}Topology/{*}Area"):
        area_address = str(area.get("Address", "0"))
        for line in area.findall("{*}Line"):
            line_address = str(line.get("Address", "0"))
            full_line = _full_line_address(area_address, line_address)
            segments = []
            for index, segment in enumerate(line.findall("{*}Segment"), start=1):
                addresses = []
                for device in segment.findall(".//{*}DeviceInstance"):
                    device_address = device.get("Address")
                    if device_address is not None:
                        addresses.append(f"{full_line}.{device_address}")
                segments.append(
                    {
                        "id": str(segment.get("Id") or f"{full_line}-segment-{index}"),
                        "name": str(segment.get("Name") or f"Segment {index}"),
                        "medium": _medium_name(segment.get("MediumTypeRefId")),
                        "devices": addresses,
                    }
                )
            if segments:
                result[full_line] = segments
    return result


def _parse_line_media(tree: ElementTree.ElementTree) -> dict[str, str]:
    """Read the medium assigned to every complete line address from ETS XML."""
    result: dict[str, str] = {}
    for area in tree.findall(".//{*}Topology/{*}Area"):
        area_address = str(area.get("Address", "0"))
        for line in area.findall("{*}Line"):
            full_line = _full_line_address(area_address, str(line.get("Address", "0")))
            reference = line.get("MediumTypeRefId")
            if reference:
                result[full_line] = _medium_name(reference)
    return result


def _read_topology_extensions(
    path: Path, password: str | None
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, str]]:
    with (
        extract(path, password or None) as contents,
        contents.open_project_0() as project_file,
    ):
        tree = ElementTree.parse(project_file)
        return _parse_segments(tree), _parse_line_media(tree)


def _classify_rf_segments(
    segments: dict[str, list[dict[str, Any]]], devices: dict[str, Any]
) -> dict[str, str]:
    """Set the safe test policy for devices located in RF segments."""
    policies: dict[str, str] = {}
    for line_segments in segments.values():
        for segment in line_segments:
            if "RF" not in segment["medium"].upper():
                segment["technology"] = "standard"
                continue
            names = [_name(devices.get(address, {}), "") for address in segment["devices"]]
            is_multi = any(
                "multi" in name.casefold() or "medienkoppler" in name.casefold()
                for name in names
            )
            segment["technology"] = "rf_multi" if is_multi else "rf_plus"
            if not is_multi:
                policies.update(dict.fromkeys(segment["devices"], "rf_plus"))
    return policies


def _build_topology(
    topology: dict[str, Any],
    devices: dict[str, Any],
    segments: dict[str, list[dict[str, Any]]] | None = None,
    policies: dict[str, str] | None = None,
    line_media: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Build an area/line/device tree suited for the graphical local UI."""
    areas: list[dict[str, Any]] = []
    for area_address, area in topology.items():
        lines: list[dict[str, Any]] = []
        for line_address, line in (area.get("lines") or {}).items():
            full_line = _full_line_address(str(area_address), str(line_address))
            line_devices = []
            # The physical address is authoritative. It prevents local line keys
            # such as "0" in area 0 and area 1 from being confused in the UI.
            device_addresses = [
                str(address)
                for address in devices
                if str(address).rsplit(".", maxsplit=1)[0] == full_line
            ]
            for address in device_addresses:
                device = devices.get(address, {})
                device_name = _name(device, "Unbenanntes Gerät")
                line_devices.append(
                    {
                        "address": str(address),
                        "name": device_name,
                        "kind": _device_kind(device_name),
                        "test_policy": (policies or {}).get(str(address), "normal"),
                        "status": "unchecked",
                    }
                )
            lines.append(
                {
                    "address": str(line_address),
                    "full_address": full_line,
                    "name": _name(line, f"Linie {line_address}"),
                    "medium": (line_media or {}).get(
                        full_line, str(line.get("medium_type") or "Unbekannt")
                    ),
                    "role": "backbone" if full_line == "0.0" else "main" if full_line.endswith(".0") else "subline",
                    "segments": (segments or {}).get(full_line, []),
                    "devices": line_devices,
                }
            )
        areas.append(
            {
                "address": str(area_address),
                "name": _name(area, f"Bereich {area_address}"),
                "lines": lines,
            }
        )
    return areas


def _object_size(group_address: dict[str, Any], communication_objects: dict[str, Any]) -> str | None:
    """Objektgrösse der mit der GA verknüpften Kommunikationsobjekte («1 Bit», «6 Bytes» …), falls im Projekt hinterlegt."""
    sizes = []
    for object_id in group_address.get("communication_object_ids") or []:
        size = str((communication_objects.get(object_id) or {}).get("object_size") or "").strip()
        if size and size not in sizes:
            sizes.append(size)
    return sizes[0] if len(sizes) == 1 else (" / ".join(sizes) if sizes else None)


def _object_dpt(group_address: dict[str, Any], communication_objects: dict[str, Any]) -> str | None:
    """Datentyp der verknüpften Kommunikationsobjekte, wenn die Gruppenadresse selbst keinen hat (eindeutig)."""
    found = []
    for object_id in group_address.get("communication_object_ids") or []:
        for dpt in (communication_objects.get(object_id) or {}).get("dpts") or []:
            formatted = _format_dpt(dpt)
            if formatted and formatted not in found:
                found.append(formatted)
    detailed = [dpt for dpt in found if "." in dpt]
    if len(detailed) == 1:
        return detailed[0]
    mains = {dpt.split(".")[0] for dpt in found}
    return found[0] if len(mains) == 1 and found else None


_SCENE = re.compile(r"szene|scene", re.IGNORECASE)


def _scene_dpt(group_address: dict[str, Any], communication_objects: dict[str, Any], dpt: str | None) -> str | None:
    """1-Byte-Szenen ohne passenden Datentyp: Viele Aktoren führen das Szenenobjekt ohne DPT («8-Bit-Szene»),
    andere als Zähler 5.010 – dann zeigt der Monitor «22 Impulse» statt «Szene 23». Name oder Objekttext
    mit «Szene» und 1 Byte → Szenennummer 17.001."""
    if dpt and dpt.split(".")[0] in ("17", "18"):
        return None
    if dpt and dpt not in ("5", "5.010", "5.004", "5.005", "5.006"):
        return None
    objects = [communication_objects.get(o) or {} for o in group_address.get("communication_object_ids") or []]
    texts = " ".join(f"{o.get('text') or ''} {o.get('function_text') or ''}" for o in objects)
    if not _SCENE.search(f"{group_address.get('name') or ''} {texts}"):
        return None
    sizes = {str(o.get("object_size") or "").lower() for o in objects} - {""}
    if sizes and not sizes <= {"1 byte", "8 bit", "8 bits"}:
        return None
    return "17.001"


def _readable(group_address: dict[str, Any], communication_objects: dict[str, Any]) -> bool | None:
    """Antwortet ein Gerät auf eine Lese-Anfrage? Mindestens ein verknüpftes Objekt mit K- und L-Flag;
    None, wenn im Projekt kein Objekt verknüpft ist (z. B. Visu oder Gerät ausserhalb des Projekts)."""
    objects = [communication_objects[o] for o in group_address.get("communication_object_ids") or []
               if o in communication_objects]
    if not objects:
        return None
    flags = [obj.get("flags") or {} for obj in objects]
    return any(flag.get("communication") and flag.get("read") for flag in flags)


def group_address_rows(group_addresses: dict[str, Any], communication_objects: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for address, group_address in group_addresses.items():
        dpt = _format_dpt(group_address.get("dpt"))
        source = "ga" if dpt else None
        if not dpt:
            dpt = _object_dpt(group_address, communication_objects)
            source = "objekt" if dpt else None
        scene = _scene_dpt(group_address, communication_objects, dpt)
        if scene and (source != "ga" or dpt in ("5", "5.010")):
            dpt, source = scene, "objekt"
        rows.append(
            {
                "address": str(group_address.get("address") or address),
                "name": _name(group_address, "Unbenannte Gruppenadresse"),
                "dpt": dpt,
                "dpt_source": source,
                "size": _object_size(group_address, communication_objects),
                "readable": _readable(group_address, communication_objects),
            }
        )
    return rows


SPACE_TYPES = {"Building": "Gebäude", "BuildingPart": "Gebäudeteil", "Floor": "Etage", "Room": "Raum",
               "Corridor": "Flur", "Stairway": "Treppenhaus", "DistributionBoard": "Verteiler", "Area": "Bereich"}


_FLOOR_WORDS = [
    (re.compile(r"\b(\d+)\s*\.?\s*(?:ug|untergeschoss|kg|kellergeschoss)\b"), lambda m: -int(m.group(1))),
    (re.compile(r"\b(?:ug|untergeschoss|kg|keller(?:geschoss)?|basement)\s*\.?\s*(\d+)\b"), lambda m: -int(m.group(1))),
    (re.compile(r"\b(?:ug|untergeschoss|kg|keller(?:geschoss)?|basement)\b"), lambda m: -1),
    (re.compile(r"\b(?:eg|erdgeschoss|parterre|hochparterre|ground floor)\b"), lambda m: 0),
    (re.compile(r"\b(\d+)\s*\.?\s*(?:og|obergeschoss|stock|etage)\b"), lambda m: int(m.group(1))),
    (re.compile(r"\b(?:og|obergeschoss|stock)\s*\.?\s*(\d+)\b"), lambda m: int(m.group(1))),
    (re.compile(r"\b(?:og|obergeschoss)\b"), lambda m: 1),
    (re.compile(r"\b(?:dg|dachgeschoss|attika|estrich|dachboden)\b"), lambda m: 50),
]


def floor_level(name: str) -> int | None:
    """Höhenlage einer Etage aus ihrem Namen (UG = -1, EG = 0, 1.OG = 1, DG = 50); None, wenn nicht erkennbar."""
    text = re.sub(r"(\d)(?=[a-zäöü])", r"\1 ", str(name or "").lower())  # «1OG» → «1 OG»
    for pattern, level in _FLOOR_WORDS:
        match = pattern.search(text)
        if match:
            return level(match)
    return None


def _sort_floors(children: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Etagen von oben nach unten ordnen (wie im Haus gezeichnet). Etagen ohne erkennbare Lage und andere
    Bereiche behalten ihren Platz aus der ETS; nur die erkannten Etagen tauschen untereinander die Plätze."""
    slots = [index for index, child in enumerate(children) if child["type"] == "Floor" and child.get("level") is not None]
    ordered = sorted((children[index] for index in slots), key=lambda child: -child["level"])
    result = list(children)
    for index, child in zip(slots, ordered):
        result[index] = child
    return result


def _building_tree(locations: dict[str, Any], functions: dict[str, Any], devices: dict[str, Any],
                   communication_objects: dict[str, Any]) -> list[dict[str, Any]]:
    """Gebäudestruktur aus der ETS: Gebäude › Etagen › Räume mit Geräten, Funktionen und Gruppenadressen."""

    def node(space: dict[str, Any]) -> dict[str, Any]:
        group_addresses: set[str] = set()
        function_rows = []
        for function_id in space.get("functions") or []:
            function = functions.get(function_id) or {}
            addresses = [str(ref.get("address")) for ref in (function.get("group_addresses") or {}).values() if ref.get("address")]
            group_addresses.update(addresses)
            function_rows.append({"name": _name(function, "Funktion"), "type": str(function.get("function_type") or ""),
                                  "group_addresses": addresses})
        device_rows = []
        for address in space.get("devices") or []:
            device = devices.get(address) or {}
            device_rows.append({"address": str(address), "name": _name(device, "Gerät")})
            for object_id in device.get("communication_object_ids") or []:
                group_addresses.update(str(link) for link in (communication_objects.get(object_id) or {}).get("group_address_links") or [])
        children = _sort_floors([node(child) for child in (space.get("spaces") or {}).values()])
        space_type = str(space.get("type") or "")
        name = _name(space, SPACE_TYPES.get(space_type, "Bereich"))
        return {
            "space_id": str(space.get("identifier") or ""),
            "name": name,
            "level": floor_level(name) if space_type == "Floor" else None,
            "type": space_type,
            "type_label": SPACE_TYPES.get(space_type, space_type or "Bereich"),
            "usage": str(space.get("usage_text") or ""),
            "number": str(space.get("number") or ""),
            "devices": device_rows,
            "functions": function_rows,
            "group_addresses": sorted(group_addresses),
            "children": children,
        }

    return [node(space) for space in (locations or {}).values()]


def read_project(path: Path, password: str | None = None) -> dict[str, Any]:
    """Parse an ETS project without changing it and return a compact UI model."""
    # Deutsche Objekttexte («Taste 1, links», «Schalten») für Funktionserkennung und Taster-Abbild;
    # fehlt eine Übersetzung im Produkt, liefert xknxproject die Standardsprache.
    project = XKNXProj(str(path), password=password or None, language="de-DE").parse()
    info = project.get("info", {})
    devices = project.get("devices", {}) or {}
    group_addresses = project.get("group_addresses", {}) or {}
    topology = project.get("topology", {}) or {}
    locations = project.get("locations", {}) or {}

    segments, line_media = _read_topology_extensions(path, password)
    policies = _classify_rf_segments(segments, devices)
    device_rows = []
    for address, device in devices.items():
        device_name = _name(device, "Unbenanntes Gerät")
        device_rows.append(
            {
                "address": str(address),
                "name": device_name,
                "kind": _device_kind(device_name),
                "test_policy": policies.get(str(address), "normal"),
                "status": "unchecked",
            }
        )

    rows = group_address_rows(group_addresses, project.get("communication_objects", {}) or {})

    return {
        "name": _name(info, path.stem),
        "filename": path.name,
        "device_count": len(devices),
        "group_address_count": len(group_addresses),
        "location_count": len(locations),
        "topology_node_count": len(topology),
        "devices": sorted(device_rows, key=lambda item: tuple(int(x) for x in item["address"].split("."))),
        "topology": _build_topology(
            topology, devices, segments, policies, line_media
        ),
        "group_addresses": rows,
        "group_ranges": range_names(project.get("group_ranges") or {}),
        "buildings": _building_tree(locations, project.get("functions") or {}, devices,
                                    project.get("communication_objects", {}) or {}),
        "detected": _detect(project, path, password),
    }


def _detect(project: dict[str, Any], path: Path, password: str | None) -> dict[str, Any]:
    """Funktionen und Taster erkennen, dazu die geänderten Taster-Parameter (Szenennummer, langer Druck …)."""
    detected = detect_functions(project)
    devices = project.get("devices") or {}
    try:
        wanted = {b["address"]: devices[b["address"]] for b in detected["buttons"] if b["address"] in devices}
        attach_parameters(detected, read_parameters(path, password, wanted))
    except Exception:  # Parameter sind eine Zugabe – der Import darf daran nicht scheitern
        logging.getLogger(__name__).exception("Taster-Parameter konnten nicht gelesen werden")
    return detected
