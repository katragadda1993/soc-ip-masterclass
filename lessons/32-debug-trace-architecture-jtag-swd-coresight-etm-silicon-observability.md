# Lesson 32 — Debug and Trace Architecture: JTAG, SWD, CoreSight, ETM, Trace Fabric and Silicon Observability

**Curriculum:** SoC IP Masterclass — Basics to Silicon Engineering  
**Duration:** 60 minutes | **Level:** Intermediate → advanced  
**Perspective:** IP architecture, DFT integration, firmware/debug tooling, pre-silicon verification and post-silicon root cause

> **Source discipline:** IEEE/Arm/RISC-V specifications define architectural contracts. CoreSight component choices and register maps vary by implementation and generation. Diagrams and register examples below are generic unless explicitly identified as a standard or public implementation. Historical interpretation is labeled; no proprietary vendor design history is assumed.

## Learning outcomes

By the end, you should be able to:
1. Explain why boundary scan, run-control debug and instruction trace are different capabilities.
2. Walk through the IEEE 1149.1 TAP state machine and IR/DR scan operation.
3. Distinguish JTAG from Arm SWD and understand the Debug Access Port (DAP) abstraction.
4. Draw a trace path from CPU/ETM sources through ATB funnels/replicators into TMC/ETB/ETR or TPIU.
5. Explain triggers, timestamps, synchronization, trace loss and buffer sizing.
6. Identify reset, clock, power, security and bus dependencies that make debug fail.
7. Build a verification and silicon bring-up plan using OpenOCD/GDB and vendor tooling.

## 60-minute plan

| Time | Topic |
|---:|---|
| 0–7 min | Historical backstory and observability taxonomy |
| 7–17 min | IEEE 1149.1 JTAG, TAP FSM and boundary scan |
| 17–25 min | SWD, DAP and processor run-control |
| 25–38 min | CoreSight trace sources, fabric and sinks |
| 38–45 min | Registers, programming sequence, bandwidth and buffer sizing |
| 45–54 min | DFT, verification, security and post-silicon debug |
| 54–60 min | Worked failure investigation, exercises and interview review |

---

## 1. Why debug and trace are first-class SoC IP

A software log tells you what software chose to report. A debugger can halt a processor and inspect state. A trace unit can record execution history with limited perturbation. Boundary scan can control/observe package pins for board test. Scan and memory BIST target manufacturing defects. These are complementary—not interchangeable—observability mechanisms.

### 1.1 Historical backstory: the access problem changed

**Documented milestones**
- **Mid-1980s:** Dense surface-mount packages, fine-pitch leads and BGA-style packaging reduced physical access to individual PCB connections. Traditional bed-of-nails and in-circuit probing became increasingly difficult. A Texas Instruments application note describes the European test-engineering effort that began in 1985 and evolved from ETAG into the Joint Test Action Group (JTAG).
- **21 May 1990:** IEEE published IEEE 1149.1-1990, *Test Access Port and Boundary-Scan Architecture*. The standard defined an on-chip serial access port and test logic, including a boundary-scan register, to test interconnections on assembled boards.
- **1990s onward:** Revisions and related standards extended the test-access ecosystem. BSDL descriptions made device boundary-scan behavior discoverable by board-test tools.
- **Processor debug evolved separately:** CPU vendors added architectural run-control and register access. Arm's CoreSight family organizes debug and trace components into a discoverable infrastructure rather than treating a processor's JTAG pins as the whole debug system.
- **Modern trace:** Trace sources, ATB fabrics, funnels, replicators, trace memory controllers and system-memory sinks let multiple cores/peripherals produce execution or instrumentation history. Current Arm guidance still describes this source–fabric–sink structure.
- **RISC-V external debug:** The RISC-V Debug Specification defines a transport-independent Debug Module, with optional features such as a Program Buffer, and can use JTAG as a transport. This separates the external transport from the processor-facing debug semantics.

**Design rationale — interpretation, not private design history:** Boundary scan solved loss of physical access to board nets. Run-control debug solved the need to inspect processor state and control execution. Trace solved the temporal blind spot: a halted snapshot often cannot explain the sequence that led to a failure. The architecture therefore grew in layers—transport, access port, debug logic, trace source, trace routing and trace sink—because these functions have different bandwidth, timing, security and implementation costs.

### 1.2 Four observability planes

