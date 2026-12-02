"""Migration NetBox du 2026-12-02 : résolveurs des nœuds (modop, lot D, étape D3). Relançable.

    NETBOX_URL=... NETBOX_TOKEN=... python netbox/migrations/2026-12-02_resolveurs_locaux.py [--retour]

Nœuds : résolveur local `dns` (192.168.70.53), puis le résolveur du pare-feu (192.168.10.1) en secours, à la place
de 1.1.1.1 et 8.8.8.8 (dépendance directe à internet). Appliqué sur les nœuds par netplan (modop, lot D).
--retour : 1.1.1.1 et 8.8.8.8.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils"))
from importer import connecter  # noqa: E402
from modele import console_utf8  # noqa: E402

LOCAUX = ["192.168.70.53", "192.168.10.1"]
ANCIENS = ["1.1.1.1", "8.8.8.8"]


def main():
    console_utf8()
    nb = connecter()
    voulu = ANCIENS if "--retour" in sys.argv else LOCAUX
    ctx = nb.extras.config_contexts.get(name="sii-reseau")
    data = dict(ctx.data)
    if data.get("dns") == voulu:
        print(f"Résolveurs déjà à {voulu}")
        return
    print(f"Résolveurs : {data.get('dns')} -> {voulu}")
    data["dns"] = voulu
    ctx.update({"data": data})


if __name__ == "__main__":
    main()
