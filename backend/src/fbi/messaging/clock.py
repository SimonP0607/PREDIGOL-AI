"""The hour of an e-mail or a notice as the reader reads it on the page (UX-498): in their time zone, with the 24 or the 12 hours they chose
in their profile, and the zone called by its city as it is written in their language.

The page has one formatter of an hour (web/src/lib/time.ts, ``formatTime``) and follows ``customer.preferences.time_format``; what PrediGol
sends OUTSIDE the page did not: a reader who chose twelve hours got «18:30», and every one in Colombia read «hora de Bogota». The city comes
from the name of the zone, which has no accents and is in English («Mexico_City», «New_York»): ``CITIES_ES`` holds the ones that are written
otherwise in Spanish; any other is written as it is.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Final, Literal

Locale = Literal["es", "en"]
TimeFormat = Literal["24h", "12h"]


@dataclass(frozen=True, slots=True)
class Clock:
    """How a reader reads an hour: where they are and how many hours their clock has."""

    zone: str = "UTC"
    time_format: TimeFormat = "24h"


def time_format_of(value: object) -> TimeFormat:
    """What the reader's row says; 24 hours without one, as on the page."""
    return "12h" if value == "12h" else "24h"


def hour(local: datetime, time_format: TimeFormat) -> str:
    """«18:30», or «6:30 pm» with twelve hours: the page's own form, the hour and its half never apart (a no-break space)."""
    if time_format == "24h":
        return f"{local:%H:%M}"
    return f"{local.hour % 12 or 12}:{local:%M}\u00a0{'am' if local.hour < 12 else 'pm'}"


CITIES_ES: Final[dict[str, str]] = {
    "Bogota": "Bogotá", "Mexico_City": "Ciudad de México", "Cancun": "Cancún", "Merida": "Mérida", "Mazatlan": "Mazatlán",
    "Bahia_Banderas": "Bahía de Banderas", "Ciudad_Juarez": "Ciudad Juárez", "Panama": "Panamá", "Havana": "La Habana",
    "Asuncion": "Asunción", "Cordoba": "Córdoba", "Tucuman": "Tucumán", "Easter": "Isla de Pascua", "Galapagos": "Galápagos",
    "Sao_Paulo": "São Paulo", "Belem": "Belém", "Cuiaba": "Cuiabá", "Maceio": "Maceió", "Curacao": "Curazao", "Cayenne": "Cayena",
    "Port_of_Spain": "Puerto España", "New_York": "Nueva York", "Los_Angeles": "Los Ángeles", "Canary": "Canarias", "London": "Londres",
    "Paris": "París", "Rome": "Roma", "Berlin": "Berlín", "Lisbon": "Lisboa", "Brussels": "Bruselas", "Amsterdam": "Ámsterdam",
    "Zurich": "Zúrich", "Vienna": "Viena", "Dublin": "Dublín", "Copenhagen": "Copenhague", "Stockholm": "Estocolmo", "Athens": "Atenas",
    "Istanbul": "Estambul", "Moscow": "Moscú", "Warsaw": "Varsovia", "Prague": "Praga", "Tokyo": "Tokio", "Seoul": "Seúl",
    "Singapore": "Singapur", "Dubai": "Dubái", "Sydney": "Sídney", "Cairo": "El Cairo", "Johannesburg": "Johannesburgo",
}
"""The cities of a zone's name that Spanish writes otherwise: Latin America, Spain and the capitals a reader may live in."""


def zone_label(zone: str, locale: Locale) -> str:
    """The reader's time zone as a person says it: «hora de Bogotá» / «Bogota time»; UTC as such."""
    if zone == "UTC" or "/" not in zone:
        return "hora UTC" if locale == "es" else "UTC"
    city = zone.rsplit("/", 1)[-1]
    plain = city.replace("_", " ")
    return f"hora de {CITIES_ES.get(city, plain)}" if locale == "es" else f"{plain} time"
