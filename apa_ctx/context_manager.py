"""
Context Manager - Persistance des données entre sessions A.P.A.
Gère le stockage et récupération du contexte utilisateur.
"""

import json
import os
from datetime import datetime
from pathlib import Path

class ContextManager:
    def __init__(self, storage_path="C:\\A.P.A\\apa_ctx\\context.json"):
        self.storage_path = Path(storage_path)
        self.data = {}
        
    def load(self):
        """Charger le contexte depuis le fichier"""
        if self.storage_path.exists():
            try:
                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    self.data = json.load(f)
                return True
            except Exception as e:
                print(f"Erreur chargement contexte: {e}")
                return False
        else:
            return False
    
    def save(self):
        """Sauvegarder le contexte dans le fichier"""
        try:
            with open(self.storage_path, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, indent=2)
            return True
        except Exception as e:
            print(f"Erreur sauvegarde contexte: {e}")
            return False
    
    def set(self, key, value):
        """Enregistrer une donnée dans le contexte"""
        self.data[key] = value
        self.save()
    
    def get(self, key, default=None):
        """Récupérer une donnée du contexte"""
        return self.data.get(key, default)
    
    def clear(self):
        """Vider le contexte"""
        self.data.clear()
        self.save()

# Initialisation globale
ctx = ContextManager()

def get_context():
    """Récupérer tout le contexte"""
    return ctx.data

def set_context(key, value):
    """Enregistrer une donnée dans le contexte"""
    ctx.set(key, value)

def save_context():
    """Sauvegarder le contexte"""
    ctx.save()

if __name__ == "__main__":
    # Test de la persistance
    print("=== Test Context Manager ===")
    set_context("user_id", "APAV5_USER_001")
    set_context("last_session", datetime.now().isoformat())
    set_context("secret_code", "ORION-77")
    
    # Vérification
    loaded = get_context()
    print(f"Contexte chargé: {loaded}")
    
    # Sauvegarde manuelle
    save_context()
    print("Sauvegarde effectuée")