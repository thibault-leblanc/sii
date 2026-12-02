# Scripts de l'agent HA (`cluster/scripts/`)

Copiés dans l'image (`/usr/local/bin/`, fins de ligne forcées en LF). Fonctionnement d'ensemble et raisons de
chaque mécanisme : [`../README.md`](../README.md).

| Script | Appelé par | Rôle |
|---|---|---|
| `entrypoint.sh` | Docker (démarrage) | Lit `/config/config_cluster.json`, écrit `keepalived.conf` (FAULT sur sonde en échec, `nopreempt`, `notify_stop`), écrit les listes de services et d'IP, lance `garde_fou.sh`, puis keepalived (en fils) ; à son arrêt, rejoue `action.sh STOP` et l'attend. |
| `check_health.sh` | keepalived (toutes les 10 s) | Sain si chaque service piloté tourne ; toujours sain sur un BACKUP (`/tmp/force_backup`). |
| `action.sh` | keepalived (MASTER, BACKUP, FAULT, STOP) | Démarre ou arrête les services. Sérialisé (verrou) ; contrôle ARP des IP avant tout démarrage. |
| `garde_fou.sh` | `entrypoint.sh` (boucle) | Sans VIP, arrête tout service piloté en marche (après 2 constats, ~20 s). |

Fichiers de travail dans le conteneur : `/etc/keepalived/{services,adresses,vip,iface}`, `/tmp/etat_voulu`,
`/tmp/force_backup`, `/tmp/demarrage`. Journal : `docker logs ha-cluster` (lignes « agent HA : … »).
