"""R02 of the security plan (S1; GHSA-qx66-fv34-fjm8): the front door and the TanStack Start server functions.

The web framework answers a request to ``/_serverFn/<id>`` as a call of a server function. The versions that were audited reflected what came
in the URL back as HTML (an unauthenticated reflected XSS). Production runs the patched versions since UX A0 (25 Oct 2026), the app defines no
server function of its own and its CSRF middleware (``web/src/start.ts``) refuses anything that is not same-origin. The Caddyfile adds a second
lock: a call of a server function carries the header ``x-tsr-serverFn: true`` and is neither a document navigation nor a request for HTML;
anything else on that path gets an empty 403 and a Content-Security-Policy that allows nothing. The header is the client's, so the rule is a
filter and not authentication.

What is held here, without a running Caddy: the three tests are the ones the framework itself makes, the site-wide headers skip that path (Caddy
runs a site-wide ``header`` block last - and one with ``-Server`` is deferred - so a path cannot override one of its fields from a handler: the
path that needs another Content-Security-Policy gets its own block) and both blocks come from the one snippet, so they cannot drift apart. When
``caddy`` is installed (``CADDY_BIN`` or the PATH) the same is read from the configuration Caddy builds from the file, which is what it runs:
the rule is before the catch-all and says what the file says. ``bin/serverfn-matrix.sh`` and ``bin/serverfn-probe.sh`` probe a running server;
their own logic is tried here against a small server that behaves as the rule does, and against one that does not."""

from __future__ import annotations

import base64
import hashlib
import http.client
import json
import os
import posixpath
import re
import shutil
import socket
import subprocess
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

import pytest

KIT = Path(__file__).resolve().parents[2] / "deploy" / "vps"
BACKEND = KIT.parents[1]
CADDYFILE = KIT / "Caddyfile"
SECURITY_HEADERS = (
    "Strict-Transport-Security",
    "X-Content-Type-Options",
    "X-Frame-Options",
    "Referrer-Policy",
    "Permissions-Policy",
    "Cross-Origin-Opener-Policy",
)
# the three tests that refuse a request on /_serverFn/*, in the words of the Caddyfile
CONDITIONS = (
    '{http.request.header.X-Tsr-Serverfn} != "true"',
    '{http.request.header.Sec-Fetch-Mode} == "navigate"',
    '{http.request.header.Accept}.contains("text/html")',
)
SITE_ENV = {
    "PREDIGOL_DOMAIN": "predigol.example.com",
    "PREDIGOL_SITE": "predigol.example.com",
    "PREDIGOL_TLS_MODE": "internal",
    "PREDIGOL_TRUSTED_PROXIES": "127.0.0.1/32",
}


def _code() -> str:
    """The Caddyfile without its comment lines."""
    text = CADDYFILE.read_text(encoding="utf-8")
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))


def _block(code: str, opener: str) -> str:
    """The text between the braces of the first block whose opening line matches ``opener`` (a regular expression over the whole line)."""
    found = re.search(rf"^[ \t]*{opener}[ \t]*\{{[ \t]*$", code, flags=re.M)
    assert found, f"no block opens with {opener!r}"
    depth, position = 1, found.end()
    while depth:
        if code[position] == "{":
            depth += 1
        elif code[position] == "}":
            depth -= 1
        position += 1
    return code[found.end() : position - 1]


# --- what the file says ----------------------------------------------------------------------------------------------------------------------


def test_a_server_function_call_needs_the_framework_header_and_is_not_a_page_request() -> None:
    """The framework's client sends ``x-tsr-serverFn: true`` and its server tells a call by that header (``=== "true"``). A navigation of a
    document or a request that asks for HTML is never a call. Refused when ANY of the three holds, and only those."""
    rule = _block(_code(), r"handle /_serverFn/\*")
    expression = re.search(r"@not_a_call expression `([^`]+)`", rule)
    assert expression, "the matcher of what is refused"
    assert [part.strip() for part in expression.group(1).split("||")] == list(CONDITIONS)
    assert re.search(r"^\s*respond @not_a_call 403\s*$", rule, flags=re.M), "an empty 403"
    assert re.search(r"^\s*reverse_proxy web:3000(?: \{)?\s*$", rule, flags=re.M), "what is not refused goes to the web, as it did before the rule"


