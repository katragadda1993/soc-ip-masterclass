# Lesson 37 — Post-Silicon Validation Masterclass
## From first power-on to characterization, failure isolation and silicon signoff

**Curriculum:** SoC Basics-to-Masterclass · Session 37 of 38  
**Planned duration:** 60 minutes, plus six practical labs  
**Prerequisites:** Lessons 12–16, 23–36 (memory, DMA, clocks/resets/power, interfaces, PHY/SerDes, integration and verification)  
**Scope:** Board and silicon bring-up, validation, characterization, performance, interoperability, reliability screening, debug and evidence-based signoff.

> **Engineering objective:** Convert a design that passed pre-silicon verification into a measurable, reproducible, bounded-risk product on real silicon. Simulation evidence is necessary, but it does not establish board-level electrical margin, package/channel behavior, real memory training margin, firmware interoperability, or production robustness.

---

## 60-minute lesson plan

| Time | Module | Outcome |
|---:|---|---|
| 0–5 min | Validation discipline and history | Separate validation, characterization, production test and reliability |
| 5–12 min | First power-on | Safe lab setup, rails, clocks, reset and access |
| 12–20 min | Boot and memory | ROM-to-firmware milestones, DDR training and memory integrity |
| 20–30 min | Interface bring-up | PCIe/USB/Ethernet/storage/audio/camera/display validation |
| 30–40 min | Performance and stress | Counters, bandwidth, latency, QoS and concurrent traffic |
| 40–50 min | Failure isolation | Evidence capture, hypotheses, experiments and root cause |
| 50–56 min | Characterization and signoff | PVT, margin, repeatability and residual risk |
| 56–60 min | Capstone workflow | Turn a failure into a reusable regression and signoff record |

## 1. What post-silicon validation is—and is not

The terms overlap in practice but answer different questions.

| Activity | Primary question | Typical output |
|---|---|---|
| Pre-silicon verification | Does the RTL/design model satisfy its specification under modeled conditions? | Coverage, assertions, formal proofs, regression reports |
| Bring-up | Can the fabricated device be powered, accessed and made to execute a controlled sequence? | First-power-on and boot milestone log |
| Post-silicon validation | Does the real device behave correctly across intended use cases and integration conditions? | Pass/fail evidence, defect reports, regression tests |
| Characterization | How does behavior/performance vary across voltage, frequency, temperature, process samples and workload? | Margin curves, distributions, operating limits |
| Compliance/interoperability | Does the implementation meet an external standard and work with independent ecosystem devices? | Compliance and interoperability results |
| Production test | Can manufacturing defects be screened at required cost, coverage and throughput? | ATE test program, yield and bin data |
| Reliability qualification | Does the product survive specified stress and lifetime conditions? | Qualification and reliability reports |

A validation pass is not automatically a standards-compliance certificate, a production-test escape guarantee, or a lifetime-reliability claim.

### Historical and design-rationale context

**Documented evolution:** Early board-level systems relied heavily on external probing, functional test and manufacturing test. As pin counts increased and package access became harder, IEEE 1149.1 boundary scan standardized a serial access mechanism for board interconnect testing (approved in 1990). Scan design, built-in self-test (BIST), embedded trace and firmware-driven diagnostics subsequently made more internal state observable without requiring a probe on every signal.

**Documented ecosystem practice:** Modern high-speed interfaces use dedicated compliance and interoperability programs. PCI-SIG, for example, separates electrical, configuration, link-protocol and transaction-protocol testing, and runs workshops where implementations are tested against other products and test modules. This reflects a key limitation of simulation-only confidence: a design can be internally self-consistent and still fail when connected to a different vendor's device or channel.

**Engineering interpretation:** The progression from pin probing to boundary scan, scan/BIST, trace, firmware telemetry and automated lab orchestration is not a replacement chain. Each method exposes a different observability layer. A robust validation plan combines them.

## 2. Validation architecture: from board to internal IP

