# RGB++ Deployment — CKB Testnet × BTC Testnet4

在 CKB 测试网（Pudge）上为 BTC testnet4 部署一套独立的 RGB++ 基础设施：Bitcoin SPV、RGB++ lock、BTC time lock，以及链下的 SPV service 和 btc-assets-api。

目录结构沿用 [rgbpp-deployment-fgh](https://github.com/fghdotio/rgbpp-deployment-fgh) 和 [RGBPlusPlus/rgbpp-deployment](https://github.com/RGBPlusPlus/rgbpp-deployment)：一个合约一个目录，目录内放部署 TOML、二进制、config 数据、`ckb-cli` 生成的 `deployments/` 和 `migrations/`。

| 组件 | 手册 | 类型 |
| --- | --- | --- |
| Bitcoin SPV 合约与实例 | [testnet4/bitcoin-spv](./testnet4/bitcoin-spv/) | 链上 |
| BTC time lock | [testnet4/btc-time-lock](./testnet4/btc-time-lock/) | 链上 |
| RGB++ lock | [testnet4/rgbpp-lock](./testnet4/rgbpp-lock/) | 链上 |
| SPV service | [testnet4/spv-service](./testnet4/spv-service/) | 链下服务 |
| btc-assets-api | [testnet4/btc-assets-api](./testnet4/btc-assets-api/) | 链下服务 |
| 部署结果 | [testnet4/README.md](./testnet4/README.md) | 记录 |

## 来源

合约和 SPV service 用带 testnet4 支持的 fghdotio 分支：

| 组件 | 仓库与分支 | 提交 |
| --- | --- | --- |
| `ckb-bitcoin-spv-type-lock` | [fghdotio/ckb-bitcoin-spv-contracts@feat/testnet4](https://github.com/fghdotio/ckb-bitcoin-spv-contracts/tree/feat/testnet4) | `dd1fc887ca0d5a9fb8fcea62bf4dd8f2b19bdd7f` |
| `rgbpp-lock`、`btc-time-lock` | [fghdotio/rgbpp@main](https://github.com/fghdotio/rgbpp/tree/main) | `0c30420bab9e3ce3b7008bcac3cf254adc20df42` |
| SPV service | [fghdotio/ckb-bitcoin-spv-service@feat/testnet4](https://github.com/fghdotio/ckb-bitcoin-spv-service/tree/feat/testnet4) | `290b0f356de72ac5316e8d43a3845aa69473c655` |
| btc-assets-api | [RGBPlusPlus/btc-assets-api@develop](https://github.com/RGBPlusPlus/btc-assets-api) | **需先加 testnet4 支持**，见其手册 |

verifier 依赖（静态链接进合约、service 也用它生成更新）：

| 使用方 | verifier |
| --- | --- |
| SPV 合约、SPV service | [fghdotio/ckb-bitcoin-spv@5904f3d](https://github.com/fghdotio/ckb-bitcoin-spv/commit/5904f3de9759156e0f62b44ad7c5b9a870263599)（`feat/testnet4`，在 `3f7a0dd` 修复之上加 testnet4） |
| rgbpp-lock、btc-time-lock | [RGBPlusPlus/ckb-bitcoin-spv@3f7a0dd](https://github.com/RGBPlusPlus/ckb-bitcoin-spv/commit/3f7a0ddf947b35c60ce6c63b7fef2005cb12d0af) |

两把锁只调用 `verify_transaction`，不读 SPV 实例的 flags；`5904f3d` 相对 `3f7a0dd` 只改了块头更新路径，`verify_transaction` 没变，所以锁不需要重新构建。fghdotio/rgbpp@main 与 RGBPlusPlus/rgbpp 的 `0c30420` 是同一个提交。

合约二进制：

| 文件 | 字节 | SHA-256 | ckbhash（data hash） | 状态 |
| --- | --- | --- | --- | --- |
| `ckb-bitcoin-spv-type-lock` | 135,992 | `c060855b129ad93ad19853337e956bb0ae37b2c7c79e5cc1fdaf6cbd2498c293` | `0xcba6a9eb1d4b6786772c6fa3fe4efda1707c73978ed51a1d59c0fda16d8516fd` | 已构建，在 `build/release/` |
| `btc-time-lock` | 115,512 | `136334ed6c012008c78f17d856991f1d0fd3789c86320a108ff63a78e2fdcd28` | `0xacf2601837ce5f47b1c465e5d3326b0f6c09c30d9213f45490fc1868ecf2decc` | 已在 `build/release/` |
| `rgbpp-lock` | 144,552 | `f07fd3e5c4acbeed76b000e0575718f59321a4452e8a7c420a99bf78cc6fa81b` | `0x6bc1ed255c58ae71f7b90bb9f7658ef34aacd9984b83210e115aa15f4a9138ad` | 已在 `build/release/` |

SPV 合约的 SHA-256 取自该分支的 `checksums.txt`；两把锁的值与 fghdotio/rgbpp@main 的 `checksums.txt` 一致。

## testnet4 与这些合约

feat/testnet4 分支给 SPV 加了独立的链类型 **testnet4**：实例 args 的 `flags` 为 **`0xC0`**（`--bitcoin-chain-type testnet4`）。verifier 对它执行 testnet4 的规则：

- **BIP94 难度调整**：新周期目标以上一周期**第一个**块的 `nBits` 为基数，不再用最后一个块，避免 20 分钟规则引发的 block storm。
- **20 分钟最低难度规则**：非周期首块的时间比前一块晚 20 分钟以上时，必须是最低难度 `0x1d00ffff`，否则必须是周期实际难度；周期首块总是实际难度。
- **BIP94 time-warp**：周期首块的时间不能比前一块早 600 秒以上。
- **重组要比工作量**：新链的累计工作量必须在一笔交易内超过被替换的 tip，不允许 testnet3 那种跳过工作量检查的 Reset。

因此：

- 必须部署这个分支构建的 SPV 合约。测试网上现有的 SPV 代码 cell（testnet3 用的 `0x63947ffc…:0`）不认识 `0xC0`，不能复用。
- 不要用 `testnet` 初始化 testnet4 实例：`5904f3d` 也收紧了 testnet3 的难度校验，testnet3 规则下 testnet4 的 BIP94 调整会在第一个周期边界失败。
- RGB++ 两把锁不关心 BTC 网络，只认 config 里的 SPV 实例 type hash，二进制与 testnet3、主网相同。

## 部署顺序

逐条执行的命令和检查点见 **[RUNBOOK.md](RUNBOOK.md)**，各组件手册讲原理和排错。

后一步要用前一步产出的哈希，顺序不能变：

```
1. SPV 代码 cell（feat/testnet4 构建）──► SPV_CONTRACT_TYPE_HASH、SPV_CONTRACT_OUT_POINT
        │
2. SPV 实例（spv-service init --bitcoin-chain-type testnet4）──► btc_lc_type_hash = 实例 type script hash
        │
3. btc-time-lock（config = btc_lc_type_hash）──► btc_time_lock_type_hash
        │
4. rgbpp-lock（config = version | btc_lc_type_hash | btc_time_lock_type_hash）
        │
5. spv-service serve（第 2 步后就要一直运行）
6. btc-assets-api（指向 1~5 的结果）
7. 下游：rgbpp-indexer / rgbpp-gateway 的 [protocol]、typeid-contract-cell-deps
```

## 准备

**工具**

- [ckb-cli](https://github.com/nervosnetwork/ckb-cli/releases) v2.0.0 或更新，已导入 owner 私钥（`ckb-cli account import`）。
- python3（`tools/*.py` 只用标准库）。
- Docker：构建 SPV 合约（`make docker-build`）和 SPV service 镜像，运行 SPV service、btc-assets-api。

**BTC testnet4 数据源**：同级目录 [bitcoind-blockbook](../bitcoind-blockbook/) 按 `NETWORK=testnet4` 部署的 Bitcoin Core（`txindex=1`、`txospenderindex=1`，RPC `127.0.0.1:18029`）和 Blockbook（`127.0.0.1:19129`）。必须完全同步。

**CKB 测试网资金**（按上链字节精确计算，另加手续费）：

| 项目 | CKB |
| --- | --- |
| SPV 代码 cell（二进制字节数 + 126，约 136,000） | ≈ 136,000 |
| SPV 实例：info 129 + 32 个 client × 241 | 7,841 |
| btc-time-lock 代码 + config | 115,638 + 158 |
| rgbpp-lock 代码 + config | 144,678 + 192 |
| SPV service 更新手续费备用 | ≥ 1,000 |
| **合计** | **约 405,500** |

测试网水龙头每个地址只能领 300,000 CKB，要用两个地址各领一次再归集到付款地址，命令见 [RUNBOOK 0.4](RUNBOOK.md#04-ckb-账户)。

**角色和密钥**

| 角色 | 作用 | 建议 |
| --- | --- | --- |
| 合约 owner | 签代码 cell 和 config cell 的 lock，有升级权 | 单签或多签地址，私钥离线保管 |
| 部署付款地址 `FROM_ADDRESS` | 出 capacity 和手续费 | 可以就是 owner |
| SPV service 密钥 | `init` 出资、此后每次更新签名；也是 SPV cell 的 owner | 专用地址，只放够用的 CKB |

## 工具

| 脚本 | 用途 |
| --- | --- |
| [tools/deploy-script.sh](./tools/deploy-script.sh) | 在某个合约目录里跑 `ckb-cli deploy gen-txs / explain-txs / sign-txs / apply-txs` |
| [tools/spv-service.sh](./tools/spv-service.sh) | 读 `testnet4/spv-service/spv-service.env`，跑 SPV service 的 `init / serve / watch / sync` 和查询 |
| [tools/gen-config.py](./tools/gen-config.py) | 生成 `btc-time-lock-config`、`rgbpp-config`，字节与 rgbpp 的 `deploy-tool` 相同 |
| [tools/script-hash.py](./tools/script-hash.py) | 计算任意 script 的 hash |
| [tools/ckb-check.py](./tools/ckb-check.py) | 只读核对：Type ID 代码 cell 与 config、SPV 实例各 client 的高度、某个输出的 type hash |
| [tools/ckb-key.py](./tools/ckb-key.py) | 随机生成 secp256k1 私钥（ckb-cli 导入用的十六进制，或 SPV service 用的 32 字节二进制），输出 lock args 和地址，不打印私钥 |
| [tools/deploy-info.py](./tools/deploy-info.py) | 把 `deploy_info-<date>.json` 的结果（tx、outpoint、data hash、type hash、Type ID args）输出成 `export` 行；`check` 子命令在签名前逐项核对未签名交易（数据、capacity、owner lock、Type ID、output 顺序、config 内容、找零、输入、手续费） |
| [tools/fill-results.py](./tools/fill-results.py) | 把 `runbook.vars` 里的部署结果填进 `testnet4/README.md` 和本页二进制表的 SPV 行 |
| [tools/wait-tx.sh](./tools/wait-tx.sh) | 等待 CKB 交易 committed |

`gen-config.py`、`script-hash.py`、`ckb-check.py` 已用 testnet3 链上数据验证：重新生成的两份 config 与 RGBPlusPlus/rgbpp-deployment `testnet/` 下的文件逐字节相同，算出的实例 type hash 与链上一致。
