# Session 47 — Advanced DFT and Manufacturing Test: Scan, ATPG, MBIST, 3D Test and Yield Learning

**Track:** Phase II — Advanced SoC Architecture and Emerging Silicon Technologies  
**Duration:** 60 minutes  
**Scope:** From controllability/observability architecture through wafer sort, known-good-die, package test, failure diagnosis and production yield learning.

> Engineering lesson, not a substitute for licensed IEEE standards or commercial ATPG/MBIST manuals. Standard scope is summarized in original language. Register names and sequences below are conceptual unless explicitly attributed to a public implementation; no undocumented addresses, fuse maps or proprietary test algorithms are asserted.

## Learning objectives

By the end, you should be able to:
1. Explain why functional verification cannot replace manufacturing test, and distinguish defect screening, diagnosis, characterization and reliability stress.
2. Trace scan architecture from RTL constraints through scan replacement, chain stitching, ATPG, pattern simulation, tester application and diagnosis.
3. Compare stuck-at, transition, bridging, cell-aware, memory and interconnect test strategies.
4. Design a practical MBIST/repair lifecycle including redundancy analysis, fuse programming and repair verification.
5. Plan test access across chiplets and stacked dies using IEEE 1838 concepts without confusing test-access standards with defect models.
6. Quantify test time, pattern volume, coverage limits, yield and cost trade-offs.
7. Build safe test-mode entry/exit, clock/reset/power sequencing and secure production/test lifecycle controls.
8. Correlate pre-silicon coverage, wafer-sort bins, package failures and post-silicon telemetry into actionable yield learning.

## Prerequisites

Sessions 32 (Debug/Trace), 34 (PHY/SerDes), 36 (Verification), 37 (Post-Silicon Validation), 39 (UCIe/chiplets), 41 (HBM), 42 (advanced packaging) and 46 (silicon trust). Familiarity with scan flops, SRAM macros, timing, JTAG, reset and manufacturing flow is assumed.

## 60-minute agenda

| Time | Topic |
|---|---|
| 00–06 | Historical motivation, defect models and test economics |
| 06–15 | Scan architecture, chain planning, ATPG and pattern delivery |
| 15–24 | Memory BIST, repair, redundancy and retention |
| 24–32 | Boundary scan, IJTAG, core wrappers and 2.5D/3D test |
| 32–39 | Test clocks, reset, power, security and lifecycle |
| 39–47 | Coverage, test-time, yield and cost calculations |
| 47–55 | Verification, silicon diagnosis and yield learning |
| 55–60 | Labs, review checklist and interview checkpoints |

## 1. Why DFT exists: the manufacturing observability gap

A functional design can be logically correct and still fail because manufacturing creates opens, shorts, resistive defects, transistor parameter shifts, via defects, marginal timing paths or memory-cell faults. Simulation explores modeled behavior; manufacturing test applies controlled stimuli to physical parts and observes responses. Test must make internal faults observable at accessible pins or embedded instruments.

Keep four goals distinct:

- **Detection/screening:** decide whether a part meets the outgoing quality screen.
- **Diagnosis:** narrow a failing response to a likely cell, net, macro, lane or physical region.
- **Characterization:** measure margin, frequency, voltage, temperature, retention or BER distributions.
- **Reliability qualification/stress:** assess behavior under defined stress and lifetime models; production ATPG coverage alone is not a lifetime guarantee.

A high coverage percentage is conditional on a fault model, constraints, modeled logic, X handling and test application assumptions. It is not a promise that the same percentage of all possible physical defects is detected.

## 2. Historical and design rationale — sourced history vs interpretation

### Sourced milestones

