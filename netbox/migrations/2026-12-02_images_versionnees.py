"""Migration NetBox du 2026-12-02 : images versionnées tirées du registre local (lot B). Relançable sans effet de bord.

    NETBOX_URL=... NETBOX_TOKEN=... python netbox/migrations/2026-12-02_images_versionnees.py [--retour]

Contenu (modop, lot B ; référence, écart E10) : chaque service passe de son image `:latest` (chargée par .tar) à
son image versionnée `192.168.70.20:5000/sii/<nom>:<version>` (construite par configurations/construire_images.sh).
Le registre garde `registry:3.1.2` (il ne peut pas tirer sa propre image). `--retour` remet les anciens noms
(retour arrière du lot B ; les anciennes images restent sur les nœuds jusqu'à la fin du lot).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils"))
from importer import connecter  # noqa: E402
from modele import console_utf8  # noqa: E402

R = "192.168.70.20:5000/sii"
IMAGES = {  # service : (image versionnée, ancienne image)
    "api-rincage": (f"{R}/api-rincage:1.0.0", "api-rincage-image:latest"),
    "sim-rincage": (f"{R}/sim-rincage:1.0.0", "simu-rincage-image:latest"),
    "ha-cluster": (f"{R}/agent-ha:1.0.0", "agent-ha:latest"),
    "sync-vlan-20": (f"{R}/agent-sync:1.0.0", "agent-sync:latest"),
    "sync-vlan-30": (f"{R}/agent-sync:1.0.0", "agent-sync:latest"),
    "donnees-vlan-20": (f"{R}/serveur-ftp:1.0.0", "serveur-ftp:latest"),
    "donnees-vlan-30": (f"{R}/serveur-ftp:1.0.0", "serveur-ftp:latest"),
    "scada": (f"{R}/scada-fuxa:1.3.3-1", "scada-fuxa:1.3.3"),
}


def main():
    console_utf8()
    retour = "--retour" in sys.argv
    nb = connecter()
    for service, (nouvelle, ancienne) in IMAGES.items():
        vm = nb.virtualization.virtual_machines.get(name=service)
        ctx = dict(vm.local_context_data)
        voulue = ancienne if retour else nouvelle
        if ctx["compose"].get("image") != voulue:
            ctx["compose"] = {**ctx["compose"], "image": voulue}
            vm.update({"local_context_data": ctx})
            print(f"  ~ {service} : {voulue}")
    print("Terminé.")


if __name__ == "__main__":
    main()
