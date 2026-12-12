"""Single-sort, unit-aware feature extraction with traceable review rules."""

from collections import defaultdict
from datetime import datetime
from decimal import Decimal, localcontext

from app.models.schemas import AssetFlow, ExtractedFeatures, Signal, Transaction
from utils.config import Settings, get_settings


def related_rows(wallet: str, transactions: list[Transaction]) -> list[Transaction]:
    """Exclude self transfers, unrelated records and zero-value calls."""
    w = wallet.strip().lower()
    return sorted(
        (tx for tx in transactions if tx.amount > 0 and ((tx.from_address == w) != (tx.to_address == w))),
        key=lambda tx: tx.timestamp,
    )


def peak_window(times: list[datetime], seconds: int) -> tuple[int, int]:
    """Return the earliest densest inclusive window as a half-open index range. Input is sorted."""
    left = best_start = best_end = 0
    for right, current in enumerate(times):
        while (current - times[left]).total_seconds() > seconds:
            left += 1
        if right + 1 - left > best_end - best_start:
            best_start, best_end = left, right + 1
    return best_start, best_end


def _frequency(rows: list[Transaction], cfg: Settings, signals: list[Signal]) -> tuple[int, int, str]:
    times = [tx.timestamp for tx in rows]
    days = len({t.date() for t in times})
    start, end = peak_window(times, cfg.high_freq_burst_window_seconds)
    peak = end - start
    rate = len(rows) / days if days else 0
    notes = []
    burst = peak >= cfg.high_freq_burst_min_count
    if burst:
        window = cfg.high_freq_burst_window_seconds
        duration = f"{window // 60:,} min" if window % 60 == 0 else f"{window:,} sec"
        notes.append(f"{peak} transfers within {duration} (limit {cfg.high_freq_burst_min_count}).")
    if rate >= cfg.high_freq_tx_per_day:
        notes.append(f"{rate:.2f} transfers per active UTC day (threshold {cfg.high_freq_tx_per_day:g}).")
    detail = " ".join(notes) or "Neither frequency threshold was reached."
    if notes:
        signals.append(
            Signal(
                id="S1",
                rule="frequency",
                title="Transfer burst" if burst else "Frequent activity",
                detail=detail,
                followup="Check whether the timing matches a scheduled batch.",
                tx_ids=list(range(start + 1, end + 1)) if burst else list(range(1, len(rows) + 1)),
            )
        )
    return days, peak, detail


def _asset_flow(
    wallet: str, token: str, group: list[tuple[int, Transaction]], cfg: Settings, signals: list[Signal]
) -> tuple[AssetFlow, int]:
    incoming = outgoing = Decimal(0)
    recipients: dict[str, Decimal] = defaultdict(Decimal)
    sent = 0
    for _, tx in group:
        if tx.from_address == wallet:
            outgoing += tx.amount
            recipients[tx.to_address] += tx.amount
            sent += 1
        else:
            incoming += tx.amount

    # Cross-multiply before comparison, so repeating decimal means cannot move a boundary.
    scaled_total = (incoming + outgoing) * Decimal(str(cfg.large_tx_multiplier))
    large = [i for i, tx in group if tx.amount * len(group) >= scaled_total]
    if large:
        signals.append(
            Signal(
                id=f"S{len(signals) + 1}",
                rule="large_transfer",
                title=f"Large {token} transfer",
                detail=f"{len(large)} of {len(group)} {token} transfers reached at least "
                f"{cfg.large_tx_multiplier:g}× the asset mean.",
                followup="Verify the origin and destination of the largest transfers.",
                tx_ids=large,
            )
        )
    if sent >= cfg.concentration_min_transfers:
        peer = max(recipients, key=recipients.get)
        if recipients[peer] >= outgoing * Decimal(str(cfg.concentration_ratio)):
            signals.append(
                Signal(
                    id=f"S{len(signals) + 1}",
                    rule="concentration",
                    title=f"Concentrated {token} outflow",
                    detail=f"One recipient accounts for {recipients[peer] / outgoing:.1%} of {token} "
                    f"outflow across {sent} outgoing transfers (threshold {cfg.concentration_ratio:.0%}).",
                    followup="Check whether the recipient is a known settlement address.",
                    tx_ids=[i for i, tx in group if tx.to_address == peer],
                )
            )
    return AssetFlow(
        token=token,
        count=len(group),
        incoming=incoming,
        outgoing=outgoing,
        net=incoming - outgoing,
        large_threshold=scaled_total / len(group),
    ), len(large)


def analyze_rows(
    wallet: str, rows: list[Transaction], cfg: Settings
) -> tuple[ExtractedFeatures, list[Signal]]:
    """Consume chronological, positive, external transfers only. IDs match response positions."""
    signals: list[Signal] = []
    days, peak, notes = _frequency(rows, cfg, signals)
    frequency = bool(signals)
    groups = defaultdict(list)
    peers = set()
    for i, tx in enumerate(rows, 1):
        groups[tx.token].append((i, tx))
        peers.add(tx.to_address if tx.from_address == wallet else tx.from_address)

    flows = []
    large_count = 0
    # 38 digit inputs, at most 5000 rows, and a bounded multiplier.
    with localcontext() as context:
        context.prec = 80
        for token, group in sorted(groups.items()):
            flow, count = _asset_flow(wallet, token, group, cfg, signals)
            flows.append(flow)
            large_count += count

    single = flows[0] if len(flows) == 1 else None
    omitted = None if flows else 0.0
    features = ExtractedFeatures(
        total_transactions=len(rows),
        unique_counterparty_count=len(peers),
        active_days=days,
        transactions_per_active_day=round(len(rows) / days, 4) if days else 0,
        high_frequency_flag=frequency,
        high_frequency_notes=notes,
        peak_window_count=peak,
        by_asset=flows,
        large_transaction_count=large_count,
        total_amount_out=float(single.outgoing) if single else omitted,
        total_amount_in=float(single.incoming) if single else omitted,
        net_flow=float(single.net) if single else omitted,
        average_transaction_amount=float((single.incoming + single.outgoing) / single.count)
        if single
        else omitted,
        large_transaction_threshold=float(single.large_threshold) if single else omitted,
    )
    return features, signals


def extract_features(
    wallet_address: str, transactions: list[Transaction], settings: Settings | None = None
) -> ExtractedFeatures:
    wallet = wallet_address.strip().lower()
    return analyze_rows(wallet, related_rows(wallet, transactions), settings or get_settings())[0]