- **1980s–1990s:** scan-based internal test and boundary-scan methods matured as board complexity and inaccessible package pins made physical probing increasingly difficult. IEEE 1149.1 established a standardized Test Access Port and boundary-scan architecture; the 2013 revision is publicly catalogued by IEEE SA.
- **2005:** IEEE 1500 standardized a wrapper-based test architecture for embedded cores, supporting reuse of core-level test access in SoCs.
- **5 December 2014:** IEEE 1687-2014 was published. Its stated scope is a methodology for accessing embedded instruments through a network, often reached via TAP; it does not define what each instrument measures.
- **13 March 2020:** IEEE 1838-2019 was published. IEEE describes it as a die-centric test-access architecture for intra-die circuitry and inter-die connections, usable at pre-stack and post-stack stages.
- **15 February 2024:** IEEE SA records approval of the P1838a project addressing external interconnect testing for multi-die assemblies using boundary-scan register segments.
- **Current public implementation example:** OpenROAD documentation describes scan-flop replacement, scan-chain planning/stitching and chain optimization. Its published DFT documentation also states limitations; it is not a complete ATPG, MBIST or production test solution.

### Why these decisions matter

Boundary scan solves board-level pin access; internal scan increases sequential-state controllability/observability; core wrappers isolate reusable IP test; IJTAG makes embedded instruments manageable; 3D test access carries test data through a stack. They are complementary layers, not competing replacements.

### Engineering interpretation

As SoCs become chiplet systems, test ownership is split among die maker, stack/package assembler and system integrator. A die must expose enough test access and metadata to enable downstream test without exposing secrets or depending on another vendor's proprietary flow. Test architecture is therefore an interoperability contract as much as a DFT insertion task.

## 3. End-to-end manufacturing test flow

```mermaid
flowchart TD
  RTL[RTL and DFT constraints] --> SYN[Synthesis and scan replacement]
  SYN --> CHAIN[Chain planning and stitching]
  CHAIN --> ATPG[Fault simulation and ATPG]
  ATPG --> SIM[Gate-level pattern simulation]
  SIM --> WAFER[Wafer sort / probe]
  WAFER --> KGD[Known-good-die map]
  KGD --> ASSEMBLY[Stack or package assembly]
  ASSEMBLY --> PKG[Package test]
  PKG --> SYS[System-level test / characterization]
  WAFER --> DIAG[Diagnosis and yield learning]
  PKG --> DIAG
  DIAG --> ECO[RTL, layout, process or test improvement]
  ECO --> RTL
```

At each boundary preserve traceability: design revision, pattern-set revision, tester program, site, temperature, voltage, die coordinates, assembly genealogy, repair data and failure logs. Without this provenance, a yield shift can be misattributed to silicon when the actual change was test content or handler conditions.

## 4. Scan architecture and the scan transaction

A scan-capable sequential cell selects functional data in mission mode and scan data in test shift mode. A chain connects scan-out of one cell to scan-in of the next. Conceptual signals include:

- `scan_in[i]`, `scan_out[i]`: serial stimulus/response path.
- `scan_enable`: selects shift versus capture behavior.
- `test_mode`: selects test clocking/control behavior.
- `test_clock` or decomposed clock controls: shifts/captures under controlled timing.
- `reset`, `isolation`, `test_access_enable`: integration controls that must be explicitly constrained.

These names describe roles, not universal port names. Multi-clock, at-speed and compressed designs have more complex control.

### Basic sequence

1. Enter an authorized test mode and establish safe clocks/resets.
2. Shift a pattern into scan chains. Functional combinational logic settles between launch/capture events.
3. Apply capture pulse(s) at the intended timing relationship.
4. Shift captured responses out while shifting the next stimulus in.
5. Compare response with expected values, accounting for specified X masks and compaction behavior.
6. Exit test mode, restore mission clocks/resets and verify no functional state corruption.

```mermaid
stateDiagram-v2
  [*] --> Mission
  Mission --> Quiesce: request test entry
  Quiesce --> TestSetup: drain or isolate functional traffic
  TestSetup --> Shift: select scan path
  Shift --> Capture: load pattern and pulse capture
  Capture --> Shift: unload response / next pattern
  Shift --> TestExit: test complete or abort
  TestExit --> Restore: restore clock/reset/isolation
  Restore --> Mission: functional self-check passes
  TestExit --> SafeHold: restore failure
```

### Scan partitioning alternatives

**One large chain set:** low control overhead and simple conceptual access, but long shift time, routing congestion and broad power activity.

**Many shorter chains:** shorter shift time and better physical locality, but more tester channels, routing, wrapper/control complexity and possible pin bandwidth pressure.

