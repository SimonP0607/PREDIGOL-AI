"""The e-mails PrediGol sends, in Spanish and English (plan UX, A5, section 33).

A template is a subject, a few paragraphs and at most one button, the same in both languages (a test checks the
parity: the same {placeholders}). The queue keeps only the template's name, the language and the template's own
parameters - short codes and dates, never a body, the reader's name, an address, a secret or a token - and the
message is rendered when it is sent: the parameters become words in the reader's language (``Template.values``), the
reader's name comes from their account at that moment (``ACCOUNT_FIELDS``), and the result is plain text plus
one-column HTML a phone's mail app reads well (a 44 px button, 16 px text, no image, no tracking pixel, no external
resource). Every value is escaped in the HTML.

The e-mails of an account (plan UX, A7) carry a one-use link: the queue keeps only the number of its row in
``auth.account_tokens`` (``grant``), and the link - with the moment it expires - is made in the transaction that
sends the e-mail (``fbi.auth.tokens.arm``), so it exists only in that e-mail (``SEND_FIELDS``). Times are said in the
reader's time zone, read from their account when the message leaves. A message whose moment has passed is not sent
(``stale_after``: a reset link asked for two hours ago, a sign-in notice from yesterday).

Every e-mail goes to the address of the reader's account but two of a change of address (UX-544): the one that confirms the new address and
the one that tells the former. Theirs is in the row of ``auth.account_tokens`` their number names (``address_from``), never in the queue.
"""

from __future__ import annotations

import html
import os
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fbi.customer import contact
from fbi.messaging import layout
from fbi.messaging.clock import Clock, TimeFormat, hour, zone_label

Locale = Literal["es", "en"]
Category = Literal["account", "security", "membership", "support", "privacy", "legal", "service"]
OutboxCategory = Literal["account", "security", "membership", "support", "privacy", "legal", "service", "marketing"]
LOCALES: tuple[Locale, ...] = ("es", "en")
CATEGORIES: tuple[Category, ...] = ("account", "security", "membership", "support", "privacy", "legal", "service")
"""The categories of the account's e-mails: what the reader's choices speak of (customer.preferences.email_off)."""
COMMERCIAL: frozenset[OutboxCategory] = frozenset({"marketing"})
"""Commercial e-mail (plan UX, B8): only with the consent ``marketing_email``, by its own sender, left in one click - never
one of the account's categories (the consent is the reader's choice, not ``email_off``)."""
OUTBOX_CATEGORIES: tuple[OutboxCategory, ...] = (*CATEGORIES, "marketing")
"""What customer.messages_outbox.category accepts (migration 0105)."""

MANDATORY: frozenset[Category] = frozenset({"account", "security", "privacy", "legal"})
"""Categories a reader cannot switch off: what their account, its security, their own privacy requests and a material
change of the legal texts need them to know (plan UX, section 33). Membership, support and service notices are optional
(``OPTIONAL``; the database refuses any other in ``customer.preferences.email_off``). The service category (closing plan
4.1: a scheduled maintenance, a resolved incident, an important change) can be switched off - except a template marked
``critical`` (an important change), which reaches every reader whatever they chose."""
OPTIONAL: tuple[Category, ...] = tuple(c for c in CATEGORIES if c not in MANDATORY)

ACCOUNT_FIELDS = frozenset({"name"})
"""Placeholders filled from the reader's account when the message is sent - never stored in the queue."""
SEND_FIELDS = frozenset({"link", "until"})
"""Placeholders of a template with a one-use link, filled when the message leaves: the link (only in the button's
address) and the moment it expires. Never stored anywhere."""
PREVIEW_LINK = "preview-link-made-when-the-e-mail-leaves"
"""What the console's preview shows in place of a link: the preview never makes a real one."""

FORBIDDEN_PARAMS = re.compile(r"(token|password|secret|passwd|pwd|code|otp|key|cookie|session|email|mail)",
                              re.IGNORECASE)
"""A parameter with a name like these is refused by the queue, whatever the template says."""
PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")
MAX_PARAM = 200


class TemplateError(ValueError):
    """A template, a language or a parameter that does not exist: a bug in the caller, never a reader's input."""


# ── words for the parameters ──────────────────────────────────────────────────────────

MONTHS: dict[Locale, tuple[str, ...]] = {
    "es": ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
           "noviembre", "diciembre"),
    "en": ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December"),
}

REQUESTS: dict[str, dict[Locale, str]] = {
    "privacy_query": {"es": "consulta sobre tus datos", "en": "query about your data"},
    "privacy_claim": {"es": "reclamo para corregir o actualizar tus datos",
                      "en": "claim to correct or update your data"},
    "privacy_deletion": {"es": "solicitud para borrar tus datos", "en": "request to delete your data"},
}

DECISION_REASONS: dict[str, dict[Locale, str]] = {
    "amount_mismatch": {"es": "el valor que recibimos no es el de la membresía",
                        "en": "the amount we received is not the membership's"},
    "not_received": {"es": "el dinero todavía no aparece en nuestra cuenta",
                     "en": "the money does not show in our account yet"},
    "duplicate": {"es": "ese pago ya estaba registrado", "en": "that payment was already recorded"},
    "unreadable": {"es": "los datos que enviaste no nos permitieron encontrarlo",
                   "en": "the details you sent did not let us find it"},
    "other": {"es": "hay un dato que no cuadra", "en": "there is a detail that does not add up"},
}
"""Why a payment request was refused (UX-090: customer.payment_requests.decision_code), as the reader reads it."""

NEVER_ASKS: dict[Locale, str] = {
    "es": "PrediGol nunca te pide la clave de tu Nequi, códigos ni datos de tu cuenta bancaria. "
          "No los compartas con nadie.",
    "en": "PrediGol never asks for your Nequi password, codes or bank account details. "
          "Do not share them with anyone.",
}
"""The line every e-mail about a payment notice carries (plan del flujo, «Antifraude»; UX-099): a message that asks for
those is not ours."""

LEGAL_SLUGS: dict[str, str] = {"terms": "terms", "privacy": "privacy", "responsible_gaming": "responsible-gaming"}
"""The address of each legal text (web/src/product/legal/links.ts)."""


def long_date(iso: str, locale: Locale) -> str:
    """A calendar day as the reader says it: «9 de noviembre de 2026» / «9 November 2026»."""
    try:
        day = date.fromisoformat(iso[:10])
    except ValueError:
        raise TemplateError(f"not a date: {iso!r}") from None
    month = MONTHS[locale][day.month - 1]
    return f"{day.day} de {month} de {day.year}" if locale == "es" else f"{day.day} {month} {day.year}"


def moment(value: str | datetime, locale: Locale, clock: Clock) -> str:
    """A moment as the reader says it, in their time zone and with their clock: «25 de octubre de 2026, 13:05 (hora de Bogotá)»,
    or «… 1:05 pm …» for one who chose twelve hours."""
    try:
        at = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    except ValueError:
        raise TemplateError(f"not a moment: {value!r}") from None
    if at.tzinfo is None:
        raise TemplateError(f"a moment without its time zone: {value!r}")
    zone = clock.zone
    try:
        tz = ZoneInfo(zone)
    except (ZoneInfoNotFoundError, ValueError):
        tz, zone = ZoneInfo("UTC"), "UTC"
    local = at.astimezone(tz)
    month = MONTHS[locale][local.month - 1]
    day = f"{local.day} de {month} de {local.year}" if locale == "es" else f"{local.day} {month} {local.year}"
    return f"{day}, {hour(local, clock.time_format)} ({zone_label(zone, locale)})"


