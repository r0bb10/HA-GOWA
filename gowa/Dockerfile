FROM ghcr.io/aldinokemal/go-whatsapp-web-multidevice:v10.12.0@sha256:4e772c8e54be7bc5156221de9d1a71163caf820ea48bb4123c6ea26a433b123c

RUN apk add --no-cache jq nginx \
    && ln -s /data/storages /app/storages \
    && ln -s /data/statics /app/statics

ADD --checksum=sha256:94d529372a7984ceb40c3e56ad9a416eef4767bf56bff18409112921c7e0c3e6 https://github.com/aldinokemal/gowa-ui/releases/download/v1.23.0/gowa-ui.html /app/gowa-ui.html
COPY nginx.conf /etc/nginx/gowa.conf
COPY --chmod=755 run.sh /run-gowa.sh
ENTRYPOINT ["/run-gowa.sh"]
