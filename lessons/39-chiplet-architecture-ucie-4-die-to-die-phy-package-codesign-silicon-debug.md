# Session 39 — Chiplet Architecture and UCIe 4.0: Die-to-Die PHY, Protocol Mapping, Package Co-Design, Test and Silicon Debug

**Track:** Phase II — Advanced SoC Architecture and Emerging Silicon Technologies  
**Duration:** 60 minutes  
**Level:** Advanced SoC / silicon integration  
**Status:** Original engineering notes based on publicly documented material. This is not a reproduction of the UCIe specification.

## Learning outcomes

By the end of this session, you should be able to:

1. Explain why a monolithic SoC may be partitioned into multiple chiplets.
2. Compare organic-substrate MCM, silicon interposer, embedded bridge, fan-out/RDL and 3D hybrid-bonded packaging.
3. Draw a chiplet system boundary and identify protocol, PHY, package, power, clock, reset, test and software contracts.
4. Explain the publicly documented UCIe stack at a conceptual level: protocol mapping, adapter/link functions, PHY and package interface.
5. Distinguish PCIe/CXL/streaming/raw protocol semantics from the die-to-die transport that carries them.
6. Describe the high-level link initialization and recovery lifecycle without confusing a teaching state diagram with normative state names.
7. Calculate raw lane bandwidth, usable bandwidth under an explicitly stated efficiency assumption, die-edge bandwidth density and simple multi-die yield examples.
8. Build an integration, verification, DFT and post-silicon debug plan for a multi-die package.

## 60-minute lesson plan

| Time | Topic |
|---:|---|
| 0–7 min | Why chiplets exist: reticle, yield, process specialization and reuse |
| 7–15 min | Package architectures: MCM, 2.5D, bridges and 3D |
| 15–25 min | UCIe stack and protocol mapping |
| 25–33 min | Link bring-up, clocks, resets, sideband and power |
| 33–40 min | Addressing, coherency, security and manageability |
| 40–48 min | Bandwidth, latency, package and yield calculations |
| 48–56 min | Verification, DFT, known-good-die and silicon debug |
| 56–60 min | Interview questions and lab assignment |

---

## 1. Why chiplets exist

A chiplet is a separately fabricated die intended to be integrated with one or more other dies inside a package to form a larger system. A multi-die package is not automatically an open chiplet ecosystem: it may use proprietary die-to-die interfaces and tightly coupled vendor-specific assumptions.

### 1.1 The pressures behind disaggregation

**Reticle and die-size constraints.** A monolithic design is constrained by the maximum practical exposure field and by the economics of very large dies. Splitting a design can allow the system to scale beyond one die's practical size.

**Yield and cost.** A large die has more area exposed to random manufacturing defects. Smaller dies can improve the probability of obtaining usable dies, but assembly, package, test and interconnect costs are added. The result depends on defect density, die area, known-good-die test coverage, package yield and product volume; “chiplets always improve yield” is not a valid universal rule.

**Process-node specialization.** Compute logic may benefit from a leading-edge node, while analog, high-voltage I/O, PHY, SRAM, RF or mature I/O functions may be more economical or technically suitable on another process.

**IP and product reuse.** A compute tile, I/O tile, cache tile or accelerator tile can potentially be reused across products. Reuse requires stable electrical, protocol, physical, security, test and software contracts.

**Bandwidth and memory locality.** Short, wide on-package connections can offer a different power, latency and bandwidth trade-off from board-level or long-reach SerDes links. Package routing and thermal limits still constrain the design.

### 1.2 Chiplet versus monolithic SoC

| Dimension | Monolithic die | Multi-die package |
|---|---|---|
| Fabrication | One die, usually one process | Multiple dies; potentially different processes |
| Internal communication | On-die wires and NoC | On-die fabrics plus die-to-die links |
| Package | Conventional package connection | Package becomes part of the system interconnect |
| Yield economics | Large-die yield risk | Smaller-die yield plus assembly/test yield |
| Reuse | Reuse at RTL/IP level | Potential reuse of fabricated die, subject to interface compatibility |
| Debug | One die's internal observability | Cross-die observability and package-level failure isolation |
| Security | On-die trust boundaries | Additional die identity, lifecycle and inter-die trust boundaries |
| Thermal | Die-level thermal map | Multi-die heat sources, stacking and package thermal coupling |