def day_in_zone(value: str, locale: Locale, zone: str) -> str:
    """The calendar day of a moment in the reader's time zone, as they say it: «7 de noviembre de 2026»."""
    try:
        at = datetime.fromisoformat(value)
    except ValueError:
        raise TemplateError(f"not a moment: {value!r}") from None
    if at.tzinfo is None:
        raise TemplateError(f"a moment without its time zone: {value!r}")
    try:
        tz = ZoneInfo(zone)
    except (ZoneInfoNotFoundError, ValueError):
        tz = ZoneInfo("UTC")
    return long_date(at.astimezone(tz).date().isoformat(), locale)


MEMBERSHIP_KINDS: dict[str, dict[Locale, str]] = {
    "trial": {"es": "Tu prueba de PrediGol", "en": "Your PrediGol trial"},
    "paid": {"es": "Tu membresía de PrediGol", "en": "Your PrediGol membership"},
    "courtesy": {"es": "Tu membresía de PrediGol", "en": "Your PrediGol membership"},
}
"""What ends, as the reader calls it: a trial, or the membership (paid or a courtesy)."""
GRACE_DAYS = 3


def _pay_how(locale: Locale) -> str:
    """Where it is paid - the profile, which also says whom to write to while it cannot be paid there - and whom to ask, read when the e-mail
    leaves: WhatsApp and answering the e-mail, when they exist (fbi.customer.contact). It said «Para renovar, escríbenos»: from before the
    page of the payment, and to whoever had never paid (UX-631)."""
    digits = contact.whatsapp()
    phone = f"+{digits}" if digits else None
    reply = contact.reply_to() is not None
    if locale == "es":
        ways = ([f"por WhatsApp al {phone}"] if phone else []) + (["respondiendo a este correo"] if reply else [])
        return "En tu perfil, en «Membresía», ves cómo pagar." + (f" Si tienes dudas, escríbenos {' o '.join(ways)}." if ways else "")
    ways = ([f"on WhatsApp at {phone}"] if phone else []) + (["by answering this e-mail"] if reply else [])
    return "Your profile, under “Membership”, shows how to pay." + (f" If in doubt, write to us {' or '.join(ways)}." if ways else "")


def _membership(params: Mapping[str, str], locale: Locale, clock: Clock) -> dict[str, str]:
    kind = MEMBERSHIP_KINDS.get(params["kind"])
    if kind is None:
        raise TemplateError(f"a membership is a trial, paid or a courtesy, not {params['kind']!r}")
    ends = params["ends"]
    try:
        grace = (datetime.fromisoformat(ends) + timedelta(days=GRACE_DAYS)).isoformat()
    except ValueError:
        raise TemplateError(f"not a moment: {ends!r}") from None
    return {"what": kind[locale], "date": day_in_zone(ends, locale, clock.zone),
            "grace": day_in_zone(grace, locale, clock.zone), "how": _pay_how(locale)}


BROWSERS: dict[str, dict[Locale, str]] = {
    "chrome": {"es": "Chrome", "en": "Chrome"}, "edge": {"es": "Edge", "en": "Edge"},
    "firefox": {"es": "Firefox", "en": "Firefox"}, "safari": {"es": "Safari", "en": "Safari"},
    "opera": {"es": "Opera", "en": "Opera"}, "samsung": {"es": "Samsung Internet", "en": "Samsung Internet"},
    "other": {"es": "un navegador", "en": "a browser"},
}
"""The browser family of a new sign-in (fbi.auth.recovery.device_family): a closed list, never the user agent."""
SYSTEMS: dict[str, dict[Locale, str]] = {
    "android": {"es": "Android", "en": "Android"}, "ios": {"es": "iPhone o iPad", "en": "iPhone or iPad"},
    "windows": {"es": "Windows", "en": "Windows"}, "macos": {"es": "Mac", "en": "Mac"},
    "linux": {"es": "Linux", "en": "Linux"}, "chromeos": {"es": "ChromeOS", "en": "ChromeOS"},
    "other": {"es": "un sistema desconocido", "en": "an unknown system"},
}
CHANGES: dict[str, dict[Locale, str]] = {
    "password": {"es": "Se cambió la contraseña de tu cuenta", "en": "Your account's password was changed"},
    "password_reset": {"es": "Se eligió una contraseña nueva para tu cuenta con un enlace de recuperación",
                       "en": "A new password was chosen for your account with a recovery link"},
    "password_admin": {"es": "PrediGol puso una contraseña temporal en tu cuenta",
                       "en": "PrediGol set a temporary password on your account"},
    "mfa_on": {"es": "Se activó la verificación en dos pasos de tu cuenta",
               "en": "Two-step verification was turned on for your account"},
    "mfa_off": {"es": "Se desactivó la verificación en dos pasos de tu cuenta",
                "en": "Two-step verification was turned off for your account"},
    "mfa_reset": {"es": "PrediGol quitó la verificación en dos pasos de tu cuenta",
                  "en": "PrediGol removed two-step verification from your account"},
    "recovery_codes": {"es": ("Se generaron códigos de recuperación nuevos para tu cuenta (los anteriores ya no "
                              "sirven)"),
                       "en": "New recovery codes were made for your account (the previous ones no longer work)"},
    "telegram": {"es": "Se conectó un Telegram a tu cuenta", "en": "A Telegram was linked to your account"},
}
"""A change of credentials an account is told about (plan UX, section 33); and whoever reads and asks in its name from a chat (SEG-043)."""
UNDO: dict[Locale, tuple[str, str]] = {
    "es": ("cambia tu contraseña y mira dónde está abierta tu cuenta, en tu perfil", "desconéctalo en tu perfil, en «Avisos y correos», y cambia tu contraseña"),
    "en": ("change your password and see where your account is open, in your profile", "unlink it in your profile, in «Notices and e-mails», and change your password"),
}
"""What to do when it was not them: of any change, and of a Telegram, which a new password alone does not unlink."""


def _word(table: dict[str, dict[Locale, str]], key: str, locale: Locale, what: str) -> str:
    words = table.get(key)
    if words is None:
        raise TemplateError(f"unknown {what} {key!r}")
    return words[locale]


def _request(params: Mapping[str, str], locale: Locale) -> str:
    kind = REQUESTS.get(params["request"])
    if kind is None:
        raise TemplateError(f"unknown request {params['request']!r}")
    ticket = params["ticket"]
    if not ticket.isdigit():
        raise TemplateError(f"a ticket is a number, not {ticket!r}")
    return f"{kind[locale]} (n.º {ticket})" if locale == "es" else f"{kind[locale]} (no. {ticket})"


def _request_received(params: Mapping[str, str], locale: Locale, _clock: Clock) -> dict[str, str]:
    return {"request": _request(params, locale), "deadline": long_date(params["deadline"], locale)}


def _request_answered(params: Mapping[str, str], locale: Locale, _clock: Clock) -> dict[str, str]:
    return {"request": _request(params, locale)}


SUPPORT_TOPICS: dict[str, dict[Locale, str]] = {
    "access": {"es": "el acceso a tu cuenta", "en": "getting into your account"},
    "account": {"es": "tu cuenta o tu membresía", "en": "your account or membership"},
    "technical": {"es": "un error técnico", "en": "a technical error"},
    "wrong_data": {"es": "un dato incorrecto", "en": "wrong data"},
    "suggestion": {"es": "una sugerencia", "en": "a suggestion"},
    "complaint": {"es": "un reclamo", "en": "a complaint"},
}
"""What a support ticket is about (plan UX, A14: fbi.customer.support.CATEGORIES), as the reader reads it."""


def _support(params: Mapping[str, str], locale: Locale) -> dict[str, str]:
    ticket = params["ticket"]
    if not ticket.isdigit():
        raise TemplateError(f"a ticket is a number, not {ticket!r}")
    return {"topic": _word(SUPPORT_TOPICS, params["category"], locale, "support category"), "ticket": ticket}


