# Serveur de temps de la plateforme (lot D). chronyd -x : ne règle pas l'horloge de l'hôte (aucun droit
# particulier), suit l'écart à sa source et sert l'heure corrigée.
FROM alpine:3.24.4

RUN apk add --no-cache chrony=4.8-r7

COPY chrony.conf /etc/chrony/chrony.conf

EXPOSE 123/udp
HEALTHCHECK --interval=60s --timeout=5s CMD chronyc -n tracking >/dev/null || exit 1
ENTRYPOINT ["chronyd", "-d", "-x", "-f", "/etc/chrony/chrony.conf"]
