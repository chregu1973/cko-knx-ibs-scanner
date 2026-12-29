"""Funktionserkennung: Typ, Gruppierung, Raum und Taster-Abbild aus einem kleinen Musterprojekt."""

from cko_ibs.functions import _clean_name, detect_functions
from cko_ibs.project_reader import _building_tree, floor_level

W = {"read": False, "write": True, "communication": True, "transmit": False, "update": False, "read_on_init": False}
S = {"read": True, "write": False, "communication": True, "transmit": True, "update": False, "read_on_init": False}
T = {"read": False, "write": True, "communication": True, "transmit": True, "update": True, "read_on_init": False}


def _obj(device, number, text, function_text, links, flags, main=None, sub=None):
    return {
        "name": text, "number": number, "text": text, "function_text": function_text, "description": "",
        "device_address": device, "device_application": None, "module_def": None, "channel": None,
        "dpts": [{"main": main, "sub": sub}] if main else [], "object_size": "", "group_address_links": links,
        "flags": flags, "dpas": None, "text_parameter": None,
    }


def _ga(address, name, main=None, sub=None):
    return {"name": name, "identifier": address, "raw_address": 0, "address": address, "project_uid": None,
            "dpt": {"main": main, "sub": sub} if main else None, "data_secure": False,
            "communication_object_ids": [], "description": "", "comment": ""}