def _support_received(params: Mapping[str, str], locale: Locale, clock: Clock) -> dict[str, str]:
    return {**_support(params, locale), "by": moment(params["by"], locale, clock)}


def _support_answered(params: Mapping[str, str], locale: Locale, _clock: Clock) -> dict[str, str]:
    return _support(params, locale)


def _legal_change(params: Mapping[str, str], locale: Locale, _clock: Clock) -> dict[str, str]:
    from fbi.customer import legal

    document = next((d for d in legal.DOCUMENTS if d == params["document"]), None)
    if document is None or document not in LEGAL_SLUGS:
        raise TemplateError(f"unknown legal text {params['document']!r}")
    version = next((v for v in legal.register()[document] if v.version == params["version"]), None)
    if version is None:
        raise TemplateError(f"{document} has no version {params['version']!r}")
    title = legal.load(document, locale).title
    return {"document": title, "changes": version.changes[locale], "document_slug": LEGAL_SLUGS[document]}


def _ends_on(params: Mapping[str, str], locale: Locale, clock: Clock) -> dict[str, str]:
    """A membership or a trial that lasts until a day (closing plan 4.1): the day, as the reader says it."""
    return {"date": day_in_zone(params["ends"], locale, clock.zone)}


def _maintenance(params: Mapping[str, str], locale: Locale, clock: Clock) -> dict[str, str]:
    starts, ends = params["starts"], params["ends"]
    if datetime.fromisoformat(ends) <= datetime.fromisoformat(starts):
        raise TemplateError("a maintenance ends after it starts")
    return {"starts": moment(starts, locale, clock), "ends": moment(ends, locale, clock)}


def _resolved(params: Mapping[str, str], locale: Locale, clock: Clock) -> dict[str, str]:
    return {"resolved": moment(params["resolved"], locale, clock)}


def _critical_notice(params: Mapping[str, str], locale: Locale, _clock: Clock) -> dict[str, str]:
    """A communiqué of the owner marked critical (closing plan 4.3), in the words he wrote in the reader's language."""
    return {"title": params[f"title_{locale}"], "summary": params[f"body_{locale}"]}


def _important_change(params: Mapping[str, str], locale: Locale, _clock: Clock) -> dict[str, str]:
    """An important change is told by its entry of Novedades (fbi.customer.updates): its title, in the reader's language."""
    from fbi.customer import updates

    entry = updates.by_id(params["update"])
    if entry is None:
        raise TemplateError(f"no Novedades entry {params['update']!r}")
    return {"title": entry.title(locale)}


def _grant(params: Mapping[str, str], _locale: Locale, _clock: Clock) -> dict[str, str]:
    """A link's e-mail: its only parameter is the number of its token's row (the link is made when it leaves)."""
    if not params["grant"].isdigit():
        raise TemplateError(f"a grant is the number of a token's row, not {params['grant']!r}")
    return {}


def _write_to_us(locale: Locale) -> str:
    """How to reach us from a mailbox whose account changed (UX-544): the ways that exist when the e-mail leaves (fbi.customer.contact)."""
    digits = contact.whatsapp()
    reply = contact.reply_to() is not None
    if locale == "es":
        ways = ([f"por WhatsApp al +{digits}"] if digits else []) + (["respondiendo a este correo"] if reply else [])
        return f"escríbenos cuanto antes {' o '.join(ways)}" if ways else "escríbenos cuanto antes"
    ways = ([f"on WhatsApp at +{digits}"] if digits else []) + (["by answering this e-mail"] if reply else [])
    return f"write to us as soon as you can {' or '.join(ways)}" if ways else "write to us as soon as you can"


def _email_changed(params: Mapping[str, str], locale: Locale, clock: Clock) -> dict[str, str]:
    _grant(params, locale, clock)
    return {"moment": moment(params["when"], locale, clock), "how": _write_to_us(locale)}


def _reset_held(params: Mapping[str, str], locale: Locale, clock: Clock) -> dict[str, str]:
    return {"moment": moment(params["until"], locale, clock)}


def _nothing(_params: Mapping[str, str], _locale: Locale, _clock: Clock) -> dict[str, str]:
    """An e-mail that says the same to everyone: no parameter."""
    return {}


def _new_sign_in(params: Mapping[str, str], locale: Locale, clock: Clock) -> dict[str, str]:
    browser = _word(BROWSERS, params["browser"], locale, "browser")
    system = _word(SYSTEMS, params["system"], locale, "system")
    device = f"{browser} en {system}" if locale == "es" else f"{browser} on {system}"
    return {"device": device, "moment": moment(params["when"], locale, clock)}


def _security_change(params: Mapping[str, str], locale: Locale, clock: Clock) -> dict[str, str]:
    return {"change": _word(CHANGES, params["change"], locale, "change"), "undo": UNDO[locale][params["change"] == "telegram"],
            "moment": moment(params["when"], locale, clock)}


def _count(params: Mapping[str, str], key: str) -> int:
    raw = params[key]
    if not raw.isdigit() or len(raw) > 5:
        raise TemplateError(f"{key} is a count, not {raw!r}")
    return int(raw)


def _and(parts: list[str], locale: Locale) -> str:
    if len(parts) < 2:
        return "".join(parts)
    return f"{', '.join(parts[:-1])} {'y' if locale == 'es' else 'and'} {parts[-1]}"


def _weekly_digest(params: Mapping[str, str], locale: Locale, _clock: Clock) -> dict[str, str]:
    """The weekly summary in words (plan UX, B8): how the reader's saved picks of the week ended - counts only: units and
    rates need the sample of Mis picks (25 settled to show, 100 to conclude, B5), which a week rarely has -, their teams'
    matches of the next seven days and the Novedades of the week, by their titles."""
    from fbi.customer import updates

    won, lost, void = (_count(params, k) for k in ("won", "lost", "void"))
    ended = won + lost + void
    words = {"es": (("ganado", "ganados"), ("perdido", "perdidos"), ("devuelto", "devueltos")),
             "en": (("won", "won"), ("lost", "lost"), ("returned", "returned"))}[locale]
    detail = _and([f"{n} {w[0] if n == 1 else w[1]}" for n, w in zip((won, lost, void), words, strict=True) if n], locale)
    if locale == "es":
        picks = ("Esta semana no terminó ninguno de los picks que guardaste." if ended == 0 else
                 f"Esta semana terminó 1 de los picks que guardaste: {detail}." if ended == 1 else
                 f"Esta semana terminaron {ended} de los picks que guardaste: {detail}.")
    else:
        picks = ("None of the picks you saved ended this week." if ended == 0 else
                 f"1 of the picks you saved ended this week: {detail}." if ended == 1 else
                 f"{ended} of the picks you saved ended this week: {detail}.")
    follows = params["follows"]
    if follows not in ("yes", "no"):
        raise TemplateError(f"follows is yes or no, not {follows!r}")
    matches = _count(params, "matches")
    if follows == "no":
        games = ("Aún no sigues ningún equipo: elígelos en tu perfil y aquí verás sus partidos." if locale == "es" else
                 "You follow no team yet: choose them in your profile and their matches will show here.")
    elif locale == "es":
        games = ("Tus equipos no juegan en los próximos 7 días." if matches == 0 else
                 "Tus equipos juegan 1 partido en los próximos 7 días." if matches == 1 else
                 f"Tus equipos juegan {matches} partidos en los próximos 7 días.")
    else:
        games = ("Your teams do not play in the next 7 days." if matches == 0 else
                 "Your teams play 1 match in the next 7 days." if matches == 1 else
                 f"Your teams play {matches} matches in the next 7 days.")
    ids = [] if params["news"] == "-" else params["news"].split(",")
    titles: list[str] = []
    for update_id in ids:
        entry = updates.by_id(update_id)
        if entry is None:
            raise TemplateError(f"no Novedades entry {update_id!r}")
        titles.append(f"«{entry.title(locale)}»" if locale == "es" else f"“{entry.title(locale)}”")
    news = "" if not titles else (f"Nuevo en PrediGol: {'; '.join(titles)}." if locale == "es" else
                                  f"New in PrediGol: {'; '.join(titles)}.")
    return {"picks": picks, "games": games, "news": news}


