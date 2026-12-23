#!/usr/bin/env bash
# Source this file to use the generated credentials in the current shell.
export DEMO_MODE=false
export QUALITY_TOKEN="$(openssl rand -hex 24)"
export QUALITY_VIEWER="$(openssl rand -hex 24)"
export QUALITY_ADMIN="$(openssl rand -hex 24)"
export GRAFANA_PASSWORD="$(openssl rand -hex 24)"
export QUALITY_IDENTITIES="$(printf '{"developer":{"role":"operator","token":"%s"},"reader":{"role":"viewer","token":"%s"},"owner":{"role":"admin","token":"%s"}}' "$QUALITY_TOKEN" "$QUALITY_VIEWER" "$QUALITY_ADMIN")"
