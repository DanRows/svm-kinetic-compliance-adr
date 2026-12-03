#!/usr/bin/env python3
"""
Clean-room synthetic Solana transaction byte-size and Compute Unit (CU) budget model.

Models legacy vs. versioned (v0 + ALT) packet headroom against Solana's 1,232-byte
raw transaction limit and estimates CU budgets for SPL Token-2022 Transfer Hooks
and Atomic DvP settlement flows.
"""

from dataclasses import dataclass
from typing import List


SOLANA_MAX_TX_BYTES = 1232
SOLANA_DEFAULT_CU_LIMIT = 200_000
SOLANA_MAX_CU_LIMIT = 1_400_000

SIGNATURE_BYTES = 64
HEADER_BYTES = 3
BLOCKHASH_BYTES = 32
PUBKEY_BYTES = 32


@dataclass(frozen=True)
class FlowProfile:
    name: str
    signatures: int
    static_accounts: int
    alt_accounts: int
    alt_tables: int
    instruction_count: int
    total_ix_data_bytes: int
    estimated_cu: int


def estimate_legacy_or_v0_bytes(profile: FlowProfile) -> int:
    """Approximate serialized Solana transaction size in bytes (compact-u16 ~1-2 bytes)."""
    sig_section = 1 + (profile.signatures * SIGNATURE_BYTES)
    account_keys_section = 1 + (profile.static_accounts * PUBKEY_BYTES)
    # Per instruction: program_id_idx (1) + acct_len (1) + acct_idxs + data_len (1..2) + data
    avg_accts_per_ix = max(2, (profile.static_accounts + profile.alt_accounts) // max(1, profile.instruction_count))
    ix_section = 1 + profile.instruction_count * (3 + avg_accts_per_ix) + profile.total_ix_data_bytes
    alt_section = 0
    if profile.alt_tables > 0:
        # v0 prefix (1) + table count (1) + per-table (32-byte key + 2 compact vecs)
        alt_section = 2 + profile.alt_tables * 36 + profile.alt_accounts
    return sig_section + HEADER_BYTES + account_keys_section + BLOCKHASH_BYTES + ix_section + alt_section


def build_synthetic_profiles() -> List[FlowProfile]:
    return [
        FlowProfile(
            name="1. Baseline SPL Token-2022 transfer_checked",
            signatures=1,
            static_accounts=5,
            alt_accounts=0,
            alt_tables=0,
            instruction_count=2,  # ComputeBudget + transfer_checked
            total_ix_data_bytes=21,
            estimated_cu=12_500,
        ),
        FlowProfile(
            name="2. Token-2022 + Kinetic Transfer Hook (Legacy Tx)",
            signatures=1,
            static_accounts=11,  # + hook program, ExtraAccountMetaList, policy, sender/receiver IDs
            alt_accounts=0,
            alt_tables=0,
            instruction_count=3,  # SetCUPrice + SetCULimit + transfer_checked (hook via CPI)
            total_ix_data_bytes=34,
            estimated_cu=58_000,
        ),
        FlowProfile(
            name="3. Atomic DvP + Hook + Dual Leg (Legacy Tx - Tight MTU)",
            signatures=2,
            static_accounts=19,  # escrow, asset & payment mints/ATAs, hook + extra metas, sysvars
            alt_accounts=0,
            alt_tables=0,
            instruction_count=3,
            total_ix_data_bytes=72,
            estimated_cu=138_000,
        ),
        FlowProfile(
            name="4. Atomic DvP + Hook + Dual Leg (v0 + 1 ALT)",
            signatures=2,
            static_accounts=8,   # signers & writable hot accounts
            alt_accounts=11,     # readonly programs, mints, ExtraAccountMetaList, policy PDAs
            alt_tables=1,
            instruction_count=3,
            total_ix_data_bytes=72,
            estimated_cu=140_000,
        ),
        FlowProfile(
            name="5. Record-Date Merkle Pull-Claim Yield (v0)",
            signatures=1,
            static_accounts=9,
            alt_accounts=4,
            alt_tables=1,
            instruction_count=3,
            total_ix_data_bytes=296,  # includes 8-node SHA-256 Merkle proof (256B) + round params
            estimated_cu=74_000,
        ),
    ]


def run_report() -> None:
    profiles = build_synthetic_profiles()

    print("| Flow Profile | Est. Tx Bytes | MTU Headroom (1232B) | Est. CU | % of 200k Default |")
    print("|---|---:|---:|---:|---:|")

    results = {}
    for p in profiles:
        tx_bytes = estimate_legacy_or_v0_bytes(p)
        headroom = SOLANA_MAX_TX_BYTES - tx_bytes
        cu_pct = (p.estimated_cu / SOLANA_DEFAULT_CU_LIMIT) * 100.0
        results[p.name] = (tx_bytes, headroom, p.estimated_cu)
        status = "OK" if headroom >= 0 else "EXCEEDS MTU"
        print(
            f"| {p.name} | {tx_bytes} B | {headroom:+d} B ({status}) | "
            f"{p.estimated_cu:,} | {cu_pct:.1f}% |"
        )

    # Self-checks verifying architectural conclusions hold
    legacy_dvp_bytes, _, _ = results["3. Atomic DvP + Hook + Dual Leg (Legacy Tx - Tight MTU)"]
    v0_dvp_bytes, v0_headroom, _ = results["4. Atomic DvP + Hook + Dual Leg (v0 + 1 ALT)"]
    assert v0_dvp_bytes < legacy_dvp_bytes, "v0 + ALT must reduce packet size vs legacy DvP"
    assert v0_headroom > 200, "v0 + ALT DvP must preserve comfortable MTU headroom"
    assert all(cu < SOLANA_DEFAULT_CU_LIMIT for _, _, cu in results.values()), (
        "All modeled single-settlement flows should fit within default 200k CU budget"
    )
    print("\nAll synthetic budget assertions passed.")


if __name__ == "__main__":
    run_report()
