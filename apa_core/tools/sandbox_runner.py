from pathlib import Path
from apa_core import config as cfg
BASE_DIR = Path(cfg.BASE_DIR)
USER_HOME = Path.home()
"""
Sandbox Runner - Isolation virtuelle pour mutations système
Inspiration : Guard Agent-OS (2026)
"""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional


class SandboxRunner:
    """
    Exécute des actions dans un environnement isolé.
    Préserve l'état du système principal.
    """
    
    def __init__(self, sandbox_dir: Optional[Path] = None):
        """
        Initialise la sandbox.
        
        Args:
            sandbox_dir: Dossier de travail (par défaut : /tmp/apa_sandbox_*)
        """
        self.sandbox_dir = sandbox_dir or Path(tempfile.mkdtemp(prefix="apa_sandbox_"))
        print(f"[Sandbox] Initialisé sous {self.sandbox_dir}")
    
    def pre_validate(self, action: Dict[str, Any]) -> None:
        """
        Vérifie que l'action est valide avant exécution.
        
        Args:
            action: Dictionnaire contenant 'path', 'type', etc.
            
        Raises:
            PermissionError: Si le chemin n'est pas dans les racines autorisées
            ValueError: Si l'action n'est pas supportée
        """
        path = action.get('path')
        action_type = action.get('type', '')
        
        # Vérifier type-safe Path
        if not isinstance(path, Path):
            raise ValueError(f"Path doit être un Path, reçu : {type(path)}")
        
        # Vérifier racines autorisées
        allowed_roots = [BASE_DIR, USER_HOME / "Desktop", USER_HOME / "Downloads"]
        if not any(p in path.parents for p in allowed_roots):
            raise PermissionError(
                f"Chemin {path} hors des racines autorisées. "
                f"Autorisé : {[str(r) for r in allowed_roots]}"
            )
        
        # Vérifier type d'action supportée
        supported_types = ['read', 'write', 'delete', 'execute']
        if action_type not in supported_types:
            raise ValueError(f"Action '{action_type}' non supportée. "
                          f"Supporté : {supported_types}")
        
        print(f"[Sandbox] Validation préliminaire OK pour action '{action_type}'")
    
    def execute(self, action: Dict[str, Any]) -> bool:
        """
        Exécute l'action dans la sandbox.
        
        Args:
            action: Dictionnaire de l'action à exécuter
            
        Returns:
            bool: True si succès, False sinon
        """
        try:
            self.pre_validate(action)
            
            path = action.get('path')
            action_type = action.get('type', '')
            
            # Copier le fichier/chemin dans la sandbox
            sandbox_path = self.sandbox_dir / path.name
            
            if not sandbox_path.exists():
                sandbox_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, sandbox_path)
            
            print(f"[Sandbox] Exécution dans {sandbox_path}")
            
            # Exécuter selon le type d'action
            if action_type == 'read':
                content = sandbox_path.read_text(encoding='utf-8')
                return True
            
            elif action_type == 'write':
                sandbox_path.write_text(content)
                return True
            
            elif action_type == 'delete':
                sandbox_path.unlink()
                return True
            
            elif action_type == 'execute':
                # Pour les commandes système, exécuter dans la sandbox
                result = subprocess.run(
                    ['python', str(sandbox_path)],
                    capture_output=True,
                    text=True
                )
                return result.returncode == 0
            
            return True
            
        except Exception as e:
            print(f"[Sandbox] Échec : {e}")
            # Nettoyer la sandbox en cas d'échec
            self.cleanup()
            return False
    
    def cleanup(self) -> None:
        """Supprime la sandbox"""
        try:
            shutil.rmtree(self.sandbox_dir, ignore_errors=True)
            print(f"[Sandbox] Nettoyé : {self.sandbox_dir}")
        except Exception as e:
            print(f"[Sandbox] Erreur de nettoyage : {e}")


if __name__ == "__main__":
    # Test basique
    sandbox = SandboxRunner()
    action = {'path': Path('test.txt'), 'type': 'write'}
    sandbox.execute(action)
