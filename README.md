# A.P.A - Assistant Personnel Automatise

> Statut : developpement actif (`v1.1` acquis, en preparation de `V2`). Voir [DISCLAIMER.md](DISCLAIMER.md) et [MENTIONS_LEGALES.md](MENTIONS_LEGALES.md).

## Installation
1. Installer Python 3.11+ et **Ollama** (`http://127.0.0.1:11434`).
2. Installer les dependances : `python -m pip install -r requirements.txt`
3. Creer le modele local : `ollama create apa-ctx:fr -f .\Modelfile.apa-ctx-fr`
4. Verifier `config/config.yaml` (`num_ctx: 8192`, `thinking: false`, timeout `300s`).

## Utilisation
- Lancer l'interface : `python .\apa_ui\apa_desktop.py`
- Verifier la compilation : `python -m py_compile .\apa_ui\apa_bridge.py .\apa_ui\apa_desktop.py`
- Suite : garder `safe_mode` actif sur les tests, verifier `.apa_state/` avant purge, puis passer au chantier `V2`.
