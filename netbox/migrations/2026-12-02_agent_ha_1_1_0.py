"""Migration NetBox du 2026-12-02 : agent HA 1.1.0, sans chargeur d'images (lot C). Relançable sans effet de bord.

    NETBOX_URL=... NETBOX_TOKEN=... python netbox/migrations/2026-12-02_agent_ha_1_1_0.py [--retour]

Contenu (modop, lot C) : image `sii/agent-ha:1.1.0` (auto_loader.sh retiré : les images ne viennent que du registre)
et retrait du volume `../.agent-ha:/etat`, qui ne servait qu'au chargeur. `--retour` remet 1.0.0 et le volume.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils"))
from importer import connecter  # noqa: E402
from modele import console_utf8  # noqa: E402

R = "192.168.70.20:5000/sii"
VOLUME = "../.agent-ha:/etat"


def main():
    console_utf8()
    retour = "--retour" in sys.argv
    nb = connecter()
    vm = nb.virtualization.virtual_machines.get(name="ha-cluster")
    ctx = dict(vm.local_context_data)
    compose = dict(ctx["compose"])
    volumes = [v for v in compose.get("volumes") or [] if v != VOLUME] + ([VOLUME] if retour else [])
    image = f"{R}/agent-ha:{'1.0.0' if retour else '1.1.0'}"
    if compose.get("image") != image or compose.get("volumes") != volumes:
        compose.update({"image": image, "volumes": volumes})
        ctx["compose"] = compose
        vm.update({"local_context_data": ctx})
        print(f"  ~ ha-cluster : {image}, volumes {volumes}")
    print("Terminé.")


if __name__ == "__main__":
    main()