```mermaid
flowchart TD
  A[Power supplies and board straps] --> B[POR / reset controller]
  B --> C[Reference clocks and PLL lock]
  C --> D[Boot ROM and secure lifecycle]
  D --> E[SRAM / DDR initialization]
  E --> F[Bootloader and OS]
  F --> G[IP-level smoke tests]
  G --> H[Subsystem concurrent workloads]
  H --> I[Performance and PVT characterization]
  I --> J[Regression, errata and signoff]
  K[JTAG / SWD / UART] -. observability .-> B
  K -. observability .-> D
  K -. observability .-> G
  L[Trace / counters / GPIO markers] -. evidence .-> H
  M[Scope / logic analyzer / BERT / protocol analyzer] -. electrical evidence .-> G
```

A practical validation hierarchy is:

1. **Board:** power integrity, straps, reset pins, reference clock, connectors and signal routing.
2. **Package/device:** rail sequencing, current signature, clock presence, reset behavior and JTAG identity.
3. **Boot chain:** Boot ROM, authentication, SRAM, DDR, firmware handoff and OS.
4. **IP:** register access, loopback, basic protocol operation, interrupts and DMA.
5. **Subsystem:** multiple agents, shared resources, power transitions and error recovery.
6. **System:** realistic workloads, thermal behavior, long-duration stress and interoperability.

## 3. Before applying power: lab readiness and safe setup

Never begin with an undocumented "power it and see" experiment. Establish a controlled baseline.

### 3.1 Required artifacts

- Board schematic, layout constraints, BOM and board revision.
- Silicon stepping, package marking and errata revision.
- Power-tree diagram with nominal/min/max rails and sequencing requirements.
- Clock tree and reference-clock specifications.
- Reset/strap truth table and boot-mode description.
- Pinmux and voltage-domain configuration.
- JTAG chain description, IDCODE expectations and debug-authentication policy.
- Boot ROM/firmware version, signed image manifest and memory map.
- Register programming guide and known-good initialization sequence.
- Interface compliance fixtures, cables, loads and calibration records.
- Validation test plan with requirement IDs, expected results and stop conditions.

### 3.2 Instrumentation and measurement discipline

| Instrument | Useful for | Important limitation |
|---|---|---|
| Programmable PSU / SMU | Rail ramp, current and power | Remote-sense and current-limit configuration matter |
| DMM | DC voltage and continuity | Not a transient capture instrument |
| Oscilloscope + active/differential probes | Rail droop, reset, clocks, eye and timing | Probe loading, bandwidth and deskew affect results |
| Logic analyzer | Low/medium-speed digital sequence | Does not replace analog signal-integrity measurement |
| JTAG/SWD debugger | Device identity, halt, register and memory access | May be locked or unavailable in production lifecycle |
| UART console | ROM/bootloader/firmware milestones | Silence alone does not prove the CPU is dead |
| Protocol analyzer | PCIe/USB/Ethernet and other link transactions | Captures only its observation point and supported decode |
| BERT | High-speed BER and stressed receiver testing | Requires correct pattern, calibration and test conditions |
| Thermal chamber | Temperature characterization | Soak time and sensor placement matter |

**Measurement record:** save instrument model, serial number, calibration date, probe/cable identity, bandwidth limit, sample rate, trigger, load, ambient/device temperature and board revision. A screenshot without setup metadata is weak evidence.

### 3.3 First-power-on checklist

1. Inspect board and package; check shorts and connector orientation.
2. Verify supply current limits and rail sequencing against the board specification.
3. Start with the documented safe configuration; do not infer rail order from another board.
4. Capture ramp and steady-state current for every relevant rail.
5. Confirm reference clock frequency, amplitude and quality at the specified observation point.
6. Observe reset assertion and release relative to required clocks and rails.
7. Check strap levels at the actual sampling window, not merely static DC levels.
8. Read device IDCODE or another approved non-destructive identity register.
9. Record silicon stepping and lifecycle/debug state.
10. Stop on unexpected current, rail collapse, thermal rise, clock absence or repeated reset.

**Do not** probe fine-pitch high-speed pins with an unsuitable passive probe, override safety interlocks, force undocumented voltages, or change several power/clock variables at once.

## 4. Reset, clock and boot: establish the first trusted milestones

### 4.1 Reset validation

Test each documented reset source independently:

- Power-on reset (POR).
- External reset.
- Watchdog reset.
- Software/system reset.
- Debug reset, where supported.
- Warm reset and subsystem-local reset.
- Brownout or power-fault reset, if part of the product specification.

For each reset, record:

