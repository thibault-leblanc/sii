# Architecture de référence

Cible de la plateforme et modèle type de déploiement. Toute nouvelle brique s'y conforme ; tout écart est inscrit
au §7. État de départ : commit `e96e20f`. Les adresses et le détail des nœuds restent dans NetBox.

## 1. Principes

| # | Principe |
|---|---|
| P1 | Une seule source de vérité pour l'infrastructure : NetBox |
| P2 | Tout ce qui est déployé est généré ou versionné, jamais édité sur un nœud |
| P3 | Une brique = un conteneur ou une pile Compose, une image versionnée, remplaçable ; **sa propre IP dans sa zone** : le nœud n'est que le support (D11) |
| P4 | Les données métier circulent par l'UNS (cible) ; les fichiers métier par le service de fichiers |
| P5 | Les flux sont déclarés avant d'être ouverts |
| P6 | Le procédé ne dépend ni d'internet, ni de la chaîne de déploiement, ni des niveaux supérieurs |
| P7 | Standards ouverts et composants open source |
| P8 | Sécurité reportée à la GIA : les emplacements sont prévus, les écarts sont écrits |
| P9 | Sobriété : un composant n'est ajouté que pour un besoin identifié |

Schéma : `archi_plateforme.drawio` (mode opératoire, lot S).

## 2. Vue fonctionnelle (repère : ISA-95 / IEC 62264)

| Niveau | Rôle | Existant | Cible |
|---|---|---|---|
| 0 | Procédé physique | `sim-rincage` (simulé) | Un second procédé |
| 1 | Mesure et action | Entrées et sorties Modbus du simulateur | |
| 2 | Contrôle et supervision | `api-rincage`, `scada` | HA de la conduite (pi52) |
| 3 | Opérations de production | Aucun | Broker UNS, historien, tableaux de bord |
| 4 | Gestion d'entreprise | Aucun | Hors périmètre actuel |
| Transverse | Socle | NetBox, `ha-cluster`, FTP et rsync | Registre, dépôt, Ansible, CI, temps, DNS, supervision, journalisation (Syslog), GIA |

L'UNS est un point d'échange transverse entre niveaux. Il ne remplace pas les échanges de contrôle (Modbus, OPC-UA
vers le SCADA).

## 3. Zones et conduits (repère : IEC 62443)

La segmentation s'inspire de la norme. Aucune analyse de risque ni niveau de sécurité cible (SL-T) n'est établi :
ne pas la présenter comme conforme.

Cible : page « Cible » de `archi_plateforme.drawio` (D9, D11). VLAN n = 192.168.n.0/24, passerelle .1 (pare-feu).
Plan d'adressage de chaque VLAN : `.1` passerelle ; services fixes de `.10` à `.199`, par dizaine de famille ;
plage macvlan des conteneurs dans le haut de la plage (VLAN70 : `.224/27`), sans recouvrement avec les adresses fixes.

| Zone | Réseau | Contenu en cible | Existe |
|---|---|---|---|
| Plateforme | VLAN10 | Adresses d'administration des nœuds (seules adresses des nœuds), du commutateur et du pare-feu ; VRRP entre nœuds (VIP `.10.251`, D11) ; ni conteneur, ni service du SII | Oui |
| Terrain (niveaux 0 et 1) | VLAN20 | Simulateur, patte E/S de l'automate ; aucun flux routé | Oui |
| Automatisme (niveau 1) | VLAN30 | Patte OPC-UA de l'automate | Oui (porte encore SCADA et FTP, E13) |
| Supervision (niveau 2) | VLAN40 | SCADA, passerelle MQTT | Créée, pi51 raccordé, sans service (lot R) |
| Opérations et données (niveau 3) | VLAN50 | Broker UNS, historien, tableaux de bord, fichiers métier | Créée, pi51 raccordé, sans service (lot R) |
| Postes IHM | VLAN60 | Terminaux clients des niveaux 2 et 3 | Créée, sans hôte (lot R) |
| Infrastructure SII (transverse) | VLAN70 | Services du socle, chacun dans son conteneur : registre (`.20`), NetBox (`.30`), dépôt et forge (`.40`), Ansible (`.50`), DNS (`.53`), paquets apt (`.80`), temps (`.123`), journaux Syslog (`.60`), supervision, GIA ; aucun nœud adressé | Créée ; registre, DNS et temps en service ; paquets préparé (lot D) |
| Externe / sas | Réseau de la box | Poste d'administration | Oui |

