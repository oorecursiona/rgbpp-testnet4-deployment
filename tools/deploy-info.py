#!/usr/bin/env python3
"""Read a `ckb-cli deploy` info file: export its results, or check it before signing.

  tools/deploy-info.py <component-dir>/deployments/deploy_info-<date>.json

      Print the results as shell `export` lines. For every cell in
      new_recipe.cell_recipes (name upper-cased, '-' -> '_'):

        <NAME>_TX_HASH       deployment transaction
        <NAME>_INDEX         output index
        <NAME>_OUTPOINT      tx_hash + 4-byte little-endian index (SPV service format)
        <NAME>_DATA_HASH     ckbhash of the cell data
        <NAME>_TYPE_HASH     Type ID type script hash (use as code_hash, hash_type = type)
        <NAME>_TYPE_ID_ARGS  Type ID args (input to tools/ckb-check.py code)

      Append the output to testnet4/runbook.vars and `source` it.

  tools/deploy-info.py check <deploy_info.json> --owner <lock_args> --from <lock_args>
                       [--expect <cell-name>=0x<data>]...

      Check the unsigned cell transaction made by `gen` before signing
      (`ckb-cli deploy explain-txs` shows only names and capacities):

        - new cells are outputs 0..n-1 in the TOML's [[cells]] order (the locks
          read their config from output 1 of the same transaction);
        - every new cell: data equals the local file named in the component's
          TOML, capacity equals the occupied capacity, lock is secp256k1
          sighash with --owner args, type is Type ID;
        - --expect: a cell's data equals the given bytes (config cells);
        - every other output is change to --from with no type and no data;
        - every input belongs to --from; the fee is below 1 CKB.

      Prints PASS/FAIL per item and exits 1 on any FAIL.
"""
import hashlib
import json
import os
import re
import sys

TYPE_ID = "0x00000000000000000000000000000000000000000000000000545950455f4944"
SIGHASH = "0x9bd7e06f3ecf4be0f2fcd2188b23f1b9fcc88e5d4b65a8637b17723bbda3cce8"
SHANNONS = 100_000_000
MAX_FEE = SHANNONS  # 1 CKB


def ckbhash(b: bytes) -> str:
    return "0x" + hashlib.blake2b(b, digest_size=32, person=b"ckb-default-hash").hexdigest()


def unhex(s: str) -> bytes:
    return bytes.fromhex(s[2:] if s.startswith("0x") else s)


def ckb(shannons: int) -> str:
    return f"{shannons / SHANNONS:,.8f}".rstrip("0").rstrip(".") + " CKB"


def export(path: str) -> None:
    info = json.load(open(path))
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


def toml_files(component_dir: str) -> dict:
    """name -> file path from the [[cells]] entries of the component's deployment TOML."""
    tomls = [f for f in os.listdir(component_dir) if f.endswith(".toml")]
    if len(tomls) != 1:
        sys.exit(f"expected one .toml in {component_dir}, found {tomls}")
    text = open(os.path.join(component_dir, tomls[0])).read()
    files = {}
    for block in text.split("[[cells]]")[1:]:
        name = re.search(r'^\s*name\s*=\s*"([^"]+)"', block, re.M)
        loc = re.search(r'^\s*location\s*=\s*\{\s*file\s*=\s*"([^"]+)"', block, re.M)
        if name and loc:
            files[name.group(1)] = os.path.join(component_dir, loc.group(1))
    return files


def script_size(s: dict) -> int:
    return 32 + 1 + len(unhex(s["args"]))


