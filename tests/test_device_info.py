"""Geräteinfo: alte Geräte ohne Eigenschaften liefern trotzdem, was sie können."""

import asyncio

import pytest
from xknx import XKNX
from xknx.cemi import CEMIFrame, CEMILData, CEMIMessageCode
from xknx.telegram import IndividualAddress, Telegram, apci, tpci

from cko_ibs import bus_connection
from cko_ibs.bus_connection import BusConnection
from cko_ibs.serial_cemi import serialize_sending

DEVICE = IndividualAddress("1.1.10")


class Device:
    """Gerät mit Maske, Eigenschaften {(Objekt, PID): Daten} und Speicher {(Adresse, Länge): Daten}."""

    def __init__(self, xknx, mask, properties=None, memory=None, on_unknown="silent") -> None:
        self.xknx, self.mask, self.on_unknown = xknx, mask, on_unknown
        self.properties, self.memory = properties or {}, memory or {}
        self.requests: list[apci.APCI] = []
        self.sequence = 0
        self.tasks: set[asyncio.Task] = set()

    def _receive(self, code, data) -> None:
        asyncio.get_running_loop().call_soon(
            self.xknx.cemi_handler.handle_cemi_frame, CEMIFrame(code=code, data=data))

    def _send(self, control, payload=None) -> None:
        self._receive(CEMIMessageCode.L_DATA_IND, CEMILData.init_from_telegram(Telegram(
            destination_address=self.xknx.current_address, source_address=DEVICE, tpci=control, payload=payload)))

    async def send_cemi(self, cemi: CEMIFrame) -> None:
        self._receive(CEMIMessageCode.L_DATA_CON, cemi.data)
        telegram = cemi.data.telegram()
        request = telegram.payload
        if isinstance(telegram.tpci, tpci.TConnect):
            self.sequence = 0
        if not isinstance(telegram.tpci, tpci.TDataConnected) or self.mask is None:
            return
        self.requests.append(request)
        answer = None
        if isinstance(request, apci.DeviceDescriptorRead):
            answer = apci.DeviceDescriptorResponse(0, self.mask)
        elif isinstance(request, apci.PropertyValueRead):
            data = self.properties.get((request.object_index, request.property_id))
            if data is not None:
                answer = apci.PropertyValueResponse(
                    object_index=request.object_index, property_id=request.property_id,
                    count=1, start_index=1, data=data)
        elif isinstance(request, apci.MemoryRead):
            data = self.memory.get((request.address, request.count))
            if data is not None:
                answer = apci.MemoryResponse(address=request.address, data=data)
        if answer is None and self.on_unknown == "disconnect":
            self._send(tpci.TDisconnect())
            return
        self._send(tpci.TAck(telegram.tpci.sequence_number))
        if answer is not None:
            self._send(tpci.TDataConnected(self.sequence), answer)
            self.sequence = self.sequence + 1 & 0xF


def _bus(mask, **options) -> tuple[BusConnection, Device]:
    xknx = serialize_sending(XKNX())
    xknx.current_address = IndividualAddress("1.1.250")
    device = Device(xknx, mask, **options)
    xknx.knxip_interface = device
    xknx.started.set()
    bus = BusConnection()
    bus.xknx = xknx
    return bus, device


@pytest.fixture(autouse=True)
def short_wait(monkeypatch) -> None:
    monkeypatch.setattr(bus_connection, "DEVICE_ANSWER_SECONDS", 0.1, raising=False)


@pytest.mark.parametrize("on_unknown", ["silent", "disconnect"])
@pytest.mark.parametrize("mask", [0x0010, 0x0011, 0x0012, 0x0013])
async def test_bcu1_is_read_from_memory(mask: int, on_unknown: str) -> None:
    bus, device = _bus(mask, memory={(0x0104, 4): bytes.fromhex("04 1234 12")}, on_unknown=on_unknown)
    info = await bus.read_device_info("1.1.10")
    assert info["mask_version"] == f"0x{mask:04X}"
    assert info["manufacturer_name"] == "Albrecht Jung"
    assert info["application"] == "0x1234 · V1.2"
    assert info["quality"] == "partial"
    assert "BCU 1" in info["note"]
    assert not any(isinstance(request, apci.PropertyValueRead) for request in device.requests)


@pytest.mark.parametrize("on_unknown", ["silent", "disconnect"])
async def test_bcu2_falls_back_to_memory(on_unknown: str) -> None:
    bus, _ = _bus(0x0021, on_unknown=on_unknown,
                  memory={(0x0101, 2): b"\x00\x08", (0x0103, 5): bytes.fromhex("0008 2001 21")})
    info = await bus.read_device_info("1.1.10")
    assert info["manufacturer_name"] == "GIRA Giersiepen"
    assert info["application"] == "0x2001 · V2.1"


async def test_bcu2_with_properties() -> None:
    bus, _ = _bus(0x0020, on_unknown="disconnect", properties={
        (0, 11): bytes.fromhex("000801020304"), (0, 12): b"\x00\x08", (3, 13): bytes.fromhex("0008 2001 21")})
    info = await bus.read_device_info("1.1.10")
    assert info["serial_number"] == "00-08-01-02-03-04"
    assert info["manufacturer_name"] == "GIRA Giersiepen"
    assert info["application"] == "0x2001 · V2.1"


async def test_bim_m112_7_0_is_read_from_memory() -> None:
    bus, _ = _bus(0x0700, memory={(0xB607, 9): b"ABC123\x00\x00\x00", (0xB61A, 6): bytes.fromhex("000101020304"),
                                  (0xB6E5, 5): bytes.fromhex("0001 7001 10")})
    info = await bus.read_device_info("1.1.10")
    assert (info["order_info"], info["serial_number"], info["manufacturer_name"]) == (
        "ABC123", "00-01-01-02-03-04", "Siemens")


@pytest.mark.parametrize("on_unknown", ["silent", "disconnect"])
@pytest.mark.parametrize("mask", [0x0012, 0x0021, 0x0701, 0x0910])
async def test_mask_is_kept_when_nothing_else_answers(mask: int, on_unknown: str) -> None:
    bus, _ = _bus(mask, on_unknown=on_unknown)
    info = await bus.read_device_info("1.1.10")
    assert info["mask_version"] == f"0x{mask:04X}"
    assert info["quality"] == "basic"


async def test_erased_memory_is_not_shown() -> None:
    bus, _ = _bus(0x0012, memory={(0x0104, 4): b"\xff" * 4})
    info = await bus.read_device_info("1.1.10")
    assert info["manufacturer_id"] is None and info["application"] is None


async def test_missing_device_still_times_out(monkeypatch) -> None:
    monkeypatch.setattr("xknx.management.management.MANAGAMENT_ACK_TIMEOUT", 0.05)
    bus, _ = _bus(None)
    with pytest.raises(TimeoutError):
        await bus.read_device_info("1.1.10")
