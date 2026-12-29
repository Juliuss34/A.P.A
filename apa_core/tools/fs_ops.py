from __future__ import annotations
import json, os, shutil, subprocess, sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from apa_core import config as cfg
try:
    from apa_core.tools.patch_guard import apply_guarded_patch as _apply_guarded_patch
except Exception:
    _apply_guarded_patch = None

BLOCKED_PREFIXES = [
    Path(r"C:\Windows").resolve(),
    Path(r"C:\Program Files").resolve(),
    Path(r"C:\Program Files (x86)").resolve(),
    Path(r"C:\ProgramData").resolve(),
    Path(r"C:\$RECYCLE.BIN").resolve(),
    Path(r"C:\System Volume Information").resolve(),
]

def _resolve_any(raw: str) -> Optional[Path]:
    s = str(raw or "").strip().strip('"').strip("'")
    if not s:
        return None
    p = Path(os.path.expandvars(os.path.expanduser(s)))
    if not p.is_absolute():
        p = cfg.BASE_DIR / p
    resolved = p.resolve()
    if resolved.exists():
        return resolved
    for cand in (cfg.BASE_DIR / "apa_core" / s, cfg.BASE_DIR / "apa_ui" / s, cfg.BASE_DIR / "apa_core" / "tools" / s):
        rc = cand.resolve()
        if rc.exists():
            return rc
    if len(p.parts) >= 2:
        for sub in ("apa_core", "apa_ui", "apa_core/tools"):
            hit = (cfg.BASE_DIR / sub / p.name).resolve()
            if hit.exists():
                return hit
    return resolved

def _is_blocked(p: Path) -> bool:
    for root in BLOCKED_PREFIXES:
        try:
            if p == root or root in p.parents:
                return True
        except Exception:
            continue
    return False

def _confirm(msg: str) -> bool:
    if cfg.CURRENT_SAFE_MODE:
        return False
    try:
        if os.environ.get("APA_HUD_APPROVED") == "1":
            ans = "o"
        else:
            ans = "o" if os.environ.get("APA_HUD_APPROVED") == "1" else input(f"\n[PERMISSION o/N] {msg} : ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return False
    return ans in ("o", "oui", "y", "yes")

def _audit(action: str, detail: Dict[str, Any]) -> None:
    try:
        cfg.NOTES_DIR.mkdir(parents=True, exist_ok=True)
        with cfg.AUDIT_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": cfg.now_iso(), "action": action, "detail": detail}, ensure_ascii=False) + "\n")
    except OSError:
        pass

def _backup_file(p: Path) -> Optional[str]:
    if not p.exists() or not p.is_file():
        return None
    cfg.CODE_BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    dst = cfg.CODE_BACKUP_DIR / f"{p.name}.{cfg.now_stamp()}.bak"
    shutil.copy2(p, dst)
    return str(dst)

def _pc_read_file(args: Dict[str, Any]) -> str:
    p = _resolve_any(args.get("path", ""))
    if not p:
        return json.dumps({"status": "error", "reason": "chemin invalide"}, ensure_ascii=False)
    if _is_blocked(p):
        return json.dumps({"status": "blocked", "reason": "dossier systeme protege"}, ensure_ascii=False)
    if p.is_dir():
        entries = sorted(x.name + ("/" if x.is_dir() else "") for x in p.iterdir())[:200]
        return json.dumps({"status": "ok", "path": str(p), "type": "dir", "entries": entries}, ensure_ascii=False)
    if not p.exists() or not p.is_file():
        return json.dumps({"status": "error", "reason": "fichier introuvable"}, ensure_ascii=False)
    max_chars = max(200, min(int(args.get("max_chars", cfg.MAX_TOOL_OUTPUT_CHARS)), 20000))
    content = p.read_text(encoding="utf-8", errors="replace")
    return json.dumps({"status": "ok", "path": str(p), "truncated": len(content) > max_chars, "content": content[:max_chars]}, ensure_ascii=False)

def _pc_mkdir(args: Dict[str, Any]) -> str:
    p = _resolve_any(args.get("path", ""))
    if not p:
        return json.dumps({"status": "error", "reason": "chemin invalide"}, ensure_ascii=False)
    if _is_blocked(p):
        return json.dumps({"status": "blocked", "reason": "dossier systeme protege"}, ensure_ascii=False)
    if p.exists() and p.is_dir():
        return json.dumps({"status": "ok", "path": str(p), "already_exists": True}, ensure_ascii=False)
    if not _confirm(f"Creer le dossier '{p}' ?"):
        return json.dumps({"status": "cancelled", "reason": "safe_mode_on" if cfg.CURRENT_SAFE_MODE else "user_declined"}, ensure_ascii=False)
    p.mkdir(parents=True, exist_ok=True)
    _audit("pc_mkdir", {"path": str(p)})
    return json.dumps({"status": "ok", "path": str(p)}, ensure_ascii=False)

def _pc_edit_file(args: Dict[str, Any]) -> str:
    p = _resolve_any(args.get("path", ""))
    if not p:
        return json.dumps({"status": "error", "reason": "chemin invalide"}, ensure_ascii=False)
    if _is_blocked(p):
        return json.dumps({"status": "blocked", "reason": "dossier systeme protege"}, ensure_ascii=False)
    mode = str(args.get("mode", "overwrite")).lower()
    content = str(args.get("content", ""))
    if not _confirm(f"Modifier/ecrire '{p}' (mode={mode}) ?"):
        return json.dumps({"status": "cancelled", "reason": "safe_mode_on" if cfg.CURRENT_SAFE_MODE else "user_declined"}, ensure_ascii=False)
    bak = _backup_file(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    if mode == "append" and p.exists():
        with p.open("a", encoding="utf-8") as f:
            f.write(content)
    else:
        if mode == "overwrite" and _apply_guarded_patch is not None and p.suffix.lower() == ".py":
            guard_res = _apply_guarded_patch(str(p), content)
            if not guard_res.get("ok"):
                return json.dumps({"status": "blocked", "reason": guard_res.get("reason", "patch_guard refus")}, ensure_ascii=False)
        else:
            p.write_text(content, encoding="utf-8")
    _audit("pc_edit_file", {"path": str(p), "mode": mode, "backup": bak})
    return json.dumps({"status": "ok", "path": str(p), "backup": bak}, ensure_ascii=False)

def _pc_move_file(args: Dict[str, Any]) -> str:
    src = _resolve_any(args.get("src", ""))
    dst = _resolve_any(args.get("dst", ""))
    if not src or not dst or not src.exists():
        return json.dumps({"status": "error", "reason": "source introuvable"}, ensure_ascii=False)
    if _is_blocked(src) or _is_blocked(dst):
        return json.dumps({"status": "blocked", "reason": "dossier systeme protege"}, ensure_ascii=False)
    if not _confirm(f"Deplacer '{src}' vers '{dst}' ?"):
        return json.dumps({"status": "cancelled", "reason": "safe_mode_on" if cfg.CURRENT_SAFE_MODE else "user_declined"}, ensure_ascii=False)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dst))
    _audit("pc_move_file", {"src": str(src), "dst": str(dst)})
    return json.dumps({"status": "ok", "src": str(src), "dst": str(dst)}, ensure_ascii=False)

