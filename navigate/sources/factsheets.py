"""Fund manager data (4C, 4D) from each fund house's monthly factsheet PDF, read by an LLM.

The LLM is any OpenAI-compatible endpoint, local Ollama by default. Switch with env vars:
NAVIGATE_LLM_URL, NAVIGATE_LLM_MODEL, NAVIGATE_LLM_KEY."""

import json
import os
import re
import subprocess
import tempfile
from datetime import date, datetime

from ..http import fetch, fetch_bytes

INDEX = "https://www.advisorkhoj.com/mutual-funds-research/factsheet/{amc}/{year}"
LLM_URL = os.environ.get("NAVIGATE_LLM_URL", "http://localhost:11434/v1")
LLM_MODEL = os.environ.get("NAVIGATE_LLM_MODEL", "qwen2.5:7b")
LLM_KEY = os.environ.get("NAVIGATE_LLM_KEY", "ollama")

# mfapi fund house -> Advisorkhoj factsheet index name, where they differ.
AMC_ALIASES = {"Mahindra Manulife Mutual Fund": "Mahindra Mutual Fund"}
_MONTH = re.compile(r"^(January|February|March|April|May|June|July|August|September|October|November|December) (\d{4})$")


def latest_factsheet(amc: str, today: date) -> tuple[str, date]:
    """URL and month of the newest factsheet in Advisorkhoj's index for a fund house."""
    amc = AMC_ALIASES.get(amc, amc).replace(" ", "-")
    for year in (today.year, today.year - 1):
        page = fetch(INDEX.format(amc=amc, year=year))
        found = []
        for href, text in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', page, flags=re.S):
            m = _MONTH.match(" ".join(re.sub(r"<[^>]+>", " ", text).split()))
            if m and href.startswith("http") and "advisorkhoj" not in href:
                found.append((datetime.strptime(m.group(0), "%B %Y").date(), href.replace("&amp;", "&")))
        if found:
            month, url = max(found)
            return url, month
    raise LookupError(f"no factsheet listed for {amc}")


def pdf_pages(pdf: bytes) -> list[str]:
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(pdf)
        f.flush()
        text = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True, check=True).stdout
    return text.split("\f")


def scheme_text(pages: list[str], fund_name: str) -> str | None:
    """The fund's own page(s): pages whose first three lines name the fund. Summary tables
    mention every fund but never in their heading. Returns up to two such pages."""
    want = " ".join(re.sub(r"\(.*?\)", " ", fund_name).lower().split())
    own = [p for p in pages
           if want in " ".join([" ".join(l.split()) for l in p.splitlines() if l.strip()][:3]).lower()]
    return "\n".join(own[:2]) or None


def manager_excerpt(text: str, context: int = 6, limit: int = 4000) -> str:
    """Lines near manager/experience/since mentions, so the prompt fits a small model's context."""
    lines = [" ".join(l.split()) for l in text.splitlines()]
    keep = set()
    for i, line in enumerate(lines):
        if re.search(r"fund manager|managing|managed by|experience|w\.e\.f", line, re.I):
            keep.update(range(max(0, i - context), min(len(lines), i + context + 1)))
    return "\n".join(lines[i] for i in sorted(keep) if lines[i])[:limit]


PROMPT = """From this mutual fund factsheet excerpt for "{fund}", list every fund manager of this scheme.
Return JSON: {{"managers": [{{"name": str, "role": str, "managing_since": "YYYY-MM-DD" or "YYYY-MM",
"experience_years": number or null}}]}}.
role: the label used, e.g. "Fund Manager", "Assistant Fund Manager", "Dedicated Fund Manager for Overseas Investments".
managing_since: when they started managing THIS scheme. experience_years: total years of experience if stated, else null.
Use only what the excerpt says. Excerpt:
{excerpt}"""


def ask_llm(prompt: str) -> dict:
    body = {"model": LLM_MODEL, "temperature": 0, "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt}]}
    import urllib.request  # the shared fetch() sends no auth header; the LLM call needs one
    req = urllib.request.Request(LLM_URL.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {LLM_KEY}"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(json.loads(resp.read())["choices"][0]["message"]["content"])


def _since(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date() if len(value) == 10 else datetime.strptime(value, "%Y-%m").date()


def validate(answer: dict, source: str, today: date) -> list[dict]:
    """Keep the answer only if every manager's name is in the source text, the start date parses
    and isn't in the future, and experience is plausible. Raises ValueError otherwise."""
    flat = " ".join(source.lower().split())
    out = []
    for m in answer.get("managers") or []:
        name = " ".join(str(m.get("name", "")).split())
        if not name or name.lower().replace("mr. ", "").replace("ms. ", "") not in flat:
            raise ValueError(f"manager {name!r} not found in the factsheet text")
        since = _since(str(m.get("managing_since")))
        if since > today or str(since.year) not in flat:
            raise ValueError(f"{name}: managing since {since} is in the future or not in the factsheet")
        exp = m.get("experience_years")
        if exp is not None and (not 0 < float(exp) < 60 or not re.search(rf"\b{float(exp):g}\b", flat)):
            raise ValueError(f"{name}: experience {exp} is implausible or not in the factsheet")
        out.append({"name": name, "role": m.get("role") or "", "since": since,
                    "experience_years": None if exp is None else float(exp)})
    if not out:
        raise ValueError("no managers found")
    return out


def managers(amc: str, fund_name: str, today: date) -> dict:
    """{factsheet_month, url, managers: [{name, role, since, experience_years}]} for one fund."""
    url, month = latest_factsheet(amc, today)
    text = scheme_text(pdf_pages(fetch_bytes(url, timeout=300)), fund_name)
    if not text:
        raise LookupError(f"{fund_name!r} has no page of its own in {url}")
    excerpt = manager_excerpt(text)
    return {"factsheet_month": month, "url": url,
            "managers": validate(ask_llm(PROMPT.format(fund=fund_name, excerpt=excerpt)), excerpt, today)}
