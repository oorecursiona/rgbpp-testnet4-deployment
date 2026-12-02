#!/usr/bin/env python3
"""Fill the deployment results into testnet4/README.md and the SPV row of
README.md's binary table, from the variables in testnet4/runbook.vars.

  source testnet4/runbook.vars && python3 tools/fill-results.py

Run it from the repository root. Rows are matched by their label and
rewritten in place, so it can be run again after a value changes. If any
variable is missing it lists them and writes nothing. Review the result with
`git diff`.

Optional: SPV_LISTEN_ADDRESS (default: LISTEN_ADDRESS from
testnet4/spv-service/spv-service.env, else 127.0.0.1:8083) and
SPV_SERVICE_REF (default 290b0f356de72ac5316e8d43a3845aa69473c655).
"""
import os
import re
import sys

RESULTS = "testnet4/README.md"
TOP = "README.md"
SPV_ENV = "testnet4/spv-service/spv-service.env"
REQUIRED = [
    "CKB_BITCOIN_SPV_TX_HASH", "SPV_CONTRACT_TYPE_HASH", "SPV_DATA_HASH", "SPV_BIN_SIZE",
    "SPV_INIT_TX", "SPV_INSTANCE_ARGS", "BTC_LC_TYPE_HASH", "BTC_START_HEIGHT", "SPV_OWNER",
    "BTC_TIME_LOCK_TX_HASH", "BTC_TIME_LOCK_TYPE_HASH",
    "RGBPP_LOCK_TX_HASH", "RGBPP_LOCK_TYPE_HASH",
    "OWNER_LOCK_ARGS",
]


def listen_address() -> str:
    if os.environ.get("SPV_LISTEN_ADDRESS"):
        return os.environ["SPV_LISTEN_ADDRESS"]
    try:
        for line in open(SPV_ENV):
            if line.startswith("LISTEN_ADDRESS=") and line.strip().split("=", 1)[1]:
                return line.strip().split("=", 1)[1]
    except FileNotFoundError:
        pass
    return "127.0.0.1:8083"


def rows(v: dict) -> dict:
    """section title -> {row label: new value cell(s)}"""
    ref = os.environ.get("SPV_SERVICE_REF", "290b0f356de72ac5316e8d43a3845aa69473c655")
    rgbpp_config = "0x0000" + v["BTC_LC_TYPE_HASH"][2:] + v["BTC_TIME_LOCK_TYPE_HASH"][2:]
    return {
        "Bitcoin SPV": {
            "代码 cell 部署交易": f"`{v['CKB_BITCOIN_SPV_TX_HASH']}`（fghdotio/ckb-bitcoin-spv-contracts@`dd1fc88` 构建）",
            "SPV 代码 cell dep": f"`{v['CKB_BITCOIN_SPV_TX_HASH']}:0x0`，`dep_type = code`",
            "SPV 代码 type hash（`SPV_CONTRACT_TYPE_HASH`）": f"`{v['SPV_CONTRACT_TYPE_HASH']}`",
            "SPV 代码 data hash": f"`{v['SPV_DATA_HASH']}`（{int(v['SPV_BIN_SIZE']):,} 字节，SHA-256 `c060855b129ad93ad19853337e956bb0ae37b2c7c79e5cc1fdaf6cbd2498c293`）",
            "实例初始化交易": f"`{v['SPV_INIT_TX']}`",
            "实例 type script args": f"`{v['SPV_INSTANCE_ARGS']}`",
            "**实例 type script hash（`btc_lc_type_hash`）**": f"`{v['BTC_LC_TYPE_HASH']}`",
            "BTC testnet4 起始高度": f"`{v['BTC_START_HEIGHT']}`（之前的 BTC 交易无法证明）",
            "SPV cell owner": f"`{v['SPV_OWNER']}`",
        },
        "BTC time lock": {
            "部署交易": f"`{v['BTC_TIME_LOCK_TX_HASH']}`",
            "code cell dep": f"`{v['BTC_TIME_LOCK_TX_HASH']}:0x0`，`dep_type = code`",
            "config cell dep": f"`{v['BTC_TIME_LOCK_TX_HASH']}:0x1`，`dep_type = code`",
            "**type hash（code_hash，`hash_type = type`）**": f"`{v['BTC_TIME_LOCK_TYPE_HASH']}`",
            "config 数据": f"`{v['BTC_LC_TYPE_HASH']}`",
            "owner lock args": f"`{v['OWNER_LOCK_ARGS']}`",
        },
        "RGB++ lock": {
            "部署交易": f"`{v['RGBPP_LOCK_TX_HASH']}`",
            "code cell dep": f"`{v['RGBPP_LOCK_TX_HASH']}:0x0`，`dep_type = code`",
            "config cell dep": f"`{v['RGBPP_LOCK_TX_HASH']}:0x1`，`dep_type = code`",
            "**type hash（code_hash，`hash_type = type`）**": f"`{v['RGBPP_LOCK_TYPE_HASH']}`",
            "config 数据": f"`{rgbpp_config}`",
            "owner lock args": f"`{v['OWNER_LOCK_ARGS']}`",
        },
        "服务": {
            "SPV service": f"`{listen_address()}` | `fghdotio/ckb-bitcoin-spv-service@{ref[:7]}`",
        },
    }