**Compressed scan:** on-chip decompression/compaction reduces external tester data volume, but X sources, aliasing, diagnosis resolution and compression hardware become important. Compression ratio is not free test coverage.

Clock-domain mixing is a physical and timing decision. Chains should not casually cross unrelated clocks or power domains. Lockup elements or dedicated stitching rules may be required when scan clocks have different phases or edges; the exact strategy is library and flow dependent.

## 5. Fault models and ATPG

### Common models

- **Stuck-at:** a modeled node is permanently 0 or 1.
- **Transition delay:** a node is slow to transition in one direction; at-speed launch/capture is required.
- **Bridging/short:** two nets interact due to an unintended connection; behavior depends on electrical and logical context.
- **Cell-aware:** targets transistor-level defect behavior inside standard cells using characterized models.
- **Path delay:** tests delay along selected paths; constraints and sensitization quality strongly affect results.
- **Memory faults:** stuck-at, transition, address decoder, coupling, retention and neighborhood patterns require memory-specific algorithms.
- **Interconnect faults:** opens, shorts, lane swaps, skew and marginal links may require loopback, boundary scan, BIST or protocol-level diagnostics.

ATPG searches for assignments that activate a modeled fault and propagate its effect to an observable point. Test constraints matter: false paths, case analysis, clock definitions, reset assumptions, scan-enable behavior and X sources can change generated patterns.

Coverage should be reported with its denominator and exclusions. For example, distinguish detected faults, possibly detected faults, undetected faults, untestable faults and aborted/untargeted faults according to the tool's documented metric. Do not compare percentages from different fault universes as if they were equivalent.

### Pattern lifecycle

```text
netlist + libraries + constraints
          |
          v
fault model / fault list
          |
          v
ATPG pattern generation
          |
          v
fault simulation + coverage report
          |
          v
gate-level pattern simulation
          |
          v
tester translation / timing set
          |
          v
silicon result + diagnosis
```

Pattern format and tester timing are part of correctness. A logically valid pattern can fail if scan timing, voltage levels, strobe placement, pin mapping, chain order or test-mode entry differs from the assumptions used during generation.

## 6. Memory BIST and repair lifecycle

Large SRAM arrays are poor candidates for testing only through CPU-visible software. MBIST places test control close to the macro and runs algorithmic address/data sequences. Common algorithm families include March-style operations; exact algorithms and coverage depend on the memory compiler, defect model and safety requirements.

Conceptual MBIST interface:
- `mbist_start`, `mbist_busy`, `mbist_done`
- `mbist_fail`, failing address/data/signature where implemented
- `repair_valid`, repair-analysis request/result
- Macro-specific address, write-enable, data and mask controls

These are functional roles, not register definitions.

### Repair sequence

1. Isolate the memory from mission traffic.
2. Run MBIST under supported clock, voltage and temperature conditions.
3. Capture failing address/bit information with validity and overflow status.
4. Redundancy analysis maps eligible failures to spare rows/columns.
5. Program approved repair information into the documented nonvolatile mechanism or load volatile repair state.
6. Power-cycle/initialize according to the macro and fuse architecture.
7. Rerun MBIST and verify repaired addresses plus unaffected regions.
8. Lock or authenticate repair programming as required by lifecycle policy.

Repair capacity is finite. A memory that passes after repair is not proof that every latent weakness is gone; the test must also verify repair data integrity, spare-resource accounting and behavior under the required operating corners.

### MBIST architecture trade-offs

- **Central MBIST controller:** shared algorithm engine and lower duplicated logic; can create routing, scheduling and test-time bottlenecks.
- **Local controllers per macro/group:** parallel test and locality; more area, clocking, access and result aggregation.
- **Concurrent MBIST:** reduces test time but increases current and thermal load; simultaneous switching can cause false fails or exceed tester/package limits.
- **Staggered MBIST:** lower peak current and easier diagnosis but longer test time.

## 7. Boundary scan, IJTAG and embedded instruments

IEEE 1149.1 provides a standardized TAP/boundary-scan approach for board interconnect testing and access to test logic. IEEE 1687 describes a methodology for accessing embedded instruments through an on-chip network; the standard does not define each instrument's function. Examples of instruments include temperature sensors, voltage monitors, PLL status, link counters and trace triggers.