**Engineering interpretation:** Chiplets move some design complexity from transistor integration into architecture, package co-design, die-to-die protocol, test, lifecycle management and supply-chain trust.

---

## 2. Historical backstory and design rationale

The milestones below are documented public history. They do not imply that any one company invented multi-die integration; multi-chip modules and heterogeneous packaging predate modern chiplet terminology.

| Date | Public milestone | Why it matters |
|---|---|---|
| 2012 | TSMC reports CoWoS entering volume production | Demonstrates production use of silicon-interposer-based 2.5D integration |
| Aug 2017 | DARPA announces the CHIPS program kickoff | Explicitly promotes modular, reusable chiplets and heterogeneous integration |
| 2017 | Intel states EMIB entered high-volume manufacturing | Embedded silicon bridge becomes a production packaging option |
| Jun 2017 | First-generation AMD EPYC introduced | Public example of a multi-die server processor package |
| 2019 | Second-generation AMD EPYC uses separate compute chiplets and an I/O die | Illustrates process-node specialization and a more explicit compute/I/O partition |
| Mar 2, 2022 | UCIe consortium announced and UCIe 1.0 released | Industry effort to standardize package-level die-to-die interoperability |
| Aug 8, 2023 | UCIe 1.1 announced | Reliability, compliance and broader usage improvements |
| Aug 6, 2024 | UCIe 2.0 announced | Manageability/DFx architecture and 3D-package support |
| Aug 5, 2025 | UCIe 3.0 announced | 48 GT/s and 64 GT/s support plus additional system and link features |
| Nov 12, 2026 | UCIe 4.0 announced | Standardized on-package memory connectivity and broader system-level manageability, security and reliability |

### 2.1 Why an open die-to-die standard?

Historically, vendors could build multi-die products using proprietary links. That can work well inside a vertically integrated product family, but it does not automatically create a multi-vendor ecosystem.

The UCIe consortium's stated goal is a standardized package-level interconnect spanning the die-to-die physical interface, protocol mappings and software/system model. Publicly documented mappings include PCIe, CXL, streaming and raw formats. UCIe 4.0 adds UCIe.mem for standardized on-package memory connectivity.

**Important distinction:** UCIe standardizes an interface and ecosystem contract. It does not make every chiplet interchangeable without qualification. Compatibility still depends on supported package profile, link width/rate, protocol, bump map, power, thermal, test, security and software requirements.

---

## 3. Package architecture: the physical system matters

A chiplet architecture is co-designed across die floorplan, package routing, bump map, power delivery, thermal solution, test access and system topology.

### 3.1 Common package styles

#### A. Organic-substrate multi-chip module

Multiple dies are mounted on a package substrate. This can be cost-effective and supports useful die-to-die connections, but routing density and channel length constrain bandwidth and energy per bit.

#### B. 2.5D silicon interposer

Dies sit side-by-side above a silicon interposer. Fine-pitch routing and dense die-to-die connections can support high-bandwidth links and HBM integration. Interposer area, TSVs, cost, yield and package supply are important trade-offs.

#### C. Embedded silicon bridge

A small silicon bridge is embedded locally in an organic substrate to provide fine-pitch connections between nearby dies. Intel's EMIB is a documented example. A bridge can avoid a full-area silicon interposer, but it has its own placement, routing and package-design constraints.

#### D. Fan-out / RDL interposer

Redistribution layers provide fine-pitch lateral routing. The exact electrical, mechanical and cost characteristics depend on the process and package implementation.

#### E. 3D stacking

Dies are stacked vertically. Connections may use microbumps and TSVs, or finer-pitch hybrid bonding such as direct copper-to-copper bonding. 3D can shorten vertical communication paths and increase connection density, but thermal extraction, mechanical stress, test access and known-good-die requirements become more demanding.

### 3.2 Conceptual package cross-sections