| Conduit autorisé en cible (source → destination) | Protocole | État |
|---|---|---|
| ① Automate → simulateur (interne VLAN20, non routé) | Modbus TCP 502 | En place |
| ② SCADA (40) → automate (30) | OPC-UA 4840 | En place, interne VLAN30 |
| ③ Passerelle (40) → automate (30), lecture | OPC-UA 4840 | À créer |
| ④ Passerelle (40) → broker (50) | MQTT 1883 | À créer |
| ⑤ Terminal (60) → SCADA (40) | HTTP 1881 | À créer |
| ⑥ Terminal (60) → tableaux de bord (50) | HTTP | À créer |
| ⑦ Ansible (70) → machines (10) | SSH 22 | À créer |
| ⑧ Sas → plateforme (10) : nœuds, commutateur, pare-feu | SSH, HTTP | En place |
| ⑨ Sas → infrastructure (70) : git, registre, NetBox | SSH, HTTP | Partiel (registre en 70 ; NetBox et git sur le sas) |
| Zones 40, 50, 60 → 70 | DNS 53, temps 123 (GIA plus tard) | À créer |
| Plateforme (10) : nœuds, commutateur, pare-feu → 70 | DNS 53, temps 123 | En place pour les nœuds (lot D) |
| Toutes zones, nœuds, commutateur, pare-feu → journaux (70) | Syslog UDP 514 | À créer (lot J) |

Sans terminaux, le sas accède aux IHM des zones 40 et 50. Tout flux absent de ce tableau est à interdire en fin de
chantier.

Raccordement au pare-feu (D10) : un lien en accès pour le VLAN10, un trunk pour les VLAN 20 à 70.

## 4. Plans et chaîne de déploiement

Trois plans indépendants : **procédé** (Modbus, OPC-UA, HA), **données** (UNS, fichiers métier), **gestion**
(NetBox, git, registre, Ansible). L'arrêt du plan de gestion n'arrête pas le procédé.

```mermaid
flowchart LR
  NB[NetBox] --> GEN[Génération] --> GIT[Dépôt git] --> ANS[Ansible]
  SAS[Sas : build] --> REG[Registre]
  ANS --> N[Nœuds]
  REG --> N
  N --> CTL[Contrôle : dérive et tests]
  CTL -. écarts .-> NB
```

## 5. Modèle type de déploiement

### 5.1 Classes

| Classe | Usage | Déploiement | Exigences propres | Exemples |
|---|---|---|---|---|
| **A. Simple** | Sans état à conserver | `pull`, `up -d` | Sonde de santé | Passerelle UNS |
| **B. Persistant** | Avec données | Sauvegarde, `pull`, `up -d` | Volume déclaré, sauvegarde et restauration testées, amorçage sans écrasement | Registre, SCADA, broker, historien |
| **C. Haute disponibilité** | Actif et passif | Passif d'abord, bascule, ancien maître | `restart: "no"`, `create` seulement, une seule instance active, bascule testée | Automate, simulateur |

L'agent `ha-cluster` suit la procédure HA du mode opératoire mais tourne sur les deux nœuds (`up -d`).

### 5.2 Fiche de brique

Section « Fiche de brique » du `README.md` de chaque brique. Les valeurs déjà dans NetBox y sont référencées, pas
recopiées.

```markdown
## Fiche de brique
- Rôle :
- Niveau ISA-95 / zone :
- Classe de déploiement : A | B | C
- Service NetBox / cluster :
- Image et origine (construite | tierce), licence :
- Flux entrants et sortants : (déclarés dans NetBox)
- Données produites et consommées : (topics, fichiers)
- Données persistantes, sauvegarde, restauration :
- Dépendances, et comportement si elles manquent :
- Santé : comment la vérifier
- Test avant publication / contrôle après déploiement :
- Retour arrière :
- Écarts à l'architecture de référence :
```

### 5.3 Cycle de vie

| Étape | Action | Preuve |
|---|---|---|
| 1. Déclarer | Fiche, migration NetBox (service, flux) | `synchro.py` sans erreur |
| 2. Construire | Version figée, `linux/arm64` | Tests verts |
| 3. Publier | Registre local, version jamais réécrite | Image présente |
| 4. Déployer | Ansible selon la classe | Exécution sans échec |
| 5. Contrôler | Non-régression (modop, §4), test fonctionnel | Résultats avant et après |
| 6. Tracer | Journal, README, commit | `git status` propre |

Une brique est **terminée** quand les six preuves existent et que son retour arrière a été essayé.

## 6. Décisions

