#!/bin/sh
# Sauvegarde des données de pi51 et de NetBox hors de pi51 (modop, lot D, D4), depuis le poste d'administration.
#
#   sh configurations/sauvegarder.sh [destination]            # sauvegarde, garde les 7 dernières
#   sh configurations/sauvegarder.sh --verifier <sauvegarde>  # essai de restauration (poste, Docker Desktop)
#
# Destination par défaut : hors_git/sauvegardes/plateforme du dépôt (hors git), un dossier par sauvegarde.
# Contenu : registre (par `docker exec`, données de root), SCADA, FTP, dépôt git de pi51, base NetBox du poste.
# Sans sudo : les autres dossiers appartiennent à pi51.
set -eu

PI51=pi51@192.168.10.12
GARDER=7
NETBOX_PG=netbox-docker-postgres-1
REGISTRE_IMAGE=registry:3.1.2

verifier() {
    D=$1
    T=$(mktemp -d)
    trap 'docker rm -f sauvegarde-essai >/dev/null 2>&1 || true; rm -rf "$T"' EXIT
    echo "Sommes de contrôle"
    (cd "$D" && sha256sum -c --quiet SHA256SUMS)
    mkdir "$T/registre" && tar -xzf "$D/registre.tgz" -C "$T/registre" && tar -xzf "$D/pi51.tgz" -C "$T"
    echo "Registre : catalogue restauré comparé au registre en service"
    MSYS_NO_PATHCONV=1 docker run -d --platform linux/arm64 --name sauvegarde-essai -p 127.0.0.1:5999:5000 \
        -v "$(cygpath -w "$T/registre" 2>/dev/null || echo "$T/registre"):/var/lib/registry" "$REGISTRE_IMAGE" >/dev/null
    sleep 3
    restaure=$(curl -fsS http://127.0.0.1:5999/v2/_catalog)
    [ "$restaure" = "$(cat "$D/catalogue.json")" ] || { echo "ÉCHEC catalogue : $restaure"; exit 1; }
    echo "  $restaure"
    echo "Registre : image sii/dns:1.0.0 tirée du registre restauré (empreintes des couches contrôlées)"
    docker pull -q --platform linux/arm64 127.0.0.1:5999/sii/dns:1.0.0 >/dev/null
    docker rmi -f 127.0.0.1:5999/sii/dns:1.0.0 >/dev/null
    echo "Dépôt git : clone de la copie"
    h=$(git clone -q --bare "$T/git/sii.git" "$T/clone.git" && git -C "$T/clone.git" rev-parse main)
    [ "$h" = "$(cat "$D/git-main.txt")" ] || { echo "ÉCHEC git : $h"; exit 1; }
    echo "  main = $h"
    echo "SCADA et FTP : fichiers"
    for d in scada/appdata donnees; do
        n=$(find "$T/$d" -type f | wc -l)
        [ "$n" -gt 0 ] || { echo "ÉCHEC $d vide"; exit 1; }
        echo "  $d : $n fichier(s)"
    done
    echo "NetBox : vidage lisible"
    gzip -t "$D/netbox.sql.gz"
    n=$(gzip -dc "$D/netbox.sql.gz" | grep -c '^CREATE TABLE')
    [ "$n" -gt 100 ] || { echo "ÉCHEC NetBox : $n table(s)"; exit 1; }
    echo "  $n table(s)"
    echo "Restauration essayée : OK"
}

if [ "${1:-}" = "--verifier" ]; then verifier "${2:?sauvegarde à vérifier}"; exit 0; fi

RACINE=${1:-$(cd "$(dirname "$0")/.." && pwd)/hors_git/sauvegardes/plateforme}
D=$RACINE/$(date -u +%Y-%m-%d_%H%MZ)
mkdir -p "$D"
echo "Sauvegarde dans $D"
ssh "$PI51" 'curl -fsS http://192.168.70.20:5000/v2/_catalog' > "$D/catalogue.json"
ssh "$PI51" 'docker exec registre tar -C /var/lib/registry -czf - .' > "$D/registre.tgz"
ssh "$PI51" 'tar -C ~ -czf - scada/appdata donnees git' > "$D/pi51.tgz"
ssh "$PI51" 'git -C ~/git/sii.git rev-parse main' > "$D/git-main.txt"
docker exec "$NETBOX_PG" pg_dump --no-owner -U netbox netbox | gzip > "$D/netbox.sql.gz"
(cd "$D" && sha256sum catalogue.json git-main.txt registre.tgz pi51.tgz netbox.sql.gz > SHA256SUMS)
du -sh "$D"

# Rotation : seules les sauvegardes de ce script (nom daté) sont retirées.
ls -d "$RACINE"/20??-??-??_????Z 2>/dev/null | sort | head -n -"$GARDER" | while read -r v; do
    echo "Retrait de l'ancienne sauvegarde $v"; rm -rf "$v"
done
echo "Terminé. Essai de restauration : sh configurations/sauvegarder.sh --verifier $D"