A robust access policy must consider:
- TAP reset and instruction state.
- Authentication/lifecycle authorization.
- Instrument selection and isolation.
- Clock-domain crossing and power-domain availability.
- Side effects of reads/writes and clear-on-read status.
- Security redaction of sensitive values.
- Safe return to mission mode after interrupted scans.

A test access network that is always available may aid diagnosis but expands the attack surface. Gate access by lifecycle, authenticated authorization and a bounded session; retain enough production observability for failure analysis without exposing secrets.

## 8. Multi-die and 3D test: connect to Sessions 39–42

IEEE 1838-2019 is die-centric: compliant die-level features combine into a stack-level architecture for transporting control/data to test intra-die logic and inter-die interconnects. Public IEEE material identifies pre-stack and post-stack use cases. The standard is test access architecture; it does not prescribe every defect model, ATPG algorithm, PHY training procedure or package process window.

A practical multi-die test plan has distinct stages:

1. **Known-good-die screening:** test each die before assembly to avoid spending package value on already-bad components.
2. **Pre-bond interface test:** verify accessible die-side I/O and test features before bonding.
3. **Partial-stack test:** test accessible vertical paths as layers are added, where process flow permits.
4. **Post-bond interconnect test:** detect opens/shorts and marginal inter-die paths.
5. **Package test:** exercise package-level power, clocks, external links and thermal behavior.
6. **System test:** validate firmware discovery, link training, coherency, memory and workload behavior.

```mermaid
flowchart TB
  EXT[ATE / board test access] --> TAP[External test access]
  TAP --> D0[Base die test access]
  D0 --> D1[Upper die test access]
  D1 --> D2[Top die test access]
  D0 -.-> I0[Intra-die scan / MBIST]
  D1 -.-> I1[Intra-die scan / MBIST]
  D2 -.-> I2[Intra-die scan / MBIST]
  D0 --> V0[Vertical link test]
  D1 --> V1[Vertical link test]
```

The diagram is conceptual, not a reproduction of the IEEE 1838 architecture diagram. Real stacks may use different test ports, wrappers and parallel/serial access configurations.

### Why known-good-die is not enough

A die can pass wafer test but fail after assembly due to bonding defects, warpage, stress, power-delivery changes, thermal gradients or inter-die signal integrity. Conversely, a marginal die can pass a narrow wafer test condition and fail under package operating conditions. Keep wafer, partial-stack, final-package and system-level evidence linked by die/package genealogy.

## 9. Test clock, reset, power and mission-mode safety

Test mode is a separate operating mode with its own sequencing requirements.

- Establish stable test clocks before enabling scan shifting.
- Avoid clock mux glitches when switching mission/test sources.
- Keep asynchronous reset assertion/release rules valid across every scan clock domain.
- Prevent powered-down domains from receiving scan clocks or unknown control values.
- Use isolation and level shifting consistently when a test path crosses power domains.
- Define whether retention state is preserved, overwritten or intentionally discarded.
- Limit simultaneous scan/MBIST activity to the allowed current envelope.
- Ensure test exit drains or aborts in-flight test transactions before functional traffic resumes.

A partial reset during scan is a high-risk corner case: chain contents, compression state, tester expectation and power-domain state may no longer agree. Define an abort-and-reinitialize sequence and test it explicitly.

## 10. Configuration and programming model — no invented addresses

Actual scan/MBIST controls are implementation-specific and may be accessed through TAP instructions, IJTAG networks, dedicated test pins, memory-mapped test controllers or secure firmware services. Use the delivered BSDL/ICL/PDL, test protocol description, macro datasheet and integration specification.

A generic orchestration sequence is:

1. Authenticate the test session and confirm lifecycle permits the requested operation.
2. Read immutable device/revision identity and test capability metadata.
3. Request quiescence; stop DMA, accelerator queues and coherent agents.
4. Select test clocks and confirm PLL/clock monitors.
5. Configure scan chain or MBIST algorithm using the approved test description.
6. Start test and poll a documented busy/done handshake with timeout.
7. Capture failure data before any clear-on-read or reset action.
8. Exit test mode, restore power/clock/isolation state and run a mission-mode smoke test.

