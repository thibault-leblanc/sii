#!/bin/sh
# Construit les images de la plateforme (arm64) et les pousse dans le registre local, sous un nom versionné :
#   192.168.70.20:5000/sii/<nom>:<version>
# À lancer depuis le poste d'administration (Docker Desktop émule arm64 ; registre déclaré dans son daemon.json) :
#   sh configurations/construire_images.sh             # toutes les images
#   sh configurations/construire_images.sh agent-ha    # une seule
#   sh configurations/construire_images.sh --bases     # copie des images de base et tierces dans le registre
#
# Une version publiée n'est jamais réécrite : changer le code d'une image = augmenter sa version ici, puis dans
# NetBox (migration). Déploiement : modop, lot B, et procédure HA (§5) pour l'automate et le simulateur.
set -e
PLATEFORME=linux/arm64
REGISTRE=192.168.70.20:5000
ARCHIVE="${ARCHIVE_BASES:-$(cd "$(dirname "$0")/.." && pwd)/hors_git/archives/images-base}"
cd "$(dirname "$0")"

existe() {  # <dépôt> <version> : la version est-elle déjà dans le registre ?
  [ "$(curl -s -o /dev/null -w '%{http_code}' -H 'Accept: application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json' "http://$REGISTRE/v2/$1/manifests/$2")" = 200 ]
}

construire() {  # <nom> <version> <dossier>
  case " $SELECTION " in *" $1 "*|"  ") ;; *) return ;; esac
  image="$REGISTRE/sii/$1:$2"
  if existe "sii/$1" "$2"; then
    echo "== $image existe déjà : version jamais réécrite, augmenter la version" >&2
    exit 1
  fi
  echo "== $image ($3)"
  docker buildx build --platform "$PLATEFORME" -t "$image" --load "$3"
  docker push "$image"
}

copier_base() {  # <image tierce figée> : copie arm64 dans le registre (base/...) et archive .tar hors git
  cible="$REGISTRE/base/$1"
  docker pull -q --platform "$PLATEFORME" "$1" >/dev/null
  if existe "base/${1%:*}" "${1##*:}"; then echo "== $cible déjà présente"; else
    docker tag "$1" "$cible" && docker push -q "$cible" >/dev/null && echo "== $cible poussée"
  fi
  mkdir -p "$ARCHIVE"
  fichier="$ARCHIVE/$(echo "$1" | tr '/:' '__').tar"
  [ -f "$fichier" ] || { docker save --platform "$PLATEFORME" -o "$fichier" "$1" && echo "   archive : $fichier"; }
}

if [ "$1" = "--bases" ]; then
  for b in python:3.11.18-slim-trixie alpine:3.24.4 frangoteam/fuxa:1.3.3 registry:3.1.2; do copier_base "$b"; done
  exit 0
fi

SELECTION="$*"
construire api-rincage   1.0.0    conteneurs/api/rincage
construire sim-rincage   1.0.0    conteneurs/sim/rincage
construire agent-ha      1.1.1    conteneurs/cluster
construire agent-sync    1.0.0    conteneurs/donnees/agent-sync
construire serveur-ftp   1.0.0    conteneurs/donnees/serveur
construire scada-fuxa    1.3.3-1  conteneurs/scada
construire dns           1.0.0    conteneurs/dns
construire temps         1.0.2    conteneurs/temps
construire paquets       1.0.0    conteneurs/paquets
