"""
╔══════════════════════════════════════════════════════════╗
║     KUMBAYA LP BOT v4 — TX FARMING MODE                  ║
║     Pool: WETH/USDm                                      ║
║     Strategi: ngejar jumlah TX sebanyak mungkin          ║
╚══════════════════════════════════════════════════════════╝

Flow utama:
1. Wrap ETH → WETH (kalau perlu)
2. Swap 50% WETH → USDm
3. Add LP di range ±1%
4. Tiap 30 detik: cek apakah out of range → rebalance
5. Tiap ~1 menit: micro swap WETH ↔ USDm buat nambah TX count
"""

import time
import math
import logging

from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

import config

# ─── LOGGING ──────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("kumbaya_bot.log"),
        logging.StreamHandler()
    ]
)
log = logging.getLogger(__name__)

# ─── ABIs ─────────────────────────────────────────────────
ERC20_ABI = [
    {"name": "balanceOf", "type": "function", "inputs": [{"name": "account", "type": "address"}], "outputs": [{"name": "", "type": "uint256"}], "stateMutability": "view"},
    {"name": "approve",   "type": "function", "inputs": [{"name": "spender", "type": "address"}, {"name": "amount", "type": "uint256"}], "outputs": [{"name": "", "type": "bool"}], "stateMutability": "nonpayable"},
    {"name": "decimals",  "type": "function", "inputs": [], "outputs": [{"name": "", "type": "uint8"}], "stateMutability": "view"},
    {"name": "symbol",    "type": "function", "inputs": [], "outputs": [{"name": "", "type": "string"}], "stateMutability": "view"},
]

WETH_ABI = ERC20_ABI + [
    {"name": "deposit",  "type": "function", "inputs": [], "outputs": [], "stateMutability": "payable"},
    {"name": "withdraw", "type": "function", "inputs": [{"name": "wad", "type": "uint256"}], "outputs": [], "stateMutability": "nonpayable"},
]

POOL_ABI = [
    {"name": "slot0",  "type": "function", "inputs": [], "outputs": [{"name": "sqrtPriceX96", "type": "uint160"}, {"name": "tick", "type": "int24"}, {"name": "observationIndex", "type": "uint16"}, {"name": "observationCardinality", "type": "uint16"}, {"name": "observationCardinalityNext", "type": "uint16"}, {"name": "feeProtocol", "type": "uint8"}, {"name": "unlocked", "type": "bool"}], "stateMutability": "view"},
    {"name": "token0", "type": "function", "inputs": [], "outputs": [{"name": "", "type": "address"}], "stateMutability": "view"},
    {"name": "token1", "type": "function", "inputs": [], "outputs": [{"name": "", "type": "address"}], "stateMutability": "view"},
]

FACTORY_ABI = [
    {"name": "getPool", "type": "function", "inputs": [{"name": "tokenA", "type": "address"}, {"name": "tokenB", "type": "address"}, {"name": "fee", "type": "uint24"}], "outputs": [{"name": "pool", "type": "address"}], "stateMutability": "view"},
]

