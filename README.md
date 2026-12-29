# A.P.A - Autonomous Personal Agents

Statut : developpement actif (v1.1 de reference, en preparation de V2). Voir DISCLAIMER.md et MENTIONS_LEGALES.md.

## Installation rapide (test local)

Prerequis : Git, Python 3.11+ et Ollama.

```powershell
git clone https://github.com/Juliuss34/A.P.A.git C:\A.P.A
Set-Location C:\A.P.A
python -m pip install -r requirements.txt
ollama create apa-ctx:latest -f .\Modelfile.apa-ctx-fr
```

## Utilisation

```powershell
python .\apa_ui\apa_desktop.py
```