Never assume a universal scan register map, fuse address, MBIST algorithm ID or repair encoding. For Linux, manufacturing test is generally a controlled factory/diagnostic service, not an unrestricted user-facing ioctl. Driver access must enforce permissions, serialize ownership and protect DMA/cache state.

## 11. Quantitative engineering calculations

### A. Scan shift time

Assume 1,200,000 scan bits total, 64 balanced chains, 25 MHz shift clock and 20,000 patterns. Approximate chain length is:

[
L = 1{,}200{,}000/64 = 18{,}750 	ext{bits}
]

Ignoring capture and tester overhead:

[
T approx 20{,}000 	imes 18{,}750 / 25{,}000{,}000
= 15 	ext{s}
]

This is an idealized shift-time estimate. Real time includes capture pulses, pattern setup, chain imbalance, tester protocol, power throttling, retests and test-mode transitions. Compression changes the external data requirement, not necessarily the internal shift activity.

### B. Chain count trade-off

For fixed total scan bits, doubling balanced chain count approximately halves ideal shift cycles, but increases scan I/O/decompressor requirements and routing/control overhead. If tester channels are fixed, compression or internal multiplexing may be required. Physical wire length and clock skew can make an electrically balanced chain plan superior to a mathematically equal bit count.

### C. Yield multiplication

Assume independent die yields (Y_A=0.92), (Y_B=0.95), and assembly yield (Y_{asm}=0.97):

[
Y_{module}=0.92 	imes 0.95 	imes 0.97 approx 0.848
]

So expected good-module fraction is about 84.8% under the independence assumption. Correlated process variation, repair, screening escapes and rework invalidate the simple model. Known-good-die screening reduces avoidable assembly loss but costs test time and may reject recoverable parts if limits are poorly chosen.

### D. MBIST duration

Assume a memory of 1 Mi locations, a March-like algorithm requiring 10 memory operations per location, and one operation per controller cycle at 200 MHz:

[
T = (1{,}048{,}576 	imes 10)/200{,}000{,}000
approx 52.4 	ext{ms}
]

This excludes initialization, address turnaround, repair analysis, multi-port behavior, ECC checks and test-clock constraints. Concurrent macro testing can reduce elapsed time but may increase peak current.

### E. Test data volume

Assume 20,000 patterns, 1,200,000 scan bits per pattern and one raw bit per scan bit:

[
D = 24 	imes 10^9 	ext{bits} approx 3.0 	ext{GB}
]

This is raw uncompressed pattern payload, not actual tester storage or pin bandwidth. Pattern encoding, compression, masks, expected responses and metadata alter the real data volume.

## 12. Alternatives and system-level trade-offs

| Decision | Option A | Option B | Choose based on |
|---|---|---|---|
| Scan | Many short chains | Fewer long chains | Tester channels, shift time, routing and power |
| ATPG | Broad stuck-at first | Delay/cell-aware emphasis | Defect risk, timing criticality and test budget |
| Memory test | Central MBIST | Local parallel MBIST | Area, test time, current and diagnosis |
| Repair | Fuse-backed repair | Volatile/firmware-loaded repair | Boot trust, security, field repair policy |
| Multi-die test | Proprietary stack test | Standardized die-centric access | Supplier interoperability and lifecycle |
| Instrument access | Always-on debug | Authenticated lifecycle-gated IJTAG | Diagnosis value versus attack surface |
| Production screen | Aggressive limits | Risk-based staged limits | Escape cost, yield loss and reliability data |

A single coverage target should not drive all decisions. Optimize outgoing quality, diagnosis resolution, tester cost, test time, power integrity, security and field return risk together.

## 13. Four non-obvious engineering challenges

### Challenge 1 — Scan passes at low frequency, fails at-speed capture

**Possible causes:** launch/capture clock definition mismatch, on-chip clock controller sequencing, false-path constraints, scan-enable transition, X masking or tester timing mismatch.

**Approach:** compare ATPG clock procedure with gate-level simulation and tester waveform; capture on-chip clock-control status; use a small diagnostic pattern set before broad retest.

