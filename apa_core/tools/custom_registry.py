from __future__ import annotations
import gzip, importlib, json, py_compile, shutil, sys, tarfile, zipfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from apa_core import config as cfg
from apa_core.tools.fs_ops import _audit, _backup_file, _confirm, _is_blocked, _resolve_any

TOOLS_DIR = cfg.BASE_DIR / "apa_core" / "tools"
SCRIPTS_DIR = cfg.BASE_DIR / "scripts"
PROTECTED_NAMES = {"__init__.py", "config.py", "fs_ops.py", "train_ops.py", "v45.py", "custom_registry.py"}
MULTI_LANG_EXTS = {
    ".py", ".ps1", ".psm1", ".sh", ".bash", ".zsh", ".bat", ".cmd",
    ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".html", ".css",
    ".json", ".jsonl", ".yaml", ".yml", ".toml", ".ini", ".cfg",
    ".sql", ".lua", ".go", ".rs", ".rb", ".php", ".c", ".h", ".cpp", ".hpp", ".md", ".txt",
}

RUNTIME_CUSTOM_TOOLS: List[Dict[str, Any]] = []
RUNTIME_CUSTOM_DISPATCH: Dict[str, Callable[[Dict[str, Any]], str]] = {}

def _target_path(raw_path: str, kind: str = "python") -> Optional[Path]:
    s = str(raw_path or "").strip().strip('"').strip("'")
    if not s:
        return None
    p = Path(s)
    if not p.is_absolute():
        if kind == "python" and not s.startswith("apa_core"):
            name = s if s.endswith(".py") else f"{s}.py"
            if not name.startswith("custom_"):
                name = f"custom_{name}"
            p = TOOLS_DIR / name
        elif kind != "python" and not s.startswith("scripts"):
            p = SCRIPTS_DIR / s
        else:
            p = cfg.BASE_DIR / p
    return p.resolve()

def _compile_if_python(p: Path) -> Optional[str]:
    if p.suffix.lower() != ".py":
        return None
    try:
        py_compile.compile(str(p), doraise=True)
        return None
    except py_compile.PyCompileError as exc:
        return str(exc)

def reload_custom_tools() -> Dict[str, Any]:
    RUNTIME_CUSTOM_TOOLS.clear()
    RUNTIME_CUSTOM_DISPATCH.clear()
    loaded: List[str] = []
    errors: List[Dict[str, str]] = []
    if not TOOLS_DIR.exists():
        return {"loaded": loaded, "errors": errors}
    for p in sorted(TOOLS_DIR.glob("custom_*.py")):
        mod_name = f"apa_core.tools.{p.stem}"
        try:
            if mod_name in sys.modules:
                mod = importlib.reload(sys.modules[mod_name])
            else:
                mod = importlib.import_module(mod_name)
            tools = getattr(mod, "TOOLS", None) or getattr(mod, "CUSTOM_TOOLS", None) or []
            dispatch = getattr(mod, "DISPATCH", None) or getattr(mod, "CUSTOM_DISPATCH", None) or {}
            if isinstance(tools, list):
                RUNTIME_CUSTOM_TOOLS.extend(tools)
            if isinstance(dispatch, dict):
                for k, v in dispatch.items():
                    if callable(v):
                        RUNTIME_CUSTOM_DISPATCH[str(k)] = v
            loaded.append(p.name)
        except Exception as exc:
            errors.append({"file": p.name, "error": str(exc)})
    return {"loaded": loaded, "errors": errors, "count": len(RUNTIME_CUSTOM_DISPATCH)}

