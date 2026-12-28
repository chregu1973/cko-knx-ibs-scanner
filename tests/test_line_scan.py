"""Linienscan: keine verlorenen Abfragen an einer Schnittstelle mit nur einem Sendepuffer."""

import asyncio

import pytest
from fastapi.testclient import TestClient
from xknx import XKNX
from xknx.cemi import CEMIFrame, CEMILData, CEMIMessageCode
from xknx.telegram import IndividualAddress, Telegram, apci, tpci

from cko_ibs import main
from cko_ibs.bus_connection import BusConnection
from cko_ibs.serial_cemi import serialize_sending

ADDRESSES = [f"1.1.{number}" for number in range(10, 21)]
PRESENT = set(ADDRESSES) - {"1.1.19"}


class SingleBufferInterface:
    """Ein neues Telegramm vor der Bestätigung überschreibt das noch nicht gesendete."""

    def __init__(self, xknx: XKNX, refusing: str | None = None, delay: float = 0.002) -> None:
        self.xknx, self.refusing, self.delay = xknx, refusing, delay
        self.buffer: CEMIFrame | None = None
        self.overwritten = 0
        self.confirm = True
        self.tasks: set[asyncio.Task] = set()
        self.sending: asyncio.Task | None = None

    def _run(self, coroutine) -> asyncio.Task:
        task = asyncio.create_task(coroutine)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return task

    async def send_cemi(self, cemi: CEMIFrame) -> None:
        self.overwritten += self.buffer is not None
        self.buffer = cemi
        if self.sending is None or self.sending.done():
            self.sending = self._run(self._send())

    async def _send(self) -> None:
        while self.buffer is not None:
            await asyncio.sleep(self.delay)
            frame, self.buffer = self.buffer, None
            if not self.confirm:
                continue
            self.xknx.cemi_handler.handle_cemi_frame(CEMIFrame(code=CEMIMessageCode.L_DATA_CON, data=frame.data))
            telegram = frame.data.telegram()
            address = str(telegram.destination_address)
            if address in PRESENT and isinstance(telegram.payload, apci.DeviceDescriptorRead):
                self._run(self._answer(address, telegram.tpci.sequence_number))

    async def _answer(self, address: str, sequence: int) -> None:
        answers = [(tpci.TDisconnect(), None)] if address == self.refusing else [
            (tpci.TAck(sequence), None), (tpci.TDataConnected(0), apci.DeviceDescriptorResponse(0, 0x0701))]
        for control, payload in answers:
            await asyncio.sleep(self.delay)
            data = CEMILData.init_from_telegram(Telegram(
                destination_address=self.xknx.current_address, source_address=IndividualAddress(address),
                tpci=control, payload=payload))
            self.xknx.cemi_handler.handle_cemi_frame(CEMIFrame(code=CEMIMessageCode.L_DATA_IND, data=data))


def _bus(refusing: str | None = None) -> tuple[BusConnection, SingleBufferInterface]:
    xknx = serialize_sending(XKNX())
    xknx.current_address = IndividualAddress("1.1.250")
    interface = SingleBufferInterface(xknx, refusing)
    xknx.knxip_interface = interface
    xknx.started.set()
    bus = BusConnection()
    bus.xknx = xknx
    return bus, interface


@pytest.mark.parametrize("parallel", [1, 2, 4])
async def test_scan_finds_every_device(parallel: int) -> None:
    bus, interface = _bus()
    found = set()
    for index in range(0, len(ADDRESSES), parallel):
        group = ADDRESSES[index:index + parallel]
        results = await asyncio.gather(*(bus.scan_address(address, 0.4) for address in group))
        found |= {address for address, online in zip(group, results) if online}
    assert found == PRESENT
    assert interface.overwritten == 0


async def test_coupler_at_address_zero_is_found(monkeypatch) -> None:
    monkeypatch.setitem(globals(), "PRESENT", {"1.1.0"})
    bus, _ = _bus()
    assert await bus.scan_address("1.1.0", 0.4) is True


async def test_device_that_refuses_the_connection_counts_as_found() -> None:
    bus, _ = _bus(refusing="1.1.12")
    assert await bus.scan_address("1.1.12", 0.3) is True


async def test_missing_confirmation_is_an_error_and_not_a_free_address(monkeypatch) -> None:
    monkeypatch.setattr("xknx.cemi.cemi_handler.REQUEST_TO_CONFIRMATION_TIMEOUT", 0.05)
    bus, interface = _bus()
    interface.confirm = False
    with pytest.raises(RuntimeError, match="nicht möglich"):
        await bus.scan_address("1.1.10", 0.3)


def test_scan_route_checks_input_and_connection() -> None:
    client = TestClient(main.app)
    assert client.post("/api/knx/scan-address", json={"address": "1.1.1"}).status_code == 409
    assert client.post("/api/knx/scan-address", json={"address": "1.1.1", "wait_seconds": 99}).status_code == 422