- Which domains assert and release.
- Which registers return to reset values.
- Which memories retain content.
- Whether reset cause is captured and survives the intended reset.
- Whether outstanding DMA/interconnect transactions are drained, aborted or safely isolated.
- Whether interrupt pending/active state is cleared or retained according to the architecture.
- Whether PHYs retrain and external devices see a legal reset sequence.

A common silicon failure is not "reset doesn't work" but a dependency error: a block exits reset before its reference clock is stable, or a consumer is released before its power/isolation handshake is complete.

### 4.2 Clock validation

Measure or read back:

- Crystal/reference clock frequency and presence.
- PLL lock and loss-of-lock indicators.
- Divided clock frequencies.
- Clock mux source selection.
- Clock-gate state and idle handshake.
- Spread-spectrum state where applicable.
- Frequency changes during DVFS.
- Clock monitor or watchdog status.

Do not use a software-reported PLL-lock bit as the only evidence. Correlate it with the specified physical clock observation point and downstream behavior.

### 4.3 Boot milestone ladder

```mermaid
stateDiagram-v2
  [*] --> POR
  POR --> ROM: reset released
  ROM --> Auth: read lifecycle and verify stage
  Auth --> SRAM: authenticated code accepted
  SRAM --> DDR: controller and PHY initialized
  DDR --> Bootloader: image loaded and checked
  Bootloader --> OS: handoff
  OS --> Ready: drivers and services initialized
  ROM --> Recovery: authentication / boot error
  Auth --> Recovery: invalid image or rollback
  DDR --> Recovery: training or memory test failure
```

Record a timestamped milestone for every transition. A UART message, GPIO marker or trace event should identify the stage, not merely print "boot started."

**Secure boot caution:** use authorized test keys and documented development lifecycle states. Never bypass authentication or permanently program fuses as a debugging shortcut. Validate failure/recovery paths using the product's approved provisioning process.

## 5. DDR/LPDDR bring-up: separate controller, PHY, channel and software

DDR failures often look like random CPU, filesystem or accelerator failures. Divide the stack before changing settings.

### 5.1 Layered fault model

| Layer | Typical evidence | Candidate causes |
|---|---|---|
| Board/power | Rail noise, Vref/VDDQ issue, reset | PI, termination, assembly, wrong BOM |
| Reference clock | Frequency/jitter out of specification | Oscillator, clock buffer, routing |
| PHY training | CA/write-leveling/read-gate/read-eye failure | Lane mapping, timing, SI, training config |
| DRAM command | Init/MR sequence error | Mode-register values, timing constraints |
| Controller | Address/refresh/scheduler issue | Mapping, timing, refresh, rank/bank configuration |
| Data path | Bit/lane/byte-specific errors | DQ/DQS swap, byte-lane issue, Vref, ECC |
| Software | Works in one map but not another | Cache, MPU/IOMMU, address alias, test algorithm |

Training stages differ by DRAM generation and PHY vendor. Use the exact memory-device, controller and PHY documentation; do not treat a generic training sequence as normative for every DDR/LPDDR part.

### 5.2 Memory test progression

1. Small SRAM test before DDR, if available.
2. Minimal DDR initialization with conservative supported frequency.
3. Walking-one/walking-zero and address-line tests.
4. Data-bus and byte-lane tests.
5. March-style memory tests with correct cache handling.
6. Pattern tests: checkerboard, inverse checkerboard, address-as-data, pseudorandom.
7. Burst and boundary tests across rows, banks, ranks and channels.
8. DMA read/write with alignment, page and IOMMU-boundary coverage.
9. CPU + DMA + display/camera/NPU contention.
10. Long-duration test with temperature and voltage monitoring.

A memory test must avoid false passes caused by cache hits. Use uncached mappings or correctly perform cache clean/invalidate and barriers according to the architecture. Verify that the test actually reaches DRAM rather than only on-chip cache.

### 5.3 Example bandwidth calculation

For a 32-bit data interface at 3200 MT/s:

[
BW_{raw} = 3.2\times10^9\;transfers/s \times 4\;bytes
= 12.8\;GB/s
]

If measured sustained efficiency is 70%:

[
BW_{sustained}=12.8\times0.70=8.96\;GB/s
]