def test_the_refusal_and_the_pass_carry_a_policy_that_allows_nothing() -> None:
    rule = _block(_code(), r"handle /_serverFn/\*")
    headers = _block(rule, r"header")
    assert "Content-Security-Policy \"default-src 'none'\"" in headers
    assert "import security_headers" in headers


def test_the_site_wide_headers_skip_the_server_function_path() -> None:
    """Regression found while building the rule (25 Oct 2026): a ``header`` inside the path's handler lost against the site-wide block, which
    Caddy runs last, so the path kept the page policy. The site-wide block now has a matcher that leaves the path out, and the path has its
    own."""
    code = _code()
    assert re.search(r"^\s*@the_rest not path /_serverFn/\* /media/\*\s*$", code, flags=re.M)
    wide = _block(code, r"header @the_rest")
    assert "import security_headers" in wide
    assert wide.count("Content-Security-Policy") == 1 and "default-src 'self'" in wide
    assert code.count("Content-Security-Policy") == 3, "the page policy, the one of the server functions and the one of the images, no other"
    site_level = re.findall(r"^\theader([^\n{]*)\{", _block(code, r"\{\$PREDIGOL_SITE\}"), flags=re.M)
    assert site_level and all(item.strip().startswith("@") for item in site_level), "no header block at the site's level without a matcher"


# --- what may run in a page (SEG-022) --------------------------------------------------------------------------------------------------------

WEB = BACKEND.parent / "web"


def _rules(policy: str) -> dict[str, str]:
    return {rule.partition(" ")[0]: rule.partition(" ")[2] for rule in policy.split("; ")}


def _default_policy() -> str:
    found = re.search(r'^\s*\?Content-Security-Policy "([^"]+)"$', _block(_code(), r"header @the_rest"), flags=re.M)
    assert found, "written with the `?` in front: a page brings its own policy, with the number of its scripts, and this one must not replace it"
    return found[1]


def test_no_script_runs_because_it_is_written_inside_the_page() -> None:
    for policy in re.findall(r'Content-Security-Policy "([^"]+)"', _code()):
        rules = _rules(policy)
        assert "unsafe" not in rules.get("script-src", rules["default-src"]), policy


def test_the_offline_page_keeps_its_script() -> None:
    """web/public/offline.html is a file, so it cannot carry a number of its own: its one script is known by its hash."""
    page = (WEB / "public" / "offline.html").read_text(encoding="utf-8")
    inside = re.findall(r"<script\b[^>]*>(.*?)</script[^>]*>", page, flags=re.S | re.I)
    assert len(inside) == page.lower().count("<script") == 1 and not re.search(r"\son[a-z]+=", page, flags=re.I)
    script = "sha256-" + base64.b64encode(hashlib.sha256(inside[0].encode()).digest()).decode()
    assert _rules(_default_policy())["script-src"] == f"'self' '{script}'", f"the script of offline.html changed: write '{script}' in the Caddyfile"
    others = [p.name for p in (WEB / "public").rglob("*.html") if p.name != "offline.html"]
    assert others == [], "another page that is a file: if it has a script, its hash goes in the Caddyfile too"


def test_the_policy_of_a_page_and_the_one_of_everything_else_say_the_same_but_for_the_scripts() -> None:
    source = (WEB / "src" / "lib" / "contentPolicy.ts").read_text(encoding="utf-8")
    page = _rules("; ".join(re.findall(r'^  "([a-z-]+ [^"]+)",$', source, flags=re.M)))
    default = _rules(_default_policy())
    assert page.pop("script-src") == "'self' {scripts}" and default.pop("script-src")
    assert page == default and len(page) == 11


def test_every_header_block_comes_from_the_one_snippet() -> None:
    code = _code()
    snippet = _block(code, r"\(security_headers\)")
    for name in SECURITY_HEADERS:
        assert re.search(rf"^\s*{name} \"", snippet, flags=re.M), f"{name} is in the snippet"
    for name in ("Server", "Via"):
        assert re.search(rf"^\s*-{name}\s*$", snippet, flags=re.M), "what software answers is not told"
    assert 'Strict-Transport-Security "max-age=31536000; includeSubDomains"' in snippet
    assert code.count("import security_headers") == 4, "the page block, the server-function block, the images' and the redirect of www"
    outside = code.replace(snippet, "")
    for name in SECURITY_HEADERS:
        assert name not in outside, f"{name} is set in one place only"


