from __future__ import annotations

import os
import shutil
import subprocess
from typing import Any, Dict, List, Tuple

TARGETS: List[Tuple[str, List[str]]] = [
    ("node", ["node", "--version"]),
    ("npm", ["npm", "--version"]),
    ("npx", ["npx", "--version"]),
    ("rustc", ["rustc", "--version"]),
    ("cargo", ["cargo", "--version"]),
    ("go", ["go", "version"]),
    ("dotnet", ["dotnet", "--version"]),
    ("java", ["java", "-version"]),
    ("javac", ["javac", "-version"]),
    ("winget", ["winget", "--version"]),
    ("git", ["git", "--version"]),
    ("python", ["python", "--version"]),
]

def _resolve_exe(name: str) -> str | None:
    exe = shutil.which(name)
    if exe:
        return exe
    if os.name == "nt":
        for ext in (".cmd", ".bat", ".exe"):
            cand = shutil.which(name + ext)
            if cand:
                return cand
    return None

def pc_check_runtimes() -> Dict[str, Any]:
    results: Dict[str, Dict[str, Any]] = {}
    installed: List[str] = []
    missing: List[str] = []
    for name, cmd in TARGETS:
        exe = _resolve_exe(name)
        if not exe:
            results[name] = {"installed": False, "path": None, "version": None}
            missing.append(name)
            continue
        use_shell = False
        run_cmd: Any = [exe] + cmd[1:]
        if os.name == "nt" and exe.lower().endswith((".cmd", ".bat")):
            run_cmd = subprocess.list2cmdline([exe] + cmd[1:])
            use_shell = True
        version = None
        ok_run = False
        try:
            proc = subprocess.run(
                run_cmd,
                capture_output=True,
                text=True,
                timeout=10,
                errors="replace",
                shell=use_shell,
            )
            raw = (proc.stdout or proc.stderr or "").strip().splitlines()
            version = raw[0][:120] if raw else None
            ok_run = (proc.returncode == 0)
        except Exception as exc:
            version = f"err:{exc}"
            ok_run = False
        results[name] = {"installed": ok_run, "path": exe, "version": version}
        if ok_run:
            installed.append(name)
        else:
            missing.append(name)
    return {"ok": True, "installed": installed, "missing": missing, "runtimes": results}