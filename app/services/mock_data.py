"""A reproducible four-week example with two assets and a burst."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from hashlib import sha256

from app.models.schemas import Transaction


def build_default_mock_transactions(wallet_address: str) -> list[Transaction]:
    wallet = wallet_address.strip().lower()
    peers = ["0x" + sha256(f"{wallet}:{i}".encode()).hexdigest()[:40] for i in range(12)]
    start = datetime(2026, 4, 1, 9, tzinfo=UTC)
    rows = []

    def add(day, minutes, amount, peer, outgoing, token="ETH"):
        other = peers[peer % len(peers)]
        rows.append(
            Transaction(
                timestamp=start + timedelta(days=day, minutes=minutes),
                from_address=wallet if outgoing else other,
                to_address=other if outgoing else wallet,
                amount=Decimal(amount),
                token=token,
            )
        )

    for day in range(28):
        if day % 6 != 2:
            add(day, day * 7, Decimal(35 + (day * 67) % 320) / 100, day, False)
        if day % 5 != 0:
            add(day, 450 + day * 3, Decimal(28 + (day * 41) % 190) / 100, day + 4, True)
        if day % 3 == 1:
            add(day, 310, 210 + (day * 97) % 600, day + 1, day % 2 == 0, "USDC")

    add(12, 82, "8.65", 4, False)
    for i, amount in enumerate(["0.52", "0.90", "1.60", "0.76", "1.21", "0.84", "0.96"]):
        add(23, 330 + i * 5, amount, i, True)
    return rows
