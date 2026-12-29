from __future__ import annotations
import json
from pathlib import Path
from typing import Any, Callable, Dict, List
from apa_core import config as cfg
try:
    from apa_core.tools.v45_extensions import V45Manager  # type: ignore
    V45_MANAGER = V45Manager(Path(cfg.BASE_DIR))
except Exception:
    try:
        from tools.v45_extensions import V45Manager  # type: ignore
        V45_MANAGER = V45Manager(Path(cfg.BASE_DIR))
    except Exception:
        V45_MANAGER = None
def _call_v45(fn_name: str, args: Dict[str, Any]) -> str:
    if V45_MANAGER is None:
        return json.dumps({"error": "V45_MANAGER indisponible"}, ensure_ascii=False)
    uid = str(args.get("user_id") or getattr(cfg, "ACTIVE_USER_ID", "default"))
    if fn_name == "v45_user_profile":
        patch = args.get("patch")
        res = V45_MANAGER.update_profile(uid, patch) if isinstance(patch, dict) and patch else V45_MANAGER.get_or_create_profile(uid)
    elif fn_name == "v45_finance_quote":
        prof = V45_MANAGER.get_or_create_profile(uid)
        syms = args.get("symbols") or prof.get("watchlist") or ["EURUSD=X", "^GSPC"]
        res = V45_MANAGER.finance_quote(list(syms))
    elif fn_name == "v45_weather_forecast":
        res = V45_MANAGER.weather_forecast(uid, city=args.get("city"))
    else:
        res = V45_MANAGER.news_digest(uid, query=args.get("query"), max_items=int(args.get("max_items", 6)))
    return json.dumps(res, ensure_ascii=False)
V45_TOOLS: List[Dict[str, Any]] = [
    {"type": "function", "function": {"name": "v45_user_profile", "description": "Profil V4.5.", "parameters": {"type": "object", "properties": {"user_id": {"type": "string"}, "patch": {"type": "object"}}, "required": []}}},
    {"type": "function", "function": {"name": "v45_finance_quote", "description": "Cotations.", "parameters": {"type": "object", "properties": {"symbols": {"type": "array", "items": {"type": "string"}}, "user_id": {"type": "string"}}, "required": []}}},
    {"type": "function", "function": {"name": "v45_weather_forecast", "description": "Meteo.", "parameters": {"type": "object", "properties": {"city": {"type": "string"}, "user_id": {"type": "string"}}, "required": []}}},
    {"type": "function", "function": {"name": "v45_news_digest", "description": "Actualites.", "parameters": {"type": "object", "properties": {"query": {"type": "string"}, "max_items": {"type": "integer"}, "user_id": {"type": "string"}}, "required": []}}},
]
V45_DISPATCH: Dict[str, Callable[[Dict[str, Any]], str]] = {t["function"]["name"]: (lambda a, _n=t["function"]["name"]: _call_v45(_n, a or {})) for t in V45_TOOLS}
