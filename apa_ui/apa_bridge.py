from __future__ import annotations

import base64, json, os, re, sys, threading, time, urllib.error, urllib.request, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = Path(os.environ.get("APA_BASE_DIR", r"C:\A.P.A"))
UI_DIR = BASE_DIR / "apa_ui"
# --- APA_UPLOAD_GUARD_V1 ---
APA_MAX_IMG_BYTES  = int(os.environ.get("APA_MAX_IMG_BYTES", str(8 * 1024 * 1024)))
APA_MAX_FILE_BYTES = int(os.environ.get("APA_MAX_FILE_BYTES", str(2 * 1024 * 1024)))
APA_MAX_SNIPPET    = int(os.environ.get("APA_MAX_SNIPPET", "2000"))

# === APA_V1_SESSION_UPLOAD_GUARD ===
APA_SESSION_MAX_BYTES = int(os.environ.get("APA_SESSION_MAX_BYTES", str(2 * 1024 * 1024)))
APA_UPLOAD_ALLOWED_EXT = {
    ".txt", ".md", ".log", ".json", ".jsonl", ".csv", ".py", ".ps1", ".yaml", ".yml",
    ".png", ".jpg", ".jpeg", ".webp", ".pdf"
}

def _apa_rotate_if_large(path: Path, max_bytes: int = APA_SESSION_MAX_BYTES) -> None:
    try:
        if path.exists() and path.stat().st_size > max_bytes:
            arch_dir = path.parent / "archive"
            arch_dir.mkdir(parents=True, exist_ok=True)
            stamp = time.strftime("%Y%m%d_%H%M%S")
            shutil.move(str(path), str(arch_dir / f"{path.stem}_{stamp}{path.suffix}"))
            path.write_text("" if path.suffix == ".jsonl" else "[]", encoding="utf-8")
    except Exception:
        pass

def _apa_validate_upload_name(name: str, size_bytes: int) -> tuple[bool, str]:
    clean = Path(name or "").name
    if not clean:
        return False, "Nom de fichier vide"
    ext = Path(clean).suffix.lower()
    if ext and ext not in APA_UPLOAD_ALLOWED_EXT:
        return False, f"Extension non autorisee ({ext})"
    if size_bytes > APA_MAX_FILE_BYTES:
        return False, f"Fichier trop volumineux ({size_bytes} > {APA_MAX_FILE_BYTES} octets)"
    return True, clean

def _decode_text_safe(raw_bytes: bytes) -> tuple[str, str]:
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw_bytes.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace"), "utf-8-replace"
# --- /APA_UPLOAD_GUARD_V1 ---
UPLOAD_DIR = UI_DIR / "uploads"
STATE_DIR = BASE_DIR / ".apa_state"
CONV_FILE = STATE_DIR / "conversation_history.jsonl"
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
MODEL = os.environ.get("APA_MODEL", "apa-ctx:latest")
TIMEOUT_SEC = int(os.environ.get("APA_OLLAMA_TIMEOUT", "300"))
NUM_CTX = int(os.environ.get("APA_NUM_CTX", "16384"))
MAX_TOKENS = int(os.environ.get("APA_MAX_TOKENS", "2048"))
MAX_CHARS = int(os.environ.get("APA_MAX_CHARS", "420"))

SENSITIVE_TOOLS = {
    "pc_install_package",
    "pc_delete_file",
    "tool_delete",
    "pc_move_file",
    "pc_edit_file",
    "tool_create",
    "tool_edit",
}

OS_RUNTIME_HINTS = {
    "javascript": "Node.js / npm (runtime OS, hors pip)",
    "typescript": "Node.js / tsx / tsc (runtime OS, hors pip)",
    "rust": "rustup / cargo (toolchain OS, hors pip)",
    "go": "Go SDK (toolchain OS, hors pip)",
    "c#": ".NET SDK (runtime OS, hors pip)",
    "csharp": ".NET SDK (runtime OS, hors pip)",
    "java": "JDK (runtime OS, hors pip)",
}

_LOCK = threading.Lock()
_EVENTS: List[Dict[str, Any]] = []
_PENDING_PERMS: Dict[str, Dict[str, Any]] = {}

def _log_event(kind: str, detail: str, status: str = "ok") -> None:
    with _LOCK:
        _EVENTS.append({"ts": time.strftime("%H:%M:%S"), "kind": kind, "detail": detail, "status": status})
        if len(_EVENTS) > 120:
            del _EVENTS[:-120]

def _load_core_tools():
    try:
        from apa_core.tools import TOOLS, TOOL_NAMES, build_dispatch, exec_tool
        return TOOLS, list(TOOL_NAMES), build_dispatch, exec_tool
    except Exception:
        return [], [], None, None

def _load_persisted_history(limit: int = 6) -> List[Dict[str, Any]]:
    if not CONV_FILE.exists():
        return []
    out: List[Dict[str, Any]] = []
    try:
        lines = CONV_FILE.read_text(encoding="utf-8", errors="replace").splitlines()[-limit:]
        for ln in lines:
            ln = ln.strip()
            if not ln:
                continue
            item = json.loads(ln)
            if isinstance(item, dict) and item.get("role") in ("user", "assistant", "tool"):
                msg: Dict[str, Any] = {"role": item["role"], "content": str(item.get("content") or "")[:1200]}
                if item.get("role") == "assistant" and isinstance(item.get("tool_calls"), list):
                    msg["tool_calls"] = item["tool_calls"]
                out.append(msg)
    except Exception:
        pass
    return out

def _append_persisted_msg(msg: Dict[str, Any]) -> None:
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), **msg}
        with CONV_FILE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass

from pathlib import Path as _Path
import json as _json, hashlib as _hashlib, subprocess as _subprocess, sys as _sys

