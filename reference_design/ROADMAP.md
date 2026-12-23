# Reference implementation roadmap

| Milestone | Deliverable | Exit evidence |
|---|---|---|
| M0 | Python transaction model, directory, credits, reset epochs, address aperture and performance estimator | Deterministic unit tests pass; limitations documented |
| M1 | Parameterized SystemVerilog ready/valid endpoint, bounded transaction-slot/credit table, epoch-qualified completions, assertions and directed testbench | Lint clean; simulator-backed reset/backpressure/stale-completion tests; assertions exercised |
| M2 | Concurrent directory protocol and coherent fabric model | Randomized concurrency, ordering and deadlock properties |
| M3 | Firmware manifest, boot/recovery state machine and Linux mock driver contract | Schema validation and error-path tests |
| M4 | Performance/fault campaign and evidence bundle | Reproducible seeds, machine-readable results and release checklist |

## Non-goals

This project does not recreate licensed UCIe/CXL/JEDEC/IEEE specifications, analog PHYs, proprietary register maps, commercial package models or a production Linux driver for nonexistent hardware. It is a learning and cross-layer contract-validation platform with explicit assumptions.


## M1 contract and assumptions

- One request handshake allocates one transaction slot and consumes one credit.
- A completion returns a slot only if its ID is in range, currently allocated,
  and its epoch matches both the stored slot epoch and current link epoch.
- Stale/unknown completions are reported and do not alter the outstanding count.
- Reset clears all local slots. The integrating reset controller owns epoch
  advancement; a real link must coordinate generation changes across both ends.
- This block does not buffer payloads, serialize flits, arbitrate multiple
  requesters, implement retry/replay, or define protocol-level ordering.
- The directed testbench is included, but simulator execution remains an exit
  criterion and must be reported separately from source-level checks.
