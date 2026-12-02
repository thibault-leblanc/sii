"""Migration NetBox du 2026-12-02 : agent HA 1.1.1 (lot C). Relançable sans effet de bord.

    NETBOX_URL=... NETBOX_TOKEN=... python netbox/migrations/2026-12-02_agent_ha_1_1_1.py [--retour]

Contenu : image `sii/agent-ha:1.1.1` : à l'arrêt de l'agent, l'arrêt des services pilotés est rejoué et attendu
avant que le conteneur ne s'arrête (incident du 2026-12-02 : services laissés en marche sans VIP). `--retour` : 1.1.0.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils"))
from importer import connecter  # noqa: E402
from modele import console_utf8  # noqa: E402

R = "192.168.70.20:5000/sii"


def main():
    console_utf8()
    image = f"{R}/agent-ha:{'1.1.0' if '--retour' in sys.argv else '1.1.1'}"
    nb = connecter()
    vm = nb.virtualization.virtual_machines.get(name="ha-cluster")
    ctx = dict(vm.local_context_data)
    if ctx["compose"].get("image") != image:
        ctx["compose"] = {**ctx["compose"], "image": image}
        vm.update({"local_context_data": ctx})
        print(f"  ~ ha-cluster : {image}")
    print("Terminé.")


if __name__ == "__main__":
    main()