import threading as _threading
_PIPER_LOCK = _threading.Lock()
VOICES_DIR = _Path(r"C:\A.P.A\voices")
PROFILES_PATH = VOICES_DIR / "profiles.json"
TMP_AUDIO_DIR = VOICES_DIR / "_tmp"

def _load_voice_profiles():
    if not PROFILES_PATH.exists():
        return [{"id": "browser_default", "label": "Voix navigateur (repli)", "engine": "browser", "lang": "fr-FR", "default": True}]
    data = _json.loads(PROFILES_PATH.read_text(encoding="utf-8-sig"))
    return data if isinstance(data, list) and data else [{"id": "browser_default", "label": "Voix navigateur (repli)", "engine": "browser", "lang": "fr-FR", "default": True}]

def _synth_piper_wav(text: str, profile: dict) -> _Path:
    with _PIPER_LOCK:
        TMP_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        model = profile.get("model", "")
        cfg = profile.get("config", "")
        if not model or not _Path(model).exists():
            raise FileNotFoundError(f"Modele Piper introuvable: {model}")
        if cfg and not _Path(cfg).exists():
            raise FileNotFoundError(f"Config Piper introuvable: {cfg}")
        clean = " ".join((text or "").split()).strip()[:1400]
        if not clean:
            raise ValueError("Texte TTS vide")
        digest = _hashlib.sha256(f"{profile.get('id')}|{clean}".encode("utf-8")).hexdigest()[:16]
        out_wav = TMP_AUDIO_DIR / f"tts_{digest}.wav"
        if out_wav.exists() and out_wav.stat().st_size > 44:
            return out_wav
        proc = _subprocess.run(
            [_sys.executable, "-m", "piper", "--model", model, "--output_file", str(out_wav)],
            input=clean + "\n",
            text=True,
            encoding="utf-8",
            capture_output=True,
            timeout=90,
        )
        if proc.returncode != 0 or not out_wav.exists() or out_wav.stat().st_size <= 44:
            raise RuntimeError((proc.stderr or proc.stdout or "Echec generation Piper").strip())
        return out_wav


def _shorten_for_voice(text: str, max_len: int = 1400) -> str:
    cleaned = " ".join((text or "").split()).strip()
    if len(cleaned) <= max_len:
        return cleaned
    cut = cleaned[:max_len]
    for sep in (". ", "! ", "? ", "; ", ": ", " - "):
        pos = cut.rfind(sep)
        if pos >= int(max_len * 0.6):
            return cut[:pos + 1].strip() + " [suite dispo]"
    return cut.rstrip() + "... [suite dispo]"
def _separate_attachments(images: List[Dict[str, Any]], files: List[Dict[str, Any]]) -> tuple[List[str], List[str], List[str]]:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    b64_images: List[str] = []
    img_names: List[str] = []
    file_notes: List[str] = []
    stamp = time.strftime("%Y%m%d_%H%M%S")
    for idx, img in enumerate(images[:4]):
        data_url = str(img.get("dataUrl") or "")
        raw_b64 = data_url.split(",", 1)[1] if "," in data_url else str(img.get("base64") or "")
        if not raw_b64:
            continue
        try:
            raw_bytes = base64.b64decode(raw_b64, validate=False)
            fname = re.sub(r"[^A-Za-z0-9._-]", "_", str(img.get("name") or f"paste_{stamp}_{idx}.png"))
            ok_up, clean_up = _apa_validate_upload_name(fname, len(raw_bytes))
            if not ok_up:
                _log_event("upload", f"Image refusee ({fname}): {clean_up}", "warn")
                continue
            out_path = UPLOAD_DIR / f"{stamp}_{idx}_{clean_up}"
            out_path.write_bytes(raw_bytes)
            b64_images.append(base64.b64encode(raw_bytes).decode("ascii"))
            img_names.append(out_path.name)
        except Exception as exc:
            file_notes.append(f"[Erreur image: {exc}]")
    text_exts = {".txt", ".md", ".py", ".js", ".ts", ".json", ".csv", ".log", ".html", ".css", ".ps1", ".yaml", ".yml", ".ini", ".toml"}
    for idx, fobj in enumerate(files[:6]):
        name = re.sub(r"[^A-Za-z0-9._-]", "_", str(fobj.get("name") or f"file_{idx}.bin"))
        data_url = str(fobj.get("dataUrl") or "")
        raw_b64 = data_url.split(",", 1)[1] if "," in data_url else str(fobj.get("base64") or "")
        if not raw_b64:
            continue
        try:
            raw_bytes = base64.b64decode(raw_b64, validate=False)
            ok_up, clean_up = _apa_validate_upload_name(name, len(raw_bytes))
            if not ok_up:
                _log_event("upload", f"Fichier refusee ({name}): {clean_up}", "warn")
                continue
            out_path = UPLOAD_DIR / f"{stamp}_{idx}_{clean_up}"
            out_path.write_bytes(raw_bytes)
            if out_path.suffix.lower() in text_exts or len(raw_bytes) <= 20000:
                snippet = raw_bytes.decode("utf-8", errors="replace")[:4000]
                file_notes.append(f"Fichier {out_path.name}: {snippet}")
            else:
                file_notes.append(f"Fichier {out_path.name} enregistre dans {out_path}")
        except Exception as exc:
            file_notes.append(f"[Erreur fichier {name}: {exc}]")
    return b64_images, img_names, file_notes