| Plane | Primary question | Typical mechanism | What it does not provide by itself |
|---|---|---|---|
| Board interconnect test | Are package/PCB connections correct? | IEEE 1149.1 boundary scan | CPU execution history |
| Run-control debug | What is the CPU doing now? | Halt, resume, step, registers, memory | Full prior instruction history |
| Trace/instrumentation | What happened over time? | ETM/STM, trace fabric and sink | Unlimited history; trace can overflow |
| Manufacturing structural test | Are internal logic/memory structures defective? | Scan, MBIST, IEEE 1500/1687 infrastructure | General software debugging |

**Key distinction:** JTAG is a test-access transport/interface and associated architecture. It is commonly reused to reach processor debug logic, but “JTAG” does not mean “CPU debugger” and does not guarantee that a given device implements boundary scan, run-control, trace access or flash programming.

## 2. IEEE 1149.1 JTAG: signals, TAP and scan transactions

### 2.1 Physical signals

| Signal | Direction at target | Function |
|---|---|---|
| TCK | Input | Test clock; clocks TAP state transitions |
| TMS | Input | Selects next TAP state |
| TDI | Input | Serial data into selected instruction/data register |
| TDO | Output | Serial data out; commonly changes on one TCK edge and is sampled on the other per device timing |
| TRSTn | Optional input | Asynchronous TAP reset on devices that implement it |

A board may connect several TAPs in a daisy chain:

`TDI_{host} → TDI_0 → TDO_0/TDI_1 → … → TDO_n → TDO_{host}`

All devices share TCK and TMS. Chain order, IR lengths and IDCODE presence must be known to construct correct scans.

### 2.2 TAP controller state machine

The Test Access Port (TAP) controller is a 16-state FSM. TMS is sampled on the active TCK edge. Five consecutive TMS=1 clock cycles force Test-Logic-Reset from any state.

```mermaid
stateDiagram-v2
  [*] --> TestLogicReset
  TestLogicReset --> RunTestIdle: TMS=0
  TestLogicReset --> TestLogicReset: TMS=1
  RunTestIdle --> RunTestIdle: TMS=0
  RunTestIdle --> SelectDR: TMS=1
  SelectDR --> CaptureDR: TMS=0
  SelectDR --> SelectIR: TMS=1
  CaptureDR --> ShiftDR: TMS=0
  CaptureDR --> Exit1DR: TMS=1
  ShiftDR --> ShiftDR: TMS=0
  ShiftDR --> Exit1DR: TMS=1
  Exit1DR --> PauseDR: TMS=0
  Exit1DR --> UpdateDR: TMS=1
  PauseDR --> PauseDR: TMS=0
  PauseDR --> Exit2DR: TMS=1
  Exit2DR --> ShiftDR: TMS=0
  Exit2DR --> UpdateDR: TMS=1
  UpdateDR --> RunTestIdle: TMS=0
  UpdateDR --> SelectDR: TMS=1
  SelectIR --> CaptureIR: TMS=0
  SelectIR --> TestLogicReset: TMS=1
  CaptureIR --> ShiftIR: TMS=0
  CaptureIR --> Exit1IR: TMS=1
  ShiftIR --> ShiftIR: TMS=0
  ShiftIR --> Exit1IR: TMS=1
  Exit1IR --> PauseIR: TMS=0
  Exit1IR --> UpdateIR: TMS=1
  PauseIR --> PauseIR: TMS=0
  PauseIR --> Exit2IR: TMS=1
  Exit2IR --> ShiftIR: TMS=0
  Exit2IR --> UpdateIR: TMS=1
  UpdateIR --> RunTestIdle: TMS=0
  UpdateIR --> SelectDR: TMS=1
```

The diagram shows the canonical TAP transitions; a test tool normally generates TMS sequences rather than asking an engineer to manually drive each state.

### 2.3 Instruction and data registers

The TAP contains an Instruction Register (IR) and selects a Data Register (DR) according to the currently updated instruction.

Common instructions include:
- **BYPASS:** Selects a one-bit bypass register, useful for skipping a device in a chain.
- **IDCODE:** Selects a device identification register when implemented.
- **SAMPLE/PRELOAD:** Samples pin state or preloads boundary values without necessarily driving them immediately.
- **EXTEST:** Uses boundary-scan cells to drive/observe external connections under test conditions.
- **INTEST:** May support internal test access; implementation and standard revision matter.
- **USER-defined instructions:** May expose vendor-specific debug or test registers.

Do not assume every optional instruction is implemented. Read the device's BSDL and data sheet.

### 2.4 Boundary-scan cell concept

