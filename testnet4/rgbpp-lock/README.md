# RGB++ Lock — BTC Testnet4

RGB++ 资产在 CKB 上的 lock，args 是 `out_index | btc_txid`，表示资产绑定在哪个 BTC UTXO 上。解锁时验证对应的 BTC 交易（通过 SPV 证明）花掉了这个 UTXO，并在 OP_RETURN 里承诺了这笔 CKB 交易。

## 目录

```
rgbpp-lock.toml                     ckb-cli 部署配置（两个 cell：代码、config）
build/release/rgbpp-lock            合约二进制（fghdotio/rgbpp@main，`0c30420`）
checksums.txt                       SHA-256
config-bins/rgbpp-config            第 2 步生成
deployments/  migrations/           ckb-cli 生成，部署后提交
```

## 链上布局

与 btc-time-lock 相同：代码是部署交易的 `outputs[0]`，config 是同一交易的 `outputs[1]`，使用方同时引用 `<tx>:0x0` 和 `<tx>:0x1`（都是 `dep_type = code`，排在 dep group 前）。

config 格式（molecule `RGBPPConfig`，66 字节）：

| 字段 | 长度 | 值 |
| --- | --- | --- |
| `version` | 2（小端） | `0`，与 testnet3、主网一致 |
| `btc_lc_type_hash` | 32 | testnet4 SPV **实例**的 type script hash |
| `btc_time_lock_type_hash` | 32 | testnet4 btc-time-lock 的 type hash |

rgbpp-lock 用 `btc_time_lock_type_hash` 判断哪些输出是 BTC time lock（leap 到 CKB 的输出必须用它锁住），所以它必须指向本网络刚部署的那一个。

## 前置条件

