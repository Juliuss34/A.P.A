# Backlog Capacités A.P.A - Version Simplifiée

## 📋 Notes (7 actives)
- [validé] `propose_note_update` : Backup auto + validation O/N
- [à vérifier] `consolidate_notes` pour aperçu global
- Redondance : `apprentissages.md` et `profil-et-contexte.md` se chevauchent

## 🔍 Recherche & Scan
- [validé] `search_memory` : Notes + archives + sessions locales
- [validé] `scan_useful_dirs` : Desktop, Downloads, Documents, C:\A.P.A, OneDrive
- [à vérifier] Web search (`web_search_digest`) : lecture seule

## 🔐 Sécurité & OAuth
- [à vérifier] OAuth Google : Absent (google_credentials_present: false)
- Accès web/Gmail : lecture seule uniquement
- [priorité] Implémenter profils isolés multi-utilisateurs

## 📊 Code (`apa_agent.py` - 1021 lignes)
- [validé] `inspect_code_file` : Lecture par tranches
- [à vérifier] Patch via `propose_code_patch` : respect PROTECTED_SECURITY_SYMBOLS
- Problème : doublons dans `get_useful_roots()` (lignes 81-99)

## 🎯 Priorités d'action
1. Activer OAuth Google pour authentification multi-utilisateurs
2. Implémenter séparation profils isolés (pas de renommage/sous-dossiers)
3. Réviser onboarding multi-utilisateurs (session 2026-12-22)
4. Gérer backlog capacités partagé

---
*Généré A.P.A le 2026-12-22*

- **[2026-12-22 08:15 | default]** 2026-12-22 08:30 - Recherche Wikipedia IA : synthèse structurée (définition, domaines, applications, enjeux éthiques, perspectives). Réorganisation notes : dossier wiki/ non supporté nativement par create_note, solution temporaire : fichier direct dans notes/. Validation humaine requise pour toute modification.

- **[2026-12-22 14:22 | default]** Ajouter un module de détection automatique des doublons de fichiers dans notes/ via analyse heuristique du contenu et du contexte, avec option d'archivage intelligent et suppression conditionnelle après validation humaine.

- **[2026-12-22 15:43 | default]** Scanner complet du PC Windows C:\ - Besoin d'outils Python avec permissions root/administrateur pour parcourir tout le disque, pas seulement C:\A.P.A. Solutions candidates: disk-scanner (GitHub), DiskInspector, ou implémentation custom avec os.walk + win32file pour NTFS permissions.