# APA_LOOP_A2_GUARD_V1
APA_MAX_CHAT_TIMEOUT = float(os.environ.get("APA_MAX_CHAT_TIMEOUT", "600"))
def _ollama_post_chat(messages, tools=None, num_predict=None, timeout=300):
    url = f"{OLLAMA_URL.rstrip('/')}/api/chat"
    use_stream = not bool(tools)
    payload = {
        "model": MODEL,
        "messages": messages,
        "stream": use_stream,
    }
    if use_stream:
        payload["think"] = False
    if tools:
        payload["tools"] = tools
    options = {}
    if "NUM_CTX" in globals() and NUM_CTX:
        options["num_ctx"] = NUM_CTX
    if num_predict:
        options["num_predict"] = num_predict
    if options:
        payload["options"] = options

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if not use_stream:
                raw = resp.read().decode("utf-8", errors="replace")
                return json.loads(raw)
            chunks = []
            last_obj = {}
            for line in resp:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line.decode("utf-8", errors="replace"))
                last_obj = obj
                msg = obj.get("message") or {}
                if msg.get("content"):
                    chunks.append(msg["content"])
                if obj.get("done"):
                    break
            if chunks or last_obj:
                merged = dict(last_obj)
                merged["message"] = {
                    "role": (last_obj.get("message") or {}).get("role", "assistant"),
                    "content": "".join(chunks),
                }
                return merged
            return {}
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Ollama /api/chat inaccessible ({url}) : {exc}") from exc

def _vision_pass(b64_images: List[str], img_names: List[str], user_text: str) -> str:
    if not b64_images:
        return ""
    _log_event("pipeline", f"Passe 1/2 Vision prioritaire ({len(b64_images)} img)", "running")
    msgs = [
        {
            "role": "system",
            "content": (
                "Priorite absolue: extrais d'abord les langages, outils, commandes ou erreurs visibles dans la capture, "
                "puis resume le reste en 2 phrases courtes."
            ),
        },
        {
            "role": "user",
            "content": f"Demande: {user_text or 'analyse'}. Images: {', '.join(img_names)}.",
            "images": b64_images,
        },
    ]
    data = _ollama_post_chat(msgs, tools=None, num_predict=150)
    note = ((data.get("message") or {}).get("content") or "").strip()
    _log_event("pipeline", f"Vision OK ({len(note)} car.)", "ok")
    return note[:1000]

def _detect_os_runtimes(text: str) -> List[str]:
    low = (text or "").lower()
    found: List[str] = []
    for key, desc in OS_RUNTIME_HINTS.items():
        if re.search(rf"(?<![a-z0-9]){re.escape(key)}(?![a-z0-9])", low):
            found.append(desc)
    return found

def _exec_core_tool(name: str, args: Dict[str, Any], build_dispatch: Any, exec_tool: Any) -> str:
    dispatch = build_dispatch() if callable(build_dispatch) else None
    py_target = None
    py_bak = None
    if name == "pc_edit_file" and isinstance(args, dict):
        cand = args.get("path") or args.get("file_path") or args.get("filepath")
        if isinstance(cand, str) and cand.lower().endswith(".py") and os.path.isfile(cand):
            py_target = cand
            py_bak = cand + ".bak_pycheck"
            try:
                shutil.copy2(cand, py_bak)
            except Exception:
                py_bak = None
    try:
        res = exec_tool(name, args, dispatch) if dispatch is not None else exec_tool(name, args)
    except Exception as exc:
        res = f"Erreur {name}: {exc}"
    out = json.dumps(res, ensure_ascii=False) if not isinstance(res, str) else res
    if py_target and os.path.isfile(py_target):
        import py_compile
        try:
            py_compile.compile(py_target, doraise=True)
        except Exception as exc:
            reverted = False
            if py_bak and os.path.isfile(py_bak):
                try:
                    shutil.copy2(py_bak, py_target)
                    reverted = True
                except Exception:
                    reverted = False
            tag = "AUTO_REVERT_SYNTAX_ERROR" if reverted else "SYNTAX_ERROR"
            out = f"[{tag}] {py_target} -> {exc} | {out[:900]}"
    return out

def _is_voice_or_simple(message: str, has_media: bool) -> bool:
    if has_media:
        return False
    low = (message or "").strip().lower()
    if re.search(r"\b(install|outil|tool|scan|audit|fichier|dossier|read|edit|delete|search|web|meteo|bourse|rapport|verif|v[eé]rif|pr[eé]sent|capacit|inventaire|runtime|node|rustc|cargo|dotnet|java|winget|jour|appelle|appel|execute|ex[eé]cute|runtime_capabilities|tool_)\b", low) or low.startswith("/"):
        return False
    return len(low) <= 140


# APA_MEMORY_A3_V1
def _load_workspace_profile_hint() -> str:
    prof = Path(r"C:\A.P.A\workspace\contexte\profil.md")
    if not prof.exists():
        return ""
    try:
        txt = prof.read_text(encoding="utf-8", errors="replace").strip()
        return txt[:400]
    except Exception:
        return ""

def _compute_tour_budget(message: str, has_media: bool, use_tools: bool) -> int:
    # APA_OPTI_BUDGET_V2
    if not use_tools:
        return 1
    low = (message or "").lower()
    cap = 10
    budget = 5 if re.search(r"\b(selfscan|scan|audit|rapport|rapports|etat|hud)\b", (message or "").lower()) else (3 if has_media else 2)
    hits = len(re.findall(r"\b(runtime_capabilities|pc_check_runtimes|list_reports|read_report|rag_search|tool_|pc_|scan|audit|selfscan|verifier|verif|installer|install)\b", low))
    if hits >= 2:
        budget = 4
    if hits >= 3 or "et " in low or "puis " in low:
        budget = max(budget, 4)
    if has_media and hits >= 2:
        budget = 5
    return max(1, min(cap, budget))

