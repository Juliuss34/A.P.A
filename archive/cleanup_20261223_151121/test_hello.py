#!/usr/bin/env python3
"""Test outil custom - Premier pas vers l'autonomie locale"""

def hello(name: str = "Apa V5") -> str:
    """Salutation simple pour tester le chargement d'outils custom"""
    return f"Bonjour {name} ! Système prêt."

if __name__ == "__main__":
    print(hello())