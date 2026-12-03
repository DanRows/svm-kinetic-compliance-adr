# Synthetic Compute Unit & Transaction Packet Budget Model

A self-contained, clean-room Python 3 model for estimating Solana transaction packet byte budgets (against the **1,232-byte IPv6 MTU ceiling**) and synthetic **Compute Unit (CU)** footprints across:

1. **Baseline SPL Token-2022 `transfer_checked`**
2. **Kinetic Transfer Hook (`ExtraAccountMetaList` + identity/policy PDAs)**
3. **Atomic DvP Settlement (escrow + asset leg CPI + hook + payment leg)**

> **Disclaimer:** CU figures and instruction data sizes in this script are **synthetic engineering budget estimates** for capacity planning and architectural comparison, not measurements dumped from private production programs.

## Run

```bash
python3 cu_estimator.py
```

Zero external packages required (Python 3 standard library only).