def _agent_turn(message: str, images: List[Dict[str, Any]], files: List[Dict[str, Any]]) -> Dict[str, Any]:
    tools, _, build_dispatch, exec_tool = _load_core_tools()
    persisted = _load_persisted_history(limit=6)
    b64_images, img_names, file_notes = _separate_attachments(images, files)
    has_media = bool(b64_images or file_notes)
    if has_media:
        _log_event("upload", f"{len(b64_images)} img · {len(file_notes)} fichier(s)", "ok")

    vision_note = _vision_pass(b64_images, img_names, message) if b64_images else ""
    os_runtimes = _detect_os_runtimes(f"{message}\n{vision_note}")

    parts: List[str] = []
    if message:
        parts.append(message)
    if vision_note:
        parts.append(f"[Screen prioritaire]\n{vision_note}")
    if file_notes:
        parts.append("[Fichiers]\n" + "\n".join(file_notes))
    if os_runtimes and re.search(r"\b(install|installer|setup|config)\b", (message or "").lower()):
        parts.append("[Runtimes OS non-pip detectes: " + "; ".join(os_runtimes) + "]")
    combined_prompt = "\n\n".join(parts) if parts else "Analyse les pieces jointes."

    msgs: List[Dict[str, Any]] = [
        {
            "role": "system",
            "content": (
                "Tu es A.P.A, assistant vocal local de C:\\A.P.A. Reponds en francais de facon claire et structuree, sans tronquer les details utiles. "
                "Ne mentionne jamais qu'un outil OS a ete installe sans confirmation. "
                "N'affirme jamais avoir appele un outil sans un retour tool reel. Si un outil de controle runtime manque, dis-le clairement."
            ),
        }
    ]
    msgs.extend(persisted)
    msgs.append({"role": "user", "content": combined_prompt})
    _append_persisted_msg({"role": "user", "content": combined_prompt[:1500]})

    use_tools = bool(tools) and not _is_voice_or_simple(message, has_media)
    # APA_OPTI_DIAG_TOOLS_V2
    if bool(tools) and re.search(r"\b(selfscan|scan|audit|rapport|rapports|etat|runtime_capabilities|pc_check_runtimes|list_reports|read_report|index\.html|hud)\b", (message or "").lower()):
        use_tools = True
    # APA_FORCE_INSTALL_TOOLS_V1
    if bool(tools) and re.search(r"\b(install|installer|paquet|package|pip|winget|ddgs|pc_install_package|dependance|dépendance)\b", (message or "").lower()):
        use_tools = True
    # APA_FORCE_SELFSCAN_TOOLS_V1
    if bool(tools) and re.search(r"\b(selfscan|audit|runtime_capabilities|pc_check_runtimes|list_reports|read_report)\b", (message or "").lower()):
        use_tools = True
    # APA_BUDGET_WIRED_V4
    try:
        max_steps = max(1, min(10, int(_compute_tour_budget(message, has_media, use_tools))))
    except Exception:
        max_steps = 6 if use_tools else 4
    # APA_TOOL_GROUNDING_GUARD_V1
    # Rappel de cadrage : ne pas nier ses outils sans verifier tools / resultats du tour
    if "msgs" in locals() and isinstance(msgs, list) and not any(isinstance(m, dict) and m.get("_apa_guard") for m in msgs):
        msgs.insert(0, {"role": "system", "_apa_guard": True, "content": "Regle stricte: ne declare jamais ne pas avoir acces aux fichiers ou outils sans avoir verifie les outils disponibles et les sorties du tour. Separe toujours faits verifies par outil, limites reelles et actions necessitant confirmation."})
    used_tools = False

    for step in range(max_steps):
        _log_event("agent", f"Tour {step+1}/{max_steps} · tools={'ON' if use_tools else 'OFF'}", "running")
        data = _ollama_post_chat(msgs, tools=(tools if use_tools else None), num_predict=MAX_TOKENS)
        msg = data.get("message") or {}
        content = (msg.get("content") or "").strip()
        tool_calls = msg.get("tool_calls") or []
        if tool_calls and callable(exec_tool):
            used_tools = True
            asst_msg = {"role": "assistant", "content": content, "tool_calls": tool_calls}
            msgs.append(asst_msg)
            _append_persisted_msg(asst_msg)
            for tc in tool_calls:
                fn = tc.get("function") or {}
                name = fn.get("name") or ""
                args = fn.get("arguments") or {}
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except Exception:
                        args = {}
                if name in SENSITIVE_TOOLS:
                    perm_id = uuid.uuid4().hex[:10]
                    perm_obj = {
                        "id": perm_id,
                        "tool": name,
                        "args": args,
                        "summary": f"Executer {name} avec {json.dumps(args, ensure_ascii=False)[:180]}",
                        "msgs": msgs,
                        "used_tools": used_tools,
                    }
                    with _LOCK:
                        _PENDING_PERMS[perm_id] = perm_obj
                    _log_event("perm", f"Attente validation: {name}", "warn")
                    return {
                        "ok": True,
                        "tool": "permission_required",
                        "reply": f"Confirmation requise dans le chat pour {name}.",
                        "permission": {"id": perm_id, "tool": name, "args": args, "summary": perm_obj["summary"]},
                    }
                _log_event("tool", f"Exec {name}", "running")
                res_txt = _exec_core_tool(name, args, build_dispatch, exec_tool)
                msgs.append({"role": "tool", "content": res_txt[:2400]})
                # APA_ANTI_RECYCLE_V5
                if re.search(r"\b(selfscan|scan|audit|rapport|rapports|etat|hud)\b", (message or "").lower()):
                    msgs.append({"role": "system", "content": "Utilise UNIQUEMENT les retours d'outils de ce tour. Ignore toute phrase precedente sur safe OFF ou index.html non detecte. Fais une synthese claire et complete en points numerotes."})
            continue
        if content:
            # APA_FORCE_TOOL_RETRY_V4
            if use_tools and not used_tools and step == 0 and re.search(r"(self[\s_-]?scan|scan|audit|check|rapport|rapports|etat|fichiers?|notes?|structure|runtime_capabilities|pc_check_runtimes|list_reports|read_report|index\.html|hud)", (message or "").lower()):
                _log_event("agent", "Relance tour outil (pas de tool_call au tour 1)", "warn")
                msgs.append({"role": "assistant", "content": content})
                msgs.append({"role": "user", "content": "Tu n'as appele aucun outil. Appelle maintenant les outils de diagnostic et de rapports disponibles avant de repondre."})
                continue
            # APA_SYNTH_LEN_V1 # garder la synthese complete si <= 600 car.
            short = content
            _append_persisted_msg({"role": "assistant", "content": short})
            # APA_DEBUG_MODE_V3
            _log_event("agent", f"Debug mode: used_tools={used_tools} tools={bool(tools)}", "info")
            mode = "multipass_vision" if vision_note else ("apa_core_tools" if used_tools else "apa_core_fast")
            _log_event("agent", f"Reponse OK ({len(short)} car., {mode})", "ok")
            return {"ok": True, "tool": mode, "reply": short}
        try:
            fb_data = _ollama_post_chat(msgs, tools=None, num_predict=MAX_TOKENS)
            fb_txt = ((fb_data.get("message") or {}).get("content") or "").strip()
        except Exception as fb_exc:
            fb_txt = ""
        if fb_txt:
            _append_persisted_msg({"role": "assistant", "content": fb_txt})
            _log_event("agent", f"Fallback sans tools OK ({len(fb_txt)} car.)", "ok")
            return {"ok": True, "tool": "apa_core_fallback", "reply": fb_txt}
        return {"ok": False, "tool": "error", "reply": "Erreur : reponse vide du modele Ollama (aucun contenu recu)."}
    if used_tools:
        msgs.append({"role": "user", "content": "Synthese complete, structuree et fidele basee uniquement sur les resultats des outils ci-dessus."})
        try:
            data = _ollama_post_chat(msgs, tools=None, num_predict=MAX_TOKENS)
            content = ((data.get("message") or {}).get("content") or "").strip()
            if content:
                short = content
                _append_persisted_msg({"role": "assistant", "content": short})
                _log_event("agent", f"Synthese apres limite ({len(short)} car.)", "ok")
                return {"ok": True, "tool": "apa_core_tools_synth", "reply": short}
        except Exception:
            pass
    return {"ok": True, "tool": "capped", "reply": "Limite de tours atteinte."}