def test_the_notes_name_what_the_rule_does() -> None:
    """The document of the rule says what the file does: the three tests, the answer, the scripts that probe it and the step that makes Caddy
    read a changed file."""
    note = (BACKEND / "docs" / "security" / "R02_SERVER_FUNCTIONS.md").read_text(encoding="utf-8")
    for needle in ("x-tsr-serverFn", "Sec-Fetch-Mode", "text/html", "403", "default-src 'none'", "serverfn-matrix.sh", "serverfn-probe.sh",
                   "--force-recreate caddy", "GHSA-qx66-fv34-fjm8"):
        assert needle in note, needle
    readme = (KIT / "README.md").read_text(encoding="utf-8")
    assert "bin/front-door.sh" in readme and "/_serverFn/" in readme


# --- what Caddy builds from it (only when caddy is installed) -------------------------------------------------------------------------------


def _caddy() -> str | None:
    return os.environ.get("CADDY_BIN") or shutil.which("caddy")


needs_caddy = pytest.mark.skipif(_caddy() is None, reason="caddy is not installed (set CADDY_BIN to run the tests that read the configuration it builds)")


def _adapted(tmp_path: Path) -> dict[str, Any]:
    caddy = _caddy()
    assert caddy
    # the Caddyfile imports its TLS snippet from the container's path; point it at the kit's copy
    adapted = tmp_path / "Caddyfile"
    adapted.write_text(CADDYFILE.read_text(encoding="utf-8").replace("/etc/caddy/snippets", str(KIT / "caddy")), encoding="utf-8")
    done = subprocess.run([caddy, "adapt", "--config", str(adapted), "--adapter", "caddyfile"], capture_output=True, text=True,
                          env={**os.environ, "HOME": str(tmp_path), **SITE_ENV}, check=False)
    assert done.returncode == 0, done.stderr
    config: dict[str, Any] = json.loads(done.stdout)
    return config


def _site_routes(tmp_path: Path) -> list[dict[str, Any]]:
    for server in _adapted(tmp_path)["apps"]["http"]["servers"].values():
        for route in server["routes"]:
            if route.get("match") == [{"host": [SITE_ENV["PREDIGOL_SITE"]]}]:
                routes: list[dict[str, Any]] = route["handle"][0]["routes"]
                return routes
    raise AssertionError("the routes of the site")


def _paths(route: dict[str, Any]) -> list[str] | None:
    for matcher in route.get("match") or []:
        if "path" in matcher:
            paths: list[str] = matcher["path"]
            return paths
    return None


def _walk(node: Any) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value)


@needs_caddy
def test_caddy_puts_the_rule_before_the_catch_all_and_builds_what_the_file_says(tmp_path: Path) -> None:
    routes = _site_routes(tmp_path)
    at = next(i for i, route in enumerate(routes) if _paths(route) == ["/_serverFn/*"])
    catch_all = next(i for i, route in enumerate(routes) if not route.get("match") and route["handle"][0].get("handler") == "subroute"
                     and route["handle"][0]["routes"][0]["handle"][0].get("handler") == "reverse_proxy")
    assert at < catch_all, "Caddy sorts the handle blocks by the specificity of their path; the one without a matcher goes last"
    headers, refusal, upstream = routes[at]["handle"][0]["routes"]
    set_by_rule = headers["handle"][0]["response"]
    assert set_by_rule["set"]["Content-Security-Policy"] == ["default-src 'none'"]
    assert all(name in set_by_rule["set"] for name in SECURITY_HEADERS) and set_by_rule["delete"] == ["Server", "Via"]
    assert refusal["handle"] == [{"handler": "static_response", "status_code": 403}]
    expression = refusal["match"][0]["expression"]["expr"]
    assert [part.strip() for part in expression.split("||")] == list(CONDITIONS)
    assert upstream["handle"][0]["upstreams"] == [{"dial": "web:3000"}]