```text
2D / MCM                         2.5D interposer

+------+  +------+               +------+  +------+
| Die A|  | Die B|               | Die A|  | Die B|
+--+---+  +---+--+               +--+---+  +---+--+
   |          |                     |          |
+--+----------+--+               +--+----------+--+
| Organic substrate|             | Silicon interposer|
+------------------+             +---------+---------+
                                           |
                                  +--------+--------+
                                  | Organic substrate|
                                  +-----------------+

Embedded bridge                  3D stacked dies

+------+  +------+                 +-------------+
| Die A|  | Die B|                 |    Die A    |
+--+---+--+---+--+                 +-------------+
   | silicon bridge|                || hybrid bond /
+--+---------------+--+             || microbump
| Organic substrate  |             +-------------+
+--------------------+             |    Die B    |
                                   +-------------+
                                   | substrate   |
                                   +-------------+
```

These are teaching sketches, not package design drawings. Actual stacks may contain multiple bridges, interposers, base dies, HBM stacks, thermal structures, decoupling capacitors and power-delivery features.

### 3.3 Package selection checklist

| Question | Why it matters |
|---|---|
| Required bandwidth per die edge? | Determines lane count, bump density and topology |
| Maximum die-to-die reach? | Influences package profile and PHY choice |
| How many dies and what sizes? | Affects interposer/bridge area, routing and assembly |
| Is HBM included? | Adds stack placement, thermal and memory-controller constraints |
| Which dies dissipate the most power? | Determines stack order and heat-removal strategy |
| Can every die be tested before assembly? | Determines known-good-die strategy and test coverage |
| How is package repair handled? | Influences lane redundancy and recovery |
| What are package warpage and alignment limits? | Affects assembly yield and interconnect reliability |

---

## 4. UCIe architecture: understand the layers

UCIe is a package-level die-to-die interconnect standard. At a conceptual level, its architecture separates the protocol being transported from the adapter/link functions and the physical die-to-die interface.

### 4.1 Conceptual stack

```text
                 CHIPLET A                         CHIPLET B
+--------------------------------+   +--------------------------------+
| Application / system logic     |   | Application / system logic     |
+--------------------------------+   +--------------------------------+
| Protocol mapping               |   | Protocol mapping               |
| PCIe / CXL / Streaming / Raw    |   | PCIe / CXL / Streaming / Raw    |
| UCIe.mem where supported       |   | UCIe.mem where supported       |
+--------------------------------+   +--------------------------------+
| Adapter / link functions       |   | Adapter / link functions       |
| Flit handling, flow control,   |   | Flit handling, flow control,   |
| reliability and link management|   | reliability and link management|
+--------------------------------+   +--------------------------------+
| Die-to-die PHY                 |   | Die-to-die PHY                 |
| Mainband + sideband functions  |   | Mainband + sideband functions  |
+---------------+----------------+   +----------------+---------------+
                |                                     |
                +---------- package interconnect -----+
                         bridge / interposer /
                         substrate / 3D bond
```

This is an educational layer diagram. Exact layer functions, optional features and terminology must be checked against the selected UCIe revision and profile.

### 4.2 Protocol layer

The protocol layer defines the semantics of the traffic being carried.

- **PCIe mapping:** transports PCIe protocol traffic between dies.
- **CXL mapping:** transports supported CXL protocol traffic, enabling relevant I/O, memory and coherency use cases.
- **Streaming mapping:** supports streaming-oriented interfaces.
- **Raw mapping:** provides a protocol-agnostic mapping option; the endpoint protocol must define the semantics and reliability requirements not supplied by that mapping.
- **UCIe.mem:** introduced in UCIe 4.0 for standardized on-package memory connectivity between an SoC and memory-logic chiplets.

A die-to-die PHY does not itself define CPU cache coherency. If coherent semantics are required, they must be provided by the upper protocol and system architecture.

### 4.3 Adapter / link layer

At a conceptual level, adapter/link functions make the protocol mapping operate over the physical link. Depending on protocol and revision, the design must account for:

- Transfer-unit or flit formation.
- Link-level flow control.
- Error detection and reliability mechanisms.
- Retry/recovery behavior where supported.
- Link initialization and state management.
- Width/rate and supported capability negotiation.
- Power-management coordination.

Do not infer exact flit bit fields, CRC polynomials, retry timers or state encodings from this overview. Those are revision- and profile-specific normative details.

### 4.4 PHY layer

The PHY is responsible for the electrical and timing behavior of the package link:

- Data lanes and lane mapping.
- Clocking/reference requirements appropriate to the profile.
- Sideband communication.
- Initialization and training support.
- Lane alignment/deskew and supported repair mechanisms.
- Electrical margin, error monitoring and power states.

The package profile matters. A short-reach advanced package and a longer-reach standard package do not have identical channel assumptions.

---

## 5. Mainband, sideband and package signals

The exact signal names and electrical definitions are specification-revision and profile dependent. Think in signal categories:

| Category | Purpose |
|---|---|
| Mainband transmit lanes | Carry high-throughput protocol data |
| Mainband receive lanes | Receive data from the peer die |
| Clocking/timing | Provide or recover timing according to the PHY profile |
| Sideband | Initialization, control, status and management functions |
| Reset/power controls | Establish safe startup and low-power behavior |
| Event/notification paths | Convey selected low-latency events where supported |

### 5.1 Why separate mainband and sideband?

The mainband is optimized for data throughput. Sideband mechanisms allow the two dies to coordinate link startup, capability exchange, management and recovery without requiring the mainband to be fully operational first.

**Engineering interpretation:** This separation simplifies the bootstrapping problem: the link needs a control path before the high-speed data path can be trained and trusted.

### 5.2 Physical design concerns

- Bump pitch and bump-map compatibility.
- Differential/single-ended electrical implementation as defined by the chosen profile.
- Return path and reference structures.
- Package trace length and impedance.
- Crosstalk and simultaneous-switching noise.
- Lane-to-lane skew.
- Power/ground bump allocation.
- ESD and latch-up constraints.
- Package warpage, die alignment and bond integrity.
- Thermal coupling between compute and memory dies.

Do not assume an external PCIe board channel model applies directly to an on-package UCIe link.

---

## 6. Conceptual link initialization and state lifecycle

The following is a teaching sequence, not a normative list of UCIe state names.

```mermaid
flowchart TD
  A[Power and reference conditions valid] --> B[Reset released safely]
  B --> C[Sideband communication available]
  C --> D[Discover peer capabilities and package profile]
  D --> E[Configure PHY parameters]
  E --> F[Mainband training]
  F --> G{Training successful?}
  G -- No --> H[Diagnose lane / clock / package / reset]
  H --> I[Repair, retry or lower supported configuration]
  I --> F
  G -- Yes --> J[Adapter and protocol link initialization]
  J --> K[System enumeration and address setup]
  K --> L[Operational traffic]
  L --> M{Error, power event or reset?}
  M -- No --> L
  M -- Yes --> N[Quiesce, notify, recover or retrain]
  N --> C
```

### 6.1 Bring-up dependencies

1. Power rails must be within the required range and sequence.
2. Reference clocks and internal PLLs must be stable where required.
3. Reset release must respect each die's clock and power domains.
4. Sideband communication must become available.
5. The dies must agree on compatible capabilities and profile.
6. PHY training must establish usable mainband communication.
7. Link/adapter initialization must complete.
8. Upper protocols and system address/route configuration must be enabled.
9. Health counters and error reporting should be checked before enabling full workload traffic.

### 6.2 Recovery cases

- One or more lanes fail training.
- Link enters a recovery or lower-performance configuration.
- CRC/retry/error counters rise.
- A die resets while its peer remains powered.
- Package temperature or voltage changes degrade margin.
- Power-management transitions interrupt a link.
- A protocol endpoint is not ready when the physical link becomes active.

A system-level design needs a policy for whether to retrain, degrade bandwidth, isolate a chiplet, fail over, reset the package or report a fatal fault.

---

## 7. Addressing, coherency and software integration

A multi-die package still needs a system-level address and ownership model.

### 7.1 Addressing

The system architect must define:

- Which die owns each physical address range.
- Which die contains each memory controller.
- How remote memory windows are exposed.
- How PCIe BARs and CXL windows are enumerated where used.
- How IOMMU translations and device stream identities are assigned.
- Which die is the home agent for coherent regions.
- How interrupts and error notifications reach the system controller.

### 7.2 Coherency

A die-to-die link is not automatically coherent.

For a coherent system, define:

- Cache-line ownership and home-node location.
- Snoop or directory routing.
- Ordering rules and barriers.
- Atomic-operation scope.
- Cache maintenance for non-coherent DMA.
- Error containment if one die becomes unavailable.