**Trade-off:** extra observability and patterns consume area/test time but prevent false yield loss. Experiment: sweep capture pulse spacing and correlate fail signatures with on-chip clock monitor measurements.

### Challenge 2 — MBIST reports intermittent row failures only under concurrent macro test

**Possible causes:** IR drop, shared address/control coupling, thermal rise, clock skew, power-up timing or a true coupling fault.

**Approach:** serialize macros, log per-rail voltage/current and temperature, then increase concurrency gradually. Preserve failing address and algorithm operation index.

**Trade-off:** staggered test is slower but may prevent false rejects and expose marginal PDN behavior. Experiment: compare single-macro and concurrent runs across voltage/temperature corners.

### Challenge 3 — Every die passes, but the assembled stack has an inter-die failure

**Possible causes:** bond defect, TSV/microbump open, stress-induced crack, warpage, contamination or test-access path issue.

**Approach:** correlate pre-bond, partial-stack and post-bond results; localize with die-centric test access and electrical/physical inspection. Keep test access alive after each assembly stage.

**Trade-off:** extra test structures and intermediate test steps cost area and cycle time, but improve fault localization and avoid scrapping expensive completed stacks. Experiment: intentionally inject or emulate one interconnect fault in a validation vehicle and confirm diagnosis stage.

### Challenge 4 — Security lockout removes the only path to diagnose a failing production part

**Possible causes:** lifecycle policy blocks scan/IJTAG after provisioning; authentication metadata corrupted; RMA authorization unavailable.

**Approach:** design an authenticated, bounded, auditable failure-analysis mode with redacted secrets, immutable event log and narrowly scoped instruments. Verify rollback and authorization revocation.

**Trade-off:** more lifecycle states and key management; reduces unrestricted debug exposure. Experiment: fault-inject interrupted provisioning and confirm only approved recovery access is possible.

## 14. Failure-signature quick reference

| Symptom | Likely domains | First discriminating experiment |
|---|---|---|
| Chain length mismatch | Scan stitching, netlist revision, tester mapping | Compare chain report, scanDEF and tester pin map |
| Shift passes, capture fails | At-speed clocks, timing constraints, SI | Slow shift unchanged; sweep capture timing |
| Many unrelated scan failures | Power droop, clock, reset, X propagation | Reduce simultaneous switching and inspect rail/clock monitors |
| MBIST fail address moves with voltage | Marginal SRAM, timing, PDN | Voltage/frequency/temperature shmoo |
| Repair succeeds but reboot fails | Fuse/OTP programming, repair load sequence | Read documented repair status before/after reset |
| Wafer pass, package fail | Bond, stress, thermal, PDN, interconnect | Compare pre/post-bond die-level test |
| One die's test access blocks entire stack | Test access routing, reset, power domain | Isolate die segment and verify bypass path |
| Tester-only failures | Pin electronics, timing set, contact, program mismatch | Golden device and tester-site correlation |
| Yield shift after pattern update | ATPG constraints, masks, tester translation | A/B run old/new pattern on same controlled lot |
| Unexpected mission-mode boot after test | Test exit, reset/isolation restoration | Test-mode exit assertion and mission smoke test |

## 15. Pre-silicon verification strategy

### RTL and formal

- Assert scan shift connectivity and chain length at elaboration or netlist audit.
- Prove test mode cannot unintentionally activate during mission mode.
- Verify reset assertion/release and clock mux switching for every test/functional mode.
- Assert MBIST start/busy/done/error protocol, timeout and abort behavior.
- Verify repair programming is bounded, authorized and idempotent.
- Verify test access cannot bypass lifecycle security policy.
- Check power-aware isolation and level-shifter behavior when domains are off.

### Gate-level and ATPG validation

- Run chain integrity and pattern simulation on the exact netlist revision.
- Validate X sources, masks, unknown propagation and compression behavior.
- Check launch/capture timing with actual clock procedures.
- Confirm tester translation preserves scan order, pin mapping and expected response.
- Run fault simulation and retain model/constraint/coverage reports with revision identifiers.

### System and package

