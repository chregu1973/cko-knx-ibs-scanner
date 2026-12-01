"""Taster-Parameter: Texte aus der Applikation, Ein-/Ausblenden nach choose/when, Zuordnung zur Taste."""

from xml.etree import ElementTree

from cko_ibs.parameters import _Application, _test, attach_parameters

APP = "M-0001_A-0001-01-0000"
XML = f"""<KNX xmlns="http://knx.org/xml/project/21"><ManufacturerData><Manufacturer><ApplicationPrograms>
<ApplicationProgram Id="{APP}"><Static>
  <ParameterTypes>
    <ParameterType Id="{APP}_PT-Fn"><TypeRestriction Base="Value">
      <Enumeration Id="{APP}_PT-Fn_EN-0" Value="0" Text="Schalten"/><Enumeration Id="{APP}_PT-Fn_EN-1" Value="1" Text="Szene"/>
    </TypeRestriction></ParameterType>
    <ParameterType Id="{APP}_PT-Sz"><TypeRestriction Base="Value">
      <Enumeration Id="{APP}_PT-Sz_EN-14" Value="14" Text="Szene 15"/>
    </TypeRestriction></ParameterType>
  </ParameterTypes>
  <Parameters>
    <Parameter Id="{APP}_P-1" ParameterType="{APP}_PT-Fn" Text="Funktion Taste" Value="0"/>
    <Parameter Id="{APP}_P-2" ParameterType="{APP}_PT-Sz" Text="Szenennummer" Value="0"/>
    <Parameter Id="{APP}_P-3" ParameterType="{APP}_PT-Fn" Text="Wert alt" Value="0"/>
  </Parameters>
  <ParameterRefs>
    <ParameterRef Id="{APP}_P-1_R-1" RefId="{APP}_P-1"/>
    <ParameterRef Id="{APP}_P-2_R-2" RefId="{APP}_P-2"/>
    <ParameterRef Id="{APP}_P-3_R-3" RefId="{APP}_P-3"/>
  </ParameterRefs>
</Static><Dynamic>
  <ParameterBlock Id="{APP}_PB-1" Text="Taste 1, links">
    <ParameterRefRef RefId="{APP}_P-1_R-1"/>
    <choose ParamRefId="{APP}_P-1_R-1">
      <when test="1"><ParameterRefRef RefId="{APP}_P-2_R-2"/></when>
      <when default="true"><ParameterRefRef RefId="{APP}_P-3_R-3"/></when>
    </choose>
  </ParameterBlock>
</Dynamic></ApplicationProgram>
</ApplicationPrograms></Manufacturer></ManufacturerData>
<Languages><Language Identifier="de-DE"/></Languages></KNX>"""


def _app() -> _Application:
    return _Application(ElementTree.fromstring(XML), APP)


def test_conditions() -> None:
    assert _test("1", "1") and _test("0 1 2", "2") and not _test("0 1", "3")
    assert _test("!=1", "0") and _test("<3", "2") and _test(">=5", "5") and not _test(">5", "5")


def test_texts_enumerations_and_page() -> None:
    described = _app().describe("P-2_R-2", "14")
    assert described == {"name": "Szenennummer", "value": "Szene 15", "page": "Taste 1, links"}


def test_hidden_values_are_dropped() -> None:
    app = _app()
    # Funktion = Szene → Szenennummer sichtbar, alter «Wert» ausgeblendet
    visible = app.visible({"": {"P-1_R-1": "1", "P-2_R-2": "14", "P-3_R-3": "1"}})
    assert visible[""] >= {"P-1_R-1", "P-2_R-2"} and "P-3_R-3" not in visible[""]
    # ohne gespeicherten Wert gilt der Standard (0 = Schalten) → Szenennummer ausgeblendet
    assert "P-2_R-2" not in app.visible({"": {}})[""]


def test_parameters_attach_to_matching_key_and_device() -> None:
    detected = {"buttons": [{"address": "1.1.10", "keys": [
        {"key": "1", "number": 1, "side": "links", "modules": []},
        {"key": "2", "number": 2, "side": "", "modules": ["MD-1_M-2_MI-1"]},
    ]}]}
    attach_parameters(detected, {"1.1.10": [
        {"name": "Szenennummer", "value": "Szene 15", "page": "Taste 1, links", "module": ""},
        {"name": "Taster Funktion", "value": "Szene", "page": "Taste", "module": "MD-1_M-2_MI-1"},
        {"name": "Funktion Taste", "value": "Wert", "page": "Taste 3, links", "module": ""},  # Taste gibt es nicht
        {"name": "Helligkeit", "value": "80", "page": "LED", "module": ""},
        {"name": "Zusätzlicher Name für Kommunikationsobjekt", "value": "I", "page": "Taste", "module": "MD-1_M-2_MI-1"},
    ]})
    button = detected["buttons"][0]
    assert button["keys"][0]["parameters"] == [{"name": "Szenennummer", "value": "Szene 15"}]
    assert button["keys"][1]["parameters"] == [{"name": "Taster Funktion", "value": "Szene"}]
    assert button["parameters"] == [{"name": "Helligkeit", "value": "80", "page": "LED"}]
