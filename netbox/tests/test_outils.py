"""Tests hors ligne (sans NetBox) : python -m unittest discover -s tests   (depuis netbox/)"""
import copy
import json
import sys
import unittest
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils"))

from derive import ECART, deriver  # noqa: E402
from generer import flux, generer  # noqa: E402
from modele import (charger, differences, normaliser, ports_compacts,  # noqa: E402
                    ports_explicites, reseaux_macvlan, valider, clusters_de)



def lire_yaml(texte_ou_chemin):
    texte = Path(texte_ou_chemin).read_text(encoding="utf-8") if isinstance(texte_ou_chemin, Path) else texte_ou_chemin
    return yaml.safe_load(texte)


class TestModele(unittest.TestCase):
    def setUp(self):
        self.m = charger()

    def test_source_valide(self):
        erreurs, _ = valider(self.m)
        self.assertEqual(erreurs, [])

    def test_ip_en_double_detectee(self):
        self.m["services"]["sim-rincage"]["ip"]["vlan20"] = "192.168.20.20/24"
        erreurs, _ = valider(self.m)
        self.assertTrue(any("déjà utilisée" in e for e in erreurs), erreurs)

    def test_vlan_inconnu_detecte(self):
        self.m["equipements"]["pi31"]["interfaces"]["eth0.20"]["vlan"] = 99
        erreurs, _ = valider(self.m)
        self.assertTrue(any("VLAN 99 inconnu" in e for e in erreurs), erreurs)

    def test_port_mixte(self):
        # Port du commutateur vers le trunk du pare-feu (lot R) : VLAN20 non étiqueté, 40 à 70 étiquetés.
        self.m["vlans"][40] = {"nom": "VLAN40", "prefixe": "192.168.40.0/24"}
        port = self.m["equipements"]["commutateur"]["interfaces"]["port7"]
        port["vlan"], port["vlans"] = 20, [40]
        erreurs, _ = valider(self.m)
        self.assertEqual(erreurs, [])
        port["vlans"] = [20, 40]
        erreurs, _ = valider(self.m)
        self.assertTrue(any("à la fois non étiqueté et étiqueté" in e for e in erreurs), erreurs)

    def test_ip_publiee_hors_du_noeud_detectee(self):
        self.m["services"]["registre"]["compose"]["ports"] = ["192.168.70.99:5000:5000"]
        erreurs, _ = valider(self.m)
        self.assertTrue(any("192.168.70.99" in e for e in erreurs), erreurs)

    def test_classe_de_deploiement(self):
        del self.m["services"]["registre"]["classe"]
        self.m["services"]["api-rincage"]["classe"] = "A"
        erreurs, _ = valider(self.m)
        self.assertTrue(any("registre : 'classe'" in e for e in erreurs), erreurs)
        self.assertTrue(any("api-rincage : service HA, classe C attendue" in e for e in erreurs), erreurs)

    def test_client_inconnu_detecte(self):
        self.m["services"]["sim-rincage"]["ports"]["modbus"]["clients"].append("fantome")
        erreurs, _ = valider(self.m)
        self.assertTrue(any("'fantome' inconnu" in e for e in erreurs), erreurs)

    def test_ports(self):
        self.assertEqual(ports_explicites([21, "21000-21002"]), [21, 21000, 21001, 21002])
        self.assertEqual(ports_compacts([21, 22, 21000, 21001, 21002]), [21, 22, "21000-21002"])

    def test_normaliser_ignore_forme(self):
        b = copy.deepcopy(self.m)
        b.pop("a_verifier")
        b["services"]["donnees-vlan-20"]["ports"]["ftp"]["ports"] = ports_explicites([21, "21000-21010"])
        b["equipements"]["pi31"]["ports"]["ssh"]["clients"].reverse()
        self.assertEqual(differences(normaliser(self.m), normaliser(b)), [])

    def test_normaliser_garde_les_ports_publies_du_compose(self):
        b = copy.deepcopy(self.m)
        b["services"]["sim-rincage"]["compose"]["ports"] = ["192.168.10.12:5000:5000"]
        self.assertEqual(normaliser(b)["services"]["sim-rincage"]["compose"]["ports"], ["192.168.10.12:5000:5000"])

    def test_normaliser_voit_un_vrai_ecart(self):
        b = copy.deepcopy(self.m)
        b["vrrp"]["coeur-sii"]["membres"]["pi32"] = 80
        self.assertEqual(differences(normaliser(self.m), normaliser(b)),
                         ["vrrp.coeur-sii.membres.pi32 : attendu 90, obtenu 80"])


