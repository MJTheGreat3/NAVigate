"""The one place that talks to the network: browser User-Agent, retries, and a polite pause."""

import json
import time
import urllib.parse
import urllib.request

USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"
RETRIES = 3
RETRY_PAUSE = 5  # seconds
POLITE_PAUSE = 1  # seconds between requests; most sources are scraped


def fetch(url: str, **kwargs) -> str:
    return fetch_bytes(url, **kwargs).decode("utf-8", errors="replace")


def fetch_bytes(url: str, *, form: dict | None = None, json_body: dict | None = None, timeout: int = 60) -> bytes:
    """GET, or POST when `form` or `json_body` is given. Retries, then raises the last error."""
    headers = {"User-Agent": USER_AGENT}
    data = None
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
    elif json_body is not None:
        data = json.dumps(json_body).encode()
        headers["Content-Type"] = "application/json"
    for attempt in range(1, RETRIES + 1):
        try:
            time.sleep(POLITE_PAUSE)
            req = urllib.request.Request(url, data=data, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except OSError as e:
            if attempt == RETRIES:
                raise
            if getattr(e, "code", None) == 429:  # rate limited: honour Retry-After, else back off hard
                time.sleep(int(e.headers.get("Retry-After") or 0) or 60 * attempt)
            else:
                time.sleep(RETRY_PAUSE)


def fetch_json(url: str, **kwargs):
    return json.loads(fetch(url, **kwargs))
