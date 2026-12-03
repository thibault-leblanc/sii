# Configurations : code des conteneurs et préparation des nœuds

Ce dossier contient le code et les Dockerfile des images, les configurations des applications, et les **nœuds** :
`machines/<nœud>/` contient, **généré depuis NetBox et versionné**, tout ce qui est déployé sur chaque nœud
(docker-compose, netplan, réseaux macvlan, `config_cluster.json`, configurations), avec sa fiche.

## Briques de la plateforme

| Dossier | Image (registre `192.168.70.20:5000`) | Rôle | Nœuds |
|---|---|---|---|
| [`conteneurs/api/rincage/`](conteneurs/api/rincage/README.md) | `sii/api-rincage:1.0.0` | Automate logiciel : Modbus vers le simulateur, serveur OPC-UA vers le SCADA | pi31, pi32 (HA) |
| [`conteneurs/sim/rincage/`](conteneurs/sim/rincage/README.md) | `sii/sim-rincage:1.0.0` | Simulateur physique du tambour de rinçage (serveur Modbus) | pi31, pi32 (HA) |
| [`conteneurs/cluster/`](conteneurs/cluster/README.md) | `sii/agent-ha:1.0.0` | Agent de haute disponibilité (keepalived, VRRP) | pi31, pi32 |
| [`conteneurs/scada/`](conteneurs/scada/README.md) | `sii/scada-fuxa:1.3.3-1` | SCADA FUXA, IHM de conduite | pi51 (cluster conduite) |
| [`conteneurs/donnees/`](conteneurs/donnees/readme.md) | `sii/serveur-ftp:1.0.0`, `sii/agent-sync:1.0.0` | Ingestion FTP et réplication rsync des données par VLAN | pi51 |
| [`machines/`](machines/README.md) | — | Un dossier généré par nœud (ce qui y est déployé, fiche) ; préparation de l'hôte (Docker, mises à jour) | pi31, pi32, pi51 |

## Construire les images

Les Pi sont en arm64 ; les images sont construites sur le poste d'administration (Docker Desktop, `buildx` avec
émulation arm64) et poussées dans le registre local sous un nom versionné, `192.168.70.20:5000/sii/<nom>:<version>`
(lot B). Une version publiée n'est jamais réécrite : le script refuse ; changer une image = augmenter sa version
dans le script, puis dans NetBox (migration).

```sh
sh configurations/construire_images.sh              # toutes
sh configurations/construire_images.sh agent-ha     # une seule
sh configurations/construire_images.sh --bases      # images de base et tierces copiées dans le registre (base/...)
```

Les images de base sont aussi archivées hors git (`D:\Documents\Cyber\archives_plateforme\images-base\`) pour
reconstruire pi51 sans internet. Les anciens `.tar` de `configurations/images/` ne servent plus qu'au chargeur de
l'agent HA, retiré au lot C.

Les versions des images de base et des dépendances sont figées (audit R2, R4). Chaque dossier a un
`.dockerignore` : les anciennes images `.tar` ne doivent jamais entrer dans une image.
Déploiement d'une image : nom versionné dans NetBox, puis `docker compose pull` et `up -d` (ou procédure HA du modop, §5).

## Sauvegarder les données (hors de pi51)

`sauvegarder.sh`, lancé depuis le poste (Git Bash), copie le registre, le SCADA, les dépôts FTP et le dépôt git de
pi51, et la base NetBox du poste, dans `D:\Documents\Cyber\sauvegardes\plateforme\<date>Z\` (hors git, sommes de
contrôle ; les 7 dernières sont gardées). Sans `sudo` (registre lu par `docker exec`). Environ 800 Mo, 2 minutes.

```sh
sh configurations/sauvegarder.sh [destination]             # sauvegarde
sh configurations/sauvegarder.sh --verifier <sauvegarde>   # essai de restauration sur le poste
```

L'essai de restauration relance le registre copié sur Docker Desktop et en tire une image, clone le dépôt git
copié, et contrôle les fichiers et le vidage NetBox. Restaurer sur pi51 : service arrêté, extraire l'archive à sa
place (`registre.tgz` dans `~/registre/data`, en root ; `pi51.tgz` dans `~`), relancer.

## Essais et archives

- `conteneurs/scada-dev/` : instance FUXA de développement du poste d'administration, gardée pour des essais (ce
  n'est pas la référence, voir `conteneurs/scada/`).
- Les anciens prototypes et scripts (cuve chauffée, serveur OPC-UA de test, `raps1`, script d'installation
  « tout-en-un ») et les anciennes images `.tar` ont été retirés le 2026-11-24 : archive locale
  `D:\Documents\Cyber\archives_plateforme\` (avec son index), et historique git.
