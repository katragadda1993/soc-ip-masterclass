# Lesson 36 — Verification Masterclass: From IP-Level UVM to Full-Chip Signoff

**Curriculum:** SoC IP Masterclass — Basics to Silicon Engineering  
**Duration:** 60 minutes | **Level:** Advanced RTL/DV, subsystem verification and SoC signoff  
**Prerequisites:** Lessons 01–35; SystemVerilog fundamentals; basic simulation and waveform debugging.

> Verification is not “run enough random tests.” It is a structured argument, backed by independent evidence, that the implementation satisfies its specification across legal operation, boundary conditions, concurrency, reset/power transitions, errors and integration configurations. Simulation, assertions, formal analysis, emulation and silicon validation answer different questions; none alone proves the entire chip correct.

## Learning objectives and agenda

By the end, produce a verification plan and reusable environment for the heterogeneous multimedia/compute SoC from Lesson 35. You should be able to define requirements-to-check traceability, choose abstraction levels, design a UVM environment, write protocol and end-to-end assertions, build functional coverage, reason about CDC/RDC and low-power verification, and define regression/coverage closure gates.

| Time | Topic |
|---:|---|
| 0–7 min | Historical evolution and verification economics |
| 7–14 min | Verification plan, risk and requirements traceability |
| 14–25 min | UVM architecture, transactions, agents and scoreboards |
| 25–34 min | SVA, formal properties and coverage closure |
| 34–42 min | CDC/RDC, reset and power-aware verification |
| 42–49 min | Subsystem/full-chip stress, emulation and portable stimulus |
| 49–56 min | Regression, debug, triage and signoff evidence |
| 56–60 min | Worked case study, interview questions and labs |

## 1. Historical backstory: why verification became a methodology

### 1.1 From directed vectors to constrained-random verification

Early digital verification commonly relied on directed stimulus and waveform inspection. As designs gained more state, concurrency, configuration options and protocol combinations, the number of possible input sequences grew rapidly. A directed test can prove a known scenario; it is weak at discovering an interaction that the author did not anticipate.

Constrained-random verification addresses this by generating many legal and boundary-focused combinations from a model of the transaction space. Coverage-driven verification closes the loop: stimulus explores scenarios, checkers detect incorrect behavior, and coverage reports what has actually been exercised. Randomness without independent checking and measurable coverage is merely activity, not evidence.

### 1.2 SystemVerilog unified design and verification language

