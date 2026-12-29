# A.P.A - Assistant Personnel Automatise

> Statut : developpement actif (`v1.1` de reference, en preparation de `V2`). Voir [DISCLAIMER.md](DISCLAIMER.md) et [MENTIONS_LEGALES.md](MENTIONS_LEGALES.md).

## Installation rapide (test local)
1. Installer **Python 3.11+** et **Ollama** (`[http://127.0.0.1:11434](http://127.0.0.1:11434)`).
2. Cloner le depot et installer les dependances :
   `git clone <URL_DU_DEPOT> && cd A.P.A && python -m pip install -r requirements.txt`
3. Creer le modele local si le `Modelfile` est present :
   `ollama create apa-ctx:fr -f .\Modelfile.apa-ctx-fr`
4. Verifier `config/config.yaml` (ou `config/config.json` selon votre branche).

> Note sur `install_apa_v5.ps1` : script experimental/historique non valide pour un onboarding public (chemins en dur et remplacement de stubs). Evitez de l'executer directement sur un clone de test.

## Utilisation
- Lancer l'interface : `python .\apa_ui\apa_desktop.py`
- Verifier la syntaxe : `python -m py_compile .\apa_ui\apa_bridge.py .\apa_ui\apa_desktop.py`
