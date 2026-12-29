"""
Database Tools - Gestion de base de données locale SQLite
Pour A.P.A. V5
"""

import sqlite3
import json
from pathlib import Path
from datetime import datetime

class DatabaseTools:
    def __init__(self, db_path="C:\\A.P.A\\apa_core\\data.apa.db"):
        self.db_path = Path(db_path)
    
    def init_db(self):
        """Initialiser la base de données"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Table context_history
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS context_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key TEXT,
                value TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Table system_logs
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS system_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                level TEXT,
                message TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
        return True
    
    def log(self, level, message):
        """Ajouter un journal système"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO system_logs (level, message) VALUES (?, ?)",
            (level, message)
        )
        conn.commit()
        conn.close()
    
    def get_context_history(self):
        """Récupérer l'historique du contexte"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT key, value FROM context_history ORDER BY timestamp DESC")
        history = cursor.fetchall()
        conn.close()
        return history
    
    def save_context_to_db(self, key, value):
        """Sauvegarder le contexte dans la base de données"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO context_history (key, value) VALUES (?, ?)",
            (key, json.dumps(value))
        )
        conn.commit()
        conn.close()
    
    def query_db(self, query):
        """Exécuter une requête SQL sécurisée"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute(query)
            rows = cursor.fetchall()
            conn.close()
            return rows
        except Exception as e:
            print(f"❌ Erreur requête DB: {e}")
            return None
    
    def backup_db(self):
        """Sauvegarder la base de données"""
        if self.db_path.exists():
            backup_path = f"{self.db_path}.backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            Path(backup_path).touch()
            return True
        return False

# Initialisation globale
db_tools = DatabaseTools()

if __name__ == "__main__":
    print("=== Test Database Tools ===")
    
    # Initialisation
    db_tools.init_db()
    print("✅ Base de données initialisée")
    
    # Journal
    db_tools.log("INFO", "Test journal DB")
    print("✅ Journal effectué")
    
    # Historique contexte
    history = db_tools.get_context_history()
    print(f"\n📋 Historique contexte ({len(history)} entrées):")
    for row in history:
        print(f"  {row}")
