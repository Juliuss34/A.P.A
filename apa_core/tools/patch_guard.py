from __future__ import annotations

import argparse
import ast
import json
import os
import py_compile
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional, Tuple

BASE_DIR = Path(r"C:\A.P.A").resolve()
BAK_DIR = (BASE_DIR / "apa_ui" / "_bak_archive").resolve()

ALLOWED_ROOTS = (
    (BASE_DIR / "apa_core" / "tools").resolve(),
    (BASE_DIR / "apa_core").resolve(),
    (BASE_DIR / "apa_ui").resolve(),
)

DENIED_FILES = {
    (BASE_DIR / "apa_core" / "config.py").resolve(),
    (BASE_DIR / "apa_ui" / "apa_bridge.py").resolve(),
}


def is_whitelisted(target: Path, extra_allow: Iterable[Path] = ()) -> Tuple[bool, str]:
    resolved = target.resolve()
    if resolved in DENIED_FILES:
        return False, f"fichier protégé par whitelist: {resolved}"
    roots = list(ALLOWED_ROOTS) + [p.resolve() for p in extra_allow]
    if not any(resolved == r or r in resolved.parents for r in roots):
        return False, f"hors périmètre autorisé: {resolved}"
    if resolved.suffix.lower() != ".py":
        return False, f"extension non autorisée: {resolved.suffix}"
    return True, "ok"


def backup_file(target: Path) -> Path:
    BAK_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = BAK_DIR / f"{target.stem}_{stamp}{target.suffix}.bak"
    shutil.copy2(target, dst)
    return dst


def validate_python_source(source: str, filename: str) -> Tuple[bool, str]:
    if not source.strip():
        return False, "contenu vide (troncature interdite)"
    try:
        ast.parse(source, filename=filename)
    except SyntaxError as exc:
        return False, f"erreur AST: {exc}"
    return True, "ok"


def apply_guarded_patch(
    target_raw: str,
    new_source: str,
    min_ratio: float = 0.35,
    allow_protected: bool = False,
) -> dict:
    target = Path(target_raw)
    if not target.is_absolute():
        target = (BASE_DIR / target).resolve()
    else:
        target = target.resolve()

    if not target.exists() or not target.is_file():
        return {"ok": False, "reason": f"cible introuvable: {target}"}

    ok, reason = is_whitelisted(target)
    if not ok and not (allow_protected and target.suffix.lower() == ".py"):
        return {"ok": False, "reason": reason}

    old_size = target.stat().st_size
    new_bytes = new_source.encode("utf-8")
    if old_size > 0 and len(new_bytes) < int(old_size * min_ratio):
        return {
            "ok": False,
            "reason": f"baisse de taille suspecte ({len(new_bytes)} < {min_ratio:.0%} de {old_size} octets)",
        }

    ok_ast, reason_ast = validate_python_source(new_source, str(target))
    if not ok_ast:
        return {"ok": False, "reason": reason_ast}

    bak_path = backup_file(target)

    # Écriture atomique UTF-8 sans BOM
    fd, tmp_name = tempfile.mkstemp(prefix=".pg_", suffix=".py", dir=str(target.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(new_source)
        py_compile.compile(str(tmp_path), doraise=True)
        os.replace(str(tmp_path), str(target))
        py_compile.compile(str(target), doraise=True)
    except Exception as exc:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        shutil.copy2(bak_path, target)
        return {"ok": False, "reason": f"rollback effectué: {exc}", "backup": str(bak_path)}

    return {
        "ok": True,
        "target": str(target),
        "backup": str(bak_path),
        "old_size": old_size,
        "new_size": target.stat().st_size,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Garde-fou d'auto-patch A.P.A")
    parser.add_argument("--target", required=True, help="Fichier cible (.py)")
    parser.add_argument("--source-file", required=True, help="Nouveau contenu .py")
    parser.add_argument("--min-ratio", type=float, default=0.35)
    parser.add_argument("--allow-protected", action="store_true")
    args = parser.parse_args()

    new_source = Path(args.source_file).read_text(encoding="utf-8")
    res = apply_guarded_patch(
        args.target,
        new_source,
        min_ratio=args.min_ratio,
        allow_protected=args.allow_protected,
    )
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())