# ADR-001: Synchronous Kinetic Compliance via SPL Token-2022 Transfer Hooks

- **Status:** Accepted
- **Scope:** On-Chain Asset Compliance (Solana VM / SPL Token-2022)

---

## Context

Institutional Real-World Asset (RWA) tokenization requires strict transfer-level compliance invariants:
1. Both sender and receiver must hold valid, non-revoked identity/KYC attestations.
2. Jurisdiction policies (ISO-2 allowlists/denylists) must hold on *every* secondary transfer, not only at primary issuance.
3. Asset-specific constraints—such as lockup windows, freeze flags, and per-wallet concentration caps—must be enforced deterministically regardless of which wallet, DEX, or aggregator constructs the transaction.

Historically, two alternatives fail under adversarial or composable conditions:
- **Off-chain API allowlists:** Enforceable only on first-party UIs; bypassed immediately once a token enters self-custody or third-party venues.
- **Custodial / centralized wrapper programs:** Break SPL composability, prevent standard wallet visibility, and introduce single-custodian operational bottlenecks.

---

## Decision

Adopt **SPL Token-2022** with native compliance extensions and a dedicated **Kinetic Transfer Hook** program:

1. **Transfer Hook Extension:** Every mint delegates transfer authorization to a compliance hook program executed synchronously via CPI by the Token-2022 program on every `transfer` / `transfer_checked`.
2. **`ExtraAccountMetaList` PDA:** Store deterministic account resolution metadata per mint so standard wallets and aggregators can automatically discover and pass the required registry, identity, and policy PDAs without custom client SDKs.
3. **`DefaultAccountState::Frozen`:** Initialize new Associated Token Accounts (ATAs) in a frozen state until identity onboarding verifies compliance, preventing unverified accounts from silently holding regulated balances before thaw.
4. **`PermanentDelegate`:** Assign a governance/custodian multisig PDA as permanent delegate strictly for court-ordered clawbacks, emergency freezes, or regulatory recovery workflows, subject to multisig threshold invariants (`threshold >= 2`).

---

## Architectural Invariants

- **Atomicity:** Any compliance failure inside the transfer hook aborts the outer Token-2022 instruction and rolls back the entire transaction.
- **Deterministic Account Resolution:** `ExtraAccountMetaList` seed derivations must remain deterministic across all callers (direct wallets, DvP escrow, and Solana Actions/Blinks).
- **Composable Standard Surface:** Third-party SPL Token-2022 tooling can simulate and execute transfers without understanding internal registry business logic, provided extra metas are resolved.

---

## Trade-offs & Mitigations

| Trade-off | Impact | Mitigation |
|---|---|---|
| **Higher Compute Unit (CU) footprint** | Every transfer pays an additional CPI + PDA deserialization cost. | Keep hook instruction state minimal; avoid dynamic heap allocations and unbounded loops; model CU budgets explicitly (see `cu-budget-model/`). |
| **Transaction packet size (1,232-byte limit)** | Passing extra account keys for both asset policy and dual-party identity PDAs consumes legacy tx space. | Prefer Address Lookup Tables (ALTs) / versioned transactions when composing multi-leg DvP swaps; keep hook account count minimal. |
| **Wallet ecosystem readiness** | Older SPL-Token (legacy) wallets ignore Token-2022 extra metas. | Expose explicit pre-flight simulation and Solana Actions/Blinks endpoints that construct compliant versioned transactions cleanly. |
