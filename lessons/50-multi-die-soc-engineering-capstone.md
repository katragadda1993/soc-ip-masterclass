# Session 50 — Multi-Die SoC Engineering Capstone
## Architecture, integration, verification, bring-up, characterization and release signoff

**Duration:** 60 minutes  
**Level:** Advanced system architecture / silicon engineering  
**Prerequisites:** Sessions 39–49, especially UCIe/chiplets, CXL, HBM, packaging, coherent NoC, RISC-V, AI accelerators, security, DFT, power integrity and reliability.

> **Evidence discipline.** This is a worked architecture exercise, not a vendor reference design. Normative facts are identified as such and linked to public standards-body material. Public implementation examples and vendor announcements are labeled separately. All numeric examples are illustrative assumptions, not product measurements or signoff limits. Complete UCIe/CXL/JEDEC/IEEE specifications may be access-controlled; this lesson uses public summaries and does not reproduce restricted tables, bit fields, diagrams or text. No proprietary register addresses are invented.

## 1. Learning objectives

At the end, the learner should be able to:
1. Turn workload, product, cost, power and availability requirements into a multi-die partition.
2. Select package topology and die-to-die, memory and host-facing protocols with explicit trade-offs.
3. Define address ownership, coherent domains, ordering, security and failure-containment boundaries.
4. Specify reset, clock, power, firmware enumeration and partial-degradation behavior.
5. Build a verification plan spanning RTL, package/PHY models, firmware, drivers, OS and runtime.
6. Plan DFT, known-good-die screening, package test, bring-up and reliability characterization.
7. Make a release decision from evidence, residual risk and rollback/recovery capability.

## 2. Prerequisites and system scenario

Assume a hypothetical accelerator platform:
- Two compute chiplets (C0/C1), one I/O/host die (IO), one HBM controller/base interface die (MEM), and four HBM stacks.
- A package fabric connects dies; a host-facing PCIe/CXL path connects the device to a server.
- RISC-V management cores run boot firmware and telemetry services; host software uses a kernel driver and accelerator runtime.
- Workloads include transformer prefill/decode, DMA-heavy training, checkpointing and multi-tenant inference.

The exercise does **not** assume every die must share one coherent cache domain. Coherence is an explicit product requirement to justify, not a default checkbox.

## 3. Timed 60-minute agenda

| Time | Topic |
|---:|---|
| 00–05 | Requirements, workload and historical rationale |
| 05–13 | Partitioning, package topology and protocol selection |
| 13–22 | Address map, coherence, ordering and transactions |
| 22–30 | Reset, clocks, power, security and firmware lifecycle |
| 30–38 | Performance, thermal, cost and yield calculations |
| 38–46 | Verification, DFT and failure-containment strategy |
| 46–54 | Bring-up, characterization and release signoff |
| 54–60 | Labs, design review and interview checkpoints |

## 4. Historical and design rationale

### 4.1 The original problem

Monolithic SoCs concentrate integration, clocking and coherency in one die, but face reticle-area limits, yield multiplication for large dies, long development cycles, IP reuse constraints and specialized process needs. Multi-chip modules predate modern chiplets: separate dies were assembled in one package, often without a uniform interoperable die-to-die protocol. Modern chiplet architecture attempts to make die boundaries more intentional and reusable.

### 4.2 Dated public milestones

- **2012:** TSMC publicly described CoWoS development and heterogeneous integration work, helping establish silicon-interposer-based high-bandwidth packaging as a commercial path. See TSMC public announcements and annual reporting.
- **2 March 2022:** UCIe Consortium announced the industry effort to standardize package-level die-to-die connectivity.
- **6 August 2024:** UCIe Consortium announced UCIe 2.0, adding system-level manageability/DFx and 3D packaging support in its public release summary.
- **18 November 2025:** CXL Consortium announced CXL 4.0, including 128 GT/s signaling, bundled ports and memory RAS enhancements.
- **12 November 2026:** UCIe Consortium press-room lists UCIe 4.0 as advancing from chiplet connectivity toward system-level integration. Consult the current public announcement; do not infer detailed feature semantics from the headline.

### 4.3 Separate the evidence classes

