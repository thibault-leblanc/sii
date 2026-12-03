# SCADA de conduite (`scada`, FUXA 1.3.3)

IHM web de conduite du procédé, client OPC-UA de l'automate. Cluster `conduite` (pi51 ; pi52 à venir).

| | |
|---|---|
| Interface | http://192.168.30.10:1881 (depuis le poste d'administration : route par le pare-feu) |
| Réseau | VLAN30, IP 192.168.30.10 (macvlan), dossier `~/scada` sur pi51 |
| Connexion procédé | `OPCUA_RINCAGE` → `opc.tcp://192.168.30.20:4840`, 16 variables (même VLAN : pas de pare-feu traversé) |
| Authentification | **désactivée** (`secureEnabled: false`) : à traiter avec l'audit de sécurité |

## Fichiers

| Fichier | Rôle |
|---|---|
| `Dockerfile` | `frangoteam/fuxa:1.3.3` (version du projet validé) + pilotes `node-opcua`, `modbus-serial` figés. |
| `donnees/project.fuxap.db` | **Projet FUXA de référence** (vues, équipements, variables). |
| `donnees/settings.js`, `donnees/mysettings.json` | Réglages du serveur et de l'IHM. |

Les fichiers de `donnees/` sont déclarés dans NetBox en **amorçage** : déposés dans `~/scada/appdata` **seulement
s'ils sont absents**. Ensuite, le projet vit dans FUXA (modifications faites dans l'éditeur, alarmes, historiques)
et n'est jamais écrasé par une publication.

## Faire évoluer le projet

1. Modifier le projet dans l'éditeur FUXA (http://192.168.30.10:1881/editor).
2. Le rapatrier comme nouvelle référence versionnée :
   ```sh
   scp pi51@192.168.10.12:scada/appdata/project.fuxap.db configurations/conteneurs/scada/donnees/
   git add configurations/conteneurs/scada/donnees/project.fuxap.db && git commit
   ```
3. Pour **imposer** la référence du repo sur pi51 (écrase le projet en place) : arrêter le conteneur, supprimer
   `~/scada/appdata/project.fuxap.db`, republier (`publier.sh --appliquer`), redémarrer.

## Vérifier

```sh
python tests/plateforme/verifier_chaine_scada.py            # remontée des mesures
python tests/plateforme/verifier_chaine_scada.py --marche   # + commande « Marche » contrôlée sur le simulateur
```

## Points connus

- Le projet contient aussi `MBTCP_RINCAGE`, une connexion **Modbus directe vers le simulateur** (192.168.20.10)
  qui court-circuite l'automate (audit P6). Gardée à la demande (projet fonctionnel, amélioration plus tard) ;
  le pare-feu l'autorise (VLAN30 → VLAN20 ouvert).
- Pas encore de haute disponibilité : elle viendra avec pi52 (seconde instance VRRP pour le cluster `conduite`).
- `configurations/conteneurs/scada-dev/` est l'instance de **développement** du poste d'administration (essais),
  pas la référence.

## Fiche de brique

- Rôle : IHM de conduite du procédé.
- Niveau ISA-95 / zone : niveau 2 (supervision) / VLAN30 (cible VLAN40).
- Classe de déploiement : B (persistant).
- Service NetBox / cluster : `scada` / `conduite` (pi51).
- Image et origine : `sii/scada-fuxa`, construite depuis ce dossier sur `frangoteam/fuxa:1.3.3` (FUXA, MIT).
- Flux entrants et sortants : IHM tcp/1881 depuis le poste ; OPC-UA vers l'automate ; Modbus vers le simulateur
  (E2) ; déclarés dans NetBox.
- Données produites et consommées : variables OPC-UA de l'automate ; projet, alarmes et historiques dans
  `~/scada/appdata`.
- Données persistantes, sauvegarde, restauration : `~/scada/appdata`, amorcé depuis `donnees/` s'il est absent,
  jamais écrasé ; sauvegardé par Ansible avant toute recréation (`~/sauvegardes/scada-<date>.tgz`), restauré en
  extrayant l'archive, conteneur arrêté. Copie hors de pi51 :
  `configurations/sauvegarder.sh` (lot D, D4).
- Dépendances, et comportement si elles manquent : automate absent, valeurs figées et connexion en défaut dans
  l'IHM ; le procédé continue.
- Santé : http://192.168.30.10:1881 répond ; `verifier_chaine_scada.py`.
- Test avant publication / contrôle après déploiement : `verifier_chaine_scada.py --marche`, `derive.py` 0 écart.
- Retour arrière : version précédente dans NetBox, `ansible-playbook deployer.yml`, et au besoin restauration de
  la sauvegarde d'`appdata`.
- Écarts à l'architecture de référence : hors de sa zone cible (E13) ; sans authentification (E7) ; accès direct
  au simulateur (E2) ; pas de HA (pi52, E3).
