# ADR-003: Record-Date Anti-Double-Claim Protection in Pull-Claim Yield Distributions

- **Status:** Accepted
- **Scope:** Yield Escrow & Dividend Distribution State Machine

---

## Context

In on-chain yield or coupon distributions (e.g., pro-rata or Merkle pull-claim pools), a classic adversarial exploit is the **Transfer-and-Reclaim (Double-Claim) Attack**:

1. A distribution round opens for snapshot/record date $T_{\text{record}}$ with total claimable yield $Y$.
2. Attacker `Wallet A` holds $N$ asset tokens at $T_{\text{record}}$ and calls `claim_dividend()`, receiving its pro-rata share.
3. `Wallet A` immediately transfers the same $N$ tokens to `Wallet B` (controlled by the same entity) in a subsequent block.
4. If the distribution program only checks *current* token balance at claim time—or fails to bind eligibility to a pre-record transfer timestamp—`Wallet B` calls `claim_dividend()` against the same round and drains yield intended for legitimate holders.

---

## Decision

Combine **transfer-hook timestamping**, **per-round claim receipts**, and **fixed-point checked arithmetic**:

1. **Hook-Maintained `last_transfer_at` State:**
   Every compliant transfer executed through the asset's Transfer Hook updates an on-chain timestamp marker (`last_transfer_at`) on the recipient's holder/eligibility record.
2. **Record-Date Eligibility Invariant (`eligible_for_record_date`):**
   Each yield distribution round records an immutable `record_date` timestamp upon initialization. During `claim_dividend()`, the program enforces:
   $$\text{last\_transfer\_at}(\text{claimant}) \le \text{record\_date}$$
   Any tokens acquired *after* the snapshot cutoff cannot be used to claim from that round.
3. **Pull-Claim Receipt PDAs + Merkle Root Verification:**
   - Distributions use a pull-claim model (avoiding unbounded push-loops that hit Solana CU limits).
   - Each `(distribution_round, claimant_or_leaf)` derives a unique claim receipt PDA initialized on claim, guaranteeing at-most-once execution per eligible snapshot position.
   - Support both SPL Legacy and SPL Token-2022 settlement mints (e.g., USDC) via checked `u128` intermediate math narrowed safely with `u64::try_from`, eliminating truncation/overflow bugs.

---

## State Invariants

- **Invariant 1 (No Post-Snapshot Dilution/Double-Claim):** Moving tokens after `record_date` advances `last_transfer_at`, making the receiver ineligible for the active distribution epoch.
- **Invariant 2 (At-Most-Once Claim):** Claim receipt PDA creation is atomic with payout transfer; a second invocation for the same position fails deterministically at account initialization.
- **Invariant 3 (Precision Safety):** Platform fee deductions and pro-rata share calculations use checked integer arithmetic (`u128` multiply-then-divide) with explicit `u64::try_from` bounds checks—never floating point.