The 70% value is an assumed workload result, not a JEDEC guarantee. Report read/write mix, burst length, row-hit ratio, refresh, bank/rank configuration, concurrency and measurement method. Use the exact supported JEDEC revision and the DRAM vendor's device data sheet for electrical/timing limits. DDR5 JESD79-5D:2025 is a newer published revision than the 2024 JESD79-5C family; confirm the applicable revision and device support rather than copying a timing table from an older generation.

## 6. Peripheral and high-speed interface bring-up matrix

Use a common sequence: **power/clock/reset → identity/configuration → basic transaction → sustained traffic → error/recovery → PVT/interoperability**.

| IP | First functional test | Deeper validation and observability |
|---|---|---|
| I²C/I3C | Read known target identity / safe register | Address arbitration, NACK, timeout, bus recovery, IBI/Hot-Join where supported |
| SPI/QSPI | JEDEC ID or safe loopback | CPOL/CPHA, lane turnaround, dummy cycles, XIP, DMA and flash corner cases |
| UART | Known baud loopback and console | Baud error, framing/parity, FIFO threshold, RTS/CTS, break and long-duration loss |
| USB | Reset/enumeration and descriptor read | All supported speeds/transfers, suspend/resume, role swap and interoperability |
| PCIe | Detect reference clock, reset and link state | LTSSM, negotiated width/speed, config space, BAR, DMA, MSI/MSI-X, AER, ASPM and compliance |
| Ethernet | MDIO/PHY identification and link | AN, speed/duplex, packet loss, DMA rings, checksum/RSS/PTP and interoperability |
| eMMC/UFS | Device identification and safe read | Timing-mode tuning, boot partitions, CQE/MCQ, power modes, error recovery and sustained I/O |
| I²S/TDM/SoundWire/HDA | Clock/frame and loopback/known codec response | Slot mapping, channel order, clock stop/wake, DMA period stability, underrun/overrun |
| CSI-2 camera | Sensor control read and receiver lane lock | Packet ECC/CRC, VC/DT, RAW unpacking, frame counters, ISP output and multi-camera sync |
| Display | Timing generator and known test pattern | Pixel format, plane composition, underflow, link training, EDID/DPCD and panel sequencing |
| GPIO/pinctrl | Read/write safe pin and observe pad | Voltage, pull, drive/slew, mux daisy-chain, wake and interrupt behavior |
| Accelerator | Identity, firmware load and trivial known vector | DMA, tensor layout, precision, coherency, concurrency, thermal throttling and utilization |

**Important:** an IP-specific test must use the correct external fixture and protocol revision. For example, a PCIe electrical test, a PCIe protocol test and an end-to-end storage workload are different test classes.

## 7. Performance validation: measure the bottleneck, not just the headline number

### 7.1 Essential metrics

- Throughput: bytes/s or transactions/s.
- Latency: mean, median, p95, p99, maximum and distribution.
- Bandwidth efficiency: measured payload / theoretical payload.
- Packet rate and loss for networking.
- FIFO minimum occupancy and underflow/overflow count.
- DMA descriptor completion latency and error count.
- Interrupt latency and service jitter.
- CPU/DSP/NPU utilization and stall cycles.
- Memory row-hit, refresh, queue occupancy and QoS counters.
- Power, temperature and frequency during the same workload.

### 7.2 Average bandwidth can hide a real-time failure

For an audio stream consuming 1.536 MB/s, a 4 KiB FIFO contains:

[
T_{empty}=4096/1{,}536{,}000 \approx 2.667\;ms
]

If a safety reserve of 25% is maintained, usable occupancy is 3072 bytes:

[
T_{reserve}=3072/1{,}536{,}000 \approx 2.0\;ms
]

A 2.1 ms service interruption violates that reserve even if the average DDR bandwidth over one second is abundant. Measure worst-case service gap and FIFO watermark, not only average bandwidth.

### 7.3 Counter correlation

For a shared-memory issue, capture counters from the same time window:

- Initiator request/response counts.
- AXI outstanding transactions and stall cycles.
- NoC ingress/egress occupancy and arbitration wait.
- DDR queue depth, row hits/misses and refresh.
- DMA bytes, descriptors and errors.
- FIFO watermark/underflow.
- Interrupt status and timestamps.
- CPU/DSP/NPU stall and performance counters.

Counters that are read sequentially may not represent the same instant. Use hardware snapshot/latch support if available, or mark the sampling skew.

