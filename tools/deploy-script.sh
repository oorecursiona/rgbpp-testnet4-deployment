#!/usr/bin/env bash
# Wrapper around `ckb-cli deploy` for one contract directory under testnet4/.
#
#   tools/deploy-script.sh <component-dir> gen
#   tools/deploy-script.sh <component-dir> explain
#   tools/deploy-script.sh <component-dir> sign [<account: lock args or address>]
#   tools/deploy-script.sh <component-dir> apply
#
# <component-dir> is testnet4/bitcoin-spv, testnet4/btc-time-lock or testnet4/rgbpp-lock.
# The TOML's relative paths resolve against that directory, so every ckb-cli call runs there.
#
# Environment:
#   FROM_ADDRESS   (gen) address paying capacity and fee; required
#   CKB_RPC        default https://testnet.ckb.dev/rpc
#   FEE_RATE       shannons/KB, default 2000
#   DEPLOY_DATE    picks deployments/deploy_info-<date>.json, default today (UTC).
#                  Set it explicitly when signing or applying on a later day.
set -euo pipefail

usage() { sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'; exit 1; }
[[ $# -ge 2 ]] || usage

COMPONENT_DIR=$1
CMD=$2
CKB_RPC=${CKB_RPC:-https://testnet.ckb.dev/rpc}
FEE_RATE=${FEE_RATE:-2000}
DEPLOY_DATE=${DEPLOY_DATE:-$(date -u +%F)}

case "$(basename "$COMPONENT_DIR")" in
  bitcoin-spv)   CONFIG=spv.toml ;;
  btc-time-lock) CONFIG=btc-time-lock.toml ;;
  rgbpp-lock)    CONFIG=rgbpp-lock.toml ;;
  *) echo "unknown component dir: $COMPONENT_DIR" >&2; exit 1 ;;
esac

cd "$COMPONENT_DIR"
INFO_FILE="deployments/deploy_info-${DEPLOY_DATE}.json"
mkdir -p deployments migrations

case "$CMD" in
  gen)
    : "${FROM_ADDRESS:?set FROM_ADDRESS to the address paying for the deployment}"
    if [[ -e "$INFO_FILE" ]]; then
      echo "$INFO_FILE already exists; move it away or set DEPLOY_DATE" >&2
      exit 1
    fi
    if [[ -f checksums.txt ]]; then
      shasum -a 256 -c checksums.txt
    fi
    ckb-cli --url "$CKB_RPC" deploy gen-txs \
      --deployment-config "$CONFIG" \
      --fee-rate "$FEE_RATE" \
      --from-address "$FROM_ADDRESS" \
      --info-file "$INFO_FILE" \
      --migration-dir migrations
    echo "deploy info: $COMPONENT_DIR/$INFO_FILE"
    ;;
  explain)
    ckb-cli --url "$CKB_RPC" deploy explain-txs --info-file "$INFO_FILE"
    ;;
  sign)
    ACCOUNT=${3:?pass the signing account (lock args or address)}
    ckb-cli --url "$CKB_RPC" deploy sign-txs --add-signatures \
      --info-file "$INFO_FILE" \
      --from-account "$ACCOUNT"
    ;;
  apply)
    ckb-cli --url "$CKB_RPC" deploy apply-txs \
      --info-file "$INFO_FILE" \
      --migration-dir migrations
    ;;
  *)
    usage
    ;;
esac
