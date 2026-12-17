# Executable Multi-Die SoC Reference Model — Milestone M0

This project turns Session 50 into runnable engineering artifacts. M0 is a small transaction-level architectural model, not a cycle-accurate SoC and not an implementation of licensed UCIe, CXL, CHI, HBM, PCIe or PHY specifications.

## Run

Requires Python 3.10+ and no third-party packages:

    python3 -m unittest reference_design.test_model -v
    python3 reference_design/perf_model.py

## Included behavior

- Four logical dies: IO, compute0, compute1 and memory.
- Bounded-credit request links with backpressure and transaction IDs.
- A write-through directory abstraction with shared reads and exclusive writes.
- Per-die reset epochs that reject stale completions.
- HBM aperture and cache-line boundary checks.
- Assumption-driven bandwidth-delay/outstanding-transaction calculator.

## Architecture boundary

    IO die ------ abstract credits + epoch ------> Memory/directory model
    Compute0 ---- abstract credits + epoch ------> Memory/directory model
    Compute1 ---- abstract credits + epoch ------> Memory/directory model
    Compute0 <--------- directory model ---------> Compute1

The model serializes each completion. It does not model races, transient coherence states, protocol flits, CDC, power intent, security authentication, real HBM timing or link training. These are future milestones, not implicit claims of support. The write-through backing store is an intentional teaching simplification; it is not a cache implementation.

## Milestones

- **M0 (this commit):** executable transaction, directory, credit, reset-epoch and performance contracts with deterministic tests.
- **M1:** synthesizable SystemVerilog ready/valid + credit transport endpoint, bounded outstanding table, assertions and simulator-backed testbench.
- **M2:** concurrent multi-agent directory protocol, explicit transient states, request/snoop/response channels, ordering and deadlock verification.
- **M3:** machine-readable firmware manifest, boot/recovery state machine, capability discovery and Linux-facing mock driver contract.
- **M4:** workload/performance model, fault injection, reproducible traces and release evidence bundle.

## Toolchain direction

Keep the architectural model dependency-free Python. For M1, use Verilator for SystemVerilog lint/simulation and cocotb for Python stimulus and scoreboarding; commercial simulator hooks remain optional. No CI workflow is enabled by M0.

## Evidence discipline

Every modeled behavior is an engineering abstraction. Protocol compliance requires separate specification-level review. Register addresses, PHY timings and vendor-specific behavior must come from a named public manual or a supplied implementation contract. See [the milestone roadmap](ROADMAP.md).
