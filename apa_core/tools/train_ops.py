from __future__ import annotations
import json, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from apa_core import config as cfg

def _http_json(url: str, timeout: int = 12) -> Dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": "APA-V5/1.0 (local-trainer)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))

def _wiki_summary(query: str) -> Dict[str, Any]:
    q = urllib.parse.quote(query.strip())
    search = _http_json(f"https://fr.wikipedia.org/w/api.php?action=opensearch&search={q}&limit=2&namespace=0&format=json")
    titles = search[1] if isinstance(search, list) and len(search) > 1 else []
    if not titles:
        return {"query": query, "found": False}
    title = titles[0]
    summary = _http_json(f"https://fr.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(title)}")
    return {
        "title": summary.get("title") or title,
        "extract": (summary.get("extract") or "")[:1200],
        "url": ((summary.get("content_urls") or {}).get("desktop") or {}).get("page", ""),
    }

def _read_local_notes_digest(max_files: int = 8) -> List[Dict[str, str]]:
    items: List[Dict[str, str]] = []
    roots = [cfg.NOTES_DIR, cfg.BASE_DIR / "notes"]
    seen = set()
    for root in roots:
        if not root.exists():
            continue
        for p in sorted(root.rglob("*.md")):
            if str(p) in seen or ".backups" in p.parts or ".trash" in p.parts:
                continue
            seen.add(str(p))
            try:
                txt = p.read_text(encoding="utf-8", errors="replace")[:900]
                items.append({"file": str(p.relative_to(cfg.BASE_DIR)), "preview": txt})
            except OSError:
                continue
            if len(items) >= max_files:
                return items
    return items

