#!/usr/bin/env python3
"""Generate RGB++ config cell data (same bytes as rgbpp/crates/deploy-tool).

  BTCTimeLockConfig = btc_lc_type_hash (Byte32)                          -> 32 bytes
  RGBPPConfig       = version (Uint16 LE) | btc_lc_type_hash | btc_time_lock_type_hash -> 66 bytes

Usage:
  tools/gen-config.py btc-time-lock -o <file> --btc-lc-type-hash 0x..
  tools/gen-config.py rgbpp -o <file> --btc-lc-type-hash 0x.. --btc-time-lock-type-hash 0x.. [--version 0]
"""
import argparse
import hashlib


def byte32(value: str) -> bytes:
    raw = bytes.fromhex(value[2:] if value.startswith("0x") else value)
    if len(raw) != 32:
        raise argparse.ArgumentTypeError(f"expected 32 bytes, got {len(raw)}")
    return raw


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("kind", choices=["btc-time-lock", "rgbpp"])
    p.add_argument("-o", "--output", required=True)
    p.add_argument("--btc-lc-type-hash", type=byte32, required=True,
                   help="type script hash of the SPV *instance* (not the SPV code cell type id)")
    p.add_argument("--btc-time-lock-type-hash", type=byte32, help="btc-time-lock code cell type id hash (rgbpp only)")
    p.add_argument("--version", type=int, default=0, help="RGBPPConfig.version, u16 (rgbpp only)")
    a = p.parse_args()

    if a.kind == "btc-time-lock":
        data = a.btc_lc_type_hash
    else:
        if a.btc_time_lock_type_hash is None:
            p.error("rgbpp needs --btc-time-lock-type-hash")
        data = a.version.to_bytes(2, "little") + a.btc_lc_type_hash + a.btc_time_lock_type_hash

    with open(a.output, "wb") as f:
        f.write(data)
    ckbhash = hashlib.blake2b(data, digest_size=32, person=b"ckb-default-hash").hexdigest()
    print(f"{a.output}: {len(data)} bytes, data 0x{data.hex()}, ckbhash 0x{ckbhash}")


if __name__ == "__main__":
    main()