A boundary-scan cell sits near an I/O boundary. In normal mode, functional signals pass through. In test mode, cells can capture pin values or drive controlled values. This creates virtual test points at package pins.

```mermaid
flowchart LR
  CoreOut[Core output] --> MUX[Boundary cell / output mux] --> Pad[Package pin]
  Pad --> IN[Input boundary cell] --> CoreIn[Core input]
  TDI --> BS[Serial boundary-scan register] --> TDO
  BS -. capture / update control .-> MUX
```

A board-level interconnect test can drive one device's output and capture the result at another device's input, subject to safe test modes, board topology and electrical constraints.

### 2.5 Scan transaction walkthrough

1. Enter Shift-IR path and shift the opcode into the IR.
2. Move through Exit1-IR to Update-IR; selected DR becomes active.
3. Enter Capture-DR, then Shift-DR.
4. Shift serial test data through the selected DR; TDO returns captured bits.
5. Exit and enter Update-DR to apply shifted values where the instruction defines update behavior.
6. Return to Run-Test/Idle if required by the instruction.

**Timing note:** TDI/TMS setup and hold, TDO valid windows, maximum TCK and reset behavior are device-specific electrical constraints. A slow TCK is a useful bring-up tactic, not a substitute for checking signal integrity and chain configuration.

## 3. Processor run-control: JTAG, SWD and the debug access path

### 3.1 Layered debug architecture

A typical Arm-style debug path is:

```mermaid
flowchart LR
  Host[Debugger: GDB / IDE] --> Probe[Debug probe]
  Probe -->|JTAG or SWD| DP[Debug Port]
  DP --> AP[Access Port]
  AP --> BUS[APB / AXI / memory access path]
  AP --> D[Core debug logic]
  D --> CPU[CPU registers / halt / step]
  D --> BP[Breakpoints / watchpoints]
```

- The **transport** moves debug operations between probe and target.
- The **Debug Port (DP)** provides the external debug interface.
- An **Access Port (AP)** exposes system resources, such as memory-mapped debug registers or bus access.
- Core debug logic implements halt/resume, single-step, breakpoints, watchpoints and processor-specific state access.

The exact DP/AP types and register layouts depend on the Arm Debug Interface version and SoC integration.

### 3.2 JTAG versus SWD

| Property | JTAG | Arm SWD |
|---|---|---|
| Main wires | TCK, TMS, TDI, TDO (+ optional TRST) | SWCLK, bidirectional SWDIO |
| Primary model | TAP and IR/DR scan | Serial debug access protocol |
| Boundary scan | Yes, when IEEE 1149.1 logic is implemented | No |
| Board pin cost | More signals | Fewer signals |
| Ecosystem | Broad multi-vendor test/debug | Arm-specific debug transport |
| Coexistence | Some targets support both | Some targets support both |

SWD reduces the signal count for debug access on pin-constrained embedded boards. It is not a universal replacement for JTAG: board test, multi-device chains and non-Arm devices remain important JTAG use cases.

### 3.3 What run-control actually does

- **Halt:** Request the core to enter a debug state at a permitted architectural boundary.
- **Resume:** Allow instruction execution to continue.
- **Single-step:** Execute a controlled instruction step, subject to architecture and exception semantics.
- **Register access:** Read/write GPRs, control/status registers and debug state when permitted.
- **Software breakpoint:** Replace/interpret an instruction or use an architectural breakpoint mechanism.
- **Hardware breakpoint:** Comparator matches an instruction address.
- **Watchpoint:** Comparator matches a data address and sometimes access type/size.
- **Memory access:** Debugger may access memory through the halted core, a system bus access port or an implementation-specific route.

A memory read while the core is halted can still be misleading if caches, write buffers, DMA agents or other cores are active. Establish whether the access is coherent, whether the core is halted in a safe state and whether the observed address is physical or virtual.

### 3.4 RISC-V comparison

The RISC-V External Debug architecture deliberately separates transport from the Debug Module. The Debug Module provides hart discovery/status, halt/resume and abstract register access; a Program Buffer may let the debugger execute a short sequence on a halted hart. Implementations can differ in optional features. This is a useful example of a portable architectural contract over different physical transports.

## 4. CoreSight-style trace architecture

Run-control answers “what is the CPU doing now?” Trace answers “what sequence of events led here?” Trace is a stream, so source generation, transport bandwidth, sink capacity and timestamp/synchronization all matter.

### 4.1 Source–fabric–sink model

