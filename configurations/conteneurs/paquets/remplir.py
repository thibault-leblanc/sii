"""Remplit le dépôt de paquets (lot D, D5) sur le poste d'administration, côté internet (sas).

    python configurations/conteneurs/paquets/remplir.py <dépôt> <liste>...

<liste> : sortie de `dpkg-query -W -f '${Package} ${Version}\\n'` d'un nœud (une par nœud).
<dépôt> : dossier local, ensuite copié sur pi51 (`~/paquets/depot`), servi par le conteneur `paquets`.

Miroir partiel signé : les index sont ceux des dépôts officiels, inchangés (InRelease signé, Packages, traductions,
cnf, dep11, et leurs copies by-hash) ; apt vérifie donc les signatures comme avec internet. Seuls les paquets
utiles sont copiés :
- Ubuntu : version la plus récente de chaque paquet installé (hors backports), avec ses dépendances, et la version
  installée si l'index la contient encore ;
- Docker : versions installées seulement (figées, E15).
Les sommes SHA256 des index sont vérifiées contre InRelease, celles des paquets contre les index. Relançable : un
fichier présent et juste n'est pas retéléchargé.
"""
import gzip
import hashlib
import lzma
import re
import sys
import urllib.request
from pathlib import Path

ARCH = "arm64"
DEPOTS = [  # (url, chemin local, suites, composants, versions installées seulement)
    ("http://archive.ubuntu.com/ubuntu", "ubuntu", ["resolute", "resolute-updates", "resolute-backports"],
     ["main", "restricted", "universe", "multiverse"], False),
    ("http://security.ubuntu.com/ubuntu", "ubuntu", ["resolute-security"],
     ["main", "restricted", "universe", "multiverse"], False),
    ("https://download.docker.com/linux/ubuntu", "docker", ["resolute"], ["stable"], True),
]
CIBLES = re.compile(rf"/(binary-{ARCH}/Packages|i18n/Translation-en|cnf/Commands-{ARCH}"
                    rf"|dep11/Components-{ARCH}\.yml)(\.xz|\.gz|\.bz2)?$")


# --- Comparaison de versions Debian (règles de dpkg) ---
def _ordre(c):
    return 0 if c.isdigit() else ord(c) if c.isalpha() else -1 if c == "~" else (0 if not c else ord(c) + 256)


def _comparer_partie(a, b):
    while a or b:
        pa, pb = re.match(r"\D*", a).group(), re.match(r"\D*", b).group()
        for i in range(max(len(pa), len(pb))):
            x, y = _ordre(pa[i] if i < len(pa) else ""), _ordre(pb[i] if i < len(pb) else "")
            if x != y:
                return -1 if x < y else 1
        a, b = a[len(pa):], b[len(pb):]
        na, nb = re.match(r"\d*", a).group(), re.match(r"\d*", b).group()
        if int(na or 0) != int(nb or 0):
            return -1 if int(na or 0) < int(nb or 0) else 1
        a, b = a[len(na):], b[len(nb):]
    return 0


def comparer(v1, v2):
    """-1, 0 ou 1, comme `dpkg --compare-versions`."""
    def decouper(v):
        epoque, _, reste = v.rpartition(":") if ":" in v else ("0", "", v)
        amont, _, revision = reste.rpartition("-") if "-" in reste else (reste, "", "0")
        return int(epoque or 0), amont, revision
    e1, a1, r1 = decouper(v1)
    e2, a2, r2 = decouper(v2)
    if e1 != e2:
        return -1 if e1 < e2 else 1
    return _comparer_partie(a1, a2) or _comparer_partie(r1, r2)


# --- Index ---
def paragraphes(texte):
    for bloc in texte.split("\n\n"):
        champs, cle = {}, None
        for ligne in bloc.splitlines():
            if ligne[:1] in (" ", "\t") and cle:
                champs[cle] += "\n" + ligne.strip()
            elif ":" in ligne:
                cle, _, val = ligne.partition(":")
                champs[cle] = val.strip()
        if champs:
            yield champs


def noms_dependances(champ):
    """Groupes d'alternatives : [[nom, ...], ...], sans versions ni architectures."""
    return [[re.split(r"[\s(:]", alt.strip())[0] for alt in groupe.split("|")]
            for groupe in champ.split(",") if groupe.strip()] if champ else []


