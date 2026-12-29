from __future__ import annotations
import json
from typing import Any, Callable, Dict, List, Optional
from apa_core import config as cfg
from apa_core.tools.fs_ops import FS_DISPATCH, FS_TOOLS
try:
    from apa_core.tools.custom_registry import META_TOOLS, META_DISPATCH, RUNTIME_CUSTOM_TOOLS, RUNTIME_CUSTOM_DISPATCH, reload_custom_tools
except Exception:
    META_TOOLS, META_DISPATCH, RUNTIME_CUSTOM_TOOLS, RUNTIME_CUSTOM_DISPATCH = [], {}, [], {}
    def reload_custom_tools(): return {'loaded': [], 'errors': [], 'count': 0}

try:
    from apa_core.tools.v45 import V45_DISPATCH, V45_TOOLS
except Exception:
    V45_DISPATCH, V45_TOOLS = {}, []

try:
    from apa_core.tools.v46_bridge import V46_DISPATCH, V46_TOOLS
except Exception:
    V46_DISPATCH, V46_TOOLS = {}, []

def _runtime_capabilities(_: Dict[str, Any]) -> str:
    return json.dumps({
        "version": cfg.VERSION,
        "model": cfg.MODEL,
        "safe_mode": cfg.CURRENT_SAFE_MODE,
        "tools": sorted(TOOL_NAMES),
    }, ensure_ascii=False)

TOOLS: List[Dict[str, Any]] = [
    {"type": "function", "function": {"name": "runtime_capabilities", "description": "Etat et outils actifs de la V5.", "parameters": {"type": "object", "properties": {}, "required": []}}},
    *V45_TOOLS,
    *FS_TOOLS,
    *V46_TOOLS,
    *META_TOOLS,
    *RUNTIME_CUSTOM_TOOLS,
]
TOOL_NAMES = {t["function"]["name"] for t in TOOLS}

def build_dispatch(guard: Optional[Any] = None) -> Dict[str, Callable[[Dict[str, Any]], str]]:
    d: Dict[str, Callable[[Dict[str, Any]], str]] = {"runtime_capabilities": _runtime_capabilities}
    d.update(V45_DISPATCH)
    reload_custom_tools()
    d.update(FS_DISPATCH)
    d.update(V46_DISPATCH)
    d.update(META_DISPATCH)
    d.update(RUNTIME_CUSTOM_DISPATCH)
    return d

TOOL_DISPATCH = build_dispatch()

def exec_tool(name: str, args: Dict[str, Any], turn_id: int = 1, guard: Optional[Any] = None, dispatch: Optional[Dict[str, Callable[[Dict[str, Any]], str]]] = None) -> str:
    active = dispatch or TOOL_DISPATCH
    fn = active.get(name)
    if fn is None:
        return json.dumps({"error": f"Outil inexistant : {name}"}, ensure_ascii=False)
    try:
        return fn(args if isinstance(args, dict) else {})
    except Exception as exc:
        return json.dumps({"error": f"{name}: {exc}"}, ensure_ascii=False)

# APA_PC_CHECK_RUNTIMES_V1
try:
    import json as _json
    from apa_core.runtime_check import pc_check_runtimes as _pc_check_runtimes
    _RT_SCHEMA = {
        "type": "function",
        "function": {
            "name": "pc_check_runtimes",
            "description": "Verifie les runtimes OS installes (node, npm, rustc, cargo, go, dotnet, java, winget, git, python) via shutil.which.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    }
    _tl = globals().get("TOOLS")
    if isinstance(_tl, tuple):
        _tl = list(_tl)
        globals()["TOOLS"] = _tl
    if isinstance(_tl, list) and not any((t.get("function") or {}).get("name") == "pc_check_runtimes" for t in _tl):
        _tl.append(_RT_SCHEMA)

    _tn = globals().get("TOOL_NAMES")
    if isinstance(_tn, set):
        _tn.add("pc_check_runtimes")
    elif isinstance(_tn, tuple):
        globals()["TOOL_NAMES"] = set(_tn) | {"pc_check_runtimes"}
    elif isinstance(_tn, list) and "pc_check_runtimes" not in _tn:
        _tn.append("pc_check_runtimes")

    _td = globals().get("TOOL_DISPATCH")
    if isinstance(_td, dict):
        _td.setdefault("pc_check_runtimes", lambda _args=None: _json.dumps(_pc_check_runtimes(), ensure_ascii=False))

    _orig_build_dispatch = globals().get("build_dispatch")
    if callable(_orig_build_dispatch):
        def build_dispatch(*a, **kw):
            d = _orig_build_dispatch(*a, **kw)
            if isinstance(d, dict):
                d.setdefault("pc_check_runtimes", lambda _args=None: _json.dumps(_pc_check_runtimes(), ensure_ascii=False))
            return d
except Exception as _rt_err:
    print("[APA_PC_CHECK_RUNTIMES_V1] err:", _rt_err)