@needs_caddy
def test_the_log_of_the_front_door_does_not_write_the_addresses_that_are_a_secret(tmp_path: Path) -> None:
    """SEG-023 (H-API-03): the calendar of a reader and the one-click leaving of an e-mail are opened by their address alone, and Caddy writes every address
    down. The rest of the line stays as it was: the alerts and the owner's guides read it."""
    logs = _adapted(tmp_path)["logging"]["logs"]
    assert len(logs) == 2 and "default" in logs, "the log of the site, and Caddy's own console"
    # SEG-040: the console too. A request that fails is told there, whole: with the API away, the secret of a calendar was in it
    assert len({json.dumps(log["encoder"], sort_keys=True) for log in logs.values()}) == 1, "the same filter in both"
    encoder = logs["default"]["encoder"]
    assert encoder["format"] == "filter" and encoder["wrap"] == {"format": "json"}
    # OPS-037: and where a request is sent on to. One without encryption (a calendar opened by `webcal://`) gets a 308 with the whole address in it
    # SEG-043: and the header in which Telegram repeats the secret that says a call is its own is not written at all
    # SEG-049: and the page a request comes from
    assert sorted(encoder["fields"]) == ["request>headers>Referer", "request>headers>X-Telegram-Bot-Api-Secret-Token", "request>uri", "resp_headers>Location"]
    assert encoder["fields"]["request>headers>X-Telegram-Bot-Api-Secret-Token"] == {"filter": "delete"}
    rule = encoder["fields"]["request>uri"]
    assert rule["filter"] == "regexp"
    assert encoder["fields"]["resp_headers>Location"] == rule == encoder["fields"]["request>headers>Referer"], "the same rule for the three"

    def written(uri: str) -> str:
        return re.sub(rule["regexp"], rule["value"].replace("${1}", r"\1").replace("${2}", r"\2"), uri)

    secret = "Ab3_" * 10 + "xyz"
    assert written(f"/api/v1/calendar/feed/{secret}.ics") == "/api/v1/calendar/feed/REDACTED"
    assert written(f"https://predigol.example.com/api/v1/calendar/feed/{secret}.ics") == "https://predigol.example.com/api/v1/calendar/feed/REDACTED"
    assert written(f"/api/v1/email/unsubscribe?t={secret}") == "/api/v1/email/unsubscribe?t=REDACTED"
    assert written(f"/api/v1/email/unsubscribe?a=1&t={secret}&b=2") == "/api/v1/email/unsubscribe?a=1&t=REDACTED&b=2"
    for uri in ("/api/v1/admin/users?limit=20&offset=40", "/api/v1/matches/12/odds-book", "/picks?date=2026-12-22&sort=t", "/api/v1/me/calendar-feed"):
        assert written(uri) == uri
    # SEG-049: which search it was stays, and what was typed in it does not
    assert written("/api/v1/search/v2?q=no%20quiero%20seguir&tz=America%2FBogota") == "/api/v1/search/v2?q=REDACTED&tz=America%2FBogota"
    assert written("/api/v1/admin/customers?limit=20&q=ana.perez%40example.com") == "/api/v1/admin/customers?limit=20&q=REDACTED"
    assert written("/api/v1/analyst/search?query=a/b?c&limit=5") == "/api/v1/analyst/search?query=REDACTED&limit=5", "also typed by hand in the address"
    assert written("https://predigol.example.com/odds?h=3&q=boca") == "https://predigol.example.com/odds?h=3&q=REDACTED"
    for uri in ("/api/v1/teams?limit=20&faq=1&seq=2", "/api/v1/search/v2?q=", "/api/v1/analyst/query"):
        assert written(uri) == uri


def test_the_console_of_caddy_has_the_filter_of_the_log_of_the_site() -> None:
    """The same, for the machines where there is no caddy to ask (SEG-040); and the address a request is sent on to, with the same rule (OPS-037)."""
    rules = re.findall(r"^\s*request>uri regexp .*$", _code(), flags=re.M)
    assert len(rules) == 2 and len({rule.strip() for rule in rules}) == 1
    for field in ("resp_headers>Location", "request>headers>Referer"):
        same = re.findall(rf"^\s*{re.escape(field)} regexp .*$", _code(), flags=re.M)
        assert [line.strip().partition(" ")[2] for line in same] == [rule.strip().partition(" ")[2] for rule in rules], field
    assert _code().index(rules[0]) < _code().index("(security_headers)"), "one of them in the options of the whole server"
    assert len(re.findall(r"^\s*request>headers>X-Telegram-Bot-Api-Secret-Token delete$", _code(), flags=re.M)) == 2, "and Telegram's secret, out of both (SEG-043)"


