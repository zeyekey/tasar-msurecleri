"""How each method of service turns the entered event into a date of service (Strategy).

The engine asks the strategy for the method the user confirmed; it never branches on the
method itself. A new method (for example service abroad) needs only a new class here.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date, timedelta

from .models import NotificationMethod

ELECTRONIC_SERVICE_DAYS = 5   # SG-SÜR-07, TK m. 7/a


class NotificationStrategy(ABC):
    """Rule for one method of service."""

    label_tr: str

    @abstractmethod
    def service_date(self, event_date: date) -> date:
        """Date on which service is deemed complete; the period starts the next day."""

    def notes(self, event_date: date, service_date: date, read_date: date | None) -> list[str]:
        """Explanations shown to the user next to the result."""
        return []


class StandardService(NotificationStrategy):
    """Delivered in person: the delivery date is the date of service."""

    label_tr = "olağan tebliğ"

    def service_date(self, event_date: date) -> date:
        return event_date


class ElectronicService(NotificationStrategy):
    """e-Tebligat: served at the end of the 5th day after arrival (SG-SÜR-07)."""

    label_tr = "elektronik tebligat"

    def service_date(self, event_date: date) -> date:
        return event_date + timedelta(days=ELECTRONIC_SERVICE_DAYS)

    def notes(self, event_date: date, service_date: date, read_date: date | None) -> list[str]:
        notes = [
            f"Elektronik adrese ulaşma {event_date:%d.%m.%Y}; tebliğ, izleyen 5. günün "
            f"sonunda ({service_date:%d.%m.%Y}) yapılmış sayılır (SG-SÜR-07)."
        ]
        if read_date is not None:
            notes.append("Okuma tarihi hesaba etki etmez (SG-SÜR-07).")
        return notes


class DoorAffixService(NotificationStrategy):
    """TK m. 21/1: the affixing date counts; collection from the muhtar does not (SG-SÜR-08)."""

    label_tr = "kapıya yapıştırma (TK m. 21/1)"

    def service_date(self, event_date: date) -> date:
        return event_date


STRATEGIES: dict[NotificationMethod, NotificationStrategy] = {
    NotificationMethod.STANDARD: StandardService(),
    NotificationMethod.ELECTRONIC: ElectronicService(),
    NotificationMethod.DOOR_AFFIX: DoorAffixService(),
}
