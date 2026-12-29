# A.P.A - Assistant Personnel Automatise

Statut : developpement actif (v1.1 de reference, en preparation de V2). Voir DISCLAIMER.md et MENTIONS_LEGALES.md.

## Installation rapide (test local)
1. Installer Python 3.11+ et Ollama ([http://127.0.0.1:11434](http://127.0.0.1:11434)).
2. Cloner le depot dans C:\A.P.A : git clone [https://github.com/Juliuss34/A.P.A.git](https://github.com/Juliuss34/A.P.A.git) C:\A.P.A
3. Aller dans le dossier : Set-Location C:\A.P.A
4. Installer les dependances : python -m pip install -r requirements.txt
5. Creer le modele local : ollama create apa-ctx:latest -f .\Modelfile.apa-ctx-fr
6. Verifier config/config.json (et config/config.yaml si present).

Note : le script historique install_apa_v5.ps1 est archive dans archive/ ; ne l'executez pas sur un clone de test.

## Utilisation
- Lancer l'interface : python .\apa_ui\apa_desktop.py
- Verifier la syntaxe : python -m py_compile .\apa_ui\apa_bridge.py .\apa_ui\apa_desktop.py
