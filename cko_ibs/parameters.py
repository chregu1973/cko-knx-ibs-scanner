"""Geänderte Geräteparameter aus dem ETS-Projekt lesbar machen – für das Taster-Abbild.

Im Projekt (0.xml) stehen je Gerät nur die Parameter, die vom Standard abweichen
(`ParameterInstanceRef RefId=… Value=…`). Was sie bedeuten, steht in der Applikation des Herstellers im
Archiv (`M-xxxx/M-xxxx_A-….xml`): Parametername, Aufzählungstexte («768» → «Szene», «14» → «Szene 15»)
und die Parameterseite («Taste 2»). Gelesen werden nur die angefragten Geräte (Taster), jede
Applikation einmal.

Grenze: Die ETS blendet Parameter je nach Einstellung ein und aus; diese Regeln werden nicht ausgewertet.
Gezeigt wird, was im Projekt vom Standard abweicht – dabei kann ein Wert stehen, der zurzeit ausgeblendet ist.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from xknxproject.zip.extractor import extract

_MODULE = re.compile(r"^(MD-\d+)_M-\d+_MI-\d+_")
_PLACEHOLDER = re.compile(r"\{\{.*?\}\}")


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


class _Application:
    """Parameter, Aufzählungen und Parameterseiten einer Applikation (deutsch, sonst Standardtext)."""

    def __init__(self, root: ElementTree.Element, app_id: str) -> None:
        self.app_id = app_id
        translations: dict[str, dict[str, str]] = {}
        fallback: dict[str, dict[str, str]] = {}
        for language in root.iter():
            if _local(language.tag) != "Language":
                continue
            identifier = (language.get("Identifier") or "").lower()
            target = translations if identifier.startswith("de") else fallback if identifier.startswith("en") else None
            if target is None:
                continue
            for item in language.iter():
                if _local(item.tag) == "TranslationElement":
                    target[item.get("RefId") or ""] = {t.get("AttributeName") or "": t.get("Text") or "" for t in item}
        self._de, self._en = translations, fallback

        self.params: dict[str, ElementTree.Element] = {}
        self.refs: dict[str, ElementTree.Element] = {}
        self.enums: dict[str, dict[str, str]] = {}
        self.blocks: dict[str, str] = {}  # ParameterRef-Id → Parameterseite («Taste 2»)
        for element in root.iter():
            tag = _local(element.tag)
            if tag in ("Parameter", "UnionParameter"):
                self.params[element.get("Id") or ""] = element
            elif tag == "ParameterRef":
                self.refs[element.get("Id") or ""] = element
            elif tag == "ParameterType":
                values = {e.get("Value") or "": self.text(e) for e in element.iter() if _local(e.tag) == "Enumeration"}
                if values:
                    self.enums[element.get("Id") or ""] = values
        self.main_dynamic: ElementTree.Element | None = None
        self.module_dynamics: dict[str, ElementTree.Element] = {}  # «MD-1» → Dynamic der Moduldefinition
        for element in root.iter():
            tag = _local(element.tag)
            if tag == "ApplicationProgram":
                self.main_dynamic = next((c for c in element if _local(c.tag) == "Dynamic"), None)
            elif tag == "ModuleDef":
                dynamic = next((c for c in element if _local(c.tag) == "Dynamic"), None)
                if dynamic is not None:
                    self.module_dynamics[self._short(element.get("Id") or "")] = dynamic
            if tag == "Dynamic":
                self._walk_dynamic(element, [])

    def _short(self, identifier: str) -> str:
        return identifier[len(self.app_id) + 1:] if identifier.startswith(self.app_id + "_") else identifier

    def _default(self, ref_short: str) -> str:
        ref = self.refs.get(f"{self.app_id}_{ref_short}")
        if ref is None:
            return ""
        if ref.get("Value") is not None:
            return ref.get("Value") or ""
        parameter = self.params.get(ref.get("RefId") or "")
        return (parameter.get("Value") or "") if parameter is not None else ""

    def visible(self, scoped: dict[str, dict[str, str]]) -> dict[str, set[str]] | None:
        """Sichtbare Parameter je Geltungsbereich nach den choose/when-Regeln der Applikation; None ohne Regeln."""
        if self.main_dynamic is None:
            return None
        refs: set[str] = set()
        modules: set[str] = set()
        self._evaluate(self.main_dynamic, scoped.get("", {}), refs, modules)
        result = {"": refs}
        for instance, values in scoped.items():
            if not instance:
                continue
            definition, module_id = instance.split("_")[0], "_".join(instance.split("_")[:2])
            dynamic = self.module_dynamics.get(definition)
            # Modul im Hauptteil ausgeblendet → alle Werte dieser Instanz ausgeblendet (verschachtelte Module: offen)
            if dynamic is None or (module_id not in modules and any(m.startswith(definition + "_M-") for m in modules)):
                result[instance] = set() if dynamic is not None else set(values)
                continue
            module_refs: set[str] = set()
            self._evaluate(dynamic, values, module_refs, set())
            result[instance] = module_refs
        return result

    def _evaluate(self, element: ElementTree.Element, values: dict[str, str], refs: set[str], modules: set[str]) -> None:
        for child in element:
            tag = _local(child.tag)
            if tag == "ParameterRefRef":
                refs.add(self._short(child.get("RefId") or ""))
            elif tag == "Module":
                modules.add(self._short(child.get("Id") or ""))
            elif tag == "choose":
                ref_short = self._short(child.get("ParamRefId") or "")
                value = values.get(ref_short, self._default(ref_short))
                whens = [c for c in child if _local(c.tag) == "when"]
                matched = [w for w in whens if w.get("test") is not None and _test(w.get("test") or "", value)]
                for when in matched or [w for w in whens if (w.get("default") or "").lower() == "true"]:
                    self._evaluate(when, values, refs, modules)
            else:
                self._evaluate(child, values, refs, modules)

    def text(self, element: ElementTree.Element, attribute: str = "Text") -> str:
        identifier = element.get("Id") or ""
        value = (self._de.get(identifier, {}).get(attribute) or element.get(attribute)
                 or self._en.get(identifier, {}).get(attribute) or "")
        return re.sub(r"\s+", " ", _PLACEHOLDER.sub("", value)).strip(" :")

    def _walk_dynamic(self, element: ElementTree.Element, path: list[str]) -> None:
        for child in element:
            tag = _local(child.tag)
            if tag in ("Channel", "ParameterBlock"):
                label = self.text(child) or self.text(child, "Name")
                self._walk_dynamic(child, [*path, label] if label else path)
            elif tag == "ParameterRefRef":
                self.blocks.setdefault(child.get("RefId") or "", " › ".join(path))
            else:
                self._walk_dynamic(child, path)

    def describe(self, ref_short: str, value: str) -> dict[str, str] | None:
        ref = self.refs.get(f"{self.app_id}_{ref_short}")
        if ref is None or (ref.get("Access") or "").lower() == "none":
            return None
        parameter = self.params.get(ref.get("RefId") or "")
        if parameter is None or (parameter.get("Access") or "").lower() == "none":
            return None
        name = self.text(ref) or self.text(parameter)
        if not name:
            return None
        values = self.enums.get(parameter.get("ParameterType") or "", {})
        return {"name": name, "value": values.get(value, value), "page": self.blocks.get(ref.get("Id") or "", "")}


def _test(test: str, value: str) -> bool:
    """when-Bedingung der ETS: Liste von Werten («0 1 2») oder Vergleich («!=1», «<3», «>=5»)."""
    for token in test.split():
        match = re.fullmatch(r"(!=|<=|>=|<|>|=)?(.+)", token)
        operator, expected = (match.group(1) or "=", match.group(2)) if match else ("=", token)
        try:
            left, right = float(value), float(expected)
        except ValueError:
            left, right = value, expected  # type: ignore[assignment]
            if operator not in ("=", "!="):
                continue
        if {"=": left == right, "!=": left != right, "<": left < right, ">": left > right,
                "<=": left <= right, ">=": left >= right}[operator]:
            return True
    return False


def read_parameters(path: Path, password: str | None, devices: dict[str, dict[str, Any]]) -> dict[str, list[dict[str, str]]]:
    """Geänderte Parameter je Gerät: {physikalische Adresse: [{name, value, page, module}]}.

    `devices`: {Adresse: Gerät aus xknxproject} – nur diese werden gelesen (z. B. Taster)."""
    if not devices:
        return {}
    wanted = {str(device.get("individual_address") or address): str(device.get("application") or "")
              for address, device in devices.items() if device.get("application")}
    result: dict[str, list[dict[str, str]]] = {}
    with extract(path, password or None) as contents:
        with contents.open_project_0() as project_file:
            values = _instance_values(ElementTree.parse(project_file).getroot(), wanted)
        applications: dict[str, _Application | None] = {}
        for address, app_id in wanted.items():
            if address not in values:
                continue
            if app_id not in applications:
                applications[app_id] = _load_application(contents, app_id)
            application = applications[app_id]
            if application is None:
                continue
            # Werte je Geltungsbereich: Gerät ("") oder Modulinstanz («MD-1_M-2_MI-1»), Schlüssel = Definition
            scoped: dict[str, dict[str, str]] = {}
            entries = []
            for ref_id, value in values[address]:
                short = ref_id[len(app_id) + 1:] if ref_id.startswith(app_id + "_") else ref_id
                module = _MODULE.match(short)
                # Parameter in Modulen: «MD-1_M-2_MI-1_UP-3232_R-2425» → Definition «MD-1_UP-3232_R-2425»
                definition = f"{module.group(1)}_{short[module.end():]}" if module else short
                instance = short[:module.end() - 1] if module else ""
                scoped.setdefault(instance, {})[definition] = value
                entries.append((instance, definition, value))
            visible = application.visible(scoped)
            rows = []
            for instance, definition, value in entries:
                if visible is not None and definition not in visible.get(instance, set()):
                    continue  # in der ETS zurzeit ausgeblendet (alter Wert einer anderen Einstellung)
                described = application.describe(definition, value)
                if described:
                    described["module"] = instance
                    rows.append(described)
            if rows:
                result[address] = rows
    return result


def _instance_values(root: ElementTree.Element, wanted: dict[str, str]) -> dict[str, list[tuple[str, str]]]:
    """ParameterInstanceRefs der gewünschten Geräte aus 0.xml (Adresse aus Bereich/Linie/Gerät)."""
    found: dict[str, list[tuple[str, str]]] = {}
    for area in root.iter():
        if _local(area.tag) != "Area":
            continue
        for line in area:
            if _local(line.tag) != "Line":
                continue
            for device in line.iter():
                if _local(device.tag) != "DeviceInstance" or device.get("Address") is None:
                    continue
                address = f"{area.get('Address')}.{line.get('Address')}.{device.get('Address')}"
                if address not in wanted:
                    continue
                refs = next((c for c in device if _local(c.tag) == "ParameterInstanceRefs"), None)
                if refs is not None:
                    found[address] = [(r.get("RefId") or "", r.get("Value") or "") for r in refs]
    return found


def _load_application(contents: Any, app_id: str) -> _Application | None:
    manufacturer = app_id.split("_")[0]
    try:
        with (contents.root_path / manufacturer / f"{app_id}.xml").open("rb") as file:
            return _Application(ElementTree.parse(file).getroot(), app_id)
    except (FileNotFoundError, KeyError, ElementTree.ParseError):
        return None


_KEY_WORD = r"(?:taste|tasten|key|button|wippe|rocker|kanal|eingang|input|t)"
_SIDES = ("links", "rechts", "oben", "unten")
_SKIP = re.compile(r"zusätzlicher name|name für kommunikationsobjekt", re.IGNORECASE)


def attach_parameters(detected: dict[str, Any], parameters: dict[str, list[dict[str, str]]]) -> None:
    """Parameter an Tasten des Taster-Abbilds hängen: über den Parameterblock (modulare Applikationen) oder
    die Parameterseite («Taste 1, links»). Was keiner vorhandenen Taste gehört, wird Geräteparameter."""
    for button in detected.get("buttons") or []:
        rows = [row for row in parameters.get(button["address"], []) if not _SKIP.search(row["name"])]
        if not rows:
            continue
        keys = button.get("keys") or []
        for key in keys:
            key["parameters"] = []
        device_rows = []
        for row in rows:
            target = None
            if row.get("module"):
                target = next((key for key in keys if row["module"] in (key.get("modules") or [])), None)
            elif row.get("page"):
                target = _key_for_page(keys, row["page"])
            if target is not None:
                target["parameters"].append({"name": row["name"], "value": row["value"]})
            elif not _belongs_to_missing_key(row.get("page") or "", keys):
                device_rows.append({"name": row["name"], "value": row["value"], "page": row.get("page") or ""})
        button["parameters"] = device_rows


def _key_for_page(keys: list[dict[str, Any]], page: str) -> dict[str, Any] | None:
    page_lower = page.lower()
    page_side = next((side for side in _SIDES if re.search(rf"\b{side}\b", page_lower)), "")
    candidates = [key for key in keys if key.get("number") is not None
                  and re.search(rf"\b{_KEY_WORD}\s*{key['number']}\b", page_lower)]
    if not candidates:
        return None
    if page_side:
        same_side = [key for key in candidates if key.get("side") == page_side]
        if same_side:
            return same_side[0]
        if any(key.get("side") for key in candidates):
            return None  # Seite gehört zu einer anderen Wippenhälfte
    return candidates[0]


def _belongs_to_missing_key(page: str, keys: list[dict[str, Any]]) -> bool:
    """Parameterseite einer Taste, die im Abbild nicht vorkommt (z. B. Taste 3/4 bei «Anzahl Tasten = 2»)."""
    match = re.search(rf"\b{_KEY_WORD}\s*(\d+)\b", page.lower())
    return bool(match) and not any(key.get("number") == int(match.group(1)) for key in keys)