## 8. Failure isolation: the hypothesis-driven method

### 8.1 The loop

```mermaid
flowchart TD
  A[Reproduce and freeze setup] --> B[Collect raw evidence]
  B --> C[Define competing hypotheses]
  C --> D[Choose one discriminating experiment]
  D --> E[Change one variable]
  E --> F[Run controlled test]
  F --> G{Evidence distinguishes cause?}
  G -- No --> C
  G -- Yes --> H[Confirm with independent test]
  H --> I[Root cause and containment]
  I --> J[Add regression and update errata]
```

A useful bug report contains:
- Exact board, silicon stepping and firmware hashes.
- Test command, parameters, workload and duration.
- Reproduction rate and sample count.
- Expected versus observed behavior.
- First failing timestamp and preceding events.
- Raw logs, register dumps, trace, waveforms and counter snapshots.
- Environmental conditions and instrument setup.
- Last known-good configuration.
- Minimal reproducer and one-variable experiments.

### 8.2 Symptom-to-domain triage

| Symptom | First domains to inspect | Discriminating evidence |
|---|---|---|
| No JTAG IDCODE | Power, reset, JTAG pins/chain, lifecycle | Rail/current, TCK/TMS/TDI/TDO, strap and reset |
| JTAG works, no UART | Boot mode, ROM, reference clock, pinmux | ROM status, reset cause, UART pad waveform |
| Boot stops at DDR | Rails, clock, PHY training, controller | Training stage/status, lane error, memory test |
| PCIe falls back to lower speed | Refclock, channel, equalization, PHY | LTSSM history, receiver status, eye/BER |
| Audio underrun only under camera load | NoC QoS, DDR latency, DMA/FIFO | Correlated service-gap and watermark counters |
| Camera CRC errors | Sensor lane rate, D-PHY/C-PHY, SI | Receiver error counters, lane state and scope |
| Display underflow | DDR arbitration, fetch burst, line FIFO | FIFO watermark, fetch latency, NoC grants |
| Random data corruption | DDR, cache coherency, DMA, address map | ECC syndrome, address pattern, cache policy |
| Warm reset fails, cold boot passes | Reset dependencies, retained state, PHY reinit | Reset-cause, domain sequence and stale status |
| Only hot/low-voltage failure | Timing margin, PLL, PHY, DRAM | PVT correlation and margin sweep |

Do not immediately label an intermittent failure "noise." Noise is a possible physical mechanism; the engineering task is to identify a measurable path from stimulus to failure.

## 9. Characterization: build operating margins, not one passing point

### 9.1 PVT matrix

Characterize across the product-defined range, not arbitrary stress values.

| Dimension | Sweep examples | Record |
|---|---|---|
| Voltage | Nominal and specified min/max corners | Rail at device pins, droop, current |
| Temperature | Specified cold/room/hot points | Device sensor and chamber temperature |
| Frequency | Supported OPPs and interface rates | Actual clock, lock, errors and throughput |
| Workload | Idle, peak, bursty, concurrent | Latency distribution, utilization, errors |
| Sample | Multiple silicon samples/steppings | Lot, wafer/sample identity and revision |
| Board/channel | Qualified board/cable/fixture variants | SI margin and interoperability |

### 9.2 Margin curves

For a parameter such as PHY sampling delay, sweep the documented training/diagnostic control within its legal range and measure errors. Plot pass/fail or BER against the control setting. The usable window is the contiguous region that meets the defined error criterion with required margin from both edges.

Do not confuse a debug register sweep with a normative compliance test. Use vendor-approved procedures and do not alter undocumented analog controls on production parts.

### 9.3 BER confidence example

If zero errors are observed in (N) independent bits, a common approximate 95% upper confidence bound is:

[
BER_{upper}\approx 3/N
]

To support an upper bound near (10^{-12}), test roughly (3\times10^{12}) bits with zero errors under the stated assumptions. At 25 Gb/s this takes:

[
t=3\times10^{12}/25\times10^9=120\;s
]

This is a statistical approximation; report confidence method, pattern, stress, receiver configuration, clocking and instrument calibration. Zero errors in a short test do not prove zero BER.

## 10. Test sequencing and automation

A useful automated test record has a stable schema:

