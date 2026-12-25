#!/bin/sh
set -e

export PORT=${PORT:-8008}

envsubst "\$PORT" < /etc/nginx/nginx.conf.template > /etc/nginx/http.d/default.conf

exec nginx -g 'daemon off;'
