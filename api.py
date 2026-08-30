"""Pure-Python Taxsys API client — no HASS imports, fully testable standalone.

Mirrors the logic in ~/scripts/taxsys_planning.py but is structured as an
importable class for use from coordinator.py via hass.async_add_executor_job.

Key requirements:
- curl_cffi impersonate="chrome110" (plain requests / aiohttp both JA3-rejected)
- Password MUST be SHA512("BSA" + plaintext) — NEVER send plaintext
- Server returns HTTP 200 even on auth failure; check loginrequest.status == "200"
- deeltype="1" for the upcoming ride list (NOT "2", which is the participant card)
- Live GPS (wgngps_lat / wgngps_lon) is populated ONLY while the driver is en-route
"""

import html as htmlmod
import json
import logging
import re

from curl_cffi import requests
from curl_cffi.requests.errors import RequestsError

from .const import (
    GETXML_URL,
    IMPERSONATE,
    REQUEST_TIMEOUT,
    DEELTYPE_UPCOMING,
)

_LOGGER = logging.getLogger(__name__)


class TaxsysError(RuntimeError):
    """Any recoverable failure talking to the Taxsys portal."""


def _headers(company: str) -> dict:
    return {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36"
        ),
        "Accept": "*/*",
        "Accept-Language": "en-NL,en;q=0.9",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "Origin": "https://portaal.taxsys.nl",
        "Referer": f"https://portaal.taxsys.nl/gvpapp/?company={company}",
    }


