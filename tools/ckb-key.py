#!/usr/bin/env python3
"""Generate a CKB secp256k1 private key, or show the address of an existing one.
Standard library only. The private key is never printed.

  tools/ckb-key.py gen <file> [--raw] [--export PREFIX]
      Write a new random key to <file> (mode 600, refuses to overwrite).
      Default: one line of hex, the format `ckb-cli account import --privkey-path` reads.
      --raw: 32 raw bytes, the format of the SPV service --key-file.

  tools/ckb-key.py info <file> [--export PREFIX]
      Read a key file (hex line or 32 raw bytes) and print its address.

Output: lock args, testnet full address (secp256k1-blake160 sighash) and the
mainnet one. With --export PREFIX, print `export PREFIX_ADDRESS=… PREFIX_LOCK_ARGS=…`
lines instead (testnet), ready to append to testnet4/runbook.vars.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import secrets
import sys

# secp256k1
P = 2**256 - 2**32 - 977
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
     0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)

SECP256K1_BLAKE160_CODE_HASH = bytes.fromhex("9bd7e06f3ecf4be0f2fcd2188b23f1b9fcc88e5d4b65a8637b17723bbda3cce8")
BECH32M_CONST = 0x2BC830A3
CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"


def point_add(a, b):
    if a is None:
        return b
    if b is None:
        return a
    if a[0] == b[0] and (a[1] + b[1]) % P == 0:
        return None
    if a == b:
        lam = 3 * a[0] * a[0] * pow(2 * a[1], -1, P) % P
    else:
        lam = (b[1] - a[1]) * pow(b[0] - a[0], -1, P) % P
    x = (lam * lam - a[0] - b[0]) % P
    return x, (lam * (a[0] - x) - a[1]) % P


def pubkey(priv: int) -> bytes:
    r, q = None, G
    while priv:
        if priv & 1:
            r = point_add(r, q)
        q = point_add(q, q)
        priv >>= 1
    return bytes([2 + (r[1] & 1)]) + r[0].to_bytes(32, "big")


def blake160(data: bytes) -> bytes:
    return hashlib.blake2b(data, digest_size=32, person=b"ckb-default-hash").digest()[:20]


def bech32m(hrp: str, payload: bytes) -> str:
    acc, bits, data = 0, 0, []
    for b in payload:
        acc, bits = (acc << 8) | b, bits + 8
        while bits >= 5:
            bits -= 5
            data.append((acc >> bits) & 31)
    if bits:
        data.append((acc << (5 - bits)) & 31)

    def polymod(values):
        gen = [0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3]
        chk = 1
        for v in values:
            top = chk >> 25
            chk = (chk & 0x1FFFFFF) << 5 ^ v
            for i in range(5):
                chk ^= gen[i] if (top >> i) & 1 else 0
        return chk

    expanded = [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]
    pm = polymod(expanded + data + [0] * 6) ^ BECH32M_CONST
    checksum = [(pm >> 5 * (5 - i)) & 31 for i in range(6)]
    return hrp + "1" + "".join(CHARSET[d] for d in data + checksum)


def full_address(hrp: str, args: bytes) -> str:
    # RFC 0021 full format: 0x00 | code_hash | hash_type (type = 0x01) | args
    return bech32m(hrp, b"\x00" + SECP256K1_BLAKE160_CODE_HASH + b"\x01" + args)


def read_key(path: str) -> int:
    raw = open(path, "rb").read()
    if len(raw) != 32:
        text = raw.decode().strip()
        raw = bytes.fromhex(text[2:] if text.startswith("0x") else text)
    if len(raw) != 32:
        sys.exit(f"{path}: expected 32 bytes or 64 hex characters")
    k = int.from_bytes(raw, "big")
    if not 0 < k < N:
        sys.exit(f"{path}: not a valid secp256k1 private key")
    return k


def report(k: int, export: str | None) -> None:
    args = blake160(pubkey(k))
    if export:
        print(f"export {export}_ADDRESS={full_address('ckt', args)}")
        print(f"export {export}_LOCK_ARGS=0x{args.hex()}")
    else:
        print(f"lock_arg  0x{args.hex()}")
        print(f"testnet   {full_address('ckt', args)}")
        print(f"mainnet   {full_address('ckb', args)}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gen")
    g.add_argument("file")
    g.add_argument("--raw", action="store_true")
    g.add_argument("--export", metavar="PREFIX")
    i = sub.add_parser("info")
    i.add_argument("file")
    i.add_argument("--export", metavar="PREFIX")
    a = p.parse_args()

    if a.cmd == "gen":
        while True:
            k = int.from_bytes(secrets.token_bytes(32), "big")
            if 0 < k < N:
                break
        data = k.to_bytes(32, "big") if a.raw else (k.to_bytes(32, "big").hex() + "\n").encode()
        try:
            fd = os.open(a.file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            sys.exit(f"{a.file} already exists; not overwriting a key")
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        print(f"wrote {a.file}", file=sys.stderr)
    else:
        k = read_key(a.file)
    report(k, a.export)


if __name__ == "__main__":
    main()
