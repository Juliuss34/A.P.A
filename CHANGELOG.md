# Changelog

## [1.2.0] - 2026-12-29

### Ajouté
- Modèle dérivé `apa-ctx:fr` via `Modelfile.apa-ctx-fr` (`num_ctx: 8192`, identité système FR, support `thinking: false`).

### Modifié
- `config/config.yaml` : migration du modèle actif vers `apa-ctx:fr`.
- `apa_ui/apa_bridge.py` :
  - Streaming activé pour les appels hors outils (`stream: true`, `think: false`) et mode synchrone conservé avec `tools` pour préserver la structure des appels d'outils.
  - Timeout par défaut relevé à 300 s (`APA_MAX_CHAT_TIMEOUT` par défaut à 600 s).
  - Remplacement du faux retour `"Fin de session..."` en cas de réponse vide par un fallback sans `tools` puis un message d'erreur explicite.

### Nettoyage / Ops
- Archivage des traces de test dans `.apa_state/archives/test_conv_*.jsonl` et remise à zéro de `.apa_state/conversation_history.jsonl`.

### Connu / Prochain chantier
- `APA_FORCE_TOOL_RETRY_V4` déclenche encore `tool_list` / `runtime_capabilities` sur certains messages courts, ajoutant de la latence.
