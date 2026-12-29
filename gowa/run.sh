#!/bin/sh
set -eu

if ! password=$(jq -er '.password | strings | select(test("\\A[!-~]{16,}\\z") and (contains(",") | not))' /data/options.json); then
    printf '%s\n' 'Set a password of at least 16 ASCII characters, without whitespace or commas, in the App configuration.' >&2
    exit 1
fi

install -d -m 0700 -o gowauser -g gowa /data/storages /data/statics
install -d -m 0700 -o gowauser -g gowa /data/storages/ui
install -m 0644 -o gowauser -g gowa /app/gowa-ui.html /data/storages/ui/index.html

export APP_BASIC_AUTH="gowa:$password"
export APP_STATICS_REQUIRE_AUTH=true
export APP_UI_AUTO_UPDATE=false
export MCP_ENABLED=false

# Only the Supervisor-facing proxy supplies this credential for the browser.
authorization=$(printf '%s' "$APP_BASIC_AUTH" | base64 | tr -d '\n')
(umask 077; printf 'proxy_set_header Authorization "Basic %s";\n' "$authorization" > /run/gowa-ingress-auth.conf)
nginx -c /etc/nginx/gowa.conf
exec /entrypoint.sh rest