def _tool_list(args: Dict[str, Any]) -> str:
    root = _resolve_any(args.get("dir", "")) if args.get("dir") else cfg.BASE_DIR
    if not root or not root.exists() or _is_blocked(root):
        return json.dumps({"status": "error_or_blocked"}, ensure_ascii=False)
    include_preview = bool(args.get("preview", False))
    items: List[Dict[str, Any]] = []
    search_roots = [root] if root != cfg.BASE_DIR else [TOOLS_DIR, SCRIPTS_DIR]
    for sr in search_roots:
        if not sr.exists():
            continue
        for p in sorted(sr.rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts:
                continue
            ext = p.suffix.lower()
            if ext not in MULTI_LANG_EXTS and not p.name.startswith("custom_"):
                continue
            entry: Dict[str, Any] = {
                "path": str(p),
                "ext": ext or "(none)",
                "size": p.stat().st_size,
                "is_custom_py": p.parent == TOOLS_DIR and p.name.startswith("custom_"),
            }
            if include_preview:
                try:
                    entry["preview"] = p.read_text(encoding="utf-8", errors="replace")[:300]
                except OSError:
                    entry["preview"] = ""
            items.append(entry)
    return json.dumps({
        "status": "ok",
        "count": len(items),
        "loaded_custom": sorted(RUNTIME_CUSTOM_DISPATCH.keys()),
        "items": items[:200],
    }, ensure_ascii=False)

def _tool_create(args: Dict[str, Any]) -> str:
    kind = str(args.get("kind", "python")).lower()
    content = str(args.get("content", ""))
    p = _target_path(args.get("path", ""), kind=kind)
    if not p or _is_blocked(p):
        return json.dumps({"status": "blocked_or_invalid"}, ensure_ascii=False)
    if not _confirm(f"Creer outil/script ({kind}) '{p}' ?"):
        return json.dumps({"status": "cancelled"}, ensure_ascii=False)
    bak = _backup_file(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content.replace("\r\n", "\n"), encoding="utf-8", newline="\n")
    err = _compile_if_python(p)
    if err:
        if bak and Path(bak).exists():
            shutil.copy2(bak, p)
        return json.dumps({"status": "syntax_error", "error": err, "restored_backup": bak}, ensure_ascii=False)
    _audit("tool_create", {"path": str(p), "kind": kind, "backup": bak})
    rel = reload_custom_tools() if p.parent == TOOLS_DIR and p.name.startswith("custom_") else {"skipped": True}
    return json.dumps({"status": "ok", "path": str(p), "backup": bak, "reload": rel}, ensure_ascii=False)

def _tool_edit(args: Dict[str, Any]) -> str:
    p = _resolve_any(args.get("path", ""))
    if not p or not p.exists() or not p.is_file() or _is_blocked(p):
        return json.dumps({"status": "error_or_blocked"}, ensure_ascii=False)
    mode = str(args.get("mode", "overwrite")).lower()
    content = str(args.get("content", ""))
    if not _confirm(f"Modifier outil/script '{p}' (mode={mode}) ?"):
        return json.dumps({"status": "cancelled"}, ensure_ascii=False)
    bak = _backup_file(p)
    if mode == "append":
        with p.open("a", encoding="utf-8", newline="\n") as f:
            f.write(content.replace("\r\n", "\n"))
    else:
        p.write_text(content.replace("\r\n", "\n"), encoding="utf-8", newline="\n")
    err = _compile_if_python(p)
    if err:
        if bak and Path(bak).exists():
            shutil.copy2(bak, p)
        return json.dumps({"status": "syntax_error", "error": err, "restored_backup": bak}, ensure_ascii=False)
    _audit("tool_edit", {"path": str(p), "mode": mode, "backup": bak})
    rel = reload_custom_tools() if p.parent == TOOLS_DIR and p.name.startswith("custom_") else {"skipped": True}
    return json.dumps({"status": "ok", "path": str(p), "backup": bak, "reload": rel}, ensure_ascii=False)

def _tool_delete(args: Dict[str, Any]) -> str:
    p = _resolve_any(args.get("path", ""))
    if not p or not p.exists() or _is_blocked(p):
        return json.dumps({"status": "error_or_blocked"}, ensure_ascii=False)
    if p.name in PROTECTED_NAMES and not bool(args.get("force_core", False)):
        return json.dumps({"status": "protected", "reason": "fichier coeur protege (force_core=true requis)"}, ensure_ascii=False)
    if not _confirm(f"SUPPRIMER outil/script '{p}' ?"):
        return json.dumps({"status": "cancelled"}, ensure_ascii=False)
    bak = _backup_file(p) if p.is_file() else None
    if p.is_dir():
        shutil.rmtree(p)
    else:
        p.unlink()
    _audit("tool_delete", {"path": str(p), "backup": bak})
    rel = reload_custom_tools() if p.parent == TOOLS_DIR else {"skipped": True}
    return json.dumps({"status": "ok", "deleted": str(p), "backup": bak, "reload": rel}, ensure_ascii=False)

def _tool_convert(args: Dict[str, Any]) -> str:
    src = _resolve_any(args.get("src", ""))
    dst = _resolve_any(args.get("dst", ""))
    if not src or not dst or not src.exists() or not src.is_file() or _is_blocked(src) or _is_blocked(dst):
        return json.dumps({"status": "error_or_blocked"}, ensure_ascii=False)
    encoding = str(args.get("encoding", "utf-8"))
    eol = str(args.get("eol", "lf")).lower()
    if not _confirm(f"Convertir '{src}' -> '{dst}' (encoding={encoding}, eol={eol}) ?"):
        return json.dumps({"status": "cancelled"}, ensure_ascii=False)
    bak = _backup_file(dst) if dst.exists() else None
    raw = src.read_text(encoding="utf-8", errors="replace")
    src_ext, dst_ext = src.suffix.lower(), dst.suffix.lower()
    if src_ext == ".json" and dst_ext in (".yaml", ".yml"):
        try:
            import yaml
            data = json.loads(raw)
            out_txt = yaml.safe_dump(data, allow_unicode=True, sort_keys=False)
        except Exception as exc:
            return json.dumps({"status": "error", "reason": f"conversion json->yaml impossible: {exc}"}, ensure_ascii=False)
    elif src_ext in (".yaml", ".yml") and dst_ext == ".json":
        try:
            import yaml
            data = yaml.safe_load(raw)
            out_txt = json.dumps(data, ensure_ascii=False, indent=2)
        except Exception as exc:
            return json.dumps({"status": "error", "reason": f"conversion yaml->json impossible: {exc}"}, ensure_ascii=False)
    else:
        out_txt = raw
    norm = out_txt.replace("\r\n", "\n").replace("\r", "\n")
    if eol == "crlf":
        norm = norm.replace("\n", "\r\n")
    dst.parent.mkdir(parents=True, exist_ok=True)
    with dst.open("w", encoding=encoding, errors="replace", newline="") as f:
        f.write(norm)
    err = _compile_if_python(dst)
    if err:
        return json.dumps({"status": "syntax_warning", "dst": str(dst), "error": err}, ensure_ascii=False)
    _audit("tool_convert", {"src": str(src), "dst": str(dst), "encoding": encoding, "eol": eol, "backup": bak})
    return json.dumps({"status": "ok", "src": str(src), "dst": str(dst), "backup": bak}, ensure_ascii=False)

def _tool_compress(args: Dict[str, Any]) -> str:
    src = _resolve_any(args.get("src", ""))
    dst = _resolve_any(args.get("dst", ""))
    if not src or not dst or not src.exists() or _is_blocked(src) or _is_blocked(dst):
        return json.dumps({"status": "error_or_blocked"}, ensure_ascii=False)
    fmt = str(args.get("format", "")).lower()
    if not fmt:
        name_l = dst.name.lower()
        if name_l.endswith(".tar.gz") or name_l.endswith(".tgz"):
            fmt = "tar.gz"
        elif name_l.endswith(".gz"):
            fmt = "gz"
        else:
            fmt = "zip"
    if not _confirm(f"Compresser '{src}' -> '{dst}' ({fmt}) ?"):
        return json.dumps({"status": "cancelled"}, ensure_ascii=False)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "zip":
        with zipfile.ZipFile(dst, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            if src.is_dir():
                for p in src.rglob("*"):
                    if p.is_file() and "__pycache__" not in p.parts:
                        zf.write(p, arcname=str(p.relative_to(src.parent)))
            else:
                zf.write(src, arcname=src.name)
    elif fmt in ("tar.gz", "tgz"):
        with tarfile.open(dst, "w:gz") as tf:
            tf.add(str(src), arcname=src.name)
    elif fmt == "gz" and src.is_file():
        with src.open("rb") as f_in, gzip.open(dst, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
    else:
        return json.dumps({"status": "error", "reason": "format non supporte pour cible"}, ensure_ascii=False)
    _audit("tool_compress", {"src": str(src), "dst": str(dst), "format": fmt})
    return json.dumps({"status": "ok", "src": str(src), "dst": str(dst), "format": fmt, "size": dst.stat().st_size}, ensure_ascii=False)

def _tool_decompress(args: Dict[str, Any]) -> str:
    src = _resolve_any(args.get("src", ""))
    dst = _resolve_any(args.get("dst", "") or str(cfg.BASE_DIR / "extracted"))
    if not src or not dst or not src.exists() or not src.is_file() or _is_blocked(src) or _is_blocked(dst):
        return json.dumps({"status": "error_or_blocked"}, ensure_ascii=False)
    if not _confirm(f"Decompresser '{src}' -> '{dst}' ?"):
        return json.dumps({"status": "cancelled"}, ensure_ascii=False)
    dst.mkdir(parents=True, exist_ok=True)
    name_l = src.name.lower()
    if zipfile.is_zipfile(src):
        with zipfile.ZipFile(src, "r") as zf:
            for member in zf.infolist():
                target = (dst / member.filename).resolve()
                if target != dst and dst not in target.parents:
                    return json.dumps({"status": "blocked", "reason": "zip-slip detecte"}, ensure_ascii=False)
            zf.extractall(dst)
    elif name_l.endswith((".tar.gz", ".tgz", ".tar")):
        with tarfile.open(src, "r:*") as tf:
            for member in tf.getmembers():
                target = (dst / member.name).resolve()
                if target != dst and dst not in target.parents:
                    return json.dumps({"status": "blocked", "reason": "tar-slip detecte"}, ensure_ascii=False)
            tf.extractall(dst)
    elif name_l.endswith(".gz"):
        out_file = dst / src.stem
        with gzip.open(src, "rb") as f_in, out_file.open("wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
    else:
        return json.dumps({"status": "error", "reason": "archive non supportee"}, ensure_ascii=False)
    _audit("tool_decompress", {"src": str(src), "dst": str(dst)})
    return json.dumps({"status": "ok", "src": str(src), "dst": str(dst)}, ensure_ascii=False)

def _tool_reload(args: Dict[str, Any]) -> str:
    return json.dumps({"status": "ok", "reload": reload_custom_tools()}, ensure_ascii=False)

META_TOOLS: List[Dict[str, Any]] = [
    {"type": "function", "function": {"name": "tool_list", "description": "Liste les outils Python custom_*.py et scripts multi-langages (ps1, sh, js, ts, sql, yaml, etc.) avec apercu optionnel.", "parameters": {"type": "object", "properties": {"dir": {"type": "string"}, "preview": {"type": "boolean"}}}}},
    {"type": "function", "function": {"name": "tool_create", "description": "Cree un outil Python (custom_*.py) ou script multi-langage avec verif syntaxe et backup (o/N).", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "kind": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}}},
    {"type": "function", "function": {"name": "tool_edit", "description": "Modifie un outil/script existant avec verif syntaxe et rollback auto sur erreur (o/N).", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}, "mode": {"type": "string", "enum": ["overwrite", "append"]}}, "required": ["path", "content"]}}},
    {"type": "function", "function": {"name": "tool_delete", "description": "Supprime un outil/script avec backup et audit (o/N).", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "force_core": {"type": "boolean"}}, "required": ["path"]}}},
    {"type": "function", "function": {"name": "tool_convert", "description": "Convertit un fichier/script (encodage, LF/CRLF, json<->yaml) avec backup (o/N).", "parameters": {"type": "object", "properties": {"src": {"type": "string"}, "dst": {"type": "string"}, "encoding": {"type": "string"}, "eol": {"type": "string", "enum": ["lf", "crlf"]}}, "required": ["src", "dst"]}}},
    {"type": "function", "function": {"name": "tool_compress", "description": "Compresse un fichier ou dossier en zip, tar.gz ou gz (o/N).", "parameters": {"type": "object", "properties": {"src": {"type": "string"}, "dst": {"type": "string"}, "format": {"type": "string", "enum": ["zip", "tar.gz", "gz"]}}, "required": ["src", "dst"]}}},
    {"type": "function", "function": {"name": "tool_decompress", "description": "Decompresse une archive zip, tar.gz, tar ou gz avec protection path traversal (o/N).", "parameters": {"type": "object", "properties": {"src": {"type": "string"}, "dst": {"type": "string"}}, "required": ["src"]}}},
    {"type": "function", "function": {"name": "tool_reload", "description": "Recharge dynamiquement les outils custom_*.py dans apa_core/tools.", "parameters": {"type": "object", "properties": {}}}},
]

META_DISPATCH: Dict[str, Callable[[Dict[str, Any]], str]] = {
    "tool_list": _tool_list,
    "tool_create": _tool_create,
    "tool_edit": _tool_edit,
    "tool_delete": _tool_delete,
    "tool_convert": _tool_convert,
    "tool_compress": _tool_compress,
    "tool_decompress": _tool_decompress,
    "tool_reload": _tool_reload,
}