```mermaid
flowchart LR
  subgraph Sources
    CPU0[CPU 0 + ETM]
    CPU1[CPU 1 + ETM]
    STM[System Trace Macrocell]
    HW[Hardware trace source]
  end
  CPU0 --> ATB[ATB trace fabric]
  CPU1 --> ATB
  STM --> ATB
  HW --> ATB
  ATB --> F[Funnel: arbitrate and merge]
  F --> R[Replicator: fan out]
  R --> TMC[TMC: ETF / ETB / ETR]
  R --> TPIU[TPIU: external trace port]
  TMC --> SRAM[On-chip trace RAM]
  TMC --> DDR[System memory via ETR]
  TPIU --> Probe[External trace capture]
```

**Typical component roles**
- **ETM (Embedded Trace Macrocell):** Processor instruction/control-flow trace source. It emits compressed trace packets rather than a full instruction word every cycle.
- **STM (System Trace Macrocell):** Software instrumentation source. Software writes stimulus packets to record application/OS events.
- **CTI/CTM (Cross Trigger Interface/Matrix):** Distributes trigger events between cores, trace blocks and debug logic.
- **ATB (AMBA Trace Bus):** Carries trace data between sources, funnels and sinks.
- **Funnel:** Multiplexes multiple trace sources onto a shared downstream trace path.
- **Replicator:** Duplicates trace traffic to multiple sinks/consumers.
- **TMC (Trace Memory Controller):** Configurable trace capture/storage function; product variants may include ETF, ETB or ETR modes.
- **ETB (Embedded Trace Buffer):** Captures trace into on-chip memory.
- **ETF (Embedded Trace FIFO):** FIFO-style trace buffering in the trace path.
- **ETR (Embedded Trace Router):** Writes trace to system memory; acts as a bridge between trace and memory fabrics.
- **TPIU (Trace Port Interface Unit):** Formats trace for export through external trace pins.

Not every SoC implements every block. Names and programming models vary across CoreSight generations.

### 4.2 ETM trace is compressed, not a raw instruction log

An instruction trace source may emit packets describing:
- Synchronization points.
- Address or branch information.
- Exception/interrupt entry and return.
- Context/VMID/ASID changes, where configured.
- Trace enable/disable and trigger events.
- Atom or branch outcomes, depending on architecture and configuration.

A decoder reconstructs the execution flow using the trace stream and the exact executable image/symbols. If the binary does not match the silicon image, decoded source lines can be wrong even when trace capture is healthy.

### 4.3 Trace synchronization and timestamps

Trace decoders need periodic synchronization and enough context to interpret compressed packets. Timestamp sources correlate events across cores and instrumentation blocks. If clock domains differ, timestamp frequency and synchronization behavior must be understood before calculating cross-source latency.

A missing sync packet, dropped trace data, timestamp discontinuity or stale image can produce plausible-looking but incorrect reconstruction.

### 4.4 Funnel and backpressure

A funnel arbitrates among input trace sources. If multiple sources present data together, one may be accepted while others are stalled, depending on the ATB handshake and implementation. Trace source FIFOs must absorb temporary contention. Sustained offered load above downstream capacity eventually causes backpressure, source throttling or data loss according to the configured behavior.

**Integration rule:** Verify the full path—not only the ETM. A working source connected to an unclocked funnel or a locked TMC is not useful observability.

## 5. Registers and programming sequence

### 5.1 Register-map groups

There is no single universal register map for “JTAG + CoreSight.” Use the exact IP revision's architecture specification and SoC TRM.

| Block | Common register concepts | Purpose |
|---|---|---|
| TAP | IR, selected DR, IDCODE | Select and access test/debug registers |
| Arm DP | IDR, CTRL/STAT, SELECT, RDBUFF | Discover/configure debug access |
| AP | CSW, TAR, DRW (ADI examples) | Configure bus access and transfer data |
| Core debug | DHCSR/DCRSR/DCRDR (Cortex-M examples) | Halt, step and access core registers |
| ETM | Trace control, event/resource selectors, address comparators | Configure trace generation |
| CTI | Trigger input/output control, channel mapping | Cross-trigger debug/trace events |
| TMC | Control, status, mode, buffer pointers, formatter | Capture and manage trace |
| Component ID | PIDR/CIDR and architecture identification registers | Discover component identity/revision |

**Example only:** Cortex-M Debug Halting Control and Status Register (DHCSR) uses a debug key when software writes control bits; do not transplant Cortex-M offsets or semantics to an Arm A-profile CoreSight implementation.

### 5.2 Safe bring-up sequence

