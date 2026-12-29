from pathlib import Path
from typing import List, Optional

from pathlib import Path
from typing import List, Optional

"""
Path Validator - Validation type-safe des chemins
Inspiration : Guard Agent-OS (2026)
"""

from pathlib import Path
from typing import List, Set


class PathValidator:
    """
    Valide les chemins selon une architecture Zero-Trust.
    Empêche l'accès aux zones sensibles.
    """
    
    # Racines autorisées par défaut
    DEFAULT_ALLOWED_ROOTS = [
        r"C:\A.P.A",
        Path.home() / "Desktop",
        Path.home() / "Downloads",
        Path.home() / "Documents",
        Path.home() / "OneDrive",
    ]
    
    # Zones interdites (système, programme)
    FORBIDDEN_ROOTS = [
        r"C:\Windows",
        r"C:\Program Files",
        r"C:\Program Files (x86)",
        r"C:\Users",
        r"C:\$RECYCLE.BIN",
    ]
    
    def __init__(self, allowed_roots: Optional[List[Path]] = None):
        """
        Initialise le validateur.
        
        Args:
            allowed_roots: Racines autorisées (par défaut : DEFAULT_ALLOWED_ROOTS)
        """
        self.allowed_roots = set(allowed_roots or [Path(r) for r in self.DEFAULT_ALLOWED_ROOTS])
        self.forbidden_roots = set(Path(r) for r in self.FORBIDDEN_ROOTS)
    
    def is_within_allowed_roots(self, path: Path) -> bool:
        """
        Vérifie si le chemin est dans une racine autorisée.
        
        Args:
            path: Chemin à valider
            
        Returns:
            bool: True si autorisé, False sinon
        """
        # Vérifier si le chemin commence par une racine autorisée
        for root in self.allowed_roots:
            if path.resolve().startswith(root.resolve()):
                return True
        
        # Vérifier si le chemin est dans une zone interdite
        for forbidden in self.forbidden_roots:
            if path.resolve().startswith(forbidden.resolve()):
                raise PermissionError(
                    f"Accès interdit : {path} (dans zone interdite)"
                )
        
        return False
    
    def is_within_forbidden_roots(self, path: Path) -> bool:
        """
        Vérifie si le chemin est dans une zone interdite.
        
        Args:
            path: Chemin à valider
            
        Returns:
            bool: True si interdit, False sinon
        """
        for forbidden in self.forbidden_roots:
            if path.resolve().startswith(forbidden.resolve()):
                return True
        return False
    
    def validate_path(self, path: Path) -> None:
        """
        Valide un chemin complet.
        
        Args:
            path: Chemin à valider
            
        Raises:
            PermissionError: Si le chemin est interdit
        """
        if not self.is_within_allowed_roots(path):
            raise PermissionError(
                f"Chemin hors des racines autorisées : {path}"
            )
        
        if self.is_within_forbidden_roots(path):
            raise PermissionError(
                f"Accès interdit : {path} (zone interdite)"
            )


if __name__ == "__main__":
    # Test basique
    validator = PathValidator()
    
    test_paths = [
        Path("C:\\A.P.A\\notes"),
        Path("C:\\Users\\default\\Desktop"),
        Path("C:\\Windows\\System32"),
        Path("C:\\Program Files\\Python"),
    ]
    
    for p in test_paths:
        try:
            validator.validate_path(p)
            print(f"OK : {p}")
        except PermissionError as e:
            print(f"INTERDIT : {p} - {e}")