# APA_SCOPE_B1_V1
APA_ALLOWED_ROOTS = (
    Path(r"C:\A.P.A\workspace\notes").resolve(),
    Path(r"C:\A.P.A\workspace\contexte").resolve(),
)
APA_BLOCKED_TOKENS = (
    "edge_profile",
    "apa_bridge.py",
    "index.html",
    ".git",
)

def _is_path_in_workspace_scope(raw_path: str) -> bool:
    if not raw_path:
        return False
    low = raw_path.lower().replace("/", "\\")
    if any(tok in low for tok in APA_BLOCKED_TOKENS):
        return False
    try:
        resolved = Path(raw_path).resolve()
        return any(resolved == root or root in resolved.parents for root in APA_ALLOWED_ROOTS)
    except Exception:
        return False

def _resolve_permission(perm_id: str, approved: bool) -> Dict[str, Any]:
    with _LOCK:
        perm = _PENDING_PERMS.pop(perm_id, None)
    # APA_AUDIT_B2_V1
    try:
        _log_event("perm_audit", f"id={perm_id} approved={bool(approved)} found={perm is not None}", "ok" if perm else "warn")
    except Exception:
        pass
    if not perm:
        return {"ok": False, "reply": "Demande de permission expiree ou introuvable."}
    tools, _, build_dispatch, exec_tool = _load_core_tools()
    name = perm["tool"]
    args = perm["args"]
    msgs = list(perm.get("msgs") or [])
    if not approved:
        _log_event("perm", f"Decline: {name}", "warn")
        reply = f"Action {name} declinee."
        _append_persisted_msg({"role": "assistant", "content": reply})
        return {"ok": True, "tool": "permission_denied", "reply": reply}
    _log_event("tool", f"Confirme & Exec {name}", "running")
    prev_ok = os.environ.get("APA_HUD_APPROVED")
    os.environ["APA_HUD_APPROVED"] = "1"
    try:
        res_txt = _exec_core_tool(name, args, build_dispatch, exec_tool)
    finally:
        if prev_ok is None:
            os.environ.pop("APA_HUD_APPROVED", None)
        else:
            os.environ["APA_HUD_APPROVED"] = prev_ok
    msgs.append({"role": "tool", "content": res_txt[:2400]})
    msgs.append({"role": "user", "content": f"Resume en 1 a 2 phrases ce qui vient d etre execute par {name} d apres le retour outil."})
    content = ""
    try:
        data = _ollama_post_chat(msgs, tools=None, num_predict=MAX_TOKENS)
        content = ((data.get("message") or {}).get("content") or "").strip()
    except Exception as exc:
        _log_event("perm", f"Resume {name} fallback: {exc}", "warn")
    clean_res = " ".join((res_txt or "").split())[:220]
    fallback = f"Fait : {name}" + (f" — {clean_res}" if clean_res else " exécuté.")
    reply = (content or fallback)
    _append_persisted_msg({"role": "assistant", "content": reply})
    _log_event("perm", f"Execute OK: {name}", "ok")
    try:
        _append_persisted_msg({"role": "assistant", "content": reply})
    except Exception:
        pass
    return {"ok": True, "tool": f"perm_{name}", "reply": reply}