```text
run_id, timestamp, board_rev, silicon_step, firmware_hash,
test_id, configuration_hash, voltage, temperature,
clock_rate, workload_seed, duration, result,
error_counters, performance_metrics, artifact_uris
```

Recommended automation layers:

1. Board inventory and safe power sequencing.
2. Identity and lifecycle check.
3. Clock/reset and boot milestone collection.
4. Register smoke tests.
5. IP functional tests.
6. Interface compliance/interoperability tests.
7. DMA/memory and concurrency stress.
8. PVT sweeps and long-duration tests.
9. Automatic failure bundle and report generation.

Make tests idempotent where possible. A retry must not silently erase the first failure. Preserve raw artifacts and distinguish "not run", "blocked", "inconclusive" and "failed" from "passed".

### Example pseudocode

```python
def run_case(board, case, config):
    run = create_run_record(board, case, config)
    assert safe_power_on(board)
    capture_power_and_clock_baseline(board, run)

    if not verify_identity_and_lifecycle(board, run):
        return finalize(run, "blocked", "identity/lifecycle")

    if not verify_reset_and_boot_milestones(board, run):
        return finalize(run, "failed", "reset/boot")

    result = execute_test(board, case, config)
    counters = snapshot_counters(board)
    artifacts = collect_logs_trace_waveforms(board)

    save_evidence(run, result, counters, artifacts)
    return finalize(run, classify(result, counters), "complete")
```

This is a workflow sketch, not a production-ready board-control API. Real automation must enforce electrical interlocks, access permissions, timeout/recovery policy and instrument safety.

## 11. Common post-silicon mistakes

1. Changing voltage, frequency and timing together, destroying causal information.
2. Trusting a register read without checking bus errors, clock state and register semantics.
3. Treating a PLL lock bit as proof of a clean clock.
4. Testing DDR through cache and believing DRAM was exercised.
5. Running DMA without checking cache ownership, IOMMU mapping and barriers.
6. Using a scope probe that materially loads the signal being measured.
7. Capturing only the final failure and not the events leading to it.
8. Reproducing on one board and generalizing to all samples.
9. Comparing logs from different firmware or silicon revisions.
10. Reporting only average throughput and hiding tail latency.
11. Treating a protocol analyzer pass as electrical margin proof.
12. Treating a compliance pass as proof of all system workloads.
13. Retrying a flaky test until it passes and discarding failure rate.
14. Writing a workaround without identifying the affected stepping and conditions.
15. Updating a test without preserving the original failing seed and evidence.

## 12. Pre-silicon to post-silicon correlation

| Pre-silicon artifact | Post-silicon counterpart |
|---|---|
| UVM sequence and seed | Reproducible firmware/workload and input seed |
| Assertion failure | Hardware status, trace and waveform evidence |
| Functional coverage bin | Explicit silicon test and result |
| Formal property | Observable invariant or approved diagnostic |
| CDC/RDC report | Clock/reset measurement and transition stress |
| UPF power intent | Rail, isolation, retention and wakeup measurement |
| Performance model | Counters and measured latency/bandwidth |
| PHY simulation | Compliance fixture, BERT, scope and margin test |
| Register model | Actual bus access and reset-value readback |
| Scoreboard mismatch | Independent golden/reference output comparison |

A post-silicon test should not simply repeat a simulation test at a slower speed. It should add physical effects, real firmware, external devices, board variation and measurement uncertainty.

## 13. Six hands-on labs

### Lab 1 — First-power-on checklist
Create a dependency-ordered checklist for a hypothetical SoC board. Include rail, clock, reset, strap, JTAG and boot milestones. Define explicit stop conditions.

**Deliverable:** one-page bring-up sequence and timestamped evidence template.

### Lab 2 — DDR failure classification
Given a synthetic log with training-stage failures, ECC syndromes and address-dependent corruption, classify each symptom into board/PHY/controller/software hypotheses.

**Deliverable:** hypothesis table and next discriminating experiment for each case.

### Lab 3 — Shared NoC/DDR contention
Model audio capture, camera writes, display reads and NPU DMA. Calculate average traffic and worst-case FIFO service gap. Propose a QoS experiment.

**Deliverable:** traffic matrix, FIFO budget and counter-correlation plan.

### Lab 4 — PHY margin and BER
Calculate UI, bit count and duration for a BER target. Build a margin sweep table with pass/fail boundaries and instrument setup metadata.