If CXL.cache or another coherent protocol is mapped across the link, coherency semantics belong to that protocol and its system integration, not to the physical lane itself.

### 7.3 Software boot and enumeration

A conceptual boot flow:

1. Primary boot ROM authenticates the package's expected chiplet inventory.
2. Management firmware discovers present dies and supported capabilities.
3. Die-to-die links initialize.
4. System firmware configures address windows and routing.
5. Memory controllers and coherent agents are enabled.
6. OS-visible resources are enumerated.
7. Drivers bind to compute, I/O and accelerator resources.

This is a possible architecture, not a mandated UCIe boot sequence.

---

## 8. UCIe evolution: what changed across revisions?

| Revision | Publicly documented emphasis |
|---|---|
| 1.0 (Mar 2022) | Standardized die-to-die PHY, protocol stack and software model; mappings include PCIe, CXL and streaming/raw use cases |
| 1.1 (Aug 2023) | Reliability and compliance improvements, broader usage and health-monitoring direction |
| 2.0 (Aug 2024) | Manageability/DFx architecture and 3D-package support |
| 3.0 (Aug 2025) | 48 GT/s and 64 GT/s, extended sideband reach and additional low-latency/manageability features |
| 4.0 (Nov 2026) | UCIe.mem, system-level manageability, trusted chiplet-state reporting, integrity-protected management, reset management and link-health reporting |

### 8.1 UCIe 4.0: why it matters

The consortium's November 12, 2026 announcement describes:

- Standardized on-package memory connectivity between SoCs and memory-logic chiplets.
- UCIe.mem using the existing UCIe PHY and adapter ecosystem.
- Up to 93.75% data efficiency for the stated memory-connectivity use case.
- Approximately 2.5 TB/s/mm die-edge bandwidth density.
- Optional power-optimized link profiles with a claimed 30–80% energy-efficiency improvement at 64 GT/s.
- Trusted Reporting of Chiplet State (TRoCS).
- Integrity-protected management communication.
- Enhanced reset management.
- Optional error notification and link-health monitoring.
- Backward-compatibility claims for earlier UCIe revisions.

These are consortium-published claims and feature descriptions, not guaranteed performance for every implementation. Actual results depend on package, lane count, profile, traffic, PHY implementation, power and thermal constraints.

**Important distinction:** UCIe.mem is a standardized on-package memory-link protocol. It is not the same thing as a DDR PHY, HBM DRAM device protocol or a complete memory controller. The memory-logic die and system must still define the actual memory organization, scheduling, protection and software-visible memory model.

---

## 9. Clock, reset and power across multiple dies

Multi-die integration makes clock and reset architecture a system problem.

### 9.1 Clock considerations

- Reference-clock source and distribution.
- Per-die PLL lock and clock-domain readiness.
- Clock-domain crossings between die-local fabrics and the die-to-die adapter.
- Clock gating and low-power entry/exit.
- Frequency changes and retraining requirements.
- Timestamp synchronization if cross-die latency measurement is required.

### 9.2 Reset considerations

- Package-level cold reset.
- Per-die reset.
- Link-domain reset.
- Protocol-layer reset.
- Reset while a peer die remains active.
- Recovery of outstanding transactions.
- Error-state and reset-cause retention.

A reset of one die must not silently orphan outstanding transactions or leave the peer believing that a remote memory or accelerator endpoint is still usable.

### 9.3 Power considerations

- Per-die power domains and power-good.
- Link low-power states.
- Runtime recalibration where supported.
- Thermal throttling.
- Emergency shutdown notification.
- Isolation of a failed or powered-down die.
- Coordinated power sequencing across stacked dies.

---

## 10. Security, trust and lifecycle management

A multi-vendor chiplet system expands the trust boundary.

Potential threats include:

- A counterfeit or substituted die.
- A chiplet with unexpected revision or configuration.
- Unauthorized debug/test access.
- Spoofed management status.
- Modified telemetry or health reports.
- Compromised firmware on a subordinate die.
- Data disclosure through an inter-die memory window.

UCIe 4.0's public announcement describes TRoCS and integrity-protected management channels as mechanisms for trusted state reporting and protected management communication.

