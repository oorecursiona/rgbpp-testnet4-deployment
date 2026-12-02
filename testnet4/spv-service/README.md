# CKB Bitcoin SPV Service — BTC Testnet4

[ckb-bitcoin-spv-service](https://github.com/fghdotio/ckb-bitcoin-spv-service/tree/feat/testnet4)（fghdotio fork，`feat/testnet4` 分支）做两件事：

- **更新链上 SPV 实例**：从 Bitcoin Core 拉 testnet4 块头，存进本地 RocksDB，按批次发 CKB 交易推进 client cell。
- **出证明**：JSON-RPC `getTxProof` 为某笔 BTC 交易生成 SPV 证明，并给出可用的 client cell outpoint。btc-assets-api 和 rgbpp-gateway 都调它。

不运行 `serve` 实例就不会前进，新的 BTC 交易拿不到证明，RGB++ 转账和 leap 全部卡住。

## 版本

使用 [fghdotio/ckb-bitcoin-spv-service@feat/testnet4](https://github.com/fghdotio/ckb-bitcoin-spv-service/tree/feat/testnet4)，固定提交 `290b0f356de72ac5316e8d43a3845aa69473c655`。testnet3 / 主网用的 `master`（`79ce1d1`）不能用于 testnet4：它没有 `--bitcoin-chain-type testnet4`，也不懂 BIP94 难度规则。

这个分支在 RGBPlusPlus `master`（verifier `3f7a0dd`、跟踪更新直到 indexer 追上、`getSyncStatus`）之上加了：

- verifier 换成 [fghdotio/ckb-bitcoin-spv@5904f3d](https://github.com/fghdotio/ckb-bitcoin-spv/commit/5904f3de9759156e0f62b44ad7c5b9a870263599)，`init --bitcoin-chain-type testnet4` 写入 flags `0xC0`，本地按 BIP94 校验块头。
- testnet4 重组：一笔 reorg 交易必须让新链的工作量超过被替换的 tip，新增 `--spv-reorg-headers-max` 限制单笔 reorg 的块头数。testnet4 实例**不能 Reset**（合约只允许 testnet3 Reset）。
- 可选 `--electrs-endpoint`：`getTxProof` 从 Esplora/Electrs 取 `txoutproof`，不走 Bitcoin Core。
- `getTxProof` 返回前自行校验证明（错误码见第 5 步）。

没有发布镜像，从源码构建：

| 方式 | 做法 |
| --- | --- |
| Docker（推荐） | `docker compose build`：以 git URL 为 context 直接构建固定提交，镜像标为 `ckb-bitcoin-spv-service:testnet4-<commit>`。换提交时设 `SPV_SERVICE_REF=<commit>` 再构建 |
| 源码 | 见下，需要当前 stable Rust、clang/libclang |

把实际使用的提交写进 [../README.md](../README.md) 的服务表。

Docker 构建（在 `testnet4/spv-service` 下）：

```bash
docker compose build
```

源码构建：

```bash
git clone -b feat/testnet4 https://github.com/fghdotio/ckb-bitcoin-spv-service.git
```

```bash
cd ckb-bitcoin-spv-service && git checkout --detach 290b0f356de72ac5316e8d43a3845aa69473c655 && cargo build --release --locked
```

二进制在 `target/release/ckb-bitcoin-spv-service`。放进 `PATH`，或运行 `tools/spv-service.sh` 时设 `BIN=<路径>`。确认构建正确：

```bash
ckb-bitcoin-spv-service init --help | grep -A3 bitcoin-chain-type
```

可选值里应有 `testnet4`。

## 依赖

| 依赖 | 说明 |
| --- | --- |
| Bitcoin Core testnet4 | [bitcoind-blockbook](../../../bitcoind-blockbook/)，已同步，`txindex=1`。用到的 RPC：`getbestblockhash`、`getblockhash`、`getblockstats`、`getblockheader`、`gettxoutproof` |
| CKB 测试网 RPC | 需要 indexer（`get_cells`）。公共节点 `https://testnet.ckb.dev/rpc` 可用，自建更稳 |
| SPV 代码 cell | [bitcoin-spv 手册](../bitcoin-spv/README.md#2-部署-spv-代码-cell) |
| service 密钥 | 专用 secp256k1 私钥，init 约 7,841 CKB 加手续费，之后每次更新付手续费 |

机器：2 vCPU / 4 GB / 20 GB SSD 足够。建议与 bitcoind 同机或同内网。

## 1. 准备密钥

生成专用 CKB 测试网账户，或导出已有私钥。`--key-file` 要的是 **32 字节原始二进制**，不是十六进制文本：

```bash
cd testnet4/spv-service
```

```bash
printf 'private key hex: ' && read -rs K && echo && printf '%s' "${K#0x}" | xxd -r -p > key && unset K && chmod 600 key && wc -c key
```

应输出 `32 key`。`key`、`spv-service.env`、`data/` 已在 `.gitignore` 里。

该私钥对应的 `ckt1…` 地址（secp256k1 sighash）就是 `SPV_OWNER`；用水龙头或转账给它打入至少 9,000 CKB。

## 2. 配置

```bash
cp spv-service.env.example spv-service.env
```

按注释填写。`ELECTRS_URL` 留空即用 Bitcoin Core 出 `txoutproof`。`BTC_RPC_USER` / `BTC_RPC_PASSWORD` 取 bitcoind-blockbook `.env` 里的 `RPC_USER` / `RPC_PASSWORD`。`DATA_DIR`、`KEY_FILE` 默认是容器内路径；直接在宿主机运行二进制时改成宿主机路径。

`docker-compose.yml` 用 host 网络，才能访问只绑在宿主机 `127.0.0.1:18029` 的 bitcoind RPC；这只适用于 Linux。bitcoind 在别的机器上时，把 `BTC_RPC_URL` 改成内网地址，并只对这台机器放行 RPC 端口。

## 3. 初始化实例（只做一次）

参数含义和起始高度的选法见 [bitcoin-spv 手册第 3 步](../bitcoin-spv/README.md#3-初始化-spv-实例)。

```bash
docker compose run --rm spv init
```

不用 Docker：

```bash
tools/spv-service.sh init
```

输出 `Send transaction: 0x…` 后等交易上链，按 bitcoin-spv 手册读出实例 type hash 并记录。

`init` 不能重复执行：每次都会新建一个实例。本地 `data/` 丢失时用第 6 步的 `sync` 恢复。

## 4. 运行

```bash
docker compose up -d
```

```bash
docker compose logs -f spv
```

正常日志：下载 BTC 块头、发送更新交易、等待交易被 indexer 看到。起始高度离 BTC tip 越远，追赶越久；每笔更新最多 `SPV_HEADERS_UPDATE_LIMIT` 个头（本仓库取 30），每轮间隔 `SERVE_INTERVAL` 秒。

`SPV_REORG_HEADERS_MAX` 必须 ≥ `2 × SPV_HEADERS_UPDATE_LIMIT + 1`（默认配置 100 ≥ 61）。testnet4 上哪怕 1 个块的重组也会替换两个 client，所需块头可能超过一笔 reorg 交易的上限；低于这个值时启动日志会警告，这类重组会被跳过，实例停在旧链上。

`serve` 是唯一会写链的进程。同一个实例**只能有一个** `serve`，多个会互相抢 cell。需要更多读副本时用 `watch`（只读，不发交易），各自有独立的 `DATA_DIR`。

## 5. 验收

**同步状态**（不访问节点，只返回 service 最近的观测）：

```bash
tools/spv-service.sh status
```

- `bitcoinTip.height`：bitcoind 当前高度。
- `localHeaderTip.height`：本地已存的块头高度。
- `confirmedClient.endHeight`：链上 tip client 已确认到的 BTC 高度。追平后应与 `bitcoinTip.height` 只差几个块并持续前进。

**链上状态**：

```bash
python3 tools/ckb-check.py spv <SPV_CONTRACT_TYPE_HASH> <INSTANCE_ARGS>
```

**证明**：取一笔已确认的 testnet4 交易（txid 不带 `0x`，`tx-index` 是它在区块里的序号）：

```bash
tools/spv-service.sh proof <TXID> <TX_INDEX> 1
```

返回 `spv_client`（outpoint 属于本实例）和 `proof` 即可。区块序号可从 Blockbook `/api/v2/block/<height>` 的交易列表查到。

常见错误码：

| 错误码 | 含义 | 处理 |
| --- | --- | --- |
| `21101` | Bitcoin Core / Electrs 返回的 `txoutproof` 无法解析、无效或不含该交易 | 检查 txid、`txindex=1`；用 Electrs 时检查它在 testnet4 上 |
| `23101` / `23102` | 交易比本地块头新 / 确认数不够 | 等 service 追上，或降低 `confirmations` |
| `25101` | 链上 client 还没覆盖该交易所需的确认 | 等下一次更新 |
| `25102` | 返回的 client cell 已被花掉而 indexer 还没跟上 | 稍后重试 |
| `25901` | 本地与链上实例分叉，需要先重组 | 看 `serve` 日志里的 reorg 是否成功 |
| `InvalidParams` | `tx-index` 不是该交易在区块中的序号 | 改正序号 |

## 6. 运维

**重启**：`docker compose restart spv`。RocksDB 需要正常关闭，不要 `docker kill`。

**本地数据丢失或损坏**：停掉 serve，清空 `data/`，用链上实例重建：

```bash
docker compose run --rm spv sync
```

需要在 `spv-service.env` 里设 `SPV_CELL_OUT_POINT` 为实例任意一个 live cell（`ckb-check.py spv` 会列出）。

**SPV 代码 cell 升级后**：type hash 不变，但 cell dep 的 outpoint 变了。在 `serve` 上加一次 `--spv-contract-out-point <新 outpoint>`（会写入本地存储），或改用 `sync` 重建。

**testnet4 的重组**：testnet4 经常出现 20 分钟最低难度块和重组。service 会自动发 reorg 交易，新链工作量必须在一笔交易内超过被替换的 tip。

- 32 个 client 都落在旧链上（重组深度超过 client 覆盖的范围）时，testnet3 实例会 Reset，testnet4 实例**不能**：日志报 `failed to reorg since no common parent between SPV instance and storage`，实例停止前进。此时只能按 [bitcoin-spv 手册第 3 步](../bitcoin-spv/README.md#3-初始化-spv-实例)重新 `init` 一个实例，并重新部署两把锁的 config（`btc_lc_type_hash` 变了）。
- 出现 `--spv-reorg-headers-max … is below …` 警告时，按第 4 步调大 `SPV_REORG_HEADERS_MAX`。
- reorg 一直失败时，先确认 bitcoind 在 testnet4 主链上、本地 `data/` 没有落后（必要时 `sync`）。

**监控**：

| 指标 | 告警条件 |
| --- | --- |
| `confirmedClient.endHeight` 落后 `bitcoinTip.height` | 超过 6 个块持续 30 分钟 |
| `confirmedClient.observedAt` | 超过 10 分钟未更新 |
| service 地址 CKB 余额 | 低于 1,000 CKB |
| 容器重启次数 | 短时间内多次 |

**安全**：`LISTEN_ADDRESS` 只绑 127.0.0.1 或内网，对外不要暴露。`key` 只给运行用户读；按上游提示，服务启动后可以删除宿主机上的 key 文件，重启前再放回。