# ── the templates ─────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Copy:
    subject: str
    paragraphs: tuple[str, ...]
    button: str | None = None


@dataclass(frozen=True, slots=True)
class Template:
    name: str
    category: OutboxCategory
    params: tuple[str, ...]
    """What the queue keeps for this template: exactly these keys, short strings."""
    path: str | None
    """The address the button opens (relative to FBI_WEB_BASE_URL); None: no button."""
    es: Copy
    en: Copy
    values: Callable[[Mapping[str, str], Locale, Clock], dict[str, str]]
    """The parameters in words, in a language and with the reader's clock (their time zone, 24 or 12 hours): every placeholder but ``ACCOUNT_FIELDS``
    (and ``SEND_FIELDS``)."""
    sample: tuple[tuple[str, str], ...] = ()
    """Parameters that render (the tests and the console's preview use them)."""
    grant: str | None = None
    """The kind of one-use link the button carries (fbi.auth.tokens): the queue keeps the number of its row as the
    parameter ``grant`` and the link is made when the message leaves."""
    address_from: str | None = None
    """The kind of the row (its number is the parameter ``grant``) that holds where this e-mail goes, for the two that do not go to
    the address of the reader's account (UX-544). Without an address in it, the e-mail does not leave."""
    stale_after: timedelta | None = None
    """A message still queued this long after it was asked for is not sent any more."""
    stale_param: str | None = None
    """The parameter holding the moment (plus ``stale_grace``) past which a queued message is not sent any more: a
    membership's «ends on the 7th» after the 7th (plan UX, A8)."""
    stale_grace: timedelta = timedelta(0)
    critical: bool = False
    """Reaches every reader whatever their choices of an optional category (an important change, closing plan 4.1); an
    address that bounced still gets nothing."""

    def copy(self, locale: Locale) -> Copy:
        return self.es if locale == "es" else self.en