class TestGeneration(unittest.TestCase):
    """Ce que le générateur doit produire.

    Valeurs relevées sur la plateforme le 2026-11-22 (derive.py : 0 écart). Les copies manuelles qui servaient
    de référence dans configurations/ ont été retirées : elles sont générées depuis NetBox.
    """

    @classmethod
    def setUpClass(cls):
        cls.m = charger()
        cls.f = generer(cls.m)

    def test_netplan(self):
        for n, ip in (("pi31", "192.168.10.10/24"), ("pi32", "192.168.10.11/24"), ("pi51", "192.168.10.12/24")):
            with self.subTest(noeud=n):
                reseau = lire_yaml(self.f[f"{n}/99-{n}-netplan.yaml"])["network"]
                self.assertEqual(reseau["ethernets"], {"eth0": {"dhcp4": False, "dhcp6": False}})
                attendu = {
                    "id": 10, "link": "eth0", "dhcp4": False, "addresses": [ip],
                    "routes": [{"to": "default", "via": "192.168.10.1"}],  # route sur l'interface virtuelle (I2)
                    # DNS local puis pare-feu (lot D, D3 ; avant : 1.1.1.1 et 8.8.8.8)
                    "nameservers": {"addresses": ["192.168.70.53", "192.168.10.1"]}}
                if n in ("pi31", "pi32"):
                    attendu["critical"] = True  # interface VRRP (lot V)
                self.assertEqual(reseau["vlans"]["eth0.10"], attendu)
                self.assertEqual(reseau["vlans"]["eth0.20"], {"id": 20, "link": "eth0"})  # pas d'IP : conteneurs
                self.assertEqual(reseau["vlans"]["eth0.30"], {"id": 30, "link": "eth0"})

    def test_netplan_protege_la_vip(self):
        # Lot V : l'interface VRRP est « critical » (networkd KeepConfiguration) pour que netplan ne retire pas la VIP.
        for n in ("pi31", "pi32"):
            with self.subTest(noeud=n):
                vlans = lire_yaml(self.f[f"{n}/99-{n}-netplan.yaml"])["network"]["vlans"]
                self.assertIs(vlans["eth0.10"].get("critical"), True)
                self.assertNotIn("critical", vlans["eth0.20"])
        self.assertNotIn("critical", lire_yaml(self.f["pi51/99-pi51-netplan.yaml"])["network"]["vlans"]["eth0.10"])

    def test_netplan_sans_ip_secondaire(self):
        # D11 : les nœuds ne sont adressés qu'en VLAN10 ; eth0.70 n'est que le parent des conteneurs (pas de routage
        # par source, retiré le 2026-12-02).
        v = lire_yaml(self.f["pi51/99-pi51-netplan.yaml"])["network"]["vlans"]
        self.assertEqual(v["eth0.70"], {"id": 70, "link": "eth0"})

    def test_compose_automate(self):
        doc = lire_yaml(self.f["pi31/api/rincage/docker-compose.yml"])
        self.assertEqual(doc["services"]["api_rincage"], {
            "image": "192.168.70.20:5000/sii/api-rincage:1.0.0", "container_name": "api-rincage", "restart": "no",
            "volumes": ["./config_api.json:/app/config_api.json"],
            "networks": {"vlan20": {"ipv4_address": "192.168.20.20"},
                         "vlan30": {"ipv4_address": "192.168.30.20", "gw_priority": 1}}})  # route par défaut : VLAN30
        self.assertEqual(doc["networks"], {"vlan20": {"external": True}, "vlan30": {"external": True}})

    def test_compose_agent_ha(self):
        s = lire_yaml(self.f["pi32/ha-cluster/docker-compose.yml"])["services"]["ha-cluster"]
        self.assertEqual((s["network_mode"], s["privileged"], s["stop_grace_period"]), ("host", True, "30s"))
        self.assertIn("../:/config:ro", s["volumes"])
        self.assertNotIn("../.agent-ha:/etat", s["volumes"])  # chargeur d'images retiré (agent 1.1.0, lot C)
        self.assertEqual(s["image"], "192.168.70.20:5000/sii/agent-ha:1.1.1")
        self.assertNotIn("networks", s)

    def test_noms_de_projet_compose_uniques(self):
        noms = {lire_yaml(c)["name"] for p, c in self.f.items() if p.startswith("pi31/") and p.endswith("compose.yml")}
        self.assertEqual(noms, {"api-rincage", "sim-rincage", "ha-cluster"})

    def test_compose_ftp_sans_secret(self):
        s = lire_yaml(self.f["pi51/donnees-vlan-20/docker-compose.yml"])["services"]["donnees-vlan-20"]
        self.assertEqual(s["volumes"], ["/home/pi51/donnees/vlan20:/partage"])
        self.assertEqual(s["networks"], {"vlan20": {"ipv4_address": "192.168.20.30"}})
        self.assertIn("FTP_PASS=${FTP_PASS:?definir FTP_PASS dans .env}", s["environment"])

    def test_config_cluster(self):
        attendu = {"vip_admin": "192.168.10.251", "vrid": 51, "interface_heartbeat": "eth0.10",
                   "services_surveilles": {
                       n: {"nom_conteneur": n, "chemin_compose": c, "priorite_pi31": 100, "priorite_pi32": 90,
                           "adresses": a}  # vérifiées par ARP avant démarrage (H6)
                       for n, c, a in (
                           ("api-rincage", "api/rincage", [{"ip": "192.168.20.20", "interface": "eth0.20"},
                                                           {"ip": "192.168.30.20", "interface": "eth0.30"}]),
                           ("sim-rincage", "simulation/rincage", [{"ip": "192.168.20.10", "interface": "eth0.20"}]))}}
        for n in ("pi31", "pi32"):
            self.assertEqual(json.loads(self.f[f"{n}/config_cluster.json"]), attendu)

    def test_macvlan(self):
        for n in ("pi31", "pi32", "pi51"):
            for arg in ("parent=eth0.20", "--subnet=192.168.20.0/24", "--gateway=192.168.20.1",
                        "--ip-range=192.168.20.16/28", "parent=eth0.30", "--ip-range=192.168.30.16/28"):
                self.assertIn(arg, self.f[f"{n}/creation_vlan.sh"])

    def test_services_deployes_sur_chaque_membre(self):
        self.assertIn("pi32/api/rincage/docker-compose.yml", self.f)
        self.assertIn("pi51/agent-sync/sync-vlan-30/docker-compose.yml", self.f)  # dossier réel (audit actif)
        self.assertNotIn("pi51/api/rincage/docker-compose.yml", self.f)

    def test_sortie_videe_seulement_si_marquee(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            sortie, machines = Path(d) / "genere", Path(d) / "machines"
            generer(self.m, sortie, machines)
            self.assertTrue((machines / "pi51" / "scada" / "docker-compose.yml").exists())  # fichiers du nœud
            self.assertTrue((sortie / "pi51.amorcage").exists() and not (sortie / "pi51").exists())
            (machines / "pi51" / "perime.yml").write_text("x")
            generer(self.m, sortie, machines)
            self.assertFalse((machines / "pi51" / "perime.yml").exists())  # plus de fichier périmé
            (machines / "pi99").mkdir()
            (machines / "pi99" / "precieux.txt").write_text("x")  # dossier non généré : jamais touché
            generer(self.m, sortie, machines)
            self.assertTrue((machines / "pi99" / "precieux.txt").exists())
            autre = Path(d) / "autre"
            autre.mkdir()
            (autre / "precieux.txt").write_text("x")
            with self.assertRaises(SystemExit):
                generer(self.m, autre)
            self.assertTrue((autre / "precieux.txt").exists())

    def test_fiche_du_noeud(self):
        fiche = self.f["pi51/README.md"]
        for attendu in ("infra, conduite", "`~/scada/docker-compose.yml`", "`~/donnees-vlan-20/.env`",
                        "clé privée de synchronisation", "amorcées"):
            self.assertIn(attendu, fiche)
        self.assertIn("Clé publique de `pi51`", self.f["pi31/README.md"])  # agents rsync de pi51
        self.assertIn("|---|---|", fiche)  # tableaux intacts

    def test_topologie(self):
        page = self.f["topologie.html"]
        donnees = json.loads(page.split("const D = ", 1)[1].split(";\n", 1)[0])
        ids = {n["id"] for n in donnees["noeuds"]}
        self.assertTrue({"pi31", "vlan20", "api-rincage", "cluster:fonctionnel", "vrrp:coeur-sii"} <= ids)
        self.assertTrue(all(l["from"] in ids and l["to"] in ids for l in donnees["liens"]))  # aucun lien orphelin
        rouges = [l for l in donnees["liens"] if l["couche"] == "flux" and l["color"] == "#dc2626"]
        # rsync x4 ; poste (côté WAN) : SSH x3, OPC-UA, IHM du SCADA, registre ; nœuds (VLAN10) vers le registre
        # en VLAN70 x3 (D11 : un nœud n'est adressé qu'en VLAN10) ; lot D : DNS UDP et TCP x4 (nœuds et poste),
        # temps x3, paquets x3.
        self.assertEqual(len(rouges), 27)
        self.assertTrue({("poste-admin", "registre"), ("pi31", "registre"), ("pi32", "registre"), ("pi51", "registre"),
                         ("pi31", "dns"), ("pi31", "temps"), ("pi51", "paquets")}
                        <= {(l["from"], l["to"]) for l in rouges})

    def test_matrice_de_flux(self):
        lignes = {(l["client"], l["service"]): l for l in flux(self.m)}
        self.assertEqual(lignes[("api-rincage", "sim-rincage/modbus")]["pare_feu"], "non")
        rsync = lignes[("sync-vlan-20", "pi31/ssh")]
        self.assertEqual((rsync["source"], rsync["destination"], rsync["pare_feu"]),
                         ("192.168.20.31", "192.168.10.10", "oui"))  # audit D4
        self.assertEqual(lignes[("poste-admin", "api-rincage/opcua")]["destination"], "192.168.30.20")

    def test_inventaire_ansible(self):
        hosts = lire_yaml(self.f["inventaire/hosts.yml"])["all"]
        self.assertEqual(sorted(hosts["children"]["fonctionnel"]["hosts"]), ["pi31", "pi32"])
        self.assertEqual(hosts["vars"]["registre"], "192.168.70.20:5000")
        self.assertEqual(hosts["vars"]["serveurs_temps"], ["192.168.70.123"])  # lot D : services exposant NTP
        self.assertEqual(hosts["vars"]["depot_paquets"], "192.168.70.80")  # lot D, D5 : port `apt`
        pi51 = lire_yaml(self.f["inventaire/host_vars/pi51.yml"])
        self.assertEqual((pi51["ansible_host"], pi51["ansible_user"]), ("192.168.10.12", "pi51"))
        services = {s["nom"]: s for s in pi51["services"]}
        self.assertEqual(services["scada"]["sauvegarde"], ["/home/pi51/scada/appdata"])
        self.assertEqual(services["sync-vlan-20"]["sauvegarde"], [])  # classe A, volumes en lecture seule
        self.assertTrue(services["donnees-vlan-20"]["env"])
        self.assertIn({"dest": "scada/appdata/settings.js", "source": "configurations/conteneurs/scada/donnees/settings.js"},
                      pi51["amorcage"])
        # Services HA et agent : jamais dans la liste « pull, up -d » ; procédure HA par le groupe du cluster.
        self.assertEqual(lire_yaml(self.f["inventaire/host_vars/pi31.yml"])["services"], [])
        g = lire_yaml(self.f["inventaire/group_vars/fonctionnel.yml"])
        self.assertEqual([s["nom"] for s in g["services_ha"]], ["api-rincage", "sim-rincage"])
        self.assertEqual((g["agent_ha"]["nom"], g["vip"], g["maitre_nominal"]), ("ha-cluster", "192.168.10.251", "pi31"))

    def test_hotes_dns(self):
        # Résolveur local (lot D) : noms générés depuis NetBox, déposés pour le service qui les demande.
        m = copy.deepcopy(self.m)
        self.assertEqual(m["services"]["dns"]["hotes_dns"], "hotes/sii.hosts")
        f = self.f
        hotes = f["pi51/dns/hotes/sii.hosts"].splitlines()
        for ligne in ("192.168.10.10 pi31", "192.168.70.20 registre", "192.168.70.53 dns", "192.168.70.123 temps",
                      "192.168.10.251 coeur-sii",
                      "192.168.20.20 api-rincage-vlan20 api-rincage",  # plusieurs adresses : nom seul sur la première
                      "192.168.30.20 api-rincage-vlan30",
                      "192.168.10.1 pare-feu-vlan10 pare-feu",  # sans adresse principale : celle du VLAN10
                      "192.168.1.200 pare-feu-igc0"):  # hors VLAN : nom de l'interface
            self.assertIn(ligne, hotes)
        self.assertEqual(len({l.split()[0] for l in hotes[1:]}), len(hotes) - 1)  # une ligne par adresse
        self.assertNotIn("pi31/dns/hotes/sii.hosts", f)  # seulement sur les nœuds du service
        m["services"]["dns"]["hotes_dns"] = "../sii.hosts"
        self.assertTrue(any("hotes_dns" in e for e in valider(m)[0]))

    def test_service_publie_sur_l_hote(self):
        # Sans IP macvlan, le service répond sur l'IP du nœud qui l'héberge (ex. registre sur 192.168.10.12:5000).
        m = copy.deepcopy(self.m)
        m["services"]["essai-hote"] = {
            "cluster": "infra", "description": "essai", "source": "configurations/conteneurs/cluster",
            "chemin": "essai-hote", "classe": "A",
            "compose": {"service": "essai-hote", "image": "essai:1.0", "container_name": "essai-hote",
                        "restart": "unless-stopped", "ports": ["192.168.10.12:5000:5000"]},
            "ports": {"http": {"proto": "tcp", "ports": [5000], "clients": ["pi31", "poste-admin"]}}}
        lignes = {(l["client"], l["service"]): l for l in flux(m)}
        self.assertEqual((lignes[("pi31", "essai-hote/http")]["destination"],
                          lignes[("pi31", "essai-hote/http")]["pare_feu"]), ("192.168.10.12", "non"))
        self.assertEqual(lignes[("poste-admin", "essai-hote/http")]["pare_feu"], "oui")
        self.assertNotIn("None", generer(m)["matrice_flux.md"])
        s = lire_yaml(generer(m)["pi51/essai-hote/docker-compose.yml"])["services"]["essai-hote"]
        self.assertEqual(s["ports"], ["192.168.10.12:5000:5000"])
        self.assertNotIn("networks", s)
        for n, ip in (("pi31", "192.168.70.10/24"), ("pi51", "192.168.70.12/24")):  # IP secondaires posées par le test
            m["equipements"][n]["interfaces"]["eth0.70"]["ip"] = ip
        m["services"]["essai-hote"]["compose"]["ports"] = ["192.168.70.12:5000:5000"]  # écoute sur une autre IP du nœud
        lignes = {(l["client"], l["service"]): l for l in flux(m)}
        self.assertEqual((lignes[("pi31", "essai-hote/http")]["source"], lignes[("pi31", "essai-hote/http")]["destination"],
                          lignes[("pi31", "essai-hote/http")]["pare_feu"]), ("192.168.70.10", "192.168.70.12", "non"))


def collecte_conforme(m, noeud):
    """Ce que collecte.sh renverrait sur un nœud parfaitement aligné sur le modèle."""
    eq = m["equipements"][noeud]
    adresses = [{"ifname": "lo", "addr_info": [{"family": "inet", "local": "127.0.0.1", "prefixlen": 8}]}]
    for inom, itf in eq["interfaces"].items():
        infos = []
        if itf.get("ip"):
            ip, masque = itf["ip"].split("/")
            infos.append({"family": "inet", "local": ip, "prefixlen": int(masque)})
        adresses.append({"ifname": inom, "addr_info": infos})
    reseaux = []
    for nom, r in reseaux_macvlan(m, noeud).items():
        reseaux.append({"Name": nom, "Options": {"parent": r["parent"]},
                        "IPAM": {"Config": [{"Subnet": r["subnet"], "Gateway": r["gateway"], "IPRange": r["ip_range"]}]}})
    inspect = []
    for s in m["services"].values():
        if s["cluster"] not in clusters_de(eq):
            continue
        inspect.append({
            "Name": "/" + s["compose"]["container_name"],
            "Config": {"Image": s["compose"]["image"], "Labels": {
                "com.docker.compose.project.working_dir": f"{eq['contexte']['racine_projets']}/{s['chemin']}"}},
            "State": {"Status": "running"},
            "NetworkSettings": {"Networks": {r: {"IPAMConfig": {"IPv4Address": a.split("/")[0]}}
                                             for r, a in (s.get("ip") or {}).items()}}})
    return {"hote": noeud, "adresses": adresses, "reseaux": reseaux, "inspect": inspect}


class TestDerive(unittest.TestCase):
    def setUp(self):
        self.m = charger()
        self.c = {n: collecte_conforme(self.m, n) for n in ("pi31", "pi32", "pi51")}

    def ecarts(self):
        return [t for niveau, t in deriver(self.m, self.c) if niveau == ECART]

    def test_conforme_sans_ecart(self):
        self.assertEqual(self.ecarts(), [])

    def test_conteneur_oublie(self):  # audit D11
        self.c["pi31"]["inspect"].append({"Name": "/test-opcua-srv", "Config": {"Image": "x"}, "State": {}})
        self.assertEqual(self.ecarts(), ["pi31 : conteneur test-opcua-srv présent mais absent du modèle"])

    def test_mauvaise_ip_et_mauvais_dossier(self):
        ct = next(c for c in self.c["pi51"]["inspect"] if c["Name"] == "/donnees-vlan-20")
        ct["NetworkSettings"]["Networks"]["vlan20"]["IPAMConfig"]["IPv4Address"] = "192.168.20.99"
        ct["Config"]["Labels"]["com.docker.compose.project.working_dir"] = "/home/pi51/donnees/serveur/donnees-vlan-20"
        e = self.ecarts()
        self.assertEqual(len(e), 2, e)
        self.assertIn("attendu 192.168.20.30/24", e[0])
        self.assertIn("déployé depuis /home/pi51/donnees/serveur/donnees-vlan-20", e[1])

    def test_vip_sur_le_maitre_n_est_pas_un_ecart(self):
        for a in self.c["pi31"]["adresses"]:
            if a["ifname"] == "eth0.10":
                a["addr_info"].append({"family": "inet", "local": "192.168.10.251", "prefixlen": 24})
        self.assertEqual(self.ecarts(), [])

    def test_reseau_macvlan_different(self):  # audit H9 si on change la plage
        self.c["pi32"]["reseaux"][0]["IPAM"]["Config"][0]["IPRange"] = "192.168.20.224/27"
        self.assertEqual(self.ecarts(), ["pi32 : réseau vlan20 : ip_range = 192.168.20.224/27, attendu 192.168.20.16/28"])


if __name__ == "__main__":
    unittest.main()


class TestIaac(unittest.TestCase):
    """iaac/infrastructure.json : synchronisé depuis NetBox, ajouts manuels conservés."""

    def setUp(self):
        from vers_iaac import synchroniser
        self.synchroniser = synchroniser
        self.m = charger()
        self.base = synchroniser(self.m, {})

    def test_structure_lue_par_l_interface(self):
        self.assertTrue({"reseaux_globaux", "ressources_physiques", "ressources_logiques", "clusters", "vrrp",
                         "flux"} <= set(self.base))
        self.assertEqual(self.base["ressources_logiques"]["api-rincage"]["hote_parent"], ["pi31", "pi32"])
        self.assertEqual(self.base["ressources_physiques"]["pi31"]["interfaces"]["eth0"]["liaison_physique"],
                         "commutateur/port3")

    def test_stable(self):
        self.assertEqual(self.synchroniser(self.m, self.base), self.base)

    def test_champ_retire_de_netbox_retire(self):
        # Une IP retirée d'une interface dans NetBox disparaît de l'IaC ; un ajout manuel sur l'interface reste.
        ancien = copy.deepcopy(self.base)
        itf = ancien["ressources_physiques"]["pi31"]["interfaces"]["eth0.10"]
        itf["note"] = "câble bleu"
        self.m["equipements"]["pi31"]["interfaces"]["eth0.10"].pop("ip")
        self.m["equipements"]["pi31"]["interfaces"]["eth0.10"].pop("principale")
        nouveau = self.synchroniser(self.m, ancien)["ressources_physiques"]["pi31"]["interfaces"]["eth0.10"]
        self.assertNotIn("ip", nouveau)
        self.assertEqual(nouveau["note"], "câble bleu")

    def test_port_mixte(self):
        self.m["vlans"][40] = {"nom": "VLAN40", "prefixe": "192.168.40.0/24"}
        self.m["equipements"]["commutateur"]["interfaces"]["port7"].update(vlan=20, vlans=[40])
        port = self.synchroniser(self.m, {})["ressources_physiques"]["commutateur"]["interfaces"]["port7"]
        self.assertEqual((port["mode"], port["vlans_autorises"], port["vlan_id"]), ("trunk", ["VLAN40"], "VLAN20"))

    def test_ajouts_manuels_conserves_et_objets_supprimes_retires(self):
        ancien = copy.deepcopy(self.base)
        ancien["ressources_physiques"]["pi31"]["note"] = "baie B"
        ancien["mes_ajouts"] = {"x": 1}
        ancien["ressources_logiques"]["api-rincage"]["compose"]["perimee"] = True
        ancien["ressources_physiques"]["fantome"] = {"nom": "fantome"}
        n = self.synchroniser(self.m, ancien)
        self.assertEqual(n["ressources_physiques"]["pi31"]["note"], "baie B")
        self.assertEqual(n["mes_ajouts"], {"x": 1})
        self.assertNotIn("perimee", n["ressources_logiques"]["api-rincage"]["compose"])
        self.assertNotIn("fantome", n["ressources_physiques"])
