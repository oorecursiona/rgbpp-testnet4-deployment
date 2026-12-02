# btc-assets-api — BTC Testnet4

[btc-assets-api](https://github.com/RGBPlusPlus/btc-assets-api)（RGBPlusPlus fork，`develop` 分支）对应用提供 BTC 查询、RGB++ 资产查询、交易提交，并在后台运行：

- **交易队列**：应用提交 BTC 交易和对应的 CKB 交易后，等 BTC 交易确认，向 SPV service 取证明，补全 CKB 交易的 witness 和 cell dep，用 paymaster 出 capacity 并广播。
- **unlocker**：定时找到满足确认数的 BTC time lock cell，凭证明解锁到目标 CKB 地址。

## ⚠ 先加 testnet4 支持

截至 `develop@2b720b1`，btc-assets-api 和它依赖的 `@rgbpp-sdk/ckb` 都**不支持 testnet4**，不改代码无法部署：

- `NETWORK` 只接受 `mainnet | testnet | signet`；`testnet` 指 testnet3。启动时校验 BTC 创世块，fork 的测试里明确断言 `NETWORK=testnet` 会拒绝 testnet4 节点。
- RGB++ lock、BTC time lock 的 script 和 cell dep 写死在 `@rgbpp-sdk/ckb` 的常量里（按 `Testnet3 | Signet` 区分），交易修复路径还会从 typeid-contract-cell-deps 的 `testnet` 键取最新 cell dep，拿到的都是 testnet3 的部署。

如果直接用 `NETWORK=testnet` 指向 testnet4 节点，服务会启动失败；就算绕过创世块检查，构造出的 CKB 交易也会引用 testnet3 的锁和 SPV 实例，链上验证必然失败。

### 需要的改动

**`RGBPlusPlus/rgbpp-sdk`（`packages/ckb`），发布新版本：**

| 位置 | 改动 |
| --- | --- |
| `src/types/common.ts` | `BTCTestnetType` 加 `'Testnet4'` |
| `src/constants/index.ts` | `TestnetInfo` 加 `RgbppTestnet4LockScript / LockDep / LockConfigDep`、`BtcTimeTestnet4LockScript / LockDep / LockConfigDep`，值取 [../README.md](../README.md)；`getRgbppLockScript`、`getRgbppLockDep`、`getRgbppLockConfigDep`、`getBtcTimeLockScript`、`getBtcTimeLockDep`、`getBtcTimeLockConfigDep` 增加 `Testnet4` 分支；`BTC_TESTNETS` 加 `'Testnet4'`（`isRgbppLockOrBtcTimeLock` 用它） |
| `src/utils/cell-dep.ts` | `CellDepsObject.rgbpp / btcTime` 加 `testnet4`；`fetchTypeIdCellDeps` 在 `btcTestnetType === 'Testnet4'` 时取 `testnet4` 键，缺失时回落到常量，不能回落到 `testnet` |
| 其他带 `btcTestnetType` 参数的构造函数 | 检查 `rgbpp/`、`spore/` 下没有把非 Signet 一律当 Testnet3 的分支 |

**`RGBPlusPlus/typeid-contract-cell-deps`：** `deployment/cell-deps.json` 的 `rgbpp`、`btcTime` 下加 `testnet4`（`<tx>:0x0`，`depType: code`）。线上地址是 `https://typeid-contract-cell-deps.rgbpp.com`。

**`RGBPlusPlus/btc-assets-api`：**

| 位置 | 改动 |
| --- | --- |
| `package.json` | 升级到带 `Testnet4` 的 `@rgbpp-sdk/*` |
| `src/env.ts` | `NETWORK` 枚举加 `'testnet4'` |
| `src/constants.ts` | `NetworkType.testnet4`；`TestnetTypeMap[testnet4] = 'Testnet4'`；新增 `BTC_TESTNET4_SPV_START_BLOCK_HEIGHT` = testnet4 SPV 实例的起始高度 |
| `src/services/bitcoin/index.ts` `checkNetwork` | `testnet4` 校验创世块 `00000000da84f2bafbbc53dee25a72ae507ff4914b867c565be350b0da8bf043`；Blockbook 模式两个后端都要校验 |
| `src/services/unlocker.ts` | `btcSpvStartBlockHeight` 对 `testnet4` 返回新常量（现在非 mainnet/testnet 一律回落到 signet） |
| `src/services/transaction.ts:622` | `const network = IS_MAINNET ? 'mainnet' : 'testnet'` 改为按 `NETWORK` 取 `testnet4` 键 |
| `src/services/transaction.ts` 中 `genRgbppLockScript(…, IS_MAINNET)`、`genBtcTimeLockScript(…, IS_MAINNET)` | 补传 `TESTNET_TYPE`，否则在非 Testnet3 网络上生成 testnet3 的锁 |
| `src/plugins/healthcheck.ts` | mempool 路径对 `testnet4` 是 `/testnet4`（仅 mempool 模式用到） |
| `src/services/bitcoin/mempool.ts` | 确认 `@mempool/mempool.js` 接受 `network: 'testnet4'`（仅 mempool 模式） |
| `KNOWN_DEAD_CELLS` 默认值 | 是 testnet3 的旧代码 cell；testnet4 部署时用 `.env` 覆盖为空 |
| 测试 | 把「`testnet` 拒绝 testnet4 创世块」的用例保留，新增 `testnet4` 接受 testnet4、拒绝 testnet3 |

合并到 `develop` 后，fork 的 Docker Publish 工作流会推送 `ghcr.io/rgbplusplus/btc-assets-api:develop` 和 `sha-<commit>` 镜像。部署时固定 `sha-<commit>`。

## 依赖

| 依赖 | 说明 |
| --- | --- |
| testnet4 合约部署 | SPV 实例、btc-time-lock、rgbpp-lock 都已上链，记录在 [../README.md](../README.md) |
| SPV service | 已追平并持续更新（[手册](../spv-service/README.md)），`getSyncStatus` 正常 |
| Bitcoin 数据源 | 推荐 `blockbook` 模式：[bitcoind-blockbook](../../../bitcoind-blockbook/) 的 Blockbook（`127.0.0.1:19129`）+ Bitcoin Core（`127.0.0.1:18029`，Core 31+，`txindex=1`、`txospenderindex=1`、`prune=0`）。也可用 `electrs` 模式接 Esplora 兼容 API（例如 `https://mempool.space/testnet4/api`） |
| Redis | `docker-compose.yml` 自带，开启 AOF；BullMQ 队列和缓存都在里面 |
| CKB 测试网 RPC | 需要 indexer |
| paymaster 私钥 | CKB 测试网专用账户，给 RGB++ cell 出 capacity 和手续费，也签 unlocker 的交易 |

## 1. 配置

```bash
cd testnet4/btc-assets-api
cp env.testnet4.example .env
```

必填：

| 变量 | 说明 |
| --- | --- |
| `JWT_SECRET` | `openssl rand -hex 32` |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | `NODE_ENV=production` 时只有管理员能签发 token |
| `BITCOIN_CORE_RPC_PASSWORD` | bitcoind-blockbook `.env` 的 `RPC_PASSWORD`；URL 里不能带账号密码 |
| `BITCOIN_SPV_SERVICE_URL` | testnet4 SPV service 的 `LISTEN_ADDRESS` |
| `PAYMASTER_PRIVATE_KEY` | `0x` 开头的私钥 |
| `PAYMASTER_CELL_PRESET_COUNT` | 预备的 paymaster cell 数，每个 316 CKB；默认 500 需要 158,000 CKB，测试网按流量调小 |

`.env` 已在 `.gitignore` 里，不要提交。

## 2. 准备 paymaster

paymaster 地址的余额至少要覆盖 `PAYMASTER_CELL_PRESET_COUNT × PAYMASTER_CELL_CAPACITY` 再加手续费。服务启动后会按需把余额切成固定容量的 paymaster cell，余量低于 `PAYMASTER_CELL_REFILL_THRESHOLD` 时补充。

## 3. 运行

`docker-compose.yml` 用 host 网络直接访问本机的 bitcoind、Blockbook 和 SPV service（仅 Linux），Redis 监听 `127.0.0.1:6380`，API 监听 `.env` 里的 `ADDRESS:PORT`（默认 `127.0.0.1:3000`）。

```bash
export BTC_ASSETS_API_IMAGE=ghcr.io/rgbplusplus/btc-assets-api:sha-<带 testnet4 支持的提交>
```

```bash
docker compose up -d
```

```bash
docker compose logs -f app
```

启动日志里应看到网络检查通过（Blockbook 和 Core 都在 testnet4 上）。失败时先确认镜像确实包含上面的 testnet4 改动。

对外服务时在前面加 TLS 反向代理，`TRUST_PROXY=true` 才能拿到真实客户端 IP 做限流。

## 4. 验收

**健康检查**：

```bash
curl -s http://127.0.0.1:3000/healthcheck
```

redis、Bitcoin 数据源（Core 的链和两个索引、Blockbook 的链和 mempool 同步）、队列、paymaster 都应为通过。

**签发 token**（生产模式需管理员 Basic Auth）：

```bash
curl -s -u "$ADMIN_USERNAME:$ADMIN_PASSWORD" -X POST http://127.0.0.1:3000/token/generate -H 'Content-Type: application/json' -d '{"app":"testnet4-check","domain":"localhost"}'
```

**BTC 查询**（结果应是 testnet4 的链）：

```bash
curl -s -H "Authorization: Bearer $TOKEN" -H 'Origin: https://localhost' http://127.0.0.1:3000/bitcoin/v1/info
```

**锁脚本是否指向 testnet4 部署**：对一个持有 RGB++ 资产的 testnet4 地址调用 `/rgbpp/v1/address/{btc_address}/assets`，返回 cell 的 `lock.code_hash` 必须等于 [../README.md](../README.md) 里的 RGB++ lock type hash。

**端到端**：按 [rgbpp-lock 手册第 5 步](../rgbpp-lock/README.md#5-端到端验收) 走一遍 BTC → BTC 转账和 BTC → CKB leap。确认队列任务完成、unlocker 解锁了 BTC time lock cell，并且这些 CKB 交易的 cell dep 是 testnet4 的 `<tx>:0x0` / `<tx>:0x1`。

API 文档：`http://127.0.0.1:3000/docs`。

## 5. 运维

| 事项 | 做法 |
| --- | --- |
| 升级 | 换 `BTC_ASSETS_API_IMAGE` 的 `sha-` 标签后 `docker compose up -d`；Redis 数据保留，队列不丢 |
| 暂停处理 | 升级合约、切换 SPV 实例前先停 `app`，**不要清空 Redis**，队列里待处理和失败重试的任务要保留 |
| 合约 cell dep 变更 | 更新 rgbpp-sdk 常量和 typeid-contract-cell-deps 的 `testnet4` 键后重新部署，并把旧 outpoint 加进 `KNOWN_DEAD_CELLS` |
| 监控 | `/healthcheck`；paymaster 余额；队列失败数；unlocker 是否长时间没有成功交易 |
| 日志 | `LOGGER_LEVEL=debug` 可看到 unlocker 和队列的每一步；可选配置 `SENTRY_DSN_URL` |
