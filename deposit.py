"""
Deposit 1.8 USDC from a wallet to Polymarket (CTF Exchange).

Flow:
  1. Approve the CTF Exchange to spend 1.8 USDC from the wallet
  2. Sync the allowance with the CLOB API so Polymarket sees it

Usage:
    python deposit.py
"""

import os
import sys

from web3 import Web3
from py_clob_client.clob_types import AssetType, BalanceAllowanceParams
from py_clob_client.config import get_contract_config

from auth import get_client, load_config

USDC_DECIMALS = 6

POLYGON_RPC = "https://polygon-rpc.com"

ERC20_ABI = [
    {
        "name": "approve",
        "type": "function",
        "inputs": [
            {"name": "spender", "type": "address"},
            {"name": "amount", "type": "uint256"},
        ],
        "outputs": [{"name": "", "type": "bool"}],
        "stateMutability": "nonpayable",
    },
    {
        "name": "allowance",
        "type": "function",
        "inputs": [
            {"name": "owner", "type": "address"},
            {"name": "spender", "type": "address"},
        ],
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
    },
    {
        "name": "balanceOf",
        "type": "function",
        "inputs": [{"name": "account", "type": "address"}],
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
    },
]


def deposit():
    cfg = load_config()
    private_key = cfg["private_key"]
    chain_id = cfg["chain_id"]
    amount_usdc = float(os.getenv("amount_usdc", "1.8"))
    amount_raw = int(amount_usdc * 10**USDC_DECIMALS)

    w3 = Web3(Web3.HTTPProvider(POLYGON_RPC))
    if not w3.is_connected():
        sys.exit("ERROR: Could not connect to Polygon RPC.")

    account = w3.eth.account.from_key(private_key)
    wallet_address = account.address
    print(f"Wallet: {wallet_address}")

    contract_config = get_contract_config(chain_id)
    usdc_address = Web3.to_checksum_address(contract_config.collateral)
    exchange_address = Web3.to_checksum_address(contract_config.exchange)

    usdc = w3.eth.contract(address=usdc_address, abi=ERC20_ABI)

    balance_raw = usdc.functions.balanceOf(wallet_address).call()
    balance_usdc = balance_raw / 10**USDC_DECIMALS
    print(f"USDC balance: {balance_usdc:.6f}")
    if balance_raw < amount_raw:
        sys.exit(f"ERROR: Insufficient USDC. Have {balance_usdc:.6f}, need {amount_usdc}")

    current_allowance = usdc.functions.allowance(wallet_address, exchange_address).call()
    if current_allowance >= amount_raw:
        print(f"Allowance already sufficient: {current_allowance / 10**USDC_DECIMALS:.6f} USDC — skipping approval.")
    else:
        print(f"Approving {amount_usdc} USDC for exchange {exchange_address}…")
        nonce = w3.eth.get_transaction_count(wallet_address)
        tx = usdc.functions.approve(exchange_address, amount_raw).build_transaction({
            "from": wallet_address,
            "nonce": nonce,
            "chainId": chain_id,
        })
        signed = account.sign_transaction(tx)
        tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
        print(f"Approval tx submitted: {tx_hash.hex()}")
        receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
        if receipt["status"] != 1:
            sys.exit("ERROR: Approval transaction failed.")
        print(f"Approval confirmed (block {receipt['blockNumber']}).")

    print("Syncing allowance with Polymarket CLOB API…")
    client = get_client()
    result = client.update_balance_allowance(
        params=BalanceAllowanceParams(asset_type=AssetType.COLLATERAL)
    )
    print(f"Sync result: {result}")

    final = client.get_balance_allowance(
        params=BalanceAllowanceParams(asset_type=AssetType.COLLATERAL)
    )
    print(f"Polymarket collateral balance: {final}")


if __name__ == "__main__":
    deposit()