**Normative/public standards facts:** UCIe defines a package-level die-to-die interface covering physical layer, protocol stack and software aspects; CXL defines coherent host/device connectivity and memory semantics. The exact feature set depends on adopted revision and licensed specification. PCIe, CXL, DDR/HBM, RISC-V, IEEE test access and power-intent standards each govern different boundaries.

**Public implementation examples:** Linux CXL subsystem documentation, OpenTitan, OpenROAD DFT documentation, gem5 Ruby/Garnet and public accelerator package disclosures illustrate parts of the stack. None is a complete multi-vendor reference platform.

**Vendor claims:** Announced bandwidth, density, power and product capabilities are vendor/consortium statements until independently measured in the target configuration.

**Engineering interpretation:** A protocol-compliant link does not prove system-level interoperability. Address maps, reset ownership, security identity, package parasitics, firmware sequencing, thermal behavior and software assumptions can still disagree.

## 5. Top-level architecture and alternatives

```mermaid
flowchart TB
  HOST[Host CPU / OS] -->|PCIe or CXL.io| IO[IO / Root Complex Die]
  IO <-->|UCIe D2D| C0[Compute Die 0]
  IO <-->|UCIe D2D| C1[Compute Die 1]
  C0 <-->|Coherent fabric, if required| C1
  C0 <-->|Memory requests| MEM[Memory Interface Die]
  C1 <-->|Memory requests| MEM
  MEM --> H0[HBM Stack 0/1]
  MEM --> H1[HBM Stack 2/3]
  MGMT[Management / Security Controller] --> IO
  MGMT --> C0
  MGMT --> C1
  MGMT --> MEM
  FW[Boot Firmware + Runtime] --> MGMT
```

### 5.1 Partitioning options

| Strategy | Advantages | Costs / risks | Suitable when |
|---|---|---|---|
| Large compute die + IO die | Simpler coherence and software topology | Large compute die yield and process compromise | Compute dominates and reticle/yield acceptable |
| Multiple compute chiplets with shared IO | Reuse, smaller compute dies, scalable count | D2D bandwidth/latency, distributed coherence and package complexity | Workload parallelism and die reuse justify it |
| Compute chiplets with local HBM interfaces | Local bandwidth and possible locality | Replicated controllers, placement imbalance and complex memory ownership | Strong locality and predictable partitioning |
| Central memory die/controller | Centralized scheduling and repair policy | Hotspot, bottleneck and single failure domain | Simplified memory management is more valuable than locality |
| Coherent chiplets | Shared-memory programming convenience | Directory, ordering, deadlock, verification and security complexity | Shared mutable data genuinely needs hardware coherence |
| Explicitly non-coherent DMA model | Easier isolation and simpler failure containment | Software synchronization and copies/ownership transitions | Bulk accelerator data has explicit producer/consumer phases |

**Decision method:** quantify expected remote traffic, cache-line sharing, synchronization frequency, latency budget, software complexity and degraded-mode requirements. Do not select coherence solely because the protocol supports it.

## 6. Interfaces, signals and transaction contracts

The exact pins and fields depend on the chosen licensed revision and implementation. Define contracts at the architectural level:
- D2D PHY: lane groups, clocks or forwarded clocking, reset/training indication, sideband management, error indication and power-state handshake.
- Protocol adapter: request/response/data channels, transaction IDs, credits/backpressure, ordering attributes and retry/error completion.
- Host link: enumeration, configuration space, BAR windows, DMA and interrupt path; CXL device types and protocols only if selected.
- HBM interface: command/address/data timing, training, refresh, ECC/repair status and thermal telemetry.
- Management: authenticated commands, lifecycle state, reset cause, monotonic event sequence and health reporting.
- Power: rail-good, isolation, retention, reset release and clock-valid conditions.
- Test: scan enable, test clocks, wrapper access, BIST status, repair results and secure lifecycle authorization.

### 6.1 Transaction lifecycle

