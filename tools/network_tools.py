"""
Network Tools - Outils réseau pour A.P.A. V5
Gestion IP, ping, ports, etc.
"""

import socket
import subprocess
from pathlib import Path
from datetime import datetime

class NetworkTools:
    def __init__(self):
        self.ip_address = None
    
    def get_local_ip(self):
        """Récupérer l'adresse IP locale"""
        try:
            result = subprocess.run(['ipconfig', '/all'], 
                                  capture_output=True, text=True)
            lines = result.stdout.split('\n')
            for line in lines:
                if 'IPv4 Address' in line:
                    self.ip_address = line.split(':')[1].strip()
                    return self.ip_address
        except Exception as e:
            print(f"Erreur récupération IP: {e}")
        return None
    
    def ping_host(self, host, count=3):
        """Envoyer un ping à une adresse"""
        try:
            result = subprocess.run(['ping', '-n', str(count), host], 
                                  capture_output=True, text=True)
            if 'timed out' in result.stdout.lower():
                return False
            else:
                return True
        except Exception as e:
            print(f"Erreur ping: {e}")
            return False
    
    def check_port(self, port):
        """Vérifier si un port est ouvert"""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1)
            result = sock.connect_ex(('127.0.0.1', port))
            sock.close()
            return result == 0
        except Exception as e:
            print(f"Erreur vérification port: {e}")
            return False
    
    def scan_ports(self, host, start_port=21, end_port=445):
        """Scanner un intervalle de ports"""
        open_ports = []
        for port in range(start_port, end_port + 1):
            if self.check_port(port):
                open_ports.append(port)
        return open_ports
    
    def get_network_info(self):
        """Récupérer les informations réseau"""
        info = {
            "local_ip": self.get_local_ip(),
            "hostname": socket.gethostname(),
            "timestamp": datetime.now().isoformat()
        }
        return info
    
    def check_firewall_status(self):
        """Vérifier le statut du pare-feu Windows"""
        try:
            result = subprocess.run(['netsh', 'firewall', 'show'], 
                                  capture_output=True, text=True)
            if 'Enabled' in result.stdout:
                return True
            else:
                return False
        except Exception as e:
            print(f"Erreur firewall: {e}")
            return None
    
    def get_connected_users(self):
        """Lister les utilisateurs connectés"""
        try:
            result = subprocess.run(['whoami /all'], 
                                  capture_output=True, text=True)
            users = []
            for line in result.stdout.split('\n'):
                if 'Logon' in line or 'Logged on' in line:
                    users.append(line.strip())
            return users
        except Exception as e:
            print(f"Erreur utilisateurs: {e}")
            return None

# Initialisation globale
network_tools = NetworkTools()

if __name__ == "__main__":
    print("=== Test Network Tools ===")
    
    # Info réseau
    info = network_tools.get_network_info()
    print(f"\n🌐 Informations réseau:")
    for k, v in info.items():
        print(f"  {k}: {v}")
    
    # IP locale
    ip = network_tools.get_local_ip()
    if ip:
        print(f"\n📍 Adresse IP locale: {ip}")
    
    # Ping test (localhost)
    if network_tools.ping_host('127.0.0.1', count=3):
        print("✅ Ping localhost réussi")
    else:
        print("❌ Ping localhost échoué")
    
    # Scan ports (limité pour éviter trop de sortie)
    open_ports = network_tools.scan_ports('localhost', 21, 445)
    if open_ports:
        print(f"\n🔍 Ports ouverts sur localhost: {open_ports}")
    else:
        print("🔍 Aucun port ouvert détecté")