1. Confirm target power rails, reference clocks and reset release.
2. Start with a conservative JTAG TCK or supported SWD clock.
3. Reset TAP/transport and enumerate the chain or read the DP identity.
4. Read IDCODE/component identity and confirm expected silicon revision.
5. Establish debug authentication and lifecycle permissions.
6. Discover APs and verify a safe, documented memory/register read.
7. Halt one core; inspect PC, status and reset cause.
8. Configure a minimal breakpoint and single-step test.
9. Enable trace source; configure trace ID, event filters and synchronization.
10. Configure funnel/replicator and sink; unlock/program/enable according to the IP guide.
11. Trigger capture, stop or wrap the buffer, and decode with the matching image.
12. Record configuration, timestamps, overflow flags and data-loss indicators.

Do not assume a trace sink can be programmed before its power/clock domain is active or before its lock mechanism is opened. Lock access, authentication and register write sequencing are implementation-specific.

### 5.3 Linux and tool flow

- **OpenOCD:** Provides debug-adapter, JTAG TAP, SWD/DAP, target, flash and GDB-server support. Configuration identifies the adapter, transport, TAP/DAP and target.
- **GDB:** Source-level control via a remote target, including breakpoints, register inspection and memory access.
- **Probe/vendor tools:** May add trace capture, ETM decoding, CTI routing and device-specific initialization.
- **Linux perf/ftrace/trace-cmd:** Useful for OS-visible software events and PMU/perf data. These are not substitutes for hardware ETM instruction trace.
- **Trace decoder:** Must use matching executable images, symbols, architecture options and trace configuration.

## 6. Performance: trace bandwidth and buffer sizing

Trace is a bandwidth problem. Estimate before enabling multiple sources.

### 6.1 Simple average-rate example

Assume:
- Four trace sources.
- Each averages 12 MB/s during the selected workload.
- Aggregate average = (4 	imes 12 = 48) MB/s.
- Add 25% engineering headroom for bursts and packet overhead.

[
R_{design}=48 	imes 1.25=60 	ext{MB/s}
]

For a 16 MiB trace buffer:

[
T_{capture}=rac{16 	ext{MiB}}{60 	ext{MiB/s}}approx0.267 	ext{s}
]

This is an illustrative average-rate model. Real trace is bursty and compression-dependent. Calculate per-source peak/average rates, ATB width/clock, funnel arbitration, sink write bandwidth, formatter overhead and any memory-system contention.

### 6.2 ATB raw transport ceiling

For an ATB path of width (W) bits and clock (f), the theoretical raw data ceiling is:

[
B_{raw}=rac{W}{8}	imes f
]

For 32 bits at 250 MHz:

[
B_{raw}=4 	ext{bytes}	imes250 	ext{MHz}=1{,}000 	ext{MB/s}
]

This is not guaranteed payload throughput. Handshake idle cycles, arbitration, packet utilization and downstream sink limitations reduce effective throughput.

### 6.3 Buffer sizing checklist

- Measure or estimate trace rate under representative workload and worst-case interrupt/branch behavior.
- Decide whether the sink is circular (overwrite old data) or stop-on-full.
- Define trigger position and pre-/post-trigger capture requirements.
- Include synchronization and timestamp packets.
- Monitor formatter overflow, source FIFO overflow and sink-full status.
- Consider ETR DMA bandwidth, IOMMU permissions, cacheability and memory QoS.
- Reserve enough memory and prevent the OS allocator from reusing an active trace buffer.

## 7. DFT: scan, MBIST, IEEE 1500 and IEEE 1687

Debug/trace IP coexists with design-for-test infrastructure, but the goals differ.

### 7.1 Scan test
Scan chains replace or augment sequential storage with scan-capable flops so test patterns can control internal state and observe responses. ATPG targets manufacturing defects such as stuck-at and transition faults. Scan enable, test clocks, reset behavior, compression and chain partitioning are part of DFT architecture.

### 7.2 MBIST
Memory Built-In Self-Test applies algorithmic sequences to SRAM/embedded memories. A March-style algorithm can detect classes of memory faults; the exact algorithm and repair flow depend on the memory compiler and product requirements. MBIST is not a software debugger and does not prove functional correctness of the memory controller.

### 7.3 IEEE 1500 and 1687
- **IEEE 1500:** Defines a testability method for embedded core-based ICs, including a wrapper architecture and Core Test Language (CTL) to help core designers and integrators communicate test access.
- **IEEE 1687 (IJTAG):** Defines access methodology for embedded instruments through an on-chip network. Instruments may include test, monitor and debug features; the actual instrument behavior is defined elsewhere.

