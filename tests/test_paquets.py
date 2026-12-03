"""Hors ligne : choix des paquets du dépôt local (configurations/conteneurs/paquets/remplir.py)."""
import importlib.util
import unittest
from pathlib import Path

_chemin = Path(__file__).resolve().parents[1] / "configurations" / "conteneurs" / "paquets" / "remplir.py"
_spec = importlib.util.spec_from_file_location("remplir", _chemin)
remplir = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(remplir)


def p(nom, version, **champs):
    return {"Package": nom, "Version": version, "Filename": f"pool/{nom}_{version}.deb", **champs}


class TestVersions(unittest.TestCase):
    def test_comparer(self):
        # Cas de référence de dpkg (--compare-versions).
        for a, b, attendu in [("1.0", "1.0", 0), ("1.0", "1.1", -1), ("1.10", "1.9", 1), ("1.0~rc1", "1.0", -1),
                              ("1:0.1", "2.0", 1), ("2.0-1", "2.0-1ubuntu1", -1), ("2.0-1ubuntu1", "2.0-1ubuntu1.1", -1),
                              ("5:29.10.0-1~ubuntu.26.04~resolute", "5:29.9.0-1~ubuntu.26.04~resolute", 1),
                              ("1.0a", "1.0+", -1), ("1.0", "1.0.0", -1), ("0.0~~", "0.0~", -1)]:
            self.assertEqual(remplir.comparer(a, b), attendu, (a, b))
            self.assertEqual(remplir.comparer(b, a), -attendu, (b, a))


class TestChoix(unittest.TestCase):
    def test_plus_recent_installe_et_dependances(self):
        index = {"a": [p("a", "1.0", Depends="b (>= 2), c | d"), p("a", "1.1", Depends="b (>= 2), nouveau, e-virtuel")],
                 "b": [p("b", "2.0")], "c": [p("c", "1")], "d": [p("d", "1")],
                 "nouveau": [p("nouveau", "3", **{"Pre-Depends": "libx:any"})], "libx": [p("libx", "1")],
                 "fournisseur": [p("fournisseur", "1", Provides="e-virtuel (= 1)")], "autre": [p("autre", "9")]}
        retenus = {(x["Package"], x["Version"]) for x in remplir.choisir(index, {"a": {"1.0"}, "b": {"2.0"}}, False)}
        # Version installée et la plus récente ; dépendance nouvelle, sa pré-dépendance, et un paquet virtuel.
        self.assertEqual(retenus, {("a", "1.0"), ("a", "1.1"), ("b", "2.0"), ("nouveau", "3"), ("libx", "1"),
                                   ("fournisseur", "1")})

    def test_installes_seulement(self):
        index = {"docker-ce": [p("docker-ce", "5:29.9.0"), p("docker-ce", "5:29.10.0"), p("docker-ce", "5:29.11.0")]}
        retenus = remplir.choisir(index, {"docker-ce": {"5:29.10.0"}, "absent": {"1"}}, True)
        self.assertEqual([x["Version"] for x in retenus], ["5:29.10.0"])

    def test_sommes_release(self):
        texte = "Origin: Ubuntu\nMD5Sum:\n 00 1 x\nSHA256:\n ab 12 main/binary-arm64/Packages.gz\n cd 3 main/i18n/Translation-en.xz\n"
        self.assertEqual(remplir.sommes_release(texte), {"main/binary-arm64/Packages.gz": ("ab", 12),
                                                         "main/i18n/Translation-en.xz": ("cd", 3)})


if __name__ == "__main__":
    unittest.main()
