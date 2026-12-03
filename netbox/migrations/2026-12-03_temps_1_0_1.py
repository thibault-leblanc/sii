"""Migration NetBox du 2026-12-03 : serveur de temps 1.0.1 (lot D, O13). Relançable sans effet de bord.

    NETBOX_URL=... NETBOX_TOKEN=... python netbox/migrations/2026-12-03_temps_1_0_1.py [--retour]

Contenu : image `sii/temps:1.0.1` : le fichier PID resté dans le conteneur après un arrêt brutal est retiré au
démarrage (coupure de courant du 2026-12-03 : chronyd refusait de démarrer, nœuds non recalés). `--retour` : 1.0.0.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils"))
from importer import connecter  # noqa: E402
from modele import console_utf8  # noqa: E402

R = "192.168.70.20:5000/sii"


def main():
    console_utf8()
    image = f"{R}/temps:{'1.0.0' if '--retour' in sys.argv else '1.0.1'}"
    nb = connecter()
    vm = nb.virtualization.virtual_machines.get(name="temps")
    ctx = dict(vm.local_context_data)
    if ctx["compose"].get("image") != image:
        ctx["compose"] = {**ctx["compose"], "image": image}
        vm.update({"local_context_data": ctx})
        print(f"  ~ temps : {image}")
    print("Terminé.")


if __name__ == "__main__":
    main()