These standards address embedded test/instrument access; do not confuse them with IEEE 1149.1 board-level boundary scan.

## 8. Clock, reset, power and security integration

### Clock
- TCK/SWCLK may be independent of functional clocks.
- Core debug logic may be clocked only when a CPU clock domain is available.
- ETM and ATB may use separate clocks; asynchronous crossings require correct CDC handling.
- Trace sinks may be clock-gated when disabled; wake/enable ordering must be documented.
- A stopped core clock can make halt/resume appear broken even while the TAP remains responsive.

### Reset
- TAP reset, debug reset, core reset and system reset are distinct concepts.
- A system reset may reset the CPU but preserve debug access, or may reset debug state too; this is implementation-specific.
- Reset-catch is valuable for debugging from the first instruction.
- Reset during trace capture must leave sink pointers and status interpretable.

### Power
- Debug/trace domains may be powered down independently.
- Retention policy determines whether trace state survives low-power entry.
- A debugger can prevent deep idle if debug power requests remain asserted.
- Validate low-power entry/exit with debug attached and detached.

### Security
- Production devices may disable invasive debug or require authenticated unlock.
- Trace can reveal secrets, addresses, control flow and user data.
- Debug authentication, trace authorization, scan permissions and lifecycle controls must be enforced in hardware.
- Secure firmware may need to filter or suppress sensitive trace.
- Do not treat a hidden connector or disabled IDE option as a security boundary.

## 9. Common design and integration bugs

| Symptom | Likely root cause | First diagnostic |
|---|---|---|
| No JTAG IDCODE | Wrong pinmux/voltage, reset, chain order, TCK too fast | Scope TCK/TMS/TDI/TDO; slow TCK; check BSDL |
| TAP responds but CPU cannot halt | Debug clock/power, auth lock, reset policy | Read DP/AP identity and debug status |
| Halt works but memory reads are stale | Cache/coherency, wrong address space, active DMA | Compare core-mediated vs bus AP read; quiesce masters |
| Trace source active but sink empty | Funnel/replicator route, sink lock/clock | Check each component's enable/status |
| Trace ends early | Buffer full, source overflow, bandwidth mismatch | Inspect overflow/full flags and rate |
| Trace decodes nonsense | Wrong ELF/image, trace ID config, missing sync | Verify binary hash, symbols and decoder config |
| Cross-core ordering confusing | Timestamp/sync configuration, independent clocks | Validate timestamp source and synchronization |
| Debug fails after low power | Debug domain off, clock/reset sequencing | Capture power/clock/reset status |
| Production debug unexpectedly open | Lifecycle policy or reset default bug | Audit every debug/scan/trace ingress path |

## 10. Pre-silicon verification plan

### Protocol and functional tests
- TAP FSM transitions, reset from every state, IR/DR capture/shift/update.
- Multi-TAP chain enumeration with varied IR lengths and bypass devices.
- Boundary-scan safe pin behavior and EXTEST/SAMPLE behavior for supported pins.
- Debug halt/resume/step, breakpoint and watchpoint hit/miss.
- Multi-core halt and cross-trigger behavior.
- ETM filters, trace enable/disable, exception events and synchronization.
- Funnel arbitration under simultaneous source activity.
- Replicator fan-out and sink backpressure.
- TMC wrap/stop/full/flush and ETR memory-write behavior.
- Trace overflow/error flags and recovery.
- Debug authentication across lifecycle states.

### Assertions / properties (illustrative pseudocode)

```systemverilog
// A disabled trace source must not issue valid ATB transfers.
assert property (@(posedge atclk) disable iff (!atrst_n)
  !trace_enable |-> !atvalid);

// A sink-full condition must not silently claim a successful write.
assert property (@(posedge sink_clk) disable iff (!sink_rst_n)
  sink_full && sink_write_attempt |-> sink_overflow_or_backpressure);

// A locked debug block must reject unauthorized register writes.
assert property (@(posedge dbg_clk) disable iff (!dbg_rst_n)
  dbg_locked && !auth_ok && dbg_write |-> !dbg_write_accept);
```

Adapt these to the actual handshake and pipeline latency. For an AXI-based ETR, verify AXI protocol compliance, outstanding writes, response errors, burst boundaries, IOMMU translation, memory ordering and coherency.