```mermaid
stateDiagram-v2
  [*] --> Reset
  Reset --> Discover: rails stable / clocks available
  Discover --> Train: die identity and package topology accepted
  Train --> Configure: links trained and error budgets acceptable
  Configure --> Validate: address / security / memory maps installed
  Validate --> Operational: firmware self-tests pass
  Operational --> Quiesce: maintenance, suspend or fault
  Quiesce --> Degraded: isolate failed component if policy permits
  Quiesce --> Reset: controlled restart
  Degraded --> Operational: validated recovery and re-attestation
  Degraded --> SafeOff: containment cannot be guaranteed
  Operational --> SafeOff: fatal integrity or power fault
```

A request should carry enough metadata to preserve requester identity, transaction identity, ordering domain, protection context and error completion. Across a die boundary, timeout handling must distinguish “not accepted”, “accepted but incomplete”, “completed but response lost” and “outcome unknown”. Blind replay after an ambiguous write can duplicate side effects.

## 7. Address map, coherence and ordering

Create one authoritative address-ownership table before RTL integration.

| Region | Owner / decoder | Access policy | Coherence / ordering decision |
|---|---|---|---|
| Host-visible control BAR | IO die | privileged configuration and doorbells | strongly ordered control semantics as specified by host interface |
| Compute local SRAM | compute die | local engine and controlled host window | usually private; explicit DMA visibility contract |
| HBM aperture | memory controller / system decoder | DMA and compute clients | define cacheability, ownership and synchronization |
| Peer scratchpad | selected compute die | peer transactions | coherent only if architecture implements it |
| Security/telemetry | management controller | authenticated management agents | isolated from untrusted DMA |
| Reserved/poisoned range | system error manager | blocked or error completion | never silently alias to valid memory |

**Coherence rule:** If C0 and C1 cache a shared line, define the home/owner, directory or snoop-filter responsibility, transient-state completion, eviction, atomics, fences and reset recovery. If the design is non-coherent, define cache clean/invalidate and DMA ownership transfer precisely.

**Ordering rule:** AXI ordering IDs, PCIe/CXL ordering attributes, D2D transaction IDs and CPU memory fences are not interchangeable. Specify which ordering is preserved at each bridge and where completion becomes globally observable. A doorbell write must not be interpreted as proof that prior payload writes reached the required visibility point unless the contract guarantees it.

## 8. Configuration and firmware model (no invented registers)

Use a versioned, authenticated capability/configuration description rather than undocumented magic constants. It should describe:
1. Die identity, revision, role and lifecycle state.
2. Package topology and allowed peer connections.
3. Protocol revision/capabilities and negotiated link width/rate.
4. Address windows, interleave geometry, memory capacity and error policy.
5. Coherence-domain membership and cacheability/ordering attributes.
6. Interrupt routing, DMA/IOMMU domains and security ownership.
7. Clock, reset and power dependencies.
8. DFT lifecycle policy, repair status and debug authorization.
9. Telemetry schema, counter widths, units and reset epochs.

Firmware sequence:
- Verify immutable root and signed manifest.
- Authenticate each die identity and compatibility policy.
- Establish safe clocks/rails; keep traffic blocked.
- Discover package links and train PHYs.
- Read capabilities and validate revision compatibility.
- Configure address windows and memory topology.
- Establish security keys and isolation before enabling DMA.
- Run memory, coherence, interrupt and error-path self-tests.
- Publish topology to OS using the platform's documented firmware interface.
- Enable workload queues only after end-to-end readiness.

A failed die must not be silently represented as healthy. Publish an explicit degraded capability set or fail closed.

## 9. Clock, reset and power integration

Use a dependency graph rather than a single global reset assumption.

```mermaid
flowchart TD
  P[Board rails] --> PG[Power-good qualification]
  PG --> REF[Reference clocks]
  REF --> PLL[Per-die PLL lock]
  PLL --> PHY[PHY calibration / link training]
  PHY --> AUTH[Identity and secure session]
  AUTH --> MAP[Address + interrupt configuration]
  MAP --> SELF[Memory / DMA / coherence self-tests]
  SELF --> RUN[Release workload traffic]
  FAULT[Fault / brownout / thermal trip] --> QUIESCE[Stop admission and drain]
  QUIESCE --> ISO[Isolate affected die]
  ISO --> REC[Recover or publish degraded topology]
```

