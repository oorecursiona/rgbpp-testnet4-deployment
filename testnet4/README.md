# Deployment info — BTC Testnet4

部署完成后在这里填写链上结果，下游配置（btc-assets-api、rgbpp-indexer、rgbpp-gateway、typeid-contract-cell-deps）都以本页为准。每一项都用 `tools/ckb-check.py` 从链上读回核对后再填。

浏览器：<https://pudge.explorer.nervos.org> 或 <https://explorer.ckbccc.com/testnet>

## Bitcoin SPV

| 项目 | 值 |
| --- | --- |
| 代码 cell 部署交易 | `<待填>`（fghdotio/ckb-bitcoin-spv-contracts@`dd1fc88` 构建，不复用 testnet3 的代码 cell） |
| SPV 代码 cell dep | `<tx_hash>:0x0`，`dep_type = code` |
| SPV 代码 type hash（`SPV_CONTRACT_TYPE_HASH`） | `<待填>` |
| SPV 代码 data hash | `<待填>`（构建后算出，SHA-256 应为 `c060855b129ad93ad19853337e956bb0ae37b2c7c79e5cc1fdaf6cbd2498c293`） |
| 实例初始化交易 | `<待填>` |
| 实例 type script args | `<type_id 32 字节><clients_count=0x20><flags=0xc0>` |
| **实例 type script hash（`btc_lc_type_hash`）** | `<待填>` |
| BTC testnet4 起始高度 | `<待填>`（2016 的倍数；之前的 BTC 交易无法证明） |
| client 数量 | `32` |
| SPV cell owner | `<待填>` |

## BTC time lock

| 项目 | 值 |
| --- | --- |
| 部署交易 | `<待填>` |
| code cell dep | `<tx_hash>:0x0`，`dep_type = code` |
| config cell dep | `<tx_hash>:0x1`，`dep_type = code` |
| **type hash（code_hash，`hash_type = type`）** | `<待填>` |
| data hash | `0xacf2601837ce5f47b1c465e5d3326b0f6c09c30d9213f45490fc1868ecf2decc` |
| config 数据 | `0x<btc_lc_type_hash>` |
| owner lock args | `<待填>` |

## RGB++ lock

| 项目 | 值 |
| --- | --- |
| 部署交易 | `<待填>` |
| code cell dep | `<tx_hash>:0x0`，`dep_type = code` |
| config cell dep | `<tx_hash>:0x1`，`dep_type = code` |
| **type hash（code_hash，`hash_type = type`）** | `<待填>` |
| data hash | `0x6bc1ed255c58ae71f7b90bb9f7658ef34aacd9984b83210e115aa15f4a9138ad` |
| config 数据 | `0x0000<btc_lc_type_hash><btc_time_lock_type_hash>` |
| owner lock args | `<待填>` |

## 服务

| 服务 | 地址 | 版本 |
| --- | --- | --- |
| SPV service | `<待填>` | `fghdotio/ckb-bitcoin-spv-service@<提交>`（默认 `290b0f3`） |
| btc-assets-api | `<待填>` | `<镜像 digest 或提交>` |