**Deliverable:** characterization worksheet and confidence statement.

### Lab 5 — Failure bundle automation
Write a Python script that parses a synthetic test log, extracts run metadata, identifies first error, and creates a summary with links to raw artifacts.

**Deliverable:** reproducible report; preserve all original logs.

### Lab 6 — Root-cause report
Use the case study below. Separate facts, hypotheses, experiments, root cause, workaround, permanent fix and regression.

**Deliverable:** engineering-quality failure analysis and signoff recommendation.

## 14. Integrated case study: audio capture fails only during camera + NPU load

**Observed:** 8-channel audio capture runs correctly alone. Under camera streaming and NPU inference, one capture period is occasionally late and an audio FIFO underrun counter increments.

### Step A — Establish the symptom

- Capture rate and sample format are fixed.
- Record exact DMA period size and interrupt cadence.
- Count underruns over a fixed number of minutes.
- Save audio clock measurements and FIFO watermark snapshots.
- Confirm the failure is not caused by CPU scheduling alone.

### Step B — Build competing hypotheses

| Hypothesis | Test |
|---|---|
| Audio clock drift | Measure BCLK/frame rate and compare to configured sample rate |
| DMA descriptor starvation | Inspect ring ownership, completion and refill latency |
| NoC arbitration delay | Snapshot request/grant/wait counters by initiator |
| DDR refresh/row conflict | Correlate service gaps with controller counters |
| Cache/coherency bug | Verify buffer mapping, ownership and synchronization |
| Interrupt latency | Capture IRQ assertion, entry and handler timestamps |

### Step C — Change one variable at a time

1. Audio + camera, NPU disabled.
2. Audio + NPU, camera disabled.
3. Audio + both, lower camera rate.
4. Audio + both, alter only documented QoS priority.
5. Audio + both, alter only DMA burst/descriptor configuration.
6. Repeat at multiple supported OPPs and temperatures.

Do not assume raising audio priority is the correct permanent fix: it can starve another real-time client. The solution must meet all subsystem latency requirements.

### Step D — Define acceptance criteria

- Zero audio FIFO underruns in the defined workload duration/sample count.
- No missing, duplicated or reordered samples.
- Camera frame-drop and display underflow counters remain within product limits.
- NPU workload completes within its specified latency/throughput target.
- DDR/NoC QoS and fairness requirements remain satisfied.
- Results repeat across required board/silicon samples and PVT corners.

### Step E — Close the loop

Add a regression reproducer, preserve the failing workload seed, update the integration test plan, document affected revisions and confirm the fix does not regress other clients.

## 15. Interview questions with answer checkpoints

1. **What is the difference between bring-up and validation?**  
   Bring-up establishes controlled operation; validation demonstrates requirements across use cases and conditions.

2. **Why can simulation pass while silicon fails?**  
   Unmodeled package/board SI/PI, analog behavior, process variation, integration, firmware and external interoperability.

3. **How do you prove DDR is actually being accessed?**  
   Use uncached/controlled mappings, correct cache maintenance, memory-controller counters and address-specific tests.

4. **Why is average bandwidth insufficient for audio/display?**  
   Real-time consumers fail on service gaps and tail latency, not just average throughput.

5. **What is the first experiment when a failure appears?**  
   Freeze the setup, reproduce, capture baseline evidence and choose an experiment that distinguishes hypotheses.

6. **How do you validate reset?**  
   Exercise each source and verify sequencing, register state, retained state, outstanding traffic and recovery.

7. **Why does JTAG access not prove the whole device is healthy?**  
   TAP/debug can be powered independently of CPU, memory, clocks or peripheral domains.

8. **What is the difference between characterization and compliance?**  
   Characterization measures behavior/margin over conditions; compliance tests defined requirements using prescribed procedures.

9. **How do you report zero errors in a BER test?**  
   State bit count, duration, confidence method, pattern, stress and setup; never report simply "BER = 0."

10. **How do you handle an intermittent failure?**  
    Preserve failure rate and seed, collect pre-failure trace/counters, minimize variables and retain every failed run.

11. **What makes a good silicon bug report?**  
    Reproduction, exact revisions, expected/observed, raw evidence, conditions, minimal test and impact.

12. **When is a workaround acceptable?**  
    When risk, affected revisions, conditions, performance impact and permanent fix are documented and approved.

