# 📥 Serveur FTP (ingestion des données)

Serveur FTP léger (`vsftpd`, Alpine), exposé sur un VLAN par macvlan, pour que les équipements y déposent
leurs fichiers.

## Fonctionnement

* Utilisateur créé au démarrage depuis `FTP_USER` et `FTP_PASS`.
* Fichiers reçus dans le volume `/partage`, la racine FTP du VLAN sur l'hôte.
* Ports passifs 21000-21010.

## Déploiement

Le compose est généré depuis NetBox (`netbox/README.md`). Le mot de passe est lu dans le fichier `.env` du
dossier du service sur `pi51` (`FTP_PASS=…`, droits 600) : il n'est stocké ni dans NetBox ni dans git.

Construction de l'image :

```bash
sh configurations/construire_images.sh serveur-ftp
```

⚠️ La racine FTP (`~/donnees/vlanXX`) n'est pas le dossier synchronisé (`~/donnees/vlanXX/donnees`) :
un fichier déposé à la racine n'est pas répliqué (audit D8).

## Fiche de brique

- Rôle : ingestion des fichiers déposés par les équipements, un serveur par VLAN.
- Niveau ISA-95 / zone : niveau 2 / VLAN20 et VLAN30 (cible VLAN50).
- Classe de déploiement : B (persistant).
- Service NetBox / cluster : `donnees-vlan-20`, `donnees-vlan-30` / `infra` (pi51).
- Image et origine : `sii/serveur-ftp`, construite depuis ce dossier sur `alpine:3.24.4` (vsftpd 3.0.5, GPL).
- Flux entrants et sortants : FTP tcp/21 et 21000-21010, déclarés dans NetBox.
- Données produites et consommées : fichiers dans `~/donnees/vlanXX` sur pi51 (source unique, répliquée par
  `agent-sync`).
- Données persistantes, sauvegarde, restauration : `~/donnees/vlanXX`, sauvegardé par Ansible avant toute
  recréation (`~/sauvegardes/`) ; répliques sur pi31 et pi32 (`donnees/` seulement). Sauvegarde hors de pi51 : lot D.
- Dépendances, et comportement si elles manquent : `.env` (mot de passe) obligatoire, sinon le déploiement s'arrête.
- Santé : conteneur en marche, port 21 ouvert (pas de sonde répétée : une connexion toutes les 0,5 s l'a fait
  redémarrer).
- Test avant publication / contrôle après déploiement : version de vsftpd dans l'image ; dépôt d'un fichier puis
  réplication ; `derive.py` 0 écart.
- Retour arrière : version précédente dans NetBox, `ansible-playbook deployer.yml`.
- Écarts à l'architecture de référence : hors de sa zone cible (E13) ; FTP en clair (E7) ; racine non répliquée
  (D8) ; artefacts anciens dans le dépôt VLAN20 (E11).
