# Changelog

## [1.1.0] - 2026-12-29

### Modifié
- Modèle dérivé `apa-ctx:fr` via `Modelfile.apa-ctx-fr` (`num_ctx: 8192`, identité FR, `thinking: false`) et `config/config.yaml` aligné.
- `apa_ui/apa_bridge.py` : streaming dynamique (désactivé avec `tools`, actif hors `tools`), `think: false` en streaming, timeout par défaut à 300 s, fallback sans `tools` et message d'erreur explicite à la place du faux retour de fin de session.

### Nettoyage
- Archivage des traces de test dans `.apa_state/archives/test_conv_*.jsonl` et remise à zéro de `.apa_state/conversation_history.jsonl`.