TEMPLATES: dict[str, Template] = {t.name: t for t in (
    Template(
        "privacy_request_received", "privacy", ("request", "ticket", "deadline"), "/profile#privacy",
        es=Copy("Recibimos tu solicitud sobre tus datos",
                ("Hola, {name}.",
                 "Recibimos tu {request}. Te respondemos a más tardar el {deadline}, el plazo que da la ley.",
                 "La respuesta te llega a tu perfil, en «Privacidad y datos»."),
                "Ver mi solicitud"),
        en=Copy("We received your request about your data",
                ("Hello, {name}.",
                 "We received your {request}. We will answer by {deadline} at the latest, the time the law gives.",
                 "The answer arrives in your profile, under “Privacy and data”."),
                "See my request"),
        values=_request_received,
        sample=(("request", "privacy_query"), ("ticket", "12"), ("deadline", "2026-11-09")),
    ),
    Template(
        "privacy_request_answered", "privacy", ("request", "ticket"), "/profile#privacy",
        es=Copy("Respondimos tu solicitud sobre tus datos",
                ("Hola, {name}.",
                 "Ya hay respuesta a tu {request}.",
                 "Está en tu perfil, en «Privacidad y datos». Por seguridad no la copiamos aquí."),
                "Leer la respuesta"),
        en=Copy("We answered your request about your data",
                ("Hello, {name}.",
                 "There is an answer to your {request}.",
                 "It is in your profile, under “Privacy and data”. For security we do not copy it here."),
                "Read the answer"),
        values=_request_answered,
        sample=(("request", "privacy_claim"), ("ticket", "12")),
    ),
    Template(
        "support_ticket_received", "support", ("ticket", "category", "by"), "/help/messages/{ticket}",
        es=Copy("Recibimos tu mensaje",
                ("Hola, {name}.",
                 "Recibimos tu mensaje sobre {topic} (n.º {ticket}). Te respondemos a más tardar el {by}.",
                 "La respuesta te llega a Ayuda, en «Tus mensajes», y te avisamos por aquí."),
                "Ver mi mensaje"),
        en=Copy("We received your message",
                ("Hello, {name}.",
                 "We received your message about {topic} (no. {ticket}). We will answer by {by} at the latest.",
                 "The answer arrives in Help, under “Your messages”, and we let you know here."),
                "See my message"),
        values=_support_received,
        sample=(("ticket", "34"), ("category", "technical"), ("by", "2026-10-27T13:04:00+00:00")),
        stale_after=timedelta(days=2),
    ),
    Template(
        "support_ticket_answered", "support", ("ticket", "category"), "/help/messages/{ticket}",
        es=Copy("Te respondimos",
                ("Hola, {name}.",
                 "Ya hay respuesta a tu mensaje sobre {topic} (n.º {ticket}).",
                 "Está en Ayuda, en «Tus mensajes». Por seguridad no la copiamos aquí."),
                "Leer la respuesta"),
        en=Copy("We answered you",
                ("Hello, {name}.",
                 "There is an answer to your message about {topic} (no. {ticket}).",
                 "It is in Help, under “Your messages”. For security we do not copy it here."),
                "Read the answer"),
        values=_support_answered,
        sample=(("ticket", "34"), ("category", "access")),
        stale_after=timedelta(days=7),
    ),
    Template(
        "legal_change", "legal", ("document", "version"), "/legal/{document_slug}",
        es=Copy("Cambiamos un texto legal de PrediGol",
                ("Hola, {name}.",
                 "Cambiamos «{document}». Qué cambió: {changes}",
                 "La próxima vez que entres te pedimos aceptarlo. Hasta entonces nada cambia en tu cuenta."),
                "Leer el texto"),
        en=Copy("We changed one of PrediGol's legal texts",
                ("Hello, {name}.",
                 "We changed “{document}”. What changed: {changes}",
                 "Next time you sign in we ask you to accept it. Until then nothing changes in your account."),
                "Read the text"),
        values=_legal_change,
        sample=(("document", "terms"), ("version", "2026-10-25-draft1")),
    ),
    # ── an account's e-mails (plan UX, A7) ──
    Template(
        "invitation", "account", ("grant",), "/activate#t={link}",
        es=Copy("Tu invitación a PrediGol",
                ("Hola, {name}.",
                 "Te invitamos a PrediGol: el análisis de los partidos de cada día y, cuando una cuota paga más de "
                 "lo que vale, un pick.",
                 "Crea tu contraseña con el botón. El enlace sirve una sola vez, hasta el {until}.",
                 "Si no esperabas esta invitación, ignora este correo: la cuenta no se activa sin ti."),
                "Activar mi cuenta"),
        en=Copy("Your invitation to PrediGol",
                ("Hello, {name}.",
                 "You are invited to PrediGol: the analysis of each day's matches and, when odds pay more than they "
                 "are worth, a pick.",
                 "Create your password with the button. The link works once, until {until}.",
                 "If you did not expect this invitation, ignore this e-mail: the account is not activated without "
                 "you."),
                "Activate my account"),
        values=_grant, sample=(("grant", "1"),), grant="invite",
    ),
    Template(
        "email_verification", "account", ("grant",), "/verify-email#t={link}",
        es=Copy("Confirma tu correo en PrediGol",
                ("Hola, {name}.",
                 "Creaste una cuenta en PrediGol. Confirma que este correo es tuyo con el botón y la contraseña que "
                 "elegiste. El enlace sirve una sola vez, hasta el {until}.",
                 "Al confirmarlo empieza tu prueba gratis, con todo abierto.",
                 "Si no creaste esta cuenta, ignora este correo: sin confirmar, se cierra sola en unos días."),
                "Confirmar mi correo"),
        en=Copy("Confirm your e-mail on PrediGol",
                ("Hello, {name}.",
                 "You created an account on PrediGol. Confirm this e-mail is yours with the button and the password "
                 "you chose. The link works once, until {until}.",
                 "Your free trial starts when you confirm it, with everything open.",
                 "If you did not create this account, ignore this e-mail: unconfirmed, it closes by itself in a few "
                 "days."),
                "Confirm my e-mail"),
        values=_grant, sample=(("grant", "1"),), grant="verify", stale_after=timedelta(hours=24),
    ),
    Template(
        "account_exists", "account", (), "/login",
        es=Copy("Ya tienes una cuenta en PrediGol",
                ("Hola, {name}.",
                 "Alguien intentó crear una cuenta con este correo, y ya hay una. Si fuiste tú, entra con tu "
                 "contraseña; si la olvidaste, elige otra en «¿Olvidaste tu contraseña?».",
                 "Si no fuiste tú, no hagas nada: tu cuenta sigue igual."),
                "Entrar a PrediGol"),
        en=Copy("You already have a PrediGol account",
                ("Hello, {name}.",
                 "Someone tried to create an account with this e-mail, and there is one already. If it was you, sign "
                 "in with your password; if you forgot it, choose another with “Forgot your password?”.",
                 "If it was not you, do nothing: your account stays as it is."),
                "Sign in to PrediGol"),
        values=_nothing, stale_after=timedelta(days=1),
    ),
    Template(
        "password_reset", "security", ("grant",), "/reset-password#t={link}",
        es=Copy("Elige una contraseña nueva para PrediGol",
                ("Hola, {name}.",
                 "Pediste cambiar tu contraseña. Hazlo con el botón: el enlace sirve una sola vez, hasta el {until}.",
                 "Al cambiarla se cierra tu cuenta en todos tus dispositivos. Tu verificación en dos pasos, si la "
                 "usas, sigue igual.",
                 "Si no lo pediste, ignora este correo: tu contraseña no cambia."),
                "Elegir una contraseña nueva"),
        en=Copy("Choose a new password for PrediGol",
                ("Hello, {name}.",
                 "You asked to change your password. Do it with the button: the link works once, until {until}.",
                 "Changing it signs you out on all your devices. Your two-step verification, if you use it, stays as "
                 "it is.",
                 "If you did not ask for this, ignore this e-mail: your password does not change."),
                "Choose a new password"),
        values=_grant, sample=(("grant", "1"),), grant="reset", stale_after=timedelta(hours=1),
    ),
    Template(
        "account_unlock", "security", ("grant",), "/unlock#t={link}",
        es=Copy("Desbloquea tu cuenta de PrediGol",
                ("Hola, {name}.",
                 "Bloqueamos tu cuenta un rato por varios intentos fallidos de entrar. Si eras tú, desbloquéala con "
                 "el botón: el enlace sirve una sola vez, hasta el {until}.",
                 "Si no eras tú, no hagas nada: el bloqueo te protege. Si crees que alguien sabe tu contraseña, "
                 "cámbiala con «¿Olvidaste tu contraseña?»."),
                "Desbloquear mi cuenta"),
        en=Copy("Unlock your PrediGol account",
                ("Hello, {name}.",
                 "We locked your account for a while after several failed attempts to sign in. If it was you, unlock "
                 "it with the button: the link works once, until {until}.",
                 "If it was not you, do nothing: the lock protects you. If you think someone knows your password, "
                 "change it with “Forgot your password?”."),
                "Unlock my account"),
        values=_grant, sample=(("grant", "1"),), grant="unlock", stale_after=timedelta(hours=1),
    ),
    Template(
        "new_sign_in", "security", ("browser", "system", "when"), "/profile#security",
        es=Copy("Entraron a tu cuenta desde {device}",
                ("Hola, {name}.",
                 "Alguien entró a tu cuenta desde {device} el {moment}.",
                 "Si fuiste tú, no hagas nada. Si no, cambia tu contraseña y cierra lo que no reconozcas, en tu "
                 "perfil. Si no puedes entrar, usa «¿Olvidaste tu contraseña?»."),
                "Revisar mi cuenta"),
        en=Copy("Your account was opened from {device}",
                ("Hello, {name}.",
                 "Someone signed in to your account from {device} on {moment}.",
                 "If it was you, do nothing. If not, change your password and close what you do not recognise, in "
                 "your profile. If you cannot get in, use “Forgot your password?”."),
                "Check my account"),
        values=_new_sign_in,
        sample=(("browser", "firefox"), ("system", "android"), ("when", "2026-10-25T18:05:00+00:00")),
        stale_after=timedelta(hours=24),
    ),
    Template(
        "security_change", "security", ("change", "when"), "/profile#security",
        es=Copy("Cambio de seguridad en tu cuenta de PrediGol",
                ("Hola, {name}.",
                 "{change} el {moment}.",
                 "Si fuiste tú, no hagas nada. Si no, {undo}."),
                "Revisar mi cuenta"),
        en=Copy("A security change in your PrediGol account",
                ("Hello, {name}.",
                 "{change} on {moment}.",
                 "If it was you, do nothing. If not, {undo}."),
                "Check my account"),
        values=_security_change, sample=(("change", "password"), ("when", "2026-10-25T18:05:00+00:00")),
        stale_after=timedelta(hours=24),
    ),
    # ── a change of address asked for by the owner (UX-544) ──
    Template(
        "email_change_confirm", "account", ("grant",), "/confirm-new-email#t={link}",
        es=Copy("Confirma tu correo nuevo en PrediGol",
                ("Hola.",
                 "Nos pediste usar este correo para entrar a PrediGol. Confírmalo con el botón: el enlace sirve una sola vez, "
                 "hasta el {until}.",
                 "Tu contraseña sigue siendo la misma. Al confirmar se cierra tu cuenta en todos tus dispositivos y vuelves a "
                 "entrar con este correo.",
                 "Si no lo pediste, ignora este correo: no cambia nada."),
                "Confirmar este correo"),
        en=Copy("Confirm your new e-mail on PrediGol",
                ("Hello.",
                 "You asked us to use this e-mail to sign in to PrediGol. Confirm it with the button: the link works once, until "
                 "{until}.",
                 "Your password stays the same. Confirming signs you out on all your devices, and you sign in again with this "
                 "e-mail.",
                 "If you did not ask for this, ignore this e-mail: nothing changes."),
                "Confirm this e-mail"),
        values=_grant, sample=(("grant", "1"),), grant="email_change", address_from="email_change",
        stale_after=timedelta(hours=24),
    ),
    Template(
        "email_change_asked", "security", ("grant",), "/keep-my-email#t={link}",
        es=Copy("Pidieron cambiar el correo de tu cuenta",
                ("Hola, {name}.",
                 "Pidieron cambiar el correo con el que entras a PrediGol. Todavía no ha cambiado: hay que confirmarlo desde el "
                 "correo nuevo.",
                 "Si lo pediste tú, no hagas nada aquí. Si no fuiste tú, anúlalo con el botón: sirve hasta el {until}."),
                "No fui yo: anular el cambio"),
        en=Copy("Someone asked to change your account's e-mail",
                ("Hello, {name}.",
                 "Someone asked to change the e-mail you use to sign in to PrediGol. It has not changed yet: it has to be "
                 "confirmed from the new e-mail.",
                 "If it was you, do nothing here. If it was not you, cancel it with the button: it works until {until}."),
                "It was not me: cancel it"),
        values=_grant, sample=(("grant", "1"),), grant="email_keep", stale_after=timedelta(hours=24),
    ),
    Template(
        "email_changed", "security", ("grant", "when"), "/login",
        es=Copy("Cambió el correo de tu cuenta de PrediGol",
                ("Hola, {name}.",
                 "Tu cuenta tiene otro correo desde el {moment}. A este ya no te escribiremos más.",
                 "Si lo pediste tú, no hagas nada. Si no fuiste tú, {how}."),
                "Ir a PrediGol"),
        en=Copy("Your PrediGol account has another e-mail",
                ("Hello, {name}.",
                 "Your account has another e-mail since {moment}. We will not write to this one again.",
                 "If it was you, do nothing. If it was not you, {how}."),
                "Go to PrediGol"),
        values=_email_changed, sample=(("grant", "1"), ("when", "2026-10-25T18:05:00+00:00")), address_from="email_keep",
        stale_after=timedelta(hours=24),
    ),
    Template(
        "password_reset_held", "security", ("until",), "/login",
        es=Copy("Todavía no puedes pedir una contraseña nueva",
                ("Hola, {name}.",
                 "Pediste una contraseña nueva. El correo de tu cuenta cambió hace poco y, por seguridad, ese enlace no se "
                 "envía durante el primer día.",
                 "Podrás pedirlo desde el {moment}. Si recuerdas tu contraseña, entra con ella: sigue siendo la misma.",
                 "Si no lo pediste, no hagas nada."),
                "Entrar a PrediGol"),
        en=Copy("You cannot ask for a new password yet",
                ("Hello, {name}.",
                 "You asked for a new password. Your account's e-mail changed recently and, for security, that link is not sent "
                 "during the first day.",
                 "You can ask for it from {moment}. If you remember your password, sign in with it: it stays the same.",
                 "If you did not ask for it, do nothing."),
                "Sign in to PrediGol"),
        values=_reset_held, sample=(("until", "2026-10-25T18:05:00+00:00"),), stale_after=timedelta(hours=24),
    ),
    # The weekly summary by e-mail (plan UX, B8): commercial, only with the reader's consent (marketing_email), by its own
    # sender and with the one-click way out; counts only - no odd, no promise, no urgency.
    Template(
        "weekly_digest", "marketing", ("won", "lost", "void", "matches", "follows", "news"), "/my-picks",
        es=Copy("Tu semana en PrediGol",
                ("Hola, {name}.",
                 "{picks}",
                 "{games}",
                 "{news}",
                 "El detalle está en Mis picks."),
                "Ver Mis picks"),
        en=Copy("Your week on PrediGol",
                ("Hello, {name}.",
                 "{picks}",
                 "{games}",
                 "{news}",
                 "The detail is in My picks."),
                "See My picks"),
        values=_weekly_digest,
        sample=(("won", "2"), ("lost", "1"), ("void", "0"), ("matches", "3"), ("follows", "yes"),
                ("news", "2026-10-27-tu-opinion")),
        stale_after=timedelta(days=2),
    ),
    # The membership (plan UX, A8): 7 days before the end (3 in a trial) and at the end - a service notice, no
    # countdown, no offer, no alarm colours; the reader can switch the category off in the profile.
    Template(
        "membership_expiring", "membership", ("ends", "kind"), "/profile#membership",
        es=Copy("{what} termina el {date}",
                ("Hola, {name}.",
                 "{what} termina el {date}. {how}",
                 "Si pagas antes, sigues sin cortes. Si no, tienes 3 días más con todo."),
                "Ver mi membresía"),
        en=Copy("{what} ends on {date}",
                ("Hello, {name}.",
                 "{what} ends on {date}. {how}",
                 "Pay before and nothing stops. If not, you have 3 more days with everything."),
                "See my membership"),
        values=_membership, sample=(("ends", "2026-11-07T15:00:00+00:00"), ("kind", "paid")),
        stale_param="ends",
    ),
    Template(
        "membership_grace", "membership", ("ends", "kind"), "/profile#membership",
        es=Copy("{what} terminó: tienes 3 días más",
                ("Hola, {name}.",
                 "{what} terminó el {date}. Hasta el {grace} sigues con todo. {how}",
                 "Después sigues viendo tu perfil, tus picks guardados y la ayuda, y lo demás vuelve en cuanto "
                 "pagas."),
                "Ver mi membresía"),
        en=Copy("{what} has ended: you have 3 more days",
                ("Hello, {name}.",
                 "{what} ended on {date}. Until {grace} you keep everything. {how}",
                 "After that you still see your profile, your saved picks and the help, and the rest comes back as "
                 "soon as you pay."),
                "See my membership"),
        values=_membership, sample=(("ends", "2026-11-07T15:00:00+00:00"), ("kind", "trial")),
        stale_param="ends", stale_grace=timedelta(days=GRACE_DAYS),
    ),
    # ── closing plan 4.1: the e-mails that were missing, ready to be switched on (FBI_EMAIL_SEND) ──
    # Welcome: at the activation, with the end of the trial that starts with the account (one e-mail, not two).
    Template(
        "welcome", "account", ("ends",), "/home",
        es=Copy("Te damos la bienvenida a PrediGol",
                ("Hola, {name}.",
                 "Tu cuenta está activa y tu prueba gratis termina el {date}. No pedimos tarjeta ni hay cobros "
                 "automáticos.",
                 "Para empezar, elige lo tuyo en tu perfil, en «Equipos y ligas»: sale primero en toda la página.",
                 "PrediGol es una plataforma de análisis deportivo y detección de valor: no garantiza resultados ni "
                 "beneficios, no es una casa de apuestas ni recibe dinero de apuestas, y es solo para mayores de 18 "
                 "años."),
                "Entrar a PrediGol"),
        en=Copy("Welcome to PrediGol",
                ("Hello, {name}.",
                 "Your account is active and your free trial ends on {date}. We ask for no card and there are no "
                 "automatic charges.",
                 "To start, choose what is yours in your profile, under “Teams and leagues”: it comes first on every "
                 "page.",
                 "PrediGol is a sports-analysis and value-detection platform: it does not guarantee results or "
                 "profits, is not a bookmaker and takes no money for bets, and is only for people aged 18 or over."),
                "Go to PrediGol"),
        values=_ends_on, sample=(("ends", "2026-11-25T15:00:00+00:00"),), stale_after=timedelta(days=7),
    ),
    # The only reminder to an invitation nobody used (72 hours after it left): the same link, with the same expiry.
    Template(
        "activation_reminder", "account", ("grant",), "/activate#t={link}",
        es=Copy("Tu invitación a PrediGol sigue esperándote",
                ("Hola, {name}.",
                 "Hace unos días te invitamos a PrediGol y tu cuenta todavía no está activa. Actívala con el botón: "
                 "el enlace sirve una sola vez, hasta el {until}.",
                 "Es el único recordatorio. Si no quieres la cuenta, ignora este correo: no se activa sin ti."),
                "Activar mi cuenta"),
        en=Copy("Your invitation to PrediGol is still waiting for you",
                ("Hello, {name}.",
                 "A few days ago we invited you to PrediGol and your account is not active yet. Activate it with the "
                 "button: the link works once, until {until}.",
                 "This is the only reminder. If you do not want the account, ignore this e-mail: it is not activated "
                 "without you."),
                "Activate my account"),
        values=_grant, sample=(("grant", "1"),), grant="invite", stale_after=timedelta(days=7),
    ),
    # A trial the owner started for an account that already existed (the one of a new account is told by the welcome).
    Template(
        "trial_started", "membership", ("ends",), "/profile#membership",
        es=Copy("Empezó tu prueba de PrediGol",
                ("Hola, {name}.",
                 "Entras a todo hasta el {date}. No pedimos tarjeta ni hay cobros automáticos.",
                 "Si después quieres seguir, en tu perfil, en «Membresía», está cómo hacerlo y cuánto cuesta."),
                "Ver mi membresía"),
        en=Copy("Your PrediGol trial has started",
                ("Hello, {name}.",
                 "You get into everything until {date}. We ask for no card and there are no automatic charges.",
                 "If you want to go on afterwards, your profile, under “Membership”, says how and what it costs."),
                "See my membership"),
        values=_ends_on, sample=(("ends", "2026-11-25T15:00:00+00:00"),), stale_after=timedelta(days=3),
    ),
    # A payment recorded by hand, first or renewal: until when the reader's membership is active.
    Template(
        "payment_recorded", "membership", ("ends",), "/profile#membership",
        es=Copy("Recibimos tu pago",
                ("Hola, {name}.",
                 "Recibimos tu pago. Tu membresía de PrediGol va hasta el {date}.",
                 "Lo ves en tu perfil, en «Membresía». Gracias por seguir con nosotros."),
                "Ver mi membresía"),
        en=Copy("We received your payment",
                ("Hello, {name}.",
                 "We received your payment. Your PrediGol membership runs until {date}.",
                 "You see it in your profile, under “Membership”. Thank you for staying with us."),
                "See my membership"),
        values=_ends_on, sample=(("ends", "2026-12-25T15:00:00+00:00"),), stale_after=timedelta(days=3),
    ),
    # A reader's «ya pagué» (UX-090): the acknowledgement at once, the refusal with its reason, and the annulment of an
    # approval that was a mistake. Never an amount, a reference or a name of the payer.
    Template(
        "payment_request_received", "account", ("due",), "/profile#membership",
        es=Copy("Recibimos tu aviso de pago",
                ("Hola, {name}.",
                 "Recibimos tu aviso. Revisamos que el dinero haya llegado antes de que termine el {date} y, en "
                 "cuanto lo confirmemos, activamos tu membresía y te escribimos.",
                 "No tienes que hacer nada más, ni volver a pagar. Si escribiste mal un dato, cancela el aviso en tu "
                 "perfil, en «Membresía», y envía otro.",
                 NEVER_ASKS["es"]),
                "Ver cómo va mi pago"),
        en=Copy("We received your payment notice",
                ("Hello, {name}.",
                 "We received your notice. We check that the money arrived before {date} ends and, as soon as we "
                 "confirm it, we activate your membership and write to you.",
                 "You do not have to do anything else, or pay again. If you got a detail wrong, cancel the notice in "
                 "your profile, under “Membership”, and send another.",
                 NEVER_ASKS["en"]),
                "See how my payment goes"),
        values=lambda params, locale, _clock: {"date": long_date(params["due"], locale)},
        sample=(("due", "2026-11-11"),), stale_after=timedelta(days=3),
    ),
    Template(
        "payment_request_rejected", "account", ("reason",), "/profile#membership",
        es=Copy("No pudimos confirmar tu pago",
                ("Hola, {name}.",
                 "No pudimos confirmar tu pago: {reason}.",
                 "Si ya pagaste, envía otro aviso con los datos correctos en tu perfil, en «Membresía», o escríbenos "
                 "desde Ayuda.",
                 NEVER_ASKS["es"]),
                "Ver mi membresía"),
        en=Copy("We could not confirm your payment",
                ("Hello, {name}.",
                 "We could not confirm your payment: {reason}.",
                 "If you already paid, send another notice with the right details in your profile, under "
                 "“Membership”, or write to us from Help.",
                 NEVER_ASKS["en"]),
                "See my membership"),
        values=lambda params, locale, _clock: {"reason": _word(DECISION_REASONS, params["reason"], locale, "reason")},
        sample=(("reason", "not_received"),), stale_after=timedelta(days=3),
    ),
    Template(
        "payment_request_annulled", "membership", (), "/profile#membership",
        es=Copy("Corregimos el registro de tu pago",
                ("Hola, {name}.",
                 "Habíamos activado tu membresía por un pago que después no pudimos confirmar del todo, y ese "
                 "periodo se anuló.",
                 "Escríbenos desde Ayuda y lo resolvemos contigo.",
                 NEVER_ASKS["es"]),
                "Ver mi membresía"),
        en=Copy("We corrected the record of your payment",
                ("Hello, {name}.",
                 "We had opened your membership for a payment that we could not fully confirm afterwards, and that "
                 "period was annulled.",
                 "Write to us from Help and we will sort it out with you.",
                 NEVER_ASKS["en"]),
                "See my membership"),
        values=_nothing, stale_after=timedelta(days=3),
    ),
    # Service notices (the category that can be switched off), for the console's communiqués (closing plan 4.3).
    Template(
        "maintenance_scheduled", "service", ("starts", "ends"), "/updates",
        es=Copy("Mantenimiento programado de PrediGol",
                ("Hola, {name}.",
                 "Desde el {starts} hasta el {ends}, PrediGol puede ir más lento o no abrir.",
                 "No tienes que hacer nada. Si algo cambia, lo contamos en Novedades."),
                "Ver Novedades"),
        en=Copy("Scheduled maintenance of PrediGol",
                ("Hello, {name}.",
                 "From {starts} until {ends}, PrediGol may be slower or not open.",
                 "You do not have to do anything. If something changes, we say so in What's new."),
                "See What's new"),
        values=_maintenance,
        sample=(("starts", "2026-11-10T06:00:00+00:00"), ("ends", "2026-11-10T07:00:00+00:00")),
        stale_param="ends",
    ),
    Template(
        "incident_resolved", "service", ("resolved",), "/help",
        es=Copy("PrediGol ya funciona bien",
                ("Hola, {name}.",
                 "Tuvimos un problema y quedó resuelto el {resolved}.",
                 "Si algo todavía no te funciona, escríbenos desde Ayuda y cuéntanos qué ves."),
                "Ir a Ayuda"),
        en=Copy("PrediGol works well again",
                ("Hello, {name}.",
                 "We had a problem and it was fixed on {resolved}.",
                 "If something still does not work for you, write to us from Help and tell us what you see."),
                "Go to Help"),
        values=_resolved, sample=(("resolved", "2026-11-10T07:30:00+00:00"),), stale_after=timedelta(days=2),
    ),
    # An important change reaches everyone (critical): it is told by its entry of Novedades.
    Template(
        "important_change", "service", ("update",), "/updates",
        es=Copy("Un cambio importante en PrediGol: {title}",
                ("Hola, {name}.",
                 "Hay un cambio importante: «{title}».",
                 "Lo explicamos en Novedades."),
                "Ver Novedades"),
        en=Copy("An important change in PrediGol: {title}",
                ("Hello, {name}.",
                 "There is an important change: “{title}”.",
                 "We explain it in What's new."),
                "See What's new"),
        values=_important_change, sample=(("update", "2026-11-04-explicame"),), stale_after=timedelta(days=7),
        critical=True,
    ),
    # A communiqué of the owner that is critical (an incident, a maintenance; closing plan 4.3): his own words in both
    # languages, short enough for an e-mail (the console refuses a longer one for this destination).
    Template(
        "critical_notice", "service", ("title_es", "title_en", "body_es", "body_en"), "/home",
        es=Copy("{title}",
                ("Hola, {name}.", "{summary}", "Si necesitas ayuda, escríbenos desde Ayuda."),
                "Ir a PrediGol"),
        en=Copy("{title}",
                ("Hello, {name}.", "{summary}", "If you need help, write to us from Help."),
                "Go to PrediGol"),
        values=_critical_notice,
        sample=(("title_es", "Mantenimiento de esta noche"), ("title_en", "Tonight's maintenance"),
                ("body_es", "PrediGol puede ir más lento entre las 02:00 y las 03:00."),
                ("body_en", "PrediGol may be slower between 02:00 and 03:00.")),
        stale_after=timedelta(days=2), critical=True,
    ),
)}


