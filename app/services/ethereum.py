"""Bounded read-only Ethereum mainnet adapter for Blockscout's address transactions API."""

import asyncio
import re
from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from time import monotonic

import httpx

from app.models.schemas import Transaction


class SourceError(Exception):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class Page:
    transactions: tuple[Transaction, ...]
    received: int
    has_more: bool


def parse_page(data: dict) -> Page:
    items = data["items"]
    if not isinstance(items, list) or len(items) > 100:
        raise ValueError("Unexpected page size")
    seen = set()
    rows = []
    for item in items:
        if item["status"] in ("error", None) or item["to"] is None:
            continue
        if item["status"] != "ok":
            raise ValueError("Unexpected transaction status")
        tx_hash = item["hash"].lower()
        if tx_hash in seen:
            continue
        sender = item["from"]["hash"]
        recipient = item["to"]["hash"]
        if not all(re.fullmatch("0x[0-9a-fA-F]{40}", a) for a in (sender, recipient)):
            raise ValueError("Invalid participant")
        value = item["value"]
        if not re.fullmatch(r"[0-9]{1,38}", value):
            raise ValueError("Invalid wei amount")
        tx = Transaction(
            timestamp=datetime.fromisoformat(item["timestamp"]),
            from_address=sender,
            to_address=recipient,
            tx_hash=tx_hash,
            token="ETH",
            amount=Decimal(f"{value}e-18"),
            tx_type="contract_call" if item.get("method") else "transfer",
        )
        seen.add(tx_hash)
        rows.append(tx)
    return Page(tuple(rows), len(items), bool(data.get("next_page_params")))


class EthereumSource:
    """Per-worker TTL cache. Concurrent readers of one address share a single fetch."""

    def __init__(self, client: httpx.AsyncClient, ttl: float = 60, capacity: int = 128):
        self.client = client
        self.ttl = ttl
        self.capacity = capacity
        self.cache: OrderedDict[str, tuple[float, Page]] = OrderedDict()
        self.pending: dict[str, asyncio.Task[Page]] = {}

    async def fetch(self, address: str) -> Page:
        address = address.lower()
        if not re.fullmatch("0x[0-9a-f]{40}", address):
            raise ValueError("Invalid Ethereum address")
        cached = self.cache.get(address)
        if cached and cached[0] > monotonic():
            self.cache.move_to_end(address)
            return cached[1]
        if address not in self.pending:
            task = asyncio.create_task(self._load(address))
            self.pending[address] = task
            task.add_done_callback(lambda _: self.pending.pop(address, None))
        return await asyncio.shield(self.pending[address])

    async def _load(self, address: str) -> Page:
        url = f"https://eth.blockscout.com/api/v2/addresses/{address}/transactions"
        try:
            response = await self.client.get(url, timeout=10)
            if response.status_code in {500, 502, 503, 504}:
                await asyncio.sleep(0.25)
                response = await self.client.get(url, timeout=10)
            if response.status_code == 429:
                raise SourceError("Blockscout rate limit reached. Retry shortly.", 503)
            response.raise_for_status()
            page = parse_page(response.json())
        except httpx.TimeoutException as exc:
            raise SourceError("Blockscout timed out. Retry shortly.", 504) from exc
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError, OverflowError) as exc:
            raise SourceError("Blockscout returned unavailable or invalid data.") from exc
        self.cache[address] = monotonic() + self.ttl, page
        self.cache.move_to_end(address)
        if len(self.cache) > self.capacity:
            self.cache.popitem(last=False)
        return page
