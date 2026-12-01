"""Migration NetBox du 2026-12-01 : raccordement des Pi aux zones 40, 50, 70 (lot R, phase 4). Relançable sans effet de bord.

    NETBOX_URL=... NETBOX_TOKEN=... python netbox/migrations/2026-12-01_pi_zones.py

Contenu (modop, lot R phase 4 ; référence §3, D9) :
- pi31, pi32 : VLAN70 sur le trunk eth0, eth0.70 en 192.168.70.10 / .11, sans passerelle (route par défaut sur
  le VLAN10) ;
- pi51 : VLAN 40, 50, 70 sur le trunk eth0 ; eth0.40 et eth0.50 sans IP (parents des réseaux macvlan vlan40 et
  vlan50, générés) ; eth0.70 en 192.168.70.12, sans passerelle ;
- commutateur : ports 3 et 4 + VLAN70 étiqueté, port 5 + VLAN 40, 50, 70 étiquetés.
Aucun service n'est déplacé ici.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils"))
from importer import Importeur, connecter  # noqa: E402
from modele import console_utf8  # noqa: E402

NOEUDS = {  # noeud: (port du commutateur, VLAN étiquetés du trunk, {sous-interface: IP ou None})
    "pi31": ("port3", (10, 20, 30, 70), {70: "192.168.70.10/24"}),
    "pi32": ("port4", (10, 20, 30, 70), {70: "192.168.70.11/24"}),
    "pi51": ("port5", (10, 20, 30, 40, 50, 70), {40: None, 50: None, 70: "192.168.70.12/24"}),
}


def main():
    console_utf8()
    nb = connecter()
    imp = Importeur(nb, {})
    groupe = nb.ipam.vlan_groups.get(slug="sii").id
    vlan = {v: nb.ipam.vlans.get(vid=v, group_id=groupe).id for v in (10, 20, 30, 40, 50, 70)}
    sw = nb.dcim.devices.get(name="commutateur")

    for noeud, (port, vlans, sous) in NOEUDS.items():
        print(f"{noeud} : trunk {vlans}")
        dev = nb.dcim.devices.get(name=noeud)
        trunk = {"mode": "tagged", "untagged_vlan": None, "tagged_vlans": [vlan[v] for v in vlans]}
        eth0 = imp.assurer(nb.dcim.interfaces, {"device_id": dev.id, "name": "eth0"},
                           {"device": dev.id, "name": "eth0", **trunk})
        imp.assurer(nb.dcim.interfaces, {"device_id": sw.id, "name": port},
                    {"device": sw.id, "name": port, **trunk})
        for v, ip in sous.items():
            itf = imp.assurer(nb.dcim.interfaces, {"device_id": dev.id, "name": f"eth0.{v}"}, {
                "device": dev.id, "name": f"eth0.{v}", "type": "virtual", "parent": eth0.id,
                "mode": "access", "untagged_vlan": vlan[v], "tagged_vlans": []})
            if ip:
                imp.assurer_ip(ip, "dcim.interface", itf.id)

    print(f"Terminé : {imp.crees} création(s), {imp.modifies} modification(s) suivies.")


if __name__ == "__main__":
    main()