A complete product still needs a system security architecture:

1. Establish an immutable or hardware-rooted trust anchor.
2. Authenticate chiplet identity and lifecycle state.
3. Authenticate firmware and configuration.
4. Restrict debug and test access by lifecycle state.
5. Protect management keys and key derivation.
6. Apply least-privilege access to memory and register windows.
7. Log security-relevant link and chiplet health events.
8. Define recovery when a chiplet fails authentication.

Do not assume that a trusted link automatically makes the attached chiplet trustworthy.

---

## 11. Test, DFT and known-good-die strategy

Testing must happen at several levels.

| Stage | Main objective |
|---|---|
| Wafer sort | Screen individual dies before packaging |
| Known-good-die test | Reduce the chance of assembling defective dies |
| Package test | Verify assembled die-to-die connectivity |
| Link test | Exercise lanes, training, error detection and recovery |
| System test | Validate cross-die traffic and system behavior |
| Field monitoring | Detect degradation and operational faults |

### 11.1 DFT questions

- Can each die be accessed independently before assembly?
- Is there a die-to-die loopback mode?
- Can a failing lane be identified?
- Is lane repair supported by the selected implementation/profile?
- Can test firmware read per-lane and per-link health?
- Can one die be isolated without corrupting other dies?
- Can package-level BIST test memory and interconnect paths?
- Is debug authenticated and lifecycle controlled?

UCIe 2.0 publicly describes a UCIe DFx Architecture (UDA) for test, telemetry and debug. UCIe 4.0 extends public manageability and trusted state reporting capabilities.

### 11.2 Yield calculation example

Assume four independently fabricated dies, each with a hypothetical 90% die yield.

[
P(\text{all four good}) = 0.9^4 = 0.6561
]

So the probability that all four are good before screening is approximately **65.61%**.

This is not final package yield. Known-good-die screening, repair, correlated process variation, assembly yield and package test all affect the final result.

**Interview point:** Chiplets do not magically eliminate yield loss. They change where yield loss occurs and create opportunities to screen and reuse known-good dies.

---

## 12. Bandwidth and performance calculations

### 12.1 Raw link bandwidth

For an illustrative link with:

- 16 data lanes,
- 64 GT/s per lane,
- one bit transferred per lane per transfer,
- full-duplex directions treated separately,

[
BW_{raw} = \frac{16 \times 64\;Gb/s}{8}
= 128\;GB/s
]

This is raw one-direction bandwidth under the stated assumptions. It is not a guaranteed UCIe configuration or payload throughput.

### 12.2 Apply a stated data-efficiency assumption

If, purely for illustration, the UCIe.mem use case achieved the consortium's stated 93.75% data efficiency:

[
BW_{payload} = 128 \times 0.9375 = 120\;GB/s
]

Do not apply this figure to every protocol mapping, package profile or workload. It is a published maximum for the specified memory-connectivity context.

### 12.3 Die-edge bandwidth density

Using the consortium's approximate 2.5 TB/s/mm figure as an idealized upper-bound illustration:

[
L_{edge} = \frac{1\;TB/s}{2.5\;TB/s/mm}
= 0.4\;mm
]

This does not mean a complete 1-TB/s system can be built with only 0.4 mm of practical package edge. Real designs need power/ground bumps, routing escape, redundancy, spacing, thermal and package constraints.

### 12.4 Latency budget

A remote memory request may include:

- Source-die NoC traversal.
- Adapter buffering.
- Die-to-die transport.
- Destination adapter.
- Memory-controller queueing.
- Memory device latency.
- Return transport and source-die completion.

A short physical link does not guarantee low end-to-end latency if queues, protocol conversion or memory scheduling dominate.

---

## 13. Verification strategy

### 13.1 Block-level verification

- Protocol mapping correctness.
- Adapter flow-control and credit behavior.
- Error detection and recovery.
- Sideband request/response behavior.
- PHY training and lane alignment.
- Reset and power-state transitions.
- Capability negotiation and unsupported-feature handling.

### 13.2 Multi-die subsystem verification

- Back-to-back reads and writes.
- Multiple virtual channels or traffic classes where supported.
- Out-of-order responses and transaction IDs where applicable.
- Protocol errors and retry/recovery.
- Link retraining during traffic.
- One-die reset while the peer is active.
- Clock frequency change and low-power transitions.
- Security and lifecycle-state violations.
- Memory ordering and coherency across dies.

