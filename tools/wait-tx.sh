#!/usr/bin/env bash
# Wait until a CKB transaction is committed.
#
#   tools/wait-tx.sh <tx_hash> [timeout_seconds]
#
# CKB_RPC defaults to https://testnet.ckb.dev/rpc. Exits 1 on rejected/unknown after timeout.
set -euo pipefail

TX=${1:?tx hash}
TIMEOUT=${2:-900}
CKB_RPC=${CKB_RPC:-https://testnet.ckb.dev/rpc}

deadline=$(( $(date +%s) + TIMEOUT ))
while :; do
  status=$(curl -s -X POST -H 'content-type: application/json' \
    -d "{\"id\":1,\"jsonrpc\":\"2.0\",\"method\":\"get_transaction\",\"params\":[\"$TX\"]}" "$CKB_RPC" |
    python3 -c 'import json,sys;r=json.load(sys.stdin).get("result") or {};print((r.get("tx_status") or {}).get("status","unknown"))' ||
    echo error)
  echo "$(date -u +%T) $TX $status"
  case "$status" in
    committed) exit 0 ;;
    rejected) exit 1 ;;
  esac
  if (( $(date +%s) >= deadline )); then
    echo "timeout after ${TIMEOUT}s" >&2
    exit 1
  fi
  sleep 10
done
