#!/bin/sh
# Test de l'arrêt de l'agent HA (défaut du 2026-12-02) : à « docker stop » de l'agent, l'arrêt des services pilotés
# doit aller à son terme avant que le conteneur ne s'arrête. Joué sur le poste (arm64 émulé), avec un faux docker
# dont « stop » dure 8 s, comme l'automate.
#   sh configurations/conteneurs/cluster/test_arret.sh <image>      code 0 : conforme
set -e
IMAGE=${1:?image de l\'agent à tester}
T=$(mktemp -d)
trap 'docker rm -f test-arret-agent >/dev/null 2>&1; rm -rf "$T"' EXIT
mkdir -p "$T/config" "$T/journal"
cat > "$T/config/config_cluster.json" <<'EOF'
{"vip_admin": "10.99.99.99", "vrid": 99, "interface_heartbeat": "eth0",
 "services_surveilles": {"essai": {"nom_conteneur": "essai", "chemin_compose": "essai", "priorite_x": 100, "adresses": []}}}
EOF
cat > "$T/docker" <<'EOF'
#!/bin/sh
echo "debut $*" >> /journal/docker.log
[ "$1" = stop ] && sleep 8
echo "fin $*" >> /journal/docker.log
exit 0
EOF
chmod 755 "$T/docker"
W=$(cd "$T" && pwd -W 2>/dev/null || pwd)   # chemin Windows pour Docker Desktop sous Git Bash
docker run -d --name test-arret-agent --platform linux/arm64 --cap-add NET_ADMIN --stop-timeout 30 \
  -v "$W/config:/config:ro" -v "$W/journal:/journal" -v "$W/docker:/usr/bin/docker:ro" "$IMAGE" >/dev/null
sleep 45                                      # démarrage, puis sonde en échec : FAULT et premier arrêt (8 s)
: > "$T/journal/docker.log"
docker stop test-arret-agent >/dev/null       # arrêt de l'agent : les services doivent être arrêtés jusqu'au bout
if grep -q "^fin stop essai" "$T/journal/docker.log"; then
  echo "CONFORME : arrêt des services terminé avant la fin de l'agent"
else
  echo "ÉCHEC : arrêt des services interrompu ($(tr '\n' '|' < "$T/journal/docker.log"))"; exit 1
fi
