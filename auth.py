"""
Polymarket signup and login using a MetaMask wallet.

Flow:
  1. First run  → creates API credentials and saves them to .env
  2. Later runs → loads saved credentials and authenticates silently

Usage:
    python auth.py
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv, set_key
from py_clob_client.client import ClobClient
from py_clob_client.clob_types import ApiCreds, AssetType, BalanceAllowanceParams

ENV_PATH = Path(__file__).parent / ".env"


def load_config() -> dict:
    load_dotenv(ENV_PATH)
    private_key = os.getenv("PRIVATE_KEY", "")
    if not private_key or private_key == "your_metamask_private_key_here":
        sys.exit("ERROR: Set PRIVATE_KEY in .env before running.")
    if not private_key.startswith("0x"):
        private_key = "0x" + private_key
    return {
        "private_key": private_key,
        "host": os.getenv("POLYMARKET_HOST", "https://clob.polymarket.com"),
        "chain_id": int(os.getenv("CHAIN_ID", "137")),
        "api_key": os.getenv("API_KEY", ""),
        "api_secret": os.getenv("API_SECRET", ""),
        "api_passphrase": os.getenv("API_PASSPHRASE", ""),
    }


def save_creds(creds: ApiCreds) -> None:
    set_key(ENV_PATH, "API_KEY", creds.api_key)
    set_key(ENV_PATH, "API_SECRET", creds.api_secret)
    set_key(ENV_PATH, "API_PASSPHRASE", creds.api_passphrase)
    print("Credentials saved to .env")


def signup(cfg: dict) -> ClobClient:
    """Create API credentials for a wallet that has never logged in before."""
    print("No API credentials found — signing up (creating API keys)…")
    client = ClobClient(
        host=cfg["host"],
        key=cfg["private_key"],
        chain_id=cfg["chain_id"],
    )
    creds = client.create_or_derive_api_creds()
    save_creds(creds)
    # Reinitialise client with the new credentials
    client = ClobClient(
        host=cfg["host"],
        key=cfg["private_key"],
        chain_id=cfg["chain_id"],
        creds=creds,
    )
    return client


def login(cfg: dict) -> ClobClient:
    """Authenticate using existing API credentials stored in .env."""
    print("API credentials found — logging in…")
    creds = ApiCreds(
        api_key=cfg["api_key"],
        api_secret=cfg["api_secret"],
        api_passphrase=cfg["api_passphrase"],
    )
    client = ClobClient(
        host=cfg["host"],
        key=cfg["private_key"],
        chain_id=cfg["chain_id"],
        creds=creds,
    )
    return client


def get_client() -> ClobClient:
    cfg = load_config()
    if all([cfg["api_key"], cfg["api_secret"], cfg["api_passphrase"]]):
        client = login(cfg)
    else:
        client = signup(cfg)

    # Verify the session is valid (get_api_keys requires Level 2 auth)
    try:
        keys = client.get_api_keys()
        print(f"Authenticated successfully. Active API keys: {len(keys.get('data', []))}")
    except Exception as exc:
        sys.exit(f"Authentication check failed: {exc}")

    return client


def print_account_info(client: ClobClient) -> None:
    try:
        balance = client.get_balance_allowance(
            params=BalanceAllowanceParams(asset_type=AssetType.COLLATERAL)
        )
        print(f"Collateral balance (USDC): {balance}")
    except Exception as exc:
        print(f"Could not fetch balance: {exc}")

    try:
        markets = client.get_markets()
        total = len(markets.get("data", []))
        print(f"Available markets: {total}")
    except Exception as exc:
        print(f"Could not fetch markets: {exc}")


if __name__ == "__main__":
    client = get_client()
    print_account_info(client)