@needs_caddy
def test_a_calendar_asked_without_encryption_leaves_no_secret_in_the_log(tmp_path: Path) -> None:
    """OPS-037, with a Caddy that runs and nobody behind it. Seen in production on 26-dec-2026 with a made-up link: the 308 from http to https was written down with
    its Location, and that is the whole address, the secret of the calendar in it. And the secret that Telegram repeats in a header (SEG-043), however it is written."""
    secret = "Ab3_" * 10 + "xyz"
    with _running(tmp_path) as (http_port, https_port, log):
        for address, answer in ((f"/api/v1/calendar/feed/{secret}.ics", 308), ("/matches/12", 308)):
            assert _ask(http_port, address) == answer
        for name in ("X-Telegram-Bot-Api-Secret-Token", "x-telegram-bot-api-secret-token"):
            assert _ask(http_port, "/api/v1/telegram/readers", **{name: secret, "X-Kept": "yes"}) == 308
        written = _lines(log, 4)
    assert all(secret not in line for line in written)
    assert all(json.loads(line)["request"]["headers"]["X-Kept"] == ["yes"] for line in written[2:]), "only that header goes"
    onward = [json.loads(line)["resp_headers"]["Location"] for line in written[:2]]
    site = f"https://{SITE_ENV['PREDIGOL_SITE']}"
    assert [where[0].replace(f":{https_port}", "") for where in onward] == [f"{site}/api/v1/calendar/feed/REDACTED", f"{site}/matches/12"], "and only the secret is left out"


@needs_caddy
def test_what_somebody_searches_for_is_not_kept(tmp_path: Path) -> None:
    """SEG-049, with a Caddy that runs. A search takes anything: a name, an e-mail the owner looks an account up by, how somebody is. It was written down with the address
    it came from and kept for days. Which search it was, its other fields and the rest of the line stay."""
    typed = "no-quiero-seguir"
    site = f"https://{SITE_ENV['PREDIGOL_SITE']}"
    with _running(tmp_path) as (http_port, https_port, log):
        assert _ask(http_port, f"/api/v1/search/v2?q={typed}&tz=UTC", Referer=f"{site}/odds?h=3&q={typed}") == 308
        assert _ask(http_port, "/api/v1/teams?limit=20", Referer=f"{site}/players?view=table") == 308
        search, plain = (json.loads(line) for line in _lines(log, 2))
        assert typed not in log.read_text(encoding="utf-8")
    assert search["request"]["uri"] == "/api/v1/search/v2?q=REDACTED&tz=UTC" and search["status"] == 308
    assert search["request"]["headers"]["Referer"] == [f"{site}/odds?h=3&q=REDACTED"]
    assert search["resp_headers"]["Location"][0].replace(f":{https_port}", "") == f"{site}/api/v1/search/v2?q=REDACTED&tz=UTC"
    assert plain["request"]["uri"] == "/api/v1/teams?limit=20" and plain["request"]["headers"]["Referer"] == [f"{site}/players?view=table"]


