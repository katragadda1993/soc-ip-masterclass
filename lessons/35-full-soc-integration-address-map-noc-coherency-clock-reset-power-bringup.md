# Lesson 35 — Full SoC Integration Architecture: System Contracts, Address Map, NoC, Coherency, Clocks, Power and Bring-up

**Curriculum:** SoC IP Masterclass — Basics to Silicon Engineering  
**Duration:** 60 minutes | **Level:** Advanced system architecture, integration and silicon validation

> This lesson changes viewpoint: instead of studying one IP in isolation, integrate a heterogeneous system and prove that its independently correct blocks behave correctly together. Protocol compliance is necessary, but system correctness also depends on address, clock, reset, power, security, coherency, interrupt, bandwidth and software contracts.

## Learning objectives and agenda

By the end, produce a first-pass integration specification for a heterogeneous SoC, identify ownership of every transaction, calculate a shared-memory budget, define safe reset/power sequencing, and build a dependency-driven bring-up plan.

| Time | Topic |
|---:|---|
| 0–6 min | Historical evolution and integration problem |
| 6–14 min | Top-level architecture and IP contracts |
| 14–22 min | Address map, interconnect, coherency and IOMMU |
| 22–30 min | Clock, reset, power and boot dependencies |
| 30–38 min | Bandwidth, QoS and real-time audio/camera/display traffic |
| 38–47 min | Software, interrupts, security and error handling |
| 47–55 min | Verification, integration closure and silicon bring-up |
| 55–60 min | Case study, interview questions and exercises |

## 1. Historical backstory: why SoC integration became a discipline

### 1.1 From board-level systems to integrated systems

Early digital systems connected processors, memory and peripheral controllers across board-level buses. As integration moved more functions onto one die, the physical wires became shorter, but the number of interacting agents increased: CPUs, caches, DMA engines, graphics, media engines, memory controllers, accelerators and safety/security controllers all competed for shared resources.

The engineering interpretation is that integration did not remove complexity; it moved complexity from PCB wiring and board-level arbitration into on-chip protocols, clock/power domains, address translation, cache-coherency rules and verification of concurrent traffic.

### 1.2 AMBA evolution and reusable IP contracts