IEEE 1800-2023 defines SystemVerilog for behavioral, RTL and gate-level descriptions and includes testbench, assertion, coverage, object-oriented and constrained-random constructs. Its standardization made it possible to express design and verification models in one language while retaining interfaces to foreign-language models. [IEEE 1800-2023](https://standards.ieee.org/ieee/1800/7743/). [Cite: IEEE standard overview]

### 1.3 UVM: reuse and interoperability

Accellera's UVM 1.0 was released in February 2011, following earlier OVM/VMM convergence work; UVM 1.2 followed in June 2014. IEEE approved UVM standardization in 2017, and IEEE 1800.2-2020 was published September 14, 2020. The purpose was reusable verification components and more consistent APIs across projects and tools—not a guarantee that every testbench is portable or correct. [Accellera UVM milestones](https://www.eda.org/images/resources/videos/Accellera-UVM-Tutorial-2017.pdf), [IEEE 1800.2-2020](https://standards.ieee.org/ieee/1800.2/7567/). [Cite: Accellera and IEEE]

### 1.4 Portable stimulus and multiple execution platforms

Accellera Portable Test and Stimulus Standard (PSS) 1.0 was released in 2018; PSS 3.0 is listed with a release date of August 28, 2024. Its intent is to describe scenarios in a platform-independent form so implementations can be generated for simulation, emulation, FPGA prototyping and post-silicon contexts. This is useful for scenario reuse, but platform-specific constraints and observability still differ. [Accellera PSS releases](https://ivww.uvmworld.org/downloads/standards/portable-stimulus). [Cite: Accellera]

### 1.5 Open reference methodology

OpenTitan publicly documents a three-tier strategy: IP-level verification, core-level verification and chip-level integration verification. It combines UVM 1.2 constrained-random simulation, SystemVerilog assertions/formal property verification, testplans, regressions and coverage reporting. This is a public project example, not a universal mandatory recipe. [OpenTitan DV methodology](https://opentitan.org/book/doc/contributing/dv/methodology/index.html). [Cite: OpenTitan]

**Design rationale (interpretation):** reusable agents and transaction-level models reduce repeated effort, while independent scoreboards, assertions and formal properties reduce dependence on the stimulus author. The key trade-off is infrastructure cost: a highly abstract model is reusable but can hide timing/implementation defects; a pin-level test is precise but expensive to maintain.

## 2. Verification strategy: start with requirements, not UVM classes

### 2.1 Verification hierarchy

```mermaid
flowchart TB
  SPEC[Product / IP requirements] --> PLAN[Verification plan + risk ranking]
  PLAN --> IP[IP-level verification]
  PLAN --> SUB[Subsystem verification]
  PLAN --> CHIP[Full-chip verification]
  IP --> EVIDENCE[Coverage, assertions, scoreboards, formal]
  SUB --> EVIDENCE
  CHIP --> EVIDENCE
  EVIDENCE --> REVIEW[Coverage review + bug/waiver review]
  REVIEW --> SIGNOFF[Signoff evidence and residual-risk statement]
```

- **IP level:** isolate protocol, register, datapath, error and state-machine behavior. Fast iteration and deep corner control.
- **Subsystem level:** verify interactions such as camera receiver + ISP + DMA, or audio controller + DMA + DSP.
- **Full chip:** boot, address map, interrupt routing, security, shared resources, concurrent traffic, reset/power sequencing and software-visible behavior.
- **Post-silicon:** validate actual analog, package, board, PHY, process and environmental effects not faithfully represented in RTL simulation.

### 2.2 Requirements traceability

Give every requirement a stable ID. Link it to one or more verification methods and evidence.

| Requirement ID | Requirement | Primary check | Evidence |
|---|---|---|---|
| AXI-RESP-01 | Every accepted request eventually receives a legal response under stated fairness assumptions | SVA + formal | Proof / regression |
| DMA-OWN-02 | DMA must not access outside programmed buffer | Firewall/IOMMU negative test | Fault status + bus trace |
| AUD-RT-03 | Audio FIFO must not underrun at specified traffic envelope | Scoreboard + stress | FIFO watermark / no-underrun coverage |
| CAM-PKT-04 | Bad CSI-2 CRC is detected and frame policy applied | Packet injection | Error counter + frame status |
| PWR-ISO-05 | Powered-off domain cannot drive unsafe outputs | UPF simulation + assertions | Power-aware regression |
| RST-SEQ-06 | Reset release obeys domain dependency | RDC + reset tests | RDC report + assertions |
| SEC-ACC-07 | Non-secure master cannot read secure key region | Formal + directed negative test | Denied response + no data leakage |

Do not use “100% coverage” as a substitute for a review. Define which requirements are applicable, what evidence is expected, what assumptions constrain a proof, and how waivers are approved.

### 2.3 Risk-based prioritization

Rank by severity, likelihood, detectability and exposure:
- Safety/security boundary violation: very high priority.
- Silent data corruption or memory overwrite: very high.
- Deadlock/livelock or unrecoverable boot hang: high.
- Intermittent real-time underrun: high.
- Cosmetic status/reporting mismatch: lower, unless it masks a critical fault.

A useful qualitative risk score is (R = S 	imes O 	imes D), where S=severity, O=occurrence likelihood and D=difficulty of detection. This is a prioritization aid, not a calibrated probability.

## 3. UVM architecture from transaction to pin

### 3.1 Canonical agent

```mermaid
flowchart LR
  SEQ[Sequence] --> SQ[Sequencer]
  SQ --> DRV[Driver]
  DRV --> DUT[DUT pins]
  DUT --> MON[Monitor]
  MON --> AP[Analysis port]
  AP --> SB[Scoreboard]
  AP --> COV[Coverage subscriber]
  CFG[Config DB / virtual interface] --> DRV
  CFG --> MON
```

- **Sequence item:** transaction-level intent (e.g. AXI read address, DMA descriptor, sensor frame).
- **Sequence:** creates and orders items, including legal and negative scenarios.
- **Sequencer:** arbitrates among sequences and supplies items to the driver.
- **Driver:** converts transactions to cycle-accurate pin activity and obeys protocol timing.
- **Monitor:** passively reconstructs observed transactions; it must not infer success from what the driver intended.
- **Scoreboard:** compares observed DUT behavior against an independent reference model.
- **Coverage subscriber:** samples observed behavior and records feature/cross coverage.
- **Configuration:** controls active/passive mode, virtual interfaces, widths, feature options and agent connections.

A monitor must observe handshakes at the interface. For a ready/valid channel, a transfer occurs on a clock edge where VALID and READY are both asserted. Do not count a beat merely because VALID was asserted.

### 3.2 Example transaction and sequence

```systemverilog
class axi_read_item extends uvm_sequence_item;
  rand bit [39:0] addr;
  rand bit [7:0]  len;       // beats minus one in AXI encoding
  rand bit [2:0]  size;      // bytes per beat = 2**size
  rand bit [1:0]  burst;
  rand bit [3:0]  id;

  constraint aligned_c {
    (addr % (1 << size)) == 0;
  }
  constraint len_c { len inside {[0:15]}; }
  constraint burst_c { burst inside {2'b01, 2'b10}; }

  `uvm_object_utils_begin(axi_read_item)
    `uvm_field_int(addr, UVM_ALL_ON)
    `uvm_field_int(len, UVM_ALL_ON)
    `uvm_field_int(size, UVM_ALL_ON)
    `uvm_field_int(burst, UVM_ALL_ON)
    `uvm_field_int(id, UVM_ALL_ON)
  `uvm_object_utils_end

  function new(string name="axi_read_item");
    super.new(name);
  endfunction
endclass
```

This is a teaching skeleton, not a complete AXI VIP. Production constraints must model the selected AXI revision, address width, burst boundary, legal size, ID policy, exclusive/atomic features and implementation-specific restrictions. A testbench must not accidentally constrain away legal behavior or generate illegal traffic in a test intended to be protocol-compliant.

### 3.3 Driver/monitor separation

The driver owns stimulus. The monitor owns observation. The scoreboard should consume monitor transactions, not the driver's sequence items. Otherwise the checker may compare the DUT against the request that the driver intended to send rather than what actually crossed the pins.

### 3.4 Scoreboard design

Use independent prediction:
1. Capture request at accepted handshake.
2. Update reference memory/register model.
3. Capture response/data at observed completion.
4. Match using protocol ID/tag and ordering rules.
5. Check response code, data, byte lanes, side effects and timing constraints.
6. Track outstanding operations and detect missing/duplicate responses.

For out-of-order protocols, never match solely by arrival order. Use IDs/tags and the protocol's ordering rules. For posted writes, distinguish acceptance from completion/visibility.

### 3.5 Register model (RAL)

A UVM register model should describe:
- Address maps and submaps.
- Register width and field bit ranges.
- Access policies: RO, RW, W1C, W1S, RC, write-only, etc.
- Reset values and reset domains.
- Frontdoor bus access and optional backdoor access.
- Predictors/adapters for observed bus transactions.

**Common trap:** a W1C status bit is not a normal RW field. Writing 1 clears it; writing 0 leaves it unchanged. A naïve read-modify-write can clear unrelated events that arrived between read and write. Verify the specified semantics and use atomic hardware/software mechanisms where available.

## 4. Assertions and formal properties

### 4.1 Protocol assertion examples

A simple ready/valid stability property:

```systemverilog
property p_valid_stable_until_handshake;
  @(posedge aclk) disable iff (!aresetn)
    valid && !ready |=> valid && $stable(payload);
endproperty
assert property (p_valid_stable_until_handshake);
```

This property assumes the interface contract requires VALID and payload to remain stable while stalled. Adapt reset semantics, clocking and payload fields to the actual interface. Do not bind an assumption as an assertion if the DUT is responsible for the behavior.

A FIFO safety property:

```systemverilog
assert property (@(posedge clk) disable iff (!rst_n)
  !(push && full && !pop));

assert property (@(posedge clk) disable iff (!rst_n)
  !(pop && empty && !push));
```

A response accounting property is often best implemented with a counter/ID scoreboard or formal ghost state: accepted requests must not be lost, duplicated or answered with an unallocated ID. The exact property depends on reset cancellation, timeout and protocol ordering semantics.

### 4.2 Safety versus liveness

- **Safety:** something bad never happens (no overflow, no unauthorized access, no illegal state transition).
- **Liveness:** something good eventually happens (accepted request eventually completes).
- Liveness requires assumptions: a downstream target must eventually become ready; clocks must continue; reset must not remain asserted forever. Without fairness assumptions, a correct system can be blocked forever by an unconstrained environment.

### 4.3 Formal verification workflow

1. Define property and design boundary.
2. Identify inputs controlled by environment and outputs controlled by DUT.
3. Add assumptions only for legal environment behavior.
4. Prove reset and initialization assumptions are sound.
5. Run bounded checks to find shallow counterexamples.
6. Run induction/deeper proof where feasible.
7. Review unreachable states, vacuity and over-constraint.
8. Preserve proof configuration, assumptions and tool/version in the evidence.

Formal does not mean “all possible chip behavior proven.” It proves a property over a model under assumptions and abstraction boundaries. A proof with an incorrect assumption can be mathematically valid but irrelevant.

### 4.4 Formal versus simulation

| Method | Strong at | Main limitation |
|---|---|---|
| Directed simulation | Known scenarios and debug | Limited exploration |
| Constrained random | Interaction/corner exploration | Depends on constraints and coverage |
| Assertions | Cycle-level invariants and protocol rules | Property quality and observability |
| Formal | Exhaustive state-space proof for modeled properties | State-space, abstraction and assumptions |
| Emulation | Long software workloads and system integration | Lower visibility, setup/compile cost |
| FPGA prototype | Software/performance and early HW/SW integration | Timing/analog mismatch from ASIC |
| Silicon validation | Real implementation and environment | Limited controllability/observability |

## 5. Functional coverage and closure

### 5.1 Coverage categories

- **Code coverage:** statement, branch, expression, toggle and FSM coverage, as supported by the tool.
- **Functional coverage:** specification-defined scenarios, values, transitions and crosses.
- **Assertion coverage:** whether properties were activated and non-vacuously exercised.
- **Formal coverage:** reachable/unreachable states, proof goals, cover properties and cone-of-influence considerations.
- **Requirements coverage:** each requirement has evidence and a reviewed status.

Code coverage tells what RTL was exercised, not whether the intended feature combinations were tested. Functional coverage tells which modeled scenarios were observed, not whether the design is bug-free.

### 5.2 Example functional covergroup

```systemverilog
covergroup axi_cg @(posedge aclk);
  cp_size: coverpoint arsize {
    bins b1 = {0};
    bins b2 = {1};
    bins b4 = {2};
    bins b8 = {3};
    bins b16 = {4};
  }

  cp_len: coverpoint arlen {
    bins single = {0};
    bins short_burst = {[1:3]};
    bins medium_burst = {[4:7]};
    bins long_burst = {[8:15]};
  }

  cp_resp: coverpoint rresp;
  cp_stall: coverpoint (rvalid && !rready);

  size_len_cross: cross cp_size, cp_len;
endgroup
```

Sample only on meaningful observed events. This example is illustrative and omits AXI protocol-specific exclusions and implementation limits.

### 5.3 Coverage closure process

1. Map each spec feature to a coverpoint or explicit non-coverage evidence.
2. Review bins for reachability and meaningful partitions.
3. Run regressions with recorded seeds and configuration.
4. Merge coverage only from compatible builds/configurations.
5. Investigate holes: untested, unreachable, disabled feature, over-constraint or design defect.
6. Add targeted tests or formal covers.
7. Review exclusions/waivers with design and architecture owners.
8. Re-run clean regression and archive reports.

Never waive a hole simply because it is difficult. State why the behavior is impossible, irrelevant to the product configuration, or proven by a different method.

OpenTitan's public verification methodology provides a useful example of testplan-driven coverage closure and staged verification completion. [OpenTitan methodology](https://opentitan.org/book/doc/contributing/dv/methodology/index.html), [verification dashboard](https://opentitan.org/dvdata/).

## 6. CDC, RDC and reset verification

### 6.1 CDC problem

An asynchronous signal sampled near a destination clock edge can violate setup/hold and cause metastability. A two-flop synchronizer reduces the probability of metastability propagating; it does not make the event impossible.

Use:
- Two-flop synchronizer for single-bit level signals where pulse width is sufficient.
- Toggle or request/acknowledge handshake for narrow pulses/events.
- Asynchronous FIFO for multi-bit data streams.
- Gray-coded pointers for asynchronous FIFO pointer crossing.
- Stable-data handshake or protocol-specific CDC bridge for buses.
- Reset synchronizer per destination domain with defined assertion/release semantics.

Do not independently synchronize each bit of a multi-bit binary bus and assume the word remains coherent.

### 6.2 RDC problem

Reset-domain crossing analysis checks interactions between logic released from different reset sources or at different times. A signal from a block whose reset is released early can reach a block still held in reset. Isolation and valid/ready behavior must be designed and verified.

### 6.3 Required verification scenarios

- Reset asserted during idle, request, response and FIFO activity.
- Independent reset of source and destination domains.
- Clock stopped while reset asserts/deasserts.
- Reset release at varying phase relative to destination clock.
- Warm reset versus cold reset state retention.
- Power collapse and wake with retained/non-retained state.
- Isolation assertion before power removal and deassertion after power-good.
- Outstanding transaction drain, abort or documented cancellation behavior.
- Interrupt pending state across reset and power transitions.

CDC/RDC static analysis is complementary to simulation. Review waivers and synchronizer intent; do not treat a clean report as proof that the architecture's handshake is correct.

## 7. Low-power and power-aware verification

A power-aware testbench should model supply states, isolation, retention and legal sequencing from the power intent. IEEE 1801 UPF defines a standard power-intent language; the exact tool-supported revision and methodology must be documented.

Key scenarios:
1. Enter idle only after outstanding transactions drain.
2. Assert isolation before switching off a domain.
3. Save retained state and verify non-retained state resets.
4. Remove power and ensure outputs are clamped as specified.
5. Restore power and wait for power-good.
6. Restore clocks and reset in the required sequence.
7. Restore retained state and deassert isolation at the correct point.
8. Wake on each documented source.
9. Attempt illegal accesses during transition and verify defined response.

**Common bug:** isolation deasserts before destination power/clock is stable, allowing X or invalid values to propagate. Another common bug is losing an interrupt or DMA completion while the receiving domain is gated.

## 8. Subsystem and full-chip verification for the reference SoC

### 8.1 Cross-IP scenario matrix

| Scenario | Concurrent agents | Main checks |
|---|---|---|
| Camera-to-DDR | CSI-2, ISP, DMA, SMMU, DDR | Packet errors, frame count, IOVA protection, bandwidth |
| Audio capture/playback | SoundWire/HDA, audio DMA, DSP, DDR | Sample integrity, period timing, FIFO under/overrun |
| Display under contention | Display fetch, NPU, GPU, CPU, DDR | No underflow, vblank timing, QoS |
| Accelerator workload | CPU, NPU, DMA, DDR, IOMMU | Tensor correctness, descriptor ownership, completion |
| PCIe DMA stress | PCIe, SMMU, NoC, DDR, CPU | Ordering, isolation, MSI, error recovery |
| Suspend/resume | CPU, DMA, PMU, clocks, resets | Quiesce, retention, wake, context restoration |
| Security negative test | Non-secure CPU/device, firewall, secure SRAM | Denied access, no data leakage, fault reporting |
| Reset under load | Multiple DMA masters, NoC, DDR | No stale completion, deadlock or illegal response |

### 8.2 End-to-end scoreboard

For camera capture, compare:
- Sensor/frame configuration expected.
- CSI-2 packet sequence and ECC/CRC status.
- Frame-start/frame-end counts.
- ISP output pixel reference (within specified tolerance for lossy/approximate processing).
- DMA destination address and stride.
- DDR buffer content and frame ownership.
- Software-visible completion and error status.

The reference model must be independent enough to catch implementation errors. Reusing the same buggy algorithm in RTL and scoreboard can create correlated false confidence.

### 8.3 Performance verification

Measure:
- Sustained bandwidth per master and destination.
- Worst-case and percentile latency.
- FIFO minimum occupancy / maximum service gap.
- Outstanding transaction utilization.
- Arbitration fairness and starvation.
- Interrupt latency and jitter.
- End-to-end frame/period deadlines.
- Power/performance under DVFS and thermal throttling.

Average bandwidth alone is insufficient for real-time media. A system can meet average DDR throughput while missing a deadline because service is bursty.

## 9. Emulation, FPGA prototyping and portable stimulus

### 9.1 Emulation

Useful for:
- Long firmware and OS boot sequences.
- Large random traffic scenarios.
- Multi-agent integration.
- Reproducing software-dependent deadlocks.
- HW/SW interface validation.

Trade-offs: compile/runtime, reduced signal visibility, clock abstraction and speed limitations relative to software simulation.

### 9.2 FPGA prototyping

Useful for:
- Driver and firmware development.
- Early OS bring-up.
- Peripheral integration and realistic software timing.
- Workloads too long for RTL simulation.

Limitations: FPGA memories, clocks, transceivers, timing and analog PHY behavior differ from final ASIC. Do not use FPGA performance as direct ASIC signoff.

### 9.3 Portable stimulus

PSS can express scenario intent and constraints at a higher level, then map actions to different execution platforms. Example scenario intent:
- Allocate camera buffer.
- Configure sensor.
- Start capture.
- Run NPU inference on previous frame.
- Trigger display scanout.
- Inject IOMMU fault on a second channel.
- Verify recovery and frame ownership.

The same abstract scenario may need different low-level implementations in simulation, emulation and silicon. [PSS 3.0 release](https://ivww.uvmworld.org/downloads/standards/portable-stimulus).

## 10. Regression architecture and debug discipline

### 10.1 Regression tiers

| Tier | Content | Expected feedback |
|---|---|---|
| Compile/lint | Syntax, elaboration, lint, basic connectivity | Fast |
| Smoke | Reset, register access, one datapath | Fast |
| IP sanity | Directed protocol and CSR tests | Fast/medium |
| IP random | Constrained random, assertions, functional coverage | Medium/long |
| Subsystem | Cross-IP scenarios and realistic traffic | Long |
| Full-chip | Boot, software, stress, power/security | Long |
| Nightly/weekly | Seed sweep, configuration matrix, coverage merge | Scheduled |

Record:
- RTL commit and IP versions.
- Testbench commit.
- Simulator/formal tool version and options.
- Test name, seed and randomization settings.
- Parameter/configuration manifest.
- Plusargs, firmware hash and memory image.
- Logs, waveforms, assertion report and coverage database.
- Waivers and known failures.

### 10.2 Failure triage

1. Reproduce with exact seed/configuration.
2. Find earliest divergence, not the final timeout.
3. Determine whether stimulus was legal.
4. Check assertion/protocol violation first.
5. Trace transaction ID/tag from source to destination.
6. Inspect reset, clock, power and CDC status.
7. Compare scoreboard expected versus observed.
8. Minimize failing sequence while preserving the bug.
9. Identify root cause and add a permanent regression.
10. Review whether the same bug class exists in related IP/configurations.

### 10.3 Bug taxonomy

- Specification ambiguity or missing requirement.
- RTL functional bug.
- Protocol violation.
- Incorrect testbench assumption/driver bug.
- Scoreboard/reference-model bug.
- Coverage-model gap.
- Integration/address/clock/reset/power mismatch.
- CDC/RDC issue.
- Tool/model/configuration issue.
- Physical/analog issue requiring silicon characterization.

Do not close a bug by changing the checker to match the RTL unless the specification or intended behavior was demonstrably wrong and formally updated.

## 11. Worked case study: intermittent audio underrun during camera + NPU stress

**Symptom:** Audio capture passes alone. During camera capture and NPU inference, audio FIFO occasionally reaches empty and a period is corrupted.

### Hypothesis tree

```mermaid
flowchart TD
  A[Audio underrun observed] --> B{Audio clocks stable?}
  B -- No --> C[PLL / clock gating / CDC investigation]
  B -- Yes --> D{DMA requests issued?}
  D -- No --> E[Descriptor / driver / interrupt / enable sequence]
  D -- Yes --> F{NoC accepts and routes traffic?}
  F -- No --> G[Arbitration / deadlock / QoS configuration]
  F -- Yes --> H{DDR service gap exceeds FIFO budget?}
  H -- Yes --> I[QoS / outstanding / refresh / contention]
  H -- No --> J[DMA response handling / FIFO logic / sample packing]
```

### FIFO service-gap calculation

Assume:
- Audio consumption rate = 1.536 MB/s.
- FIFO capacity = 4 KiB.
- FIFO is 75% full when contention begins.
- Safety reserve = 25% of capacity.

Available headroom against service interruption:

[
B_{usable}=4096 	imes (0.75-0.25)=2048 	ext{bytes}
]

[
T_{gap}=rac{2048}{1.536 	imes 10^6}=1.333 	ext{ms}
]

The memory fabric must provide audio data before this worst-case gap expires, with margin for clock tolerance, arbitration and burst granularity. This is an illustrative calculation; the actual FIFO occupancy, consumption rate and DMA behavior must be measured.

### Verification plan

1. Reproduce with camera and NPU traffic independently, then together.
2. Add a scoreboard tracking audio samples from source to memory.
3. Cover FIFO occupancy bins and maximum service-gap bins.
4. Add assertions for FIFO underflow, overflow and DMA response accounting.
5. Randomize NoC QoS, outstanding limits, burst lengths and DDR refresh timing within legal constraints.
6. Inject backpressure and delayed responses.
7. Sweep clock ratios and power states.
8. Capture trace timestamps, NoC performance counters and DMA status at failure.
9. Verify the fix with the original seed and a larger seed/configuration sweep.
10. Add a performance requirement and signoff evidence for worst-case service latency.

## 12. Interview questions with answer checkpoints

1. **Why is constrained-random verification not sufficient by itself?**  
   It needs independent checking, meaningful constraints and coverage; it cannot guarantee every state is reached.

2. **What is the difference between a driver and a monitor?**  
   Driver creates pin activity; monitor passively reconstructs what the DUT actually observed or produced.

3. **Why should a scoreboard consume monitor transactions?**  
   To avoid comparing intended stimulus with itself and missing driver/protocol errors.

4. **What is a reference model?**  
   An independent behavioral prediction of expected DUT results and state changes.

5. **Why can 100% code coverage still miss bugs?**  
   It may not cover required combinations, ordering, error semantics or correct functionality.

6. **What is vacuous assertion success?**  
   An implication passes because its antecedent never occurs; activation/cover properties help reveal this.

7. **What is the difference between safety and liveness?**  
   Safety forbids bad events; liveness requires eventual progress under stated fairness assumptions.

8. **Why does a two-flop synchronizer not solve multi-bit CDC?**  
   Bits can settle on different destination cycles and produce an incoherent word.

9. **What is RDC?**  
   Reset-domain crossing: interactions between logic with different reset sources, timing or release behavior.

10. **Why verify reset during outstanding DMA?**  
    To validate drain/abort semantics, stale completions, descriptor ownership and recovery.

11. **What is a functional coverage cross?**  
    A model of combinations of coverpoint values that matter to the specification.

12. **What makes a formal proof meaningful?**  
    Correct properties, reviewed assumptions, suitable abstraction and non-vacuous proof evidence.

13. **When use emulation instead of simulation?**  
    Long software/system workloads and large integration scenarios where simulation is too slow.

14. **Why is FPGA timing not ASIC signoff?**  
    Different process, memories, clocks, PHYs and physical implementation.

15. **How do you close an intermittent failure?**  
    Preserve seed/configuration, find earliest divergence, root-cause, add a deterministic regression and verify related configurations.

## 13. Hands-on exercises

### Lab 1 — Verification plan
Create a requirements-to-tests matrix for AXI DMA. Include legal bursts, unaligned accesses if supported, boundary crossing restrictions, backpressure, response errors, reset and IOMMU faults.

**Deliverable:** `dma_testplan.md` with requirement IDs, tests, assertions, coverage and signoff evidence.

### Lab 2 — UVM agent
Implement a minimal ready/valid bus agent with sequence item, sequencer, driver, monitor and transaction analysis port.

**Deliverable:** observed transactions must be generated only by the monitor after actual handshakes.

### Lab 3 — Scoreboard
Build a reference memory model for read/write transactions with byte strobes and IDs. Inject reordering and delayed responses.

**Deliverable:** detect duplicate, missing, reordered-illegally and data-corrupt responses.

### Lab 4 — Assertions
Write properties for:
- VALID/payload stability under stall.
- FIFO no-overflow/no-underflow.
- Outstanding count never negative or above configured maximum.
- No response for an unallocated ID.
- No DMA access beyond descriptor length.

### Lab 5 — Coverage closure
Create coverpoints for burst length, size, response, stall duration, ID concurrency and reset timing. Review unreachable bins and justify waivers.

### Lab 6 — SoC stress
Run simultaneous camera, display, audio, NPU and PCIe DMA traffic. Track per-master throughput, maximum latency, FIFO low-watermark and error counters.

**Deliverable:** a concise signoff report with configuration, seeds, observed worst-case metrics, unresolved issues and risk statement.

## 14. Signoff checklist

- [ ] Requirements and feature matrix reviewed.
- [ ] Testplan covers normal, boundary, negative and recovery behavior.
- [ ] UVM agents and monitors independently observe interfaces.
- [ ] Scoreboards/reference models reviewed for independence.
- [ ] Protocol and functional assertions active.
- [ ] Functional, code and assertion coverage reviewed.
- [ ] Formal assumptions and proof results reviewed.
- [ ] CDC/RDC reports and waivers reviewed.
- [ ] Reset/power/UPF scenarios tested.
- [ ] Security and error-injection tests completed.
- [ ] Performance and worst-case latency requirements met.
- [ ] Subsystem and full-chip stress completed.
- [ ] Regression reproducibility and seed/configuration archived.
- [ ] All high-severity bugs closed; residual risks documented.
- [ ] Firmware/emulation/FPGA evidence included where applicable.

A signoff statement should identify exact RTL/configuration, testbench and tool versions, regression scope, proof assumptions, coverage exclusions, open issues and residual risk. “All tests passed” without this context is not a meaningful signoff record.

## 15. Normative standards, public methodologies and references

### Language and methodology standards
- IEEE 1800-2023 SystemVerilog: https://standards.ieee.org/ieee/1800/7743/
- IEEE 1800.2-2020 UVM: https://standards.ieee.org/ieee/1800.2/7567/
- Accellera UVM resources and releases: https://www.accellera.org/downloads/standards/uvm
- Accellera Portable Stimulus Standard: https://www.accellera.org/downloads/standards/portable-stimulus

### Public verification methodology
- OpenTitan DV methodology: https://opentitan.org/book/doc/contributing/dv/methodology/index.html
- OpenTitan development stages: https://opentitan.org/book/doc/project_governance/development_stages.html
- OpenTitan verification dashboard: https://opentitan.org/dvdata/

### Software/firmware validation
- Linux kernel testing overview: https://www.kernel.org/doc/html/latest/dev-tools/testing-overview.html
- Linux KUnit: https://docs.kernel.org/dev-tools/kunit/index.html
- Linux kselftest: https://docs.kernel.org/dev-tools/kselftest.html

**Source discipline:** IEEE/Accellera standards define language or methodology interfaces; they do not prescribe one company's exact testbench, coverage target or signoff policy. OpenTitan is a documented implementation example. The UVM snippets and calculations in this lesson are original teaching examples and must be adapted to the actual DUT specification.

## Session completion criteria

You are ready to proceed when you can explain the verification architecture, build a working monitor-driven scoreboard, write non-vacuous assertions, interpret functional coverage holes, identify CDC/RDC risks, and create a repeatable regression and signoff report for the multimedia SoC.

**Next — Lesson 37: Post-Silicon Validation Masterclass.** Move from simulated evidence to real silicon: board bring-up, boot, clocks/resets, register access, interface validation, performance counters, trace, voltage/temperature characterization, failure reproduction and root-cause isolation.
