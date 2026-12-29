# CAPACITE SCAN PC: Quand l utilisateur demande un scan du PC, utilise pc_inventory avec roots=None, max_depth=0, max_entries=0 et include_apps=True.
from __future__ import annotations
import os
import json, py_compile, re, subprocess, sys, urllib.error, urllib.request
from typing import Any, Dict, List
from apa_core import config as cfg
from apa_core.tools import TOOL_NAMES, TOOLS, build_dispatch, exec_tool
from apa_core.tools.train_ops import run_training_session

def _strip_think(text: str) -> str:
    return re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL | re.IGNORECASE).strip()

def _pip_summary(limit: int = 35) -> str:
    try:
        proc = subprocess.run([sys.executable, "-m", "pip", "list", "--format=columns"], capture_output=True, text=True, timeout=20)
        lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
        return " | ".join(lines[:limit])
    except Exception as exc:
        return f"pip indisponible ({exc})"

def call_ollama_stream(history: List[Dict[str, Any]], use_think: bool = True) -> Dict[str, Any]:
    _apa_inject_history(history)
    payload: Dict[str, Any] = {
        "model": cfg.MODEL,
        "messages": history[-cfg.PAYLOAD_MAX_MESSAGES:],
        "tools": TOOLS,
        "stream": True,
        "keep_alive": int(cfg.KEEP_ALIVE) if str(cfg.KEEP_ALIVE).lstrip("-").isdigit() else cfg.KEEP_ALIVE,
        "options": {"num_ctx": cfg.NUM_CTX, "num_predict": cfg.DEFAULT_NUM_PREDICT, "temperature": 0.2},
    }
    if use_think:
        payload["think"] = True

    req = urllib.request.Request(cfg.OLLAMA_URL, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
    thinking_parts: List[str] = []
    content_parts: List[str] = []
    tool_calls: List[Dict[str, Any]] = []
    in_think = False

    try:
        with urllib.request.urlopen(req, timeout=cfg.LLM_TIMEOUT_SEC) as resp:
            for raw_line in resp:
                if not raw_line.strip():
                    continue
                chunk = json.loads(raw_line.decode("utf-8", errors="replace"))
                msg = chunk.get("message") or {}
                th = msg.get("thinking")
                if th:
                    if not in_think:
                        print("\n[Pensee] ", end="", flush=True)
                        in_think = True
                    print(th, end="", flush=True)
                    thinking_parts.append(th)
                ct = msg.get("content")
                if ct:
                    if in_think:
                        print("\n\nA.P.A > ", end="", flush=True)
                        in_think = False
                    elif not content_parts:
                        print("\nA.P.A > ", end="", flush=True)
                    print(ct, end="", flush=True)
                    content_parts.append(ct)
                if msg.get("tool_calls"):
                    tool_calls = msg["tool_calls"]
        if thinking_parts or content_parts:
            print()
        raw_content = "".join(content_parts)
        if not thinking_parts and "<think>" in raw_content.lower():
            matches = re.findall(r"<think>(.*?)</think>", raw_content, flags=re.DOTALL | re.IGNORECASE)
            if matches:
                print("\n[Pensee] " + "\n".join(m.strip() for m in matches))
        return {"role": "assistant", "thinking": "".join(thinking_parts), "content": _strip_think(raw_content), "tool_calls": tool_calls}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        if use_think and exc.code == 400 and "context length" not in body.lower():
            _apa_save_checkpoint("turn_end")

            return call_ollama_stream(history, use_think=False)
        raise RuntimeError(f"HTTP {exc.code}: {body}") from exc


# APA_PERSIST_MEMORY_MARKER
import json as _json_persist
from datetime import datetime as _dt_persist
from pathlib import Path as _Path_persist

_PERSIST_DIR = _Path_persist(r"C:\A.P.A\.apa_state")
_PERSIST_CONV_FILE = _PERSIST_DIR / "conversation_history.jsonl"
_PERSIST_STATE_FILE = _PERSIST_DIR / "checkpoint.json"

def _apa_load_persisted_history(max_msgs: int = 80):
    try:
        _PERSIST_DIR.mkdir(parents=True, exist_ok=True)
        if not _PERSIST_CONV_FILE.exists():
            return []
        lines = _PERSIST_CONV_FILE.read_text(encoding="utf-8", errors="replace").splitlines()
        out = []
        for ln in lines[-max_msgs:]:
            ln = ln.strip()
            if not ln:
                continue
            item = _json_persist.loads(ln)
            if isinstance(item, dict) and item.get("role") in ("user", "assistant", "tool"):
                out.append(item)
        return out
    except Exception:
        return []

def _apa_append_persisted_msg(msg: dict):
    try:
        _PERSIST_DIR.mkdir(parents=True, exist_ok=True)
        safe_msg = {
            "role": msg.get("role"),
            "content": msg.get("content", ""),
        }
        if msg.get("name"):
            safe_msg["name"] = msg["name"]
        if msg.get("tool_calls"):
            safe_msg["tool_calls"] = msg["tool_calls"]
        with _PERSIST_CONV_FILE.open("a", encoding="utf-8") as f:
            f.write(_json_persist.dumps(safe_msg, ensure_ascii=False) + "\n")
    except Exception:
        pass

def _apa_save_checkpoint(note: str = "", extra: dict | None = None):
    try:
        _PERSIST_DIR.mkdir(parents=True, exist_ok=True)
        payload = {
            "updated_at": _dt_persist.now().isoformat(),
            "note": note,
        }
        if isinstance(extra, dict):
            payload.update(extra)
        tmp = _PERSIST_STATE_FILE.with_suffix(".json.tmp")
        tmp.write_text(_json_persist.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(_PERSIST_STATE_FILE)
    except Exception:
        pass


# APA_FORCE_RELOAD_HOOK
_APA_HISTORY_INJECTED = False

def _apa_inject_history(hist):
    global _APA_HISTORY_INJECTED
    try:
        if _APA_HISTORY_INJECTED or not isinstance(hist, list):
            return hist
        _APA_HISTORY_INJECTED = True
        loaded = _apa_load_persisted_history(max_msgs=60)
        if not loaded:
            return hist
        clean = [
            {"role": m["role"], "content": str(m.get("content", ""))}
            for m in loaded
            if m.get("role") in ("user", "assistant") and str(m.get("content", "")).strip()
        ][-16:]
        if clean:
            insert_at = 1 if (hist and isinstance(hist[0], dict) and hist[0].get("role") == "system") else 0
            hist[insert_at:insert_at] = clean
            _apa_save_checkpoint("history_injected_once", {"added": len(clean)})
    except Exception:
        pass
    return hist

def main() -> None:
    cfg.NOTES_DIR.mkdir(parents=True, exist_ok=True)
    dispatch = build_dispatch()
    show_think = True
    pip_digest = _pip_summary()
    history: List[Dict[str, Any]] = [{
        "role": "system",
        "content": (
            "Tu es A.P.A V5. Outils : " + ", ".join(sorted(TOOL_NAMES))
            + ". Paquets deja installes (resume pip list) : " + pip_digest
            + ". Ne redemande pas l'installation d'un paquet deja present sauf mise a jour explicite. "
            "Pour toute mutation hors notes ou installation, utilise les outils (permission o/N)."
        ),
    }]
    print(f"A.P.A V{cfg.VERSION} pret ({cfg.MODEL}) | safe={'ON' if cfg.CURRENT_SAFE_MODE else 'OFF'} | think=ON | outils={len(TOOL_NAMES)}")
    turn_id = 0
    while True:
        try:
            user_input = input("\nToi > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not user_input:
            continue
        low = user_input.lower()
        if low in {"/quit", "exit", "quit"}:
            _apa_save_checkpoint("quit_flush", {"turns": turn_id})
            break
        if low == "/status":
            print(json.dumps({"version": cfg.VERSION, "model": cfg.MODEL, "safe_mode": cfg.CURRENT_SAFE_MODE, "think": show_think, "tools": sorted(TOOL_NAMES)}, ensure_ascii=False, indent=2))
            continue
        if low == "/tools":
            print(", ".join(sorted(TOOL_NAMES)))
            continue
        if low == "/pip":
            print(_pip_summary(80))
            continue
        if low == "/compact":
            from apa_core.tools.memory_consolidation import compact_history
            print(json.dumps(compact_history(keep_recent=10), ensure_ascii=False, indent=2))
            continue
        if low == "/compile":
            from apa_core.tools.memory_consolidation import compile_workspace
            print(json.dumps(compile_workspace(), ensure_ascii=False, indent=2))
            continue
        if low in ("scan mon pc", "scan pc"):
            import json
            from apa_core.tools.pc_inventory import pc_inventory
            print(json.dumps(pc_inventory(roots=None, max_depth=0, max_entries=0, include_apps=True), ensure_ascii=False, indent=2))
            continue
        if low == "/doctor":
            try:
                py_compile.compile(str(cfg.BASE_DIR / "apa_agent.py"), doraise=True)
                print("[DOCTOR] V5 OK")
            except Exception as exc:
                print(f"[DOCTOR] ERREUR: {exc}")
            continue
        if low.startswith("/think"):
            arg = user_input[6:].strip().lower()
            show_think = True if arg in {"on", "1", "true"} else (False if arg in {"off", "0", "false"} else not show_think)
            print(f"[THINK] {'ON' if show_think else 'OFF'}")
            continue
        if low.startswith("/safe"):
            arg = user_input[5:].strip().lower()
            cfg.CURRENT_SAFE_MODE = True if arg in {"on", "1", "true"} else (False if arg in {"off", "0", "false"} else not cfg.CURRENT_SAFE_MODE)
            print(f"[MODE SAFE] {'ON' if cfg.CURRENT_SAFE_MODE else 'OFF'}")
            continue
        if low.startswith("/train"):
            parts = user_input.split(maxsplit=2)
            minutes = 1.0
            topic = "agent autonome personnel memoire securite"
            if len(parts) >= 2:
                try:
                    minutes = max(0.25, float(parts[1].replace(",", ".")))
                except ValueError:
                    topic = " ".join(parts[1:])
            if len(parts) == 3:
                topic = parts[2]
            if cfg.CURRENT_SAFE_MODE:
                print("[TRAIN] Bloque en mode SAFE (fais /safe off pour autoriser).")
                continue
            ans = input(f"\n[PERMISSION o/N] Lancer /train pendant {minutes} min sur '{topic}' et ecrire dans notes/ ? : ").strip().lower()
            if ans not in ("o", "oui", "y", "yes"):
                print("[TRAIN] Annule.")
                continue
            out_path = run_training_session(minutes=minutes, topic=topic, use_think=show_think)
            print(f"[TRAIN] Termine -> {out_path}")
            try:
                excerpt = out_path.read_text(encoding="utf-8", errors="replace")[:4500]
            except OSError:
                excerpt = ""
            _apa_item = {"role": "user", "content": f"Resume en 5 points clefs ce que tu as appris dans {out_path.name}:\n\n{excerpt}"}
            history.append(_apa_item)
            _apa_append_persisted_msg(_apa_item)
            _apa_save_checkpoint('history_append', {'role': (_apa_item.get('role') if isinstance(_apa_item, dict) else '')})
            try:
                msg = call_ollama_stream(history, use_think=show_think)
                _apa_item = {"role": "assistant", "content": msg.get("content", ""), "tool_calls": []}
                history.append(_apa_item)
                _apa_append_persisted_msg(_apa_item)
                _apa_save_checkpoint('history_append', {'role': (_apa_item.get('role') if isinstance(_apa_item, dict) else '')})
            except Exception as exc:
                print(f"\n[Erreur Ollama] {exc}")
            continue
        turn_id += 1
        _apa_item = {"role": "user", "content": user_input}
        history.append(_apa_item)
        _apa_append_persisted_msg(_apa_item)
        _apa_save_checkpoint('history_append', {'role': (_apa_item.get('role') if isinstance(_apa_item, dict) else '')})
        for _ in range(cfg.MAX_TOOL_CALLS_PER_TURN + 2):
            try:
                msg = call_ollama_stream(history, use_think=show_think)
            except Exception as exc:
                print(f"\n[Erreur Ollama] {exc}")
                break
            tcs = msg.get("tool_calls") or []
            _apa_item = {"role": "assistant", "content": msg.get("content", ""), "tool_calls": tcs}
            history.append(_apa_item)
            _apa_append_persisted_msg(_apa_item)
            _apa_save_checkpoint('history_append', {'role': (_apa_item.get('role') if isinstance(_apa_item, dict) else '')})
            if not tcs:
                break
            for tc in tcs:
                fn = tc.get("function", {})
                name = str(fn.get("name", ""))
                raw_args = fn.get("arguments", {})
                args = json.loads(raw_args) if isinstance(raw_args, str) else (raw_args or {})
                print(f"\n[Outil] {name}")
                res = exec_tool(name, args, turn_id=turn_id, dispatch=dispatch)
                _apa_item = {"role": "tool", "name": name, "content": res}
                history.append(_apa_item)
                _apa_append_persisted_msg(_apa_item)
                _apa_save_checkpoint('history_append', {'role': (_apa_item.get('role') if isinstance(_apa_item, dict) else '')})
    _apa_save_checkpoint("exit_flush", {"turns": turn_id})

if __name__ == "__main__":
    main()

# APA_LOOP_PERSIST_WIRED


# APA_PERSIST_HOOK_ACTIVE
def _apa_persist_bootstrap():
    try:
        _apa_save_checkpoint("bootstrap", {"pid": os.getpid()})
    except Exception:
        pass
