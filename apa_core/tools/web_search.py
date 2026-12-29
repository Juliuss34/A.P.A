from __future__ import annotations
import json, os, re, urllib.parse, urllib.request
from html import unescape
from typing import Any, Dict, List

DEFAULT_UA = "APA-Agent/4.6 (+local)"
TIMEOUT_SEC = float(os.environ.get("APA_WEB_TIMEOUT", "12"))

def _http_get_json(url: str, headers: Dict[str, str] | None = None) -> Any:
    hdrs = {"User-Agent": DEFAULT_UA, "Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs, method="GET")
    with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:
        ctype = (resp.headers.get("Content-Type") or "").lower()
        if "json" not in ctype and "text" not in ctype:
            raise ValueError(f"Type MIME non supporte: {ctype}")
        raw = resp.read(1_500_000)
        return json.loads(raw.decode("utf-8", errors="replace"))

def _search_searxng(query: str, max_results: int) -> List[Dict[str, str]]:
    base = (os.environ.get("SEARXNG_URL") or "").strip().rstrip("/")
    if not base:
        return []
    url = f"{base}/search?q={urllib.parse.quote(query)}&format=json"
    data = _http_get_json(url)
    out: List[Dict[str, str]] = []
    for item in (data.get("results") or [])[:max_results]:
        if isinstance(item, dict) and item.get("url"):
            out.append({
                "title": str(item.get("title") or "").strip(),
                "url": str(item.get("url") or "").strip(),
                "snippet": str(item.get("content") or "").strip(),
                "source": "searxng",
            })
    return out

def _search_brave(query: str, max_results: int) -> List[Dict[str, str]]:
    key = (os.environ.get("BRAVE_API_KEY") or "").strip()
    if not key:
        return []
    url = f"https://api.search.brave.com/res/v1/web/search?q={urllib.parse.quote(query)}&count={max_results}"
    data = _http_get_json(url, headers={"X-Subscription-Token": key})
    out: List[Dict[str, str]] = []
    for item in ((data.get("web") or {}).get("results") or [])[:max_results]:
        if isinstance(item, dict) and item.get("url"):
            out.append({
                "title": str(item.get("title") or "").strip(),
                "url": str(item.get("url") or "").strip(),
                "snippet": str(item.get("description") or "").strip(),
                "source": "brave",
            })
    return out

def _search_ddg_html(query: str, max_results: int) -> List[Dict[str, str]]:
    url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query)}"
    req = urllib.request.Request(url, headers={"User-Agent": DEFAULT_UA}, method="GET")
    with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:
        ctype = (resp.headers.get("Content-Type") or "").lower()
        if "text/html" not in ctype:
            return []
        html = resp.read(1_500_000).decode("utf-8", errors="replace")
    links = re.findall(r'<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', html, flags=re.DOTALL)
    snips = re.findall(r'<a[^>]*class="result__snippet"[^>]*>(.*?)</a>|<div[^>]*class="result__snippet"[^>]*>(.*?)</div>', html, flags=re.DOTALL)
    out: List[Dict[str, str]] = []
    for i, (href, title_html) in enumerate(links[:max_results]):
        title = re.sub(r"<[^>]+>", "", title_html)
        title = unescape(re.sub(r"\s+", " ", title)).strip()
        snip_raw = ""
        if i < len(snips):
            snip_raw = snips[i][0] or snips[i][1] or ""
        snip = unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", snip_raw))).strip()
        out.append({"title": title, "url": unescape(href).strip(), "snippet": snip, "source": "duckduckgo"})
    return out

def web_search(query: str, max_results: int = 5) -> Dict[str, Any]:
    q = (query or "").strip()
    if not q:
        return {"ok": False, "error": "Requete vide", "results": []}
    limit = max(1, min(int(max_results), 10))
    errors: List[str] = []
    for fn in (_search_searxng, _search_brave, _search_ddg_html):
        try:
            results = fn(q, limit)
            if results:
                return {"ok": True, "query": q, "results": results, "errors": errors}
        except Exception as exc:
            errors.append(f"{fn.__name__}: {exc}")
    return {"ok": False, "query": q, "results": [], "errors": errors}
