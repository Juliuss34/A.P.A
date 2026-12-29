from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

BASE_DIR = Path(os.environ.get("APA_BASE_DIR", r"C:\A.P.A"))
REPORTS_DIR = BASE_DIR / "reports"
INDEX_FILE = REPORTS_DIR / "reports_index.json"


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", (text or "rapport").strip().lower()).strip("-")
    return s[:48] or "rapport"


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _load_index() -> List[Dict[str, Any]]:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if not INDEX_FILE.exists():
        return []
    try:
        data = json.loads(INDEX_FILE.read_text(encoding="utf-8", errors="replace"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_index_atomic(entries: List[Dict[str, Any]]) -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    tmp = INDEX_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    tmp.replace(INDEX_FILE)


def create_report(
    title: str,
    summary: str,
    findings: Optional[List[str]] = None,
    sources: Optional[List[Dict[str, str]]] = None,
    limitations: Optional[List[str]] = None,
    tags: Optional[List[str]] = None,
) -> Dict[str, Any]:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    date_str = now.strftime("%Y-%m-%d")
    ts_iso = now.isoformat()
    slug = _slugify(title)
    filename = f"{date_str}_{slug}.md"
    out_path = REPORTS_DIR / filename

    if out_path.exists():
        suffix = now.strftime("%H%M%S")
        filename = f"{date_str}_{slug}_{suffix}.md"
        out_path = REPORTS_DIR / filename

    src_list = sources or []
    src_lines: List[str] = []
    normalized_sources: List[Dict[str, str]] = []
    for s in src_list:
        if isinstance(s, dict):
            u = str(s.get("url") or s.get("path") or "").strip()
            t = str(s.get("title") or u or "source").strip()
            d = str(s.get("date") or date_str).strip()
            if u or t:
                normalized_sources.append({"title": t, "url": u, "date": d})
                if u.startswith(("http://", "https://")):
                    src_lines.append(f"- [{t}]({u}) ({d})")
                else:
                    src_lines.append(f"- {t} - `{u}` ({d})")
        elif isinstance(s, str) and s.strip():
            normalized_sources.append({"title": s.strip(), "url": s.strip(), "date": date_str})
            src_lines.append(f"- {s.strip()} ({date_str})")

    finding_lines = [f"- {str(f).strip()}" for f in (findings or []) if str(f).strip()] or [
        "- Aucun fait supplementaire fourni."
    ]
    limit_lines = [f"- {str(l).strip()}" for l in (limitations or []) if str(l).strip()] or [
        "- Verification humaine recommandee sur les sources externes."
    ]
    tag_list = [str(t).strip().lower() for t in (tags or []) if str(t).strip()]

    sep = chr(10)
    md_parts = [
        f"# {title.strip() or 'Rapport A.P.A'}",
        "",
        f"- **Date (UTC)** : {ts_iso}",
        f"- **Tags** : {', '.join(tag_list) if tag_list else 'general'}",
        "",
        "## Resume executif",
        (summary or "").strip() or "Aucun resume fourni.",
        "",
        "## Faits cles",
        *finding_lines,
        "",
        "## Sources tracees",
        *(src_lines or ["- Aucune source externe citee."]),
        "",
        "## Limites et points de vigilance",
        *limit_lines,
        "",
    ]
    md_content = sep.join(md_parts)
    digest = _sha256_text(md_content)

    tmp_md = out_path.with_suffix(".md.tmp")
    tmp_md.write_text(md_content, encoding="utf-8", newline="\n")
    tmp_md.replace(out_path)

    entry = {
        "id": digest[:12],
        "title": title.strip() or "Rapport A.P.A",
        "file": filename,
        "path": str(out_path),
        "created_at": ts_iso,
        "sha256": digest,
        "tags": tag_list,
        "sources_count": len(normalized_sources),
        "sources": normalized_sources,
    }

    index = _load_index()
    index = [e for e in index if e.get("file") != filename]
    index.append(entry)
    _save_index_atomic(index)

    return {"ok": True, "report": entry, "markdown": md_content}


def list_reports(query: str = "", limit: int = 20) -> Dict[str, Any]:
    index = _load_index()
    q = (query or "").strip().lower()
    if q:
        filtered = [
            e
            for e in index
            if q in str(e.get("title", "")).lower()
            or q in str(e.get("file", "")).lower()
            or any(q in str(t).lower() for t in (e.get("tags") or []))
        ]
    else:
        filtered = index
    filtered = list(reversed(filtered))[: max(1, min(int(limit), 100))]
    return {"ok": True, "count": len(filtered), "reports": filtered}


def read_report(file_or_id: str) -> Dict[str, Any]:
    key = (file_or_id or "").strip()
    index = _load_index()
    match = None
    for e in index:
        if key in (e.get("id"), e.get("file"), e.get("path")):
            match = e
            break
    target = Path(match["path"]) if match else (REPORTS_DIR / key)
    if not target.exists() or not target.is_file():
        return {"ok": False, "error": f"Rapport introuvable: {key}"}
    content = target.read_text(encoding="utf-8", errors="replace")
    current_hash = _sha256_text(content)
    verified = (match.get("sha256") == current_hash) if match else True
    return {
        "ok": True,
        "file": target.name,
        "path": str(target),
        "sha256": current_hash,
        "integrity_ok": verified,
        "markdown": content,
    }