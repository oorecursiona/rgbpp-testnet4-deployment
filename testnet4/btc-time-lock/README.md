# BTC Time Lock — BTC Testnet4

RGB++ 资产从 BTC 跳回 CKB（leap）时先锁在 BTC time lock 里，等 BTC 交易达到确认数后，由 btc-assets-api 的 unlocker 凭 SPV 证明解锁到目标 CKB 地址。

它必须**先于 rgbpp-lock 部署**：rgbpp-lock 的 config 里要写 btc-time-lock 的 type hash。

## 目录

```
btc-time-lock.toml                     ckb-cli 部署配置（两个 cell：代码、config）
build/release/btc-time-lock            合约二进制（fghdotio/rgbpp@main，`0c30420`）
checksums.txt                          SHA-256
config-bins/btc-time-lock-config       第 2 步生成
deployments/  migrations/              ckb-cli 生成，部署后提交
```

## 链上布局

合约用 `load_config` 读配置：在交易的 cell deps 里找到自己的代码 cell（必须是 `index 0`），再找**同一笔交易**的 `index 1` 作为 config。因此：

- 代码和 config 必须在同一笔交易里，代码是 `outputs[0]`，config 是 `outputs[1]`。
- 使用方要同时引用两个 cell dep：`<tx>:0x0` 和 `<tx>:0x1`，都是 `dep_type = code`，并排在所有 `dep_group` 前面。
- config 不能单独改。换 SPV 实例时要重发包含代码和 config 的整笔升级交易（`force_redeploy = true`），参考 RGBPlusPlus [RUNBOOK](https://github.com/RGBPlusPlus/rgbpp-deployment/blob/master/docs/verifier-fix-2026-11/RUNBOOK.md) 的 `Tx-B-T`。

config 格式（molecule `BTCTimeLockConfig`）：

| 字段 | 长度 | 值 |
| --- | --- | --- |
| `btc_lc_type_hash` | 32 | testnet4 SPV **实例**的 type script hash |

## 前置条件

- SPV 实例已初始化，拿到 `btc_lc_type_hash`（[bitcoin-spv 手册](../bitcoin-spv/README.md#3-初始化-spv-实例)）。
- owner / 付款地址有约 115,800 CKB 加手续费。

## 1. 核对二进制

```bash
cd testnet4/btc-time-lock
shasum -a 256 -c checksums.txt
```

```bash
grep -c "Mock Bitcoin" build/release/btc-time-lock
```

第二条应输出 `0`。带 `Mock Bitcoin` 字样的是 `--features=rgbpp-core/mock-bitcoin-light-client` 测试构建，会跳过 SPV 校验，绝不能部署。

data hash 应为 `0xacf2601837ce5f47b1c465e5d3326b0f6c09c30d9213f45490fc1868ecf2decc`（115,512 字节）。从源码复现：

```bash
git clone https://github.com/fghdotio/rgbpp.git
cd rgbpp
git checkout --detach 0c30420bab9e3ce3b7008bcac3cf254adc20df42
git submodule update --init --recursive
make docker-build
sha256sum -c checksums.txt
```

## 2. 生成 config

```bash
python3 tools/gen-config.py btc-time-lock \
  -o testnet4/btc-time-lock/config-bins/btc-time-lock-config \
  --btc-lc-type-hash <BTC_LC_TYPE_HASH>
```

输出应是 32 字节，数据等于 `<BTC_LC_TYPE_HASH>`。也可以用 rgbpp 仓库自带的工具生成同样的字节：

```bash
cargo run --bin deploy-tool -- -o btc-time-lock-config gen-btc-time-lock-config --btc-lc-type-hash <BTC_LC_TYPE_HASH>
```

## 3. 部署

1. 编辑 `btc-time-lock.toml`，把 `[lock].args` 换成 owner 的 lock args。

2. 生成并检查：

   ```bash
   FROM_ADDRESS=<FROM_ADDRESS> tools/deploy-script.sh testnet4/btc-time-lock gen
   ```

   ```bash
   tools/deploy-script.sh testnet4/btc-time-lock explain
   ```

   | 核对项 | 期望 |
   | --- | --- |
   | `outputs[0]` | `btc-time-lock`，115,638 CKB，Type ID |
   | `outputs[1]` | `btc-time-lock-config`，158 CKB，Type ID |
   | `outputs_data[1]` | `0x<BTC_LC_TYPE_HASH>` |
   | 所有新 cell 的 lock | owner |

   `explain` 只显示名字和 capacity，其余各项用 `check` 从 deploy_info 核对（含 output 顺序和 config 内容）：

   ```bash
   python3 tools/deploy-info.py check testnet4/btc-time-lock/deployments/deploy_info-<date>.json --owner <OWNER_LOCK_ARGS> --from <FROM_LOCK_ARGS> --expect btc-time-lock-config=<BTC_LC_TYPE_HASH>
   ```

   最后一行不是 `ALL PASS` 就不要签，检查 TOML 里 `[[cells]]` 的顺序和 config 文件。

3. 签名（付款账户，见 [bitcoin-spv 手册](../bitcoin-spv/README.md#2-部署-spv-代码-cell)）、广播：

   ```bash
   tools/deploy-script.sh testnet4/btc-time-lock sign <FROM_LOCK_ARGS>
   ```

   ```bash
   tools/deploy-script.sh testnet4/btc-time-lock apply
   ```

## 4. 读出并核对

`deployments/deploy_info-<date>.json` 的 `new_recipe.cell_recipes`：`btc-time-lock` 那一项的 `type_id` 就是 **`btc_time_lock_type_hash`**，`tx_hash` 是部署交易。

```bash
python3 -c "import json,sys;[print(r['name'],r['tx_hash'],r['index'],r['type_id']) for r in json.load(open(sys.argv[1]))['new_recipe']['cell_recipes']]" testnet4/btc-time-lock/deployments/deploy_info-<date>.json
```

上链后从链上核对（Type ID args 在 `cell_tx.outputs[0].type.args`）：

```bash
python3 tools/ckb-check.py code <BTC_TIME_LOCK_TYPE_ID_ARGS>
```

要求：live 代码 cell 恰 1 个、data hash `0xacf26018…`、`mock build False`、`config :0x1 live`、config 数据等于 `<BTC_LC_TYPE_HASH>`。

## 5. 记录

- 提交 `config-bins/`、`deployments/`、`migrations/` 的新文件和改过的 TOML。
- 填 [../README.md](../README.md) 的 BTC time lock 表。
- 继续部署 [rgbpp-lock](../rgbpp-lock/)。

## 下游需要的值

| 使用方 | 值 |
| --- | --- |
| rgbpp-lock config | `btc_time_lock_type_hash` |
| btc-assets-api / rgbpp-sdk | script `{code_hash: <type hash>, hash_type: type}`、cell dep `<tx>:0x0`、config dep `<tx>:0x1` |
| rgbpp-indexer / rgbpp-gateway `[protocol.btc_time_lock]` | `code_hash`、`hash_type = "type"`、`cell_dep`、`config_cell_dep` |