### Coverage dimensions
- TAP state and instruction cross coverage.
- Chain length, IR length and bypass position.
- Debug state × reset source × lifecycle.
- Core count × trigger source × trigger destination.
- Trace source count × simultaneous activity × sink mode.
- Buffer size × overflow policy × stop/wrap mode.
- Clock/power state × debug/trace enable state.
- Security attribute × access path × lock/auth state.

## 11. Post-silicon bring-up and validation

### Phase A — electrical and TAP sanity
1. Verify target voltage and ground reference.
2. Confirm pinmux/strap configuration and reset.
3. Observe TCK, TMS, TDI and TDO at the package/connector.
4. Start at low TCK and read IDCODE.
5. Enumerate all TAPs; compare with board topology and BSDL.

### Phase B — run-control
1. Read debug identity/status.
2. Confirm authentication and power/clock state.
3. Halt one core and read PC/status registers.
4. Set a hardware breakpoint at a known address.
5. Resume, hit breakpoint, single-step, then detach safely.
6. Repeat across reset and low-power transitions.

### Phase C — trace
1. Enable one source only.
2. Capture into a small on-chip buffer.
3. Confirm trace synchronization and decode against the exact image.
4. Add funnel inputs one at a time.
5. Add timestamp and cross-trigger sources.
6. Move to ETR/system-memory capture and monitor AXI/NoC traffic.
7. Stress with multiple cores, interrupts and DMA.
8. Record trace loss, sink-full and bandwidth counters.

### Phase D — characterization
Sweep supported TCK/SWCLK rates, core frequency, trace-source count, trace port width/rate, buffer size, workload branch intensity, voltage and temperature. Record connection success, halt latency, trace throughput, data-loss rate, decode quality and power impact. Do not assume a debug probe's configured clock equals the waveform at the target pin.

### Example: triaging a rare crash
- Preserve crash dump and reset cause first.
- Check if a hardware trace trigger was armed before enabling broad trace.
- Trigger on exception entry, watchdog warning or a known address range.
- Capture a bounded pre-trigger window and a short post-trigger window.
- Correlate ETM instruction flow with STM software markers, interrupt status, PMU counters and memory logs.
- Verify exact firmware build ID and symbol file.
- If trace has overflow, reduce sources or filters and repeat; do not infer missing events.

## 12. Worked calculations

**A. TAP scan time**

A device has a 10-bit IR and a selected 128-bit boundary-scan DR. Ignore state-transition overhead and assume one shift bit per TCK. A full IR plus DR scan needs at least (10+128=138) shift clocks. At 1 MHz this is at least 138 µs, plus TAP navigation and update clocks. A chain adds the IR/DR lengths of all devices, including bypass bits.

**B. Trace retention**

A 32 MiB sink receives 40 MiB/s average trace:

[
T=rac{32}{40}=0.8 	ext{s}
]

If the goal is 2 seconds of pre-trigger history, the required capacity at this rate is approximately (80) MiB, before safety margin and burst effects.

**C. External trace pins**

If a trace port exports 4 data bits at 100 MHz DDR, the raw theoretical transfer ceiling is:

[
4 	ext{bits}	imes 2	imes100 	ext{MHz}=800 	ext{Mbit/s}
]

Actual payload throughput is lower due to framing, clocking constraints and protocol overhead. Pin count, signal integrity and board routing become system-level trade-offs.

## 13. Hands-on exercises

1. **TAP state machine:** Write a small Python/SystemVerilog model that accepts TMS and produces the 16 TAP states. Test five TMS-high cycles from every state.
2. **Chain-length calculator:** Given TAP IR lengths and selected DR lengths, calculate minimum scan clocks for IDCODE, BYPASS and boundary-scan operations.
3. **Debug path diagram:** Draw JTAG/SWD → DP → AP → core debug and memory access. Mark clock, reset, power and security boundaries.
4. **Trace bandwidth estimator:** Model four bursty sources, funnel contention and finite sink storage. Report overflow probability under several buffer sizes.
5. **Failure injection:** Disable the funnel clock, lock the sink, mismatch trace IDs, or reset during capture. Define expected status and recovery.
6. **Board bring-up checklist:** Build a one-page checklist for voltage, pinmux, TAP chain, BSDL, reset, TCK, IDCODE, authentication and safe detach.

## 14. Interview questions

