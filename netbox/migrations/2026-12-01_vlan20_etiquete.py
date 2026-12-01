"""Migration NetBox du 2026-12-01 : trunk du pare-feu entièrement étiqueté (lot R, phase 3). Relançable sans effet de bord.

    NETBOX_URL=... NETBOX_TOKEN=... python netbox/migrations/2026-12-01_vlan20_etiquete.py

Contenu (journal du 2026-12-01, lot R phase 3) :
- passerelle 192.168.20.1 sur igc2.20 (interface VLAN20 de pfSense réaffectée d'igc2 au VLAN 20 étiqueté d'igc2) ;
- igc2 et port7 : trunk étiqueté 20, 30, 40 à 70, sans VLAN natif ;
- port8 libre (retiré du VLAN30 par l'administrateur) ; câble igc3 - port8 conservé.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils"))
from importer import Importeur, connecter  # noqa: E402
from modele import console_utf8  # noqa: E402

ETIQUETES = (20, 30, 40, 50, 60, 70)


def main():
    console_utf8()
    nb = connecter()
    imp = Importeur(nb, {})
    groupe = nb.ipam.vlan_groups.get(slug="sii").id
    vlan = {v: nb.ipam.vlans.get(vid=v, group_id=groupe).id for v in ETIQUETES}
    pf = nb.dcim.devices.get(name="pare-feu")
    sw = nb.dcim.devices.get(name="commutateur")
    trunk = {"mode": "tagged", "untagged_vlan": None, "tagged_vlans": [vlan[v] for v in ETIQUETES]}

    print("Pare-feu : VLAN20 étiqueté sur igc2")
    igc2 = imp.assurer(nb.dcim.interfaces, {"device_id": pf.id, "name": "igc2"},
                       {"device": pf.id, "name": "igc2", "description": "trunk 20 à 70", **trunk})
    sous = imp.assurer(nb.dcim.interfaces, {"device_id": pf.id, "name": "igc2.20"}, {
        "device": pf.id, "name": "igc2.20", "type": "virtual", "parent": igc2.id, "description": "VLAN20",
        "mode": "access", "untagged_vlan": vlan[20], "tagged_vlans": []})
    imp.assurer_ip("192.168.20.1/24", "dcim.interface", sous.id)

    print("Commutateur : port7 étiqueté, port8 libre")
    imp.assurer(nb.dcim.interfaces, {"device_id": sw.id, "name": "port7"},
                {"device": sw.id, "name": "port7", **trunk, "description": "trunk pare-feu igc2 : 20 à 70"})
    imp.assurer(nb.dcim.interfaces, {"device_id": sw.id, "name": "port8"},
                {"device": sw.id, "name": "port8", "mode": None, "untagged_vlan": None, "tagged_vlans": [],
                 "description": "libre (ancien VLAN30), câble vers igc3"})

    print(f"Terminé : {imp.crees} création(s), {imp.modifies} modification(s) suivies.")


if __name__ == "__main__":
    main()
