# Changelog

All notable changes to **A.P.A** are documented in this file.

## [1.1.0] - 2026-12-29

### Added
- Derived local Ollama model `apa-ctx:fr` via `Modelfile.apa-ctx-fr` (`num_ctx: 8192`, French system identity, `thinking: false` support).

### Changed
- `config/config.yaml`: switched active model target to `apa-ctx:fr`.
- `apa_ui/apa_bridge.py`:
  - Dynamic streaming mode: streaming enabled without `tools` (`think: false`), synchronous mode preserved with `tools` to keep `tool_calls` intact.
  - Default timeout raised to `300s` (`APA_MAX_CHAT_TIMEOUT` default `600s`).

### Fixed
- Replaced false `"Fin de session"` fallback on empty Ollama replies with a no-tools retry and an explicit error message.
- Aligned repository tags to a linear `v1.1` release (removed erroneous `v1.2` tag locally and on `origin`).

### Maintenance
- Archived test session transcripts in `.apa_state/archives/test_conv_*.jsonl` and reset `.apa_state/conversation_history.jsonl`.

### Known Issues
- `APA_FORCE_TOOL_RETRY_V4` (`apa_ui/apa_bridge.py`) can still trigger `tool_list` / `runtime_capabilities` loops on short prompts, adding latency.