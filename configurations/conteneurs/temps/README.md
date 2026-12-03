# Serveur de temps local (`temps`)

Serveur NTP de la plateforme (modop, lot D). `chronyd -x` ne règle pas l'horloge de l'hôte (aucun droit
particulier) : il suit l'écart entre l'horloge et sa source et sert l'heure corrigée. Source : le pare-feu
(passerelle du VLAN70), à l'heure d'internet. Sans source, il ne sert pas d'heure (réponse « non synchronisé ») :
les nœuds gardent leur horloge plutôt que de prendre celle de pi51, fausse après une coupure de courant (1.0.2, O13).

| Fichier | Rôle |
|---|---|
| `Dockerfile` | Alpine 3.24.4, `chrony` 4.8-r7 ; fichier PID résiduel retiré au démarrage (1.0.1) ; sonde de santé (`chronyc tracking`) |
| `chrony.conf` | Source `192.168.70.1`, sans heure de secours, clients `192.168.0.0/16` |

## Fiche de brique

- Rôle : donner la même heure à tous les nœuds, sans internet.
- Niveau ISA-95 / zone : transverse (socle) / Infrastructure SII, VLAN70.
- Classe de déploiement : A (sans état).
- Service NetBox / cluster : `temps` / `infra` (pi51), `192.168.70.123`.
- Image et origine : `sii/temps`, construite depuis ce dossier ; chrony (GPL).
- Flux entrants et sortants : NTP UDP 123 depuis les nœuds ; vers le pare-feu (UDP 123). Déclarés dans NetBox.
- Données produites et consommées : aucune.
- Données persistantes, sauvegarde, restauration : aucune (dérive recalculée au démarrage).
- Dépendances, et comportement si elles manquent : pare-feu injoignable, aucune heure servie (« non synchronisé »),
  chaque nœud garde sa propre horloge et se recale au retour de la source. Service arrêté : chaque nœud garde sa propre horloge, le procédé n'est pas touché.
- Santé : `chronyc -n tracking` dans le conteneur ; depuis un nœud, `chronyc sources` montre `192.168.70.123`.
- Test avant publication / contrôle après déploiement : essai sur le poste (source suivie, heure servie à un client
  de test ; `docker kill` puis `docker start` : chronyd redémarre ; source injoignable : réponse « non synchronisé »,
  leap 3) ; après déploiement, source choisie par chaque nœud, `derive.py` 0 écart.
- Retour arrière : version précédente dans NetBox puis `ansible-playbook deployer.yml` ; nœuds remis sur leurs
  sources précédentes.
- Écarts à l'architecture de référence : source de temps encore dépendante d'internet (par le pare-feu) ; source sans
  internet à décider (horloge RTC de pi51, récepteur GPS) ; une seule instance (E8).