1. Why was boundary scan needed when bed-of-nails testing already existed?
2. What is the difference between JTAG and IEEE 1149.1?
3. What are TCK, TMS, TDI and TDO?
4. Why does five TMS-high clocks reset the TAP?
5. What is the difference between IR and DR scans?
6. Explain BYPASS, IDCODE, SAMPLE/PRELOAD and EXTEST.
7. How does a boundary-scan cell test a PCB connection?
8. Does JTAG always mean that CPU debug is available?
9. What is the difference between JTAG and SWD?
10. Explain DP and AP in an Arm debug architecture.
11. What is the difference between halt debug and instruction trace?
12. What does an ETM emit, and why is trace compressed?
13. What does a trace funnel do? What does a replicator do?
14. Compare ETB, ETF, ETR and TPIU roles.
15. Why does a trace decoder need the exact ELF/image?
16. How do you calculate trace buffer retention time?
17. What causes trace overflow even when the average rate is below sink bandwidth?
18. How do CTI/CTM cross-trigger events help debug?
19. Why can memory contents look stale when a CPU is halted?
20. What changes when debug logic is in a separate power domain?
21. How should production lifecycle affect debug and trace?
22. What is the difference between scan test and MBIST?
23. What problem does IEEE 1500 address?
24. What would you check if IDCODE works but CPU halt fails?
25. How would you capture a rare crash with minimal trace perturbation?

## 15. Review checklist

- [ ] Boundary scan, run-control, trace and DFT are treated as separate functions.
- [ ] TAP chain topology, IR lengths, IDCODE and BSDL are known.
- [ ] JTAG/SWD transport and DP/AP/core paths are understood.
- [ ] Debug authentication and lifecycle policy are verified.
- [ ] Trace sources, IDs, funnels, replicators and sinks are configured consistently.
- [ ] Trace bandwidth and retention are calculated with burst/headroom assumptions.
- [ ] Decoder uses the exact image and symbols.
- [ ] Clock/reset/power sequencing is covered.
- [ ] ETR memory writes obey AXI/IOMMU/coherency rules.
- [ ] Trace overflow and data-loss status are visible.
- [ ] Scan/MBIST/IEEE 1500/1687 are not conflated with software debug.
- [ ] Security validation covers debug, trace, scan and test access.

## 16. Authoritative references

### Normative standards and architecture specifications
- [IEEE 1149.1-1990 — Test Access Port and Boundary-Scan Architecture](https://standards.ieee.org/ieee/1149.1/1727/) — historical first edition; published 21 May 1990. Use the applicable current revision for normative implementation.
- [IEEE 1500-2022](https://standards.ieee.org/ieee/1500/7704/) — embedded core testability; published 12 Oct 2022, superseding 1500-2005.
- [RISC-V External Debug Support specification](https://docs.riscv.org/reference/debug/) — Debug Module, abstract commands, program buffer and transport-independent architecture.
- [Arm CoreSight Architecture and component documentation](https://developer.arm.com/Architectures/CoreSight) — use the exact architecture/component revision implemented in the SoC.

### Official architecture and tool documentation
- [Arm: Introducing CoreSight debug and trace](https://documentation-service.arm.com/static/68c839cccccf2a55170181e4) — source, ATB, funnel, replicator, ETB and TPIU overview.
- [Arm Embedded Trace Router Architecture Specification](https://documentation-service.arm.com/static/5f8ff6b9f86e16515cdbfde3) — ETR and self-hosted/external trace capture.
- [OpenOCD Debug Adapter Configuration](https://www.openocd.org/doc/html/Debug-Adapter-Configuration.html) — JTAG TAP and SWD transport setup.
- [OpenOCD project documentation](https://openocd.org/doc/html/) — target, adapter and GDB server workflow.
- [Texas Instruments application note SCTA038](https://www.ti.com/lit/an/scta038/scta038.pdf) — historical context for the boundary-scan access problem and JTAG standardization.
- [IEEE 1149.1 overview and BSDL background](https://www.jtag.com/boundary-scan/) — explanatory industry overview; not a substitute for the standard.

### Classification of claims
- **Normative:** IEEE 1149.1, IEEE 1500, RISC-V Debug and applicable Arm architecture specifications.
- **Documented implementation architecture:** Arm CoreSight component guides and OpenOCD transport/tool documentation.
- **Historical context:** TI's published boundary-scan history note and IEEE standard publication metadata.
- **Engineering interpretation:** trade-off explanations, generic diagrams, calculations and debug recommendations in this lesson.

---

**Next — Session 33: Accelerator IP Architecture.** GPU/NPU/DSP compute pipelines, command queues, local SRAM, DMA, cache/coherency, interrupts, power/performance, programming models, verification and post-silicon characterization.