def choisir(index, installes, installes_seulement):
    """Paquets à copier. index : {nom: [paragraphe, ...]} ; installes : {nom: {versions}}."""
    fournis = {}
    for nom, paras in index.items():
        for p in paras:
            for groupe in noms_dependances(p.get("Provides", "")):
                fournis.setdefault(groupe[0], nom)
    retenus = {}

    def ajouter(p):
        retenus[(p["Package"], p["Version"])] = p

    for nom, versions in installes.items():
        for p in index.get(nom, []):
            if p["Version"] in versions:
                ajouter(p)
    if installes_seulement:
        return list(retenus.values())
    a_voir = list(installes)
    vus = set()
    while a_voir:
        nom = a_voir.pop()
        if nom in vus or nom not in index:
            continue
        vus.add(nom)
        recent = max(index[nom], key=lambda p: _Cle(p["Version"]))
        ajouter(recent)
        for groupe in noms_dependances(recent.get("Pre-Depends", "")) + noms_dependances(recent.get("Depends", "")):
            if any(n in installes or n in vus for n in groupe):
                a_voir.extend(n for n in groupe if n in installes or n in vus)
                continue
            premier = next((n for n in groupe if n in index), None) or next(
                (fournis[n] for n in groupe if n in fournis), None)
            if premier:
                a_voir.append(premier)
    return list(retenus.values())


class _Cle:
    def __init__(self, v):
        self.v = v

    def __lt__(self, autre):
        return comparer(self.v, autre.v) < 0


# --- Téléchargement ---
def telecharger(url, dest, sha256=None):
    """Télécharge url dans dest (sans somme : toujours, pour InRelease ; avec : seulement si absent ou faux)."""
    if sha256 is not None and dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() == sha256:
        return dest.read_bytes()
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=120) as r:
        donnees = r.read()
    if sha256 is not None and hashlib.sha256(donnees).hexdigest() != sha256:
        raise SystemExit(f"Somme SHA256 fausse : {url}")
    tmp = dest.with_name(dest.name + ".part")
    tmp.write_bytes(donnees)
    tmp.replace(dest)
    return donnees


def sommes_release(texte):
    """{chemin: (sha256, taille)} de la section SHA256 d'un InRelease."""
    res, dans = {}, False
    for ligne in texte.splitlines():
        if ligne.startswith("SHA256:"):
            dans = True
        elif dans and ligne.startswith(" "):
            h, taille, chemin = ligne.split()
            res[chemin] = (h, int(taille))
        else:
            dans = False
    return res


def lire_paquets(brut, nom):
    if nom.endswith(".xz"):
        brut = lzma.decompress(brut)
    elif nom.endswith(".gz"):
        brut = gzip.decompress(brut)
    return brut.decode("utf-8")


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    depot = Path(sys.argv[1])
    installes = {}
    for f in sys.argv[2:]:
        for ligne in Path(f).read_text(encoding="utf-8").splitlines():
            if ligne.strip():
                nom, version = ligne.split()[:2]
                installes.setdefault(nom.split(":")[0], set()).add(version)
    print(f"{len(installes)} paquets installés sur les nœuds")
    total = 0
    for url, local, suites, composants, installes_seulement in DEPOTS:
        index = {}
        for suite in suites:
            base = depot / local / "dists" / suite
            inrelease = telecharger(f"{url}/dists/{suite}/InRelease", base / "InRelease").decode("utf-8")
            sommes = sommes_release(inrelease)
            par_hash = "Acquire-By-Hash: yes" in inrelease
            # Variantes compressées seulement (les index non compressés annoncés ne sont pas toujours servis).
            voulus = [c for c in sommes if c.split("/")[0] in composants and CIBLES.search("/" + c)]
            compresses = {c.rsplit(".", 1)[0] for c in voulus if c.endswith((".xz", ".gz", ".bz2"))}
            for chemin in sorted(voulus):
                h = sommes[chemin][0]
                if not chemin.endswith((".xz", ".gz", ".bz2")) and chemin in compresses:
                    continue
                brut = telecharger(f"{url}/dists/{suite}/{chemin}", base / chemin, h)
                if par_hash:
                    copie = base / Path(chemin).parent / "by-hash" / "SHA256" / h
                    if not copie.exists():
                        copie.parent.mkdir(parents=True, exist_ok=True)
                        copie.write_bytes(brut)
                # Un seul index lu par composant (le .gz, toujours publié) ; backports exclus (priorité basse).
                if chemin.endswith(f"binary-{ARCH}/Packages.gz") and not suite.endswith("backports"):
                    for p in paragraphes(lire_paquets(brut, chemin)):
                        index.setdefault(p["Package"], []).append(p)
        retenus = choisir(index, installes, installes_seulement)
        print(f"{url} : {len(retenus)} paquet(s) retenu(s)")
        for p in sorted(retenus, key=lambda p: p["Filename"]):
            telecharger(f"{url}/{p['Filename']}", depot / local / p["Filename"], p["SHA256"])
            total += int(p["Size"])
    print(f"Terminé : {total / 1e6:.0f} Mo de paquets dans {depot}")


if __name__ == "__main__":
    main()
