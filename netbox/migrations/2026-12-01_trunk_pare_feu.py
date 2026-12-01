"""Migration NetBox du 2026-12-01 : trunk du pare-feu, état réel après le lot R phase 1. Relançable sans effet de bord.

    NETBOX_URL=... NETBOX_TOKEN=... python netbox/migrations/2026-12-01_trunk_pare_feu.py

Contenu (modop, lot R ; relevé de l'administrateur, pfSense Interfaces > Assignments, le 2026-12-01) :
- interfaces du pare-feu à leur nom réel : igc0 (WAN), igc1 (VLAN10), igc2 (VLAN20), igc3 (VLAN30) ;
- igc2 : VLAN20 non étiqueté (natif) et VLAN 40 à 70 étiquetés ; sous-interfaces igc2.40 à igc2.70, passerelles
  192.168.n.1 ;
- port7 du commutateur : même chose (VLAN20 natif, 40 à 70 étiquetés).
Les VLAN 40 à 70 passent « actifs » par 2026-12-01_zones_40_a_70.py --actifs.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils"))
from importer import Importeur, connecter  # noqa: E402
from modele import INTERFACE_PHYSIQUE, console_utf8  # noqa: E402

NOMS = {"wan": ("igc0", "WAN"), "vlan10": ("igc1", "VLAN10"), "vlan20": ("igc2", "VLAN20 natif, trunk 40 à 70"),
        "vlan30": ("igc3", "VLAN30")}
NOUVEAUX = (40, 50, 60, 70)


def main():
    console_utf8()
    nb = connecter()
    imp = Importeur(nb, {})
    groupe = nb.ipam.vlan_groups.get(slug="sii").id
    vlan = {v: nb.ipam.vlans.get(vid=v, group_id=groupe).id for v in (20, *NOUVEAUX)}
    pf = nb.dcim.devices.get(name="pare-feu")
    sw = nb.dcim.devices.get(name="commutateur")

    print("Pare-feu : noms réels des interfaces")
    for ancien, (nom, description) in NOMS.items():
        itf = nb.dcim.interfaces.get(device_id=pf.id, name=ancien)
        if itf:
            itf.update({"name": nom, "description": description})
            imp.modifies += 1
            print(f"  ~ pare-feu/{ancien} -> {nom}")

    print("Pare-feu : trunk sur igc2")
    mixte = {"mode": "tagged", "untagged_vlan": vlan[20], "tagged_vlans": [vlan[v] for v in NOUVEAUX]}
    igc2 = imp.assurer(nb.dcim.interfaces, {"device_id": pf.id, "name": "igc2"},
                       {"device": pf.id, "name": "igc2", "type": INTERFACE_PHYSIQUE, **mixte})
    for v in NOUVEAUX:
        sous = imp.assurer(nb.dcim.interfaces, {"device_id": pf.id, "name": f"igc2.{v}"}, {
            "device": pf.id, "name": f"igc2.{v}", "type": "virtual", "parent": igc2.id, "description": f"VLAN{v}",
            "mode": "access", "untagged_vlan": vlan[v], "tagged_vlans": []})
        imp.assurer_ip(f"192.168.{v}.1/24", "dcim.interface", sous.id)

    print("Commutateur : port7 mixte")
    imp.assurer(nb.dcim.interfaces, {"device_id": sw.id, "name": "port7"},
                {"device": sw.id, "name": "port7", **mixte,
                 "description": "pare-feu igc2 : VLAN20 natif, 40 à 70 étiquetés"})

    print(f"Terminé : {imp.crees} création(s), {imp.modifies} modification(s) suivies.")


if __name__ == "__main__":
    main()
