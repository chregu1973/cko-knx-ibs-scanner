"""Telegramme einzeln senden: das nächste erst nach der Bestätigung (L_Data.con) des vorherigen.

xknx führt für alle laufenden Sendungen ein gemeinsames Bestätigungssignal. Senden mehrere Aufgaben
gleichzeitig (Linienscan mit parallelen Abfragen, Quittungen im Hintergrund), hebt die Bestätigung des ersten
Telegramms die Wartezeit der übrigen auf. Die Telegramme gehen dann ungebremst an die Schnittstelle, und
Schnittstellen mit kleinem Sendepuffer verlieren einen Teil davon.
"""

from __future__ import annotations

import asyncio

from xknx import XKNX
from xknx.cemi import CEMIHandler
from xknx.telegram import Telegram


class SerialCEMIHandler(CEMIHandler):
    """CEMIHandler, der immer nur ein Telegramm unterwegs hat."""

    __slots__ = ("_serial_lock",)

    def __init__(self, xknx: XKNX) -> None:
        super().__init__(xknx)
        self._serial_lock = asyncio.Lock()

    async def send_telegram(self, telegram: Telegram) -> None:
        async with self._serial_lock:
            await super().send_telegram(telegram)


def serialize_sending(xknx: XKNX) -> XKNX:
    """Vor dem Verbindungsaufbau aufrufen (Data-Secure-Schlüssel werden erst danach gesetzt)."""
    xknx.cemi_handler = SerialCEMIHandler(xknx)
    return xknx
