#!/usr/bin/env bash
# Optional lab gateway. Run only on a trusted Linux Docker development machine.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
base="$PWD/.local/lab"
export XDG_CONFIG_HOME="$base/config" XDG_STATE_HOME="$base/state" XDG_DATA_HOME="$base/data"
mkdir -p "$base"
if [[ ! -e "$base/tls" ]]; then
    openshell-gateway generate-certs --output-dir "$base/tls" --server-san 127.0.0.1 --server-san localhost
fi
registration="$XDG_CONFIG_HOME/openshell/gateways/total-health"
if [[ ! -f "$registration/metadata.json" ]]; then
    mkdir -p "$registration/mtls"
    install -m 600 "$base"/tls/client/tls.* "$base/tls/ca.crt" "$registration/mtls/"
    # On first registration the endpoint is not listening yet.
    openshell gateway add https://127.0.0.1:18670 --local --name total-health
fi
cat > "$base/gateway.toml" <<TOML
[openshell]
version = 2
[openshell.gateway]
bind_address = "127.0.0.1:18670"
compute_driver = "docker"
guest_tls_ca = "$base/tls/ca.crt"
[openshell.gateway.gateway_jwt]
signing_key_path = "$base/tls/jwt/signing.pem"
public_key_path = "$base/tls/jwt/public.pem"
kid_path = "$base/tls/jwt/kid"
gateway_id = "total-health"
[openshell.drivers.docker]
sandbox_runtime_image = "ghcr.io/nvidia/openshell/sandbox:0.1.9"
supervisor_image = "ghcr.io/nvidia/openshell/supervisor:0.1.9"
image_pull_policy = "if_not_present"
sandbox_label = "total-health"
TOML
exec openshell-gateway --config "$base/gateway.toml" \
    --tls-key "$base/tls/server/tls.key" --tls-cert "$base/tls/server/tls.crt" \
    --tls-client-ca "$base/tls/ca.crt" --enable-mtls-auth=true
