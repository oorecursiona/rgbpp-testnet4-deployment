#!/usr/bin/env python3
"""Compute a CKB script hash (blake2b-256, personalization "ckb-default-hash")
over the molecule-encoded Script. No third-party dependencies.

Usage:
  tools/script-hash.py <code_hash> <hash_type> <args>
  tools/script-hash.py 0x00000000000000000000000000000000000000000000000000545950455f4944 type 0x<32-byte type id args>

hash_type: data | type | data1 | data2
"""
import hashlib
import sys

HASH_TYPES = {"data": 0, "type": 1, "data1": 2, "data2": 4}


def unhex(s: str) -> bytes:
    s = s[2:] if s.startswith("0x") else s
    return bytes.fromhex(s)


def script_bytes(code_hash: bytes, hash_type: int, args: bytes) -> bytes:
    # table Script { code_hash: Byte32, hash_type: byte, args: Bytes }
    args_field = len(args).to_bytes(4, "little") + args
    fields = [code_hash, bytes([hash_type]), args_field]
    header_len = 4 + 4 * len(fields)
    total = header_len + sum(len(f) for f in fields)
    out = total.to_bytes(4, "little")
    offset = header_len
    for f in fields:
        out += offset.to_bytes(4, "little")
        offset += len(f)
    return out + b"".join(fields)


def script_hash(code_hash: str, hash_type: str, args: str) -> str:
    ch = unhex(code_hash)
    if len(ch) != 32:
        sys.exit("code_hash must be 32 bytes")
    if hash_type not in HASH_TYPES:
        sys.exit(f"hash_type must be one of {', '.join(HASH_TYPES)}")
    data = script_bytes(ch, HASH_TYPES[hash_type], unhex(args))
    return "0x" + hashlib.blake2b(data, digest_size=32, person=b"ckb-default-hash").hexdigest()


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    print(script_hash(*sys.argv[1:]))
