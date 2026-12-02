#!/usr/bin/env bash
# Run ckb-bitcoin-spv-service (fghdotio fork, feat/testnet4) for the BTC testnet4 SPV instance.
#
#   tools/spv-service.sh init      create the SPV instance on CKB and the local storage (once)
#   tools/spv-service.sh serve     keep the instance updated and serve JSON-RPC
#   tools/spv-service.sh watch     read-only JSON-RPC, never sends CKB transactions
#   tools/spv-service.sh sync      rebuild local storage from the on-chain instance
#   tools/spv-service.sh status    call getSyncStatus on the running service
#   tools/spv-service.sh proof <txid> <tx-index> [confirmations]
#
# Settings come from ENV_FILE (default testnet4/spv-service/spv-service.env, not committed).
# See testnet4/spv-service/README.md.
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
ENV_FILE=${ENV_FILE:-$ROOT/testnet4/spv-service/spv-service.env}
[[ -f "$ENV_FILE" ]] || { echo "missing $ENV_FILE (copy spv-service.env.example)" >&2; exit 1; }
# shellcheck disable=SC1090
set -a; source "$ENV_FILE"; set +a

BIN=${BIN:-ckb-bitcoin-spv-service}
LISTEN=${LISTEN_ADDRESS:-127.0.0.1:8083}

btc_args=(--bitcoin-endpoint "$BTC_RPC_URL")
if [[ -n "${BTC_RPC_USER:-}" ]]; then
  btc_args+=(--bitcoin-endpoint-username "$BTC_RPC_USER" --bitcoin-endpoint-password "$BTC_RPC_PASSWORD")
fi
if [[ -n "${ELECTRS_URL:-}" ]]; then
  btc_args+=(--electrs-endpoint "$ELECTRS_URL")
fi
ckb_ro_args=(--ckb-endpoint "$CKB_RPC" --network-type testnet)
fee_args=(--ckb-fee-rate "${CKB_FEE_RATE:-1000}")

case "${1:-}" in
  init)
    : "${BTC_START_HEIGHT:?set BTC_START_HEIGHT}" "${SPV_CONTRACT_TYPE_HASH:?}" "${SPV_CONTRACT_OUT_POINT:?}" "${SPV_OWNER:?}"
    if (( BTC_START_HEIGHT % 2016 != 0 )); then
      echo "BTC_START_HEIGHT must be a multiple of 2016" >&2; exit 1
    fi
    "$BIN" init -v \
      --data-dir "$DATA_DIR" \
      "${ckb_ro_args[@]}" "${fee_args[@]}" \
      --key-file "$KEY_FILE" \
      "${btc_args[@]}" \
      --bitcoin-start-height "$BTC_START_HEIGHT" \
      --bitcoin-chain-type testnet4 \
      --spv-clients-count "$SPV_CLIENTS_COUNT" \
      --spv-contract-type-hash "$SPV_CONTRACT_TYPE_HASH" \
      --spv-contract-out-point "$SPV_CONTRACT_OUT_POINT" \
      --spv-owner "$SPV_OWNER"
    ;;
  serve)
    "$BIN" serve -v \
      --data-dir "$DATA_DIR" \
      "${ckb_ro_args[@]}" "${fee_args[@]}" \
      --key-file "$KEY_FILE" \
      "${btc_args[@]}" \
      --listen-address "$LISTEN" \
      --interval "${SERVE_INTERVAL:-30}" \
      --spv-headers-update-limit "${SPV_HEADERS_UPDATE_LIMIT:-30}" \
      --spv-reorg-headers-max "${SPV_REORG_HEADERS_MAX:-100}" \
      --bitcoin-headers-download-batch-size "${BTC_HEADERS_BATCH_SIZE:-100}"
    ;;
  watch)
    "$BIN" watch -v \
      --data-dir "$DATA_DIR" \
      "${ckb_ro_args[@]}" \
      "${btc_args[@]}" \
      --listen-address "$LISTEN"
    ;;
  sync)
    "$BIN" sync -v \
      --data-dir "$DATA_DIR" \
      "${ckb_ro_args[@]}" \
      "${btc_args[@]}" \
      --spv-contract-out-point "$SPV_CONTRACT_OUT_POINT" \
      --spv-cell-out-point "${SPV_CELL_OUT_POINT:?set SPV_CELL_OUT_POINT to any cell of the instance}"
    ;;
  status)
    curl -s -X POST -H 'Content-Type: application/json' \
      -d '{"jsonrpc":"2.0","method":"getSyncStatus","params":[],"id":1}' "http://$LISTEN"
    echo
    ;;
  proof)
    TXID=${2:?txid (no 0x)}; IDX=${3:?tx index in block}; CONF=${4:-0}
    curl -s -X POST -H 'Content-Type: application/json' \
      -d "{\"jsonrpc\":\"2.0\",\"method\":\"getTxProof\",\"params\":[\"${TXID#0x}\",$IDX,$CONF],\"id\":1}" "http://$LISTEN"
    echo
    ;;
  *)
    sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'
    exit 1
    ;;
esac
