# Agent de haute disponibilité (`agent-ha`)

Un conteneur par nœud du cluster `fonctionnel` (pi31, pi32). Il élit un **maître** par VRRP (keepalived) sur le
VLAN10 et fait tourner l'automate et le simulateur **sur le maître seulement**. Il pilote les conteneurs du nœud
par le socket Docker (`network_mode: host`, `privileged`).

## Qui fait quoi depuis le lot C

L'agent reste **le seul mécanisme de haute disponibilité** : il détecte les pannes, porte la VIP, démarre et arrête
les services, et bascule seul, sans Ansible ni pi51. Depuis le lot C, il ne fait plus que cela : le chargement
d'images (`auto_loader.sh`, `~/images`) a été retiré en 1.1.0 au profit du registre et d'Ansible.

| Besoin | Qui | Comment |
|---|---|---|
| Panne de service, de l'agent ou du nœud maître | Agent | Automatique (tableau « Comportement ») |
| Bascule contrôlée (maintenance, redémarrage d'un nœud) | Administrateur, ou Ansible pendant un déploiement | `docker stop ha-cluster` sur le maître : l'agent arrête ses services, l'autre agent prend la main |
| Nouvelle version d'un service HA ou de l'agent | Ansible (`deployer.yml`, depuis pi51) | Passif d'abord, puis bascule par l'agent (modop, §5) ; Ansible ne démarre jamais lui-même un service HA |
| Choix du maître au démarrage, retour sur pi31 | Agent (priorités VRRP), administrateur pour le retour (`nopreempt`) | Voir ci-dessous |

Ni pi51, ni le registre, ni les services de base (DNS, temps) ne sont nécessaires pour que la HA fonctionne :
l'agent, ses services et leurs images sont déjà sur pi31 et pi32 (principe P6).

## Fichiers

| Fichier | Rôle |
|---|---|
| `Dockerfile` | Alpine figée, keepalived, client Docker, Python (lecture de la config), `arping`. |
| `scripts/entrypoint.sh` | Lit `config_cluster.json`, écrit la configuration keepalived, lance le garde-fou, puis keepalived ; à l'arrêt, rejoue l'arrêt des services et l'attend. |
| `test_arret.sh` | Test sur le poste (arm64 émulé, faux `docker`) : à l'arrêt de l'agent, l'arrêt des services va à son terme. |
| `scripts/check_health.sh` | Sonde : le maître est sain si **chaque** service piloté tourne. |
| `scripts/action.sh` | Transitions MASTER / BACKUP / FAULT / STOP : démarrer ou arrêter les services. |
| `scripts/garde_fou.sh` | Sans la VIP, aucun service piloté ne doit tourner : arrêt sous 20 s. |

Configuration : `~/config_cluster.json` du nœud, **générée depuis NetBox** (groupe VRRP `coeur-sii`, services `ha`,
priorités, IP des services). Le compose de l'agent est généré lui aussi (`~/ha-cluster/docker-compose.yml`).

## Comportement

| Situation | Réaction |
|---|---|
| Démarrage d'un nœud | Il démarre en BACKUP sans rien arrêter. Le nœud de plus forte priorité (pi31 : 100, pi32 : 90) devient maître s'il n'y en a pas. |
| Service planté sur le maître | Sonde en échec 3 fois de suite (~30 s) : le maître passe en **FAULT**, lâche la VIP et arrête ses services ; le passif devient maître. |
| Maître éteint, ou agent arrêté | L'agent arrête ses services en partant (`notify_stop`) ; le passif prend la VIP en 1 à 3 s, puis attend que les IP de service soient libres (l'automate met ~8 s à s'arrêter) avant de démarrer. Mesuré le 2026-12-01 : procédé arrêté ~15 s ; vu du poste, Modbus coupé 21 s, OPC-UA 35 s. |
| Nouveau maître | Avant de démarrer, il vérifie par ARP (`arping -D`) que chaque IP de service est libre sur le terrain, et attend jusqu'à 90 s. Il ne démarre jamais un service dont l'IP répond encore ailleurs. |
| Retour de l'ancien maître | Il reste passif (`nopreempt`) : pas de reprise automatique. Retour sur pi31 : geste explicite (voir `netbox/README.md`). |
| Doublon quelle qu'en soit la cause | Le garde-fou du nœud sans VIP arrête ses services en moins de 20 s. |
| `netplan apply` / `try` sur le maître | La VIP est conservée : l'interface VRRP est `critical` (networkd `KeepConfiguration=true`, lot V). Sans ce réglage, networkd retirait la VIP et le garde-fou arrêtait le procédé. |

**Redémarrer un nœud** : d'abord le rendre passif. Sur le maître, `docker stop ha-cluster` (bascule contrôlée, §5 du
modop), vérifier que l'autre nœud a la VIP et les services, puis `docker start ha-cluster` (il reste passif,
`nopreempt`) **avant** de redémarrer : un agent arrêté à la main n'est pas relancé par Docker au démarrage
(`unless-stopped`). Au démarrage, le nœud revient passif.