NPM_ABI = [
    {"name": "balanceOf",           "type": "function", "inputs": [{"name": "owner", "type": "address"}], "outputs": [{"name": "", "type": "uint256"}], "stateMutability": "view"},
    {"name": "tokenOfOwnerByIndex", "type": "function", "inputs": [{"name": "owner", "type": "address"}, {"name": "index", "type": "uint256"}], "outputs": [{"name": "", "type": "uint256"}], "stateMutability": "view"},
    {"name": "positions",           "type": "function", "inputs": [{"name": "tokenId", "type": "uint256"}], "outputs": [{"name": "nonce", "type": "uint96"}, {"name": "operator", "type": "address"}, {"name": "token0", "type": "address"}, {"name": "token1", "type": "address"}, {"name": "fee", "type": "uint24"}, {"name": "tickLower", "type": "int24"}, {"name": "tickUpper", "type": "int24"}, {"name": "liquidity", "type": "uint128"}, {"name": "feeGrowthInside0LastX128", "type": "uint256"}, {"name": "feeGrowthInside1LastX128", "type": "uint256"}, {"name": "tokensOwed0", "type": "uint128"}, {"name": "tokensOwed1", "type": "uint128"}], "stateMutability": "view"},
    {"name": "mint",                "type": "function", "inputs": [{"name": "params", "type": "tuple", "components": [{"name": "token0", "type": "address"}, {"name": "token1", "type": "address"}, {"name": "fee", "type": "uint24"}, {"name": "tickLower", "type": "int24"}, {"name": "tickUpper", "type": "int24"}, {"name": "amount0Desired", "type": "uint256"}, {"name": "amount1Desired", "type": "uint256"}, {"name": "amount0Min", "type": "uint256"}, {"name": "amount1Min", "type": "uint256"}, {"name": "recipient", "type": "address"}, {"name": "deadline", "type": "uint256"}]}], "outputs": [{"name": "tokenId", "type": "uint256"}, {"name": "liquidity", "type": "uint128"}, {"name": "amount0", "type": "uint256"}, {"name": "amount1", "type": "uint256"}], "stateMutability": "nonpayable"},
    {"name": "decreaseLiquidity",   "type": "function", "inputs": [{"name": "params", "type": "tuple", "components": [{"name": "tokenId", "type": "uint256"}, {"name": "liquidity", "type": "uint128"}, {"name": "amount0Min", "type": "uint256"}, {"name": "amount1Min", "type": "uint256"}, {"name": "deadline", "type": "uint256"}]}], "outputs": [{"name": "amount0", "type": "uint256"}, {"name": "amount1", "type": "uint256"}], "stateMutability": "nonpayable"},
    {"name": "collect",             "type": "function", "inputs": [{"name": "params", "type": "tuple", "components": [{"name": "tokenId", "type": "uint256"}, {"name": "recipient", "type": "address"}, {"name": "amount0Max", "type": "uint128"}, {"name": "amount1Max", "type": "uint128"}]}], "outputs": [{"name": "amount0", "type": "uint256"}, {"name": "amount1", "type": "uint256"}], "stateMutability": "nonpayable"},
    {"name": "burn",                "type": "function", "inputs": [{"name": "tokenId", "type": "uint256"}], "outputs": [], "stateMutability": "nonpayable"},
]

SWAP_ROUTER_ABI = [
    {"name": "exactInputSingle", "type": "function", "inputs": [{"name": "params", "type": "tuple", "components": [{"name": "tokenIn", "type": "address"}, {"name": "tokenOut", "type": "address"}, {"name": "fee", "type": "uint24"}, {"name": "recipient", "type": "address"}, {"name": "amountIn", "type": "uint256"}, {"name": "amountOutMinimum", "type": "uint256"}, {"name": "sqrtPriceLimitX96", "type": "uint160"}]}], "outputs": [{"name": "amountOut", "type": "uint256"}], "stateMutability": "payable"},
]

