#!/usr/bin/env python3
"""Local Executor - Exécute des scripts locaux avec validation sandbox"""

import sys
from pathlib import Path
from typing import List, Optional

# Import config
try:
    from apa_core import config as cfg
except ImportError:
    print("⚠️ Config APA non chargée")
    sys.exit(1)

def execute_script(path: str, args: Optional[List[str]] = None) -> bool:
    """Exécute un script Python local avec validation sandbox"""
    
    # Validation chemin (sandbox)
    script_path = Path(path).resolve()
    
    blocked_prefixes = [
        Path(r"C:\Windows").resolve(),
        Path(r"C:\Program Files").resolve(),
        Path(r"C:\Users\juliu").resolve(),  # Zone utilisateur bloquée
    ]
    
    for prefix in blocked_prefixes:
        if script_path.startswith(prefix):
            print(f"❌ Refusé : chemin dans zone bloquée {prefix}")
            return False
    
    # Exécution du script
    try:
        import subprocess
        cmd = [sys.executable, str(script_path)] + (args or [])
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        
        if result.returncode == 0:
            print(f"✅ Exécution réussie : {path}")
            return True
        else:
            print(f"❌ Erreur d'exécution (rc={result.returncode})")
            print(result.stderr)
            return False
            
    except Exception as e:
        print(f"❌ Exception : {e}")
        return False

if __name__ == "__main__":
    if len(sys.argv) > 1:
        success = execute_script(sys.argv[1], sys.argv[2:])
        sys.exit(0 if success else 1)
    else:
        print("Usage: python local_executor.py <script_path> [args...]")