def _project():
    objects = {
        # Dimmaktor im Verteiler, Kanal A: Schalten, Dimmen, Wert, Status
        "d1": _obj("1.1.1", 0, "Ausgang A", "Schalten", ["1/1/0"], W, 1, 1),
        "d2": _obj("1.1.1", 1, "Ausgang A", "Dimmen relativ", ["1/1/1"], W, 3, 7),
        "d3": _obj("1.1.1", 2, "Ausgang A", "Helligkeitswert", ["1/1/2"], W, 5, 1),
        "d4": _obj("1.1.1", 3, "Ausgang A", "Status Schalten", ["1/1/3"], S, 1, 1),
        # Schaltaktor: Kanal A Steckdose, Kanal B Licht (nur über den Namen unterscheidbar)
        "s1": _obj("1.1.2", 0, "Ausgang A", "Schalten", ["1/2/0"], W, 1, 1),
        "s2": _obj("1.1.2", 1, "Ausgang B", "Schalten", ["1/2/1", "1/9/0"], W, 1, 1),
        "s3": _obj("1.1.2", 2, "Ausgang C", "Schalten", ["1/2/2", "1/9/0"], W, 1, 1),
        # Jalousieaktor: Auf/Ab, Stopp, Position, Lamelle, Status
        "j1": _obj("1.1.3", 0, "Ausgang A", "Jalousie Auf-Ab fahren", ["2/1/0"], W, 1),
        "j2": _obj("1.1.3", 1, "Ausgang A", "Lamellenverst./Stopp Auf-Ab", ["2/1/1"], W, 1),
        "j3": _obj("1.1.3", 2, "Ausgang A", "Position anfahren", ["2/1/2"], W),
        "j4": _obj("1.1.3", 3, "Ausgang A", "Lamelle anfahren", ["2/1/3"], W),
        "j5": _obj("1.1.3", 4, "Ausgang A", "Telegr. Status Position", ["2/1/4"], S),
        # Taster in der Küche
        "t1": _obj("1.1.10", 0, "Taste 1, links", "EIN/AUS, Dimmen", ["1/1/0", "1/1/3"], T, 1),
        "t2": _obj("1.1.10", 1, "Taste 1, rechts", "EIN/AUS, Dimmen", ["1/1/0", "1/1/3"], T, 1),
        "t3": _obj("1.1.10", 2, "Taste 2", "AUF/AB, Jalousie", ["2/1/0"], T, 1, 8),
        "t4": _obj("1.1.10", 3, "Taste 3, links", "EIN/AUS, Schalten", ["1/5/0"], T, 1),  # niemand hört zu
    }
    gas = {
        "1/1/0": _ga("1/1/0", "LE_EG_Küche Spots e/a", 1, 1), "1/1/1": _ga("1/1/1", "LE_EG_Küche Spots dim", 3, 7),
        "1/1/2": _ga("1/1/2", "LE_EG_Küche Spots wert", 5, 1), "1/1/3": _ga("1/1/3", "LE_EG_Küche Spots status", 1, 1),
        "1/2/0": _ga("1/2/0", "Küche Steckdose Insel", 1, 1), "1/2/1": _ga("1/2/1", "Küche Licht Decke", 1, 1),
        "1/2/2": _ga("1/2/2", "Küche Licht Wand", 1, 1), "1/9/0": _ga("1/9/0", "Küche Licht alle", 1, 1),
        "2/1/0": _ga("2/1/0", "Küche Storen Süd auf/ab", 1, 8), "2/1/1": _ga("2/1/1", "Küche Storen Süd stopp", 1, 7),
        "2/1/2": _ga("2/1/2", "Küche Storen Süd position", 5, 1), "2/1/3": _ga("2/1/3", "Küche Storen Süd lamelle", 5, 1),
        "2/1/4": _ga("2/1/4", "Küche Storen Süd status position", 5, 1), "1/5/0": _ga("1/5/0", "Küche Reserve", 1, 1),
    }
    devices = {
        "1.1.1": {"name": "Dimmaktor 4fach", "hardware_name": "Universal-Dimmaktor", "communication_object_ids": ["d1", "d2", "d3", "d4"], "channels": {}},
        "1.1.2": {"name": "Schaltaktor 8fach", "hardware_name": "Schaltaktor", "communication_object_ids": ["s1", "s2", "s3"], "channels": {}},
        "1.1.3": {"name": "Jalousieaktor 4fach", "hardware_name": "Jalousieaktor", "communication_object_ids": ["j1", "j2", "j3", "j4", "j5"], "channels": {}},
        "1.1.10": {"name": "Taster 4fach", "hardware_name": "Tastsensor", "communication_object_ids": ["t1", "t2", "t3", "t4"], "channels": {}},
    }
    for object_id, obj in objects.items():
        for address in obj["group_address_links"]:
            gas[address]["communication_object_ids"].append(object_id)
    locations = {"b": {"type": "Building", "identifier": "b", "name": "Haus", "devices": [], "functions": [], "spaces": {
        "eg": {"type": "Floor", "identifier": "eg", "name": "EG", "devices": [], "functions": [], "spaces": {
            "kueche": {"type": "Room", "identifier": "kueche", "name": "Küche", "number": "", "devices": ["1.1.10"], "functions": [], "spaces": {
                "uv": {"type": "DistributionBoard", "identifier": "uv", "name": "UV", "devices": ["1.1.1", "1.1.2", "1.1.3"], "functions": [], "spaces": {}},
            }},
        }}}}}
    return {"group_addresses": gas, "communication_objects": objects, "devices": devices, "functions": {},
            "group_ranges": {}, "locations": locations}


def _by_name(result):
    return {fn["name"]: fn for fn in result["functions"]}


def test_dimmer_channel_becomes_one_function_in_room_of_push_button() -> None:
    result = detect_functions(_project())
    spots = _by_name(result)["Spots"]
    assert spots["kind"] == "licht_dimmbar" and spots["confidence"] >= 90
    assert spots["room"] == "kueche" and spots["room_reason"] == "Taster/Sensor im Raum"
    assert {ga["address"]: ga["role"] for ga in spots["group_addresses"]} == {
        "1/1/0": "schalten", "1/1/1": "dimmen", "1/1/2": "wert", "1/1/3": "status"}


