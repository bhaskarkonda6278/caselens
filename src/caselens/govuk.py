"""Client for the public GOV.UK search and content APIs (no key needed)."""

import time

import httpx

BASE = "https://www.gov.uk"
ASSETS = "https://assets.publishing.service.gov.uk/"
FIELDS = "title,link,public_timestamp,case_state,market_sector,outcome_type,opened_date,closed_date"


class GovUk:
    def __init__(self, client: httpx.Client | None = None, retries: int = 3):
        self.http = client or httpx.Client(
            timeout=60, follow_redirects=True, headers={"User-Agent": "caselens/0.1"}
        )
        self.retries = retries

    def _get(self, url: str, **params) -> httpx.Response:
        for attempt in range(self.retries):
            try:
                r = self.http.get(url, params=params or None)
                if r.status_code not in (429, 500, 502, 503, 504):
                    r.raise_for_status()
                    return r
                err: Exception = httpx.HTTPStatusError(str(r.status_code), request=r.request, response=r)
            except httpx.TransportError as e:
                err = e
            if attempt + 1 < self.retries:
                time.sleep(2**attempt)
        raise err

    def merger_cases(self, opened_from: str | None = None, limit: int | None = None) -> list[dict]:
        """Merger cases, most recently updated first."""
        out: list[dict] = []
        while limit is None or len(out) < limit:
            size = 100 if limit is None else min(100, limit - len(out))
            params = {
                "filter_format": "cma_case",
                "filter_case_type": "mergers",
                "order": "-public_timestamp",
                "fields": FIELDS,
                "count": size,
                "start": len(out),
            }
            if opened_from:
                params["filter_opened_date"] = f"from:{opened_from}"
            batch = self._get(f"{BASE}/api/search.json", **params).json()["results"]
            out += batch
            if len(batch) < size:
                break
        return out

    def case(self, link: str) -> dict:
        if not link.startswith("/cma-cases/"):
            raise ValueError(f"not a CMA case path: {link}")
        return self._get(f"{BASE}/api/content{link}").json()

    def pdf(self, url: str) -> bytes:
        if not url.startswith(ASSETS):
            raise ValueError(f"refusing to download from outside GOV.UK assets: {url}")
        return self._get(url).content