@contextmanager
def _running(tmp_path: Path) -> Iterator[tuple[int, int, Path]]:
    """A Caddy with the file of the server and nobody behind it: its two ports, and the log of the site."""
    caddy, log = _caddy(), tmp_path / "access.log"
    assert caddy
    with socket.socket() as plain, socket.socket() as secure:
        plain.bind(("127.0.0.1", 0))
        secure.bind(("127.0.0.1", 0))
        http_port, https_port = plain.getsockname()[1], secure.getsockname()[1]
    text = CADDYFILE.read_text(encoding="utf-8").replace("/etc/caddy/snippets", str(KIT / "caddy")).replace("/data/access.log", str(log))
    options = f"{{\n\tadmin off\n\tskip_install_trust\n\thttp_port {http_port}\n\thttps_port {https_port}\n"
    config = tmp_path / "Caddyfile"
    config.write_text(re.sub(r"^\{\n", lambda _: options, text, count=1, flags=re.M), encoding="utf-8")
    env = {**os.environ, "HOME": str(tmp_path), "XDG_DATA_HOME": str(tmp_path / "data"), **SITE_ENV}
    with subprocess.Popen([caddy, "run", "--config", str(config), "--adapter", "caddyfile"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env) as server:
        try:
            yield http_port, https_port, log
        finally:
            server.terminate()


def _ask(port: int, path: str, **headers: str) -> int:
    """The answer to a request without encryption, waiting for the server to be there (ten seconds at most)."""
    for _ in range(100):
        try:
            connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            connection.request("GET", path, headers={"Host": SITE_ENV["PREDIGOL_SITE"], **headers})
            return connection.getresponse().status
        except ConnectionError:
            time.sleep(0.1)
    raise AssertionError("caddy did not start")


def _lines(log: Path, wanted: int) -> list[str]:
    for _ in range(50):
        lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
        if len(lines) >= wanted:
            return lines
        time.sleep(0.1)
    raise AssertionError(f"{wanted} lines in the log")


@needs_caddy
def test_www_says_that_the_domain_is_only_https_before_it_sends_the_reader_on(tmp_path: Path) -> None:
    www = f"www.{SITE_ENV['PREDIGOL_DOMAIN']}"
    route = next(route for server in _adapted(tmp_path)["apps"]["http"]["servers"].values() for route in server["routes"]
                 if route.get("match") == [{"host": [www]}])
    kinds = [node["handler"] for node in _walk(route) if node.get("handler") in ("headers", "static_response")]
    assert kinds == ["headers", "static_response"], "the header goes on the redirect itself"
    header = next(node for node in _walk(route) if node.get("handler") == "headers")
    assert header["response"]["set"]["Strict-Transport-Security"] == ["max-age=31536000; includeSubDomains"]
    assert set(header["response"]["set"]) == set(SECURITY_HEADERS)


@needs_caddy
def test_a_request_waits_for_the_container_a_release_puts_in_place_and_the_health_check_does_not(tmp_path: Path) -> None:
    """OPS-029: the API is away for 15 to 25 seconds in every release. Measured with four requests a second of each kind while both containers were replaced: 36 of 160
    calls to the API and 6 of 160 pages failed before, none after. In production the longest wait has been 26.5 seconds: the limit leaves room above it. /health keeps
    saying what there is, or nobody would know that the site is down."""
    proxies = [node for node in _walk(_site_routes(tmp_path)) if node.get("handler") == "reverse_proxy"]
    waits = [(proxy["upstreams"][0]["dial"], proxy.get("load_balancing")) for proxy in proxies]
    patient = {"try_duration": 45_000_000_000, "try_interval": 250_000_000}
    # a picture is not waited for: the page has its initials
    assert sorted(waits, key=str) == sorted([("api:8000", patient), ("api:8000", None), *[("web:3000", patient)] * 3, *[("media:8080", None)] * 5], key=str)
    health = next(route for route in _site_routes(tmp_path) if _paths(route) == ["/health"])
    assert [node.get("load_balancing") for node in _walk(health) if node.get("handler") == "reverse_proxy"] == [None]


@needs_caddy
def test_caddy_gives_every_path_the_same_headers_except_the_policy_of_the_two_that_have_their_own(tmp_path: Path) -> None:
    routes = _site_routes(tmp_path)
    carrying = [node for node in _walk(routes) if node.get("handler") == "headers" and "Strict-Transport-Security" in node["response"].get("set", {})]
    assert len(carrying) == 3, "the page block, the server-function block and the images'"
    for node in carrying:
        assert all(name in node["response"]["set"] for name in SECURITY_HEADERS) and node["response"]["delete"] == ["Server", "Via"]
        assert node["response"]["deferred"] is True
    wide = next(route for route in routes if route.get("match") == [{"not": [{"path": ["/_serverFn/*", "/media/*"]}]}])
    policy = next(node["response"] for node in wide["handle"] if "Content-Security-Policy" in node["response"]["set"])
    assert policy["set"] == {"Content-Security-Policy": [_default_policy()]}
    assert policy["require"] == {"headers": {"Content-Security-Policy": None}}, "only when the answer brings none (SEG-022)"


# --- the images of the site (SEG-039) --------------------------------------------------------------------------------------------------------


def test_the_front_door_and_the_worker_know_the_same_five_forms_of_an_image() -> None:
    from fbi.images.address import KINDS, Address, of_path

    said = re.search(r"path_regexp image (\S+)$", _block(_code(), r"handle /media/\*"), flags=re.M)
    assert said
    good = [Address(kind, key).path for kind in KINDS for key in (("es", "gb-eng", "xk") if kind == "flags" else ("1", "33", "698530", "999999999"))]
    bad = ["football/venues/1.png", "football/teams/0.png", "football/teams/01.png", "football/teams/1.jpg", "football/teams/1234567890.png", "football/teams/.png", "flags/ES.svg",
           "flags/e.svg", "flags/spain.svg", "flags/es.png/..", "football/teams/1.png/", "book.sqlite", "new/teams-1", "football/teams/../../book.sqlite", ""]  # fmt: skip
    for path in good:
        assert of_path(path) and re.fullmatch(said[1], f"/media/{path}"), path
    for path in bad:
        assert not of_path(path) and not re.fullmatch(said[1], f"/media/{path}"), path
    # the door does not tell a flag in PNG from a crest in SVG; the disk does, and nobody writes one
    assert re.fullmatch(said[1], "/media/flags/es.png") and not of_path("flags/es.png")


def test_the_front_door_and_the_worker_know_the_same_small_crests() -> None:
    """UX-611: a club's and a competition's, at the size of a list. The provider has none of them, so none is ever asked for."""
    from fbi.images.address import KINDS, LISTED, Address, of_path, small_of

    block = _block(_code(), r"handle /media/\*")
    listed, image = (re.search(rf"path_regexp {name} (\S+)$", block, flags=re.M) for name in ("listed", "image"))
    assert listed and image
    for kind in KINDS:
        path = Address(kind, "es" if kind == "flags" else "33").path
        assert not re.fullmatch(listed[1], f"/media/{path}"), "the whole one has its own rule"
        beside = small_of(path)
        assert (beside is not None) == (kind in LISTED), kind
        if beside:
            assert re.fullmatch(listed[1], f"/media/{beside}") and not re.fullmatch(image[1], f"/media/{beside}"), "one rule each"
            assert of_path(beside) is None, "the provider has none of these"
    for path in ("football/players/7.s.png", "football/coachs/7.s.png", "flags/es.s.png", "football/teams/0.s.png", "football/teams/1234567890.s.png", "football/teams/33.s.jpg",
                 "football/teams/33.s.s.png", "football/teams/33.s.png/..", "football/teams/../../book.s.png"):  # fmt: skip
        assert not re.fullmatch(listed[1], f"/media/{path}"), path


def test_a_picture_runs_nothing_and_no_other_site_shows_it() -> None:
    headers = _block(_block(_code(), r"handle /media/\*"), r"header")
    assert "Content-Security-Policy \"default-src 'none'; style-src 'unsafe-inline'; sandbox\"" in headers
    assert 'Cross-Origin-Resource-Policy "same-origin"' in headers and 'X-Robots-Tag "noindex"' in headers and "import security_headers" in headers


@needs_caddy
def test_caddy_serves_the_images_and_nothing_else_of_their_path(tmp_path: Path) -> None:
    """The order Caddy runs it in: the headers, the images that are not written in the log, the names a picture may have, and a 404 for all the rest."""
    route = next(route for route in _site_routes(tmp_path) if _paths(route) == ["/media/*"])
    steps = route["handle"][0]["routes"]
    kinds = [handler["handler"] for step in steps for handler in step["handle"]]
    assert kinds == ["vars", "vars", "headers", "headers", "subroute", "subroute", "static_response"], kinds
    quiet, both = steps[:2], [step for step in steps if step["handle"][0]["handler"] == "subroute"]
    pictures, listed = sorted(both, key=lambda step: step["match"][0]["path_regexp"]["name"])
    assert all(step["handle"][0] == {"handler": "vars", "log_skip": True} for step in quiet)
    assert sorted((step["match"] for step in quiet), key=str) == sorted((step["match"] for step in both), key=str)
    for step in both:
        assert set(step["match"][0]) == {"method", "path_regexp"} and step["match"][0]["method"] == ["GET", "HEAD"]
    assert "match" not in steps[-1] and steps[-1]["handle"] == [{"handler": "static_response", "status_code": 404}]
    asked = [node for node in _walk(pictures) if node.get("handler") == "rewrite"]
    assert sorted(node["uri"] for node in asked) == ["/{http.regexp.image.1}.jpg", "/{http.regexp.image.1}.webp", "/{http.regexp.image.1}{http.regexp.image.2}"]
    kept = [node["headers"]["response"]["set"]["Cache-Control"] for node in _walk(pictures) if node.get("handler") == "reverse_proxy"]
    assert kept == [["public, max-age=604800, stale-while-revalidate=2592000"]] * 3
    # the small crests (UX-611): the one of the lists and, until the worker writes it, the whole one, which nobody keeps for a week in its place
    asked = [node for node in _walk(listed) if node.get("handler") == "rewrite"]
    assert sorted(node["uri"] for node in asked) == ["/{http.regexp.listed.1}.png", "/{http.regexp.listed.1}.s.png"]
    first, instead = [node for node in _walk(listed) if node.get("handler") == "reverse_proxy"]
    assert first["headers"]["response"]["set"]["Cache-Control"] == ["public, max-age=604800, stale-while-revalidate=2592000"] and "headers" not in instead
    default = next(node["response"] for node in _walk(steps) if node.get("handler") == "headers" and node["response"].get("require"))
    assert default["set"] == {"Cache-Control": ["public, max-age=3600"]}, "a picture that is not there is asked for again in an hour"


# --- the scripts that probe a running server (tried against a server that behaves as the rule does, and against one that does not) ---------------


def _norm(path: str) -> str:
    """The path as Caddy matches it: decoded, dot segments resolved, trailing slash kept."""
    decoded = unquote(urlsplit(path).path)
    cleaned = posixpath.normpath(decoded)
    return cleaned + "/" if decoded.endswith("/") and not cleaned.endswith("/") else cleaned


class _Door(BaseHTTPRequestHandler):
    """A server that answers as the front door does when ``obey`` is true: /_serverFn/* is refused by the three tests; everything else goes on."""

    obey = True

    def _answer(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            self.rfile.read(length)
        path = _norm(self.path)
        in_rule = path.lower().startswith("/_serverfn/")
        refused = in_rule and (
            self.headers.get("X-Tsr-Serverfn") != "true"
            or self.headers.get("Sec-Fetch-Mode") == "navigate"
            or "text/html" in (self.headers.get("Accept") or "")
        )
        if refused and self.obey:
            self.send_response(403)
            self.send_header("Content-Security-Policy", "default-src 'none'")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        body = f"<html>{self.path}</html>".encode() if not self.obey else b"web"
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Security-Policy", "default-src 'self'")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        self._answer()

    def do_POST(self) -> None:
        self._answer()

    def log_message(self, format: str, *args: Any) -> None:
        pass


def _serve(obey: bool) -> tuple[ThreadingHTTPServer, str]:
    handler = type("Door", (_Door,), {"obey": obey})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def _run(script: str, base: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["bash", str(KIT / "bin" / script), base], capture_output=True, text=True, timeout=120, check=False)


needs_curl = pytest.mark.skipif(shutil.which("curl") is None or shutil.which("bash") is None, reason="the probe scripts need bash and curl")


@needs_curl
@pytest.mark.parametrize("script", ["serverfn-matrix.sh", "serverfn-probe.sh"])
def test_the_probe_scripts_pass_against_a_server_that_behaves_as_the_rule_does(script: str) -> None:
    server, base = _serve(obey=True)
    try:
        done = _run(script, base)
    finally:
        server.shutdown()
    assert done.returncode == 0, done.stdout[-1500:]
    assert " 0 mismatches" in done.stdout or " 0 reflected-as-html" in done.stdout


@needs_curl
def test_the_matrix_fails_against_a_server_that_lets_everything_through() -> None:
    server, base = _serve(obey=False)
    try:
        done = _run("serverfn-matrix.sh", base)
    finally:
        server.shutdown()
    assert done.returncode != 0 and "MISMATCH" in done.stdout


@needs_curl
def test_the_marker_probe_fails_against_a_server_that_reflects_the_marker_as_html() -> None:
    server, base = _serve(obey=False)
    try:
        done = _run("serverfn-probe.sh", base)
    finally:
        server.shutdown()
    assert done.returncode != 0 and "FAIL" in done.stdout
