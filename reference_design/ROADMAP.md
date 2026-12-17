# Reference implementation roadmap

| Milestone | Deliverable | Exit evidence |
|---|---|---|
| M0 | Python transaction model, directory, credits, reset epochs, address aperture and performance estimator | Deterministic unit tests pass; limitations documented |
| M1 | SystemVerilog credit/ready-valid endpoint, bounded outstanding table, assertions and testbench | Lint clean; reset/backpressure tests; assertions exercised |
| M2 | Concurrent directory protocol and coherent fabric model | Randomized concurrency, ordering and deadlock properties |
| M3 | Firmware manifest, boot/recovery state machine and Linux mock driver contract | Schema validation and error-path tests |
| M4 | Performance/fault campaign and evidence bundle | Reproducible seeds, machine-readable results and release checklist |

## Non-goals

This project does not recreate licensed UCIe/CXL/JEDEC/IEEE specifications, analog PHYs, proprietary register maps, commercial package models or a production Linux driver for nonexistent hardware. It is a learning and cross-layer contract-validation platform with explicit assumptions.
