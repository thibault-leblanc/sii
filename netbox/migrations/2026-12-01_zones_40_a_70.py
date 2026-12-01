"""Migration NetBox du 2026-12-01 : VLAN 40 à 70 de la cible (lot R, phase 0). Relançable sans effet de bord.

    NETBOX_URL=... NETBOX_TOKEN=... python netbox/migrations/2026-12-01_zones_40_a_70.py [--actifs]

Contenu (documentation/architecture_reference.md §3, décision D9 ; modop, lot R) :
- VLAN 40 à 70 du groupe « sii », préfixe 192.168.n.0/24 ; plage macvlan .16/28 pour les zones qui hébergeront des
  conteneurs (40 supervision, 50 opérations) ;
- statut « réservé » (reserved) tant que les VLAN n'existent pas sur le pare-feu et le commutateur ; --actifs les passe
  en « actif » (lot R, phase 1).
Aucune interface de nœud n'est créée ici : les Pi sont raccordés à la phase 4.
"""
import ipaddress
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils"))
from importer import Importeur, connecter  # noqa: E402
from modele import console_utf8  # noqa: E402

ZONES = {
    40: ("Réseau Supervision (SCADA, passerelle MQTT), niveau 2", True),
    50: ("Réseau Opérations et données (broker UNS, historien, tableaux de bord, fichiers métier), niveau 3", True),
    60: ("Réseau Postes IHM (clients des niveaux 2 et 3)", False),
    70: ("Réseau Infrastructure SII (NetBox, dépôt, registre, HA, Ansible, DNS, temps)", False),
}


def main():
    console_utf8()
    statut = "active" if "--actifs" in sys.argv else "reserved"
    nb = connecter()
    imp = Importeur(nb, {})
    groupe = nb.ipam.vlan_groups.get(slug="sii")
    macvlan = nb.extras.tags.get(slug="macvlan")

    print(f"VLAN 40 à 70 ({statut})")
    for vid, (description, conteneurs) in ZONES.items():
        nom, prefixe = f"VLAN{vid}", f"192.168.{vid}.0/24"
        vl = imp.assurer(nb.ipam.vlans, {"group_id": groupe.id, "vid": vid},
                         {"group": groupe.id, "vid": vid, "name": nom, "description": description, "status": statut})
        imp.assurer(nb.ipam.prefixes, {"prefix": prefixe},
                    {"prefix": prefixe, "vlan": vl.id, "status": statut, "description": nom})
        if conteneurs:
            plage = ipaddress.ip_network(f"192.168.{vid}.16/28")
            imp.assurer(nb.ipam.ip_ranges, {"start_address": f"{plage.network_address}/24"},
                        {"start_address": f"{plage.network_address}/24", "end_address": f"{plage.broadcast_address}/24",
                         "status": statut, "description": f"IPAM macvlan {nom}", "tags": [macvlan.id]})

    print(f"Terminé : {imp.crees} création(s), {imp.modifies} modification(s) suivies.")


if __name__ == "__main__":
    main()
