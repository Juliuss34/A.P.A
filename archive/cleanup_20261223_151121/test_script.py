#!/usr/bin/env python3
"""Test script - Validation de base pour l'autonomie locale"""

import sys
from pathlib import Path

def main():
    print("🧪 Test script local APA V5")
    print("=" * 40)
    
    # Test 1: Vérification du système
    try:
        from apa_core import config as cfg
        print(f"✅ Config chargée : base_dir={cfg.BASE_DIR}")
    except Exception as e:
        print(f"❌ Erreur config : {e}")
        return False
    
    # Test 2: Manipulation fichiers
    test_file = Path("C:\A.P.A\test_output.txt")
    try:
        with open(test_file, 'w') as f:
            f.write("Test APA V5 - Système autonome local\n")
        print(f"✅ Écriture fichier : {test_file}")
    except Exception as e:
        print(f"❌ Erreur écriture : {e}")
        return False
    
    # Test 3: Validation sandbox
    blocked_paths = [
        "C:\\Windows",
        "C:\\Program Files",
    ]
    
    test_script_path = Path("C:\A.P.A\tools\test_script.py").resolve()
    is_blocked = any(test_script_path.startswith(Path(p).resolve()) for p in blocked_paths)
    
    if not is_blocked:
        print(f"✅ Script dans zone autorisée : {test_script_path}")
    else:
        print(f"❌ Script bloqué par sandbox")
        return False
    
    print("=" * 40)
    print("🎉 Tous les tests réussis ! Système prêt.")
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
