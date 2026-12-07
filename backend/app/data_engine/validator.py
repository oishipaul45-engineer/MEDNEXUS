"""Scientific validation suite for MEDNEXUS synthetic supply-chain datasets."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from app.db.connection import db_session


@dataclass(frozen=True)
class ValidationReport:
    """Measured scientific validation results from SQLite inspection."""

    passed: bool
    referential_integrity_violations: int
    conservation_equation_violations: int
    day_continuity_violations: int
    negative_stock_violations: int
    expiry_chronology_violations: int
    demand_consumption_violations: int
    causal_leakage_violations: int
    ledger_reconciliation_violations: int
    total_daily_records: int
    total_batches: int
    total_movements: int
    notes: tuple[str, ...]


def compute_causal_features_at_day(
    conn: sqlite3.Connection,
    facility_id: str,
    medicine_id: str,
    day_index: int,
) -> dict[str, float | int]:
    """Extract strictly causal features for (facility, medicine, day_index) using ONLY records <= day_index."""
    rows = conn.execute(
        """
        SELECT day_index, demand_qty, fulfilled_demand_qty, unmet_demand_qty,
               closing_qty, near_expiry_qty, active_batch_count
        FROM daily_demand_inventory
        WHERE facility_id = ? AND medicine_id = ? AND day_index <= ?
        ORDER BY day_index ASC
        """,
        (facility_id, medicine_id, day_index),
    ).fetchall()

    if not rows:
        raise ValueError(f"No causal records found for ({facility_id}, {medicine_id}) up to day {day_index}")

    last = rows[-1]
    if int(last["day_index"]) != day_index:
        raise ValueError(f"Target day_index {day_index} not found for ({facility_id}, {medicine_id})")

    w7 = rows[-7:]
    w14 = rows[-14:]
    return {
        "day_index": day_index,
        "demand_t": int(last["demand_qty"]),
        "closing_qty_t": int(last["closing_qty"]),
        "near_expiry_qty_t": int(last["near_expiry_qty"]),
        "active_batch_count_t": int(last["active_batch_count"]),
        "trailing_7d_demand_mean": round(sum(int(r["demand_qty"]) for r in w7) / len(w7), 6),
        "trailing_14d_demand_mean": round(sum(int(r["demand_qty"]) for r in w14) / len(w14), 6),
        "trailing_14d_unmet_sum": sum(int(r["unmet_demand_qty"]) for r in w14),
    }


def validate_database(db_path: Path | None = None) -> ValidationReport:
    """Run all scientific integrity, conservation, chronology, ledger, and causality checks on SQLite."""
    notes: list[str] = []

    with db_session(db_path, read_only=True) as conn:
        # 1. Referential integrity
        fk_errors = conn.execute("PRAGMA foreign_key_check;").fetchall()
        fk_violations = len(fk_errors)

        # 2. Inventory conservation per row
        cons_violations = int(
            conn.execute(
                """
                SELECT COUNT(*) FROM daily_demand_inventory
                WHERE (opening_qty + receipts_qty - fulfilled_demand_qty - expired_qty - outgoing_transfers_qty) != closing_qty
                   OR receipts_qty != (supplier_receipts_qty + incoming_transfers_qty)
                """
            ).fetchone()[0]
        )

        # 3. Inter-day continuity: day[t].closing_qty == day[t+1].opening_qty for every (facility, medicine)
        continuity_violations = int(
            conn.execute(
                """
                WITH ordered AS (
                    SELECT
                        facility_id,
                        medicine_id,
                        day_index,
                        opening_qty,
                        LAG(closing_qty) OVER (
                            PARTITION BY facility_id, medicine_id ORDER BY day_index
                        ) AS prev_closing
                    FROM daily_demand_inventory
                )
                SELECT COUNT(*) FROM ordered
                WHERE prev_closing IS NOT NULL AND opening_qty != prev_closing
                """
            ).fetchone()[0]
        )

        # 4. Non-negative stock & quantities
        neg_batches = int(
            conn.execute(
                """
                SELECT COUNT(*) FROM inventory_batches
                WHERE initial_qty < 0 OR available_qty < 0 OR reserved_qty < 0
                """
            ).fetchone()[0]
        )
        neg_daily = int(
            conn.execute(
                """
                SELECT COUNT(*) FROM daily_demand_inventory
                WHERE opening_qty < 0 OR supplier_receipts_qty < 0 OR incoming_transfers_qty < 0
                   OR receipts_qty < 0 OR demand_qty < 0 OR fulfilled_demand_qty < 0
                   OR unmet_demand_qty < 0 OR expired_qty < 0 OR outgoing_transfers_qty < 0
                   OR closing_qty < 0 OR near_expiry_qty < 0
                """
            ).fetchone()[0]
        )
        neg_violations = neg_batches + neg_daily

        # 5. Expiry chronology & depleted/expired invariant
        exp_violations = int(
            conn.execute(
                """
                SELECT COUNT(*) FROM inventory_batches
                WHERE manufacturing_date >= expiry_date
                   OR received_date < manufacturing_date
                   OR (status = 'expired' AND (available_qty != 0 OR reserved_qty != 0))
                   OR (status = 'depleted' AND (available_qty != 0 OR reserved_qty != 0))
                """
            ).fetchone()[0]
        )

        # 6. Historical demand vs actual consumption bounds
        dem_violations = int(
            conn.execute(
                """
                SELECT COUNT(*) FROM daily_demand_inventory
                WHERE fulfilled_demand_qty > demand_qty
                   OR (fulfilled_demand_qty + unmet_demand_qty) != demand_qty
                   OR fulfilled_demand_qty > (opening_qty + receipts_qty)
                """
            ).fetchone()[0]
        )

        # 7. Causal feature sanity (SQLite daily near_expiry_qty <= closing_qty, non-leaky bound)
        causal_violations = int(
            conn.execute(
                """
                SELECT COUNT(*) FROM daily_demand_inventory
                WHERE near_expiry_qty > closing_qty
                """
            ).fetchone()[0]
        )

        # 8. Batch-to-movement ledger & final-day closing reconciliation
        batch_ledger_mismatches = int(
            conn.execute(
                """
                WITH mov_agg AS (
                    SELECT batch_id, COALESCE(SUM(quantity_delta), 0) AS net_delta
                    FROM stock_movements
                    GROUP BY batch_id
                )
                SELECT COUNT(*)
                FROM inventory_batches b
                LEFT JOIN mov_agg m ON b.batch_id = m.batch_id
                WHERE (b.available_qty + b.reserved_qty) != COALESCE(m.net_delta, 0)
                """
            ).fetchone()[0]
        )
        final_day_row = conn.execute("SELECT MAX(day_index) AS max_day FROM daily_demand_inventory").fetchone()
        max_day = final_day_row["max_day"] if final_day_row is not None else None
        final_day_mismatches = 0
        if max_day is not None:
            final_day_mismatches = int(
                conn.execute(
                    """
                    WITH batch_tot AS (
                        SELECT facility_id, medicine_id, COALESCE(SUM(available_qty + reserved_qty), 0) AS on_hand
                        FROM inventory_batches
                        GROUP BY facility_id, medicine_id
                    )
                    SELECT COUNT(*)
                    FROM daily_demand_inventory d
                    LEFT JOIN batch_tot b
                      ON d.facility_id = b.facility_id AND d.medicine_id = b.medicine_id
                    WHERE d.day_index = ?
                      AND d.closing_qty != COALESCE(b.on_hand, 0)
                    """,
                    (int(max_day),),
                ).fetchone()[0]
            )
        ledger_violations = batch_ledger_mismatches + final_day_mismatches

        total_daily = int(conn.execute("SELECT COUNT(*) FROM daily_demand_inventory").fetchone()[0])
        total_batches = int(conn.execute("SELECT COUNT(*) FROM inventory_batches").fetchone()[0])
        total_movements = int(conn.execute("SELECT COUNT(*) FROM stock_movements").fetchone()[0])

        if total_daily == 0:
            notes.append("Database has 0 daily_demand_inventory rows.")

    passed = (
        fk_violations == 0
        and cons_violations == 0
        and continuity_violations == 0
        and neg_violations == 0
        and exp_violations == 0
        and dem_violations == 0
        and causal_violations == 0
        and ledger_violations == 0
        and total_daily > 0
    )

    return ValidationReport(
        passed=passed,
        referential_integrity_violations=fk_violations,
        conservation_equation_violations=cons_violations,
        day_continuity_violations=continuity_violations,
        negative_stock_violations=neg_violations,
        expiry_chronology_violations=exp_violations,
        demand_consumption_violations=dem_violations,
        causal_leakage_violations=causal_violations,
        ledger_reconciliation_violations=ledger_violations,
        total_daily_records=total_daily,
        total_batches=total_batches,
        total_movements=total_movements,
        notes=tuple(notes),
    )