### 13.3 System-level verification

- Address routing across multiple dies.
- CXL/PCIe/streaming traffic coexistence.
- Memory bandwidth under contention.
- QoS and real-time latency.
- Interrupt delivery and error containment.
- Thermal throttling and emergency shutdown.
- Firmware enumeration and failure recovery.
- Chiplet substitution and compatibility testing.

### 13.4 Useful assertions and scoreboards

Write properties around the implementation contract, not guessed protocol internals:

- No transaction is silently dropped.
- A request is not completed twice.
- Link-down prevents new traffic from being accepted.
- Outstanding transactions are drained or explicitly aborted on reset.
- Error counters are sticky or clear according to the register contract.
- An unauthenticated die cannot access protected resources.
- Flow-control state never permits buffer overflow.
- Recovery eventually succeeds or reports a bounded fatal failure.

Exact SVA depends on the RTL interface and selected specification revision.

---

## 14. Post-silicon debug and failure signatures

| Symptom | Candidate domains | Evidence to collect |
|---|---|---|
| Link never trains | Reset, reference clock, package, sideband, PHY | Power-good, reset trace, clock status, training log |
| Link trains at reduced width | Lane defect, bump/route, PHY margin | Per-lane status, repair records, margin data |
| High retry/error count | SI, crosstalk, skew, voltage, thermal | Error counters, voltage/temperature sweep |
| Intermittent data corruption | Protocol mapping, retry, ordering, memory path | End-to-end CRC, transaction trace, memory ECC |
| Good bandwidth but high latency | Queueing, arbitration, protocol conversion | Queue depth, latency histogram, QoS counters |
| One die disappears after reset | Reset coordination, power sequencing, management | Per-die reset cause, link state, power-good |
| Security state mismatch | Identity, firmware, lifecycle, management channel | Attestation log, signed inventory, trust-state report |
| Failure only at high temperature | Package, bump, PHY margin, thermal coupling | Thermal map, lane margin, error-rate trend |

### 14.1 Practical debug workflow

1. Reproduce with a deterministic workload.
2. Determine whether failure is die-local, link-local, package-level or system-level.
3. Capture both endpoint logs and synchronized timestamps.
4. Read lane/link error counters before clearing them.
5. Compare voltage, frequency and temperature conditions.
6. Reduce traffic and isolate one protocol mapping.
7. Test loopback or a known-good partner die if available.
8. Inspect package/board/thermal evidence.
9. Form one falsifiable hypothesis at a time.
10. Add a regression test for the confirmed root cause.

---

## 15. Practical capstone case study

### System

Build a hypothetical package with:

- Compute die: CPU cluster and system cache.
- Accelerator die: NPU and local SRAM.
- I/O die: PCIe, Ethernet, USB and external DDR interfaces.
- Memory-logic die: on-package memory interface.
- UCIe links between the relevant dies.

### Engineering tasks

1. Decide the die partition and justify each boundary.
2. Choose package technology for each connection.
3. Decide which traffic uses PCIe, CXL, streaming, raw or UCIe.mem mapping.
4. Create a link width/rate and bandwidth budget.
5. Draw address windows and memory ownership.
6. Define coherency and DMA ownership rules.
7. Build per-die clock, reset and power dependency graphs.
8. Define die identity and secure boot/attestation policy.
9. Create a known-good-die and package-test strategy.
10. Define training, recovery and failure-containment policy.
11. Write a UVM/system-level test plan.
12. Create a post-silicon lane-margin and thermal characterization plan.

### Deliverables

- Package block diagram.
- Die partition rationale.
- Protocol/link matrix.
- Address and memory ownership map.
- Clock/reset/power matrix.
- Security and lifecycle matrix.
- Verification plan and coverage model.
- DFT/known-good-die plan.
- Bandwidth/latency spreadsheet.
- Silicon debug and release checklist.

---

## 16. Interview questions

