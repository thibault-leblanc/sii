# Dépôt de paquets local (`paquets`)

Miroir partiel des dépôts Ubuntu et Docker (modop, lot D, D5) : tous les paquets installés sur les nœuds, dans leur
version la plus récente et leur version installée, sont disponibles sans internet, pour une réinstallation ou une
mise à jour. Les index sont ceux des dépôts officiels, inchangés : apt vérifie leurs signatures comme avec internet
(pas de `trusted=yes`).

| Fichier | Rôle |
|---|---|
| `Dockerfile` | Alpine 3.24.4, `darkhttpd` 1.17-r0 (serveur de fichiers statiques) ; sonde de santé |
| `remplir.py` | Remplissage sur le poste (sas) : index officiels, paquets utiles, sommes SHA256 vérifiées ; relançable |

## Remplir et publier (poste)

```sh
cd <repo>/hors_git/paquets          # hors git ; la copie du poste sert aussi de sauvegarde
for n in pi31:10 pi32:11 pi51:12; do h=${n%%:*}; ssh $h@192.168.10.${n##*:} \
  "dpkg-query -W -f '\${db:Status-Abbrev}\${Package} \${Version}\n' | sed -n 's/^ii *//p'" > listes/$h.txt; done
python <repo>/configurations/conteneurs/paquets/remplir.py depot listes/*.txt
tar -C depot -cf - . | ssh pi51@192.168.10.12 'mkdir -p ~/paquets/depot && tar -C ~/paquets/depot -xf -'
```

Choix des paquets : Ubuntu, version la plus récente (hors backports) de chaque paquet installé et ses dépendances,
plus la version installée si l'index la contient encore ; Docker, versions installées seulement (figées). Les index
copiés sont ceux qu'apt lit sur les nœuds (`Packages`, traductions, `cnf`, `dep11`, et `by-hash`).

L'index Docker officiel annonce des versions plus récentes que celles copiées : `socle.yml` bloque les paquets
Docker à leur version installée (`hold`). darkhttpd ne gère pas le « pipelining » HTTP : apt le désactive seul
(avertissement sans effet).

## Fiche de brique

- Rôle : rendre les paquets des nœuds disponibles sans internet (réinstallation, mises à jour alignées).
- Niveau ISA-95 / zone : transverse (socle) / Infrastructure SII, VLAN70.
- Classe de déploiement : B (données : `~/paquets/depot`, monté en lecture seule, rempli depuis le poste).
- Service NetBox / cluster : `paquets` / `infra` (pi51), `192.168.70.80`, port `apt` (TCP 80).
- Image et origine : `sii/paquets`, construite depuis ce dossier ; darkhttpd (ISC).
- Flux entrants et sortants : HTTP 80 depuis les nœuds (déclaré dans NetBox) ; aucun flux sortant. Le poste dépose
  le dépôt par SSH sur pi51.
- Données produites et consommées : index et paquets `.deb` (Ubuntu `resolute`, Docker `stable`, arm64).
- Données persistantes, sauvegarde, restauration : `~/paquets/depot` ; la copie de référence est celle du poste
  (`hors_git/paquets/depot` du dépôt, sur le poste) ; restauration = nouvelle copie depuis le poste.
- Dépendances, et comportement si elles manquent : aucune en service. Service arrêté : `apt` échoue sur les nœuds
  (aucun effet sur le procédé).
- Santé : `curl -sI http://192.168.70.80/ubuntu/dists/resolute/InRelease` ; sonde Docker `healthy`.
- Test avant publication / contrôle après déploiement : `tests/test_paquets.py` (versions, choix des paquets) ;
  depuis un nœud, `apt-get update` et `apt-get -s dist-upgrade` sur le dépôt local, sans erreur de signature ni
  paquet manquant.
- Retour arrière : sources d'internet rétablies sur les nœuds (fichiers `.desactive` renommés, `sii.sources`
  retiré) ; `2026-12-03_paquets.py --retour`.
- Écarts à l'architecture de référence : HTTP sans authentification (E7) ; instance unique (E8). Les index signés
  ont une durée de vie : sans internet, les mises à jour s'arrêtent à la date du dernier remplissage.
