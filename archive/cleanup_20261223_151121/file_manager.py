#!/usr/bin/env python3
"""File Manager - Gestion locale des fichiers avec sandbox"""

import sys
from pathlib import Path
from typing import Optional, List

def read_file(path: str, max_chars: int = 10000) -> Optional[str]:
    """Lit un fichier texte"""
    try:
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
            if len(content) > max_chars:
                content = content[:max_chars] + "..."
            return content
    except Exception as e:
        print(f"❌ Erreur lecture : {e}")
        return None

def write_file(path: str, content: str, mode: str = 'overwrite') -> bool:
    """Écrit un fichier texte"""
    try:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"✅ Écriture réussie : {path}")
        return True
    except Exception as e:
        print(f"❌ Erreur écriture : {e}")
        return False

def list_dir(path: str) -> List[str]:
    """Liste les fichiers d'un dossier"""
    try:
        files = Path(path).iterdir()
        return [str(f) for f in files]
    except Exception as e:
        print(f"❌ Erreur listing : {e}")
        return []

if __name__ == "__main__":
    if len(sys.argv) > 1:
        cmd = sys.argv[1]
        
        if cmd == 'read' and len(sys.argv) > 2:
            print(read_file(sys.argv[2]))
        elif cmd == 'write' and len(sys.argv) > 3:
            content = sys.argv[2]
            write_file(sys.argv[1], content)
        elif cmd == 'list' and len(sys.argv) > 2:
            print(list_dir(sys.argv[1]))
        else:
            print("Usage: python file_manager.py <cmd> [args]")
            print("Commands: read <path>, write <path> <content>, list <path>")
    else:
        print("File Manager - Gestion locale des fichiers")
        print("=" * 40)
        print("Commandes:")
        print("  read <path>              - Lire un fichier")
        print("  write <path> <content>   - Écrire un fichier")
        print("  list <path>              - Lister un dossier")
