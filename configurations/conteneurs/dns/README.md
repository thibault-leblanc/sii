# Résolveur DNS local (`dns`)

Résolveur de la plateforme (modop, lot D) : répond pour les noms de la plateforme (`<nom>.sii.internal`, ou le nom
court) et relaie les autres au résolveur du pare-feu. Les noms viennent de NetBox : `generer.py` écrit
`hotes/sii.hosts` à côté du compose (une ligne par adresse : équipements, services, VIP) ; dnsmasq relit le dossier
dès qu'un fichier change, sans redémarrage.

| Fichier | Rôle |
|---|---|
| `Dockerfile` | Alpine 3.24.4, `dnsmasq` 2.92_p2-r0 ; sonde de santé (résolution de `registre.sii.internal`) |
| `dnsmasq.conf` | Domaine `sii.internal`, noms lus dans `/hotes`, relais vers `192.168.70.1`, journal sur la sortie standard |

Nommage : un propriétaire à une seule adresse porte son nom ; à plusieurs, chaque adresse porte `<nom>-vlan<n>` et le
nom seul va à l'adresse principale (sinon celle du VLAN10, sinon la première). Exemple : `api-rincage-vlan30`.

## Fiche de brique

- Rôle : résoudre les noms de la plateforme sans internet ; relayer les autres noms tant qu'internet existe.
- Niveau ISA-95 / zone : transverse (socle) / Infrastructure SII, VLAN70.
- Classe de déploiement : A (sans état : tout vient de l'image et de NetBox).
- Service NetBox / cluster : `dns` / `infra` (pi51), `192.168.70.53`.
- Image et origine : `sii/dns`, construite depuis ce dossier ; dnsmasq (GPL).
- Flux entrants et sortants : DNS UDP et TCP 53 depuis les nœuds et le poste ; vers le résolveur du pare-feu (UDP 53).
  Déclarés dans NetBox.
- Données produites et consommées : `hotes/sii.hosts`, généré depuis NetBox.
- Données persistantes, sauvegarde, restauration : aucune.
- Dépendances, et comportement si elles manquent : pare-feu injoignable, seuls les noms de la plateforme répondent.
  Service arrêté : les nœuds passent au secours `192.168.10.1` (pare-feu) pour les noms d'internet, sans les noms
  de la plateforme ; le procédé n'est pas touché (il n'utilise que des adresses). Au retour du service,
  `systemd-resolved` reste sur le secours tant qu'il répond : `sudo systemctl restart systemd-resolved`, ou renvoi
  de `sii.internal` vers `.70.53` dans pfSense (modop, lot D, O10).
- Santé : `nslookup registre.sii.internal 192.168.70.53` ; sonde Docker `healthy`.
- Test avant publication / contrôle après déploiement : essai sur le poste (noms courts et complets, recherche
  inverse, nom inconnu, relecture à chaud d'un fichier remplacé) ; après déploiement, résolution depuis chaque nœud,
  `derive.py` 0 écart.
- Retour arrière : version précédente dans NetBox puis `ansible-playbook deployer.yml` ; nœuds remis sur leurs
  anciens résolveurs (netplan, depuis NetBox).
- Écarts à l'architecture de référence : sans DNSSEC ni authentification (E7) ; une seule instance sur le nœud
  d'infrastructure unique (E8). Sans état et à sa propre adresse : une seconde instance sur un autre nœud (pi52) ne
  demande qu'un service de plus dans NetBox.