class TaxsysClient:
    """Synchronous Taxsys API client (run in an executor thread from HASS)."""

    def __init__(self, username: str, password_hash: str, company: str) -> None:
        self.username = username
        self.password_hash = password_hash
        self.company = company
        self._headers = _headers(company)
        self._session = requests.Session(impersonate=IMPERSONATE)
        self.dnnr: str | None = None

    # ------------------------------------------------------------------ core

    def _post(self, data: dict) -> requests.Response:
        """POST to getxml with the company query param; wraps network errors."""
        try:
            return self._session.post(
                GETXML_URL,
                params={"company": self.company},
                data=data,
                headers=self._headers,
                timeout=REQUEST_TIMEOUT,
            )
        except RequestsError as exc:
            raise TaxsysError(f"Network error contacting Taxsys: {exc}") from exc

    @staticmethod
    def _parse_json(resp: requests.Response, context: str) -> dict:
        """Parse JSON body; raise TaxsysError on non-200 or non-JSON."""
        if resp.status_code != 200:
            raise TaxsysError(f"{context}: HTTP {resp.status_code}")
        try:
            return resp.json()
        except (ValueError, json.JSONDecodeError) as exc:
            snippet = resp.text[:120].replace("\n", " ")
            raise TaxsysError(
                f"{context}: expected JSON, got '{snippet}...' ({exc})"
            ) from exc

    # ----------------------------------------------------------------- auth

    def login(self) -> str:
        """Authenticate; caches and returns dnnr (participant number)."""
        resp = self._post(
            {
                "type": "1",
                "fldusername": self.username,
                "fldpasswd": self.password_hash,  # SHA512("BSA" + plaintext)
                "fldrememberme": "false",
                "token": "",
            }
        )
        body = self._parse_json(resp, "Login").get("loginrequest")
        if not isinstance(body, dict):
            raise TaxsysError("Login: unexpected response shape (no loginrequest)")
        # The server returns HTTP 200 even when auth fails — check body status.
        if body.get("status") != "200":
            raise TaxsysError(
                f"Login rejected: status={body.get('status')!r} "
                f"error={body.get('error') or '(none)'}"
            )
        try:
            self.dnnr = body["dlist"][0]["dl"][0]["dnnr"]
        except (KeyError, IndexError, TypeError) as exc:
            raise TaxsysError("Login: no participant (dnnr) in response") from exc
        _LOGGER.debug("Taxsys login OK, dnnr=%s", self.dnnr)
        return self.dnnr

    # ------------------------------------------------------------- ride list

    def _ride_list_html(self) -> str:
        """Raw HTML of the upcoming-rides list (deeltype=1)."""
        resp = self._post(
            {
                "type": "2",
                "pagenum": "3",
                "company": self.company,
                "deeltype": DEELTYPE_UPCOMING,
                "dnnr": self.dnnr,
            }
        )
        if resp.status_code != 200:
            raise TaxsysError(f"Ride list: HTTP {resp.status_code}")
        return resp.text

    def list_rides(self) -> list[dict]:
        """Parse the ride-list HTML into dicts (no extra requests).

        Keys: dnnr, routedatum, routenr, company, weekday, date, direction,
              depart, pickup, arrive, dropoff, driver, status.
        """
        return parse_ride_list(self._ride_list_html())

    # ----------------------------------------------------------- ride detail

    def ride_detail(self, routenr: str, routedatum: str) -> dict:
        """Fetch full detail JSON for one ride (the gvpritrequest dict).

        Live GPS keys wgngps_lat / wgngps_lon are populated ONLY while the
        driver is en-route; check for truthy values before using.
        Note: the API returns 'wgngps_lon' (not 'lng').
        """
        resp = self._post(
            {
                "type": "0",
                "action": "getdeelnemersrit",
                "company": self.company,
                "dnnr": self.dnnr,
                "routenr": routenr,
                "routedatum": routedatum,
            }
        )
        body = self._parse_json(resp, f"Ride {routenr}").get("gvpritrequest")
        if not isinstance(body, dict):
            raise TaxsysError(f"Ride {routenr}: unexpected response shape")
        if body.get("status") != "200":
            raise TaxsysError(
                f"Ride {routenr}: status={body.get('status')!r} "
                f"melding={body.get('melding') or '(none)'}"
            )
        return body

    # --------------------------------------------------------- full refresh

    def fetch_fast(self) -> dict:
        """Login + ride list, plus detail for the NEXT ride only (~3 requests).

        Used for the first refresh so HASS doesn't time out: fetch_all() issues
        one detail request per ride (~30s for 10 rides), which overran
        async_config_entry_first_refresh() and left every entity at 'unknown'.

        We still fetch detail for the single next ride, because that is what
        supplies coordinates for the device_tracker. Without it the tracker has
        no position on startup and is filtered out of entity pickers.
        """
        self.login()
        html = self._ride_list_html()
        _LOGGER.debug("Taxsys ride-list HTML length: %d, has listview: %s",
                      len(html), 'data-role="listview"' in html)
        rides = parse_ride_list(html)
        _LOGGER.debug("Taxsys fetch_fast: found %d rides", len(rides))

        entries = [{"summary": r, "detail": None, "error": None} for r in rides]
        active_gps = None

        # One extra request: detail for the next ride only (coords + live GPS).
        if entries:
            first = entries[0]
            try:
                detail = self.ride_detail(
                    first["summary"]["routenr"], first["summary"]["routedatum"]
                )
                first["detail"] = detail
                active_gps = _extract_active_gps(detail)
            except TaxsysError as exc:
                _LOGGER.debug("fetch_fast: next-ride detail unavailable: %s", exc)
                first["error"] = str(exc)

        return {
            "dnnr": self.dnnr,
            "rides": entries,
            "active_gps": active_gps,
        }

    def fetch_all(self) -> dict:
        """Login, list rides, fetch detail for each ride; return aggregated data.

        Returns a dict suitable for consumption by coordinator / sensors:
        {
            "dnnr": str,
            "rides": [                  # all upcoming rides with detail
                {
                    "summary": {...},   # from parse_ride_list()
                    "detail": {...},    # from ride_detail(), or None on failure
                    "error": str|None,
                },
                ...
            ],
            "active_gps": {             # populated only while driver is en-route
                "lat": float,
                "lon": float,
                "address": str,
            } | None,
        }
        """
        self.login()
        rides = self.list_rides()

        detailed = []
        active_gps = None

        for r in rides:
            try:
                detail = self.ride_detail(r["routenr"], r["routedatum"])
                detailed.append({"summary": r, "detail": detail, "error": None})
                # Live GPS, only present while the driver is en-route.
                if active_gps is None:
                    active_gps = _extract_active_gps(detail)
            except TaxsysError as exc:
                _LOGGER.warning("Could not fetch detail for ride %s: %s", r["routenr"], exc)
                detailed.append({"summary": r, "detail": None, "error": str(exc)})

        return {
            "dnnr": self.dnnr,
            "rides": detailed,
            "active_gps": active_gps,
        }


# ======================== HTML parsing helpers ========================


