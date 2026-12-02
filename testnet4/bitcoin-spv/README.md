# CKB Bitcoin SPV — BTC Testnet4

分两步：

1. **SPV 代码 cell**：用 [fghdotio/ckb-bitcoin-spv-contracts@feat/testnet4](https://github.com/fghdotio/ckb-bitcoin-spv-contracts/tree/feat/testnet4) 构建的 `ckb-bitcoin-spv-type-lock`，Type ID 部署，得到 `SPV_CONTRACT_TYPE_HASH`。
2. **SPV 实例**：用 SPV service 的 `init --bitcoin-chain-type testnet4` 在链上创建 1 个 info cell + N 个 client cell，type script 的 `code_hash` 是第 1 步的 type hash，args 是 `type_id | clients_count | flags`，flags 为 `0xC0`。**实例的 type script hash 就是 RGB++ 两把锁 config 里的 `btc_lc_type_hash`。**

不要混淆两个哈希：代码 cell 的 Type ID hash 只用作实例 script 的 `code_hash`；写进锁 config 的是实例的 type script hash。

## 目录

```
spv.toml                                  ckb-cli 部署配置
build/release/ckb-bitcoin-spv-type-lock   合约二进制，按第 1 步构建后放入（仓库中暂无）
checksums.txt                             期望的 SHA-256（取自 feat/testnet4 分支的 checksums.txt）
deployments/  migrations/                 ckb-cli 生成，部署后提交
```

## 1. 构建并核对二进制

必须用 feat/testnet4 分支构建。测试网上现有的 SPV 代码（testnet3、主网用的 `dd3c613` 构建）不认识 testnet4 的 flags `0xC0`，不能复用，原因见[顶层 README](../../README.md#testnet4-与这些合约)。

| 项目 | 值 |
| --- | --- |
| 仓库 | `https://github.com/fghdotio/ckb-bitcoin-spv-contracts.git` |
| 分支 / 提交 | `feat/testnet4` / `dd1fc887ca0d5a9fb8fcea62bf4dd8f2b19bdd7f` |
| verifier | [fghdotio/ckb-bitcoin-spv@5904f3d](https://github.com/fghdotio/ckb-bitcoin-spv/commit/5904f3de9759156e0f62b44ad7c5b9a870263599) |
| 构建镜像 | `docker.io/xxuejie/rust-n-llvm@sha256:71e98a25eb0350c779cdea18c296d101c4ddc375b8fd96531b63f3105ca64ca2`（Makefile 固定） |
| 期望 SHA-256 | `c060855b129ad93ad19853337e956bb0ae37b2c7c79e5cc1fdaf6cbd2498c293` |

在一台装好 Docker 的机器上构建（`make docker-build` 用固定镜像编译并对照 `checksums.txt`）：

```bash
git clone -b feat/testnet4 https://github.com/fghdotio/ckb-bitcoin-spv-contracts.git
```

```bash
cd ckb-bitcoin-spv-contracts && git checkout --detach dd1fc887ca0d5a9fb8fcea62bf4dd8f2b19bdd7f && git submodule update --init --recursive
```

```bash
make docker-build
```

最后一步应输出 `build/release/ckb-bitcoin-spv-type-lock: OK`（`can-update-without-ownership-lock` 也会一并校验）。不一致就停止，不要部署。

拷进本目录并再次核对：

```bash
cp build/release/ckb-bitcoin-spv-type-lock <本仓库>/testnet4/bitcoin-spv/build/release/
```

```bash
cd <本仓库>/testnet4/bitcoin-spv && shasum -a 256 -c checksums.txt
```

算出字节数和 data hash，填进[顶层 README](../../README.md#来源) 的二进制表和 [../README.md](../README.md)：

```bash
python3 -c "import hashlib;d=open('build/release/ckb-bitcoin-spv-type-lock','rb').read();print(len(d),'0x'+hashlib.blake2b(d,digest_size=32,person=b'ckb-default-hash').hexdigest())"
```

二进制随部署记录一起提交。

## 2. 部署 SPV 代码 cell

所需 capacity = 二进制字节数 + 126 CKB（8 capacity + 53 lock + 65 Type ID），约 136,000 CKB。

1. 编辑 `spv.toml`，把 `[lock].args` 换成 owner 的 lock args。查询：

   ```bash
   ckb-cli util address-info --address <OWNER_ADDRESS>
   ```

   多签 owner 见 `spv.toml` 里注释掉的 `[multisig_config]`。

2. 生成交易并检查。`FROM_ADDRESS` 出 capacity 和手续费（`gen` 会先跑 `checksums.txt` 校验）：

   ```bash
   FROM_ADDRESS=<FROM_ADDRESS> tools/deploy-script.sh testnet4/bitcoin-spv gen
   ```

   ```bash
   tools/deploy-script.sh testnet4/bitcoin-spv explain
   ```

   `explain` 只显示 cell 名字、capacity 和手续费：应只有一个新 cell `ckb-bitcoin-spv`，capacity = 字节数 + 126 CKB。lock、type、数据要从 deploy_info 的未签名交易核对：

   ```bash
   python3 tools/deploy-info.py check testnet4/bitcoin-spv/deployments/deploy_info-<date>.json --owner <OWNER_LOCK_ARGS> --from <FROM_LOCK_ARGS>
   ```

   最后一行必须是 `ALL PASS`：数据等于本地二进制、capacity 等于占用容量、lock 是 owner 的 sighash、type 是 Type ID、找零和输入都属于付款地址、手续费 < 1 CKB。

3. 签名。首次部署的输入全部来自 `FROM_ADDRESS`，由付款账户签名（多签付款地址每个签名人各签一次）；owner 只出现在输出的 lock 上，不用签。以后升级会花掉旧 cell，那时才需要 owner 签：

   ```bash
   tools/deploy-script.sh testnet4/bitcoin-spv sign <FROM_LOCK_ARGS>
   ```

4. 广播：

   ```bash
   tools/deploy-script.sh testnet4/bitcoin-spv apply
   ```

   跨天执行时给每条命令加 `DEPLOY_DATE=<gen 那天的日期>`。

5. 读出结果。`deployments/deploy_info-<date>.json` 的 `new_recipe.cell_recipes[0]` 里，`type_id` 是 **type hash**（不是 Type ID args），`tx_hash:index` 是 cell dep：

   ```bash
   python3 -c "import json,sys;r=json.load(open(sys.argv[1]))['new_recipe']['cell_recipes'][0];print('SPV_CONTRACT_TYPE_HASH=',r['type_id']);print('SPV_CONTRACT_OUT_POINT=',r['tx_hash']+'%08x'%0)" testnet4/bitcoin-spv/deployments/deploy_info-<date>.json
   ```

   `SPV_CONTRACT_OUT_POINT` 是 SPV service 的写法：`tx_hash` 后接 4 字节小端 index，index 0 即追加 `00000000`。

6. 上链确认后核对（Type ID args 在 `cell_tx.outputs[0].type.args`）：

   ```bash
   python3 tools/ckb-check.py code <TYPE_ID_ARGS>
   ```

   要求：live cell 恰 1 个，data hash 等于第 1 步算出的值，lock 是 owner。

## 3. 初始化 SPV 实例

`init` 由 SPV service（[fghdotio/ckb-bitcoin-spv-service@feat/testnet4](https://github.com/fghdotio/ckb-bitcoin-spv-service/tree/feat/testnet4)）执行：从 BTC 节点取起始块头，在本地建 RocksDB，并发一笔 CKB 交易创建 info cell 和 client cell。服务的构建和 `spv-service.env` 的写法见 [../spv-service/README.md](../spv-service/README.md)，这里只列和链上实例有关的参数。

| 参数 | testnet4 取值 | 说明 |
| --- | --- | --- |
| `--bitcoin-chain-type` | `testnet4` | flags `0xC0`，启用 BIP94 规则。不要用 `testnet`，见[顶层 README](../../README.md#testnet4-与这些合约) |
| `--network-type` | `testnet` | CKB 网络 |
| `--bitcoin-start-height` | 2016 的倍数 | 起始高度之前的 BTC 交易无法证明 |
| `--spv-clients-count` | `32` | 与 testnet3 / 主网新实例一致。testnet4 实例不能 Reset，client 越多，能处理的重组越深 |
| `--spv-contract-type-hash` | 第 2 步结果 | |
| `--spv-contract-out-point` | 第 2 步结果 | |
| `--spv-owner` | SPV service 自己的地址 | SPV cell 的 lock。service 每次更新都要解锁这些 cell，用 service 密钥对应的 secp256k1 地址（testnet3 新实例也是这样） |
| `--key-file` | service 密钥 | 付 init 的 capacity（约 7,841 CKB）和手续费 |

`tools/spv-service.sh init` 已固定 `--bitcoin-chain-type testnet4` 和 `--network-type testnet`，其余取自 `spv-service.env`。

**选起始高度**：取当前高度向下对齐到 2016 的倍数。

```bash
H=$(docker exec btc-testnet4-bitcoind-1 btc-cli getblockcount)
```

```bash
echo $(( H / 2016 * 2016 ))
```

容器名按 bitcoind-blockbook 的 `COMPOSE_PROJECT_NAME` 调整。如果要支持更早的 testnet4 交易（例如已有测试资产），往前取更早的 2016 倍数，但 service 要从那里开始逐批上传，追上前证明不可用。起始块是周期首块，按 testnet4 规则总是实际难度，可直接作为 bootstrap。

**执行**（Docker 方式见 SPV service 手册）：

```bash
tools/spv-service.sh init
```

输出 `Send transaction: 0x…` 即为初始化交易。等它上链。

**读出实例 type hash**：

```bash
python3 tools/ckb-check.py tx-type <INIT_TX_HASH> 0
```

最后一行 `type script hash` 就是 `btc_lc_type_hash`。再检查实例：

```bash
python3 tools/ckb-check.py spv <SPV_CONTRACT_TYPE_HASH> <INSTANCE_ARGS>
```

要求：args 解析出 `clients_count 32 flags 0xc0 (testnet4)`，live cell 33 个，每个 client 的 BTC 高度从起始高度开始。

## 4. 记录

- 把 `build/release/` 的二进制和 `deployments/`、`migrations/` 的新文件提交到本仓库。
- 在 [../README.md](../README.md) 的 Bitcoin SPV 表里填代码 cell、data hash、实例初始化交易、实例 args、实例 type hash、起始高度。
- 然后启动 `serve`（[SPV service 手册](../spv-service/README.md)），再部署 [btc-time-lock](../btc-time-lock/)。

## 容易出错的地方

- **用了 testnet3 / 主网的 SPV 二进制或代码 cell**：testnet4 实例的 flags 会被当成未知链类型，第一个最低难度块就会更新失败。
- **用 `--bitcoin-chain-type testnet` 初始化**：按 testnet3 规则调整难度，第一个周期边界更新失败，实例卡住，只能重新 init。
- **起始高度不是 2016 的倍数**：`init` 直接拒绝。
- **用了代码 cell 的 type hash 当 `btc_lc_type_hash`**：锁验证时找不到 SPV client，所有 RGB++ 解锁失败。用 `ckb-check.py tx-type` 算实例 type hash。
- **init 发出交易后本地数据丢失**：链上实例仍在。用 `tools/spv-service.sh sync`（设好 `SPV_CELL_OUT_POINT`）从链上重建本地存储，不要再 init 一次。
- **SPV cell 的 owner 与 service 密钥不一致**：`serve` 无法签名更新，实例停止推进。