- Use asynchronous assertion/synchronous deassertion where required by each reset domain; verify CDC/RDC assumptions.
- A local die reset must define what happens to outstanding requests, directory entries, interrupts, DMA descriptors and security sessions.
- Power gating requires traffic drain, cache/memory state handling, isolation, retention policy and wake sequencing.
- DVFS must coordinate PHY timing, fabric frequency, memory controller timing and firmware/driver-visible performance state.
- Brownout or unexpected reset may prevent graceful drain. Use transaction epochs or equivalent stale-response rejection, designed as an explicit protocol extension/implementation mechanism—not an assumed standard feature.

## 10. Performance and cost calculations (illustrative assumptions)

### 10.1 D2D raw bandwidth

Assume four lanes per direction, 32 GT/s per lane, and an illustrative 128b/130b encoding efficiency. Raw encoded payload ceiling before packet overhead:

[
BW = 4 	imes 32 	ext{GT/s} 	imes rac{128}{130} div 8
= 15.75 	ext{GB/s per direction}
]

This is a simplified link-layer estimate. It excludes protocol headers, replay, idle symbols, FEC (if applicable), implementation limits and workload inefficiency. It is **not** a measured UCIe product result. Use the selected standard revision's actual encoding and link configuration for a real budget.

### 10.2 Amdahl's law and die scaling

Assume 80% of a workload parallelizes over two compute dies and 20% remains serial:

[
Speedup = rac{1}{0.20 + 0.80/2} = 1.67
]

Idealized compute scaling is therefore 1.67×, not 2×. If D2D communication and synchronization add 12% of baseline execution time, recompute the full time model rather than multiplying the ideal speedup by a guessed efficiency.

### 10.3 HBM bandwidth ceiling

Assume four stacks, each delivering an illustrative 1.0 TB/s aggregate raw interface rate. The package raw sum is 4.0 TB/s. At 70% sustained payload efficiency, estimated payload is 2.8 TB/s. The 70% is a workload assumption, not a specification guarantee or benchmark.

### 10.4 Yield multiplication

Assume five independently fabricated dies with individual yield 90%, and package assembly/test yield 95%:

[
Y_{system}=0.90^5 	imes 0.95 approx 0.561
]

About 56.1% good packaged systems under the independence assumption. Real yield depends on correlated defects, die binning, repair, known-good-die screening, retest and salvage policy. A multi-die product can improve wafer economics yet lose benefit through assembly yield and expensive die inventory.

### 10.5 Thermal budget

Assume 600 W total dissipated power and an effective junction-to-coolant thermal resistance of 0.08 °C/W for a simplified lumped model:

[
Delta T = 600 	imes 0.08 = 48^circ C
]

This ignores spatial hotspots, transient thermal impedance, interface nonlinearity and different die temperatures. A real package needs a multi-node thermal model and measured boundary conditions.

## 11. Security and failure containment

Threat model assets: firmware, keys, model weights, host memory, HBM contents, tenant state, debug access and telemetry. Trust boundaries include host-to-device, die-to-die, management-to-compute and test-to-mission mode.

Minimum policy:
- Authenticate boot stages and die identity; bind negotiated capabilities to the authenticated configuration.
- Establish per-link or per-peer protected sessions where supported by the selected architecture.
- Enforce DMA/IOMMU and NoC firewalls at every path, including peer-to-peer and coherent-cache paths.
- Treat debug, scan, BIST and RMA as lifecycle-controlled capabilities.
- On reset, revoke stale sessions and reject stale completions; preserve forensic evidence without leaking secrets.
- Define secure update, rollback prevention, recovery image and interrupted-update behavior.

NIST SP 800-193 (May 2018) frames platform firmware resiliency around protection, detection and recovery. It is guidance, not a multi-die protocol specification.

## 12. DFT, manufacturing and package test

Partition test responsibility across wafer sort, known-good-die screening, package assembly, die-to-die link test, system test and field diagnostics. Include:
- Scan compression and at-speed capture with clock-domain-aware constraints.
- MBIST/LBIST and memory repair before workload enablement.
- Die-to-die test access and wrapper strategy consistent with selected IEEE 1838 implementation and package.
- PHY loopback/training margin, lane repair/remapping policy where supported.
- Secure test-mode entry/exit and mission-mode restoration.
- Correlation of wafer probe, package test and system telemetry without assuming identical test conditions.

