"""
A.P.A. Agent - Agent IA Autonome Principal V5
Intègre la persistance de contexte, les outils système et réseau
"""

import sys
import json
from pathlib import Path
from datetime import datetime
import time

# Chargement des modules
sys.path.insert(0, str(Path(__file__).parent))
from context_manager import ContextManager, get_context, set_context, save_context
from system_tools import SystemTools
from db_tools import DatabaseTools
from network_tools import NetworkTools

class APAAgent:
    def __init__(self):
        self.ctx = ContextManager()
        self.tools = SystemTools()
        self.db_tools = DatabaseTools()
        self.network_tools = NetworkTools()
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        
    def initialize(self):
        """Initialisation de l'agent"""
        print(f"\n{'='*50}")
        print("🤖 A.P.A. Agent V5 - Initialisation")
        print(f"{'='*50}")
        
        # Charger le contexte précédent
        if self.ctx.load():
            print("✅ Contexte chargé depuis session précédente")
            
            # Récupérer les codes secrets mémorisés
            secret_code = self.ctx.get('secret_code')
            last_keyword = self.ctx.get('last_keyword')
            
            if secret_code:
                print(f"🔐 Code secret précédent: {secret_code}")
            
            if last_keyword:
                print(f"🔑 Dernier mot-clé mémorisé: {last_keyword}")
        else:
            print("⚠️ Nouveau contexte - initialisation")
        
        # Initialiser la base de données
        self.db_tools.init_db()
        print("✅ Base de données initialisée")
        
        # Sauvegarder l'initialisation
        set_context('agent_initialized', True)
        set_context('session_id', self.session_id)
        save_context()
        
    def run_autonomous_task(self, task_type):
        """Exécuter une tâche autonome"""
        print(f"\n🎯 Tâche autonome: {task_type}")
        
        if task_type == "system_check":
            # Vérification système complète
            has_root = self.tools.check_root()
            disk_ok = self.tools.check_disk_space()
            
            result = {
                "permissions": has_root,
                "disk_space": disk_ok,
                "timestamp": datetime.now().isoformat()
            }
            
            # Sauvegarder dans le contexte ET la base de données
            set_context('last_system_check', result)
            save_context()
            self.db_tools.save_context_to_db('last_system_check', result)
            
            return result
            
        elif task_type == "backup_config":
            # Sauvegarde configuration
            config_backup = self.tools.backup_config("apa_core\\config.json")
            set_context('last_backup', datetime.now().isoformat())
            save_context()
            self.db_tools.save_context_to_db('last_backup', datetime.now().isoformat())
            
            return {"success": config_backup}
            
        elif task_type == "network_check":
            # Vérification réseau
            ip = self.network_tools.get_local_ip()
            info = self.network_tools.get_network_info()
            
            result = {
                "local_ip": ip,
                "hostname": info["hostname"],
                "timestamp": datetime.now().isoformat()
            }
            
            set_context('last_network_check', result)
            save_context()
            self.db_tools.save_context_to_db('last_network_check', result)
            
            return result
            
        else:
            print(f"❌ Tâche non reconnue: {task_type}")
            return None
    
    def get_status(self):
        """Récupérer le statut de l'agent"""
        status = {
            "session_id": self.session_id,
            "initialized": self.ctx.get('agent_initialized'),
            "context_loaded": self.ctx.load(),
            "last_backup": self.ctx.get('last_backup'),
            "last_check": self.ctx.get('last_system_check'),
            "last_network_check": self.ctx.get('last_network_check')
        }
        
        # Sauvegarder le statut
        set_context('agent_status', status)
        save_context()
        self.db_tools.save_context_to_db('agent_status', status)
        
        return status
    
    def print_status(self):
        """Afficher le statut de l'agent"""
        status = self.get_status()
        
        print(f"\n{'='*50}")
        print("📊 STATUT A.P.A. V5")
        print(f"{'='*50}")
        print(f"Session ID: {status['session_id']}")
        print(f"Initialisé: {'✅' if status['initialized'] else '❌'}")
        print(f"Contexte chargé: {'✅' if status['context_loaded'] else '❌'}")
        
        if status['last_backup']:
            print(f"Dernière sauvegarde: {status['last_backup']}")
        
        if status['last_check']:
            check = status['last_check']
            print(f"Permissions root: {'✅' if check['permissions'] else '❌'}")
            print(f"Espace disque: {'✅' if check['disk_space'] else '❌'}")
        
        if status['last_network_check']:
            net = status['last_network_check']
            print(f"Adresse IP locale: {net.get('local_ip', 'N/A')}")
            print(f"Hôte: {net.get('hostname', 'N/A')}")
    
    def main_loop(self):
        """Boucle principale de l'agent"""
        self.initialize()
        self.print_status()
        
        while True:
            try:
                # Vérification automatique toutes les 5 minutes
                if datetime.now().isoformat() != self.ctx.get('last_check', {}).get('timestamp'):
                    task = self.run_autonomous_task("system_check")
                    if task:
                        print(f"✅ Vérification système effectuée à {datetime.now().isoformat()}")
                
                # Sauvegarde automatique du contexte
                save_context()
                self.db_tools.backup_db()
                
                # Pause pour éviter la surcharge CPU
                import time
                time.sleep(300)  # 5 minutes
                
            except KeyboardInterrupt:
                print("\n👋 Arrêt demandé par l'utilisateur")
                break
            except Exception as e:
                print(f"❌ Erreur dans la boucle principale: {e}")
                # Log de l'erreur
                self.db_tools.log("ERROR", str(e))

# Exécution de l'agent
if __name__ == "__main__":
    agent = APAAgent()
    agent.main_loop()