def placeholders(t: Template, locale: Locale) -> set[str]:
    c = t.copy(locale)
    found = set(PLACEHOLDER.findall(c.subject))
    for p in c.paragraphs:
        found |= set(PLACEHOLDER.findall(p))
    if c.button:
        found |= set(PLACEHOLDER.findall(c.button))
    if t.path:
        found |= set(PLACEHOLDER.findall(t.path))
    return found


def check_params(name: str, params: Mapping[str, object]) -> Template:
    """What the queue may keep for a template: exactly its parameters, short strings, nothing that looks secret or
    personal, and values that render in both languages. Raises TemplateError."""
    t = TEMPLATES.get(name)
    if t is None:
        raise TemplateError(f"no template {name!r}")
    bad = sorted(k for k in params if FORBIDDEN_PARAMS.search(k) or k in ACCOUNT_FIELDS)
    if bad:
        raise TemplateError(f"{name}: parameters the queue never keeps: {bad}")
    if set(params) != set(t.params):
        raise TemplateError(f"{name}: parameters {sorted(params)}, expected {sorted(t.params)}")
    for k, v in params.items():
        if not isinstance(v, str) or not v or len(v) > MAX_PARAM:
            raise TemplateError(f"{name}: parameter {k} must be a string of 1 to {MAX_PARAM} characters")
    clean = {k: str(v) for k, v in params.items()}
    sent = SEND_FIELDS if t.grant else frozenset()
    for locale in LOCALES:
        missing = placeholders(t, locale) - ACCOUNT_FIELDS - sent - set(t.values(clean, locale, Clock()))
        if missing:
            raise TemplateError(f"{name}/{locale}: no value for {sorted(missing)}")
    return t


