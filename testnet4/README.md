# Deployment info — BTC Testnet4

部署完成后在这里填写链上结果，下游配置（btc-assets-api、rgbpp-indexer、rgbpp-gateway、typeid-contract-cell-deps）都以本页为准。每一项都用 `tools/ckb-check.py` 从链上读回核对后再填。

浏览器：<https://pudge.explorer.nervos.org> 或 <https://explorer.ckbccc.com/testnet>

## Bitcoin SPV

| 项目 | 值 |
| --- | --- |
| 代码 cell 部署交易 | `0xcdc074e285f8e7795c60d0595fdce013be8a8c609df46656648cb4d6044be6f1`（fghdotio/ckb-bitcoin-spv-contracts@`dd1fc88` 构建） |
| SPV 代码 cell dep | `0xcdc074e285f8e7795c60d0595fdce013be8a8c609df46656648cb4d6044be6f1:0x0`，`dep_type = code` |
| SPV 代码 type hash（`SPV_CONTRACT_TYPE_HASH`） | `0xee4cfcfc25e0bbd1370840ea186e3137f1b22e3ed9d552143920ed58cd269f6e` |
| SPV 代码 data hash | `0xcba6a9eb1d4b6786772c6fa3fe4efda1707c73978ed51a1d59c0fda16d8516fd`（135,992 字节，SHA-256 `c060855b129ad93ad19853337e956bb0ae37b2c7c79e5cc1fdaf6cbd2498c293`） |
| 实例初始化交易 | `0xbbaaedbd2d888e02030154059edba931cfcbaf6b33e06d9be585209ba5210c8c` |
| 实例 type script args | `0x6f86d293a18a568402b9bc990fed886d75359d61e28b852179c5b45d5046673d20c0` |
| **实例 type script hash（`btc_lc_type_hash`）** | `0xfe73d55991ef56a8b511e7529176861d6f139739718201686243588fa3b54beb` |
| BTC testnet4 起始高度 | `163296`（之前的 BTC 交易无法证明） |
| client 数量 | `32` |
| SPV cell owner | `ckt1qzda0cr08m85hc8jlnfp3zer7xulejywt49kt2rr0vthywaa50xwsqgkxhpl0a25fp5z8m2hmjf4uzw9sx3h3jszpcqyl` |

## BTC time lock

| 项目 | 值 |
| --- | --- |
| 部署交易 | `0x9a3f4c9f12579b433d2c1a821bf7a03512168a08860749b6b0717ea2a546026d` |
| code cell dep | `0x9a3f4c9f12579b433d2c1a821bf7a03512168a08860749b6b0717ea2a546026d:0x0`，`dep_type = code` |
| config cell dep | `0x9a3f4c9f12579b433d2c1a821bf7a03512168a08860749b6b0717ea2a546026d:0x1`，`dep_type = code` |
| **type hash（code_hash，`hash_type = type`）** | `0xa9899b3b247b0486e264e0b6a71714cd22eee237ea1d6f6276d102ddc993a6c6` |
| data hash | `0xacf2601837ce5f47b1c465e5d3326b0f6c09c30d9213f45490fc1868ecf2decc` |
| config 数据 | `0xfe73d55991ef56a8b511e7529176861d6f139739718201686243588fa3b54beb` |
| owner lock args | `0x1635c3f7f554486823ed57dc935e09c581a378ca` |

## RGB++ lock

| 项目 | 值 |
| --- | --- |
| 部署交易 | `0x0b22b592f5e873cb9084a682a1d86cb9fc2b48ecebb342dbe1077014c08c5ca4` |
| code cell dep | `0x0b22b592f5e873cb9084a682a1d86cb9fc2b48ecebb342dbe1077014c08c5ca4:0x0`，`dep_type = code` |
| config cell dep | `0x0b22b592f5e873cb9084a682a1d86cb9fc2b48ecebb342dbe1077014c08c5ca4:0x1`，`dep_type = code` |
| **type hash（code_hash，`hash_type = type`）** | `0x633d6d41e668c86960f85f50bcebbf59d08a281ced4ecf329e82ac6bda4d07ab` |
| data hash | `0x6bc1ed255c58ae71f7b90bb9f7658ef34aacd9984b83210e115aa15f4a9138ad` |
| config 数据 | `0x0000fe73d55991ef56a8b511e7529176861d6f139739718201686243588fa3b54beba9899b3b247b0486e264e0b6a71714cd22eee237ea1d6f6276d102ddc993a6c6` |
| owner lock args | `0x1635c3f7f554486823ed57dc935e09c581a378ca` |

## 服务

| 服务 | 地址 | 版本 |
| --- | --- | --- |
| SPV service | `127.0.0.1:8083` | `fghdotio/ckb-bitcoin-spv-service@290b0f3` |
| btc-assets-api | `<待填>` | `<镜像 digest 或提交>` |
