# Lesson 38 — Complete SoC Engineering Capstone
## A reference multimedia/compute SoC from architecture contract to silicon signoff

**Curriculum:** SoC Basics-to-Masterclass · Session 38 of 38  
**Planned duration:** 60 minutes, followed by a capstone design/review exercise  
**Prerequisites:** Lessons 01–37  
**Deliverable:** A coherent, reviewable engineering release package—not a vendor-specific RTL implementation and not a claim that a fabricated chip has been built.

> **Capstone objective:** Demonstrate that the learner can connect IP-level protocol knowledge to system architecture, integration contracts, bandwidth and latency budgets, clock/reset/power dependencies, software enablement, verification evidence, post-silicon validation and release risk. All numerical values below are illustrative design assumptions. Replace them with selected IP data sheets, implementation limits and measured results before using them in a real project.

---

## 60-minute plan

| Time | Module | Required outcome |
|---:|---|---|
| 0–6 min | Product definition and historical rationale | Convert product needs into measurable system requirements |
| 6–14 min | Reference architecture and IP contracts | Establish initiators, targets, fabrics and ownership boundaries |
| 14–23 min | Address, memory, coherency and data movement | Produce address map, DMA/IOMMU model and bandwidth budget |
| 23–31 min | Clock, reset, power and security | Define dependency, isolation and recovery rules |
| 31–39 min | Firmware, boot and OS integration | Establish stable hardware/software contracts |
| 39–48 min | Verification and validation strategy | Map requirements to tests, coverage and silicon measurements |
| 48–55 min | Failure investigation and release gates | Build reproducible debug and signoff evidence |
| 55–60 min | Architecture review | Defend trade-offs, assumptions and unresolved risks |

## 1. Product brief: define the system before drawing the SoC

### Reference product

Design a hypothetical multimedia/edge-compute SoC with:

- Application CPU cluster for OS, control and application workloads.
- Real-time/control processor or microcontroller for deterministic sequencing.
- Audio subsystem: eight-channel capture, playback, serial audio interfaces and DSP.
- Camera subsystem: two CSI-2 sensor inputs and an ISP.
- Display controller with multiple planes and an external display interface.
- GPU and NPU accelerators.
- DDR/LPDDR memory subsystem.
- PCIe and Ethernet connectivity.
- eMMC/UFS boot or bulk storage.
- USB, I2C/I3C, SPI, UART, GPIO and timers.
- Security controller, hardware Root of Trust and DMA isolation.
- JTAG/debug/trace with lifecycle-controlled access.

This is a teaching architecture, not a claim about any commercial chip.

### Turn product statements into measurable requirements

Avoid vague requirements such as “high bandwidth”, “low latency” or “low power”. Write measurable statements with conditions and acceptance criteria.

| Requirement ID | Requirement | Example acceptance form |
|---|---|---|
| SYS-PERF-001 | Sustain concurrent multimedia traffic | No loss/underflow during defined workload and duration |
| SYS-AUD-001 | Audio capture continuity | Zero unexplained XRUNs during stress and clock/power tests |
| SYS-CAM-001 | Camera frame integrity | No unreported CRC/ECC/sequence errors at specified mode |
| SYS-DISP-001 | Display continuity | No FIFO underflow or missed frame deadline |
| SYS-MEM-001 | Memory service | Meet average bandwidth and worst-case service-latency budgets |
| SYS-SEC-001 | DMA isolation | Unauthorized stream access faults without corrupting protected memory |
| SYS-BOOT-001 | Secure boot | Invalid signature and rollback image are rejected |
| SYS-REC-001 | Recovery | Defined reset/fault returns system to a documented safe state |
| SYS-DBG-001 | Debug lifecycle | Production lifecycle blocks unauthorized invasive debug |

For every requirement record: source, owner, stimulus, observable result, measurement point, tolerance, test conditions, pass criterion and linked evidence artifact.

### Historical and design-rationale context

SoCs evolved from collections of processor, memory and peripheral blocks connected by relatively simple buses into heterogeneous systems with many autonomous initiators, coherent caches, accelerators, high-speed I/O and multiple power/clock domains.

The architectural response was not one universal bus. Different traffic classes require different trade-offs:

- APB remains useful for low-bandwidth register access.
- AHB and AXI support different performance/complexity points.
- AXI separates address, data and response channels to allow concurrency.
- ACE and CHI add system-level coherency mechanisms where required.
- Streaming interfaces decouple producers and consumers from memory-mapped transactions.
- NoCs scale connectivity and physical placement beyond a single shared bus.

**Documented fact:** Arm describes AMBA as a family spanning APB, AHB, AXI and CHI; CHI separates protocol, network and link layers and uses packet-based communication.  
**Engineering interpretation:** A mixed-fabric SoC is usually easier to optimize than forcing all endpoints through a single topology. The exact split is a PPA, verification and software-maintenance decision, not a universal rule.

Reference: [Arm AMBA specifications](https://www.arm.com/architecture/system-architectures/amba/amba-specifications), [AMBA CHI overview](https://www.arm.com/architecture/system-architectures/amba/amba-5).

## 2. Reference architecture

```mermaid
flowchart TB
  subgraph Compute
    CPU[Application CPU cluster]
    MCU[Real-time control CPU]
    GPU[GPU]
    NPU[NPU]
    DSP[Audio DSP]
  end
  subgraph Media
    CAM[CSI-2 receivers and ISP]
    AUD[Audio interfaces and FIFOs]
    DISP[Display planes and CRTC]
  end
  subgraph Fabric
    CNI[Coherent interconnect]
    NOC[System NoC / AXI fabric]
    PERI[APB peripheral bridge]
  end
  subgraph Memory
    LLC[System cache where justified]
    DDR[DDR / LPDDR controller and PHY]
    SRAM[Boot SRAM / local scratchpads]
  end
  subgraph IO
    PCIE[PCIe]
    ETH[Ethernet]
    USB[USB]
    STO[Storage controller]
    CTRL[I2C / I3C / SPI / UART / GPIO]
  end
  subgraph Platform
    SEC[Root of Trust / firewalls / IOMMU]
    PMU[Clock, reset and power manager]
    DBG[Debug and trace]
  end
  CPU --> CNI
  MCU --> NOC
  GPU --> NOC
  NPU --> NOC
  DSP --> NOC
  CNI --> NOC
  CAM --> NOC
  AUD --> NOC
  DISP --> NOC
  PCIE --> NOC
  ETH --> NOC
  USB --> NOC
  STO --> NOC
  NOC --> LLC
  LLC --> DDR
  NOC --> DDR
  CPU --> SRAM
  NOC --> PERI
  PERI --> CTRL
  SEC -. policy .-> NOC
  PMU -. controls .-> Compute
  PMU -. controls .-> Media
  PMU -. controls .-> IO
  DBG -. observes .-> Compute
  DBG -. observes .-> Fabric
```

The diagram is conceptual. A real implementation may place some endpoints on dedicated ports, separate real-time and best-effort fabrics, use coherent or non-coherent paths selectively, or connect PHY/controller blocks through protocol-specific bridges.

### Initiators, targets and traffic classes

Create a master/initiator inventory before selecting NoC ports.

| Initiator | Traffic class | Coherency expectation | Main concern |
|---|---|---|---|
| CPU cluster | Mixed control and bulk | Usually coherent within its domain | Ordering, latency, atomics |
| DSP | Streaming and control | Often non-coherent DMA plus local memory | Deterministic service |
| GPU | Large read/write bursts | Implementation-dependent | Bandwidth and locality |
| NPU | Tiled tensor traffic | Often explicit buffers/local SRAM | Sustained bandwidth |
| Camera ISP | Real-time frame writes | Usually DMA ownership protocol | No dropped lines/frames |
| Display fetch | Deadline-driven reads | Scanout buffer ownership | Worst-case service latency |
| Audio DMA | Small periodic transfers | DMA API ownership rules | FIFO underflow/overflow |
| PCIe/Ethernet | Bursty external traffic | IOMMU and cache policy required | Isolation and backpressure |

For each initiator document: bus protocol, width, frequency, maximum outstanding requests, burst limits, address width, security attributes, stream ID, QoS encoding, reset behavior, error response, clock domain and power domain.

### Integration contract template

Every IP integration package should contain:

1. Exact IP name, revision, configuration and parameter set.
2. Protocol interfaces and supported feature subset.
3. Address apertures, alignment, access permissions and reset values.
4. Clock inputs, permitted ratios, clock-stop behavior and CDC assumptions.
5. Reset inputs, assertion/release requirements and reset dependencies.
6. Power domain, isolation, retention and wake requirements.
7. Interrupt outputs, polarity, trigger type and routing.
8. DMA ports, address width, coherency, IOMMU stream IDs and maximum burst.
9. Security attributes, firewall policy and debug restrictions.
10. Error reporting, counters, trace hooks and recovery behavior.
11. Firmware/driver ABI, device-tree properties and compatibility constraints.
12. Verification collateral, known limitations, errata and acceptance tests.

**Rule:** An IP is not integration-ready because its RTL compiles. Its interface, reset, power, software and verification contracts must also be reviewed.

## 3. Address map, memory ownership and coherency

### Example 40-bit physical address map

This is an illustrative map only; actual apertures must be aligned to implementation decode, boot ROM requirements and platform reserved regions.

| Region | Example base | Example size | Purpose |
|---|---:|---:|---|
| Boot ROM | 0x0000_0000 | 1 MiB | Immutable boot |
| Boot SRAM | 0x0010_0000 | 2 MiB | Early firmware and secure scratch |
| Peripheral window | 0x1000_0000 | 256 MiB | APB-mapped control registers |
| PCIe ECAM | 0x4000_0000 | 256 MiB | Configuration aperture example |
| Accelerator local SRAM aperture | 0x5000_0000 | 16 MiB | Optional CPU-visible debug/programming window |
| DDR | 0x8000_0000 | 8 GiB | Main system memory |

Address width is not the same as implemented address space. Document aliases, interleave hashing, secure aliases, remap windows, IOVA spaces and reserved holes.

### Example peripheral register sub-map

| Block | Base offset | Window |
|---|---:|---:|
| Clock/reset controller | 0x0000_0000 | 64 KiB |
| Interrupt controller | 0x0001_0000 | 64 KiB |
| GPIO/pinctrl | 0x0002_0000 | 64 KiB |
| I2C/I3C/SPI/UART | 0x0003_0000 | 256 KiB |
| Audio subsystem | 0x0007_0000 | 128 KiB |
| Camera/ISP | 0x0009_0000 | 256 KiB |
| Display | 0x000D_0000 | 128 KiB |
| Debug/trace | 0x000F_0000 | 64 KiB |

The map must define reserved offsets, access widths, endianness, reset values, read side effects, write-one-to-clear semantics, security permissions and version discovery.

### Address translation and DMA

Keep these address types distinct:

- CPU virtual address: used by software.
- CPU physical address: system physical memory address after CPU translation.
- DMA/bus address: address presented by a device to the interconnect.
- IOVA: device-visible virtual address translated by an IOMMU/SMMU.
- MMIO resource address: physical register aperture mapped by the OS.

Do not assume these values are numerically equal. The Linux DMA API explicitly distinguishes CPU virtual, physical and DMA addresses. An IOMMU can translate device addresses and isolate device access.

References: [Linux DMA API HOWTO](https://docs.kernel.org/core-api/dma-api-howto.html), [Linux IOMMU overview](https://docs.kernel.org/driver-api/iommu.html).

### Coherency and ownership protocol

For each buffer, define one of the following:

- Hardware coherent: interconnect/cache-coherency protocol maintains the required visibility.
- Streaming DMA mapping: software maps/synchronizes ownership using the platform DMA API.
- Coherent allocation: platform-specific coherent allocation contract.
- Device-local memory: explicit copy or peer-transfer contract.

Never invent cache flushes based only on observed behavior. Follow the operating-system DMA API and the actual hardware coherency topology.

Example producer-consumer sequence:

1. CPU allocates/maps a DMA buffer.
2. Driver programs descriptor and DMA address.
3. Driver executes required memory ordering before ringing the doorbell.
4. Device reads/writes the buffer.
5. Device writes completion/status.
6. Interrupt or polling reports completion.
7. Driver synchronizes/unmaps according to DMA direction and API.
8. CPU consumes the data.

A descriptor ownership bit alone does not automatically provide memory ordering or cache maintenance.

## 4. Bandwidth, latency and QoS budget

### Illustrative traffic matrix

| Client | Assumed average traffic |
|---|---:|
| Two camera paths, unpacked RAW16 | 1.0 GB/s |
| 4K60 display scanout | 2.0 GB/s |
| Eight-channel audio and processing | 0.05 GB/s |
| NPU | 3.0 GB/s |
| GPU | 2.0 GB/s |
| PCIe/Ethernet aggregate | 1.5 GB/s |
| CPU and miscellaneous | 0.8 GB/s |
| **Total** | **10.35 GB/s** |

These are not standard-defined requirements. They are a workload model to be replaced by measured or vendor-specified values.

Assume a 64-bit DDR interface at 3200 MT/s:

[
BW_{raw} = 8 bytes 	imes 3.2 	imes 10^9 = 25.6 GB/s
]

At an assumed 70% sustainable efficiency:

[
BW_{usable}=25.6 	imes 0.70 = 17.92 GB/s
]

Average bandwidth headroom:

[
17.92 - 10.35 = 7.57 GB/s
]

This does **not** prove real-time correctness. Average bandwidth hides burst alignment, bank conflicts, refresh, read/write turnaround, row misses, arbitration, page policy, outstanding limits and other clients.

### Latency budget method

For each real-time client, define:

- Production/consumption rate.
- FIFO depth and watermark.
- Maximum tolerable memory-service gap.
- Request generation interval.
- Maximum outstanding transactions.
- Worst-case interconnect arbitration delay.
- DDR controller scheduling delay.
- Refresh and power-state exit contribution.
- Error/retry behavior.

Example: an audio stream consumes 1.536 MB/s and has 4 KiB of usable FIFO headroom.

[
T_{gap} = rac{4096 bytes}{1.536 	imes 10^6 bytes/s}
approx 2.667 ms
]

This is the idealized maximum no-service interval before consuming the entire 4 KiB. Real design margin must reserve space for synchronization uncertainty, burst granularity, FIFO thresholds, interrupt/firmware delay and simultaneous traffic.

### QoS policy table

| Traffic | Policy intent | Validation metric |
|---|---|---|
| Audio | Tight bounded service gap | Maximum FIFO occupancy excursion/XRUN count |
| Display | Deadline-bound read service | Underflow and line-deadline misses |
| Camera | Sustained write service | Dropped lines/frames and FIFO overflow |
| NPU/GPU | High throughput, generally elastic | Effective bandwidth and utilization |
| PCIe/Ethernet | Fair burst service with isolation | Throughput, tail latency and starvation |
| CPU control | Low latency for critical MMIO | Register access latency |

QoS field values are implementation-specific. Verify mapping from requester to NoC class, arbitration policy, aging/starvation behavior and end-to-end propagation.

## 5. Clock, reset and power architecture

### Clock-domain inventory

Create a clock table with source, nominal rate, tolerance, jitter requirement, consumers, power domain, reset domain and test/measurement access.

| Clock domain | Typical consumers | Key review item |
|---|---|---|
| AON/reference | PMU, wake logic, RTC | Must survive selected low-power states |
| CPU PLL | CPU cluster/cache | DVFS and safe frequency switching |
| System/NoC | Fabric and memory paths | CDC and bandwidth at each OPP |
| DDR PHY | Controller/PHY interface | Training and timing relationship |
| Audio PLL | I2S/TDM/SoundWire/DSP | Sample-rate accuracy and jitter |
| Camera/display PLL | Sensor/display pixel/PHY clocks | Link/pixel timing |
| High-speed PHY refclocks | PCIe/USB/Ethernet/UFS | Reference tolerance and SSC policy |

A clock name in a register map is not a clock architecture. Review generated clocks, mux select sequencing, gating, reset release, CDC, clock monitors and behavior when a PLL fails to lock.

### Reset dependency graph

```mermaid
flowchart TD
  POR[Power-on reset] --> AON[AON reset controller]
  AON --> PLL[PLL and reference clock checks]
  PLL --> FAB[Fabric and memory reset release]
  FAB --> CPU[CPU subsystem release]
  FAB --> IO[Peripheral and DMA reset release]
  CPU --> FW[Boot firmware]
  FW --> DDR[DDR training and memory test]
  DDR --> MEDIA[Camera, audio, display enable]
  FW --> PCIE[PCIe and Ethernet initialization]
  FAULT[Watchdog / software / thermal fault] --> QUIESCE[Quiesce and isolate affected clients]
  QUIESCE --> LOCAL[Local reset or subsystem recovery]
```

This is a dependency example, not a universal reset order. The implementation must define which logic is safe before DDR, which reset is asynchronous, how release is synchronized per domain, and what state survives each reset class.

### Power-state transition contract

For every power-down sequence:

1. Prevent new work submissions.
2. Stop or drain transactions.
3. Resolve DMA ownership and outstanding writes.
4. Quiesce coherent agents and cache maintenance.
5. Save required state or confirm retention.
6. Assert isolation at the specified boundary.
7. Apply power switch sequencing and acknowledge power-good.
8. Gate clocks only when safe.
9. On wake, restore rails/clocks and wait for stability.
10. Release reset/isolation in the documented order.
11. Restore context and verify device-ready status.
12. Resume traffic and check first transaction.

Use UPF and the implementation's power controller contract. A software driver must not be expected to infer an undocumented hardware power sequence.

## 6. Security architecture and fault containment

Define a security matrix for every initiator-target pair.

| Initiator | Secure ROM/key region | OS memory | Peripheral registers | Debug |
|---|---|---|---|---|
| Boot ROM | Allowed | Controlled | Boot-required subset | Lifecycle policy |
| Secure CPU | Policy-controlled | Allowed by mapping | Policy-controlled | Authenticated |
| Non-secure CPU | Denied | Allowed | Whitelisted | Restricted |
| NPU/DSP DMA | Denied | IOMMU-mapped buffers | No arbitrary access | No invasive access |
| PCIe/Ethernet DMA | Denied | IOMMU-mapped buffers | No arbitrary access | Restricted |

For each DMA engine test: valid mapping, unmapped IOVA, permission violation, page boundary, stale translation, stream-ID mismatch, reset during outstanding access and malicious descriptor content.

A firewall should fail closed where specified, record useful fault metadata and avoid turning one misbehaving client into system-wide corruption.

## 7. Boot and software integration

### Boot stages

```mermaid
flowchart TD
  R[Reset vector] --> ROM[Immutable ROM]
  ROM --> AUTH[Authenticate next stage]
  AUTH --> SRAM[Initialize SRAM and essential clocks]
  SRAM --> DDR[DDR PHY/controller init and memory test]
  DDR --> BL[Trusted bootloader]
  BL --> DT[Describe hardware resources]
  DT --> OS[Kernel and drivers]
  OS --> SUB[Subsystems and runtime services]
  SUB --> APP[Application workloads]
```

At each stage define:
- Executing CPU and privilege/security state.
- Available memory and stack.
- Available clocks and peripherals.
- Authentication and rollback policy.
- Error reporting and recovery route.
- Watchdog ownership.
- Handoff ABI and image format.

### Firmware/OS contract

Use stable, reviewable interfaces:

- Device Tree or ACPI description appropriate to the platform.
- Documented compatible/revision matching.
- Clock, reset, regulator, interrupt and DMA resources.
- IOMMU stream IDs and DMA masks.
- Power-management and wakeup capabilities.
- Register definitions with side-effect semantics.
- Firmware mailbox/IPC ABI and versioning.
- Error counters, trace and health telemetry.

Linux Device Tree bindings describe hardware, not the current driver's implementation preferences. The kernel binding guidance emphasizes complete constraints and ABI stability. See [Writing Device Tree bindings](https://www.kernel.org/doc/html/latest/devicetree/bindings/writing-bindings.html).

## 8. Verification and validation plan

### Verification pyramid

| Level | Main objective | Example evidence |
|---|---|---|
| IP block | Local protocol/state correctness | UVM, assertions, formal |
| Subsystem | Multi-IP interaction | DMA + FIFO + IRQ + reset tests |
| Fabric | Ordering, QoS, deadlock and errors | Traffic stress, protocol monitors |
| Full chip | Boot, power, security and concurrency | Firmware-driven system tests |
| Emulation/FPGA | Long software scenarios | Workload logs and trace |
| Silicon validation | Real electrical/timing/board behavior | Lab captures, counters, margin data |
| Compliance | External specification interoperability | Authorized compliance reports |

### Requirement-to-evidence traceability

Each requirement should link to:
- Architecture decision and owner.
- RTL/specification requirement.
- Verification plan and test ID.
- Assertion/formal property where applicable.
- Coverage item or proof result.
- Emulation/FPGA test if applicable.
- Silicon test and measurement configuration.
- Result, logs, trace and board/SKU identity.
- Defect/waiver and residual risk.

Coverage percentage is not a substitute for requirement closure. A test marked PASS without configuration, software version, board revision and evidence location is not reproducible evidence.

### Cross-IP stress matrix

| Scenario | Concurrent activity | Primary checks |
|---|---|---|
| STRESS-01 | Camera + display + NPU | DDR QoS, FIFO deadlines, frame integrity |
| STRESS-02 | Audio capture + PCIe DMA + Ethernet | Audio continuity, DMA isolation, tail latency |
| STRESS-03 | CPU cache traffic + non-coherent DMA | Ownership, barriers, cache maintenance |
| STRESS-04 | Runtime suspend during idle media | Quiescence, retention, wake and first-frame correctness |
| STRESS-05 | Thermal/DVFS transition under load | Clock switching, timing, throughput and recovery |
| STRESS-06 | Malformed DMA descriptor | IOMMU/firewall fault, no memory corruption |
| STRESS-07 | Local reset while other clients active | Isolation, reset containment and service restoration |
| STRESS-08 | Storage update interrupted by reset | Atomicity, authenticated recovery and rollback protection |

### Example SVA properties to adapt

The following are illustrative protocol checks. Bind them to the actual interface and reset semantics; they are not a complete AXI compliance suite.

```systemverilog
// A source must keep VALID and payload stable while stalled.
property p_hold_until_handshake;
  @(posedge aclk) disable iff (!aresetn)
    valid && !ready |=> valid && $stable(payload);
endproperty
assert property (p_hold_until_handshake);

// A completion must correspond to an outstanding request.
// outstanding_count is a verification-model variable.
property p_no_spurious_completion;
  @(posedge aclk) disable iff (!aresetn)
    completion |-> (outstanding_count > 0);
endproperty
assert property (p_no_spurious_completion);

// A protected access must not be accepted for a denied request.
// "accepted" and "denied" must be defined for the actual firewall interface.
property p_denied_request_not_forwarded;
  @(posedge aclk) disable iff (!aresetn)
    denied |-> !forwarded;
endproperty
assert property (p_denied_request_not_forwarded);
```

Also check liveness with bounded assumptions: requests eventually receive a response only if the environment and arbitration contract guarantee progress. Do not assert impossible unconditional liveness over a fabric that permits backpressure indefinitely.

## 9. Post-silicon debug playbook

### Failure investigation sequence

1. Preserve the original failure and avoid changing multiple variables.
2. Record silicon lot/stepping, board revision, rails, clocks, temperature, firmware, OS and workload.
3. Identify the earliest failing milestone, not merely the final timeout.
4. Capture relevant counters, trace, interrupts, error registers and buffer state.
5. Form competing hypotheses across power, clock, reset, protocol, DMA, memory, software and external device.
6. Design one experiment that distinguishes hypotheses.
7. Change one controlled variable and repeat enough times to quantify reproducibility.
8. Minimize the failing workload.
9. Compare against a known-good configuration or stepping.
10. Establish root cause with direct evidence or clearly label the remaining uncertainty.
11. Implement a fix/workaround and add a regression test.
12. Assess collateral impact, security, performance, power and corner cases.
13. Publish a defect report and update errata/release risk.

### Example failure signature matrix

| Symptom | First evidence to collect | Candidate domains |
|---|---|---|
| No JTAG response | TCK/TMS/TDI/TDO, reset, chain voltage | Board, pad mux, TAP reset, lifecycle |
| ROM hangs | PC/trace, reset cause, ROM status | Boot straps, OTP, clock, security |
| DDR training fails | PHY status, training phase, rail/refclock | SI/PI, topology, timing, reset |
| PCIe falls back in speed | LTSSM, equalization, receiver errors | Refclock, channel, PHY, partner |
| Audio XRUN | FIFO level, DMA position, NoC latency | DMA, clocks, DDR QoS, IRQ |
| Camera CRC/ECC errors | Lane status, packet counters, scope | Sensor timing, PHY, lane mapping |
| Display underflow | FIFO watermark, fetch latency, vblank | Memory QoS, burst policy, timing |
| NPU result mismatch | Tensor addresses, precision, SRAM ECC | Compiler, DMA, coherency, compute |
| Rare corruption | ECC syndrome, address, requester ID | Memory, CDC, reset, DMA, SI |
| Only fails after suspend | PMU trace, isolation/retention status | Wake order, context restore, reset |

### Evidence bundle

Every failure bundle should include:
- Unique test/run ID and timestamp.
- Silicon and board identity.
- Firmware, bootloader, kernel and driver revisions.
- Device-tree/ACPI and configuration hashes.
- Voltage, current, clock and temperature telemetry.
- Test parameters, random seed and workload hash.
- Register snapshots before/after failure.
- Trace, logic analyzer, oscilloscope or protocol capture.
- Counter deltas and relevant memory/FIFO snapshots.
- Reproduction rate and known-good comparison.
- Hypotheses, experiment history and conclusion confidence.

Never store secrets, production keys, personal data or unrestricted memory dumps in a public bug bundle.

## 10. Capstone release gates

A release decision should be based on explicit gates, not a single “all tests pass” statement.

| Gate | Required evidence | Exit condition |
|---|---|---|
| G0 Architecture | Requirements, topology, address map, contracts | Cross-functional architecture approval |
| G1 IP readiness | IP configuration, integration and errata review | No unresolved blocking contract gaps |
| G2 RTL readiness | UVM, assertions, formal, CDC/RDC, lint | Agreed verification closure and waivers |
| G3 Integration readiness | Boot, register, clock/reset/power, security | Integrated system can execute controlled tests |
| G4 Emulation/FPGA | Firmware and long-run workloads | Critical scenarios stable; known gaps recorded |
| G5 First silicon | Power-on, debug, boot and memory | Basic platform milestones pass |
| G6 Feature validation | IP, subsystem and concurrent stress | Requirements pass with reproducible evidence |
| G7 Characterization | PVT, performance, margin and reliability inputs | Operating envelope and guardbands approved |
| G8 Release | Defect disposition, errata, documentation | Residual risks accepted by accountable owners |

A waiver must identify the requirement, reason, evidence, impact, workaround, affected configurations, owner and expiry/revisit trigger.

## 11. Practical capstone labs

### Lab A — Build the integration workbook
Create machine-readable tables for IP inventory, initiator/target matrix, address map, clock/reset/power domains, interrupts, DMA stream IDs, security policy and ownership. Check for duplicate addresses, missing clocks, missing reset dependencies and unassigned interrupts.

### Lab B — Build a bandwidth and latency model
Implement a spreadsheet or Python model with:
- Per-client read/write traffic.
- Burst size and outstanding limits.
- Average and peak rate.
- Memory efficiency assumptions.
- QoS class.
- FIFO depth and maximum service gap.
- Contention scenarios and headroom.

### Lab C — Build a boot dependency test
Create a milestone-driven boot test that records reset cause, clock lock, ROM authentication, SRAM test, DDR training, firmware handoff and OS device probe. Inject a controlled failure at each milestone and verify the diagnostic result.

### Lab D — Create a cross-IP stress test
Run camera, display, audio, NPU, PCIe and Ethernet concurrently. Record bandwidth, tail latency, FIFO watermarks, errors, interrupt latency and thermal/frequency state. Define pass/fail thresholds before running.

### Lab E — Fault containment
Inject invalid IOVA, security violation, DMA timeout, peripheral reset and clock-loss events. Verify containment, error reporting and recovery without corruption of unrelated clients.

### Lab F — Produce a silicon release review
For one injected failure, deliver the evidence bundle, root-cause report, fix/workaround, regression, collateral impact and release-gate recommendation.

## 12. Interview questions and answer checkpoints

1. Why is a single AXI crossbar not always the best complete SoC fabric?  
   *Discuss topology, physical distance, scaling, coherency, QoS and verification complexity.*

2. What is the difference between physical address and DMA address?  
   *Explain IOMMU translation and DMA API ownership.*

3. Why can average DDR bandwidth pass while audio still underruns?  
   *Discuss worst-case service gaps, arbitration, refresh, burst scheduling and FIFO depth.*

4. What must happen before a power domain is switched off?  
   *Quiesce, drain, ownership, retention, isolation and clock/power sequencing.*

5. Why must reset release be designed per clock domain?  
   *Discuss recovery/removal, metastability and RDC.*

6. How do you prove a DMA firewall works?  
   *Cover positive/negative access tests, stream identity, address boundaries, fault reporting and no side effects.*

7. What does a device-tree binding describe?  
   *Hardware resources and constraints, not a workaround for one driver.*

8. Why is an IP register map part of the software ABI?  
   *Reset values, access semantics, reserved bits, side effects and compatibility.*

9. How do you distinguish a protocol error from a PHY error?  
   *Use layer-specific counters, packet checks, link state and physical measurements.*

10. What evidence is needed to close an intermittent silicon bug?  
    *Reproduction, direct evidence, root cause, fix, regression and collateral analysis.*

11. Why are formal proofs and simulation coverage complementary?  
    *Proof assumptions/scope versus scenario exploration and implementation observability.*

12. What is a defensible signoff waiver?  
    *Bounded impact, evidence, owner, workaround and explicit residual risk.*

## 13. Public references and implementation examples

### Normative architecture/specification sources
- [Arm AMBA specifications](https://www.arm.com/architecture/system-architectures/amba/amba-specifications)
- [Arm AMBA CHI Architecture Specification — current revision portal](https://support.arm.com/documentation/ihi0050/latest)
- [IEEE standards catalog](https://standards.ieee.org/)
- [JEDEC standards catalog](https://www.jedec.org/standards-documents)
- [MIPI specifications](https://www.mipi.org/specifications)
- [PCI-SIG specifications](https://pcisig.com/specifications)
- [USB-IF documents](https://www.usb.org/documents)

### Software and integration references
- [Linux DMA API HOWTO](https://docs.kernel.org/core-api/dma-api-howto.html)
- [Linux IOMMU driver API](https://docs.kernel.org/driver-api/iommu.html)
- [Linux Device Tree binding guidance](https://www.kernel.org/doc/html/latest/devicetree/bindings/writing-bindings.html)
- [Linux DRM/KMS](https://docs.kernel.org/gpu/drm-kms.html)
- [Linux V4L2](https://docs.kernel.org/userspace-api/media/v4l/v4l2.html)
- [Linux ASoC](https://docs.kernel.org/sound/soc/index.html)
- [Linux CoreSight](https://docs.kernel.org/trace/coresight/index.html)

### Public reference implementations
- [OpenTitan top-level architecture](https://opentitan.org/book/doc/ug/top_earlgrey.html)
- [OpenTitan hardware IP documentation](https://opentitan.org/book/hw/)
- [lowRISC Ibex](https://ibex-core.readthedocs.io/)
- [CVA6 RISC-V core](https://cva6.readthedocs.io/)
- [Open-source System-on-Chip projects](https://github.com/topics/riscv-soc)

Use these as examples, not as normative requirements for a different implementation. Public RTL may embody project-specific choices.

---

## Final capstone submission checklist

- [ ] Product requirements and acceptance criteria
- [ ] System block diagram and traffic matrix
- [ ] IP inventory and integration contracts
- [ ] Address map and register ownership
- [ ] Clock/reset/power dependency diagrams
- [ ] Coherency and DMA ownership model
- [ ] IOMMU/security policy matrix
- [ ] DDR/NoC bandwidth and latency budgets
- [ ] Boot and firmware/OS handoff sequence
- [ ] Verification plan and requirements traceability
- [ ] UVM/SVA/formal/CDC/RDC evidence plan
- [ ] Emulation and software stress plan
- [ ] Silicon bring-up and characterization matrix
- [ ] Failure triage and evidence-bundle template
- [ ] Release gates, waivers and residual-risk register

## Completion criteria

The capstone is complete when a reviewer can trace every critical product requirement to an architecture decision, an IP/software contract, a verification activity, a silicon measurement and a release decision—or can see exactly why evidence is still missing.

**Final engineering principle:** A successful SoC is not a collection of individually correct IP blocks. It is a system whose protocols, memory ownership, timing, power, security, software and failure-recovery contracts remain correct when every subsystem operates concurrently, under stress and across the supported operating envelope.