def test_blind_with_slat_and_roles() -> None:
    blind = _by_name(detect_functions(_project()))["Storen Süd"]
    assert blind["kind"] == "storen"
    roles = {ga["address"]: ga["role"] for ga in blind["group_addresses"]}
    assert roles == {"2/1/0": "auf_ab", "2/1/1": "stopp", "2/1/2": "position", "2/1/3": "lamelle", "2/1/4": "position_status"}


def test_switch_channels_light_or_socket_from_name_and_group_address() -> None:
    functions = _by_name(detect_functions(_project()))
    assert functions["Steckdose Insel"]["kind"] == "steckdose"
    assert functions["Licht Decke"]["kind"] == "licht"
    group = functions["Licht alle"]
    assert group["source"] == "gruppe" and group["channels"] == 2 and group["kind"] == "licht"
    # die Gruppen-GA gehört nicht zu den einzelnen Kanälen
    assert [ga["address"] for ga in functions["Licht Wand"]["group_addresses"]] == ["1/2/2"]


def test_push_button_image_maps_keys_and_flags_missing_receiver() -> None:
    result = detect_functions(_project())
    (button,) = result["buttons"]
    assert button["room"] == "kueche"
    keys = {(key["key"], key["side"]): key for key in button["keys"]}
    assert keys[("1", "links")]["actions"][0]["function_name"] == "Spots"
    assert keys[("2", "")]["actions"][0]["function_name"] == "Storen Süd"
    assert keys[("3", "links")]["actions"][0]["no_actuator"] is True
    assert keys[("1", "links")]["actions"][0]["no_actuator"] is False
    assert result["rooms"]["kueche"]["buttons"] == [button["id"]]


def test_actuator_counts_as_receiver_even_without_write_flag() -> None:
    project = _project()
    # Projektdaten ohne Schreiben-Flag am Aktorobjekt (ETS zeigt trotzdem «S»)
    project["communication_objects"]["j1"]["flags"] = {**W, "write": False}
    (button,) = detect_functions(project)["buttons"]
    keys = {(key["key"], key["side"]): key for key in button["keys"]}
    assert keys[("2", "")]["actions"][0]["no_actuator"] is False


def test_room_values_temperature_and_humidity() -> None:
    project = _project()
    rtr = {"read": True, "write": False, "communication": True, "transmit": True, "update": False, "read_on_init": False}
    project["communication_objects"].update({
        # Raumbediengerät im Raum: Temperatur und relative Feuchte
        "r1": _obj("1.1.20", 0, "Raumtemperatur", "Istwert", ["0/3/50"], rtr, 9, 1),
        "r2": _obj("1.1.20", 1, "Feuchte", "Messwert", ["0/3/51"], rtr, 9, 7),
        # unbekanntes Gerät ohne Raum: absolute Feuchte
        "k1": _obj("1.1.30", 0, "Kanal 1", "Wert senden", ["0/3/52"], rtr, 14),
    })
    project["devices"]["1.1.20"] = {"name": "Raumbediengerät", "hardware_name": "Raumbediengerät", "communication_object_ids": ["r1", "r2"], "channels": {}}
    project["devices"]["1.1.30"] = {"name": "Gerät", "hardware_name": "Modul X", "communication_object_ids": ["k1"], "channels": {}}
    project["locations"]["b"]["spaces"]["eg"]["spaces"]["kueche"]["devices"].append("1.1.20")
    for address, name, main, sub in (("0/3/50", "UG | Korridor | Temperatur | s-wer", 9, 1),
                                     ("0/3/51", "UG | Korridor | Feuchte % rF | s-wer", 9, 7),
                                     ("0/3/52", "UG | Korridor | Feuchte g/m³ | s-wer", 14, None)):
        project["group_addresses"][address] = _ga(address, name, main, sub)
    functions = detect_functions(project)["functions"]
    climate = next(fn for fn in functions if fn["kind"] == "raumregler")
    assert {ga["address"]: ga["role"] for ga in climate["group_addresses"]} == {"0/3/50": "istwert", "0/3/51": "feuchte"}
    absolute = next(fn for fn in functions if any(ga["address"] == "0/3/52" for ga in fn["group_addresses"]))
    assert absolute["kind"] == "feuchte" and absolute["group_addresses"][0]["role"] == "feuchte"


