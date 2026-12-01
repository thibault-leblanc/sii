"""Migration NetBox du 2026-12-01 : VLAN30 sur le trunk du pare-feu (lot R, phase 2). Relançable sans effet de bord.

    NETBOX_URL=... NETBOX_TOKEN=... python netbox/migrations/2026-12-01_vlan30_sur_trunk.py

Contenu (journal du 2026-12-01, lot R phase 2) :
- passerelle 192.168.30.1 sur igc2.30 (interface VLAN30 de pfSense réaffectée d'igc3 au sous-VLAN 30 d'igc2) ;
- igc2 et port7 : VLAN20 natif, 30 et 40 à 70 étiquetés ;
- igc3 libre (câble vers port8 conservé ; port8 encore en accès VLAN30, à vider en fin de lot) ;
- port2 du commutateur redéclaré : accès VLAN10, voie de secours du poste d'administration (carte Ethernet
  192.168.10.26, câble débranché en temps normal). Il avait été retiré à tort le 2026-11-26 (« rien de branché »).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils"))
from importer import Importeur, connecter  # noqa: E402
from modele import INTERFACE_PHYSIQUE, console_utf8  # noqa: E402

ETIQUETES = (30, 40, 50, 60, 70)


def main():
    console_utf8()
    nb = connecter()
    imp = Importeur(nb, {})
    groupe = nb.ipam.vlan_groups.get(slug="sii").id
    vlan = {v: nb.ipam.vlans.get(vid=v, group_id=groupe).id for v in (10, 20, *ETIQUETES)}
    pf = nb.dcim.devices.get(name="pare-feu")
    sw = nb.dcim.devices.get(name="commutateur")
    mixte = {"mode": "tagged", "untagged_vlan": vlan[20], "tagged_vlans": [vlan[v] for v in ETIQUETES]}

    print("Pare-feu : VLAN30 sur igc2")
    igc2 = imp.assurer(nb.dcim.interfaces, {"device_id": pf.id, "name": "igc2"},
                       {"device": pf.id, "name": "igc2", "description": "VLAN20 natif, trunk 30 et 40 à 70", **mixte})
    sous = imp.assurer(nb.dcim.interfaces, {"device_id": pf.id, "name": "igc2.30"}, {
        "device": pf.id, "name": "igc2.30", "type": "virtual", "parent": igc2.id, "description": "VLAN30",
        "mode": "access", "untagged_vlan": vlan[30], "tagged_vlans": []})
    imp.assurer_ip("192.168.30.1/24", "dcim.interface", sous.id)
    imp.assurer(nb.dcim.interfaces, {"device_id": pf.id, "name": "igc3"},
                {"device": pf.id, "name": "igc3", "mode": None, "untagged_vlan": None, "tagged_vlans": [],
                 "description": "libre (ancien VLAN30), câble vers port8"})

    print("Commutateur : port7 avec le 30, port2 de secours")
    imp.assurer(nb.dcim.interfaces, {"device_id": sw.id, "name": "port7"},
                {"device": sw.id, "name": "port7", **mixte,
                 "description": "pare-feu igc2 : VLAN20 natif, 30 et 40 à 70 étiquetés"})
    imp.assurer(nb.dcim.interfaces, {"device_id": sw.id, "name": "port2"}, {
        "device": sw.id, "name": "port2", "type": INTERFACE_PHYSIQUE, "mode": "access", "untagged_vlan": vlan[10],
        "tagged_vlans": [], "description": "Secours : poste d'administration en VLAN10 (192.168.10.26), câble débranché"})

    print(f"Terminé : {imp.crees} création(s), {imp.modifies} modification(s) suivies.")


if __name__ == "__main__":
    main()