L'automate et le simulateur sont en `restart: "no"` et **créés d'avance** sur les deux nœuds
(`docker compose create`) : l'agent ne fait que `docker start` / `docker stop`. Après chaque bascule, le procédé
repart à froid : relancer « Marche » dans le SCADA.

## Pourquoi ces choix (incidents et audit)

| Mécanisme | Raison |
|---|---|
| Dossier `/etc/keepalived` créé dans l'image | Absent du paquet Alpine : l'agent n'avait **jamais** pu démarrer (2026-11-22). |
| Premier BACKUP du démarrage sans arrêt | Sinon, redémarrer l'agent coupait le procédé du maître (audit, constat n°3). |
| Transitions sérialisées (verrou, dernier état voulu) | keepalived lance les scripts en parallèle : un `docker start` lent finissait après le `docker stop` suivant → doublon d'IP (2026-11-22). |
| FAULT au lieu d'une baisse de priorité | Avec `nopreempt`, une priorité baissée (80) n'autorise pas le passif (90) à prendre la main : une panne de service ne basculait pas (2026-11-23). |
| Contrôle ARP avant démarrage | Le nouveau maître démarrait avant que l'ancien ait fini d'arrêter : doublon de quelques secondes (2026-11-23, audit H6). |
| `notify_stop` + `stop_grace_period: 30s` | L'arrêt de l'agent laissait tourner les services pendant que le passif démarrait les siens. |
| Arrêt des services rejoué et attendu (1.1.1) | keepalived n'attend pas `notify_stop` : le conteneur s'arrêtait avant que `docker stop` des services n'atteigne Docker, services laissés en marche sans VIP (2026-12-02 ; `test_arret.sh`). |
| `nopreempt` | Évite les allers-retours (deux redémarrages à froid) et les bascules en boucle (audit H2). |
| Interface VRRP `critical` dans netplan (généré) | `systemd-networkd` retirait la VIP à chaque application de netplan (constat du 2026-12-01, écart E14, lot V). |
| Sonde `interval 10 / timeout 8 / fall 3` | Un Pi 3B chargé dépassait les délais : bascules intempestives. |
| Plus de chargeur d'images (1.1.0, lot C) | Les images ne viennent que du registre local, versionnées dans NetBox ; le chargeur de `~/images` (limité à ce dossier après le constat n°1 de l'audit) est retiré. |

Le détail des tests (scénarios rejoués en image puis sur les nœuds) est dans `documentation/journal_exploitation.md`.

## Construire et déployer

```sh
sh configurations/construire_images.sh agent-ha   # version augmentée dans le script : jamais réécrite
```

Puis la version dans NetBox (migration), `synchro.py`, commit, `git push plateforme main`, et sur pi51
`ansible-playbook deployer.yml` : procédure HA (passif d'abord, bascule, ancien maître, retour sur pi31), voir
`ansible/README.md`.

Tester sans les Pi : construire l'image en local et lancer les scripts avec un faux `docker` (voir les scénarios
du journal, 2026-11-22 et 2026-11-23).

## Fiche de brique

- Rôle : haute disponibilité du cluster fonctionnel (VRRP, VIP `192.168.10.251`, démarrage et arrêt des services HA).
- Niveau ISA-95 / zone : transverse (socle) / VLAN10, réseau de l'hôte.
- Classe de déploiement : C (procédure HA, mais l'agent tourne sur les deux nœuds : `up -d`).
- Service NetBox / cluster : `ha-cluster` / `fonctionnel` ; groupe VRRP `coeur-sii` (priorités pi31 100, pi32 90).
- Image et origine : `sii/agent-ha`, construite depuis ce dossier sur `alpine:3.24.4` (keepalived 2.3.4, GPL).
- Flux entrants et sortants : VRRP (protocole 112) entre pi31 et pi32 sur le VLAN10 ; socket Docker local.
- Données produites et consommées : `config_cluster.json` (généré depuis NetBox) ; journal du conteneur.
- Données persistantes, sauvegarde, restauration : aucune.
- Dépendances, et comportement si elles manquent : Docker du nœud ; agent arrêté, ses services sont arrêtés
  (1.1.1) et l'autre nœud prend la main.
- Santé : `docker logs ha-cluster` (état MASTER ou BACKUP), une seule VIP sur le cluster.
- Test avant publication / contrôle après déploiement : `test_arret.sh` ; bascule dans les deux sens, une seule
  VIP, `derive.py` 0 écart.
- Retour arrière : version précédente dans NetBox (migration `--retour`), puis `ansible-playbook deployer.yml`.
- Écarts à l'architecture de référence : bascule à froid (E8) ; pas de témoin tiers (lot H).