def test_scene_without_datatype_or_as_counter_becomes_scene_number() -> None:
    from cko_ibs.project_reader import group_address_rows

    send = {"read": False, "write": False, "communication": True, "transmit": True, "update": False, "read_on_init": False}
    objects = {
        "a": {**_obj("1.1.113", 1, "Taste 1: I", "Szene", ["1/0/200"], send), "object_size": "1 Byte", "dpts": []},
        "b": {**_obj("1.1.5", 9, "Ausgang J", "8-Bit-Szene", ["1/0/200"], W), "object_size": "1 Byte",
              "dpts": [{"main": 5, "sub": 10}]},
        "c": {**_obj("1.1.5", 3, "Ausgang C", "Helligkeitswert", ["1/0/9"], W), "object_size": "1 Byte",
              "dpts": [{"main": 5, "sub": 10}]},
    }
    gas = {"1/0/200": {**_ga("1/0/200", "Szenen (1-30) | e"), "communication_object_ids": ["a", "b"]},
           "1/0/9": {**_ga("1/0/9", "Küche Wert"), "communication_object_ids": ["c"]}}
    rows = {row["address"]: row for row in group_address_rows(gas, objects)}
    assert rows["1/0/200"]["dpt"] == "17.001"
    assert rows["1/0/9"]["dpt"] == "5.010"  # ohne «Szene» bleibt es beim Objekt-Datentyp


def test_readable_comes_from_communication_and_read_flag() -> None:
    from cko_ibs.project_reader import group_address_rows

    objects = {
        "a": _obj("1.1.5", 1, "Kanal A", "Ausfall Stellgrösse", ["1/0/1"], S, 1, 5),
        "b": _obj("1.1.5", 2, "Kanal A", "Schalten", ["1/0/2"], W, 1, 1),
        "c": _obj("1.1.5", 3, "Kanal A", "Status", ["1/0/3"], {**S, "communication": False}, 1, 1),
    }
    gas = {address: {**_ga(address, name), "communication_object_ids": ids} for address, name, ids in (
        ("1/0/1", "Ausfall", ["a"]), ("1/0/2", "Licht Status", ["b"]), ("1/0/3", "Ohne K-Flag", ["c"]),
        ("1/0/4", "Gemischt", ["b", "a"]), ("1/0/5", "Nicht verknüpft", []))}
    rows = {row["address"]: row["readable"] for row in group_address_rows(gas, objects)}
    assert rows == {"1/0/1": True, "1/0/2": False, "1/0/3": False, "1/0/4": True, "1/0/5": None}


def test_clean_name_removes_room_floor_and_command_words() -> None:
    room = {"name": "02.04 Büro 1", "number": "", "floor": "2. OG"}
    assert _clean_name("02.04 Büro 1 Downlights | s-ea", room) == "Downlights"
    assert _clean_name("JA_1.UG_-1.6_Sonnenstore Gym_position", None) == "Sonnenstore Gym"


def test_floor_level_and_order_top_to_bottom() -> None:
    assert [floor_level(n) for n in ["UG", "-1. UG", "0. EG", "EG", "1OG", "1. OG", "OG 2", "DG", "7 3. DG (Belvedere)", "Halle"]] == [
        -1, -1, 0, 0, 1, 1, 2, 50, 50, None]
    floors = {name: {"type": "Floor", "name": name, "devices": [], "functions": [], "spaces": {}} for name in ["EG", "1.OG", "UG", "DG"]}
    tree = _building_tree({"b": {"type": "Building", "name": "Haus", "devices": [], "functions": [], "spaces": floors}}, {}, {}, {})
    assert [child["name"] for child in tree[0]["children"]] == ["DG", "1.OG", "EG", "UG"]