# ─── HELPERS ──────────────────────────────────────────────
def tick_to_price(tick): return 1.0001 ** tick
def price_to_tick(price): return int(math.log(max(price, 1e-30)) / math.log(1.0001))
def round_tick(tick, spacing): return (tick // spacing) * spacing
def fmt(amount, dec): return f"{amount / 10**dec:.6f}"

def send_tx(w3, account, tx):
    tx["nonce"] = w3.eth.get_transaction_count(account.address)
    tx["gas"]   = w3.eth.estimate_gas(tx)
    # MegaETH gas sangat murah — pakai nilai minimal
    base_fee  = w3.eth.get_block("latest")["baseFeePerGas"]
    priority  = max(1, base_fee // 10)  # priority fee minimal, 10% dari base fee
    tx["maxPriorityFeePerGas"] = priority
    tx["maxFeePerGas"]         = base_fee + priority  # gak perlu 2x, MegaETH stabil
    tx.pop("gasPrice", None)
    signed  = account.sign_transaction(tx)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    gas_cost_eth = (tx["gas"] * tx["maxFeePerGas"]) / 1e18
    log.info(f"    TX: {tx_hash.hex()} | est. gas: ${gas_cost_eth * 2330:.4f}")
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
    log.info(f"    {'✓ sukses' if receipt['status'] == 1 else '✗ GAGAL'}")
    return receipt

# ─── BOT ──────────────────────────────────────────────────
class KumbayaTxFarmer:
    def __init__(self):
        log.info("=" * 58)
        log.info("  KUMBAYA TX FARMER v4 — WETH/USDm")
        log.info("=" * 58)

        self.w3 = Web3(Web3.HTTPProvider(config.RPC_URL))
        self.w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
        if not self.w3.is_connected():
            raise ConnectionError("Gagal connect ke MegaETH!")

        self.account = self.w3.eth.account.from_key(config.PRIVATE_KEY)
        self.addr    = self.account.address

        eth_bal = self.w3.eth.get_balance(self.addr)
        log.info(f"✓ Connected | Block #{self.w3.eth.block_number}")
        log.info(f"✓ Wallet : {self.addr}")
        log.info(f"✓ ETH    : {eth_bal / 1e18:.5f} ETH")

        # Contracts
        self.weth        = self.w3.eth.contract(address=Web3.to_checksum_address(config.WETH_ADDRESS), abi=WETH_ABI)
        self.usdm        = self.w3.eth.contract(address=Web3.to_checksum_address(config.USDM_ADDRESS), abi=ERC20_ABI)
        self.npm         = self.w3.eth.contract(address=Web3.to_checksum_address(config.NONFUNGIBLE_POSITION_MANAGER), abi=NPM_ABI)
        self.router      = self.w3.eth.contract(address=Web3.to_checksum_address(config.SWAP_ROUTER), abi=SWAP_ROUTER_ABI)
        factory          = self.w3.eth.contract(address=Web3.to_checksum_address(config.FACTORY), abi=FACTORY_ABI)

        self.dec_weth = 18
        self.dec_usdm = self.usdm.functions.decimals().call()

        # Resolve token0/token1
        wa = Web3.to_checksum_address(config.WETH_ADDRESS)
        ua = Web3.to_checksum_address(config.USDM_ADDRESS)
        self.token0_addr, self.token1_addr = (wa, ua) if wa.lower() < ua.lower() else (ua, wa)
        self.is_weth_token0 = (self.token0_addr.lower() == wa.lower())
        self.dec0 = self.dec_weth if self.is_weth_token0 else self.dec_usdm
        self.dec1 = self.dec_usdm if self.is_weth_token0 else self.dec_weth
        self.sym0 = "WETH" if self.is_weth_token0 else "USDm"
        self.sym1 = "USDm" if self.is_weth_token0 else "WETH"

        pool_addr = factory.functions.getPool(self.token0_addr, self.token1_addr, config.POOL_FEE).call()
        if pool_addr == "0x0000000000000000000000000000000000000000":
            raise ValueError("Pool WETH/USDm tidak ditemukan di factory!")
        self.pool = self.w3.eth.contract(address=Web3.to_checksum_address(pool_addr), abi=POOL_ABI)

        log.info(f"✓ Pool   : {pool_addr}")
        log.info(f"✓ Pair   : {self.sym0}/{self.sym1} | fee={config.POOL_FEE} | range=±{config.RANGE_PCT*100:.0f}%")
        log.info(f"✓ Micro swap tiap ~{config.MICRO_SWAP_EVERY_N_CHECKS * config.CHECK_INTERVAL_SECONDS}s")
        log.info("=" * 58)

        self.check_count  = 0
        self.tx_count     = 0
        self.micro_dir    = True  # True = WETH→USDm, False = USDm→WETH

    # ── TX helpers ──────────────────────────────────────
    def _approve(self, token, spender, amount):
        tx = token.functions.approve(
            Web3.to_checksum_address(spender), amount
        ).build_transaction({"from": self.addr, "chainId": config.CHAIN_ID})
        send_tx(self.w3, self.account, tx)
        self.tx_count += 1

    def _swap(self, token_in, token_out, fee, amount_in):
        self._approve(
            self.weth if token_in.lower() == config.WETH_ADDRESS.lower() else self.usdm,
            config.SWAP_ROUTER, amount_in
        )
        tx = self.router.functions.exactInputSingle({
            "tokenIn":          Web3.to_checksum_address(token_in),
            "tokenOut":         Web3.to_checksum_address(token_out),
            "fee":              fee,
            "recipient":        self.addr,
            "amountIn":         amount_in,
            "amountOutMinimum": 0,
            "sqrtPriceLimitX96": 0,
        }).build_transaction({"from": self.addr, "chainId": config.CHAIN_ID, "value": 0})
        receipt = send_tx(self.w3, self.account, tx)
        self.tx_count += 1
        return receipt

    # ── Setup awal ──────────────────────────────────────
    def setup_initial_funds(self):
        """Wrap ETH → WETH → swap 50% ke USDm."""
        eth_bal   = self.w3.eth.get_balance(self.addr)
        spendable = eth_bal - config.ETH_RESERVE_WEI
        if spendable <= 0:
            log.warning("ETH tidak cukup setelah reserve gas")
            return False

        log.info(f"💰 Setup awal | spendable: {spendable / 1e18:.5f} ETH")

        # Wrap ETH → WETH
        log.info(f"  🔄 Wrap {spendable / 1e18:.5f} ETH → WETH")
        tx = self.weth.functions.deposit().build_transaction({
            "from": self.addr, "chainId": config.CHAIN_ID, "value": spendable
        })
        send_tx(self.w3, self.account, tx)
        self.tx_count += 1
        time.sleep(3)

        # Swap 50% WETH → USDm
        weth_bal  = self.weth.functions.balanceOf(self.addr).call()
        swap_amt  = weth_bal // 2
        log.info(f"  🔄 Swap {swap_amt / 1e18:.5f} WETH → USDm")
        self._swap(config.WETH_ADDRESS, config.USDM_ADDRESS, config.POOL_FEE, swap_amt)
        time.sleep(3)
        return True

    # ── LP management ───────────────────────────────────
    def get_tick(self):
        return self.pool.functions.slot0().call()[1]

    def find_position(self):
        n = self.npm.functions.balanceOf(self.addr).call()
        for i in range(n):
            tid = self.npm.functions.tokenOfOwnerByIndex(self.addr, i).call()
            pos = self.npm.functions.positions(tid).call()
            if (pos[2].lower() == self.token0_addr.lower() and
                pos[3].lower() == self.token1_addr.lower() and
                pos[4] == config.POOL_FEE and pos[7] > 0):
                return {"token_id": tid, "tick_lower": pos[5], "tick_upper": pos[6], "liquidity": pos[7]}
        return None

    def remove_position(self, pos):
        tid, liq = pos["token_id"], pos["liquidity"]
        deadline = int(time.time()) + 600
        MAX128   = (1 << 128) - 1
        log.info(f"  📤 Remove posisi #{tid}...")
        for fn in [
            self.npm.functions.decreaseLiquidity({"tokenId": tid, "liquidity": liq, "amount0Min": 0, "amount1Min": 0, "deadline": deadline}),
            self.npm.functions.collect({"tokenId": tid, "recipient": self.addr, "amount0Max": MAX128, "amount1Max": MAX128}),
            self.npm.functions.burn(tid),
        ]:
            tx = fn.build_transaction({"from": self.addr, "chainId": config.CHAIN_ID})
            send_tx(self.w3, self.account, tx)
            self.tx_count += 1

    def add_position(self, tick):
        deadline = int(time.time()) + 600
        price    = tick_to_price(tick)
        spacing  = 60  # POOL_FEE 3000 → spacing 60

        tl = round_tick(price_to_tick(price * (1 - config.RANGE_PCT)), spacing)
        tu = round_tick(price_to_tick(price * (1 + config.RANGE_PCT)), spacing)
        if tl >= tu: tu = tl + spacing

        bal0 = self.w3.eth.contract(address=self.token0_addr, abi=ERC20_ABI).functions.balanceOf(self.addr).call()
        bal1 = self.w3.eth.contract(address=self.token1_addr, abi=ERC20_ABI).functions.balanceOf(self.addr).call()

        if bal0 == 0 and bal1 == 0:
            log.warning("  Balance kosong, tidak bisa add LP")
            return False

        amt0 = int(bal0 * 0.95)
        amt1 = int(bal1 * 0.95)

        log.info(f"  📥 Add LP | range=[{tl}, {tu}] | {fmt(amt0, self.dec0)} {self.sym0} + {fmt(amt1, self.dec1)} {self.sym1}")

        # Approve NPM
        npm_addr = config.NONFUNGIBLE_POSITION_MANAGER
        tok0 = self.w3.eth.contract(address=self.token0_addr, abi=ERC20_ABI)
        tok1 = self.w3.eth.contract(address=self.token1_addr, abi=ERC20_ABI)
        for tok, amt in [(tok0, amt0), (tok1, amt1)]:
            if amt > 0:
                tx = tok.functions.approve(Web3.to_checksum_address(npm_addr), amt).build_transaction(
                    {"from": self.addr, "chainId": config.CHAIN_ID})
                send_tx(self.w3, self.account, tx)
                self.tx_count += 1

        tx = self.npm.functions.mint({
            "token0": self.token0_addr, "token1": self.token1_addr,
            "fee": config.POOL_FEE, "tickLower": tl, "tickUpper": tu,
            "amount0Desired": amt0, "amount1Desired": amt1,
            "amount0Min": 0, "amount1Min": 0,
            "recipient": self.addr, "deadline": deadline,
        }).build_transaction({"from": self.addr, "chainId": config.CHAIN_ID})
        receipt = send_tx(self.w3, self.account, tx)
        self.tx_count += 1

        if receipt["status"] == 1:
            log.info(f"  ✅ LP aktif! range=[{tl}, {tu}]")
            return True
        log.error("  ❌ Gagal add LP")
        return False

    # ── Micro swap ──────────────────────────────────────
    def do_micro_swap(self):
        """Swap kecil bolak-balik WETH ↔ USDm buat nambah TX count."""
        amount = config.MICRO_SWAP_AMOUNT_WEI

        if self.micro_dir:
            # WETH → USDm
            weth_bal = self.weth.functions.balanceOf(self.addr).call()
            if weth_bal < amount:
                log.info("  [micro] WETH kurang, skip")
                self.micro_dir = False
                return
            log.info(f"  🔁 Micro swap: {amount / 1e18:.4f} WETH → USDm")
            self._swap(config.WETH_ADDRESS, config.USDM_ADDRESS, config.POOL_FEE, amount)
        else:
            # USDm → WETH
            usdm_bal = self.usdm.functions.balanceOf(self.addr).call()
            usdm_amt = int(amount * tick_to_price(self.get_tick()))  # konversi ke USDm equivalent
            usdm_amt = min(usdm_amt, int(usdm_bal * 0.5))
            if usdm_amt <= 0:
                log.info("  [micro] USDm kurang, skip")
                self.micro_dir = True
                return
            log.info(f"  🔁 Micro swap: {fmt(usdm_amt, self.dec_usdm)} USDm → WETH")
            self._swap(config.USDM_ADDRESS, config.WETH_ADDRESS, config.POOL_FEE, usdm_amt)

        self.micro_dir = not self.micro_dir  # balik arah swap berikutnya

    # ── Main loop ───────────────────────────────────────
    def run(self):
        log.info(f"🤖 TX Farmer aktif | check tiap {config.CHECK_INTERVAL_SECONDS}s\n")

        while True:
            try:
                eth_bal = self.w3.eth.get_balance(self.addr)
                if eth_bal < config.MIN_ETH_BALANCE_WEI:
                    log.warning(f"⚠️  ETH rendah ({eth_bal / 1e18:.5f}), pause 5 menit...")
                    time.sleep(300)
                    continue

                self.check_count += 1
                log.info(f"─── CHECK #{self.check_count} | total TX: {self.tx_count} ──────────────")

                tick = self.get_tick()
                price = tick_to_price(tick)
                log.info(f"  tick={tick} | price≈{price:.4f} WETH/USDm")

                pos = self.find_position()

                # Kalau gak ada posisi
                if pos is None:
                    weth_bal = self.weth.functions.balanceOf(self.addr).call()
                    usdm_bal = self.usdm.functions.balanceOf(self.addr).call()

                    if weth_bal == 0 and usdm_bal == 0:
                        if config.AUTO_SWAP_FROM_ETH:
                            log.info("  Semua kosong — setup dari ETH...")
                            self.setup_initial_funds()
                            time.sleep(5)
                        else:
                            log.warning("  Tidak ada balance, skip")
                    else:
                        log.info("  Tidak ada posisi aktif — add LP...")
                        self.add_position(tick)
                else:
                    in_range = pos["tick_lower"] <= tick <= pos["tick_upper"]
                    log.info(f"  Posisi #{pos['token_id']} [{pos['tick_lower']},{pos['tick_upper']}] {'✅ IN RANGE' if in_range else '❌ OUT OF RANGE'}")

                    if not in_range:
                        log.info("  🔄 Out of range — rebalancing!")
                        self.remove_position(pos)
                        time.sleep(3)
                        self.add_position(tick)

                # Micro swap tiap N check
                if config.MICRO_SWAP_ENABLED and self.check_count % config.MICRO_SWAP_EVERY_N_CHECKS == 0:
                    self.do_micro_swap()

                log.info(f"  📊 Total TX hari ini: {self.tx_count}")

            except KeyboardInterrupt:
                log.info(f"\n🛑 Dihentikan. Total TX: {self.tx_count}")
                break
            except Exception as e:
                log.error(f"Error: {e}", exc_info=True)
                time.sleep(15)
                continue

            time.sleep(config.CHECK_INTERVAL_SECONDS)


if __name__ == "__main__":
    bot = KumbayaTxFarmer()
    bot.run()