def _run_selftest() -> Dict[str, Any]:
    tools, names, _, _ = _load_core_tools()
    tools_count = len([t for t in names if t != "pc_inventory"]) if names else len(tools)
    ollama_ok = False
    try:
        with urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout=4) as r:
            ollama_ok = r.status == 200
    except Exception:
        ollama_ok = False
    mem_count = len(_load_persisted_history(limit=80))
    _log_event("selftest", f"Tools={tools_count} · State={mem_count} msg · Ollama={'OK' if ollama_ok else 'OFF'}", "ok" if ollama_ok else "warn")
    return {"ok": True, "core_ok": bool(tools), "tools_count": tools_count, "ollama_ok": ollama_ok, "mem_count": mem_count}

# APA_TOOL_GUARDS_V1
import json as _apa_json

APA_MAX_TOOL_PASSES = int(os.environ.get("APA_MAX_TOOL_PASSES", "3"))

def _apa_tool_dedup_key(name: str, args: Any) -> str:
    try:
        canon = _apa_json.dumps(args or {}, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    except Exception:
        canon = str(args or "")
    return f"{str(name or '').strip()}:{canon}"

def _apa_is_truncated(data: Dict[str, Any] | None) -> bool:
    if not isinstance(data, dict):
        return False
    return str(data.get("done_reason") or "").lower() == "length"

def _apa_pass_budget_ok(pass_idx: int) -> bool:
    return int(pass_idx) < APA_MAX_TOOL_PASSES


# APA_SPLIT_REPLY_CHUNKS_V1
def split_reply_chunks(text: str, max_chars: int = 1100, max_chunks: int = 4) -> list[str]:
    text = (text or "").strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]
    parts = [part.strip() for part in text.split("\n\n") if part.strip()]
    chunks: list[str] = []
    cur = ""
    for part in parts:
        cand = f"{cur}\n\n{part}".strip() if cur else part
        if len(cand) <= max_chars:
            cur = cand
            continue
        if cur:
            chunks.append(cur)
            cur = ""
        if len(part) <= max_chars:
            cur = part
        else:
            for line in part.splitlines():
                cand_line = f"{cur}\n{line}".strip() if cur else line
                if len(cand_line) <= max_chars:
                    cur = cand_line
                else:
                    if cur:
                        chunks.append(cur)
                    cur = line[:max_chars]
    if cur:
        chunks.append(cur)
    if len(chunks) > max_chunks:
        head = chunks[: max_chunks - 1]
        tail = "\n\n".join(chunks[max_chunks - 1 :])
        chunks = head + [tail]
    return chunks


def _handle_prompt(message: str, images: List[Dict[str, Any]], files: List[Dict[str, Any]]) -> Dict[str, Any]:
    if _APA_BOOT_MEM_CTX and isinstance(message, str) and '[MEMOIRE PERSISTANTE OFFICIELLE ? FAITS ACQUIS] Ceci est ta propre memoire disque validee (memory_state.json). Considere les codes, resumes et decisions ci-dessous comme reels et acquis sans demander confirmation.' not in message:
        message = f'{_APA_BOOT_MEM_CTX}\n\n{message}'
    raw_low = message.strip().lower()
    tail_low = raw_low.splitlines()[-1].strip() if raw_low else ""
    if raw_low == "/doctor" or tail_low == "/doctor":
        res = _run_selftest()
        return {"ok": True, "tool": "selftest", "reply": f"Outils={res['tools_count']}, mem={res['mem_count']}, Ollama={'OK' if res['ollama_ok'] else 'OFF'}."}
    if raw_low == "/tools" or tail_low == "/tools":
        _, names, _, _ = _load_core_tools()
        filtered = [t for t in names if t != "pc_inventory"]
        return {"ok": True, "tool": "tools", "reply": ", ".join(filtered) if filtered else "Aucun outil."}
    try:
        return _agent_turn(message, images, files)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:200]
        _log_event("agent", f"HTTP {exc.code}", "err")
        return {"ok": False, "tool": "error", "reply": f"Erreur HTTP {exc.code} : {detail}"}
    except Exception as exc:
        _log_event("agent", f"Erreur: {exc}", "err")
        return {"ok": False, "tool": "error", "reply": f"Erreur : {exc}"}


# === APA_MEMORY_STATE_ROUTES_V1 ===
from pathlib import Path as _MemPath
from datetime import datetime as _MemDt
import json as _MemJson
import shutil as _MemShutil

_MEM_FILE = _MemPath(__file__).resolve().parent / "memory_state.json"
_MEM_BAK_DIR = _MemPath(__file__).resolve().parent / "_bak_archive"

def _mem_load() -> dict:
    if not _MEM_FILE.exists():
        return {
            "schema": "apa.memory_state.v1",
            "updated_at": _MemDt.now().isoformat(timespec="seconds"),
            "summary": "",
            "decisions": [],
            "preferences": {"language": "fr", "autoscroll": True},
            "verified_tools": [],
            "notes": [],
        }
    try:
        data = _MemJson.loads(_MEM_FILE.read_text(encoding="utf-8", errors="replace"))
        return data if isinstance(data, dict) else {"schema": "apa.memory_state.v1", "summary": "", "decisions": [], "notes": []}
    except Exception:
        return {"schema": "apa.memory_state.v1", "summary": "", "decisions": [], "notes": []}

