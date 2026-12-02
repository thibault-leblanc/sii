# Journaux de déploiement (`documentation/journaux_deploiement/`)

Sorties d'`ansible-playbook` conservées comme preuves, archivées ici plutôt que sur la plateforme (décision de
l'administrateur, 2026-12-02). Copies à l'identique (empreintes SHA-256 vérifiées) ; non modifiées.

| Fichier | Date (UTC) | Contenu | Journal d'exploitation |
|---|---|---|---|
| `deploiement-agent-1.1.0.log` | 2026-12-02 21:17–21:24 | Agent HA 1.1.0 : passif, bascule, retour au nominal en échec (défaut d'arrêt de l'agent) | Incident de 21:21:19 |
| `deploiement-agent-1.1.1.log` | 2026-12-02 21:34–21:38 | Agent HA 1.1.1 : déploiement complet, recette acquise | 21:34:30 |

Les noms des nœuds apparaissent parfois comme `$REDACTED$` : Ansible masque toute valeur égale au mot de passe
`sudo`.
