"""Migration NetBox du 2026-12-03 : dépôt de paquets local (modop, lot D, étape D5). Relançable.

    NETBOX_URL=... NETBOX_TOKEN=... python netbox/migrations/2026-12-03_paquets.py [--retour]

Contenu (D11 : un service = un conteneur avec sa propre IP dans sa zone) :
- `paquets` : miroir partiel signé d'Ubuntu et de Docker (darkhttpd) en 192.168.70.80 (VLAN70), classe B : le
  dépôt (`~/paquets/depot`, lecture seule) est rempli depuis le poste (`remplir.py`), qui en garde la copie ;
- flux : nœuds → paquets, TCP 80 (port `apt`).
--retour : retire le service et son adresse.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils"))
from importer import Importeur, connecter  # noqa: E402
from modele import console_utf8  # noqa: E402

NOM, IP = "paquets", "192.168.70.80/24"
DESCRIPTION = "Dépôt de paquets local (miroir partiel signé d'Ubuntu et de Docker), rempli depuis le poste"
CONTEXTE = {"source": "configurations/conteneurs/paquets", "chemin": "paquets", "classe": "B",
            "compose": {"service": "paquets", "image": "192.168.70.20:5000/sii/paquets:1.0.0",
                        "container_name": "paquets", "restart": "unless-stopped", "volumes": ["./depot:/depot:ro"]}}
PORTS = {"apt": {"proto": "tcp", "ports": [80], "clients": ["pi31", "pi32", "pi51"],
                 "description": "Paquets Ubuntu et Docker des nœuds (apt, HTTP)"}}


def main():
    console_utf8()
    nb = connecter()
    infra = nb.virtualization.clusters.get(name="infra")
    if "--retour" in sys.argv:
        ip = nb.ipam.ip_addresses.get(address=IP)
        if ip:
            ip.delete()
            print(f"  - {IP}")
        vm = nb.virtualization.virtual_machines.get(name=NOM, cluster_id=infra.id)
        if vm:
            vm.delete()  # emporte son interface et ses ports
            print(f"  - service {NOM}")
        return

    imp = Importeur(nb, {})
    vlan70 = nb.ipam.vlans.get(vid=70, group_id=nb.ipam.vlan_groups.get(slug="sii").id)
    role = nb.dcim.device_roles.get(slug="conteneur")
    vm = imp.assurer(nb.virtualization.virtual_machines, {"name": NOM, "cluster_id": infra.id}, {
        "name": NOM, "cluster": infra.id, "role": role.id, "status": "active",
        "description": DESCRIPTION, "local_context_data": CONTEXTE})
    vi = imp.assurer(nb.virtualization.interfaces, {"virtual_machine_id": vm.id, "name": "vlan70"},
                     {"virtual_machine": vm.id, "name": "vlan70", "mode": "access", "untagged_vlan": vlan70.id})
    imp.assurer_ip(IP, "virtualization.vminterface", vi.id)
    imp.ports(PORTS, ("virtualization.virtualmachine", vm.id))
    print(f"Terminé : {imp.crees} création(s), {imp.modifies} modification(s) suivies.")


if __name__ == "__main__":
    main()