| # | Décision | Statut | Raison |
|---|---|---|---|
| D1 | NetBox source de vérité | Appliquée | Un seul modèle, déploiements générés |
| D2 | Docker Compose, agent HA keepalived | Appliquée | Macvlan à IP fixes, Pi 3B ; pas d'orchestrateur lourd |
| D3 | Registre local sur pi51 | Retenue | Autonomie, versions |
| D4 | Ansible sur pi51, à la demande | Retenue | Sans agent, rejouable |
| D5 | Build sur le sas dans un premier temps | Retenue | Dépendances de build hors plateforme |
| D6 | UNS MQTT, nommage inspiré d'ISA-95 | Retenue | Découplage producteurs et consommateurs |
| D7 | Zone Opérations dédiée (VLAN40) plutôt que le VLAN30 | Remplacée par D9 | |
| D8 | Hébergement de NetBox et de la forge | À décider | Serveur dédié ou pi51 selon la RAM |
| D9 | Sept zones, VLAN10 à VLAN70 (§3, schéma Cible) | **Appliquée** pour le réseau (lot R, 2026-12-01) ; services à déplacer (E13) | Un niveau par zone ; le VLAN10 ne porte plus que l'existence physique |
| D10 | Pare-feu : VLAN10 en accès, VLAN 20 à 70 sur un trunk | **Appliquée** (2026-12-01, lot R phases 1 à 3) | 4 ports seulement ; le VLAN10 reste joignable si le trunk est en erreur |
| D11 | Tout service est un conteneur avec sa propre IP dans sa zone ; le nœud n'est que le support, adressé en VLAN10 seulement. Exception : agents système en réseau hôte (agent HA). VIP VRRP maintenue en VLAN10 | **Retenue** (2026-12-02) | Identité et mobilité des services ; routage symétrique naturel (passerelle du VLAN du conteneur) ; flux et règles par service |

## 7. Écarts connus

| # | Écart | Traitement |
|---|---|---|
| E1 | VLAN20 ↔ VLAN30 et VLAN20/30 → VLAN10 ouverts en totalité | Audit de sécurité |
| E2 | Le SCADA interroge directement le simulateur (audit P6) | Conservé à la demande |
| E3 | pi51 cumule socle et conduite, présent sur plusieurs VLAN | pi52 ou serveur dédié |
| E4 | Réplication à travers les zones (audit D4) ; fichiers répliqués non consommés (D1) | Revoir le service de fichiers |
| E5 | NetBox sur le sas | Mode opératoire, lot E |
| E6 | Accès large du sas vers la plateforme | Avec la GIA |
| E7 | Ni authentification, ni chiffrement, registre en HTTP | Avec la GIA |
| E8 | Bascule à froid (audit H4), nœud d'infrastructure unique | À traiter selon les besoins |
| E9 | Dépendances à internet | Registre du mode opératoire, §2 |
| E10 | Images de la plateforme en `:latest` (`api-rincage-image`, `simu-rincage-image`, `agent-ha`, `agent-sync`, `serveur-ftp`) ; seul `scada-fuxa:1.3.3` est versionné ; images de base non figées : `alpine:latest` (serveur FTP, agent de synchro), `python:3.11-slim` (automate, simulateur), `frangoteam/fuxa:latest` (`scada-dev`) | **Traité** (lot B, 2026-12-02) : images `192.168.70.20:5000/sii/<nom>:<version>`, bases figées et copiées dans le registre (`base/...`) |
| E11 | Le dépôt FTP du VLAN20 (`~/donnees/vlan20/donnees` sur pi51, répliqué sur pi31 et pi32) contient encore d'anciens artefacts de déploiement (`.tar`, compose, `config_cluster.json`) | Nettoyage avec accord (suppression) |
| E12 | L'interface `iaac/` charge `vis-network` sans version (`unpkg.com/vis-network/...`) | À figer |
| E14 | La VIP est retirée par `systemd-networkd` si netplan est appliqué sur le maître (constaté le 2026-12-01) | **Traité** (lot V) : interface VRRP `critical`, active sur pi32 et sur pi31 (redémarrage du 2026-12-02) |
| E13 | Services hors de leur zone cible : registre publié sur l'IP du nœud (cible : conteneur `.70.20`), SCADA en VLAN30 (cible 40), FTP en 20 et 30 (cible 50) | Lot B (étape préalable), puis déplacement service par service |
| E15 | Versions hétérogènes sur les nœuds (relevé du 2026-12-02) : Docker 29.10.0 / 29.5.2 / 29.5.3, Compose 5.8.0 / 5.1.4 / 5.1.4, noyau 7.0.0-1017 / 1016 / 1023 (pi31 / pi32 / pi51 ; noyau 1023 en attente sur pi32, activé sur pi51 par la coupure du 2026-12-02) | **Traité** (2026-12-02, sans internet : paquets copiés depuis les caches apt) : noyau 7.0.0-1023, Docker 29.10.0, Compose 5.8.0, containerd 2.4.2 sur les trois nœuds. Les autres paquets Ubuntu restent à aligner (dépôt de paquets local, lot D) |
| E16 | Ansible et le dépôt git tournent sur l'hôte pi51 (VLAN10), pas dans la zone Infrastructure SII (VLAN70, conduits ⑦ et ⑨ de la page Cible) ; nœud d'infrastructure unique : la coupure de pi51 du 2026-12-02 (sous-tension) a arrêté registre, SCADA, FTP et déploiement | Second nœud d'infrastructure (pi52) ; conteneurs en VLAN70 proposés (lot D, étape D6) |