A die that passes standalone test may fail in-package due to SI/PI, thermal, mechanical stress, assembly defects or power interaction. Conversely, package test can miss workload-dependent faults. Use complementary screens rather than one “golden” test.

## 13. Pre-silicon verification plan

| Layer | Core tests / properties |
|---|---|
| RTL block | protocol assertions, FIFO/credit conservation, timeout, reset and backpressure |
| D2D subsystem | training failures, lane degradation, retrain, link loss and peer mismatch |
| Coherence | simultaneous requests, eviction races, atomics, fence visibility and reset with outstanding snoops |
| Address/bridge | overlap, alias, aperture boundary, ordering conversion and decode error |
| Security | spoofed identity, replay, unauthorized DMA, debug lifecycle and key revocation |
| Power | isolation/retention sequencing, brownout, DVFS under traffic and wake-up races |
| Firmware | partial initialization, incompatible revisions, retry, rollback and recovery |
| System | multi-tenant contention, HBM saturation, thermal throttling and degraded topology |

Use formal for local invariants (no credit underflow, no duplicate completion, no unauthorized access); simulation/emulation for traffic and firmware; package-aware SI/PI/thermal analysis for physical risk. Formal proofs need assumptions about analog PHY behavior and external endpoints stated explicitly.

### Essential properties (illustrative pseudocode)

```systemverilog
// Conceptual properties; adapt signals and reset semantics to the design.
assert property (@(posedge fabric_clk) disable iff (!rst_n)
  accepted_req |-> ##[1:MAX_LATENCY] (completed | error_response));

assert property (@(posedge fabric_clk) disable iff (!rst_n)
  outstanding_count <= OUTSTANDING_LIMIT);

assert property (@(posedge fabric_clk) disable iff (!rst_n)
  !authenticated_peer |-> !dma_admission);

// A real implementation must define whether reset cancels, drains,
// or epoch-invalidates outstanding transactions.
```

## 14. Post-silicon bring-up and characterization

1. **Board safety:** rail sequencing, current limits, reset straps, reference clock quality and thermal instrumentation.
2. **First boot:** immutable boot, management controller, die identity, lifecycle and reset-cause capture.
3. **Link bring-up:** one link at a time; record negotiated rate/width, training attempts, lane margin and error counters.
4. **Memory:** HBM initialization, training, repair/ECC status, address mapping and destructive/non-destructive tests.
5. **Address/DMA:** test aperture boundaries, IOMMU mappings, cache visibility and ordering with guard regions.
6. **Coherence:** run two-die producer/consumer and atomic stress; inject reset and timeout at transaction boundaries.
7. **Performance:** measure per-link utilization, HBM payload bandwidth, NoC congestion, queue occupancy, latency percentiles and fairness.
8. **Power/thermal:** rail telemetry, transient droop, per-die temperature, DVFS transition and sustained throttling.
9. **Reliability:** long-duration stress, error-rate trends, corrected-error telemetry, link retraining and failure analysis.
10. **Release evidence:** reproducible test configuration, firmware/RTL/package revision, calibration data, known limitations and recovery validation.

### Failure-signature matrix

| Symptom | Candidate layers | Discriminating experiment |
|---|---|---|
| One die absent after boot | rail/reset, identity, PHY, firmware compatibility | staged power-good/reset trace and per-link training log |
| Link trains but payload CRC/errors rise under load | SI/PI, thermal, lane mapping, congestion | sweep rate/temperature/activity; correlate rail droop and lane counters |
| DMA data stale only with peer cache active | coherence, bridge ordering, cache maintenance | uncached control case; trace ownership and completion visibility |
| HBM bandwidth low with healthy PHY | mapping, bank conflicts, NoC, scheduler, thermal | per-stack counters and address-stride microbenchmarks |
| Rare duplicate completion after reset | timeout/replay/epoch handling | reset at every transaction lifecycle point with unique IDs |
| Security check passes but unauthorized path works | firewall coverage, alternate coherent/peer route | enumerate every initiator-to-target path and inject blocked transactions |
| Sustained workload slows after minutes | thermal, regulator, aging/margin, throttling policy | fixed workload with synchronized clocks, rails and per-die temperature |

