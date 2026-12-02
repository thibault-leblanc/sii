"""Migration NetBox du 2026-12-02 : registre d'images publié sur le VLAN70 (lot B, étape préalable). Relançable.

    NETBOX_URL=... NETBOX_TOKEN=... python netbox/migrations/2026-12-02_registre_vlan70.py

Contenu (modop, lot B, étape préalable ; référence §3, zone Infrastructure SII, écart E13) :
- service « registre » : écoute sur 192.168.70.12:5000 (eth0.70 de pi51) au lieu de 192.168.10.12:5000, pour que les
  images du lot B portent l'adresse finale du registre. Données (./data) inchangées.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils"))
from importer import connecter  # noqa: E402
from modele import console_utf8  # noqa: E402

PUBLICATION = ["192.168.70.12:5000:5000"]


def main():
    console_utf8()
    nb = connecter()
    registre = nb.virtualization.virtual_machines.get(name="registre")
    ctx = dict(registre.local_context_data)
    compose = dict(ctx["compose"])
    if compose.get("ports") != PUBLICATION:
        compose["ports"] = PUBLICATION
        ctx["compose"] = compose
        registre.update({"local_context_data": ctx})
        print(f"  ~ registre : ports {PUBLICATION}")
    print("Terminé.")


if __name__ == "__main__":
    main()