def check(argv: list) -> None:
    import argparse

    p = argparse.ArgumentParser(prog="deploy-info.py check")
    p.add_argument("info")
    p.add_argument("--owner", required=True, help="owner lock args (lock of the new cells)")
    p.add_argument("--from", dest="payer", required=True, help="payer lock args (inputs and change)")
    p.add_argument("--expect", action="append", default=[], metavar="NAME=0xDATA")
    a = p.parse_args(argv)

    owner, payer = a.owner.lower(), a.payer.lower()
    expect = {}
    for e in a.expect:
        name, _, data = e.partition("=")
        expect[name] = unhex(data)

    info = json.load(open(a.info))
    tx = info.get("cell_tx")
    if not tx:
        sys.exit("no cell_tx in this info file (nothing to deploy?)")
    component_dir = os.path.dirname(os.path.dirname(os.path.abspath(a.info)))
    files = toml_files(component_dir)

    failures = 0

    def result(ok: bool, what: str, detail: str = "") -> None:
        nonlocal failures
        failures += not ok
        print(f"  {'PASS' if ok else 'FAIL'}  {what}" + (f"  ({detail})" if detail else ""))

    outputs, outputs_data = tx["outputs"], tx["outputs_data"]
    recipes = info["new_recipe"]["cell_recipes"]
    new_indexes = set()

    for r in recipes:
        idx = int(r["index"])
        new_indexes.add(idx)
        o, data = outputs[idx], unhex(outputs_data[idx])
        print(f"output {idx}: {r['name']}  {ckb(int(o['capacity'], 16))}, {len(data)} bytes")

        path = files.get(r["name"])
        if path and os.path.exists(path):
            local = open(path, "rb").read()
            result(data == local, f"data equals {os.path.relpath(path)}", f"{len(local)} bytes, {ckbhash(local)}")
        else:
            result(False, f"local file for {r['name']}", f"not found: {path}")
        result(ckbhash(data) == r.get("data_hash"), "data hash equals deploy recipe", ckbhash(data))
        if r["name"] in expect:
            want = expect.pop(r["name"])
            result(data == want, "data equals --expect", "0x" + data.hex())

        lock, typ = o["lock"], o.get("type")
        occupied = (8 + script_size(lock) + (script_size(typ) if typ else 0) + len(data)) * SHANNONS
        result(int(o["capacity"], 16) == occupied, "capacity equals occupied capacity", ckb(occupied))
        result(lock["code_hash"] == SIGHASH and lock["hash_type"] == "type",
               "lock is secp256k1 sighash", f"{lock['code_hash'][:10]}… {lock['hash_type']}")
        result(lock["args"].lower() == owner, "lock args equal --owner", lock["args"])
        result(bool(typ) and typ["code_hash"] == TYPE_ID and typ["hash_type"] == "type"
               and len(unhex(typ["args"])) == 32, "type is Type ID",
               f"args {typ['args']}" if typ else "no type script")
        result(bool(r.get("type_id")), "deploy recipe records the type hash", r.get("type_id") or "missing")

    for name in expect:
        result(False, f"--expect {name}", "no new cell with this name")

    order = [r["name"] for r in sorted(recipes, key=lambda r: int(r["index"]))]
    result(order == list(files) and sorted(new_indexes) == list(range(len(order))),
           "new cells are outputs 0..n-1 in TOML order (config at index 1)",
           ", ".join(f"{int(r['index'])}:{r['name']}" for r in recipes))

    for idx, o in enumerate(outputs):
        if idx in new_indexes:
            continue
        data = unhex(outputs_data[idx])
        print(f"output {idx}: change  {ckb(int(o['capacity'], 16))}")
        result(o["lock"]["args"].lower() == payer and o["lock"]["code_hash"] == SIGHASH,
               "change goes to --from", o["lock"]["args"])
        result(not o.get("type") and not data, "change has no type and no data")

    used = info.get("used_input_txs", {})
    input_total, foreign = 0, []
    print(f"inputs: {len(tx['inputs'])}")
    for i in tx["inputs"]:
        prev = i["previous_output"]
        src = used.get(prev["tx_hash"])
        if not src:
            result(False, "input found in used_input_txs", prev["tx_hash"])
            continue
        out = src["outputs"][int(prev["index"], 16)]
        input_total += int(out["capacity"], 16)
        if out["lock"]["args"].lower() != payer:
            foreign.append(out["lock"]["args"])
    result(not foreign, "every input belongs to --from", ", ".join(foreign))
    fee = input_total - sum(int(o["capacity"], 16) for o in outputs)
    result(0 < fee < MAX_FEE, "fee is positive and below 1 CKB", ckb(fee))

    print("ALL PASS" if not failures else f"{failures} FAIL — do not sign; delete the deploy_info file and run gen again")
    sys.exit(1 if failures else 0)


def main() -> None:
    if len(sys.argv) >= 2 and sys.argv[1] == "check":
        check(sys.argv[2:])
    elif len(sys.argv) == 2 and not sys.argv[1].startswith("-"):
        export(sys.argv[1])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
