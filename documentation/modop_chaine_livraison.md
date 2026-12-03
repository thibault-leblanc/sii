# Mode opératoire : chaîne de livraison locale

| | |
|---|---|
| Date | 2026-11-26 |
| Base | commit `e96e20f` |
| Public | agents Claude Code (VS Code, poste d'administration) et administrateur |
| Règles permanentes | `CLAUDE.md` à la racine : elles priment sur ce document |
| Cible | `documentation/architecture_reference.md` |
| Statut | lots 0, S, A, R, V, B et C faits (2026-12-02) ; lot D en cours : D1 à D3 faits et fusionnés (2026-12-02), D4 à D6 et points ouverts à traiter (journal d'exploitation) |

## 1. Objectif et architecture cible

Déployer toute la plateforme depuis des services **locaux** et **préparer** la coupure de son accès à internet.

```text
Internet ── Poste d'administration (SAS) ──────── pare-feu ──── Plateforme (coupure à préparer)
            Claude Code, build des images                       pi51 : registre, dépôt git, Ansible
            import des artefacts                 git push ───▶  pi31, pi32 : tirent leurs images de pi51
                                                 docker push ─▶ pi51
```

| Rôle | Outil | Ne fait pas |
|---|---|---|
| État voulu | NetBox | Ne déploie rien |
| Production des fichiers | `generer.py` | Ne touche pas aux nœuds |
| Historique | git | |
| Images | Registre sur pi51 | Ne les construit pas |
| Application | Ansible, lancé à la demande depuis pi51 | Ne surveille pas, ne bascule pas de lui-même, ne construit pas |
| Haute disponibilité | agent `ha-cluster` (keepalived) | Ne déploie pas |
| Contrôle | `derive.py`, `verifier_chaine_scada.py` | |
| Fichiers métier | FTP et rsync | Plus aucun compose ni image |

Choix de la première version :
- Les images sont **construites sur le sas** (pip, apk, npm y ont internet). La plateforme n'a besoin que des images.
- Ansible tourne sur **pi51** (Linux). Aucun outil serveur supplémentaire sur le poste Windows.
- Dépôt git local : dépôt nu sur pi51, accès SSH. Forge et CI : lot E.
- Si pi51 est arrêté, les déploiements sont impossibles mais le procédé et la HA continuent.

## 2. Accès à internet

Ordre à suivre :

1. ressource locale de la plateforme ;
2. passage par le poste d'administration (télécharger, puis pousser), si c'est simple ;
3. accès direct depuis la plateforme, seulement si indispensable.

Aucun lot n'est bloqué par l'absence de coupure. Les cas 2 et 3 alimentent `documentation/dependances_internet.md`
(à créer au lot 0) :

| Dépendance | Nœud | Usage (installation, déploiement, exécution) | Voie (sas, direct) | Remplacement prévu | Statut |
|---|---|---|---|---|---|

Connues au départ : DNS publics, heure, paquets Ubuntu et Docker, images de base, pip, apk, npm (au build), GitHub.

## 3. Déroulement

Un lot à la fois, une branche par lot, validation de l'administrateur avant le suivant.

| Lot | Contenu | Dépend de |
|---|---|---|
| 0 | État des lieux | |
| A | Registre | 0 |
| R | Réseau : zones 40 à 70 (référence, D9 et D10) | A |
| V | Protection de la VIP contre la réapplication de netplan (référence, E14) | R |
| H | Performances et robustesse de la HA (débranchements, isolement, reprise à chaud) | V ; conseillé après C |
| B | Images versionnées | R (adresse finale du registre) |
| C | Dépôt local, Ansible, fiches de brique | B |
| D | Services de base locaux | C |
| E | NetBox, forge et CI sur la plateforme | C, décision serveur |
| F | Coupure d'internet : préparation et répétition | D, E, sur demande de l'administrateur |
| S | Schéma d'architecture draw.io (documentaire) | 0 |
| J | Journalisation centralisée (Syslog), en fin de chantier | D (heure et noms locaux) |

L'étape 2 (UNS) peut commencer après le lot C. Les zones de la cible (référence, D9) sont créées au lot R.

## Lot 0 : état des lieux (lecture seule)

1. Mettre à jour le graphe graphify, relire les dernières entrées du journal.
2. `git status`, garde-fou actif, les deux suites de tests, `synchro.py --verifier`.
3. `collecte.sh` sur les trois Pi puis `derive.py`.
4. Relever sur pi51 : `free -h`, `df -h`, `docker info`. Sur chaque Pi : `cat /etc/docker/daemon.json`.
5. Vérifier que le poste d'administration et les Pi atteignent `192.168.10.12`.
6. Créer le registre des dépendances (§2). Confronter l'existant à l'architecture de référence et signaler les écarts
   absents de son §7.
7. Relever la **référence de non-régression** (§4) et la consigner dans le journal.

**Arrêt** si un écart ou un test en échec : le signaler avant de continuer.

## Lot A : registre d'images

1. Migration `netbox/migrations/AAAA-MM-JJ_registre.py` (idempotente, sur le modèle de `2026-11-23_conduite_scada.py`) :
   service `registre`, cluster `infra`, chemin `registre`, image `registry:3` (figer la version exacte retenue),
   `restart: unless-stopped`, `ports: ["192.168.10.12:5000:5000"]`, volume `./data:/var/lib/registry`, port TCP 5000
   avec clients `poste-admin`, `pi31`, `pi32`.
2. Corriger la matrice de flux dans `generer.py` : un service publié sur l'hôte (sans IP macvlan) y apparaît avec
   `None`. Ajouter un test dans `netbox/tests/test_outils.py`.
3. `synchro.py`, relire le diff, publier sur pi51, `docker compose up -d` dans `~/registre`.
4. Sur pi51, pi31, pi32 : ajouter à `/etc/docker/daemon.json` (en fusionnant avec l'existant)
   `{ "insecure-registries": ["192.168.10.12:5000"] }`, valider le JSON, puis `sudo systemctl reload docker`.
   **Jamais `restart`** : il arrêterait le procédé. Passif d'abord.
5. Même réglage dans Docker Desktop (son redémarrage est sans effet sur la plateforme ; il arrête NetBox : le vérifier
   ensuite).

**Recette** : `docker info` mentionne le registre sur chaque machine ; une image de test arm64 poussée depuis le sas est
tirée par pi32 ; conteneurs inchangés ; `curl http://192.168.10.12:5000/v2/_catalog` répond ; registre de retour après
un redémarrage de pi51 (avec accord) ; 0 écart.

**Retour arrière** : retirer le service par migration, restaurer `daemon.json`, `reload`.

## Lot R : réseau (zones 40 à 70)

Cible : référence §3, D9 et D10 ; schéma, page Cible. Le pare-feu a 4 ports (WAN, VLAN10, VLAN20, VLAN30) : le trunk
se construit sur le port du VLAN20, le port du VLAN30 se libère. Gestes sur pfSense et le commutateur : par
l'administrateur, guidé ; contrôle entre chaque phase. Le procédé et la conduite ne passent pas par le pare-feu
(Modbus interne à pi31, OPC-UA par le commutateur) : seuls les flux routés sont exposés.

0. **Préparation** (sans impact) : sauvegardes NetBox (`pg_dump`), pfSense (export XML) et commutateur, hors git
   (`D:\Documents\Cyber\sauvegardes\`) ; référence de non-régression complétée des flux routés (poste → SCADA 1881,
   OPC-UA 4840, Modbus 502, registre 5000 ; synchro rsync) ; migration NetBox des VLAN 40 à 70. Voie de secours : carte Ethernet du poste (192.168.10.26) sur le port 2 du
   commutateur, en accès VLAN10 (câble débranché en temps normal).
1. **Nouveaux VLAN** (sans impact) : VLAN 40 à 70 créés sur le commutateur, étiquetés sur le seul port du pare-feu
   VLAN20 (qui reste non étiqueté en 20) ; sur pfSense, VLAN 40 à 70 sur la carte du VLAN20, interfaces sans règle.
   Retour arrière : les supprimer.
2. **VLAN30 sur le trunk** (coupure de quelques secondes du routage VLAN30) : interface VLAN30 de pfSense réaffectée
   au sous-VLAN 30 de la carte du trunk (ses règles suivent) ; sur le commutateur, 30 étiqueté sur le port du trunk,
   retiré de l'ancien port. Retour arrière : l'inverse, procédure écrite avant le geste.
3. **VLAN20 étiqueté** (facultatif, même méthode) : plus de port mixte ; le port libéré sert de secours.
4. **Raccordement des Pi** : NetBox d'abord (interface VLAN70 avec IP sans passerelle sur pi31, pi32, pi51 ;
   VLAN40 et 50 sans IP et réseaux macvlan sur pi51) ; VLAN étiquetés sur les ports des Pi ; netplan publié puis
   `sudo netplan try --config-file` (retour automatique sans confirmation), un Pi à la fois : pi32, pi51, pi31. Si l'application
   de netplan fait tomber la VIP ou les réseaux macvlan sur pi32 ou pi51, bascule HA vers pi32 avant pi31 (§5).
   Retour arrière : netplan précédent (copie `.~N~` sur le nœud, et git), `netplan apply`.

**Recette** : à chaque phase, la référence (§4) et les flux routés de la phase 0 sont retrouvés ; en fin de lot,
chaque passerelle `.n.1` répond depuis le nœud qui porte le VLAN, ping entre nœuds en `.70.x`, `derive.py` 0 écart.
Le déplacement des services (registre et VIP en 70, SCADA en 40, fichiers métier en 50) suit, service par service ;
le registre d'abord, avant le lot B.

## Lot V : protection de la VIP (E14)

Constat du lot R (2026-12-01, pi32) : `netplan apply` ou `netplan try` fait retirer par `systemd-networkd` les
adresses posées hors netplan ; sur le maître, la VIP tomberait et le garde-fou de l'agent HA arrêterait les services.
D'ici là : jamais de netplan sur le nœud qui porte la VIP (piège de `CLAUDE.md`).

1. Diagnostic en lecture seule : version de systemd et de netplan, réglages `KeepConfiguration` et
   `ManageForeign*` disponibles, comportement de keepalived à la disparition de la VIP.
2. Essai sur le passif avec la méthode du lot R (adresse témoin sur `eth0.10`, `netplan try` détaché) : réglage
   candidat (par exemple `KeepConfiguration=` sur `eth0.10`, ou adresses étrangères conservées), porté par NetBox
   et généré (fichier versionné par nœud).
3. Si l'adresse témoin survit : déploiement sur le passif, puis sur le maître sans réappliquer netplan, effectif au
   prochain redémarrage ou après bascule.

**Recette** : l'adresse témoin survit à `netplan try` sur le passif ; `derive.py` 0 écart ; procédure HA (§5)
inchangée. **Retour arrière** : retirer le réglage par migration.

**Fait le 2026-12-01** : `critical: true` généré pour l'interface de chaque groupe VRRP (networkd
`KeepConfiguration=true`), sans nouveau champ NetBox ; essais sur pi32 (témoin conservé par `networkctl
reconfigure`, `reload` et lors de la transition) ; actif sur pi32, installé sur pi31 sans application (effectif au
prochain démarrage ou à une application de netplan). Méthode corrigée : `netplan try --config-file`. Actif sur
pi31 depuis son redémarrage du 2026-12-02 (E15).

## Lot H : performances et robustesse de la HA

Point de départ mesuré (2026-12-01, bascule contrôlée) : procédé arrêté ~15 s, coupure vue du poste 21 s (Modbus) et
35 s (OPC-UA) ; l'automate met ~8 s à s'arrêter ; reprise à froid (« Marche » à relancer) ; horloges décalées de
plusieurs secondes. Non testés : débranchement d'un câble, isolement d'un nœud, retour d'un nœud isolé.

Pistes (à trier avec l'administrateur, une à la fois, mesurée avant et après) :

| # | Piste | Gain attendu |
|---|---|---|
| H1 | **Banc de bascule** : script de scénarios (arrêt de l'agent, panne d'un service, redémarrage, câble débranché puis rebranché) avec sondes horodatées et rapport | Mesures reproductibles, non-régression de la HA |
| H2 | **Auto-isolement** : un nœud qui perd sa passerelle ou son voisin (sonde vers `.10.1` et pi51, `track_interface eth0`) passe en FAULT et arrête ses services | Pas de double maître au rebranchement d'un câble (cerveau divisé) |
| H3 | **Témoin tiers** (pi51) pour départager deux nœuds qui ne se voient plus ; VRRP en unicast entre pairs | Décision sûre à deux nœuds |
| H4 | **Arrêt rapide de l'automate** (signal de fin traité, délai d'arrêt réduit) | Bascule plus courte (~8 s gagnées) |
| H5 | **Détection plus rapide** d'une panne de service (événements Docker plutôt que sonde toutes les 10 s, `fall 3`) | Panne de service détectée en quelques secondes au lieu de ~30 s |
| H6 | **Reprise à chaud** : état de l'automate (« Marche », consignes) conservé et rejoué au démarrage | Plus de « Marche » à relancer après bascule (audit H4) |
| H7 | **Simulateur hors de la paire HA** (le procédé physique ne bascule pas dans la réalité) | Bascule réaliste : seul l'automate change de nœud |
| H8 | **Horloges** synchronisées localement (lot D) et journalisation des bascules (alerte) | Chronologies fiables, bascules visibles |

**Recette** : chaque piste retenue améliore la mesure du banc (H1) sans dégrader les autres scénarios ; aucun
doublon d'IP dans aucun scénario ; `derive.py` 0 écart. Les essais de débranchement se font avec l'administrateur,
procédé à l'arrêt ou accepté comme interrompu.

## Lot B : images versionnées

**Étape préalable : registre en VLAN70, dans son propre conteneur** (revue le 2026-12-02 ; principe D11 à
valider : tout service est un conteneur avec sa propre IP dans sa zone, le nœud n'est que le support, adressé en
VLAN10 seulement ; exception : agents système en réseau hôte, comme l'agent HA). Premier essai (registre publié sur
l'IP de pi51 `.70.12`, routage par source) : injoignable depuis le poste (réponses du conteneur routées avant la
traduction d'adresse), voir le journal du 2026-12-02.

0. **Décisions de l'administrateur** : D11 ; plan d'adressage du VLAN70 (proposé : `.1` passerelle, `.10` à `.199`
   services fixes par dizaine de famille, `.224/27` plage macvlan sans recouvrement) ; VIP VRRP maintenue en VLAN10
   (les services portent leurs propres IP mobiles) ; page Cible mise à jour.
1. Référence : D11, §3 (contenu du VLAN70 : services, plus de nœuds), E13 revu ; modop.
2. Outils, avec tests : retrait du routage par source (plus d'IP non principale sur les nœuds).
3. Migration NetBox : plage macvlan du VLAN70 ; registre en `192.168.70.20` sur le réseau `vlan70` (plus de
   publication sur l'hôte) ; adresses `.70.10` à `.12` retirées des nœuds (`eth0.70` reste comme parent).
4. pfSense : vérifier que les règles du VLAN10 laissent les nœuds joindre `.70.20:5000` (un nœud ne joint pas ses
   propres conteneurs macvlan : pi51 passe par le pare-feu) ; sinon une règle « VLAN10 → registre, tcp 5000 ».
5. pi51 : netplan (retrait de `.70.12` et des règles) par installation + `netplan try` (copie de l'ancien) ;
   `creation_vlan.sh` (réseau `vlan70`) ; registre redéployé (`docker compose up -d`, données conservées).
6. pi32 : netplan par la même méthode ; pi31 (maître) : installé sans application.
7. `daemon.json` des trois Pi (`reload`) et Docker Desktop (NetBox à relancer) : `192.168.70.20:5000` seulement.
8. Recette : catalogue joignable depuis le poste, pi31, pi32, pi51 ; image poussée du poste, tirée par pi32 et
   pi51 ; plus d'écoute sur `.10.12` ni `.70.12` ; `derive.py` 0 écart ; chaîne SCADA validée.
9. Schéma (pages réelles), fiche du registre, référence, journal ; fusion et push avec accord.

Retour arrière : migration inverse (registre publié sur `.10.12`) et `docker compose up -d` ; netplan précédent
réinstallé (copie dans `/root/`) puis `netplan try`. HA des services du socle : même modèle que le cluster
fonctionnel (agent par cluster, généré depuis NetBox, sans nœud central) ; témoin tiers au lot H (H3).

1. `configurations/construire_images.sh` : une version explicite par image, tag
   `192.168.70.20:5000/sii/<nom>:<version>`, `docker push` à la place de `docker save`. Une version publiée n'est
   jamais réécrite.
2. Figer `alpine:latest` (serveur FTP, agent de synchro). Traiter `scada-dev` (`fuxa:latest`) : figer ou retirer.
3. Copier dans le registre les images de base et tierces en `linux/arm64` (dont `registry`), et en garder une archive
   `.tar` hors git pour reconstruire pi51.
4. NetBox (migration) : remplacer les images par leur nom complet versionné, service par service.
5. Ordre : SCADA, puis services de données, puis cluster fonctionnel (procédure HA du §5).

**Recette** : chaque conteneur utilise une image du registre, `derive.py` 0 écart, chaîne SCADA validée.

**Retour arrière** : remettre l'ancien nom d'image dans NetBox (images conservées sur les nœuds jusqu'à la fin du lot).

**Fait le 2026-12-02** (journal) : recette conforme. Les anciennes images (`*:latest`, chargées par `.tar`) restent
sur les nœuds ; leur suppression attend l'accord de l'administrateur.

Le chargeur `auto_loader.sh` et le dépôt `~/images` ne sont retirés qu'après la recette du lot C (fait le 2026-12-02).

## Lot C : dépôt local et Ansible

1. Créer le dépôt nu `~/git/sii.git` sur pi51 ; ajouter sur le sas le remote `plateforme`. Copie de travail sur pi51,
   mise à jour par `git pull --ff-only` uniquement : on n'y édite rien.
2. Installer Ansible sur pi51 dans un environnement Python dédié, version figée. Documenter la reconstruction de pi51
   depuis le sas.
3. Clé SSH dédiée de pi51 vers pi31 et pi32 (distincte de la clé de synchro). Mode d'élévation `sudo` : **à décider par
   l'administrateur**.
4. Dossier `ansible/` avec son README :
   - `inventaire/` **généré** par `generer.py` depuis le modèle, versionné et contrôlé par `synchro.py --verifier` ;
   - `socle.yml` : Docker, `daemon.json`, mises à jour automatiques désactivées, réseaux macvlan ;
   - `deployer.yml` : fichiers de `configurations/machines/<nœud>/`, amorçage **sans écrasement**, `pull`, puis `up -d`
     (services simples) ou procédure HA (§5).
5. Netplan et pare-feu restent manuels. Les `.env` ne sont ni créés ni écrasés ; leur absence fait échouer le playbook.
6. Valider par `--syntax-check`, puis `--check --diff` (ses limites avec les tâches de commande sont à noter), puis
   exécution sur pi51, puis sur le cluster fonctionnel.
7. Ajouter à chaque brique existante sa **fiche** et sa classe (référence, §5), à partir du code et de NetBox.

**Recette** : second passage de `socle.yml` sans changement ; une nouvelle version de l'automate déployée en une
commande, sans doublon d'IP ; arrêt propre si le passif échoue (à tester avec un tag inexistant).

**Retour arrière** : `publier.sh` reste utilisable tant que la recette n'est pas acquise.

**Fait le 2026-12-02** (journal) : recettes acquises (socle sans changement au second passage ; agent HA 1.1.1
déployé en une commande, sans doublon d'IP ; arrêt sur tag inexistant avant toute action). Élévation `sudo` :
fichier secret sur pi51 (décision de l'administrateur). Défauts trouvés et corrigés en route : essai à blanc de
Compose aveugle à `insecure-registries` ; arrêt de l'agent HA qui laissait les services en marche (agent 1.1.1).
Recette « nouvelle version de l'automate » faite avec l'agent HA (seul changement réel disponible). Chargeur et
`~/images` retirés. Écarts relevés : E15 (versions hétérogènes), E16 (Ansible et dépôt sur l'hôte pi51).

## Lot D : services de base locaux

Consignes de l'administrateur (2026-12-02) : respecter la page Cible (non exhaustive) ; tout service séparé et en
conteneur, avec sa propre IP dans sa zone (D11), sans lien avec un nœud donné, pour aller vers des clusters
multi-nœuds ; schémas réels (Physique, Logique) mis à jour à chaque étape. Branche `lot-d/services-base`.

| Étape | Contenu | État au 2026-12-02 | Accord nécessaire |
|---|---|---|---|
| D1. DNS | Conteneur `dns` en `192.168.70.53` (dnsmasq) : noms de la plateforme générés depuis NetBox (`sii.internal`), autres noms relayés au résolveur du pare-feu (`.70.1`) | **Déployé** le 2026-12-02 (migration `2026-12-02_services_base.py`, image `sii/dns:1.0.0`) | Donné le 2026-12-02 (23:00 UTC) |
| D2. Temps | Conteneur `temps` en `192.168.70.123` (chrony sans réglage de l'horloge de l'hôte) : source le pare-feu, strate 10 sans source | **Déployé** le 2026-12-02 (même migration ; image `sii/temps:1.0.0`) | Idem |
| D3. Clients | Nœuds : résolveurs `192.168.70.53` puis `192.168.10.1` en secours (`dns` dans NetBox, netplan par `netplan try`, nœud passif d'abord) ; chrony : source `192.168.70.123` (`socle.yml`), sources Ubuntu retirées | **Fait** le 2026-12-02 : migration `2026-12-02_resolveurs_locaux.py`, netplan des trois nœuds, `socle.yml` (fichier Ubuntu renommé, pas supprimé) | Donné le 2026-12-02 (23:00 UTC) |
| D4. Sauvegardes | Registre, SCADA, FTP, dépôt git de pi51, base NetBox : copie hors de pi51, restauration essayée | **Fait** le 2026-12-03 : `configurations/sauvegarder.sh` depuis le poste, 7 copies gardées, essai `--verifier` acquis ; lancement quotidien par une tâche planifiée du poste | Donné le 2026-12-03 |
| D5. Paquets | Tous les paquets d'une réinstallation disponibles sans internet : conteneur `paquets` en `192.168.70.80` (miroir partiel signé d'Ubuntu et de Docker, rempli depuis le poste par `remplir.py`) | **Déployé** le 2026-12-03 (branche `lot-d/paquets`), essai depuis pi32 acquis ; sources des nœuds (`socle.yml`) et mise à jour (O6) en attente | Donné le 2026-12-03 ; fusion à accorder |
| D6. Ansible et dépôt (E16) | Ansible (`.70.50`) et dépôt git (`.70.40`) en conteneurs du VLAN70, hors de l'hôte pi51 | Proposé | Décision d'architecture (recoupe le lot E) |

**Points ouverts** (administrateur, 2026-12-02 vers 23:00 UTC : « on les fera ensuite ») :

| # | Point | Décision attendue |
|---|---|---|
| O1 | D4, sauvegardes hors de pi51 | **Fait** le 2026-12-03 : poste (`D:\Documents\Cyber\sauvegardes\plateforme`) ; un disque USB pourra servir de destination (paramètre du script). Tâche planifiée quotidienne du poste : à créer (premier essai refusé, syntaxe) |
| O2 | D5, paquets d'une réinstallation | **Fait** le 2026-12-03 : conteneur `paquets` (`.70.80`) ; règle pfSense VLAN10 → `.70.80` TCP 80 |
| O3 | D6, Ansible et dépôt git en conteneurs (E16) | Oui ou non, et lien avec le lot E |
| O4 | Domaine `sii.internal` (réservé à l'usage privé) | **Gardé** (2026-12-03) |
| O5 | Paquets copiés dans `~/maj-e15` (pi31, pi32, pi51) | Suppression |
| O6 | ~82 paquets Ubuntu non alignés par nœud (E15 hors Docker et noyau) | Avec D5 |
| O7 | `50-cloud-init.yaml` résiduel sur pi32 et pi51 (surchargé, sans effet) | **Fait** le 2026-12-03 : déplacé dans `/root/50-cloud-init.yaml.avant-o7` ; configuration générée identique, rien à appliquer |
| O8 | Alimentation de pi51 (sous-tension du 2026-12-02) | **Clos** le 2026-12-03 : rien de faible selon l'administrateur ; `throttled=0x0`, 5,11 V, aucune sous-tension depuis le démarrage |
| O9 | Source de temps sans internet (horloge RTC de pi51, GPS) | **Reporté** (2026-12-03) : la plateforme doit fonctionner sans pile RTC, quitte à garder à terme une règle pfSense dédiée (heure d'internet). Pile RTC de pi51 plus tard |
| O10 | Renvoi du domaine `sii.internal` vers `192.168.70.53` dans le résolveur de pfSense (Domain Overrides) : après une panne de `dns`, `systemd-resolved` reste sur le secours `192.168.10.1`, qui ignore les noms de la plateforme | **Fait** le 2026-12-03 : `dig @192.168.10.1 registre.sii.internal` donne `192.168.70.20` depuis les trois nœuds |
| O11 | Règles pfSense du lot D à resserrer : règles NTP en TCP inutiles (NTP est en UDP) ; règles UDP sur tous les ports au lieu de 53 et 123 | **Fait** le 2026-12-02 (vérifié depuis les nœuds) |
| O12 | Sauvegardes au sein de la plateforme (service dédié, disque dédié sur pi51 ou autre) en plus de la copie du poste | À étudier par l'administrateur (2026-12-03) |
| O13 | Redémarrage après coupure de courant : `temps` doit démarrer malgré un fichier PID résiduel ; nœuds sans RTC à recaler ; renvoi `sii.internal` à rétablir dans pfSense ; pi31 maître nominal ; pare-feu à rallumer seul (BIOS) | **En cours** (accord du 2026-12-03) : `temps` 1.0.2 (fichier PID retiré, aucune heure servie sans source), nœuds recalés, pi31 maître. Restent : renvoi `sii.internal` et BIOS du pare-feu (administrateur) ; délai de l'agent HA au démarrage (pi31 en FAULT tant que Docker n'est pas prêt) à proposer ; « Marche » à la reprise |

**Pause du 2026-12-03 (14:45 UTC), état pour la reprise** :
- `main` : D1 à D4 et O1, O4, O7, O8, O10. Branche `lot-d/paquets` (poussée sur origin et plateforme, pi51
  `~/sii` dessus) : D5 déployé, essai acquis ; fusion à accorder.
- Prochaines étapes, chacune avec l'accord de l'administrateur : `socle.yml` (sources apt locales, Docker bloqué),
  pi32 d'abord ; O6 (141 paquets, noyau 1024, redémarrages : pi32, pi51, puis bascule pour pi31) ; O5 après O6 ;
  O3 ensuite (décision d'architecture).
- Coupure de courant du 2026-12-03 (pare-feu et Pi) : heure des nœuds au 27 juillet (pas de RTC), `temps` bloqué
  par son fichier PID, renvoi `sii.internal` absent du pare-feu, pi32 maître, procédé à l'arrêt (journal). À traiter
  avant la reprise (O13).
- Avant de reprendre : contrôles du §4 (référence), dernières entrées du journal. Le dépôt `paquets` contient les
  index du 2026-12-03 : relancer `remplir.py` si la reprise est éloignée (index périmés, paquets plus récents).

Le lien `vers_iaac.py` → GitHub est reporté au lot E (pas d'interface web sur le dépôt nu). Les images tierces sont
déjà dans le registre (lot B).

**Règles pfSense** (administrateur ; filtrage à l'entrée) :

| Onglet | Source | Destination | Port |
|---|---|---|---|
| VLAN10 | pi31, pi32, pi51 | `192.168.70.53` | UDP et TCP 53 |
| VLAN10 | pi31, pi32, pi51 | `192.168.70.123` | UDP 123 |
| WAN | poste `192.168.1.26` | `192.168.70.53` | UDP et TCP 53 (essais) |
| VLAN70 | `192.168.70.53` | `192.168.70.1` (pare-feu) | UDP et TCP 53 |
| VLAN70 | `192.168.70.123` | `192.168.70.1` (pare-feu) | UDP 123 |

**D1 et D2, déroulé** : sauvegarde NetBox ; migration ; `synchro.py`, relecture (compose, `dns/hotes/sii.hosts`,
matrice de flux) ; commit, `git push plateforme` ; sur pi51 `deployer.yml --limit pi51` (classe A : `up -d`, aucun
autre service touché).

**Recette D1 et D2** : depuis chaque nœud, `dig @192.168.70.53 registre.sii.internal` et un nom d'internet ;
`chronyd -Q "server 192.168.70.123 iburst"` donne un écart sous 50 ms ; arrêt du conteneur `dns` ou `temps` sans effet
sur le procédé ; `derive.py` 0 écart ; chaîne SCADA validée.

**Recette D3** : résolution et heure des nœuds par les services locaux (`resolvectl`, `chronyc sources`), VIP
conservée pendant `netplan try` (lot V) ; arrêt de `dns` : les nœuds passent au secours.

**Fait le 2026-12-02** (journal) : recettes D1, D2, D3 acquises. Netplan appliqués par installation du fichier
(ancien gardé dans `/root/…avant-d3`) puis `netplan try` dans une session `ssh -tt`, confirmé par `SIGUSR1`
après contrôle depuis une autre session ; pi32, pi51, puis pi31 maître (VIP conservée). Constat : après une
panne de `dns`, `systemd-resolved` reste sur le secours (O10) ; `systemctl restart systemd-resolved` remet le
DNS local.

**Retour arrière** : D1 et D2, `2026-12-02_services_base.py --retour` puis `docker compose down` dans `~/dns` et
`~/temps` ; D3, `dns` remis à `1.1.1.1`, `8.8.8.8` dans NetBox et sources Ubuntu rétablies.

Schémas réels : page Logique à la mise en service de D1 et D2 (conteneurs `dns` et `temps` de pi51), puis à D3 ; page
Physique seulement si le matériel change.

## Lot E : NetBox, forge et CI sur la plateforme

NetBox, source de vérité, tourne aujourd'hui sur le poste d'administration, hors plateforme.

1. **Décision préalable** : hébergement sur un serveur dédié (recommandé) ou sur pi51, selon la RAM relevée au lot 0.
2. Migrer NetBox : sauvegarde de la base, restauration, `exporter.py --comparer` à 0 écart, ancienne instance arrêtée.
   Secrets de démonstration hors git.
3. Forge locale (Forgejo) et son runner, installés depuis le sas. Les actions des workflows doivent être résolues
   **localement** (`DEFAULT_ACTIONS_URL`), pas depuis internet.
4. CI : deux suites de tests et `synchro.py --verifier`.

## Lot F : coupure d'internet (préparation et répétition)

À lancer à la demande de l'administrateur. La répétition est temporaire et réversible.

1. Avec l'administrateur, bloquer sur pfSense la sortie internet des VLAN 10, 20 et 30. Noter la règle pour revenir.
2. Redémarrer à froid les nœuds ; réinstaller pi32 de zéro ; déployer une nouvelle version ; basculer.
3. Vérifier heure, DNS, registre, dépôt, NetBox, CI.
4. Tout échec : noter la dépendance, rétablir si nécessaire, corriger, rejouer.

**Terminé** quand le scénario passe, avec pour seules exceptions les dépendances acceptées au registre.

## Lot J : journalisation centralisée (Syslog)

Demandé par l'administrateur le 2026-12-02, en fin de chantier. Fonction prévue sur la page Cible (VLAN70).

| Élément | Cible |
|---|---|
| Collecteur | Conteneur `journaux` en `192.168.70.60`, classe B (journaux conservés dans son volume, rotation et durée de conservation à fixer) ; image construite, version figée |
| Sources | Nœuds (journald ou rsyslog vers le collecteur), pare-feu et commutateur (configurés par l'administrateur), conteneurs si utile |
| Flux | Syslog UDP 514 depuis toutes les zones, déclarés dans NetBox (référence §3) |
| Prérequis | Heure commune et noms locaux (lot D) |

**Recette** : un message de chaque source arrive horodaté en UTC ; collecteur arrêté, aucune source ni le procédé
n'est gêné ; sauvegarde et restauration des journaux essayées.

## Lot S : schéma d'architecture

Améliorer `documentation/archi_plateforme.drawio`, aujourd'hui périmé (audit §2.4, S1 à S6). Aucun impact sur la
plateforme.

| Page | Contenu | Source |
|---|---|---|
| Physique (réel) | Matériels, ports, câblage, trunks, pare-feu, poste d'administration | `sii.yaml`, confirmé par l'administrateur pour le câblage |
| Logique (réel) | VLAN, nœuds, conteneurs, IP, VIP, clusters, flux applicatifs | `sii.yaml`, relevés `collecte.sh` |
| Cible | Niveaux ISA-95, zones et conduits, chaîne de déploiement, UNS | `architecture_reference.md` |

- Le réel ne montre que l'existant vérifié. Sur la page Cible, distinguer « existant », « prévu » et « envisagé »
  (VLAN40, en pointillés) par le trait, avec une légende.
- NetBox reste la référence : chaque page porte la date et le commit de sa source. En cas d'écart entre NetBox et le
  terrain, le signaler au lieu de choisir.
- Pages lisibles : une idée par page, mêmes formes et couleurs partout. Conserver le format draw.io non compressé.

**Recette** : fichier XML valide, ouvert dans draw.io par l'administrateur ; chaque nœud, IP et VLAN recoupé avec
`sii.yaml` ; constats S1 à S6 traités un par un ; `documentation/README.md` et suivi d'audit à jour.

## 4. Non-régression et fonctionnement

**Avant** le changement, jouer les contrôles et noter les résultats. **Après**, les rejouer : aucun résultat ne doit se
dégrader.

| Contrôle | Commande ou geste | Quand |
|---|---|---|
| Tests hors ligne | `python -m unittest discover -s tests`, à la racine et dans `netbox/` | Tout changement |
| Cohérence du dépôt | `synchro.py --verifier`, NetBox joignable | Tout changement |
| Conformité des nœuds | `collecte.sh` puis `derive.py` : 0 écart | Plateforme touchée |
| Chaîne de conduite | `verifier_chaine_scada.py` (lecture seule) | Plateforme touchée |
| Commande jusqu'au procédé | `verifier_chaine_scada.py --marche`, avec accord | Automate, simulateur, SCADA, réseau, HA |
| Haute disponibilité | Une seule VIP, services actifs sur le maître seul | Plateforme touchée |
| Bascule dans les deux sens | Avec accord, sans doublon d'IP | Lots A à C si le cluster est touché, lot F |
| Fichiers métier | Dépôt FTP d'un fichier témoin, présence sur le nœud destinataire, puis retrait | Services de données, réseau, pi51 |

- Aucun test automatisé ne couvre la HA ni les fichiers métier : consigner la commande et le résultat observé.
- Un composant nouveau a un test de fonctionnement : nominal, redémarrage, dépendance absente.
- Les recettes de chaque lot s'ajoutent à ces contrôles.
- En cas de régression : arrêter, appliquer le retour arrière, vérifier le retour à la référence, tracer.
- Un lot est clos quand sa recette et ces contrôles sont passés, ou que l'administrateur a accepté par écrit ce qui
  ne l'est pas.

## 5. Procédure de déploiement sur le cluster en HA

Accord de l'administrateur requis : la bascule redémarre le procédé à froid.

1. Vérifier l'état sain et qu'**un seul** nœud porte la VIP `192.168.10.251`. Sinon, arrêter.
2. Passif : fichiers, `docker compose pull`, `docker compose create` (automate, simulateur). Si l'agent change :
   `docker compose up -d` dans `~/ha-cluster`, puis vérifier qu'il reste passif.
3. Vérifier les images et les conteneurs créés, arrêtés. En cas d'échec, arrêter ici.
4. Maître : `docker stop ha-cluster`.
5. Vérifier sur le nouveau maître : VIP, automate et simulateur démarrés ; arrêtés sur l'ancien.
6. Ancien maître : fichiers, `pull`, `create`, puis `docker compose up -d` dans `~/ha-cluster`.
7. Avec accord : « Marche » (`verifier_chaine_scada.py --marche`). Puis `collecte.sh` et `derive.py`.

Pas de retour automatique sur pi31 (`nopreempt`) : retour au nominal par une bascule explicite.

**Retour arrière** : remettre la version précédente dans NetBox et rejouer la procédure.

## 6. Compte rendu attendu à la fin de chaque lot

Court : une ligne par point.

- Fait et vérifié (commande et résultat, avant et après).
- Non vérifié ou supposé.
- Incidents et écarts par rapport à ce document (le corriger dans le même lot).
- Commits, entrée du journal, README mis à jour.
- Décisions attendues de l'administrateur.