def _pc_delete_file(args: Dict[str, Any]) -> str:
    p = _resolve_any(args.get("path", ""))
    if not p or not p.exists():
        return json.dumps({"status": "error", "reason": "cible introuvable"}, ensure_ascii=False)
    if _is_blocked(p):
        return json.dumps({"status": "blocked", "reason": "dossier systeme protege"}, ensure_ascii=False)
    recursive = bool(args.get("recursive", False))
    if not _confirm(f"SUPPRIMER '{p}' (recursive={recursive}) ?"):
        return json.dumps({"status": "cancelled", "reason": "safe_mode_on" if cfg.CURRENT_SAFE_MODE else "user_declined"}, ensure_ascii=False)
    bak = _backup_file(p) if p.is_file() else None
    if p.is_dir():
        shutil.rmtree(p) if recursive else p.rmdir()
    else:
        p.unlink()
    _audit("pc_delete_file", {"path": str(p), "backup": bak})
    return json.dumps({"status": "ok", "deleted": str(p), "backup": bak}, ensure_ascii=False)

def _pc_install_package(args: Dict[str, Any]) -> str:
    pkg = str(args.get("package", "")).strip()
    if not pkg:
        return json.dumps({"status": "error", "reason": "package manquant"}, ensure_ascii=False)
    if not _confirm(f"Installer le paquet Python '{pkg}' via pip ?"):
        return json.dumps({"status": "cancelled", "reason": "safe_mode_on" if cfg.CURRENT_SAFE_MODE else "user_declined"}, ensure_ascii=False)
    proc = subprocess.run([sys.executable, "-m", "pip", "install", pkg], capture_output=True, text=True, timeout=180)
    _audit("pc_install_package", {"package": pkg, "rc": proc.returncode})
    return json.dumps({"status": "ok" if proc.returncode == 0 else "error", "rc": proc.returncode, "output": (proc.stdout + proc.stderr)[-1500:]}, ensure_ascii=False)

FS_TOOLS: List[Dict[str, Any]] = [
    {"type": "function", "function": {"name": "pc_read_file", "description": "Lit un fichier texte ou liste un dossier hors dossiers systeme Windows.", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "max_chars": {"type": "integer"}}, "required": ["path"]}}},
    {"type": "function", "function": {"name": "pc_mkdir", "description": "Cree un dossier (et ses parents) hors dossiers systeme Windows (o/N).", "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}},
    {"type": "function", "function": {"name": "pc_edit_file", "description": "Modifie ou ecrit un fichier hors dossiers systeme Windows (o/N).", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}, "mode": {"type": "string", "enum": ["overwrite", "append"]}}, "required": ["path", "content"]}}},
    {"type": "function", "function": {"name": "pc_move_file", "description": "Deplace un fichier ou dossier hors dossiers systeme Windows (o/N).", "parameters": {"type": "object", "properties": {"src": {"type": "string"}, "dst": {"type": "string"}}, "required": ["src", "dst"]}}},
    {"type": "function", "function": {"name": "pc_delete_file", "description": "Supprime un fichier ou dossier hors dossiers systeme Windows (o/N).", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "recursive": {"type": "boolean"}}, "required": ["path"]}}},
    {"type": "function", "function": {"name": "pc_install_package", "description": "Installe un paquet Python via pip (o/N).", "parameters": {"type": "object", "properties": {"package": {"type": "string"}}, "required": ["package"]}}},
]

FS_DISPATCH: Dict[str, Callable[[Dict[str, Any]], str]] = {
    "pc_read_file": _pc_read_file,
    "pc_mkdir": _pc_mkdir,
    "pc_edit_file": _pc_edit_file,
    "pc_move_file": _pc_move_file,
    "pc_delete_file": _pc_delete_file,
    "pc_install_package": _pc_install_package,
}
