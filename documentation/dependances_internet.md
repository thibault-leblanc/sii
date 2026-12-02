# Registre des dépendances à internet

Tenu selon le mode opératoire (`modop_chaine_livraison.md`, §2). Une ligne par dépendance ; le statut est mis à jour
quand elle est remplacée. Relevé initial : lot 0, 2026-11-26 (configuration des trois Pi et du dépôt).

| Dépendance | Nœud | Usage | Voie | Remplacement prévu | Statut |
|---|---|---|---|---|---|
| DNS des nœuds (avant : `1.1.1.1`, `8.8.8.8` en direct) | pi31, pi32, pi51 | Exécution | Par le pare-feu | Résolveur local `dns` (`.70.53`, lot D) ; noms d'internet relayés au résolveur du pare-feu, qui dépend d'internet | **Remplacé** le 2026-12-02 (plus d'accès direct) |
| Heure des nœuds (avant : `ntp.ubuntu.com` en NTS, direct) | pi31, pi32, pi51 | Exécution | Par le pare-feu | Serveur local `temps` (`.70.123`, lot D), source le pare-feu (qui dépend d'internet) ; source sans internet à décider (O9) | **Remplacé** le 2026-12-02 (plus d'accès direct) |
| Paquets Ubuntu (`archive`, `security.ubuntu.com`) | pi31, pi32, pi51 | Installation | Direct | Passage par le sas, miroir si besoin (lot D) | En place |
| Paquets Docker (`download.docker.com`) | pi31, pi32, pi51 | Installation | Direct | Idem (lot D, étape D5) ; mise à jour du 2026-12-02 (E15) faite sans internet, par copie des caches apt des nœuds | En place |
| Images de base Docker Hub (`python:3.11.18-slim-trixie`, `alpine:3.24.4`, `frangoteam/fuxa:1.3.3`, `registry:3.1.2`) | Sas | Construction | Sas | Copies dans le registre (`base/...`) et archive hors git (lot B, 2026-12-02) ; build hors ligne au lot F | Copié |
| pip (`requirements.txt` de l'automate et du simulateur) | Sas | Construction | Sas | À décider | En place |
| apk (agent HA, serveur FTP, agent de synchro) | Sas | Construction | Sas | À décider | En place |
| apt dans l'image Python (`gcc`, `libffi-dev`, `libssl-dev`) | Sas | Construction | Sas | À décider | En place |
| npm (`modbus-serial`, `node-opcua`, images SCADA) | Sas | Construction | Sas | À décider | En place |
| Image du registre (`registry:3.1.2`, Docker Hub) | pi51 | Installation | Sas (`docker save`, chargée sur pi51) | Archive `.tar` hors git (lot B) | En place |
| Images NetBox (`netbox-docker`) et pip des outils (`pynetbox`) | Sas | Installation | Sas | Lot E | En place |
| CDN de l'interface `iaac/` (cdnjs `jsoneditor`, unpkg `vis-network`, Google Fonts) | Sas (navigateur) | Exécution | Sas | Copies locales | En place |
| CDN de `netbox/genere/topologie.html` (unpkg `vis-network@9.1.9`) | Sas (navigateur) | Consultation | Sas | Copie locale | En place |
| GitHub (`git push`, liens générés par `vers_iaac.py`) | Sas | Déploiement, documentation | Sas | Dépôt local sur pi51 (`git push plateforme`, lot C, 2026-12-02) pour le déploiement ; forge (lot E) | Déploiement remplacé |
| pip : Ansible (`ansible/requirements.txt`, roues arm64) | pi51 | Installation | Sas (roues téléchargées sur le poste, archivées dans `archives_plateforme\ansible-roues\`) | Archive hors git (lot C) ; miroir au lot D si besoin | En place |

Depuis le lot A (2026-11-26), les trois Pi connaissent le registre local, en `192.168.70.20:5000` depuis le 2026-12-02 (`daemon.json`) ; les
images en service en viennent depuis le lot B, et les archives `.tar` des nœuds sont retirées depuis le lot C (2026-12-02).