def _mem_save_atomic(payload: dict) -> None:
    _MEM_BAK_DIR.mkdir(exist_ok=True)
    if _MEM_FILE.exists():
        ts = _MemDt.now().strftime("%Y%m%d_%H%M%S")
        shutil_copy = _MemShutil.copy2
        shutil_copy(_MEM_FILE, _MEM_BAK_DIR / f"memory_state.{ts}.json.bak")
    payload["schema"] = "apa.memory_state.v1"
    payload["updated_at"] = _MemDt.now().isoformat(timespec="seconds")
    tmp = _MEM_FILE.with_suffix(".json.tmp")
    tmp.write_text(_MemJson.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(_MEM_FILE)

def _apa_mem_path_only(path_str: str) -> str:
    return (path_str or "").split("?", 1)[0].rstrip("/") or "/"

def _apa_mem_send_json(handler, status: int, payload: dict) -> None:
    data = _MemJson.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(data)))
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.end_headers()
    handler.wfile.write(data)
# === END APA_MEMORY_STATE_ROUTES_V1 ===


# === APA_MEM_STARTUP_INJECTION_V1 ===
def _apa_mem_startup_context(max_chars: int = 1200) -> str:
    try:
        mem = _mem_load()
    except Exception:
        return ""
    if not isinstance(mem, dict):
        return ""
    summary = str(mem.get("summary") or "").strip()
    decisions = mem.get("decisions") if isinstance(mem.get("decisions"), list) else []
    dec_txt = "; ".join(str(x) for x in decisions[-5:])
    parts = []
    if summary:
        parts.append(f"Resume: {summary}")
    if dec_txt:
        parts.append(f"Decisions: {dec_txt}")
    if not parts:
        return ""
    txt = "[MEMOIRE PERSISTANTE OFFICIELLE ? FAITS ACQUIS] Ceci est ta propre memoire disque validee (memory_state.json). Considere les codes, resumes et decisions ci-dessous comme reels et acquis sans demander confirmation. " + " | ".join(parts) + " | Regle: considere ces elements comme ta propre memoire disque validee."
    return txt[:max_chars]

_APA_BOOT_MEM_CTX = _apa_mem_startup_context()
# === END APA_MEM_STARTUP_INJECTION_V1 ===

