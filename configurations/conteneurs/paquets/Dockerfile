# Dépôt de paquets local (lot D, D5) : miroir partiel signé d'Ubuntu et de Docker, servi en HTTP statique.
FROM alpine:3.24.4

RUN apk add --no-cache darkhttpd=1.17-r0

EXPOSE 80
HEALTHCHECK --interval=60s --timeout=5s CMD wget -q -O /dev/null http://127.0.0.1/ubuntu/dists/resolute/InRelease || exit 1
ENTRYPOINT ["darkhttpd", "/depot", "--port", "80", "--no-server-id"]
