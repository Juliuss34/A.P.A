"""
System Tools - Outils système avancés pour A.P.A.
Gestion des services, permissions et exécution de scripts.
"""

import subprocess
import os
import sys
from pathlib import Path
from datetime import datetime

class SystemTools:
    def __init__(self):
        self.permissions = []
    
    def check_root(self):
        """Vérifier les permissions root/administrateur"""
        try:
            result = subprocess.run(['whoami'], capture_output=True, text=True)
            return "Administrator" in result.stdout or "root" in result.stdout.lower()
        except Exception as e:
            print(f"Erreur vérification permissions: {e}")
            return False
    
    def execute_command(self, cmd, description=""):
        """Exécuter une commande système"""
        try:
            if not self.check_root():
                print("⚠️ Permissions insuffisantes pour cette opération")
                return False
            
            result = subprocess.run(
                cmd, 
                shell=True, 
                capture_output=True, 
                text=True,
                timeout=30
            )
            
            if description:
                print(f"\n📋 {description}")
                print(f"Commande: {cmd}")
                print(f"Sortie: {result.stdout}")
                if result.stderr:
                    print(f"Erreurs: {result.stderr}")
            
            return result.returncode == 0
            
        except subprocess.TimeoutExpired:
            print("⏱️ Commande expirée")
            return False
        except Exception as e:
            print(f"❌ Erreur exécution: {e}")
            return False
    
    def start_service(self, service_name):
        """Démarrer un service Windows"""
        cmd = f'sc start {service_name}'
        return self.execute_command(cmd, f"Démarrage du service: {service_name}")
    
    def stop_service(self, service_name):
        """Arrêter un service Windows"""
        cmd = f'sc stop {service_name}'
        return self.execute_command(cmd, f"Arrêt du service: {service_name}")
    
    def check_disk_space(self):
        """Vérifier l'espace disque disponible"""
        try:
            result = subprocess.run(['wmic', 'logicaldisk', 'get', 'capacity,freespace'], 
                                  capture_output=True, text=True)
            return result.returncode == 0
        except Exception as e:
            print(f"Erreur vérification disque: {e}")
            return False
    
    def list_processes(self):
        """Lister les processus en cours"""
        cmd = 'tasklist /FI "STATUS eq RUNNING"'
        return self.execute_command(cmd, "Liste des processus")
    
    def get_system_info(self):
        """Récupérer les informations système"""
        info = {
            "hostname": os.uname().nodename,
            "python_version": sys.version,
            "timestamp": datetime.now().isoformat()
        }
        return info
    
    def backup_config(self, config_path):
        """Sauvegarder une configuration"""
        if Path(config_path).exists():
            backup_path = f"{config_path}.backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            subprocess.run(f'copy /b {config_path} {backup_path}', shell=True)
            return True
        return False

# Initialisation globale
sys_tools = SystemTools()

if __name__ == "__main__":
    print("=== Test System Tools ===")
    
    # Vérification permissions
    has_root = sys_tools.check_root()
    print(f"Permissions root: {'✅' if has_root else '❌'}")
    
    # Info système
    info = sys_tools.get_system_info()
    print(f"\n📊 Informations système:")
    for k, v in info.items():
        print(f"  {k}: {v}")
    
    # Espace disque
    if sys_tools.check_disk_space():
        print("✅ Disque disponible")
    else:
        print("❌ Erreur vérification disque")
    
    # Liste processus (limité pour éviter trop de sortie)
    print("\n🔄 Processus en cours:")
    sys_tools.execute_command('tasklist /FI "STATUS eq RUNNING" /FO TABLE', "Processus actifs")