def _extract_active_gps(detail: dict) -> dict | None:
    """Return live vehicle GPS from a ride-detail dict, or None.

    The wgngps_* fields are populated ONLY between the moment the driver
    starts the ride and drop-off, so a non-empty value reliably means the
    vehicle is en-route right now.
    """
    if not detail or not detail.get("wgngps_lat"):
        return None
    try:
        return {
            "lat": float(detail["wgngps_lat"]),
            "lon": float(detail["wgngps_lon"]),  # API uses lon, not lng
            "address": detail.get("wgngps_adr", ""),
        }
    except (KeyError, TypeError, ValueError):
        return None


def _clean_driver_name(raw: str | None) -> str:
    """Normalise a driver name to the bare name, e.g. 'BART'.

    The ride-list HTML gives 'Chauffeur: 0309 - BART' while the ride-detail
    JSON field chf_displaynaam gives 'BART'. Strip any leading numeric
    employee code so both code paths yield the same sensor state.
    """
    if not raw:
        return ""
    name = raw.strip()
    # Drop a leading employee code: '0309 - BART' / '0309-BART' -> 'BART'
    name = re.sub(r"^\d+\s*-\s*", "", name)
    return name.strip()


def _clean(fragment: str) -> str:
    """Strip tags, decode entities, turn <br> into ' | ' separators."""
    fragment = re.sub(r"<br\s*/?>", " | ", fragment, flags=re.I)
    fragment = re.sub(r"<[^>]+>", "", fragment)
    fragment = htmlmod.unescape(fragment).replace("\xa0", " ")
    return re.sub(r"\s+", " ", fragment).strip(" |").strip()


def _split_time_addr(para: str) -> tuple[str, str]:
    """'07:38 RAVENHORST 11 | 3833WC LEUSDEN' -> ('07:38', 'RAVENHORST 11, 3833WC LEUSDEN')."""
    m = re.match(r"(\d{1,2}:\d{2})\s+(.*)", para)
    if not m:
        return "", para
    time_str, rest = m.group(1), m.group(2)
    return time_str, ", ".join(s.strip() for s in rest.split("|") if s.strip())


def parse_ride_list(doc: str) -> list[dict]:
    """Turn the deeltype=1 ride-list HTML into a list of ride dicts."""
    if 'data-role="listview"' not in doc:
        # Session lapse or markup change both land here rather than silently
        # returning an empty list that looks like "no rides".
        raise TaxsysError(
            "Ride-list page not recognised (session expired or markup changed)"
        )
    rides = []
    for li in re.findall(r"<li\b.*?</li>", doc, re.DOTALL):
        m = re.search(
            r"ShowDeelnemersRit\('([^']*)','([^']*)','([^']*)','([^']*)'", li
        )
        if not m:
            continue  # non-ride <li> (spacers, etc.)
        dnnr, routedatum, routenr, company = m.groups()

        weekday = date = direction = ""
        hdr = re.search(
            r'class="ui-block-a".*?<strong>(.*?)</strong>', li, re.DOTALL
        )
        if hdr:
            parts = [p.strip() for p in _clean(hdr.group(1)).split("|")]
            weekday = parts[0] if parts else ""
            if len(parts) > 1:
                bits = parts[1].split()
                date = bits[0] if bits else ""
                direction = " ".join(bits[1:])

        paras = [
            _clean(p)
            for p in re.findall(r'<p class="ritp"[^>]*>(.*?)</p>', li, re.DOTALL)
        ]
        times = [p for p in paras if re.match(r"\d{1,2}:\d{2}\b", p)]
        depart, pickup = _split_time_addr(times[0]) if times else ("", "")
        arrive, dropoff = _split_time_addr(times[1]) if len(times) > 1 else ("", "")

        driver = ""
        for p in paras:
            if p.startswith("Chauffeur"):
                driver = _clean_driver_name(re.sub(r"^Chauffeur:?\s*", "", p))

        st = re.search(
            r"background-color:#[0-9A-Fa-f]{3,6}[^>]*>(.*?)</div>", li, re.DOTALL
        )
        status = _clean(st.group(1)) if st else ""

        rides.append(
            dict(
                dnnr=dnnr,
                routedatum=routedatum,
                routenr=routenr,
                company=company,
                weekday=weekday,
                date=date,
                direction=direction,
                depart=depart,
                pickup=pickup,
                arrive=arrive,
                dropoff=dropoff,
                driver=driver,
                status=status,
            )
        )
    return rides
