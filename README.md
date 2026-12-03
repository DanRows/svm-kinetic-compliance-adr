# SVM Kinetic Compliance & Atomic DvP — Architecture Decision Records

[![CI](https://github.com/DanRows/svm-kinetic-compliance-adr/actions/workflows/ci.yml/badge.svg)](https://github.com/DanRows/svm-kinetic-compliance-adr/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Clean-room Architecture Decision Records (ADRs), formal threat models, and synthetic Compute Unit (CU) / packet-size budget models for **synchronous compliance enforcement** and **atomic Delivery-vs-Payment (DvP) settlement** on the Solana Virtual Machine (SVM) using **SPL Token-2022**.

> **Clean-Room Notice:** This repository contains conceptual specifications, design trade-offs, and synthetic cost models extracted from real-world institutional RWA architecture work (**Fission Engine**). No production source code, program IDs, keys, or proprietary schemas are included.

---

## Architecture Overview

Regulated asset transfers cannot rely solely on off-chain allowlists or custodial wrappers without sacrificing secondary-market composability. By embedding compliance enforcement into the SPL Token-2022 transfer execution path and pairing it with atomic DvP escrow and record-date yield accounting, invariants hold across every peer-to-peer and primary settlement flow.

```mermaid
sequenceDiagram
    autonumber
    participant Client as Settlement Orchestrator
    participant DvP as Atomic DvP Program
    participant T22 as SPL Token-2022 Program
    participant Hook as Kinetic Transfer Hook
    participant Reg as Policy & Identity Registry

    Client->>DvP: execute_atomic_dvp(remaining_accounts)
    DvP->>DvP: Verify timelocks & dual-leg escrow balances
    DvP->>T22: CPI transfer_checked + forwarded remaining_accounts
    T22->>Hook: Resolve ExtraAccountMetaList & invoke execute()
    Hook->>Reg: Validate sender/receiver tier, jurisdiction, lockup & cap
    alt Policy Violated
        Hook-->>T22: Deterministic Program Error
        T22-->>DvP: Abort CPI
        DvP-->>Client: Roll back entire DvP transaction atomically
    else Compliant
        Hook-->>T22: Ok(())
        T22-->>DvP: Asset leg settled
        DvP->>T22: CPI payment leg (stablecoin)
        DvP-->>Client: Atomic DvP finalized
    end
```

---

## Contents

### Architecture Decision Records (`adrs/`)
- [`ADR-001`](adrs/ADR-001-spl-token-2022-transfer-hooks.md) — **Synchronous Kinetic Compliance via SPL Token-2022 Transfer Hooks** (`ExtraAccountMetaList`, `PermanentDelegate`, `DefaultAccountState::Frozen`).
- [`ADR-002`](adrs/ADR-002-atomic-dvp-remaining-accounts.md) — **Atomic DvP Settlement with Dynamic `remaining_accounts` Forwarding & RPC Failover Classification**.
- [`ADR-003`](adrs/ADR-003-record-date-dividend-protection.md) — **Record-Date Anti-Double-Claim Protection in Pull-Claim Yield Distributions**.

### Security & Cost Modeling
- [`THREAT_MODEL.md`](THREAT_MODEL.md) — Adversarial attack vectors and formal on-chain/off-chain invariants.
- [`cu-budget-model/`](cu-budget-model/README.md) — Synthetic Solana transaction byte-size (1,232-byte MTU ceiling) and Compute Unit budget estimator.

---

## Quick Verification (Synthetic CU & Packet Model)

Requires Python 3.9+ (standard library only, zero external dependencies):

```bash
python3 cu-budget-model/cu_estimator.py
```

---

## License

MIT — see [`LICENSE`](LICENSE).
