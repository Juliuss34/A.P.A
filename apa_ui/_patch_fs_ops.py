import re
from pathlib import Path

p = Path(r"C:\A.P.A\apa_core\tools\fs_ops.py")
text = p.read_text(encoding="utf-8")

pattern = re.compile(
    r"(def _resolve_any\(raw: str\) -> Optional\[Path\]:\r?\n"
    r".*?"
    r"    if not p\.is_absolute\(\):\r?\n"
    r"        p = cfg\.BASE_DIR / p\r?\n"
    r"    return p\.resolve\(\))",
    re.DOTALL,
)

replacement = (
    "def _resolve_any(raw: str) -> Optional[Path]:\n"
    "    s = str(raw or \"\").strip().strip('\"').strip(\"'\")\n"
    "    if not s:\n"
    "        return None\n"
    "    p = Path(os.path.expandvars(os.path.expanduser(s)))\n"
    "    if not p.is_absolute():\n"
    "        for base in (cfg.BASE_DIR, cfg.BASE_DIR / \"apa_core\", cfg.BASE_DIR / \"apa_ui\"):\n"
    "            cand = (base / p).resolve()\n"
    "            if cand.exists():\n"
    "                return cand\n"
    "        p = cfg.BASE_DIR / p\n"
    "    return p.resolve()"
)

new_text, count = pattern.subn(replacement, text, count=1)
if count != 1:
    raise SystemExit(f"Bloc _resolve_any non trouvé (count={count})")

p.write_text(new_text.replace("\r\n", "\n"), encoding="utf-8")
print("Patch _resolve_any OK")