13. **Why correlate hardware counters with trace?**  
    Counters quantify resource behavior; trace reconstructs event ordering and causal context.

14. **What is the risk of changing multiple knobs in a lab experiment?**  
    Causality becomes ambiguous and the result is not reproducible.

15. **What evidence is required for signoff?**  
    Requirement-linked results, coverage of conditions, known limitations, residual risk, reproducible artifacts and authorized approval.

## 16. Signoff checklist

- [ ] Board, silicon stepping, firmware and test configuration are uniquely identified.
- [ ] Power rails, current, clocks, reset and straps meet documented requirements.
- [ ] Boot and secure lifecycle paths are validated, including failure/recovery.
- [ ] SRAM/DDR and DMA tests prove the intended physical path is exercised.
- [ ] All required interfaces pass functional and applicable compliance/interoperability tests.
- [ ] Address map, IOMMU, coherency and security boundaries are exercised.
- [ ] Concurrent real-time workloads meet throughput, latency and FIFO limits.
- [ ] Reset, power transition, suspend/resume and error recovery are tested.
- [ ] PVT and sample/board variation meet the defined characterization plan.
- [ ] Instrument calibration and measurement uncertainty are recorded.
- [ ] Failures have owners, root cause or explicit containment, and regression coverage.
- [ ] Errata and affected stepping/workaround matrix are reviewed.
- [ ] Open risks and exclusions have named owners and approval.

A signoff is a statement about tested requirements and conditions—not a claim that no undiscovered defect exists.

## 17. Authoritative references and implementation examples

### Standards and ecosystem test programs
- [PCI-SIG Compliance Program](https://pcisig.com/developers/compliance-program) — electrical, configuration, link and transaction testing; interoperability workshops.
- [JEDEC Standards](https://www.jedec.org/standards-documents) — use the exact DDR/LPDDR generation and revision applicable to the device. DDR5 JESD79-5D:2025 supersedes earlier JESD79-5C revisions.
- [IEEE 1149.1 boundary-scan standard](https://standards.ieee.org/ieee/1149.1/10546/) — boundary-scan architecture and test access.
- [USB-IF Compliance](https://www.usb.org/compliance) — USB compliance resources and procedures.
- [Ethernet Alliance interoperability](https://ethernetalliance.org/) — public ecosystem and interoperability resources.

### Silicon and software observability
- [Linux CoreSight documentation](https://docs.kernel.org/trace/coresight/index.html) — trace source, link and sink infrastructure.
- [Linux perf documentation](https://perf.wiki.kernel.org/) — performance-counter and trace analysis.
- [OpenOCD documentation](https://openocd.org/doc/html/) — JTAG/SWD debug and target access.
- [OpenTitan verification methodology](https://opentitan.org/book/doc/contributing/dv/methodology/index.html) — public example of verification planning and evidence.
- [NIST Hardware Security](https://csrc.nist.gov/projects/hardware-security) — lifecycle-aware hardware assurance context.

**Source discipline:** protocol specifications define normative electrical/protocol requirements. Vendor programming guides define implementation-specific registers and training. Lab procedures define measurement setup. Never substitute one category for another.

---

## Session 37 completion exercise

Produce a short validation plan for one hypothetical SoC with:
- 4-core CPU, DSP, NPU and GPU.
- 32-bit LPDDR/DDR interface.
- PCIe and Ethernet.
- Four-channel camera capture.
- Eight-channel audio capture and display output.
- Shared NoC and IOMMU.

Your plan must contain:
1. First-power-on dependency sequence.
2. Boot and DDR milestone list.
3. Per-IP smoke and compliance test matrix.
4. Shared-memory traffic and worst-case service-gap budget.
5. PVT and sample matrix.
6. Failure-evidence schema and root-cause workflow.
7. Explicit pass/fail criteria and residual-risk statement.

## Next lesson — Session 38

**Complete SoC Engineering Capstone:** produce a reference SoC architecture and engineering release package combining the address map, IP integration contracts, clock/reset/power dependencies, DMA/coherency/security matrix, verification plan, post-silicon validation plan, characterization matrix, failure triage and signoff checklist.

The capstone will use one consistent hypothetical multimedia/compute SoC so the deliverables form a coherent engineering project rather than disconnected examples.
