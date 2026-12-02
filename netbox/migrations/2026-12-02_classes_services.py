"""Migration NetBox du 2026-12-02 : classe de déploiement de chaque service (lot C). Relançable sans effet de bord.

    NETBOX_URL=... NETBOX_TOKEN=... python netbox/migrations/2026-12-02_classes_services.py

Contenu (modop, lot C ; référence, §5.1) : `classe` dans le contexte local de chaque service, lue par l'inventaire
Ansible généré. A simple (`pull`, `up -d`) ; B persistant (sauvegarde des volumes avant recréation) ; C haute
disponibilité (procédure HA, §5 du modop).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils"))
from importer import connecter  # noqa: E402
from modele import console_utf8  # noqa: E402

CLASSES = {
    "api-rincage": "C", "sim-rincage": "C", "ha-cluster": "C",
    "registre": "B", "scada": "B", "donnees-vlan-20": "B", "donnees-vlan-30": "B",
    "sync-vlan-20": "A", "sync-vlan-30": "A",
}


def main():
    console_utf8()
    nb = connecter()
    for service, classe in CLASSES.items():
        vm = nb.virtualization.virtual_machines.get(name=service)
        ctx = dict(vm.local_context_data)
        if ctx.get("classe") != classe:
            ctx["classe"] = classe
            vm.update({"local_context_data": ctx})
            print(f"  ~ {service} : classe {classe}")
    print("Terminé.")


if __name__ == "__main__":
    main()
