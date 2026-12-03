# Threat Model — Kinetic Compliance & Atomic DvP on Solana VM

This document summarizes key adversarial threat vectors against regulated asset tokenization, DvP settlement, and yield distribution on Solana, alongside the concrete architectural invariants enforced to neutralize them.

---

## Threat Matrix

| ID | Threat Vector | Attack Mechanism | Enforced Invariant / Mitigation |
|---|---|---|---|
| **T-01** | **Dividend Transfer-and-Reclaim** | Holder claims yield for round $R$, immediately transfers tokens to a sybil wallet, and claims again from the same pool. | **Record-date gating (`ADR-003`):** Transfer Hook updates `last_transfer_at`; `claim_dividend` enforces `last_transfer_at <= record_date` plus unique per-round claim receipt PDAs. |
| **T-02** | **Transfer Hook Bypass via Secondary Market** | Token holder bypasses first-party UI to trade with an unverified or sanctioned jurisdiction wallet on an external venue. | **Synchronous Token-2022 Hook (`ADR-001`):** Compliance executes inside `transfer_checked` CPI; `DefaultAccountState::Frozen` blocks unverified ATAs. |
| **T-03** | **Spoofed `remaining_accounts` in DvP CPI** | Caller supplies fake or mismatched registry/identity PDAs in `remaining_accounts` to trick an escrow CPI. | **Canonical Seed & Owner Verification:** DvP and Hook programs derive/verify PDA seeds (`ExtraAccountMetaList`) and enforce program-owner checks on all resolved accounts. |
| **T-04** | **RPC Retry Amplification / DoS** | Clients or bots flood invalid compliance transactions, causing backend orchestrators to retry across all fallback RPC providers. | **Deterministic Error Partitioning (`ADR-002`):** `InstructionError` / compliance errors abort immediately without rotating RPC nodes; only transport/429/5xx faults fail over. |
| **T-05** | **Single-Signer Multisig Governance Capture** | Compromised single key executes `PermanentDelegate` clawback or policy update on a misconfigured 1-of-N multisig. | **Minimum Multisig Threshold Verification:** On-chain/backend governance parser inspects multisig header state and rejects configurations with `threshold < 2`. |
| **T-06** | **Settlement Signature Replay (Off-Chain Bridge)** | Attacker submits an already-settled on-chain `tx_signature` to trigger duplicate fiat off-ramp or ledger credit. | **Partial Unique DB Indexes + Finalized Check:** Relational ledger enforces unique constraints on active/settled `tx_signature` entries inside `FOR UPDATE` transactions and requires `Finalized` commitment. |
| **T-07** | **Integer Overflow / Dust Rounding Exploit** | Extreme supply/yield ratios overflow `u64` share calculation or leak dust across claims. | **Checked `u128` → `u64::try_from` Arithmetic:** Intermediate share math executes in `u128` with explicit floor rounding and `try_from` bounds verification. |

---

## Trust Boundaries

1. **Untrusted Caller Boundary:** Every instruction treats transaction signers, `remaining_accounts`, and off-chain payloads as adversarial until PDA seeds, ownership, and policy invariants are verified on-chain.
2. **Oracle & Governance Boundary:** External price feeds (pull oracles) and multisig PDAs are decoded from raw on-chain account bytes and validated for owner program, freshness, and threshold invariants before consumption.
3. **Finality Boundary:** Off-chain ledger reconciliation never treats `Processed` or optimistic client-reported signatures as settled state; `Finalized` RPC confirmation is mandatory for irreversible actions.
