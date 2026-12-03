# ADR-002: Atomic DvP Settlement with `remaining_accounts` Forwarding & RPC Failover Classification

- **Status:** Accepted
- **Scope:** Multi-Leg Settlement Engine & Off-Chain RPC Orchestration

---

## Context

Executing an institutional **Delivery-vs-Payment (DvP)** swap on Solana requires settling two legs atomically within one transaction:
- **Asset leg:** An SPL Token-2022 asset governed by a Transfer Hook (`ADR-001`).
- **Payment leg:** A settlement stablecoin (either legacy SPL Token or Token-2022).

Two distinct failure modes emerge in production:
1. **CPI Account Blindness:** When a DvP escrow program executes a Cross-Program Invocation (CPI) to `spl_token_2022::instruction::transfer_checked`, the Token-2022 runtime will fail unless *all* extra account metas required by the Transfer Hook are explicitly forwarded into the CPI `AccountInfo` slice.
2. **Retry Amplification on Deterministic Errors:** Naïve RPC failover clients treat every transaction error identically—retrying deterministic on-chain compliance rejections (e.g., `JurisdictionBlocked`, `LockupActive`, `InsufficientFunds`) across backup RPC nodes, amplifying latency and exhausting rate-limit quotas.

---

## Decision

### 1. Dynamic `remaining_accounts` Forwarding in DvP CPI
- Design the `execute_atomic_dvp` instruction to accept trailing `ctx.remaining_accounts` and forward them intact to the asset leg's `transfer_checked` CPI invocation.
- Validate canonical PDA ownership and writable/signer privileges inside the hook and DvP boundary rather than trusting arbitrary ordering from callers.
- Support dual payment token program routing (legacy SPL Token and SPL Token-2022) cleanly without hardcoding a single token program ID.

### 2. Deterministic vs. Transient RPC Error Classification
In the off-chain redundant RPC client, partition failures strictly before triggering node failover or exponential backoff:

| Error Class | Examples | Failover / Retry Behavior |
|---|---|---|
| **Deterministic On-Chain Rejection** | `InstructionError::Custom(_)`, compliance hook failure, signature verification error, insufficient funds, simulation revert | **Immediate Abort.** Never retry or rotate RPC nodes; surface structured domain error to caller. |
| **Transient Transport / Node Fault** | HTTP `429`, `502`/`503`/`504`, connection timeout, stale blockhash before expiry, node behind tip | **Bounded Failover.** Rotate to next healthy RPC endpoint with jittered backoff. |

### 3. Settlement Finality & Priority Fee Floor
- Enforce a dynamic priority fee estimator (e.g., `p75` of recent local fee markets) paired with a minimum micro-lamports-per-CU floor so time-sensitive DvP legs do not stall during congestion.
- Require **`Finalized`** commitment verification (never `Processed` or unconfirmed optimistic state) before transitioning off-ramp or custodial ledger payouts.

---

## Consequences

- **Positive:** Zero partial-fill states between asset delivery and cash settlement; elimination of wasted RPC retries on policy rejections; safe handling of Token-2022 hooks inside escrow/DvP CPIs.
- **Negative:** Transaction builders must resolve `ExtraAccountMetaList` ahead of DvP submission and budget packet bytes carefully when combining DvP + hook accounts.
