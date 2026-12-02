"""Migration NetBox du 2026-12-02 : registre dans son propre conteneur en VLAN70 (décision D11). Relançable.

    NETBOX_URL=... NETBOX_TOKEN=... python netbox/migrations/2026-12-02_registre_conteneur.py

Contenu (référence §3 et D11 ; modop, lot B, étape préalable) :
- VLAN70 : plage macvlan 192.168.70.224/27 (en haut de plage, sans recouvrement avec les services fixes .10 à .199) ;
- registre : interface vlan70 en 192.168.70.20, plus de publication sur l'IP du nœud ; port tcp/5000 rattaché à
  cette IP ;
- nœuds : adresses 192.168.70.10 à .12 retirées (D11 : un nœud n'est adressé qu'en VLAN10 ; eth0.70 reste comme
  parent des conteneurs). Remplace l'usage de 2026-12-02_registre_vlan70.py (publication sur .70.12).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils"))
from importer import Importeur, connecter  # noqa: E402
from modele import console_utf8  # noqa: E402


def main():
    console_utf8()
    nb = connecter()
    imp = Importeur(nb, {})
    groupe = nb.ipam.vlan_groups.get(slug="sii").id
    vlan70 = nb.ipam.vlans.get(vid=70, group_id=groupe)
    macvlan = nb.extras.tags.get(slug="macvlan")

    print("VLAN70 : plage macvlan .224/27")
    imp.assurer(nb.ipam.ip_ranges, {"start_address": "192.168.70.224/24"},
                {"start_address": "192.168.70.224/24", "end_address": "192.168.70.255/24", "status": "active",
                 "description": "IPAM macvlan VLAN70", "tags": [macvlan.id]})

    print("Registre : conteneur en 192.168.70.20")
    registre = nb.virtualization.virtual_machines.get(name="registre")
    ctx = dict(registre.local_context_data)
    compose = {k: v for k, v in dict(ctx["compose"]).items() if k != "ports"}
    if compose != ctx["compose"]:
        ctx["compose"] = compose
        registre.update({"local_context_data": ctx})
        print("  ~ registre : publication sur l'hôte retirée")
    vi = imp.assurer(nb.virtualization.interfaces, {"virtual_machine_id": registre.id, "name": "vlan70"},
                     {"virtual_machine": registre.id, "name": "vlan70", "mode": "access",
                      "untagged_vlan": vlan70.id})
    imp.assurer_ip("192.168.70.20/24", "virtualization.vminterface", vi.id)
    imp.ports({"http": {"proto": "tcp", "ports": [5000], "ip": "192.168.70.20/24",
                        "clients": ["poste-admin", "pi31", "pi32", "pi51"],
                        "description": "API du registre (envoi depuis le poste, tirage par les nœuds)"}},
              ("virtualization.virtualmachine", registre.id))

    print("Nœuds : adresses .70.10 à .12 retirées")
    for adresse in ("192.168.70.10/24", "192.168.70.11/24", "192.168.70.12/24"):
        ip = nb.ipam.ip_addresses.get(address=adresse)
        if ip:
            ip.delete()
            print(f"  - {adresse}")

    print(f"Terminé : {imp.crees} création(s), {imp.modifies} modification(s) suivies.")


if __name__ == "__main__":
    main()