@dataclass(frozen=True, slots=True)
class Rendered:
    subject: str
    text: str
    html: str
    link: str | None
    unsubscribe: str | None = None
    """A commercial e-mail's page to leave it in one click (plan UX, B8), as its footer shows it."""


def web_base() -> str:
    return os.environ.get("FBI_WEB_BASE_URL", "http://localhost:5173").rstrip("/")


PREVIEW_UNSUBSCRIBE = "preview-unsubscribe-link-made-when-the-e-mail-leaves"
"""What the console's preview shows in place of a commercial e-mail's leaving link: the preview never makes a real one."""
COMMERCIAL_FOOTER: dict[Locale, tuple[str, str]] = {
    "es": ("PrediGol · información y análisis de fútbol; no garantiza resultados (+18). Recibes este resumen porque lo "
           "pediste en tu perfil.", "Dejar de recibirlo"),
    "en": ("PrediGol · football information and analysis; it guarantees no result (18+). You get this summary because "
           "you asked for it in your profile.", "Stop getting it"),
}
"""The footer of commercial e-mail: why the reader gets it and the one-click way out (RFC 8058 adds the button too)."""
FOOTER: dict[Locale, str] = {
    "es": ("PrediGol · información y análisis de fútbol; no garantiza resultados (+18). Recibes este correo "
           "porque tienes una cuenta en PrediGol; en tu perfil eliges cuáles te llegan."),
    "en": ("PrediGol · football information and analysis; it guarantees no result (18+). You get this e-mail "
           "because you have a PrediGol account; your profile is where you choose which ones reach you."),
}