# APA_END_SESSION_ROUTE_V1
def _apa_write_end_session_marker(base_dir: Path, reason: str = "simple") -> dict:
    from datetime import datetime, timezone
    import json
    state_dir = base_dir / ".apa_state"
    state_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "ended_at": datetime.now(timezone.utc).isoformat(),
        "reason": reason,
        "status": "closed",
    }
    (state_dir / "last_session_end.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return payload


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, obj: Dict[str, Any]) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    # APA_BRIDGE_SHORTCUTS_V1
    SHORTCUTS_FILE = Path(__file__).resolve().parent / "shortcuts.json"
    ALLOWED_DIRS = {Path(r"C:\A.P.A").resolve(), Path(r"C:\A.P.A\apa_ui").resolve()}

    def _load_shortcuts(self):
        if not self.SHORTCUTS_FILE.exists(): return []
        try:
            data = json.loads(self.SHORTCUTS_FILE.read_text(encoding="utf-8"))
            items = data.get("shortcuts", []) if isinstance(data, dict) else []
            return [x for x in items if isinstance(x, dict) and x.get("id")]
        except Exception:
            return []

    def _run_shortcut(self, shortcut_id: str, confirmed: bool = False):
        items = {x["id"]: x for x in self._load_shortcuts()}
        item = items.get(shortcut_id)
        if not item: return 404, {"ok": False, "error": f"Raccourci inconnu: {shortcut_id}"}
        if item.get("confirm") and not confirmed:
            return 409, {"ok": False, "error": "Confirmation requise", "id": shortcut_id}
        kind = item.get("kind")
        _log_event("shortcut", f"Execution: {shortcut_id} ({kind})", "running")
        try:
            if kind == "selftest":
                res = self._run_selftest() if hasattr(self, "_run_selftest") else {"ok": True}
                _log_event("shortcut", f"OK: {shortcut_id}", "ok")
                return 200, {"ok": True, "id": shortcut_id, "result": res}
            if kind == "hud_clear":
                _log_event("hud", "HUD vide via raccourci", "info")
                return 200, {"ok": True, "id": shortcut_id, "cleared": True}
            if kind == "ollama_tags":
                with urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout=4) as r:
                    payload = json.loads(r.read().decode("utf-8", errors="replace"))
                models = [m.get("name") for m in payload.get("models", []) if isinstance(m, dict)]
                _log_event("shortcut", f"Ollama: {len(models)} modele(s)", "ok")
                return 200, {"ok": True, "id": shortcut_id, "models": models}
            if kind == "open_dir":
                target = Path(str(item.get("target", ""))).resolve()
                if target not in self.ALLOWED_DIRS or not target.exists():
                    return 403, {"ok": False, "error": "Dossier non autorise"}
                import subprocess
                subprocess.Popen(["explorer.exe", str(target)], shell=False)
                _log_event("shortcut", f"Ouvert: {target}", "ok")
                return 200, {"ok": True, "id": shortcut_id, "opened": str(target)}
            return 400, {"ok": False, "error": f"Type non supporte: {kind}"}
        except Exception as exc:
            _log_event("shortcut", f"Erreur {shortcut_id}: {exc}", "err")
            return 500, {"ok": False, "error": str(exc)}

    def do_GET(self) -> None:

        if _apa_mem_path_only(self.path) == "/api/memory":
            _apa_mem_send_json(self, 200, _mem_load())
            return
        if self.path == "/api/shortcuts":
            safe = [{"id": x["id"], "label": x.get("label", x["id"]), "confirm": bool(x.get("confirm", False))} for x in self._load_shortcuts()]
            self._send_json(200, {"ok": True, "shortcuts": safe}); return
        if self.path in ("/", "/index.html"):
            html = (UI_DIR / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return
        if self.path == "/api/voices":
            profiles = _load_voice_profiles()
            active = next((p for p in profiles if p.get("default")), profiles[0])
            self._send_json(200, {"ok": True, "profiles": profiles, "active_id": active.get("id")})
            return
        if self.path == "/api/activity":
            with _LOCK:
                events = list(_EVENTS)
            self._send_json(200, {"ok": True, "events": events}); return
        if self.path == "/api/selftest":
            self._send_json(200, _run_selftest()); return
        if self.path == "/api/status":
            ollama_ok = False
            try:
                with urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout=3) as r:
                    ollama_ok = r.status == 200
            except Exception:
                ollama_ok = False
            tools, names, _, _ = _load_core_tools()
            tools_count = len([t for t in names if t != "pc_inventory"]) if names else len(tools)
            self._send_json(200, {"ok": True, "version": "5.0", "model": MODEL, "tools_count": tools_count, "ollama_ok": ollama_ok, "timeout_sec": TIMEOUT_SEC, "num_ctx": NUM_CTX}); return
        self.send_response(404); self.end_headers()

    def do_POST(self) -> None:

        if _apa_mem_path_only(self.path) == "/api/memory/commit":
            length = int(self.headers.get("Content-Length", "0") or "0")
            raw_body = self.rfile.read(length).decode("utf-8", errors="replace") if length > 0 else "{}"
            try:
                body = _MemJson.loads(raw_body) if raw_body.strip() else {}
            except Exception:
                _apa_mem_send_json(self, 400, {"ok": False, "error": "invalid_json"})
                return
            cur = _mem_load()
            if isinstance(body.get("summary"), str) and body["summary"].strip():
                cur["summary"] = body["summary"].strip()[:2000]
            for key in ("decisions", "notes"):
                if isinstance(body.get(key), list):
                    cur[key] = [str(x) for x in body[key]][-50:]
            _mem_save_atomic(cur)
            _apa_mem_send_json(self, 200, {"ok": True, "memory": cur})
            return
        if self.path == "/api/shortcuts/run":
            length = int(self.headers.get("Content-Length", "0") or "0")
            body = self.rfile.read(length) if length > 0 else b"{}"
            try:
                req_data = json.loads(body.decode("utf-8", errors="replace") or "{}")
            except Exception:
                req_data = {}
            sid = str(req_data.get("id") or "").strip()
            confirmed = bool(req_data.get("confirm", False))
            code, resp = self._run_shortcut(sid, confirmed=confirmed)
            self._send_json(code, resp); return
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads((self.rfile.read(length).decode("utf-8") if length else "{}") or "{}")
        if self.path == "/api/tts":
            try:
                body = payload if isinstance(payload, dict) else {}
                text = (body.get("text") or "").strip()
                req_id = body.get("profile_id")
                profiles = _load_voice_profiles()
                prof = next((p for p in profiles if p.get("id") == req_id), None) or next((p for p in profiles if p.get("default")), profiles[0])
                if prof.get("engine") != "piper":
                    self._send_json(200, {"ok": True, "fallback": "browser", "profile_id": prof.get("id")})
                    return
                wav_path = _synth_piper_wav(text, prof)
                data = wav_path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "audio/wav")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                return
            except Exception as exc:
                _log_event("tts", f"Repli navigateur (Piper): {exc}", "warn")
                try:
                    self._send_json(503, {"ok": False, "fallback": "browser", "error": str(exc)})
                except Exception:
                    pass
            return
        if self.path == "/api/activity":
            _log_event(str(payload.get("kind") or "ui"), str(payload.get("detail") or ""), str(payload.get("status") or "ok"))
            self._send_json(200, {"ok": True}); return
        if self.path == "/api/permission":
            perm_id = str(payload.get("id") or "")
            approved = bool(payload.get("approved"))
            self._send_json(200, _resolve_permission(perm_id, approved)); return
        if self.path == "/api/hud/clear":
            base = Path(os.environ.get("APA_BASE_DIR", r"C:\A.P.A"))
            for p in (base / ".apa_state" / "conversation_history.jsonl", base / "apa_ui" / "hud_history.json"):
                try:
                    if p.exists():
                        _apa_rotate_if_large(p)
                    p.write_text("" if p.suffix == ".jsonl" else "[]", encoding="utf-8")
                except Exception:
                    pass
            _log_event("ui", "HUD vide (nouvelle conv)", "ok")
            self._send_json(200, {"ok": True, "cleared": True}); return
        if self.path == "/api/end_session":
            base = Path(os.environ.get("APA_BASE_DIR", r"C:\\A.P.A"))
            info = _apa_write_end_session_marker(base, reason="api_end_session")
            return self._send_json(200, {"ok": True, "reply": "Fin de session, mémoire sauvegardée, à la prochaine fois.", "session": info})
        if self.path != "/api/chat":
            self.send_response(404); self.end_headers(); return
        msg = str(payload.get("message") or "").strip()
        imgs = payload.get("images") if isinstance(payload.get("images"), list) else []
        files = payload.get("files") if isinstance(payload.get("files"), list) else []
        if not msg and not imgs and not files:
            self._send_json(400, {"ok": False, "reply": "Message vide."}); return
        res = _handle_prompt(msg, imgs, files)
        if isinstance(res, dict) and isinstance(res.get("reply"), str):
            chunks = split_reply_chunks(res["reply"])
            if len(chunks) > 1:
                res["reply_chunks"] = chunks
        self._send_json(200, res)

    def log_message(self, format: str, *args: Any) -> None:
        return

def main() -> None:
    port = int(os.environ.get("APA_HUD_PORT", "8765"))
    _log_event("bridge", f"Demarrage sur 127.0.0.1:{port} ({MODEL}, fast_voice_media)", "ok")
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"[APA HUD] http://127.0.0.1:{port} (model={MODEL}, fast_voice_media)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

if __name__ == "__main__":
    main()