1. Why would you split a monolithic SoC into chiplets?
2. What is the difference between an MCM, 2.5D and 3D package?
3. Why can different chiplets use different process nodes?
4. What problem does UCIe solve that proprietary die-to-die links do not solve?
5. Explain the UCIe protocol, adapter and PHY responsibilities.
6. Does UCIe itself guarantee cache coherency?
7. What is the difference between PCIe, CXL, streaming, raw and UCIe.mem mappings?
8. Why is sideband communication important before mainband training?
9. How would you debug a link that trains at reduced width?
10. Why does a multi-die system need system-level reset management?
11. What is known-good-die testing, and why is it important?
12. How would you verify a chiplet from a second vendor?
13. What additional security concerns arise when multiple dies share a package?
14. What is the difference between raw link bandwidth and usable payload bandwidth?
15. How would you isolate a coherency failure from a physical-link failure?

---

## 17. Hands-on exercises

### Exercise A — Link bandwidth calculator

Write a Python script that accepts lane count, transfer rate and an explicitly stated efficiency. Calculate raw and effective one-direction bandwidth. Do not hardcode 93.75% as a universal value.

### Exercise B — Package trade-off

Compare organic MCM, silicon interposer, embedded bridge and 3D hybrid bonding for a CPU + NPU + memory design. Score cost, bandwidth, thermal, test and manufacturing risk.

### Exercise C — Link lifecycle model

Implement a conceptual SystemVerilog state machine for reset, sideband-ready, training, active, recovery and disabled. Add assertions for no traffic before link-active and bounded recovery failure.

### Exercise D — Known-good-die plan

Create wafer-sort and package-test coverage for compute, I/O and memory chiplets. Include die identity, scan, memory BIST, link loopback and telemetry.

### Exercise E — Multi-die failure report

Investigate a simulated link that fails only at high temperature and high traffic. Produce a root-cause report separating package SI, PHY margin, adapter flow control and protocol mapping hypotheses.

---

## 18. Authoritative references and further reading

### Primary standards and consortium sources

1. [UCIe Consortium — Specifications and revision summaries](https://www.uciexpress.org/specifications)
2. [UCIe Consortium — Press releases and revision history](https://www.uciexpress.org/press-releases)
3. [UCIe 4.0 announcement, November 12, 2026 (official PDF)](https://www.uciexpress.org/_files/ugd/0c1418_970201e6ba294a0fa690ae864082fc46.pdf)
4. [CXL Consortium — Specifications](https://computeexpresslink.org/)
5. [PCI-SIG — Specifications](https://pcisig.com/specifications)

### Packaging and historical references

6. [TSMC CoWoS technology](https://3dfabric.tsmc.com/english/dedicatedFoundry/technology/cowos.htm)
7. [Intel EMIB technology brief](https://www.intel.com/content/dam/www/central-libraries/us/en/documents/2025-07/emib-product-brief.pdf)
8. [Intel — History and inventor of EMIB, May 2026](https://www.intel.com/content/www/us/en/newsroom/news/corporate/meet-the-inventor-of-emib.html)
9. [DARPA CHIPS program kickoff, August 25, 2017](https://www.darpa.mil/news/2017/microelectronics-revolution)
10. [AMD EPYC and NUMA architecture white paper](https://www.amd.com/content/dam/amd/en/documents/epyc-business-docs/white-papers/AMD-Optimizes-EPYC-Memory-With-NUMA.pdf)
11. [APNIC — Chiplets: the inevitable transition, November 7, 2023](https://blog.apnic.net/2023/11/07/chiplets-the-inevitable-transition/)

### Source discipline

- The UCIe 4.0 release date and feature summary are based on the consortium's public announcement.
- UCIe performance figures are consortium-published maximum/claimed figures, not guaranteed product results.
- The lesson intentionally avoids reproducing restricted specification tables, exact flit bit layouts, proprietary register maps or implementation secrets.
- Package-specific and vendor-specific behavior is labeled as an example, not a normative UCIe requirement.
- Before implementing silicon, obtain the applicable specification revision and licensed design documentation through the appropriate standards and IP channels.

---

## Final engineering takeaway

Chiplet architecture changes the unit of SoC design from a single die to a package-level system. Successful designs must co-optimize die partitioning, protocol, PHY, package, power, thermal, test, security and software. UCIe provides an important interoperability foundation, while system-level correctness remains the responsibility of the complete product architecture.
