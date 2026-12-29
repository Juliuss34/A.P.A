from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional


def _http_get_json(url: str, timeout: int = 10) -> Dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "APA-V4.5/1.0 (local-first)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _http_get_text(url: str, timeout: int = 10) -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "APA-V4.5/1.0 (local-first)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


class V45Manager:
    def __init__(self, base_dir: Path, cache_ttl_sec: int = 300) -> None:
        self.base_dir = Path(base_dir).resolve()
        self.users_dir = self.base_dir / "users"
        self.cache_dir = self.base_dir / ".cache_v45"
        self.cache_ttl_sec = int(cache_ttl_sec)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.users_dir.mkdir(parents=True, exist_ok=True)

    def user_root(self, user_id: str) -> Path:
        safe_id = "".join(ch for ch in (user_id or "default") if ch.isalnum() or ch in ("_", "-")) or "default"
        root = (self.users_dir / safe_id).resolve()
        if root != self.users_dir and self.users_dir not in root.parents:
            raise PermissionError("Acces utilisateur hors perimetre.")
        (root / "notes").mkdir(parents=True, exist_ok=True)
        return root

    def get_or_create_profile(self, user_id: str) -> Dict[str, Any]:
        pfile = self.user_root(user_id) / "profile.json"
        if pfile.exists():
            return json.loads(pfile.read_text(encoding="utf-8"))
        profile = {
            "user_id": user_id or "default",
            "country": "FR",
            "language": "fr",
            "currency": "EUR",
            "city": "Paris",
            "geo_consent": False,
            "coords": None,
            "watchlist": ["EURUSD=X", "^GSPC", "AAPL"],
        }
        pfile.write_text(json.dumps(profile, indent=2, ensure_ascii=False), encoding="utf-8")
        return profile

    def update_profile(self, user_id: str, patch: Dict[str, Any]) -> Dict[str, Any]:
        profile = self.get_or_create_profile(user_id)
        for key in ("country", "language", "currency", "city", "geo_consent", "coords", "watchlist"):
            if key in patch:
                profile[key] = patch[key]
        if not profile.get("geo_consent"):
            profile["coords"] = None
        pfile = self.user_root(user_id) / "profile.json"
        pfile.write_text(json.dumps(profile, indent=2, ensure_ascii=False), encoding="utf-8")
        return profile

    def _cache_get(self, key: str) -> Optional[Any]:
        cfile = self.cache_dir / f"{key}.json"
        if not cfile.exists():
            return None
        try:
            payload = json.loads(cfile.read_text(encoding="utf-8"))
            if time.time() - payload.get("ts", 0) <= self.cache_ttl_sec:
                return payload.get("data")
        except Exception:
            return None
        return None

    def _cache_set(self, key: str, data: Any) -> None:
        cfile = self.cache_dir / f"{key}.json"
        cfile.write_text(json.dumps({"ts": time.time(), "data": data}, ensure_ascii=False), encoding="utf-8")

    def finance_quote(self, symbols: List[str]) -> Dict[str, Any]:
        clean = [s.strip().upper() for s in symbols if s and s.strip()][:8]
        key = "fin_" + "_".join(clean)
        cached = self._cache_get(key)
        if cached is not None:
            return {"source": "cache", "items": cached}

        items: List[Dict[str, Any]] = []
        for sym in clean:
            q_sym = urllib.parse.quote(sym)
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{q_sym}?range=1d&interval=5m"
            try:
                raw = _http_get_json(url)
                res = ((raw.get("chart") or {}).get("result") or [{}])[0]
                meta = res.get("meta") or {}
                items.append({
                    "symbol": sym,
                    "price": meta.get("regularMarketPrice"),
                    "prev_close": meta.get("chartPreviousClose"),
                    "currency": meta.get("currency"),
                    "exchange_state": meta.get("marketState"),
                })
            except Exception as exc:
                items.append({"symbol": sym, "error": str(exc)})
        self._cache_set(key, items)
        return {"source": "live", "items": items}

    def weather_forecast(self, user_id: str, city: Optional[str] = None) -> Dict[str, Any]:
        profile = self.get_or_create_profile(user_id)
        lat = lon = None
        label = city or profile.get("city") or "Paris"

        if profile.get("geo_consent") and isinstance(profile.get("coords"), dict):
            lat = profile["coords"].get("lat")
            lon = profile["coords"].get("lon")
            label = f"coords({lat},{lon})"

        if lat is None or lon is None:
            geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={urllib.parse.quote(label)}&count=1&language=fr"
            geo = _http_get_json(geo_url)
            results = geo.get("results") or []
            if not results:
                return {"error": f"Ville introuvable: {label}"}
            lat = results[0]["latitude"]
            lon = results[0]["longitude"]
            label = f"{results[0].get('name')}, {results[0].get('country_code', '')}"

        key = f"wx_{round(float(lat), 2)}_{round(float(lon), 2)}"
        cached = self._cache_get(key)
        if cached is not None:
            return {"source": "cache", "location": label, "current": cached}

        wx_url = (
            f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
            "&current=temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m"
        )
        raw = _http_get_json(wx_url)
        cur = raw.get("current") or {}
        self._cache_set(key, cur)
        return {"source": "live", "location": label, "current": cur}

    def news_digest(self, user_id: str, query: Optional[str] = None, max_items: int = 6) -> Dict[str, Any]:
        profile = self.get_or_create_profile(user_id)
        country = (profile.get("country") or "FR").upper()
        lang = (profile.get("language") or "fr").lower()
        key = f"news_{country}_{lang}_{query or 'top'}"
        cached = self._cache_get(key)
        if cached is not None:
            return {"source": "cache", "items": cached}

        if query:
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(query)}&hl={lang}-{country}&gl={country}&ceid={country}:{lang}"
        else:
            url = f"https://news.google.com/rss?hl={lang}-{country}&gl={country}&ceid={country}:{lang}"

        xml_text = _http_get_text(url)
        root = ET.fromstring(xml_text)
        seen = set()
        items: List[Dict[str, str]] = []
        for item in root.findall("./channel/item"):
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            pub_date = (item.findtext("pubDate") or "").strip()
            if not title or title in seen:
                continue
            seen.add(title)
            items.append({"title": title, "published": pub_date, "url": link})
            if len(items) >= max_items:
                break
        self._cache_set(key, items)
        return {"source": "live", "country": country, "items": items}

    def rotate_audit_if_needed(self, audit_path: Path, max_lines: int = 500) -> Optional[str]:
        if not audit_path.exists():
            return None
        lines = audit_path.read_text(encoding="utf-8", errors="replace").splitlines()
        if len(lines) <= max_lines:
            return None
        archive_dir = audit_path.parent / "archives"
        archive_dir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        archive_file = archive_dir / f"audit_{stamp}.jsonl"
        archive_file.write_text("\n".join(lines[:-100]) + "\n", encoding="utf-8")
        audit_path.write_text("\n".join(lines[-100:]) + "\n", encoding="utf-8")
        return str(archive_file)