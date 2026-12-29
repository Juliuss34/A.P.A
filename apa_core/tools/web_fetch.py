from __future__ import annotations
import os, re, urllib.parse, urllib.request
from datetime import datetime, timezone
from html import unescape
from typing import Any, Dict

ALLOWED_MIME_PREFIXES = ("text/html", "application/xhtml+xml", "text/plain")
BLOCKED_EXTS = (".exe", ".msi", ".bat", ".cmd", ".ps1", ".sh", ".zip", ".rar", ".7z", ".tar", ".gz", ".bin", ".iso", ".dll", ".dmg")
MAX_BYTES = int(os.environ.get("APA_FETCH_MAX_BYTES", str(1_500_000)))
TIMEOUT_SEC = float(os.environ.get("APA_WEB_TIMEOUT", "12"))

def _extract_title(html: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", html, flags=re.DOTALL | re.IGNORECASE)
    if not m:
        return ""
    return unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(1)))).strip()

def _extract_meta(html: str, name: str) -> str:
    q_name = re.escape(name)
    m = re.search(r'<meta[^>]+(?:name|property)=["\']' + q_name + r'["\'][^>]+content=["\']([^"\']*)["\']', html, flags=re.IGNORECASE)
    if not m:
        m = re.search(r'content=["\']([^"\']*)["\'][^>]+(?:name|property)=["\']' + q_name + r'["\']', html, flags=re.IGNORECASE)
    return unescape(m.group(1)).strip() if m else ""

def _html_to_text(html: str) -> str:
    cleaned = re.sub(r"<(script|style|noscript|svg|iframe)[^>]*>.*?</\1>", " ", html, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", cleaned)
    text = unescape(text)
    return re.sub(r"\s+", " ", text).strip()

def web_fetch(url: str, max_chars: int = 2500) -> Dict[str, Any]:
    raw_url = (url or "").strip()
    parsed = urllib.parse.urlparse(raw_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return {"ok": False, "error": "URL invalide ou schema interdit (http/https uniquement)", "url": raw_url}
    path_low = (parsed.path or "").lower()
    if any(path_low.endswith(ext) for ext in BLOCKED_EXTS):
        return {"ok": False, "error": "Extension binaire/archive bloquee par politique anti-telechargement", "url": raw_url}

    req = urllib.request.Request(raw_url, headers={"User-Agent": "APA-Agent/4.6 (+fetch)"}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            mime = ctype.split(";")[0].strip()
            if not any(mime.startswith(p) for p in ALLOWED_MIME_PREFIXES):
                return {"ok": False, "error": f"Type MIME refuse (non-texte): {mime or 'inconnu'}", "url": raw_url}
            clen = resp.headers.get("Content-Length")
            if clen and clen.isdigit() and int(clen) > MAX_BYTES:
                return {"ok": False, "error": f"Contenu trop volumineux ({clen} octets)", "url": raw_url}
            raw = resp.read(MAX_BYTES + 1)
            truncated = len(raw) > MAX_BYTES
            raw = raw[:MAX_BYTES]
            text_raw = raw.decode("utf-8", errors="replace")
            if mime == "text/plain":
                title = parsed.netloc
                clean_text = re.sub(r"\s+", " ", text_raw).strip()
                author = ""
                lang = ""
                pub_date = resp.headers.get("Last-Modified") or ""
            else:
                title = _extract_title(text_raw) or parsed.netloc
                clean_text = _html_to_text(text_raw)
                author = _extract_meta(text_raw, "author")
                lang = _extract_meta(text_raw, "og:locale") or ""
                pub_date = _extract_meta(text_raw, "article:published_time") or resp.headers.get("Last-Modified") or ""

            limit = max(200, min(int(max_chars), 12000))
            excerpt = clean_text[:limit]
            return {
                "ok": True,
                "title": title,
                "url": resp.geturl() or raw_url,
                "date": pub_date or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                "excerpt": excerpt,
                "metadata": {
                    "mime": mime,
                    "status": getattr(resp, "status", 200),
                    "author": author,
                    "lang": lang,
                    "truncated": truncated or (len(clean_text) > limit),
                },
            }
    except Exception as exc:
        return {"ok": False, "error": str(exc), "url": raw_url}