## 15. Non-obvious engineering challenges and proposals

### Challenge A — A “healthy” die creates a system-level fault

A compute die remains within its local temperature limit but heats the adjacent HBM stack or shifts package stress. **Proposal:** correlate per-die thermal sensors, HBM corrected errors, link margin and workload placement using a common timestamp/epoch. Trade-off: telemetry bandwidth, sensor calibration and timestamp distribution. Validate by moving identical traffic between dies while holding total power constant.

### Challenge B — Recovery creates a split-brain memory map

After one die resets, firmware republishes an aperture while the host still has stale mappings or outstanding DMA. **Proposal:** use a platform-level topology generation and explicit quiesce/unmap/revalidate handshake. This is an engineering contract, not a universal CXL/UCIe feature. Trade-off: longer recovery and OS coordination. Validate with forced reset during DMA and verify stale generation accesses fail closed.

### Challenge C — Test coverage disappears at the package boundary

Each die passes scan/BIST, yet a package-level lane, return path or thermal interaction is defective. **Proposal:** allocate a package observability budget before floorplan freeze: loopback paths, lane-level counters, test access, rail monitors and thermal correlation. Cost: area, pins/bumps, routing and security review. Validate fault injection at package interconnect and correlate diagnosis resolution.

### Challenge D — Performance signoff hides unfairness

Aggregate bandwidth meets target while one tenant or die starves. **Proposal:** define per-initiator service guarantees and measure tail latency under adversarial traffic. Trade-off: buffering and scheduler complexity. Validate with mixed latency-sensitive and bulk DMA workloads.

### Challenge E — Safe degradation is not equivalent to silent failover

Removing a failed compute die may change numerical reproducibility, memory capacity, security boundary and runtime scheduling. **Proposal:** publish explicit degraded capabilities and workload admission constraints; reject workloads that cannot tolerate reduced topology. Trade-off: availability versus predictability. Validate by failing each die in turn and running a capability-aware runtime.

## 16. Architecture decision record template

For each major decision, record:
- Requirement and workload evidence.
- Candidate options and rejected alternatives.
- Protocol revision and interoperability assumptions.
- Address/coherence/order contract.
- Clock/reset/power owner and failure behavior.
- Security threat and trust boundary.
- DFT/observability impact.
- Performance/power/thermal/cost/yield estimates and uncertainty.
- Verification evidence and silicon experiment.
- Recovery/degraded-mode policy.
- Owner, revision and signoff authority.

## 17. Practical labs

1. **Partitioning lab:** compare monolithic, two-compute-chiplet and four-compute-chiplet options using workload parallelism, die yield and D2D traffic.
2. **Address/coherence lab:** create an address ownership map; write producer/consumer tests for coherent and explicit DMA ownership models.
3. **Reset fault campaign:** inject local reset at request accepted, data returned, response pending and interrupt pending; prove no stale completion reaches a new epoch.
4. **Performance lab:** build a simple bandwidth/latency model; distinguish raw link rate, payload rate and end-to-end workload throughput.
5. **Security lab:** enumerate host, peer, management and debug access paths; test unauthorized DMA and stale peer credentials.
6. **Release review:** assemble a signoff evidence matrix linking every requirement to a test, result, configuration and residual risk.

## 18. Interview questions with answer checkpoints

1. **Why use chiplets instead of a monolithic die?**  
   Checkpoint: process specialization, yield/reticle constraints, reuse and schedule versus package cost, D2D latency, power and integration complexity.

2. **When should two compute dies be coherent?**  
   Checkpoint: sharing pattern, synchronization frequency, software model, directory cost, verification burden and explicit DMA alternative.

3. **Why is a trained D2D link not sufficient for release?**  
   Checkpoint: payload integrity under load, ordering, reset, thermal/SI/PI, security and system software.

4. **How do you prevent stale responses after a local reset?**  
   Checkpoint: drain/cancel contract, transaction IDs, generation/epoch handling and proof that old completions cannot alias new requests.

5. **How do you choose interleaving across HBM stacks?**  
   Checkpoint: access stride, bank/stack parallelism, locality, traffic balance and measured workload counters.

