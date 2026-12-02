#!/usr/bin/env python3
"""Read-only on-chain checks against a CKB RPC (no third-party dependencies).

  tools/ckb-check.py [--rpc URL] code <type_id_args>
      Find the live Type ID code cell, print outpoint, size, ckbhash (data hash),
      type hash, and the config cell at index 1 of the same tx.

  tools/ckb-check.py [--rpc URL] spv <spv_code_type_hash> <instance_args>
      Read a Bitcoin SPV instance: info cell, tip client and every client's
      BTC height range and tip block hash.

  tools/ckb-check.py [--rpc URL] tx-type <tx_hash> <output_index>
      Print an output's type script and its script hash.
"""
import argparse
import hashlib
import json
import sys
import urllib.request

TYPE_ID = "0x00000000000000000000000000000000000000000000000000545950455f4944"
HASH_TYPES = {"data": 0, "type": 1, "data1": 2, "data2": 4}


def ckbhash(b: bytes) -> str:
    return "0x" + hashlib.blake2b(b, digest_size=32, person=b"ckb-default-hash").hexdigest()


def script_hash(s: dict) -> str:
    code_hash = bytes.fromhex(s["code_hash"][2:])
    args = bytes.fromhex(s["args"][2:])
    fields = [code_hash, bytes([HASH_TYPES[s["hash_type"]]]), len(args).to_bytes(4, "little") + args]
    header = 4 + 4 * len(fields)
    out, off = (header + sum(map(len, fields))).to_bytes(4, "little"), header
    for f in fields:
        out += off.to_bytes(4, "little")
        off += len(f)
    return ckbhash(out + b"".join(fields))


class Rpc:
    def __init__(self, url: str):
        self.url = url

    def __call__(self, method, *params):
        body = json.dumps({"id": 1, "jsonrpc": "2.0", "method": method, "params": list(params)}).encode()
        req = urllib.request.Request(self.url, body, {"content-type": "application/json", "user-agent": "ckb-check"})
        r = json.load(urllib.request.urlopen(req, timeout=30))
        if "error" in r:
            sys.exit(f"RPC error: {r['error']}")
        return r["result"]


def get_cells(rpc, script, limit="0x64"):
    out, cursor = [], None
    while True:
        params = [{"script": script, "script_type": "type"}, "asc", limit]
        if cursor:
            params.append(cursor)
        page = rpc("get_cells", *params)
        out += page["objects"]
        if len(page["objects"]) < int(limit, 16):
            return out
        cursor = page["last_cursor"]


def cmd_code(rpc, args):
    type_script = {"code_hash": TYPE_ID, "hash_type": "type", "args": args.type_args}
    cells = get_cells(rpc, type_script)
    print(f"type id args  {args.type_args}")
    print(f"type hash     {script_hash(type_script)}  (use as code_hash with hash_type=type)")
    print(f"live cells    {len(cells)}  (must be 1)")
    for c in cells:
        tx, idx = c["out_point"]["tx_hash"], c["out_point"]["index"]
        data = bytes.fromhex(c["output_data"][2:])
        print(f"  outpoint    {tx}:{idx}")
        print(f"  size        {len(data)} bytes, capacity {int(c['output']['capacity'], 16) / 1e8} CKB")
        print(f"  data hash   {ckbhash(data)}")
        print(f"  lock        {c['output']['lock']}")
        print(f"  mock build  {b'Mock Bitcoin' in data}  (must be False)")
        cfg = rpc("get_live_cell", {"tx_hash": tx, "index": "0x1"}, True)
        print(f"  config :0x1 {cfg['status']}")
        if cfg["status"] == "live":
            d = cfg["cell"]["data"]["content"]
            print(f"  config data {d}")
            print(f"  config hash {ckbhash(bytes.fromhex(d[2:]))}")


def cmd_spv(rpc, args):
    script = {"code_hash": args.code_type_hash, "hash_type": "type", "args": args.instance_args}
    raw = bytes.fromhex(args.instance_args[2:])
    print(f"instance type hash  {script_hash(script)}  (= btc_lc_type_hash in RGB++ configs)")
    if len(raw) == 34:
        flags = raw[33]
        chain = {0x00: "mainnet", 0x80: "testnet", 0x40: "signet", 0xC0: "testnet4"}[flags & 0xC0]
        print(f"type_id 0x{raw[:32].hex()}  clients_count {raw[32]}  flags 0x{flags:02x} ({chain})")
    cells = get_cells(rpc, script)
    info, clients = None, {}
    for c in cells:
        data = bytes.fromhex(c["output_data"][2:])
        op = f"{c['out_point']['tx_hash']}:{c['out_point']['index']}"
        if len(data) == 1:
            info = (op, data[0])
        else:
            cid = data[0]
            tip = data[1:33][::-1].hex()
            min_h = int.from_bytes(data[33:37], "little")
            max_h = int.from_bytes(data[37:41], "little")
            clients[cid] = (op, min_h, max_h, tip)
    print(f"live cells          {len(cells)}")
    if info:
        print(f"info cell           {info[0]}  tip_client_id {info[1]}")
    for cid in sorted(clients):
        op, mn, mx, tip = clients[cid]
        mark = "  <- tip" if info and cid == info[1] else ""
        print(f"  client {cid:3d}  btc {mn}..{mx}  tip {tip}  {op}{mark}")


def cmd_tx_type(rpc, args):
    tx = rpc("get_transaction", args.tx_hash)["transaction"]
    out = tx["outputs"][int(args.index, 0)]
    if not out["type"]:
        sys.exit("output has no type script")
    print(json.dumps(out["type"], indent=2))
    print(f"type script hash  {script_hash(out['type'])}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--rpc", default="https://testnet.ckb.dev/rpc")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("code")
    c.add_argument("type_args")
    s = sub.add_parser("spv")
    s.add_argument("code_type_hash")
    s.add_argument("instance_args")
    t = sub.add_parser("tx-type")
    t.add_argument("tx_hash")
    t.add_argument("index")
    a = p.parse_args()
    rpc = Rpc(a.rpc)
    {"code": cmd_code, "spv": cmd_spv, "tx-type": cmd_tx_type}[a.cmd](rpc, a)


if __name__ == "__main__":
    main()
