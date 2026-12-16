from __future__ import annotations

import re
from collections.abc import Iterable


_LOCATION_ALIASES = {
    "on": "ontario",
    "bc": "british columbia",
    "ab": "alberta",
    "qc": "quebec",
    "mb": "manitoba",
    "sk": "saskatchewan",
    "ns": "nova scotia",
    "nb": "new brunswick",
    "nl": "newfoundland and labrador",
    "pe": "prince edward island",
    "pei": "prince edward island",
    "nyc": "new york",
    "sf": "san francisco",
    "bangalore": "bengaluru",
    "gurgaon": "gurugram",
    "wfh": "remote",
    "work from home": "remote",
    "usa": "united states",
    "us": "united states",
}


def _location_tokens(value: str | None) -> set[str]:
    text = re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()
    if not text:
        return set()
    for alias, canonical in sorted(
        _LOCATION_ALIASES.items(), key=lambda item: len(item[0]), reverse=True
    ):
        text = re.sub(rf"\b{re.escape(alias)}\b", canonical, text)
    return set(text.split())


def location_matches(preferred_locations: Iterable[str], job_location: str | None) -> bool:
    preferred = [location for location in preferred_locations if location and location.strip()]
    if not preferred:
        return True
    if not job_location:
        return False

    job_tokens = _location_tokens(job_location)
    for location in preferred:
        preferred_tokens = _location_tokens(location)
        if not preferred_tokens:
            continue
        if preferred_tokens == {"remote"}:
            if "remote" in job_tokens:
                return True
            continue
        if preferred_tokens <= job_tokens or job_tokens <= preferred_tokens:
            return True
    return False