- `btc_lc_type_hash`：[bitcoin-spv 手册](../bitcoin-spv/README.md#3-初始化-spv-实例)。
- `btc_time_lock_type_hash`：[btc-time-lock 手册](../btc-time-lock/README.md#4-读出并核对)，且该交易已上链。
- owner / 付款地址有约 144,900 CKB 加手续费。

## 1. 核对二进制

```bash
cd testnet4/rgbpp-lock
shasum -a 256 -c checksums.txt
```

```bash
grep -c "Mock Bitcoin" build/release/rgbpp-lock
```

第二条应输出 `0`。data hash 应为 `0x6bc1ed255c58ae71f7b90bb9f7658ef34aacd9984b83210e115aa15f4a9138ad`（144,552 字节）。

这一版比 2024 年部署的旧版多 4 个代码提交，其中 [`d07fb09`](https://github.com/fghdotio/rgbpp/commit/d07fb095301f3a9f1723043b9cecf80748580738) 允许 lock witness 为 4 字节下标、从指定 input 的 witness 读取解锁数据，旧格式 witness 仍然有效。详见 RGBPlusPlus [PLAN 第二节](https://github.com/RGBPlusPlus/rgbpp-deployment/blob/master/docs/verifier-fix-2026-11/PLAN.md#二代码变更)。从源码复现的命令同 [btc-time-lock](../btc-time-lock/README.md#1-核对二进制)。

## 2. 生成 config

```bash
python3 tools/gen-config.py rgbpp \
  -o testnet4/rgbpp-lock/config-bins/rgbpp-config \
  --version 0 \
  --btc-lc-type-hash <BTC_LC_TYPE_HASH> \
  --btc-time-lock-type-hash <BTC_TIME_LOCK_TYPE_HASH>
```

输出应是 66 字节：`0x0000` + `<BTC_LC_TYPE_HASH>` + `<BTC_TIME_LOCK_TYPE_HASH>`。等价的 rgbpp 工具命令：

```bash
cargo run --bin deploy-tool -- -o rgbpp-config gen-rgbpp-config --version 0 --btc-lc-type-hash <BTC_LC_TYPE_HASH> --btc-time-lock-type-hash <BTC_TIME_LOCK_TYPE_HASH>
```

## 3. 部署

1. 编辑 `rgbpp-lock.toml`，把 `[lock].args` 换成 owner 的 lock args。

2. 生成并检查。如果和 btc-time-lock 用同一个付款地址，必须等 btc-time-lock 的交易 committed 后再生成，否则两笔可能选中同一个资金 cell：

   ```bash
   FROM_ADDRESS=<FROM_ADDRESS> tools/deploy-script.sh testnet4/rgbpp-lock gen
   ```

   ```bash
   tools/deploy-script.sh testnet4/rgbpp-lock explain
   ```

   | 核对项 | 期望 |
   | --- | --- |
   | `outputs[0]` | `rgbpp-lock`，144,678 CKB，Type ID |
   | `outputs[1]` | `rgbpp-lock-config`，192 CKB，Type ID |
   | `outputs_data[1]` | `0x0000<BTC_LC_TYPE_HASH><BTC_TIME_LOCK_TYPE_HASH>` |
   | 所有新 cell 的 lock | owner |

   `explain` 只显示名字和 capacity，其余各项用 `check` 从 deploy_info 核对（含 output 顺序和 config 内容）：

   ```bash
   python3 tools/deploy-info.py check testnet4/rgbpp-lock/deployments/deploy_info-<date>.json --owner <OWNER_LOCK_ARGS> --from <FROM_LOCK_ARGS> --expect rgbpp-lock-config=0x0000<BTC_LC_TYPE_HASH 去 0x><BTC_TIME_LOCK_TYPE_HASH 去 0x>
   ```

   最后一行不是 `ALL PASS` 就不要签。

3. 签名（付款账户，见 [bitcoin-spv 手册](../bitcoin-spv/README.md#2-部署-spv-代码-cell)）、广播：

   ```bash
   tools/deploy-script.sh testnet4/rgbpp-lock sign <FROM_LOCK_ARGS>
   ```

   ```bash
   tools/deploy-script.sh testnet4/rgbpp-lock apply
   ```

## 4. 读出并核对

```bash
python3 -c "import json,sys;[print(r['name'],r['tx_hash'],r['index'],r['type_id']) for r in json.load(open(sys.argv[1]))['new_recipe']['cell_recipes']]" testnet4/rgbpp-lock/deployments/deploy_info-<date>.json
```

`rgbpp-lock` 那一项的 `type_id` 就是 RGB++ lock 的 `code_hash`（`hash_type = type`）。上链后：

```bash
python3 tools/ckb-check.py code <RGBPP_LOCK_TYPE_ID_ARGS>
```

要求：live 代码 cell 恰 1 个、data hash `0x6bc1ed25…`、`mock build False`、`config :0x1 live`、config 数据与第 2 步一致。

## 5. 端到端验收

部署完不等于可用。SPV service 在运行、btc-assets-api 接好之后，在 testnet4 上至少走通一次：

1. 在 CKB 上发一个测试 xUDT，并 leap 到一个 BTC testnet4 UTXO（产出 rgbpp-lock cell）。
2. BTC → BTC 转账一次（花掉 rgbpp-lock cell，需要 SPV 证明）。
3. BTC → CKB leap 一次（产出 btc-time-lock cell），等待确认数后由 unlocker 解锁到 CKB 地址。

每一步都在 CKB 浏览器里确认交易引用的是本页的 cell dep，且 witness 里的证明来自 testnet4 实例。

## 6. 记录

- 提交 `config-bins/`、`deployments/`、`migrations/` 的新文件和改过的 TOML。
- 填 [../README.md](../README.md) 的 RGB++ lock 表。
- 更新下游：

| 使用方 | 值 |
| --- | --- |
| btc-assets-api / rgbpp-sdk | script `{code_hash: <type hash>, hash_type: type}`、cell dep `<tx>:0x0`、config dep `<tx>:0x1` |
| rgbpp-indexer / rgbpp-gateway `[protocol.rgbpp_lock]` | `code_hash`、`hash_type = "type"`、`cell_dep`、`config_cell_dep` |
| typeid-contract-cell-deps | 若 SDK 侧加了 testnet4 键，填 `rgbpp.testnet4`、`btcTime.testnet4` |
