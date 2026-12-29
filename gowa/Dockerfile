FROM ghcr.io/aldinokemal/go-whatsapp-web-multidevice:v10.11.1@sha256:e2e179b4b61dc039a395a72b415173db6dc5e5f6492ebf47c26b2162542718d5

RUN apk add --no-cache jq nginx \
    && ln -s /data/storages /app/storages \
    && ln -s /data/statics /app/statics

COPY nginx.conf /etc/nginx/gowa.conf
COPY --chmod=755 run.sh /run-gowa.sh
ENTRYPOINT ["/run-gowa.sh"]