def render(name: str, locale: Locale, params: Mapping[str, str], account: Mapping[str, str], *, zone: str = "UTC",
           time_format: TimeFormat = "24h", link: str | None = None, until: datetime | None = None, unsubscribe: str | None = None) -> Rendered:
    """The message as it leaves: ``params`` from the queue, ``account`` the reader's fields, ``zone`` their time
    zone and ``time_format`` the hours of their clock at this moment (UX-498). A template with a one-use link takes ``link`` and ``until`` from fbi.auth.tokens.arm; the
    console's preview passes no link (it shows PREVIEW_LINK, never a real one). A commercial e-mail (B8) takes the page
    to leave it in one click (``unsubscribe``, made when it leaves; the preview shows PREVIEW_UNSUBSCRIBE). A paragraph
    whose words came out empty (a summary without Novedades) is left out."""
    t = check_params(name, params)
    if locale not in LOCALES:
        raise TemplateError(f"no language {locale!r}")
    if set(account) != ACCOUNT_FIELDS:
        raise TemplateError(f"account fields {sorted(account)}, expected {sorted(ACCOUNT_FIELDS)}")
    clock = Clock(zone, time_format)
    values = {**t.values(params, locale, clock), **{k: str(v).strip() or "—" for k, v in account.items()}}
    if t.grant:
        if until is None:
            raise TemplateError(f"{name}: an e-mail with a one-use link needs the moment it expires")
        values["link"] = PREVIEW_LINK if link is None else link
        values["until"] = moment(until.astimezone(UTC), locale, clock)
    c = t.copy(locale)

    def fill(s: str, escape: bool) -> str:
        return PLACEHOLDER.sub(lambda m: html.escape(values[m.group(1)]) if escape else values[m.group(1)], s)

    link = f"{web_base()}{fill(t.path, False)}" if t.path else None
    kept = [p for p in c.paragraphs if fill(p, False).strip()]
    text_parts = [fill(p, False) for p in kept]
    if link and c.button:
        text_parts.append(f"{fill(c.button, False)}: {link}")
    commercial = t.category in COMMERCIAL
    leave = (unsubscribe or PREVIEW_UNSUBSCRIBE) if commercial else None
    footer_text = (f"{COMMERCIAL_FOOTER[locale][0]} {COMMERCIAL_FOOTER[locale][1]}: {leave}" if commercial
                   else FOOTER[locale])
    text = "\n\n".join([*text_parts, "--", footer_text]) + "\n"
    paragraphs = "".join(
        f'<p style="margin:0 0 16px;font-size:16px;line-height:24px;">{fill(p, True)}</p>' for p in kept)
    button = (
        f'<p style="margin:24px 0;"><a href="{html.escape(link)}" style="display:inline-block;min-height:44px;'
        f'box-sizing:border-box;line-height:20px;padding:12px 20px;border-radius:8px;background:#0f7a4a;color:#ffffff;font-size:16px;'
        f'font-weight:600;text-decoration:none;">{fill(c.button, True)}</a></p>'
    ) if link and c.button else ""
    subject = fill(c.subject, False)
    footer_html = (
        f'{html.escape(COMMERCIAL_FOOTER[locale][0])} <a href="{html.escape(leave or "")}" class="soft" style="color:#555555;">'
        f'{html.escape(COMMERCIAL_FOOTER[locale][1])}</a>' if commercial else html.escape(FOOTER[locale]))
    if layout.switch_on():
        # AP-M01 (FBI_EMAIL_V2): the same words in the brand's layout; the plain layout below is what the switch's absence keeps
        branded = layout.page(
            locale=locale, subject=subject, tone=layout.tone_of(name, t.category),
            paragraphs=[fill(p, True) for p in kept],
            button=(link, fill(c.button, True)) if link and c.button else None, footer=footer_html)
        return Rendered(subject=subject, text=text, html=branded, link=link, unsubscribe=leave)
    body = (
        f'<!doctype html><html lang="{locale}"><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(subject)}</title>'
        f'</head><body style="margin:0;padding:0;background:#ffffff;color:#111111;'
        f'font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;">'
        f'<div style="max-width:560px;margin:0 auto;padding:24px 16px;">{paragraphs}{button}'
        f'<p style="margin:32px 0 0;font-size:13px;line-height:20px;color:#555555;">{footer_html}</p>'
        f'</div></body></html>'
    )
    return Rendered(subject=subject, text=text, html=body, link=link, unsubscribe=leave)
