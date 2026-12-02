#!/usr/bin/env python3
"""Print the results of a `ckb-cli deploy` info file as shell `export` lines.

  tools/deploy-info.py <component-dir>/deployments/deploy_info-<date>.json

For every cell in new_recipe.cell_recipes (name upper-cased, '-' -> '_'):

  <NAME>_TX_HASH       deployment transaction
  <NAME>_INDEX         output index
  <NAME>_OUTPOINT      tx_hash + 4-byte little-endian index (SPV service format)
  <NAME>_DATA_HASH     ckbhash of the cell data
  <NAME>_TYPE_HASH     Type ID type script hash (use as code_hash, hash_type = type)
  <NAME>_TYPE_ID_ARGS  Type ID args (input to tools/ckb-check.py code)

Append the output to testnet4/runbook.vars and `source` it.
"""
import json
import sys


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    info = json.load(open(sys.argv[1]))
    outputs = (info.get("cell_tx") or {}).get("outputs", [])
    for r in info["new_recipe"]["cell_recipes"]:
        name = r["name"].upper().replace("-", "_")
        idx = int(r["index"])
        rows = {
            "TX_HASH": r["tx_hash"],
            "INDEX": idx,
            "OUTPOINT": r["tx_hash"] + idx.to_bytes(4, "little").hex(),
            "DATA_HASH": r.get("data_hash", ""),
            "TYPE_HASH": r.get("type_id") or "",
        }
        if idx < len(outputs) and outputs[idx].get("type"):
            rows["TYPE_ID_ARGS"] = outputs[idx]["type"]["args"]
        for k, v in rows.items():
            print(f"export {name}_{k}={v}")


if __name__ == "__main__":
    main()