def _cycle_thought_stream(topic: str, wiki: Dict[str, Any], news_items: List[Dict[str, Any]], use_think: bool = True) -> str:
    context_lines = [
        f"Sujet: {topic}",
        f"Wiki: {wiki.get('title') or wiki.get('query')} -> {str(wiki.get('extract') or wiki.get('error') or '')[:350]}",
    ]
    for it in news_items[:3]:
        context_lines.append(f"News: {it.get('title', '')}")
    payload: Dict[str, Any] = {
        "model": cfg.MODEL,
        "stream": True,
        "keep_alive": int(cfg.KEEP_ALIVE) if str(cfg.KEEP_ALIVE).lstrip("-").isdigit() else cfg.KEEP_ALIVE,
        "options": {"num_ctx": min(cfg.NUM_CTX, 8192), "num_predict": 240, "temperature": 0.2},
        "messages": [
            {"role": "system", "content": "Tu es en phase d'entrainement /train. Extrais 2 idees cles courtes et utiles pour la memoire V5."},
            {"role": "user", "content": "\n".join(context_lines)},
        ],
    }
    if use_think:
        payload["think"] = True

    req = urllib.request.Request(
        cfg.OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    thinking_parts: List[str] = []
    content_parts: List[str] = []
    in_think = False
    try:
        with urllib.request.urlopen(req, timeout=min(cfg.LLM_TIMEOUT_SEC, 60.0)) as resp:
            for raw_line in resp:
                if not raw_line.strip():
                    continue
                chunk = json.loads(raw_line.decode("utf-8", errors="replace"))
                msg = chunk.get("message") or {}
                th = msg.get("thinking")
                if th and use_think:
                    if not in_think:
                        print("\n  [Pensee cycle] ", end="", flush=True)
                        in_think = True
                    print(th, end="", flush=True)
                    thinking_parts.append(th)
                ct = msg.get("content")
                if ct:
                    if in_think:
                        print("\n  [Note cycle] ", end="", flush=True)
                        in_think = False
                    elif not content_parts:
                        print("\n  [Note cycle] ", end="", flush=True)
                    print(ct, end="", flush=True)
                    content_parts.append(ct)
        if thinking_parts or content_parts:
            print(flush=True)
    except urllib.error.HTTPError as exc:
        if use_think and exc.code == 400:
            return _cycle_thought_stream(topic, wiki, news_items, use_think=False)
        return f"(reflexion indisponible: HTTP {exc.code})"
    except Exception as exc:
        return f"(reflexion indisponible: {exc})"
    return "".join(content_parts).strip()

def run_training_session(
    minutes: float,
    topic: str = "agent autonome personnel memoire securite",
    use_think: bool = True,
    on_log: Optional[Callable[[str], None]] = None,
) -> Path:
    def log(msg: str) -> None:
        line = f"[{cfg.now_iso()}] {msg}"
        print(line, flush=True)
        if on_log:
            on_log(line)

    cfg.NOTES_DIR.mkdir(parents=True, exist_ok=True)
    live_log = cfg.NOTES_DIR / "train_live.log"
    def write_live(line: str) -> None:
        try:
            with live_log.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError:
            pass

    deadline = time.monotonic() + max(0.25, float(minutes)) * 60.0
    notes_digest = _read_local_notes_digest()
    wiki_entries: List[Dict[str, Any]] = []
    web_entries: List[Dict[str, Any]] = []
    thoughts: List[Dict[str, str]] = []
    cycles = 0

    log(f"Demarrage /train : {minutes} min | sujet='{topic}' | notes_relues={len(notes_digest)}")
    write_live(f"=== SESSION {minutes} min | {topic} ===")

    topics = [t.strip() for t in topic.split(",") if t.strip()] or [topic]
    while time.monotonic() < deadline and cycles < 12:
        cycles += 1
        cur_topic = topics[(cycles - 1) % len(topics)]
        rem_sec = max(0.0, deadline - time.monotonic())
        log(f"Cycle {cycles} | sujet='{cur_topic}' | reste={rem_sec:.0f}s")
        write_live(f"Cycle {cycles}: {cur_topic} (reste {rem_sec:.0f}s)")

        try:
            wiki = _wiki_summary(cur_topic)
        except Exception as exc:
            wiki = {"query": cur_topic, "error": str(exc)}
        wiki_entries.append(wiki)
        log(f"  Wiki: {wiki.get('title') or wiki.get('query')} (ok={'error' not in wiki})")

        news_items: List[Dict[str, Any]] = []
        try:
            from apa_core.tools.v45 import V45_MANAGER
            if V45_MANAGER is not None:
                news = V45_MANAGER.news_digest(cfg.ACTIVE_USER_ID, query=cur_topic, max_items=4)
                news_items = news.get("items", []) or []
                web_entries.append({"topic": cur_topic, "items": news_items})
        except Exception as exc:
            web_entries.append({"topic": cur_topic, "error": str(exc)})
        log(f"  News: {len(news_items)} element(s)")

        note_txt = _cycle_thought_stream(cur_topic, wiki, news_items, use_think=use_think)
        thoughts.append({"cycle": str(cycles), "topic": cur_topic, "note": note_txt})
        write_live(f"  Synthese cycle {cycles}: {note_txt[:240]}")

        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(5.0, remaining))

    out_path = cfg.NOTES_DIR / f"entrainement_{cfg.now_stamp()}.md"
    lines = [
        f"# Entrainement A.P.A V5 ({cfg.now_iso()})",
        f"- Duree demandee : {minutes} min | Cycles : {cycles} | Sujet : {topic}",
        "",
        "## Notes locales relues",
    ]
    for n in notes_digest:
        lines.append(f"- **{n['file']}** : {n['preview'].replace(chr(10), ' ')[:260]}")
    lines.append("")
    lines.append("## Wikipedia (FR)")
    for w in wiki_entries:
        lines.append(f"- **{w.get('title') or w.get('query')}** : {str(w.get('extract') or w.get('error') or '')[:450]}")
    lines.append("")
    lines.append("## Veille web / News")
    for web in web_entries:
        for it in web.get("items") or []:
            lines.append(f"- {it.get('title')} ({it.get('published', '')})")
    lines.append("")
    lines.append("## Reflexions par cycle")
    for th in thoughts:
        lines.append(f"- Cycle {th['cycle']} ({th['topic']}) : {th['note']}")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    log(f"Fichier final ecrit : {out_path}")
    return out_path
