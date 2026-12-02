# Résolveur DNS local de la plateforme (lot D) : noms générés depuis NetBox, le reste relayé au pare-feu.
FROM alpine:3.24.4

RUN apk add --no-cache dnsmasq=2.92_p2-r0

COPY dnsmasq.conf /etc/dnsmasq.conf

EXPOSE 53/udp 53/tcp
HEALTHCHECK --interval=60s --timeout=5s CMD nslookup registre.sii.internal 127.0.0.1 >/dev/null || exit 1
ENTRYPOINT ["dnsmasq", "--keep-in-foreground", "--conf-file=/etc/dnsmasq.conf"]
