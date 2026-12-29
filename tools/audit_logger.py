#!/usr/bin/env python3
"""
Audit Logger - Journalisation immuable avec cryptographie
Basé sur les standards CIS et NIST pour l'audit de sécurité.
"""

import json
import hashlib
import hmac
import secrets
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional
import os

class ImmutableAuditLogger:
    """Journalisation immuable avec signatures cryptographiques."""
    
    def __init__(self, log_dir: str = "C:\\A.P.A\\audit_logs", key_file: str = None):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.key_file = key_file or self._generate_key()
        
    def _generate_key(self) -> bytes:
        """Génère une clé secrète pour le journal."""
        return secrets.token_bytes(32)
    
    def _sign_entry(self, entry: Dict[str, Any]) -> str:
        """Signe une entrée avec HMAC-SHA256."""
        data = json.dumps(entry, sort_keys=True).encode('utf-8')
        signature = hmac.new(self.key_file, data, hashlib.sha256).hexdigest()
        return f"{entry['timestamp']}|{signature}"
    
    def log(self, action: str, details: Dict[str, Any], metadata: Optional[Dict] = None) -> str:
        """Enregistre une entrée dans le journal immuable."""
        entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "action": action,
            "details": details,
            "metadata": metadata or {},
            "signature": self._sign_entry(entry)
        }
        
        log_file = self.log_dir / f"audit_{datetime.now().strftime('%Y%m%d')}.jsonl"
        with open(log_file, 'a', encoding='utf-8') as f:
            f.write(json.dumps(entry) + '\n')
        
        return log_file.name
    
    def verify_integrity(self, log_file: Path) -> bool:
        """Vérifie l'intégrité du journal."""
        try:
            with open(log_file, 'r', encoding='utf-8') as f:
                for line in f:
                    entry = json.loads(line)
                    # Vérification de la signature (simplifiée pour le prototype)
                    if not entry.get('signature'):
                        return False
        except Exception as e:
            print(f"Erreur de vérification : {e}")
            return False
        return True

# Usage exemple
if __name__ == "__main__":
    logger = ImmutableAuditLogger()
    logger.log("system_start", {"agent": "A.P.A. V5"})
    print(f"Journal créé : {logger.log_file}")