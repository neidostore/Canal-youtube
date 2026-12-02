#!/bin/bash
# Sube worker.js a Cloudflare conservando los secretos y el KV ya configurados (keep_bindings).
# La clave de Cloudflare la pone el proxy de la sesión de Claude; aquí va un marcador.
set -e
cd "$(dirname "$0")"
AUT="Authorization: Bearer proxy-injected"
CUENTA=$(curl -s https://api.cloudflare.com/client/v4/accounts -H "$AUT" | python3 -c "import json,sys;print(json.load(sys.stdin)['result'][0]['id'])")
META='{"main_module":"worker.js","compatibility_date":"2026-11-01","keep_bindings":["secret_text","kv_namespace","plain_text"]}'
curl -s -X PUT "https://api.cloudflare.com/client/v4/accounts/$CUENTA/workers/scripts/neido-bot" -H "$AUT" \
  -F "metadata=$META;type=application/json" -F "worker.js=@worker.js;type=application/javascript+module" \
  | python3 -c "import json,sys;d=json.load(sys.stdin);print('desplegado' if d.get('success') else d.get('errors'))"