6. **What is the difference between link bandwidth and application throughput?**  
   Checkpoint: encoding, protocol overhead, backpressure, memory scheduling, compute utilization and workload efficiency.

7. **How do you verify memory ordering across bridges?**  
   Checkpoint: define ordering domains and completion point; test fences, IDs, relaxed attributes and DMA visibility.

8. **How should a failed chiplet be handled?**  
   Checkpoint: contain, revoke trust, quiesce outstanding work, update topology, notify OS/runtime and admit only supported degraded workloads.

9. **What is the role of known-good-die testing?**  
   Checkpoint: reduce expensive package assembly of defective dies, while recognizing screen escape and test coverage limits.

10. **Why can aggregate performance conceal a bad design?**  
    Checkpoint: tail latency, fairness, hotspot, per-stack imbalance, starvation and tenant isolation.

11. **What belongs in the boot manifest?**  
    Checkpoint: authenticated identities, compatibility, capabilities, topology, security policy and rollback/recovery metadata—not untrusted mutable discovery alone.

12. **How do you release a system with a known degraded mode?**  
    Checkpoint: documented capability constraints, detection, recovery, qualification evidence, customer-visible behavior and residual-risk approval.

## 19. Final release signoff checklist

- [ ] Architecture and workload requirements traced to measurable acceptance criteria.
- [ ] Die/package/protocol revisions and compatibility matrix frozen.
- [ ] Address, coherence, ordering and DMA ownership contracts reviewed.
- [ ] Reset, clock, power and partial-failure behavior verified.
- [ ] Secure boot, identity, key lifecycle and debug policy validated.
- [ ] DFT, MBIST, scan, package test and repair flows complete.
- [ ] SI/PI, thermal, mechanical and power-delivery signoff complete.
- [ ] Firmware, driver, OS and runtime tested together.
- [ ] Performance, fairness, latency, power and thermal targets met under sustained workloads.
- [ ] Reliability stress and RAS telemetry reviewed.
- [ ] Recovery, rollback and degraded operation demonstrated.
- [ ] Known limitations, residual risks and evidence archive approved.

## 20. References and further reading

1. UCIe Consortium, [Specifications](https://www.uciexpress.org/specifications) — public scope and release summaries for package-level die-to-die PHY, protocols and software stack; full specification access is governed by consortium terms.
2. UCIe Consortium, [Press releases](https://www.uciexpress.org/press-releases) — dated releases including UCIe 2.0 (6 August 2024), UCIe 3.0 (5 August 2025) and UCIe 4.0 announcement (12 November 2026).
3. CXL Consortium, [CXL 4.0 release announcement](https://computeexpresslink.org/wp-content/uploads/2025/11/CXL_4.0-Specification-Release_FINAL_Website-Copy.pdf) — 18 November 2025.
4. RISC-V International, [Ratified Specifications Library](https://docs.riscv.org/) — privileged and unprivileged architecture specifications; select the revision implemented by the platform.
5. NIST, [SP 800-193 Platform Firmware Resiliency Guidelines](https://csrc.nist.gov/pubs/sp/800/193/final) — published 4 May 2018; protect, detect and recover framing.
6. Linux kernel, [CXL documentation](https://docs.kernel.org/driver-api/cxl/index.html) — software-visible CXL subsystem concepts.
7. OpenTitan, [Documentation](https://opentitan.org/book/) — public open-source security/boot implementation example.
8. OpenROAD, [DFT documentation](https://openroad.readthedocs.io/en/latest/main/src/dft/README.html) — public scan-flow implementation example.
9. gem5, [Ruby documentation](https://www.gem5.org/documentation/general_docs/ruby/) and [Garnet](https://www.gem5.org/documentation/general_docs/ruby/garnet-2/) — research models for coherence and on-chip networks.
10. TSMC, [Annual reports](https://www.tsmc.com/english/investorRelations/annual-reports) — historical public company reporting on advanced packaging development.

**Capstone takeaway:** a multi-die SoC is not a collection of individually successful dies. It is a single product whose package, links, memory, coherence, security, power, test, firmware and software contracts must remain correct during normal operation, reset, partial failure and recovery.
