# Migrations NetBox (`netbox/migrations/`)

Les **changements structurants** de NetBox se font par un script daté plutôt qu'à la main dans l'interface :
le changement est relu, versionné, rejouable (sur une instance reconstruite) et tracé.

Règles d'un script de migration :
- nom `AAAA-MM-JJ_sujet.py`, docstring qui explique le contenu et la raison ;
- **relançable sans effet de bord** (idempotent : un 2e passage ne crée ni ne modifie rien) ;
- s'appuie sur `outils/importer.py` (`connecter`, `Importeur.assurer`) ;
- après exécution : `python netbox/outils/synchro.py`, puis une ligne dans `documentation/journal_exploitation.md`.

| Migration | Contenu |
|---|---|
| `2026-11-23_conduite_scada.py` | Champ `clusters` (plusieurs clusters par nœud), cluster `conduite`, poste d'administration côté WAN, service `scada` (192.168.30.10), passerelle VLAN30 et configurations versionnées de l'automate et du simulateur. |
| `2026-11-26_cablage_commutateur.py` | Câblage confirmé par l'administrateur : port 5 en trunk 10/20/30 câblé à pi51, port 2 (vide) retiré. |
| `2026-11-26_registre.py` | Service `registre` (`registry:3.1.2`) dans le cluster `infra`, publié sur `192.168.10.12:5000`, tcp/5000 pour le poste, pi31 et pi32 (lot A). |
| `2026-12-01_zones_40_a_70.py` | VLAN 40 à 70 de la cible (D9), préfixes, plages macvlan des zones 40 et 50 ; « réservés » jusqu'à leur création (`--actifs`, lot R phase 1). |
| `2026-12-01_trunk_pare_feu.py` | Interfaces du pare-feu à leur nom réel (`igc0` à `igc3`) ; `igc2` et `port7` mixtes (VLAN20 natif, 40 à 70 étiquetés) ; passerelles `igc2.40` à `igc2.70` (lot R phase 1). |
| `2026-12-01_vlan30_sur_trunk.py` | Passerelle VLAN30 sur `igc2.30`, `igc3` libre, `port7` porte aussi le 30 ; `port2` redéclaré (accès VLAN10, secours du poste) (lot R phase 2). |
| `2026-12-01_vlan20_etiquete.py` | Trunk `igc2` / `port7` entièrement étiqueté (20 à 70), passerelle `.20.1` sur `igc2.20`, `port8` libre (lot R phase 3). |
| `2026-12-01_pi_zones.py` | Raccordement des Pi : `eth0.70` sur pi31, pi32, pi51 (.70.10 à .12, sans passerelle), `eth0.40` et `eth0.50` sur pi51 (macvlan) ; ports 3 à 5 du commutateur (lot R phase 4). |
| `2026-12-02_registre_vlan70.py` | Registre publié sur `192.168.70.12:5000` (premier essai, remplacé par la suivante). |
| `2026-12-02_registre_conteneur.py` | D11 : registre dans son conteneur en `192.168.70.20` (macvlan `vlan70`), plage macvlan `.224/27` du VLAN70, adresses `.70.1X` retirées des nœuds. |
| `2026-12-02_images_versionnees.py` | Lot B : images versionnées `192.168.70.20:5000/sii/<nom>:<version>` pour chaque service (`--retour` : anciens noms). |
| `2026-12-02_classes_services.py` | Lot C : classe de déploiement de chaque service (A simple, B persistant, C HA ; référence §5.1), lue par l'inventaire Ansible. |
| `2026-12-02_agent_ha_1_1_0.py` | Lot C : agent HA 1.1.0 sans chargeur d'images, volume `../.agent-ha:/etat` retiré (`--retour` : 1.0.0). |
| `2026-12-02_agent_ha_1_1_1.py` | Lot C : agent HA 1.1.1, arrêt des services attendu à l'arrêt de l'agent (`--retour` : 1.1.0). |
| `2026-12-02_services_base.py` | Lot D, D1 et D2 : services `dns` (`.70.53`) et `temps` (`.70.123`) en VLAN70, flux des nœuds et vers le pare-feu (`--retour` : retrait). |
| `2026-12-02_resolveurs_locaux.py` | Lot D, D3 : résolveurs des nœuds `192.168.70.53` puis `192.168.10.1` (`--retour` : `1.1.1.1`, `8.8.8.8`). |
| `2026-12-03_paquets.py` | Lot D, D5 : service `paquets` (`.70.80`, classe B), dépôt de paquets local, port `apt` TCP 80 pour les nœuds (`--retour` : retrait). |
| `2026-12-03_temps_1_0_1.py` | Lot D, O13 : serveur de temps 1.0.1, fichier PID résiduel retiré au démarrage (`--retour` : 1.0.0). |
| `2026-12-03_temps_1_0_2.py` | Lot D, O13 : serveur de temps 1.0.2, sans heure de secours : sans source, il ne sert pas l'horloge de pi51 (`--retour` : 1.0.1). |

Les changements ponctuels (une description, une IP) peuvent se faire dans l'interface de NetBox, suivis de
`synchro.py`.