Arm describes AMBA as a royalty-free, platform-independent standard for connecting SoC functional blocks. AMBA 3 popularized AXI in high-performance systems; AMBA 4 added ACE coherency extensions; AMBA 5 includes CHI and newer AXI/AHB revisions. This evolution reflects a progression from connecting independent masters and slaves toward scalable, coherent, high-concurrency systems. [Arm AMBA specifications](https://www.arm.com/architecture/system-architectures/amba/amba-specifications) and [AMBA 5 overview](https://www.arm.com/architecture/system-architectures/amba/amba-5).

**Design rationale:** a common interface reduces bespoke integration logic and supports IP reuse. It does not guarantee that two blocks agree on address attributes, reset polarity, clock assumptions, outstanding transaction limits, error semantics or software-visible behavior. Those are integration-contract items.

### 1.3 From ACE to CHI

ACE extended AXI with coherent-cache communication. CHI separates protocol and transport concerns to support scalable coherent fabrics and different implementation trade-offs. Arm's public architecture overview identifies CHI as the AMBA 5 coherent interface and describes its use in coherent processor and high-performance interconnect systems. [Arm AMBA 5](https://www.arm.com/architecture/system-architectures/amba/amba-5).

**Interpretation:** coherent fabrics became more important as CPU clusters, GPUs and other agents began sharing cacheable data. A system architect must explicitly classify which agents participate in hardware coherency and which use software-managed DMA ownership.

### 1.4 IOMMU/SMMU as a system boundary

Arm's SMMU architecture describes translation of device DMA addresses before requests enter the system interconnect, with translation and protection controlled by translation tables and context configuration. This is essential when devices are isolated, virtualized or allowed only restricted memory access. [Arm SMMU architecture](https://support.arm.com/documentation/ihi0062/dc).

**Normative versus interpretation:** the SMMU architecture defines architectural behavior; whether a particular DMA master is routed through a particular SMMU instance, and how its stream/context identifiers are wired, are SoC integration choices.

## 2. Start with a system context diagram

Consider a multimedia/compute SoC containing:
- Application CPU cluster with private L1 and shared L2/L3 cache.
- Real-time MCU or safety island.
- DSP/audio subsystem.
- GPU/display engine.
- Camera ISP.
- NPU accelerator.
- PCIe and Ethernet controllers.
- DDR/LPDDR controller and PHY.
- Always-on power controller, boot ROM, OTP/eFuse and security controller.
- GIC/interrupt router, timers, watchdog and debug/trace.
- APB/AHB peripheral island for low-bandwidth control.

```mermaid
flowchart TB
  CPU[CPU cluster + caches] -->|coherent requests| FAB[Coherent fabric / NoC]
  GPU[GPU] --> FAB
  NPU[NPU] --> FAB
  FAB --> LLC[System cache / memory-side fabric]
  LLC --> DDR[DDR / LPDDR controller + PHY]
  DSP[DSP + audio DMA] -->|streaming DMA| NOC[Peripheral / non-coherent NoC]
  ISP[Camera ISP + DMA] --> NOC
  DISP[Display fetch engine] --> NOC
  PCIE[PCIe / Ethernet DMA] --> IOMMU[IOMMU / SMMU]
  IOMMU --> NOC
  NOC --> DDR
  CPU --> APB[APB bridge + control peripherals]
  APB --> PMU[PMU / clock / reset]
  APB --> SEC[Security / lifecycle]
  APB --> GPIO[GPIO / I2C / SPI / UART]
  BOOT[Boot ROM + OTP] --> CPU
  IRQ[Interrupt controller] --> CPU
  TRACE[Debug / trace fabric] --> CPU
  TRACE --> DDR
```

This is a conceptual example, not a required topology. Some SoCs use one integrated NoC, separate coherent and non-coherent fabrics, system caches, memory-side caches, or multiple memory controllers.

## 3. The integration contract: the artifact that prevents ambiguity

Every IP integration should have a version-controlled contract. At minimum record:

| Contract category | Required fields |
|---|---|
| Identity | IP name, revision, vendor, configuration, errata |
| Interfaces | Protocol/version, widths, IDs, endian behavior, optional signals |
| Addressing | Base, size, aliases, security attributes, apertures |
| Clocks | Clock names, source, frequency range, gating, clock-domain crossings |
| Reset | Reset names, polarity, async/sync behavior, assertion/release dependencies |
| Power | Power domain, isolation, retention, level shifters, wake source |
| Interrupts | SPI/PPI/LPIs or platform IRQ, trigger type, polarity, affinity |
| DMA | Address width, burst limits, alignment, descriptor format, IOMMU stream ID |
| Coherency | Coherent/non-coherent, cache maintenance ownership, shareability |
| Performance | Peak and sustained bandwidth, latency target, QoS class, outstanding limits |
| Security | Secure attribution, firewall policy, debug lifecycle, key/data handling |
| Software | Driver, firmware, device-tree/ACPI binding, register ABI, boot dependency |
| Validation | Reset test, protocol test, error injection, performance test, PVT corners |

A missing field is not “implementation detail”; it is an unresolved integration question.

### 3.1 Interface compatibility checklist

For each AXI-like interface verify:
- Address/data widths and supported burst types.
- ID width and maximum outstanding requests.
- Maximum burst length and boundary restrictions.
- Read/write response handling and timeout behavior.
- Byte strobes, unaligned access and endianness.
- Protection, cacheability, shareability and QoS attributes.
- Atomic/exclusive support if software or hardware relies on it.
- Error propagation and response mapping.
- Clock/reset behavior and whether the interface can be quiesced.

A width converter, protocol bridge or clock converter can change throughput, ordering, buffering and error behavior. Verify the bridge as a first-class IP, not a transparent wire.

## 4. Address map and transaction ownership

### 4.1 Example 40-bit physical map

The following is illustrative only. Real maps must be aligned to implemented decode granularity and boot requirements.

| Region | Example base | Example size | Attribute |
|---|---:|---:|---|
| Boot ROM | 0x0000_0000 | 2 MiB | Read-only after boot policy |
| SRAM | 0x0020_0000 | 2 MiB | Low-latency on-chip |
| Peripheral window | 0x1000_0000 | 256 MiB | Device / non-cacheable |
| PCIe ECAM | 0x4000_0000 | 256 MiB | Device configuration aperture |
| DDR | 0x8000_0000 | 4 GiB | Normal cacheable memory |

Address decode must define whether an address is CPU physical, device IOVA, interconnect address, translated system physical address or external bus address. Never use “physical address” without identifying the address domain.

### 4.2 Address journey for a camera DMA write

1. Camera driver allocates or imports a buffer.
2. OS DMA API creates a device-visible DMA address.
3. Device descriptor contains that DMA address, not an assumed CPU virtual address.
4. Camera DMA emits an AXI write with its stream/security attributes.
5. SMMU translates IOVA to physical address and checks permissions.
6. NoC routes the request to the DDR controller.
7. Write response propagates back to the requester.
8. Completion/interrupt is raised only when the engine's documented completion condition is satisfied.
9. CPU consumes the buffer after correct DMA ownership and cache synchronization.

```mermaid
sequenceDiagram
  participant SW as Driver / OS
  participant DEV as Camera DMA
  participant MMU as SMMU / IOMMU
  participant NOC as NoC
  participant MEM as DDR
  SW->>SW: Allocate/map buffer; obtain DMA address
  SW->>DEV: Program descriptor + start
  DEV->>MMU: Write using IOVA + stream identity
  MMU->>MMU: Translate + permission check
  MMU->>NOC: Forward translated request
  NOC->>MEM: Route write burst
  MEM-->>NOC: Write response
  NOC-->>DEV: Completion response
  DEV-->>SW: Completion interrupt
  SW->>SW: DMA sync / ownership transfer
```

**Common bug:** CPU writes a descriptor into cacheable memory and starts DMA without cleaning/synchronizing it. The device reads stale descriptor contents. The reverse bug occurs when CPU reads a DMA-written buffer without the required invalidation/synchronization on a non-coherent path.

### 4.3 Coherency decision matrix

| Agent | Typical model | Required integration decision |
|---|---|---|
| CPU cores | Hardware coherent | Coherent interconnect and cache protocol |
| GPU | Coherent or non-coherent, implementation-specific | Shareability and cache policy |
| NPU | Often DMA with local SRAM | IOMMU, cache maintenance or coherent port |
| Audio DMA | Commonly streaming DMA | Period ownership and cache synchronization |
| Camera ISP | Streaming DMA | IOVA mapping, buffer fences and cache sync |
| Display fetch | Read-only DMA | Buffer producer/consumer synchronization |
| PCIe endpoint DMA | External requester | IOMMU, ATS/PASID where supported, isolation |
| Debug trace sink | Memory writer or dedicated sink | Security, bandwidth and retention policy |

Do not infer coherency from the fact that a device connects to AXI. AXI4 by itself does not make a non-coherent master coherent. Coherency requires a defined coherent interface/fabric or explicit software cache-maintenance rules.

Arm's ACE material describes system-level coherency and the relationship between coherent agents and shared memory. [ACE coherency overview](https://documentation-service.arm.com/static/67ab5a186dbc975ccea91734#page=132).

## 5. Interconnect, NoC and QoS integration

### 5.1 Build a traffic matrix

Before choosing a fabric, estimate who transfers data to whom, at what rate, and with what latency tolerance.

| Source | Destination | Traffic pattern | Priority |
|---|---|---|---|
| CPU | DDR | Bursty, latency-sensitive | High |
| NPU | DDR | Large reads/writes, throughput-heavy | High throughput |
| Camera ISP | DDR | Periodic line/frame writes | Deadline-sensitive |
| Display | DDR | Continuous scanout reads | Hard real-time |
| Audio DMA | DDR | Small periodic bursts | Hard real-time, low jitter |
| PCIe | DDR | Bursty external DMA | Best effort / configured QoS |
| Ethernet | DDR | Packet bursts | Latency-sensitive under load |
| Debug trace | DDR | Sustained writes | Throttleable |

### 5.2 Calculate bandwidth using payload, not bus peak

For a stream:
[
BW = width 	imes height 	imes frames/s 	imes bytes/pixel
]

Example camera: 3840 × 2160, 30 fps, RAW10 tightly packed:
- Pixels/frame = 8,294,400.
- Payload/frame = 10,368,000 bytes.
- Payload rate = 311,040,000 bytes/s ≈ 311.0 MB/s.

If the ISP unpacks each pixel into a 16-bit memory container, write traffic becomes:
[
3840 	imes 2160 	imes 30 	imes 2 = 497.664 MB/s
]

The wire format and memory format are different; calculate both.

Example display: 3840 × 2160, 60 fps, 4 bytes/pixel:
[
3840 	imes 2160 	imes 60 	imes 4 = 1.991 GB/s
]
This is active-pixel framebuffer payload before stride padding, additional planes, refresh overhead, cache effects and burst inefficiency.

Example audio: 8 channels × 48 kHz × 32-bit containers:
[
8 	imes 48,000 	imes 4 = 1.536 MB/s
]
Audio has low average bandwidth but strict service-latency requirements. Average bandwidth alone does not prove that FIFO underflow cannot occur.

### 5.3 Aggregate budget

Assume the illustrative system has:
- Camera unpacked write: 0.498 GB/s.
- Display scanout: 1.991 GB/s.
- Audio capture/playback combined: 0.006 GB/s.
- NPU: 3.0 GB/s.
- GPU: 2.0 GB/s.
- PCIe/Ethernet combined: 1.5 GB/s.
- CPU and miscellaneous: 0.8 GB/s.

Aggregate nominal traffic = 9.795 GB/s before read/write amplification, cache-line fills, refresh, page misses and arbitration overhead.

If measured sustainable DDR service is 70% of a 20 GB/s theoretical interface, usable service is 14 GB/s. Headroom is approximately 4.2 GB/s (30% of usable capacity). This is only a budget checkpoint: stress tests must exercise simultaneous worst-case traffic and refresh/turnaround behavior.

### 5.4 QoS is more than a priority number

Specify:
- Arbitration policy and starvation prevention.
- Per-class bandwidth reservation or rate limiting.
- Maximum service latency for real-time masters.
- Outstanding transaction limits.
- Read/write turn-around and bank conflicts.
- Burst splitting and boundary rules.
- Backpressure propagation and FIFO depth.
- Debug/trace throttling.
- What happens when the requested guarantee cannot be met.

**Integration trap:** giving every master the highest QoS does not create bandwidth. It removes differentiation and can cause starvation or unstable latency.

## 6. Clock architecture across the SoC

A clock plan should be a graph, not a list of frequencies.

Typical domains:
- CPU/performance PLL domain.
- NoC/interconnect domain.
- DDR controller and PHY clocks.
- Audio low-jitter family (for example 44.1-kHz or 48-kHz-derived clocks).
- Camera pixel/byte/escape clocks.
- Display pixel and link clocks.
- Peripheral/AON reference domain.
- External PHY reference clocks.

For every crossing record:
1. Source and destination clocks.
2. Frequency and phase relationship.
3. CDC mechanism: synchronizer, handshake, asynchronous FIFO or protocol bridge.
4. Reset relationship and reset-release sequencing.
5. Maximum rate and backpressure behavior.
6. Whether the crossing can be power-gated independently.

### 6.1 Clock switching sequence

A safe clock change commonly requires software/firmware coordination:
1. Request clients to quiesce or enter a supported transition.
2. Wait for outstanding transactions to drain.
3. Program PLL/divider while isolated from unsafe switching.
4. Wait for lock/stability indication.
5. Switch through a glitch-safe mux.
6. Release clock-domain reset if required.
7. Resume clients and validate status.

Exact ordering is implementation-specific. Never assume a PLL lock bit alone proves that every downstream clock is safe.

## 7. Reset architecture and dependency graph

A reset strategy must answer:
- Which reset is asserted by POR, watchdog, software, debug, brownout or safety monitor?
- Which domains reset together?
- Which registers retain state?
- Are reset assertions asynchronous and releases synchronized?
- What prevents one domain from issuing transactions while another is held in reset?
- How are outstanding requests and interrupts handled?
- What is the reset-cause record and where is it retained?

```mermaid
flowchart TD
  POR[Power-on reset] --> AON[Always-on controller]
  AON --> PLL[Reference clocks / PLL stable]
  PLL --> FAB[Fabric reset release]
  FAB --> MEM[DDR controller + PHY init]
  MEM --> CPU[Application CPU release]
  CPU --> FW[Boot firmware]
  FW --> DEV[Peripheral / accelerator initialization]
  DEV --> APP[Application start]
```

This is an example dependency order, not a universal boot sequence. Some systems execute from SRAM/ROM while DDR initializes; some release a management core before the application CPU.

**Reset bug example:** an AXI master leaves VALID asserted while its destination is reset. After destination release, stale traffic is accepted or the master waits forever. Define reset behavior for both sides and test reset during every transaction phase.

## 8. Power domains and isolation

Partition by workload, voltage, retention need, wake latency and safety boundary. A power-domain table should list:
- Supply and switch control.
- Isolation cells and clamp values.
- Retained registers/SRAM.
- Level shifters.
- Reset source and release condition.
- Clock gating.
- Wake sources.
- Quiesce handshake.
- Error behavior if power is removed unexpectedly.

### Safe power-down concept

1. Stop new work at software/firmware boundary.
2. Drain or abort outstanding transactions per IP specification.
3. Stop DMA and verify idle.
4. Flush or clean dirty cache state if required.
5. Save retained context.
6. Assert isolation.
7. Gate clocks.
8. Remove power.
9. On wake, restore power and wait for power-good.
10. Restore retained state, clocks and reset in documented order.
11. Remove isolation only after interfaces are safe.
12. Reinitialize non-retained state and resume.

UPF/CPF expresses intent, but power-aware simulation, static checks and silicon measurements are still required.

## 9. Boot, firmware and software integration

### 9.1 A dependency-driven boot sequence

| Stage | Main responsibility | Exit evidence |
|---|---|---|
| ROM | Immutable root-of-trust checks and early setup | Authenticated next stage |
| Early firmware | Clock/reset, SRAM, pinmux, console | Stable clock and console |
| Memory init | DDR PHY/controller training | Memory test passes |
| Platform firmware | GIC, power, security, SMMU | Services operational |
| Bootloader | Storage/network and image loading | Kernel image verified/loaded |
| Kernel | Device tree/ACPI, drivers, DMA, interrupts | Devices probe successfully |
| Runtime | Power/performance and workload orchestration | Workload health |

Never let the software device description claim a clock, reset, interrupt, IOMMU or power-domain connection that the hardware wiring does not implement.

Linux device-tree bindings are an ABI contract. The kernel documentation explicitly cautions against changing bindings in ways that break existing users. [Devicetree binding guidance](https://www.kernel.org/doc/html/latest/devicetree/bindings/writing-bindings.html).

### 9.2 Firmware-to-driver register contract

For every register document:
- Offset and width.
- Reset value and reset domain.
- Access type: RO, RW, WO, W1C, W1S, read-to-clear.
- Side effects and ordering requirements.
- Clock/power availability.
- Secure access policy.
- Required barriers or readbacks.
- Interrupt side effects.
- Version/feature discovery.

A driver must not rely on an undocumented reset value or assume a clock is enabled because a previous boot stage happened to leave it enabled.

## 10. Interrupt architecture and fault containment

Map each interrupt from source to destination:
- Source block and event condition.
- Edge/level and polarity.
- Synchronizer/CDC.
- Interrupt controller input and ID.
- Priority, target CPU and affinity.
- Mask/clear/EOI sequence.
- Wake capability in low-power state.
- Security group and access permission.

Define a fault strategy for:
- AXI decode/slave errors.
- SMMU translation and permission faults.
- DDR ECC and uncorrectable errors.
- NoC timeout/deadlock detection.
- DMA descriptor faults.
- PLL unlock and clock monitor events.
- Thermal throttling.
- Watchdog and safety island escalation.

A fault should have a defined owner, status capture, interrupt route, recovery action and persistent evidence. Avoid clearing sticky error bits before software or debug logic records them.

## 11. Security and isolation at system level

Security is not one firewall block. Create an end-to-end access matrix:

| Initiator | Memory region | Expected policy |
|---|---|---|
| Secure boot ROM | Boot ROM / OTP / secure SRAM | Trusted access |
| Non-secure CPU | Non-secure DDR | Allowed by page permissions |
| Camera DMA | Camera buffers only | Restricted IOVA mapping |
| NPU DMA | Model and tensor buffers | Restricted stream/context |
| PCIe DMA | Assigned buffers only | IOMMU isolation |
| Debug/trace | Trace SRAM/DDR | Lifecycle- and authentication-controlled |

Check that the security attribute survives every bridge, width converter, NoC hop and memory-controller boundary. A bridge that drops or hardwires protection attributes can silently defeat the intended policy.

The SMMU is not a substitute for secure boot, firewall policy or software validation. It is one layer in defense in depth.

## 12. Verification strategy: IP tests are not enough

### 12.1 Verification layers

1. **IP-level:** protocol, registers, reset, local state machine and error handling.
2. **Subsystem:** DMA + FIFO + interrupt + local memory + driver model.
3. **Fabric:** address decode, routing, arbitration, QoS, ordering, deadlock and backpressure.
4. **Power/clock:** CDC/RDC, isolation, retention, clock gating and reset during traffic.
5. **Security:** secure/non-secure access, IOMMU faults, privilege and lifecycle.
6. **Full-chip:** concurrent workloads, boot, interrupt storms, thermal/power transitions and recovery.
7. **Emulation/FPGA:** firmware execution and long-duration concurrency.
8. **Silicon:** electrical, timing, PVT, performance, reliability and field-failure reproduction.

### 12.2 High-value cross-IP scenarios

| Scenario | What it catches |
|---|---|
| Camera + display + NPU + DDR stress | NoC QoS and memory starvation |
| Audio capture while CPU changes DVFS | Clock-family and FIFO underflow bugs |
| DMA active during runtime suspend | Missing quiesce or power sequencing |
| IOMMU remap while device is idle/busy | Stale translations and invalidation errors |
| Reset during AXI write response | Hung transactions and reset-domain mismatch |
| Secure CPU and non-secure DMA target same region | Firewall and attribution defects |
| DDR ECC error during DMA | Error propagation and recovery |
| Interrupt storm during low-power entry | Wake/acknowledge races |
| Trace enabled during bandwidth stress | Trace traffic interference and overflow |
| Two devices use shared buffer | Ownership, fences and coherency |

### 12.3 Example assertions (illustrative)

```systemverilog
// A request must remain stable while stalled.
property p_valid_stable_when_stalled;
  @(posedge aclk) disable iff (!aresetn)
    valid && !ready |=> valid && $stable(payload);
endproperty
assert property (p_valid_stable_when_stalled);

// A powered-down domain must not issue active requests.
property p_no_request_when_isolated;
  @(posedge fabric_clk) disable iff (!fabric_resetn)
    isolation_en |-> !(awvalid || wvalid || arvalid);
endproperty
assert property (p_no_request_when_isolated);

// A DMA completion must not precede the documented final-write condition.
// Bind final_write_retired to the design's actual completion contract.
property p_completion_after_final_write;
  @(posedge dma_clk) disable iff (!dma_resetn)
    completion |-> final_write_retired;
endproperty
assert property (p_completion_after_final_write);
```

These are templates. Adapt reset semantics, sampling, payload fields and completion definition to the implementation. Do not assume a generic assertion proves a whole AXI transaction or memory visibility.

## 13. Integration closure artifacts

Before declaring integration complete, require:
- Top-level block diagram and interface inventory.
- Address map and decode coverage report.
- Clock/reset/power-domain matrices.
- CDC/RDC reports with reviewed waivers.
- Interrupt map and firmware binding.
- DMA/IOMMU stream-ID map.
- Security attribution and firewall matrix.
- Coherency/ownership rules.
- Bandwidth/QoS model and stress-test evidence.
- Register specification and generated headers.
- Pinmux/board interface list.
- Boot dependency and recovery sequence.
- IP configuration hashes, versions and errata.
- Verification plan, coverage closure and known limitations.
- Silicon test plan, instrumentation and debug access policy.

### Integration review questions

- Can every initiator reach only intended targets?
- Can every DMA requester be isolated and translated?
- Does each clock crossing have a proven CDC strategy?
- Can every power domain be quiesced before isolation?
- Does reset recover from every in-flight transaction state?
- Can real-time streams meet service deadlines under contention?
- Are all interrupts mapped and acknowledged correctly?
- Are cache ownership and fences explicit?
- Can faults be localized without losing status?
- Can firmware discover IP version/capabilities safely?

## 14. Post-silicon bring-up sequence

1. Confirm rails, reset pins, reference clocks and power-good.
2. Verify boot ROM execution and reset-cause capture.
3. Establish a debug/console path under the permitted security lifecycle.
4. Validate SRAM and basic CPU execution.
5. Bring up PLLs and clock monitors one domain at a time.
6. Initialize DDR and run walking-bit, address and stress tests.
7. Validate interconnect decode with safe register accesses.
8. Validate interrupt routing and timers.
9. Bring up SMMU/IOMMU and prove denied accesses fault as expected.
10. Test DMA with uncached/coherent and non-coherent buffers as applicable.
11. Run one IP at a time, then simultaneous traffic.
12. Exercise power transitions, resets, error injection and recovery.
13. Repeat at voltage/temperature corners and across silicon samples.

### Symptom-to-domain triage

| Symptom | First suspects | Evidence |
|---|---|---|
| CPU hangs on register read | Decode, clock, reset, bridge timeout | Bus trace, timeout status |
| DMA writes wrong data | IOVA, cache sync, descriptor endian/alignment | IOMMU fault, memory dump |
| Audio glitches only under load | QoS, FIFO depth, clock jitter | FIFO watermark, service latency |
| Display underflow | DDR contention, burst policy, line FIFO | Underflow counter, NoC monitor |
| Camera frames corrupt | CSI packet, ISP format, stride, DMA | ECC/CRC counters, frame dump |
| Random failures after suspend | Retention, isolation, reset release | Power-domain status, register diff |
| Secure buffer visible to device | Firewall attributes, IOMMU mapping | Transaction attributes, access log |

## 15. Case study: integrate a multimedia and compute SoC

### Requirements

- 4K60 display scanout.
- 4K30 RAW10 camera with 16-bit ISP output.
- 8-channel, 48-kHz audio capture.
- NPU consuming camera and DDR tensors.
- PCIe endpoint DMA.
- 128-bit NoC-to-DDR data path.
- Secure/non-secure software partitions.

### Engineering plan

**A. Partition the system**
- Real-time audio and display receive bounded service latency.
- Camera and NPU receive throughput reservations.
- PCIe and debug traffic are rate-limited.
- Secure boot and key-management blocks reside in a protected domain.

**B. Define memory ownership**
- Camera writes frame buffers.
- ISP/NPU consume buffers through explicit fences.
- Display reads completed scanout buffers.
- Audio uses cyclic DMA periods with precise producer/consumer ownership.
- IOMMU maps only authorized buffers for each DMA requester.

**C. Define transition rules**
- Display mode change: wait for atomic commit/vblank boundary as required.
- Camera stop: stop new frame acquisition, drain DMA and return buffers.
- Audio suspend: stop at a period-safe boundary or preserve documented state.
- NPU suspend: complete or checkpoint command queue.
- PCIe reset: isolate requester, invalidate mappings and recover queues.

**D. Prove the system**
- Run concurrent bandwidth stress with trace counters enabled.
- Inject DDR stalls and verify real-time FIFO margins.
- Test suspend/resume with each device active.
- Inject IOMMU faults and confirm no cross-buffer corruption.
- Validate reset and recovery without full-chip power cycle.

### Deliverables from the exercise

1. Top-level Mermaid diagram.
2. Address map and DMA stream-ID table.
3. Clock/reset/power matrix.
4. Traffic matrix and sustained bandwidth budget.
5. Security access matrix.
6. Driver/firmware dependency sequence.
7. UVM subsystem test plan and SVA checklist.
8. Silicon bring-up checklist and failure triage tree.

## 16. Interview questions

1. Why is protocol compliance insufficient for successful SoC integration?
2. Explain the difference between CPU virtual address, physical address and device IOVA.
3. Why does AXI alone not guarantee cache coherency?
4. What is the role of an SMMU and how does a stream ID select translation context?
5. How do you prove that a DMA engine cannot access secure memory?
6. What is the difference between bandwidth reservation and QoS priority?
7. Why can audio underflow occur even when average DDR bandwidth is sufficient?
8. What must happen before a power domain is switched off?
9. How do you handle an AXI transaction when one endpoint resets?
10. How would you debug a stale descriptor read by DMA?
11. What is the difference between an interrupt source and an interrupt-controller input?
12. How do you avoid a clock-switch glitch?
13. What evidence is required to close CDC/RDC?
14. Why must device-tree bindings match actual hardware wiring?
15. How would you reproduce a failure that appears only when camera, display and NPU run together?

## 17. Hands-on exercises

### Lab 1 — Build an integration contract
Choose camera DMA, audio DMA and NPU. Write interface widths, address attributes, outstanding limits, clock/reset, interrupts, IOMMU stream IDs and coherency rules.

### Lab 2 — Build a traffic budget
Use the formulas in Section 5. Add read/write amplification, refresh, burst inefficiency and headroom. Identify the first bottleneck.

### Lab 3 — Design a reset matrix
For each domain, list reset sources, assertion/release conditions, retained state and behavior of in-flight requests.

### Lab 4 — DMA coherency experiment
Create a descriptor in cacheable memory, test clean/sync behavior, and compare coherent versus non-coherent operation. Record the exact ownership transitions.

### Lab 5 — QoS stress plan
Run display/audio real-time traffic while saturating NPU and PCIe. Measure worst-case service latency and FIFO low-watermark, not only average throughput.

### Lab 6 — Fault containment
Inject an invalid IOVA, decode error, timeout and reset during traffic. Verify error reporting, interrupt, recovery and absence of collateral corruption.

## 18. Reference specifications and documentation

### Normative architecture sources
- [Arm AMBA specifications](https://www.arm.com/architecture/system-architectures/amba/amba-specifications) — AXI, AHB, APB, ACE, CHI and related protocols.
- [Arm AMBA 5](https://www.arm.com/architecture/system-architectures/amba/amba-5) — CHI and current AMBA 5 family overview.
- [Arm SMMU Architecture Specification](https://support.arm.com/documentation/ihi0062/dc) — I/O translation and protection architecture.
- [Arm ACE coherency discussion](https://documentation-service.arm.com/static/67ab5a186dbc975ccea91734#page=132) — coherent-agent model and system-level coherency.

### Implementation and software references
- [Linux Devicetree binding guidance](https://www.kernel.org/doc/html/latest/devicetree/bindings/writing-bindings.html) — stable hardware description ABI.
- [Arm system architecture overview](https://www.arm.com/architecture/system-architectures) — GIC, SMMU, CoreSight and power-control architecture.
- [Arm MMU/SMMU overview](https://www.arm.com/products/silicon-ip-system/system-controllers/mmu) — address translation and I/O isolation concepts.

### Source discipline
- Protocol rules must be checked against the relevant specification revision and optional-feature profile.
- Vendor reference manuals are implementation examples, not universal requirements.
- The bandwidth figures in this lesson are worked assumptions, not product guarantees.
- The block diagrams are conceptual integration examples, not proprietary vendor floorplans.
- Historical interpretation is explicitly labeled; no internal company design rationale is inferred without public evidence.

---

## Lesson 35 completion checklist

- [ ] Top-level architecture and ownership agreed.
- [ ] Address map and decode tested.
- [ ] Clock/reset/power matrices reviewed.
- [ ] Coherency and DMA ownership documented.
- [ ] SMMU and security policies verified.
- [ ] Bandwidth/QoS stress completed.
- [ ] Interrupt and fault paths tested.
- [ ] CDC/RDC and power-aware verification closed.
- [ ] Firmware/device-tree contract reviewed.
- [ ] Silicon bring-up evidence archived.

**Core takeaway:** a successful SoC is not a collection of individually working IP blocks. It is a system whose contracts, shared resources, transitions and failure paths remain correct under concurrency, power changes, resets, security boundaries and real workloads.
