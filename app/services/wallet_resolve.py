"""Resolve the subject of a custom ledger."""

from collections import Counter

from app.models.schemas import Transaction


def infer_wallet_from_transactions(transactions: list[Transaction]) -> str:
    """Most frequent participant, with ties broken by the first appearance."""
    if not transactions:
        raise ValueError("Cannot infer a wallet from an empty ledger.")
    counts: Counter[str] = Counter()
    for tx in transactions:
        counts[tx.from_address] += 1
        counts[tx.to_address] += 1
    return counts.most_common(1)[0][0]


def resolve_wallet_address(wallet_address: str | None, transactions: list[Transaction]) -> str:
    if wallet_address:
        return wallet_address.strip().lower()
    return infer_wallet_from_transactions(transactions)