- Verify test-mode entry drains DMA and coherent agents.
- Exercise partial die reset during test, power interruption and test abort.
- Test pre-bond/post-bond paths with simulated opens/shorts.
- Verify test clock and current limits under concurrent MBIST/scan.
- Test secure RMA path and ensure production lockout is restored.

## 16. Post-silicon bring-up and yield learning

1. Confirm device identity, revision, lifecycle state and tester contact.
2. Validate TAP/test access with a non-destructive ID or safe instrument operation.
3. Run chain integrity before large ATPG sets.
4. Run low-risk stuck-at patterns, then transition/at-speed patterns.
5. Run memory BIST per macro group; record failing addresses and operation index.
6. Perform redundancy analysis and repair only with controlled authorization.
7. Rerun MBIST after repair and after required reset/power cycle.
8. Build wafer maps by die coordinate, test site, voltage and temperature.
9. Preserve known-good-die records and die genealogy through assembly.
10. Run post-bond interconnect and package tests; correlate with pre-bond data.
11. Analyze fail clusters spatially and temporally; distinguish systematic from random defects.
12. Feed verified root causes back to RTL constraints, physical design, package, process and test content.

### Yield-learning discipline

Never compare lots without normalizing test program, pattern revision, tester hardware, contactor/probe card, temperature, voltage, retest policy and bin definitions. A test change can shift apparent yield without changing silicon quality. Keep first-pass yield and post-retest yield separate.

## 17. Practical labs

### Lab 1 — Scan chain budget
Given 1.2M scan cells, 64 chains, 25 MHz and 20k patterns, calculate ideal shift time. Then add 20% overhead and explain what overhead represents. Change to 128 chains and list the physical/tester costs.

### Lab 2 — Fault-model comparison
Use a small synthesized counter/FSM block. Identify stuck-at and transition fault targets. Explain why a functional simulation passing all directed tests does not establish manufacturing coverage.

### Lab 3 — MBIST algorithm
Build a behavioral SRAM model with stuck-at and address-decoder faults. Implement a small March-like sequence and record failing address/operation. Inject a coupling fault and identify whether the chosen algorithm detects it.

### Lab 4 — Repair lifecycle
Model a memory with spare rows. Implement fail-address capture, redundancy allocation, repair-valid state and post-repair retest. Inject reset during repair programming and prove recovery is deterministic.

### Lab 5 — 3D test access
Model three die segments connected by a serial test path with bypass. Inject an open in one vertical link. Show how bypass/localization changes the accessible test space. State which behavior is a proposed model rather than a claim about a specific implementation.

### Lab 6 — Yield dashboard
Create a small wafer map dataset with fail bins, tester sites and assembly genealogy. Separate systematic spatial clusters from random fails and show how a pattern revision can create a false yield excursion.

## 18. Interview questions with answer checkpoints

1. **Why is scan needed if UVM coverage is high?**  
   Checkpoint: UVM validates modeled functional behavior; scan improves physical controllability/observability for manufacturing fault models.

2. **What is the difference between stuck-at and transition testing?**  
   Checkpoint: static logic value fault versus slow transition requiring at-speed launch/capture.

3. **Why can more scan chains increase cost?**  
   Checkpoint: tester channels, decompressor/control logic, routing, clocking, pin access and power.

4. **What does ATPG coverage actually mean?**  
   Checkpoint: detected modeled faults divided by a defined fault universe with exclusions and assumptions; not universal defect coverage.

5. **Why is MBIST preferred for dense SRAM?**  
   Checkpoint: local algorithmic access and scalable address/data operations versus expensive CPU/scan access.

6. **What is redundancy analysis?**  
   Checkpoint: map diagnosed failing rows/columns to available spare resources and verify repair.

7. **Why test after repair?**  
   Checkpoint: validate fuse/load path, mapping and residual faults; repair success indication alone is insufficient.

8. **What does IEEE 1149.1 solve?**  
   Checkpoint: standardized TAP and boundary-scan support for board interconnect and test access.

9. **What is IEEE 1687's role?**  
   Checkpoint: methodology/network for accessing embedded instruments; it does not define each instrument's function.