def fill_results(text: str, table: dict) -> tuple:
    out, section, done = [], None, []
    for line in text.splitlines(keepends=True):
        m = re.match(r"^## (.+?)\s*$", line)
        if m:
            section = m.group(1)
        if section in table and line.startswith("| "):
            label = line[2:].split(" | ", 1)[0]
            if label in table[section]:
                line = f"| {label} | {table[section][label]} |\n"
                done.append((section, label))
        out.append(line)
    want = [(s, l) for s in table for l in table[s]]
    missing = [x for x in want if x not in done]
    return "".join(out), done, missing


def fill_top(text: str, v: dict) -> tuple:
    pat = re.compile(r"^\| `ckb-bitcoin-spv-type-lock` \| [^|]+ \| (`[0-9a-f]{64}`) \| [^|]+ \| .*$", re.M)
    row = (f"| `ckb-bitcoin-spv-type-lock` | {int(v['SPV_BIN_SIZE']):,} | \\1 | `{v['SPV_DATA_HASH']}` "
           f"| 已构建，在 `build/release/` |")
    new, n = pat.subn(row, text)
    return new, n


def main() -> None:
    if not os.path.exists(RESULTS) or not os.path.exists(TOP):
        sys.exit("run from the repository root")
    v = {k: os.environ.get(k, "").strip() for k in REQUIRED}
    missing = [k for k, x in v.items() if not x]
    if missing:
        sys.exit("missing (source testnet4/runbook.vars first?): " + " ".join(missing))
    for k in REQUIRED:
        if k.endswith(("_HASH", "_TX", "_ARGS")) and not re.fullmatch(r"0x[0-9a-fA-F]+", v[k]):
            sys.exit(f"{k} is not hex: {v[k]}")

    results, done, not_found = fill_results(open(RESULTS).read(), rows(v))
    if not_found:
        sys.exit("rows not found in testnet4/README.md, nothing written: "
                 + "; ".join(f"{s} / {l}" for s, l in not_found))
    top, n = fill_top(open(TOP).read(), v)
    if n != 1:
        sys.exit("SPV row not found in README.md binary table, nothing written")

    open(RESULTS, "w").write(results)
    open(TOP, "w").write(top)
    print(f"{RESULTS}: filled {len(done)} rows")
    print(f"{TOP}: filled the ckb-bitcoin-spv-type-lock row")
    left = [line.rstrip() for line in results.splitlines() if "<待填>" in line]
    if left:
        print("still to fill by hand:")
        for line in left:
            print("  " + line)
    print("review with: git diff README.md testnet4/README.md")


if __name__ == "__main__":
    main()
