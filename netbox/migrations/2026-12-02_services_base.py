"""Migration NetBox du 2026-12-02 : services de base locaux, DNS et temps (modop, lot D, étapes 1 et 2). Relançable.

    NETBOX_URL=... NETBOX_TOKEN=... python netbox/migrations/2026-12-02_services_base.py [--retour]

Contenu (référence §3 et D11 : un service = un conteneur avec sa propre IP dans sa zone) :
- `dns` : résolveur dnsmasq en 192.168.70.53 (VLAN70), classe A ; noms de la plateforme générés depuis NetBox
  (`hotes_dns`), le reste relayé au résolveur du pare-feu ;
- `temps` : serveur chrony en 192.168.70.123 (VLAN70), classe A ; source : le pare-feu ;
- flux déclarés : nœuds et poste → DNS 53 ; nœuds → temps 123 ; dns et temps → pare-feu (53, 123).
Les nœuds ne s'en servent qu'à l'étape suivante (netplan et chrony, avec l'accord de l'administrateur).
--retour : retire les deux services, leurs adresses et les ports ajoutés au pare-feu.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils"))
from importer import Importeur, connecter, parent_de  # noqa: E402
from modele import console_utf8  # noqa: E402

REGISTRE = "192.168.70.20:5000/sii"
SERVICES = {
    "dns": {
        "description": "Résolveur DNS local (dnsmasq) : noms de la plateforme depuis NetBox, le reste par le pare-feu",
        "ip": "192.168.70.53/24",
        "contexte": {"source": "configurations/conteneurs/dns", "chemin": "dns", "classe": "A",
                     "hotes_dns": "hotes/sii.hosts",
                     "compose": {"service": "dns", "image": f"{REGISTRE}/dns:1.0.0", "container_name": "dns",
                                 "restart": "unless-stopped", "volumes": ["./hotes:/hotes:ro"]}},
        "ports": {"dns": {"proto": "udp", "ports": [53], "clients": ["pi31", "pi32", "pi51", "poste-admin"],
                          "description": "Résolution des noms (sii.internal, relais du reste)"},
                  "dns-tcp": {"proto": "tcp", "ports": [53], "clients": ["pi31", "pi32", "pi51", "poste-admin"],
                              "description": "Résolution des noms, réponses longues"}},
    },
    "temps": {
        "description": "Serveur de temps local (chrony, sans réglage de l'horloge de l'hôte), source : le pare-feu",
        "ip": "192.168.70.123/24",
        "contexte": {"source": "configurations/conteneurs/temps", "chemin": "temps", "classe": "A",
                     "compose": {"service": "temps", "image": f"{REGISTRE}/temps:1.0.0", "container_name": "temps",
                                 "restart": "unless-stopped"}},
        "ports": {"ntp": {"proto": "udp", "ports": [123], "clients": ["pi31", "pi32", "pi51"],
                          "description": "Heure des nœuds"}},
    },
}
PORTS_PARE_FEU = {
    "dns": {"proto": "udp", "ports": [53], "clients": ["dns"],
            "description": "Résolveur du pare-feu, relais du DNS local (règle sur l'onglet VLAN70)"},
    "ntp": {"proto": "udp", "ports": [123], "clients": ["temps"],
            "description": "Heure du pare-feu, source du serveur de temps local (règle sur l'onglet VLAN70)"},
}


def main():
    console_utf8()
    nb = connecter()
    imp = Importeur(nb, {})
    infra = nb.virtualization.clusters.get(name="infra")
    pare_feu = nb.dcim.devices.get(name="pare-feu")

    if "--retour" in sys.argv:
        for pnom in PORTS_PARE_FEU:
            for s in nb.ipam.services.filter(name=pnom):
                if parent_de(dict(s)) == ("dcim.device", pare_feu.id):
                    s.delete()
                    print(f"  - port {pnom} du pare-feu")
        for snom, d in SERVICES.items():
            ip = nb.ipam.ip_addresses.get(address=d["ip"])
            if ip:
                ip.delete()
                print(f"  - {d['ip']}")
            vm = nb.virtualization.virtual_machines.get(name=snom, cluster_id=infra.id)
            if vm:
                vm.delete()  # emporte ses interfaces et ses ports
                print(f"  - service {snom}")
        return

    groupe = nb.ipam.vlan_groups.get(slug="sii").id
    vlan70 = nb.ipam.vlans.get(vid=70, group_id=groupe)
    role = nb.dcim.device_roles.get(slug="conteneur")
    for snom, d in SERVICES.items():
        print(f"Service {snom}")
        vm = imp.assurer(nb.virtualization.virtual_machines, {"name": snom, "cluster_id": infra.id}, {
            "name": snom, "cluster": infra.id, "role": role.id, "status": "active",
            "description": d["description"], "local_context_data": d["contexte"]})
        vi = imp.assurer(nb.virtualization.interfaces, {"virtual_machine_id": vm.id, "name": "vlan70"},
                         {"virtual_machine": vm.id, "name": "vlan70", "mode": "access", "untagged_vlan": vlan70.id})
        imp.assurer_ip(d["ip"], "virtualization.vminterface", vi.id)
        imp.ports(d["ports"], ("virtualization.virtualmachine", vm.id))

    print("Pare-feu : résolveur et heure servis aux services de base")
    imp.ports(PORTS_PARE_FEU, ("dcim.device", pare_feu.id))

    print(f"Terminé : {imp.crees} création(s), {imp.modifies} modification(s) suivies.")


if __name__ == "__main__":
    main()