10. **Why does IEEE 1838 matter for chiplets/3D?**  
    Checkpoint: die-centric standardized access for intra-die and inter-die test across assembly stages.

11. **Why can every die pass but the package fail?**  
    Checkpoint: bonding, interconnect, stress, warpage, thermal and package PDN are introduced after die test.

12. **Why stagger MBIST?**  
    Checkpoint: limit simultaneous switching/current and thermal load; trade test time for measurement integrity.

13. **How can scan become a security vulnerability?**  
    Checkpoint: unrestricted test access can expose secrets or alter state; lifecycle authorization and bounded RMA controls are needed.

14. **How do you diagnose a sudden yield drop after a test update?**  
    Checkpoint: compare program/pattern/constraints/tester timing and run controlled A/B testing on same material.

15. **What is the most useful production traceability key?**  
    Checkpoint: join die identity/wafer coordinates, revision, test program and assembly genealogy so pre/post-bond failures can be correlated.

## 19. Design-review checklist

- [ ] Fault models and coverage denominators are documented.
- [ ] Scan chain count/length, clocks, lockups and physical routing are reviewed.
- [ ] ATPG constraints and X sources are reviewed against RTL/netlist.
- [ ] Pattern simulation uses the exact release netlist and test procedures.
- [ ] MBIST algorithm, macro coverage and repair capacity are documented.
- [ ] Repair data integrity and interrupted-programming recovery are verified.
- [ ] TAP/IJTAG/test access follows lifecycle security policy.
- [ ] Test clocks, resets, power domains and isolation are safe.
- [ ] Concurrent test current and thermal limits are characterized.
- [ ] Multi-die pre-bond, partial-stack and post-bond test stages are defined.
- [ ] Known-good-die and package genealogy are retained.
- [ ] Tester program, pattern revision and test limits are version controlled.
- [ ] Yield dashboards separate first-pass/retest and test revisions.
- [ ] RMA access is authenticated, bounded and auditable.

## 20. Sources and further reading

The following are public descriptions and catalog records. Full standards are access-controlled; this lesson summarizes scope and does not reproduce normative tables or diagrams.

1. IEEE SA, **IEEE 1838-2019 — Test Access Architecture for Three-Dimensional Stacked Integrated Circuits**, published 13 March 2020: https://standards.ieee.org/ieee/1838/5073/
2. IEEE 3D-Test Working Group, IEEE 1838 approval and publication history: https://grouper.ieee.org/groups/3Dtest/
3. IEEE SA, **P1838a** project, approved 15 February 2024: https://standards.ieee.org/ieee/1838a/11536/
4. IEEE SA, **IEEE 1687-2014 — Access and Control of Instrumentation Embedded within a Semiconductor Device**, published 5 December 2014: https://standards.ieee.org/ieee/1687/3931/
5. IEEE SA, **IEEE 1149.1-2013 — Test Access Port and Boundary-Scan Architecture** catalog: https://standards.ieee.org/ieee/802.3at/4484/
6. OpenROAD, **DFT documentation** — scan replacement, chain planning, stitching and optimization: https://openroad.readthedocs.io/en/latest/main/openroad/dft/README.html
7. IEEE Xplore, **IEEE 1838-2019** publication record and scope: https://ieeexplore.ieee.org/document/9036129
8. IEEE Xplore, **IEEE 1687-2014** publication record and scope: https://ieeexplore.ieee.org/document/6974961

### Source discipline

- **Normative fact:** only the publicly stated scope/status of the named standards is asserted here.
- **Public implementation example:** OpenROAD's documented scan flow and limitations.
- **Vendor/tool-specific behavior:** must be checked against the licensed tool and library release actually used.
- **Engineering proposal:** the staged experiments, reset campaigns, telemetry and yield workflows in this lesson are design recommendations, not requirements imposed by IEEE standards.

## Final engineering takeaway

DFT is not a final scan-insertion checkbox. It is a product-lifecycle architecture connecting RTL structure, clock/reset/power, physical design, package test access, tester economics, security policy, firmware and yield analytics. For multi-die systems, testability must be designed into each die and preserved through assembly. A good test strategy not only rejects defective parts; it tells engineering where, when and under what conditions the defect became observable.
