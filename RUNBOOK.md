# RUNBOOK — RGB++ on CKB Testnet × BTC Testnet4

按顺序逐条执行。每个阶段末尾有**检查点**，不满足就停下，不要进入下一阶段。各步骤的原理、参数含义和排错见对应手册，这里只放命令和判断标准。

| 阶段 | 内容 | 手册 |
| --- | --- | --- |
| 0 | 准备：工具、BTC 节点、CKB 账户、仓库、会话变量 | [README](README.md#准备) |
| 1 | 构建 SPV 合约 | [bitcoin-spv §1](testnet4/bitcoin-spv/README.md#1-构建并核对二进制) |
| 2 | 部署 SPV 代码 cell | [bitcoin-spv §2](testnet4/bitcoin-spv/README.md#2-部署-spv-代码-cell) |
| 3 | 构建 SPV service、初始化实例、启动 serve | [bitcoin-spv §3](testnet4/bitcoin-spv/README.md#3-初始化-spv-实例)、[spv-service](testnet4/spv-service/README.md) |
| 4 | 部署 btc-time-lock | [btc-time-lock](testnet4/btc-time-lock/README.md) |
| 5 | 部署 rgbpp-lock | [rgbpp-lock](testnet4/rgbpp-lock/README.md) |
| 6 | 记录并提交 | [testnet4/README.md](testnet4/README.md) |
| 7 | 部署 btc-assets-api（需先完成 testnet4 代码改动） | [btc-assets-api](testnet4/btc-assets-api/README.md) |
| 8 | 端到端验收 | [rgbpp-lock §5](testnet4/rgbpp-lock/README.md#5-端到端验收) |

**约定**

- 所有命令在 **Linux 服务器**上执行，bash 和 zsh 都可以（SPV service、btc-assets-api 用 host 网络，只支持 Linux）。工作目录是本仓库根目录，除非命令里先 `cd`。
- 本仓库与 [bitcoind-blockbook](../bitcoind-blockbook/) 放在同一个父目录下。
- 每拿到一个值就追加到 `testnet4/runbook.vars`（已在 `.gitignore` 里），换终端或中断后 `source testnet4/runbook.vars` 即可接着做。这个文件不放私钥。
- 链上操作只有 `apply` 和 `spv init` 两类：`apply` 之前都可以重来（删掉当天的 `deployments/deploy_info-*.json` 重新 `gen`）；之后要按手册走升级流程。

---

## 0. 准备

### 0.1 系统工具

```bash
sudo apt-get update && sudo apt-get install -y git curl jq xxd openssl python3 perl make
```

Docker Engine 和 Compose 插件（Compose ≥ 2.17）按 [bitcoind-blockbook 第 1 步](../bitcoind-blockbook/README.md#1-准备服务器) 安装，然后确认：

```bash
docker version --format '{{.Server.Version}}' && docker compose version
```

ckb-cli v2.0.0 或更新（`deploy` 子命令按这个版本写）。从 GitHub release 下载，`uname -m` 自动选 `x86_64` 或 `aarch64`：

```bash
V=v2.0.0 && mkdir -p /tmp/ckb-cli && curl -fL -o /tmp/ckb-cli/ckb-cli.tar.gz "https://github.com/nervosnetwork/ckb-cli/releases/download/$V/ckb-cli_${V}_$(uname -m)-unknown-linux-gnu.tar.gz"
```

```bash
tar -xzf /tmp/ckb-cli/ckb-cli.tar.gz -C /tmp/ckb-cli && sudo install "$(find /tmp/ckb-cli -type f -name ckb-cli | head -1)" /usr/local/bin/ckb-cli
```

```bash
ckb-cli --version
```

应输出 `ckb-cli 2.0.0`。CentOS 用 `x86_64-unknown-centos-gnu.tar.gz`；所有文件见 <https://github.com/nervosnetwork/ckb-cli/releases/tag/v2.0.0>。

在 macOS 上（只用于构建合约或签名时）用 zip 包：

```bash
V=v2.0.0 && A=$(uname -m | sed 's/arm64/aarch64/') && mkdir -p /tmp/ckb-cli && curl -fL -o /tmp/ckb-cli/ckb-cli.zip "https://github.com/nervosnetwork/ckb-cli/releases/download/$V/ckb-cli_${V}_${A}-apple-darwin.zip"
```

```bash
unzip -o -q /tmp/ckb-cli/ckb-cli.zip -d /tmp/ckb-cli && sudo install "$(find /tmp/ckb-cli -type f -name ckb-cli | head -1)" /usr/local/bin/ckb-cli
```

### 0.2 BTC testnet4 节点（bitcoind + Blockbook）

已经运行就跳到检查点。否则按 [bitcoind-blockbook](../bitcoind-blockbook/README.md#部署步骤) 部署：

```bash
cd ../bitcoind-blockbook
```

```bash
scripts/btc.sh init testnet4
```

```bash
sed -i 's|^DATA_DIR=.*|DATA_DIR=/data/btc-testnet4|' .env
```

```bash
scripts/btc.sh build
```

```bash
scripts/btc.sh up-bitcoind
```

`scripts/btc.sh status` 显示 `initialblockdownload: false` 后：

```bash
scripts/btc.sh up
```

```bash
cd -
```

**检查点 0.2**（三条都要满足）：

```bash
(cd ../bitcoind-blockbook && scripts/btc.sh cli getblockchaininfo) | jq '{chain, blocks, headers, initialblockdownload}'
```

`chain` 为 `testnet4`，`blocks == headers`，`initialblockdownload` 为 `false`。

```bash
(cd ../bitcoind-blockbook && scripts/btc.sh cli getblockhash 0)
```

必须是 `00000000da84f2bafbbc53dee25a72ae507ff4914b867c565be350b0da8bf043`（testnet4 创世块）。

```bash
curl -s http://127.0.0.1:19129/api/ | jq '.blockbook | {inSync, bestHeight}'
```

`inSync` 为 `true`。

### 0.3 本仓库

```bash
git clone <本仓库地址> rgbpp-testnet4-deployment && cd rgbpp-testnet4-deployment
```

```bash
touch testnet4/runbook.vars && chmod 600 testnet4/runbook.vars
```

```bash
echo "export CKB_RPC=https://testnet.ckb.dev/rpc" >> testnet4/runbook.vars
```

```bash
source testnet4/runbook.vars
```

`DEPLOY_DATE` 决定 `deploy_info-<date>.json` 的文件名。每个部署阶段开始时写入一次固定日期，同一阶段的 `gen / explain / sign / apply` 都用它，跨天也不会变。

### 0.4 CKB 账户

需要三个角色（可以合并，见 [README 角色表](README.md#准备)）：

| 变量 | 角色 |
| --- | --- |
| `OWNER_ADDRESS` / `OWNER_LOCK_ARGS` | 合约 owner，三个代码 cell 和两个 config cell 的 lock，持有升级权 |
| `FROM_ADDRESS` / `FROM_LOCK_ARGS` | 付款地址，出 capacity 和手续费，`sign` 时签名 |
| `SPV_OWNER` | SPV service 自己的地址（0.5 生成） |

私钥统一放在仓库外的 `~/ckb-keys`（只有本用户可读）。`tools/ckb-key.py` 只用 Python 标准库，随机生成私钥、写成 ckb-cli 能导入的格式（一行十六进制，权限 600，不覆盖已有文件），并输出地址和 lock args，**不打印私钥**。

```bash
mkdir -p -m 700 ~/ckb-keys
```

**付款账户**，二选一，地址和 lock args 都直接记进 `runbook.vars`：

- 新生成：

  ```bash
  python3 tools/ckb-key.py gen ~/ckb-keys/from.key --export FROM | tee -a testnet4/runbook.vars
  ```

- 用已有私钥（粘贴十六进制，不进 shell 历史）：

  ```bash
  printf 'private key hex: ' && read -rs K && echo && (umask 077 && printf '%s\n' "${K#0x}" > ~/ckb-keys/from.key) && unset K && python3 tools/ckb-key.py info ~/ckb-keys/from.key --export FROM | tee -a testnet4/runbook.vars
  ```

导入 ckb-cli（会要求设置两次 keystore 密码，`sign` 时要输入它）：

```bash
ckb-cli account import --privkey-path ~/ckb-keys/from.key
```

```bash
source testnet4/runbook.vars && ckb-cli account list | grep -i -A3 "${FROM_LOCK_ARGS#0x}"
```

能找到这个 lock_arg 即导入成功。

**owner 账户**，二选一：

- owner 就是付款账户：

  ```bash
  printf 'export OWNER_ADDRESS=$FROM_ADDRESS\nexport OWNER_LOCK_ARGS=$FROM_LOCK_ARGS\n' >> testnet4/runbook.vars
  ```

- 单独的 owner（推荐，首次部署不需要它签名，只有升级时才用）：

  ```bash
  python3 tools/ckb-key.py gen ~/ckb-keys/owner.key --export OWNER | tee -a testnet4/runbook.vars
  ```

  ```bash
  ckb-cli account import --privkey-path ~/ckb-keys/owner.key
  ```

  owner 私钥也可以在离线机器上用同样的命令生成，只把 `--export OWNER` 输出的两行抄到服务器的 `runbook.vars`；以后升级时再导入。

```bash
source testnet4/runbook.vars && echo "FROM  $FROM_ADDRESS $FROM_LOCK_ARGS" && echo "OWNER $OWNER_ADDRESS $OWNER_LOCK_ARGS"
```

**备份**：把 `~/ckb-keys/*.key` 离线备份（密码管理器或加密介质）。ckb-cli 在 `~/.ckb-cli/keystore/` 里存了加密副本，备份确认后可以删除明文：

```bash
shred -u ~/ckb-keys/from.key
```

（owner 同理。）以后需要明文时用 `ckb-cli account export --lock-arg <LOCK_ARGS> --extended-privkey-path <文件>` 导出。

**充值**：付款地址要约 410,000 CKB（见检查点 0.4），测试网水龙头 <https://faucet.nervos.org> 每个地址只能领 300,000，所以要用**两个地址**各领一次，再把第二个地址的一部分转给付款地址。

1. 在水龙头给 `$FROM_ADDRESS` 领 300,000：

   ```bash
   echo "$FROM_ADDRESS"
   ```

2. 准备第二个领水地址 `FUND2`，二选一：

   - owner 是单独账户时直接用 owner（已导入 ckb-cli）：

     ```bash
     printf 'export FUND2_ADDRESS=$OWNER_ADDRESS\nexport FUND2_LOCK_ARGS=$OWNER_LOCK_ARGS\n' >> testnet4/runbook.vars
     ```

   - owner 与付款地址相同时，新生成一个临时账户并导入：

     ```bash
     python3 tools/ckb-key.py gen ~/ckb-keys/fund2.key --export FUND2 | tee -a testnet4/runbook.vars
     ```

     ```bash
     ckb-cli account import --privkey-path ~/ckb-keys/fund2.key
     ```

3. 在水龙头给第二个地址领 300,000：

   ```bash
   source testnet4/runbook.vars && echo "$FUND2_ADDRESS"
   ```

4. 到账后转 120,000 给付款地址（第二个地址剩下的约 180,000 留给第 7 阶段的 paymaster 等用途）：

   ```bash
   ckb-cli --url "$CKB_RPC" wallet get-capacity --address "$FUND2_ADDRESS"
   ```

   ```bash
   ckb-cli --url "$CKB_RPC" wallet transfer --from-account "$FUND2_LOCK_ARGS" --to-address "$FROM_ADDRESS" --capacity 120000
   ```

水龙头拒绝第二次领取时，换时间再领，或从已有测试网账户转入差额。`fund2.key` 备份后同样可以 `shred -u`。

owner 的地址和 lock args 可以用 ckb-cli 交叉核对：

```bash
ckb-cli util address-info --address "$OWNER_ADDRESS"
```

把 owner 写进三份部署 TOML：

```bash
perl -pi -e "s/<OWNER_LOCK_ARGS>/$OWNER_LOCK_ARGS/" testnet4/bitcoin-spv/spv.toml testnet4/btc-time-lock/btc-time-lock.toml testnet4/rgbpp-lock/rgbpp-lock.toml
```

```bash
grep -n '^args' testnet4/*/*.toml
```

三行都应是 `args = "<OWNER_LOCK_ARGS 的值>"`。多签 owner 改法见 [spv.toml](testnet4/bitcoin-spv/spv.toml) 的注释。

**检查点 0.4**：付款地址余额 ≥ 约 410,000 CKB（SPV 代码约 136,000 + btc-time-lock 115,796 + rgbpp-lock 144,870 + 0.5 转给 SPV service 的 9,000 + 手续费；SPV service 与付款地址共用时，init 的约 7,841 也从这里出）。

```bash
ckb-cli --url "$CKB_RPC" wallet get-capacity --address "$FROM_ADDRESS"
```

### 0.5 SPV service 密钥

SPV service 的 `--key-file` 要 32 字节原始二进制，不用导入 ckb-cli。三选一：

- 新生成（`--raw` 直接写成这个格式）：

  ```bash
  python3 tools/ckb-key.py gen --raw testnet4/spv-service/key --export SPV | tee -a testnet4/runbook.vars
  ```

- 用已有私钥（粘贴十六进制，不进 shell 历史）：

  ```bash
  printf 'private key hex: ' && read -rs K && echo && (umask 077 && printf '%s' "${K#0x}" | xxd -r -p > testnet4/spv-service/key) && unset K && python3 tools/ckb-key.py info testnet4/spv-service/key --export SPV | tee -a testnet4/runbook.vars
  ```

- 与 0.4 的付款地址共用（测试网省事的做法）。把 `~/ckb-keys/from.key` 转成二进制，必须在 0.4 删除明文之前做；已经删了就用上一种粘贴方式：

  ```bash
  (umask 077 && xxd -r -p ~/ckb-keys/from.key > testnet4/spv-service/key) && python3 tools/ckb-key.py info testnet4/spv-service/key --export SPV | tee -a testnet4/runbook.vars
  ```

  与 owner 共用时把 `from.key` 换成 `owner.key`。核对确实是同一个地址：

  ```bash
  source testnet4/runbook.vars && [ "$SPV_LOCK_ARGS" = "$FROM_LOCK_ARGS" ] && echo same || echo DIFFERENT
  ```

  共用时注意：
  - 下面「打 9,000 CKB」那一步跳过，付款地址的余额已经够。
  - 这个私钥会以明文放在服务器上并一直被 service 使用，部署用的全部 CKB 都在它下面。
  - serve 运行时会花这个地址的 cell 付手续费，可能和 `deploy-script.sh gen` 选中同一个 cell。第 4、5 阶段每次 `gen` 前先 `docker compose -f testnet4/spv-service/docker-compose.yml stop spv`，`apply` 的交易 committed 后再 `start spv`。

service 地址就是 SPV cell 的 owner：

```bash
echo 'export SPV_OWNER=$SPV_ADDRESS' >> testnet4/runbook.vars && source testnet4/runbook.vars && echo "$SPV_OWNER"
```

`ls -l testnet4/spv-service/key` 应是 `-rw-------`、32 字节。把它离线备份（`xxd -p -c 32 testnet4/spv-service/key` 可显示十六进制）。

给 service 地址打 9,000 CKB（init 约 7,841 CKB，其余付手续费；与付款地址共用时跳过）：

```bash
ckb-cli --url "$CKB_RPC" wallet transfer --from-account "$FROM_LOCK_ARGS" --to-address "$SPV_OWNER" --capacity 9000
```

**检查点 0.5**：

```bash
ckb-cli --url "$CKB_RPC" wallet get-capacity --address "$SPV_OWNER"
```

≥ 9,000 CKB。

---

## 1. 构建 SPV 合约

在任何装好 Docker 的机器上做都可以，做完把二进制放进本仓库。

```bash
git clone -b feat/testnet4 https://github.com/fghdotio/ckb-bitcoin-spv-contracts.git /tmp/spv-contracts
```

```bash
cd /tmp/spv-contracts && git checkout --detach dd1fc887ca0d5a9fb8fcea62bf4dd8f2b19bdd7f && git submodule update --init --recursive
```

```bash
make docker-build
```

`make docker-build` 只是在宿主机上调一次 `docker run`，编译在固定镜像里进行（镜像里自带 make）。宿主机没有 `make` 时（`command not found: make`），装上（`sudo apt-get install -y make`），或者直接执行它展开后的两条命令：

```bash
docker run --rm -v "$PWD":/code docker.io/xxuejie/rust-n-llvm@sha256:71e98a25eb0350c779cdea18c296d101c4ddc375b8fd96531b63f3105ca64ca2 bash -c "cd /code; make checksum MODE=release CHECKSUM_FILE=checksums.txt"
```

```bash
sha256sum -c checksums.txt
```

**注意**：这一步会用新编译的结果**重写** `checksums.txt` 再自我校验，所以输出 `OK` 说明不了什么。真正的复现校验是 `checksums.txt` 和提交里的一致：

```bash
git diff --exit-code checksums.txt && echo REPRODUCIBLE
```

输出 `REPRODUCIBLE`（没有 diff）才继续；有 diff 说明构建结果和上游不同，停下，不要部署。

```bash
cd - && cp /tmp/spv-contracts/build/release/ckb-bitcoin-spv-type-lock testnet4/bitcoin-spv/build/release/
```

```bash
(cd testnet4/bitcoin-spv && shasum -a 256 -c checksums.txt)
```

```bash
python3 -c "import hashlib;d=open('testnet4/bitcoin-spv/build/release/ckb-bitcoin-spv-type-lock','rb').read();print(f'export SPV_BIN_SIZE={len(d)}');print('export SPV_DATA_HASH=0x'+hashlib.blake2b(d,digest_size=32,person=b'ckb-default-hash').hexdigest())" | tee -a testnet4/runbook.vars
```

```bash
source testnet4/runbook.vars
```

**检查点 1**：`shasum` 输出 `OK`（SHA-256 `c060855b…c293`）；`SPV_BIN_SIZE`、`SPV_DATA_HASH` 已记录。

---

## 2. 部署 SPV 代码 cell

```bash
echo "export DEPLOY_DATE=$(date -u +%F)" >> testnet4/runbook.vars && source testnet4/runbook.vars
```

```bash
tools/deploy-script.sh testnet4/bitcoin-spv gen
```

```bash
tools/deploy-script.sh testnet4/bitcoin-spv explain
```

`explain` 只列出 cell 名字、capacity 和手续费：应只有一行 `[cell] NewAdded , name: ckb-bitcoin-spv`，`new-capacity` 等于

```bash
echo "expected capacity: $(( SPV_BIN_SIZE + 126 )) CKB"
```

lock、type 和数据 `explain` 不显示，用 `check` 从 deploy_info 的未签名交易里逐项核对：

```bash
python3 tools/deploy-info.py check testnet4/bitcoin-spv/deployments/deploy_info-$DEPLOY_DATE.json --owner "$OWNER_LOCK_ARGS" --from "$FROM_LOCK_ARGS"
```

**检查点 2a**（签名前）：`check` 最后一行是 `ALL PASS`。它核对：新 cell 的数据等于 `build/release/ckb-bitcoin-spv-type-lock`（第 1 阶段已校验 SHA-256，data hash 即 `$SPV_DATA_HASH`）、capacity 等于占用容量（字节数 + 126 CKB）、lock 是 sighash 且 args 为 `$OWNER_LOCK_ARGS`、type 是 Type ID；找零回到 `$FROM_LOCK_ARGS`；输入都属于付款地址；手续费 < 1 CKB。有 `FAIL` 就不要签，删掉 `testnet4/bitcoin-spv/deployments/deploy_info-$DEPLOY_DATE.json` 修正后重新 `gen`。

签名（付款账户，会提示输入 ckb-cli 账户密码；付款地址是多签时每个签名人各执行一次）：

```bash
tools/deploy-script.sh testnet4/bitcoin-spv sign "$FROM_LOCK_ARGS"
```

广播：

```bash
tools/deploy-script.sh testnet4/bitcoin-spv apply
```

读出结果并等待上链：

```bash
python3 tools/deploy-info.py testnet4/bitcoin-spv/deployments/deploy_info-$DEPLOY_DATE.json | tee -a testnet4/runbook.vars
```

```bash
cat >> testnet4/runbook.vars <<'EOF'
export SPV_CONTRACT_TYPE_HASH=$CKB_BITCOIN_SPV_TYPE_HASH
export SPV_CONTRACT_OUT_POINT=$CKB_BITCOIN_SPV_OUTPOINT
EOF
```

```bash
source testnet4/runbook.vars && tools/wait-tx.sh "$CKB_BITCOIN_SPV_TX_HASH"
```

**检查点 2b**：

```bash
python3 tools/ckb-check.py --rpc "$CKB_RPC" code "$CKB_BITCOIN_SPV_TYPE_ID_ARGS"
```

- `type hash` 等于 `$SPV_CONTRACT_TYPE_HASH`；`live cells 1`。
- `data hash` 等于 `$SPV_DATA_HASH`；`size` 等于 `$SPV_BIN_SIZE`。
- `lock` 的 args 是 `$OWNER_LOCK_ARGS`。

```bash
echo "$SPV_CONTRACT_TYPE_HASH $SPV_CONTRACT_OUT_POINT $SPV_DATA_HASH"
```

---

## 3. SPV service：构建、初始化实例、启动

### 3.1 构建镜像

```bash
cd testnet4/spv-service
```

```bash
docker compose build
```

### 3.2 配置

先建配置文件（compose 会挂载它，文件不存在时 Docker 会建成目录）：

```bash
cp spv-service.env.example spv-service.env && chmod 600 spv-service.env
```

确认镜像是 testnet4 版本：

```bash
docker compose run --rm --entrypoint ckb-bitcoin-spv-service spv init --help | grep -A3 bitcoin-chain-type
```

可选值里要有 `testnet4`，没有说明构建的不是 `feat/testnet4`。

选起始高度（当前高度向下取整到 2016 的倍数）：

```bash
H=$(cd ../../../bitcoind-blockbook && scripts/btc.sh cli getblockcount) && echo "export BTC_START_HEIGHT=$(( H / 2016 * 2016 ))" | tee -a ../runbook.vars
```

要支持更早的 testnet4 交易时，手动改成更早的 2016 倍数。

```bash
source ../runbook.vars && export BTC_RPC_PASSWORD=$(grep '^RPC_PASSWORD=' ../../../bitcoind-blockbook/.env | cut -d= -f2-)
```

把这些值写进 `spv-service.env`：

```bash
perl -pi -e 'BEGIN { @k = qw(CKB_RPC BTC_RPC_PASSWORD BTC_START_HEIGHT SPV_CONTRACT_TYPE_HASH SPV_CONTRACT_OUT_POINT SPV_OWNER); for (@k) { die "$_ is empty or not exported\n" unless length $ENV{$_} } } for $k (@k) { s/^\Q$k\E=.*/$k=$ENV{$k}/ }' spv-service.env
```

```bash
grep -E '^(CKB_RPC|BTC_RPC_URL|BTC_RPC_USER|BTC_START_HEIGHT|SPV_CLIENTS_COUNT|SPV_CONTRACT_TYPE_HASH|SPV_CONTRACT_OUT_POINT|SPV_OWNER|SPV_HEADERS_UPDATE_LIMIT|SPV_REORG_HEADERS_MAX)=' spv-service.env
```

**检查点 3.2**：每项都有值；`BTC_START_HEIGHT % 2016 == 0`；`SPV_CLIENTS_COUNT=32`；`SPV_REORG_HEADERS_MAX ≥ 2 × SPV_HEADERS_UPDATE_LIMIT + 1`（默认 100 ≥ 61）；`grep -c '^BTC_RPC_PASSWORD=.' spv-service.env` 输出 `1`。

### 3.3 初始化实例（只执行一次）

```bash
mkdir -p data && docker compose run --rm spv init
```

日志最后的 `Send transaction: 0x…` 是初始化交易：

```bash
echo "export SPV_INIT_TX=<Send transaction 后面的哈希>" >> ../runbook.vars && source ../runbook.vars
```

```bash
cd ../.. && tools/wait-tx.sh "$SPV_INIT_TX"
```

读出实例 type hash（= `btc_lc_type_hash`）和实例 args：

```bash
python3 tools/ckb-check.py --rpc "$CKB_RPC" tx-type "$SPV_INIT_TX" 0
```

```bash
cat >> testnet4/runbook.vars <<EOF
export BTC_LC_TYPE_HASH=$(python3 tools/ckb-check.py --rpc "$CKB_RPC" tx-type "$SPV_INIT_TX" 0 | awk '/type script hash/{print $4}')
export SPV_INSTANCE_ARGS=$(python3 tools/ckb-check.py --rpc "$CKB_RPC" tx-type "$SPV_INIT_TX" 0 | awk -F'"' '/"args"/{print $4}')
export SPV_CELL_OUT_POINT=${SPV_INIT_TX}00000000
EOF
```

```bash
source testnet4/runbook.vars && echo "$BTC_LC_TYPE_HASH $SPV_INSTANCE_ARGS"
```

`SPV_CELL_OUT_POINT` 也写进 service 配置，本地数据丢失时 `sync` 要用：

```bash
perl -pi -e "s|^SPV_CELL_OUT_POINT=.*|SPV_CELL_OUT_POINT=$SPV_CELL_OUT_POINT|" testnet4/spv-service/spv-service.env
```

**检查点 3.3**：

```bash
python3 tools/ckb-check.py --rpc "$CKB_RPC" spv "$SPV_CONTRACT_TYPE_HASH" "$SPV_INSTANCE_ARGS"
```

- `instance type hash` 等于 `$BTC_LC_TYPE_HASH`。
- `clients_count 32 flags 0xc0 (testnet4)`。flags 不是 `0xc0` 就停下：实例用错了链类型，只能重新 init。
- `live cells 33`，client 的 BTC 高度从 `$BTC_START_HEIGHT` 开始。

### 3.4 启动 serve

```bash
cd testnet4/spv-service && docker compose up -d && cd ../..
```

```bash
docker compose -f testnet4/spv-service/docker-compose.yml logs --tail=50 spv
```

日志里不能有 `--spv-reorg-headers-max … is below …` 警告。

**检查点 3.4**（追平可能要一段时间，取决于起始高度离 tip 多远）：

```bash
tools/spv-service.sh status | jq '.result | {bitcoinTip: .bitcoinTip.height, local: .localHeaderTip.height, confirmed: .confirmedClient.endHeight}'
```

`confirmed` 持续增长，最终与 `bitcoinTip` 只差几个块。`tools/spv-service.sh` 在宿主机读 `testnet4/spv-service/spv-service.env`，`status` 只用到 `LISTEN_ADDRESS`。

从这里开始 serve 必须一直运行。下面的合约部署不依赖它追平，可以并行。

---

## 4. 部署 btc-time-lock

```bash
echo "export DEPLOY_DATE=$(date -u +%F)" >> testnet4/runbook.vars && source testnet4/runbook.vars
```

核对二进制：

```bash
(cd testnet4/btc-time-lock && shasum -a 256 -c checksums.txt && grep -c "Mock Bitcoin" build/release/btc-time-lock)
```

应输出 `OK` 和 `0`。

生成 config：

```bash
python3 tools/gen-config.py btc-time-lock -o testnet4/btc-time-lock/config-bins/btc-time-lock-config --btc-lc-type-hash "$BTC_LC_TYPE_HASH"
```

输出 `32 bytes, data 0x…` 且 data 等于 `$BTC_LC_TYPE_HASH`。

```bash
tools/deploy-script.sh testnet4/btc-time-lock gen
```

```bash
tools/deploy-script.sh testnet4/btc-time-lock explain
```

`explain` 应只有两行 `[cell] NewAdded`：`btc-time-lock` 115,638 CKB、`btc-time-lock-config` 158 CKB。其余用 `check` 核对，config 的内容对照 `$BTC_LC_TYPE_HASH`：

```bash
python3 tools/deploy-info.py check testnet4/btc-time-lock/deployments/deploy_info-$DEPLOY_DATE.json --owner "$OWNER_LOCK_ARGS" --from "$FROM_LOCK_ARGS" --expect btc-time-lock-config="$BTC_LC_TYPE_HASH"
```

**检查点 4a**（签名前）：`ALL PASS`。除了第 2 阶段那些项，还核对代码是 output 0、config 是 output 1（锁从同一笔交易的 index 1 读 config），config 数据等于 `$BTC_LC_TYPE_HASH`。有 `FAIL` 就不要签。

```bash
tools/deploy-script.sh testnet4/btc-time-lock sign "$FROM_LOCK_ARGS"
```

```bash
tools/deploy-script.sh testnet4/btc-time-lock apply
```

```bash
python3 tools/deploy-info.py testnet4/btc-time-lock/deployments/deploy_info-$DEPLOY_DATE.json | tee -a testnet4/runbook.vars
```

```bash
source testnet4/runbook.vars && tools/wait-tx.sh "$BTC_TIME_LOCK_TX_HASH"
```

**检查点 4b**：

```bash
python3 tools/ckb-check.py --rpc "$CKB_RPC" code "$BTC_TIME_LOCK_TYPE_ID_ARGS"
```

- `type hash` 等于 `$BTC_TIME_LOCK_TYPE_HASH`；`live cells 1`。
- `data hash 0xacf2601837ce5f47b1c465e5d3326b0f6c09c30d9213f45490fc1868ecf2decc`；`mock build False`。
- `config :0x1 live`；`config data` 等于 `$BTC_LC_TYPE_HASH`。

---

## 5. 部署 rgbpp-lock

付款地址和第 4 步相同，所以必须在检查点 4b 通过（交易已 committed）之后再 `gen`。

```bash
echo "export DEPLOY_DATE=$(date -u +%F)" >> testnet4/runbook.vars && source testnet4/runbook.vars
```

```bash
(cd testnet4/rgbpp-lock && shasum -a 256 -c checksums.txt && grep -c "Mock Bitcoin" build/release/rgbpp-lock)
```

应输出 `OK` 和 `0`。

```bash
python3 tools/gen-config.py rgbpp -o testnet4/rgbpp-lock/config-bins/rgbpp-config --version 0 --btc-lc-type-hash "$BTC_LC_TYPE_HASH" --btc-time-lock-type-hash "$BTC_TIME_LOCK_TYPE_HASH"
```

输出 `66 bytes`，data 等于 `0x0000` + `$BTC_LC_TYPE_HASH` + `$BTC_TIME_LOCK_TYPE_HASH`（去掉各自的 `0x`）：

```bash
echo "0x0000${BTC_LC_TYPE_HASH#0x}${BTC_TIME_LOCK_TYPE_HASH#0x}"
```

```bash
tools/deploy-script.sh testnet4/rgbpp-lock gen
```

```bash
tools/deploy-script.sh testnet4/rgbpp-lock explain
```

`explain` 应只有两行 `[cell] NewAdded`：`rgbpp-lock` 144,678 CKB、`rgbpp-lock-config` 192 CKB。其余用 `check` 核对，config 对照上面 `echo` 的值：

```bash
python3 tools/deploy-info.py check testnet4/rgbpp-lock/deployments/deploy_info-$DEPLOY_DATE.json --owner "$OWNER_LOCK_ARGS" --from "$FROM_LOCK_ARGS" --expect rgbpp-lock-config="0x0000${BTC_LC_TYPE_HASH#0x}${BTC_TIME_LOCK_TYPE_HASH#0x}"
```

**检查点 5a**（签名前）：`ALL PASS`（代码 output 0、config output 1，config 是 66 字节的 `version | btc_lc_type_hash | btc_time_lock_type_hash`）。有 `FAIL` 就不要签。

```bash
tools/deploy-script.sh testnet4/rgbpp-lock sign "$FROM_LOCK_ARGS"
```

```bash
tools/deploy-script.sh testnet4/rgbpp-lock apply
```

```bash
python3 tools/deploy-info.py testnet4/rgbpp-lock/deployments/deploy_info-$DEPLOY_DATE.json | tee -a testnet4/runbook.vars
```

```bash
source testnet4/runbook.vars && tools/wait-tx.sh "$RGBPP_LOCK_TX_HASH"
```

**检查点 5b**：

```bash
python3 tools/ckb-check.py --rpc "$CKB_RPC" code "$RGBPP_LOCK_TYPE_ID_ARGS"
```

- `type hash` 等于 `$RGBPP_LOCK_TYPE_HASH`；`live cells 1`。
- `data hash 0x6bc1ed255c58ae71f7b90bb9f7658ef34aacd9984b83210e115aa15f4a9138ad`；`mock build False`。
- `config :0x1 live`；`config data` 等于第 5 步 `echo` 的值。

---

## 6. 记录并提交

打印所有结果，填进 [testnet4/README.md](testnet4/README.md) 的 `<待填>`：

```bash
cat <<EOF
[Bitcoin SPV]
code tx            $CKB_BITCOIN_SPV_TX_HASH
code cell dep      $CKB_BITCOIN_SPV_TX_HASH:0x0
code type hash     $SPV_CONTRACT_TYPE_HASH
code data hash     $SPV_DATA_HASH ($SPV_BIN_SIZE bytes)
instance init tx   $SPV_INIT_TX
instance args      $SPV_INSTANCE_ARGS
btc_lc_type_hash   $BTC_LC_TYPE_HASH
start height       $BTC_START_HEIGHT
spv owner          $SPV_OWNER
[BTC time lock]
tx                 $BTC_TIME_LOCK_TX_HASH  (code :0x0, config :0x1)
type hash          $BTC_TIME_LOCK_TYPE_HASH
[RGB++ lock]
tx                 $RGBPP_LOCK_TX_HASH  (code :0x0, config :0x1)
type hash          $RGBPP_LOCK_TYPE_HASH
[owner]            $OWNER_LOCK_ARGS
EOF
```

同时把 SPV 二进制的字节数和 data hash 填进 [README.md](README.md#来源) 的二进制表。

提交部署记录（不包含 `runbook.vars`、`spv-service.env`、`key`、`data/`，它们已被忽略）：

```bash
git add testnet4/bitcoin-spv/build/release testnet4/*/deployments testnet4/*/migrations testnet4/*/config-bins testnet4/*/*.toml testnet4/README.md README.md
```

```bash
git status --short && git commit -m "Deploy RGB++ contracts on CKB testnet for BTC testnet4"
```

**检查点 6**：`git status --short` 里没有 `key`、`.env`、`spv-service.env`、`runbook.vars`。

---

## 7. btc-assets-api

**前提**：btc-assets-api、`@rgbpp-sdk/ckb`、typeid-contract-cell-deps 已按 [btc-assets-api 手册「需要的改动」](testnet4/btc-assets-api/README.md#需要的改动) 加上 testnet4 支持，并且有带这些改动的镜像 `ghcr.io/rgbplusplus/btc-assets-api:sha-<commit>`。SDK 常量用第 6 步打印的值（script `code_hash` = type hash、`hash_type = type`，cell dep `<tx>:0x0`，config dep `<tx>:0x1`），`BTC_TESTNET4_SPV_START_BLOCK_HEIGHT` = `$BTC_START_HEIGHT`。没满足就停在这里。

```bash
cd testnet4/btc-assets-api && cp env.testnet4.example .env && chmod 600 .env
```

```bash
perl -pi -e "s|^JWT_SECRET=.*|JWT_SECRET=$(openssl rand -hex 32)|; s|^BITCOIN_CORE_RPC_PASSWORD=.*|BITCOIN_CORE_RPC_PASSWORD=$BTC_RPC_PASSWORD|; s|^CKB_RPC_URL=.*|CKB_RPC_URL=$CKB_RPC|" .env
```

`BTC_RPC_PASSWORD` 来自 3.2；换了终端就重新执行 3.2 里那条 `export BTC_RPC_PASSWORD=…`。剩下的手工填（不要写进 shell 历史）：

```bash
${EDITOR:-vi} .env
```

| 变量 | 值 |
| --- | --- |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | 自定 |
| `PAYMASTER_PRIVATE_KEY` | paymaster 私钥，`0x` 开头 |
| `PAYMASTER_CELL_PRESET_COUNT` | 默认 50，需要 50 × 316 = 15,800 CKB |
| `BITCOIN_SPV_SERVICE_URL` | 与 spv-service 的 `LISTEN_ADDRESS` 一致，默认 `http://127.0.0.1:8083` |

给 paymaster 地址转入 `PRESET_COUNT × 316` CKB 再加 1,000 CKB 手续费（默认 16,800）：

```bash
ckb-cli --url "$CKB_RPC" wallet transfer --from-account "$FROM_LOCK_ARGS" --to-address <PAYMASTER_ADDRESS> --capacity 16800
```

启动：

```bash
export BTC_ASSETS_API_IMAGE=ghcr.io/rgbplusplus/btc-assets-api:sha-<带 testnet4 支持的提交>
```

```bash
docker compose up -d && docker compose logs --tail=100 app
```

**检查点 7**：

```bash
curl -s http://127.0.0.1:3000/healthcheck | jq
```

各项都通过。签发 token 并查链信息：

```bash
TOKEN=$(curl -s -u "$(grep ^ADMIN_USERNAME= .env | cut -d= -f2-):$(grep ^ADMIN_PASSWORD= .env | cut -d= -f2-)" -X POST http://127.0.0.1:3000/token/generate -H 'Content-Type: application/json' -d '{"app":"testnet4-check","domain":"localhost"}' | jq -r .token)
```

```bash
curl -s -H "Authorization: Bearer $TOKEN" -H 'Origin: https://localhost' http://127.0.0.1:3000/bitcoin/v1/info | jq
```

返回的链信息是 testnet4（高度与 0.2 的 `blocks` 一致）。

```bash
cd ../..
```

---

## 8. 端到端验收

按 [rgbpp-lock 手册第 5 步](testnet4/rgbpp-lock/README.md#5-端到端验收) 在 testnet4 上走通：发测试 xUDT 并 leap 到 BTC → BTC→BTC 转账 → BTC→CKB leap 并等 unlocker 解锁。这一步需要带 testnet4 支持的 rgbpp-sdk。

每笔 CKB 交易都要核对：

```bash
python3 tools/ckb-check.py --rpc "$CKB_RPC" tx-type <CKB_TX_HASH> <OUTPUT_INDEX>
```

- rgbpp-lock / btc-time-lock cell 的 lock `code_hash` 是 `$RGBPP_LOCK_TYPE_HASH` / `$BTC_TIME_LOCK_TYPE_HASH`。
- 交易的 cell deps 包含 `<tx>:0x0` 和 `<tx>:0x1`。
- SPV client cell dep 属于本实例（`ckb-check.py spv` 列出的 outpoint 之一）。

**检查点 8**：三类操作都成功，`tools/spv-service.sh status` 正常，btc-assets-api 队列没有失败任务。

---

## 出错时

| 情况 | 处理 |
| --- | --- |
| `explain` 不符合预期 | 不要签。删掉 `deployments/deploy_info-$DEPLOY_DATE.json`，修正 TOML / config / 二进制后重新 `gen` |
| `apply` 后交易一直 `pending` / `unknown` | `tools/wait-tx.sh` 超时后用浏览器查；交易被拒（例如输入被花掉）就删掉该 `deploy_info` 重新 `gen` |
| 检查点 3.3 flags 不是 `0xc0` | 实例不可用。修正后重新 init（SPV service 换新的 `data/`），锁还没部署时无其他影响 |
| init 后本地 `data/` 丢失 | 不要再 init；`docker compose run --rm spv sync`（在 `testnet4/spv-service` 下） |
| serve 日志 `no common parent` | testnet4 实例无法 Reset，见 [spv-service 手册「testnet4 的重组」](testnet4/spv-service/README.md#6-运维) |
| 已部署的锁要换 SPV 实例 | 走升级流程，参考 RGBPlusPlus [RUNBOOK](https://github.com/RGBPlusPlus/rgbpp-deployment/blob/master/docs/verifier-fix-2026-11/RUNBOOK.md) 的 `Tx-B-T` |
