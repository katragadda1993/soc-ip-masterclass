# Lesson 32 — Debug and Trace Architecture: JTAG, SWD, CoreSight, ETM, Trace Fabric and Silicon Observability

**Curriculum:** SoC IP Masterclass, Session 32 of 38  
**Duration:** 60 minutes  
**Perspective:** DFT access, processor debug, non-intrusive trace, system-event correlation, RTL integration, Linux tooling and post-silicon failure reconstruction  
**Prerequisites:** CPU subsystem, AXI/APB, clocks/resets/power, interrupts, DMA and security/lifecycle.

> **Specification boundary.** IEEE 1149.1 defines TAP and boundary-scan architecture. Arm CoreSight component architecture and registers are described in Arm architecture/technical reference documents. SWD is an Arm debug transport. RISC-V Debug v1.0 is a separate ratified architecture. Linux perf/CoreSight and OpenOCD describe software/tool behavior. Component register maps, trace-source features, trigger wiring, access policy and power topology vary by SoC. Generic register groups below are not a universal register map.

## 60-minute plan

| Time | Topic |
|---:|---|
| 0–7 min | Why JTAG, boundary scan, processor debug and trace evolved |
| 7–17 min | IEEE 1149.1 TAP, instruction/data registers and scan transactions |
| 17–27 min | JTAG versus SWD; debug access ports, halt/step and security |
| 27–40 min | CoreSight sources, ATB fabric, funnels, replicators, CTI and TMC sinks |
| 40–47 min | Trace bandwidth, buffer retention, timestamps and overflow |
| 47–54 min | Linux perf, OpenCSD, OpenOCD and failure reconstruction |
| 54–60 min | Verification, bring-up, labs and interview questions |

## 1. Why debug and trace are separate SoC subsystems

A silicon team needs several kinds of observability:

1. **Board connectivity test:** determine whether assembled PCB nets connect correctly when fine-pitch packages make physical probing difficult.
2. **Device test access:** shift instructions/data into on-chip test logic, identify the device and select scan paths.
3. **Interactive processor debug:** halt, inspect registers/memory, single-step, set breakpoints/watchpoints and resume.
4. **Non-intrusive execution trace:** reconstruct instruction flow or selected events without halting the processor at every event.
5. **System-event correlation:** connect triggers from CPU, DMA, watchdog, ETM, interconnect monitors or peripherals.
6. **Long-window failure capture:** buffer trace locally or in system memory so an intermittent failure can be inspected after it occurs.

JTAG is a transport/test-access architecture; a processor debug architecture defines what the debugger can control; trace architecture defines what execution/event history can be emitted and captured.

### 1.1 Historical and design-rationale timeline

- **1985:** Joint European Test Action Group (JETAG) formed to address board testing challenges from dense surface-mount packaging and reduced physical test access.
- **1986:** the group expanded across Europe and North America and became JTAG.
- **1988:** JTAG Version 2.0 proposals were offered to the IEEE testability standards effort.
- **15 February 1990:** IEEE 1149.1-1990 received board approval; publication followed on **21 May 1990**.
- **1993–1994:** amendments and BSDL-related work expanded description and use of boundary-scan structures.
- **13 May 2013:** IEEE 1149.1-2013 was published with updated test logic and description-language support, including optional/excludable segments useful for power-domain-aware test structures.
- **CoreSight evolution:** processor-specific debug/trace capabilities evolved toward reusable SoC trace infrastructure: common trace transport, funnels, replicators, cross-trigger components and multiple sink types. ETM protocol generations moved from earlier cycle-oriented approaches toward more compact instruction/branch-oriented packet protocols.
- **20 February 2025:** RISC-V Debug Specification v1.0 was ratified, defining a standard Debug Module and transport model, including a JTAG Debug Transport Module.
- **Modern software:** Linux exposes CoreSight devices through a framework and perf AUX trace integration; OpenCSD provides trace decoding infrastructure.

**Documented history:** JTAG dates are described in the IEEE 1149.1-2001 introduction and IEEE SA records. RISC-V v1.0 ratification is recorded by the RISC-V specifications library.  
**Engineering interpretation:** boundary scan moved test access into the IC and shifts data serially through known structures; processor trace became valuable because a halt-based debugger changes timing and cannot reliably reproduce every race. These are system-level explanations, not claims about private committee deliberations.

### 1.2 Why a serial TAP?

A small number of pins select an internal instruction and shift test/control data through a register. The trade-off is low pin count and standardized access versus relatively low bandwidth and dependence on TAP clock and scan-chain length.

For board test, the boundary-scan register places cells near package pins so outputs can be driven and inputs sampled under controlled instructions. Processor debug may select vendor/architecture-defined debug registers behind the same or a related access mechanism.

## 2. End-to-end SoC debug and trace architecture

```mermaid
flowchart LR
  HOST[Debugger / Probe / OpenOCD / GDB]
  PINS[TCK TMS TDI TDO / SWDIO SWCLK]
  TAP[JTAG TAP / SW-DP]
  DAP[Debug Port and Access Port]
  CPU[CPU Debug Logic]
  ETM[ETM / PTM Trace Source]
  STM[STM / System Event Trace]
  CTI[CTI / Cross Trigger Matrix]
  FUN[Funnel]
  REP[Replicator]
  TMC[TMC: ETF / ETB / ETR]
  TPIU[TPIU / External Trace Port]
  DDR[System Memory]
  DEC[Trace Decoder / perf / OpenCSD]
  HOST --> PINS --> TAP --> DAP
  DAP --> CPU
  CPU --> ETM
  ETM --> FUN
  STM --> FUN
  CTI -. triggers .-> CPU
  CTI -. triggers .-> ETM
  CTI -. triggers .-> TMC
  FUN --> REP
  REP --> TMC
  REP --> TPIU
  TMC --> DDR
  TPIU --> DEC
  DDR --> DEC
```

- **Probe/debugger:** generates transport sequences and controls the session.
- **TAP or SW-DP:** serial access front end.
- **Debug Port (DP):** transport-facing access mechanism; an Arm Access Port (AP) exposes memory-mapped debug/system resources.
- **Processor debug logic:** halt, resume, single-step, breakpoints, watchpoints and register access, subject to implementation/security policy.
- **Trace source:** ETM/PTM for instruction execution, STM for software/system events, plus possible bus/peripheral monitors.
- **ATB fabric:** transports trace streams between sources, links and sinks.
- **Funnel:** arbitrates and combines multiple trace inputs.
- **Replicator:** duplicates a trace stream to multiple downstream paths when required.
- **CTI/CTM:** distributes trigger events between devices.
- **TMC:** trace memory controller; configurations may act as ETF, ETB or ETR.
- **TPIU:** formats/routes trace to an external trace port.
- **Decoder:** reconstructs program flow/events using trace protocol knowledge and matching executable images.

Not every SoC contains every component. A small MCU may only have SWD and a few comparators; an application SoC may have multiple ETMs, funnels, CTIs, TMCs and trace sinks.

## 3. IEEE 1149.1 JTAG: pins and TAP state machine

### 3.1 Standard TAP signals

| Signal | Direction at target | Purpose |
|---|---|---|
| TCK | Input | Test clock |
| TMS | Input | Selects TAP state transitions |
| TDI | Input | Serial test data input |
| TDO | Output | Serial test data output |
| TRSTn | Optional input | Asynchronous TAP reset where provided |

TCK is not necessarily the functional system clock. Debug logic may be in a separate clock/power domain.

### 3.2 TAP state machine

The TAP controller is a 16-state FSM. TMS is sampled on the rising edge of TCK. Important states include Test-Logic-Reset, Run-Test/Idle, Capture-IR, Shift-IR, Update-IR, Capture-DR, Shift-DR, Update-DR, Pause-IR/DR and the Exit/Select states.

Typical IR/DR scan:

1. Navigate to Capture-IR.
2. Capture the instruction-register pattern.
3. Shift the instruction serially through TDI/TDO.
4. Enter Update-IR to activate the selected instruction.
5. Navigate to Capture-DR.
6. Capture the selected data register.
7. Shift data through the selected DR.
8. Enter Update-DR to commit the shifted data.

IR length, capture values and instruction encodings are device-specific and described by BSDL/data sheets.

### 3.3 Common instructions

| Instruction | Purpose |
|---|---|
| BYPASS | Select one-bit bypass register |
| IDCODE | Read device identification when implemented |
| SAMPLE / PRELOAD | Sample pin values or preload boundary cells |
| EXTEST | Use boundary cells to test board interconnects |
| INTEST | Internal test behavior where supported |
| HIGHZ / CLAMP | Optional output-control instructions |

Not every device implements every optional instruction. Check BSDL and vendor documentation.

### 3.4 Boundary-scan transaction example

Suppose IC-A drives a board net connected to IC-B input:

1. Put both devices into compatible EXTEST configuration.
2. Shift a known output value into IC-A's boundary output cell.
3. Update the boundary register so the package pin drives the value.
4. Capture IC-B's boundary input cell.
5. Shift the captured value out and compare against expectation.

A mismatch can indicate open/short, wrong chain order/opcode, wrong pin mapping, board assembly error or electrical contention. Boundary scan does not prove analog signal integrity at operational data rates.

### 3.5 JTAG chain arithmetic

For devices with IR lengths (L_1,ldots,L_n):

[
L_{IR,total}=sum_{i=1}^{n}L_i
]

For a selected DR chain, total length depends on each device's selected DR. BYPASS devices contribute one bit each.

At TCK = 10 MHz, shifting a 512-bit DR requires at least:

[
t=rac{512}{10	imes10^6}=51.2 mu s
]

This excludes TAP navigation, adapter latency, target wait states and software overhead.

## 4. Processor debug: JTAG, SWD and access ports

### 4.1 JTAG versus SWD

| Property | JTAG | Arm SWD |
|---|---|---|
| Main wires | TCK, TMS, TDI, TDO | SWCLK, SWDIO |
| Boundary scan | Yes, where IEEE 1149.1 implemented | No |
| Chain topology | Multiple TAPs can be chained | DP/DAP-oriented |
| Pin cost | More signal pins | Fewer signal pins |
| Common use | Board test plus debug | Compact MCU/application debug |
| Ownership | IEEE 1149.1 | Arm-defined transport |

SWD is not a two-wire replacement for every JTAG function. It is an Arm-specific debug transport and does not provide IEEE boundary-scan testing. Some devices support both.

### 4.2 Arm Debug Access Port concept

A common Arm debug topology:

- External probe communicates with Debug Port (DP).
- DP provides access to one or more Access Ports (APs).
- A MEM-AP exposes memory-mapped system/debug resources.
- Core debug registers and component registers are reached through implementation-specific maps.

Important concepts include DP SELECT/bank selection, AP selection, transfer request/acknowledge, wait/fault responses, sticky-error handling and debug power-up request/acknowledge.

A MEM-AP transaction is not a CPU load/store instruction. It may access the system bus without executing code on the target CPU, subject to access controls and interconnect behavior.

### 4.3 Interactive processor debug

- Halt request and halt acknowledgement.
- Resume request.
- Single-step.
- Hardware breakpoint comparators.
- Watchpoint/data-address comparators.
- Register and memory access.
- Exception/debug entry and return.
- Context/security state visibility where implemented.

Software breakpoints patch an instruction and may be unsuitable for ROM/secure code. Hardware comparators avoid code patching but are limited in number/features.

### 4.4 RISC-V Debug v1.0

RISC-V Debug v1.0 defines a Debug Module (DM), hart selection/control, abstract commands, Program Buffer, optional system-bus access and one or more Debug Transport Modules (DTMs). The ratified JTAG DTM uses a TAP with DMI access registers.

- **DTM:** transports debugger requests (JTAG is the specified standard DTM in v1.0).
- **DMI:** request/response interface to the Debug Module.
- **DM:** controls harts, abstract commands, program buffer and optional system-bus access.
- **Hart:** independently controllable hardware thread.

A system may use a custom transport, but conformance claims must state the transport profile accurately.

## 5. CoreSight trace sources and packet reconstruction

### 5.1 Why trace is not a raw instruction dump

A processor may execute billions of instructions per second. Emitting every instruction as a fixed-width record creates enormous bandwidth. Trace macrocells encode control-flow changes, synchronization points, context and selected events so a decoder can reconstruct much of the instruction stream using the program image.

If execution follows sequential instructions, the decoder can infer intermediate addresses until a branch/exception/trace packet reports a new flow point. Exact packet protocol depends on ETM/PTM architecture version and enabled features.

### 5.2 ETM trace concepts

Trace information may include address/branch packets, exception entry/return, context ID/VMID, trace enable/disable, synchronization packets, timestamps/cycle counts and data trace on implementations that support it.

The decoder must use the correct trace architecture/version, CPU configuration and exact executable image. A wrong ELF, stale binary, wrong memory map or incorrect trace-ID mapping can produce plausible but incorrect disassembly.

### 5.3 ATB trace transport

CoreSight commonly uses an AMBA Trace Bus (ATB) style interface with data, valid/ready handshake and trace-ID sideband. Exact width and sideband vary.

[
transfer = ATVALID land ATREADY
]

The source holds data/valid stable while the sink is not ready, subject to the relevant ATB protocol. Finite buffers may overflow; the design must report loss/overflow or preserve trace continuity according to its architecture.

### 5.4 Funnel and replicator

- **Funnel:** arbitrates among trace sources and emits one stream. It must preserve each source's accepted packet sequence and trace IDs.
- **Replicator:** creates copies for multiple sinks. It manages enable/backpressure according to its architecture and integration.

Trace IDs distinguish interleaved sources after merging. ID collisions can make post-processing ambiguous even when transport is electrically sound.

### 5.5 TMC sink modes

- **ETB:** local embedded trace RAM buffer.
- **ETF:** FIFO-style trace buffering/link behavior.
- **ETR:** writes trace into system memory, bridging trace and memory fabrics.

A circular capture preserves recent history leading up to a trigger. A stop-on-trigger capture preserves earlier history and stops accepting new trace. Exact modes/registers depend on TMC implementation.

### 5.6 CTI / CTM cross-triggering

A Cross Trigger Interface maps hardware input/output triggers to channels. A Cross Trigger Matrix connects channels among CTIs.

Example: watchdog warning → CTI input → shared channel → ETM trace capture and TMC stop/flush event. Another CTI output may halt a CPU if allowed/configured.

Trigger wiring and channel mapping are SoC integration-specific. Firmware/device-tree descriptions and integration manuals define the mapping.

## 6. Register programming model and safe setup order

There is no universal CoreSight register map. Component architecture manuals define common registers; integration manuals define discovery, power, clocks, access controls and interconnect wiring.

| Block | Representative register concepts |
|---|---|
| ROM table/discovery | Component ID, Peripheral ID, ROM table entries |
| Debug AP/DP | power request/ack, SELECT, CTRL/STAT, AP registers |
| CPU debug | debug control/status, breakpoint/watchpoint value/control |
| ETM | trace ID, architecture/feature ID, address comparators, resource controls, trace control |
| Funnel | control and priority |
| Replicator | output enable/control |
| CTI | trigger input/output, channel mapping, gate and acknowledgement |
| TMC | mode, buffer size, status, read/write pointers, formatter/flush control |
| TPIU | formatter, protocol and output-port configuration |

Generic setup sequence:

1. Confirm lifecycle/security policy permits debug/trace.
2. Power and clock debug/trace domain; verify power acknowledgement.
3. Discover components through ROM tables or platform description.
4. Reset/disable selected source, links and sink.
5. Configure sink mode, buffer size and trigger/formatter.
6. Configure funnel input enables and trace-ID routing.
7. Configure replicator outputs if required.
8. Configure ETM trace ID, filters, event/resource controls and timestamps.
9. Configure CTI channels/trigger mappings if needed.
10. Clear sticky status/error/overflow bits using documented semantics.
11. Enable sink, then links, then source (or follow platform-prescribed order).
12. Run workload and verify source status, sink write pointer and trace output.
13. Stop source cleanly, flush/format trace and freeze/copy buffer.
14. Decode with matching executable, symbols, memory map and trace configuration.

Never copy offsets from one CoreSight generation/vendor into another without checking the component TRM and integration manual.

## 7. Trace bandwidth, buffer depth and retention

Assume four CPU trace sources average 80 MB/s each after encoding:

[
B_{sources}=4	imes80=320 MB/s
]

A 128-bit sink write path at 250 MHz has raw bandwidth:

[
B_{sink,raw}=16 bytes	imes250 MHz=4,000 MB/s
]

At an assumed 60% sustained utilization:

[
B_{sink,usable}=2.4 GB/s
]

Average rate fits, but design must handle burst peaks, arbitration, trace formatter overhead, clock ratios, memory contention and sink stalls. Mean bandwidth alone does not prove lossless capture.

### 7.1 Buffer retention

For a 4 MiB circular trace buffer receiving 320 MB/s (decimal MB/s):

[
t_{history}approxrac{4	imes2^{20}}{320	imes10^6}approx13.1 ms
]

At 1.2 GB/s:

[
t_{history}approx3.50 ms
]

A small local ETB is useful for short failure windows but insufficient for long workloads. ETR can provide larger memory-backed capture but competes for DDR/NoC bandwidth and requires safe memory ownership/coherency.

### 7.2 Overflow diagnosis

Symptoms: trace stops; decoder reports discontinuity; sink status indicates full/overflow; source is enabled but sink pointer does not advance; trace ID is missing/duplicated.

Check:
1. Source enabled and generating?
2. Trace ID unique and correctly mapped?
3. Funnel input enabled?
4. Funnel output connected to intended sink?
5. Sink clocked, powered and enabled?
6. Sink backpressure asserted continuously?
7. ETR DMA/memory path accessible?
8. Formatter flush complete?
9. Correct trace architecture and ELF used?

## 8. Clock, reset, power and security dependencies

### 8.1 Clock/reset

- TCK/SWCLK may be asynchronous to system clocks.
- Debug APB/AHB and ATB may be separate clock domains.
- Trace sources may be in independently gated CPU domains.
- TMC/ETR may depend on fabric clock and memory availability.
- Resetting CPU does not necessarily reset TAP or trace sink.
- Debug domain may remain powered while CPU cluster is off, or vice versa.

Verify CDC for debug requests, trigger signals, status/acknowledge, trace valid/ready and power-state handshakes. Synchronize asynchronous reset release in each destination domain.

### 8.2 Power management

Trace capture may prevent a domain from entering low power, or be disabled/retained according to platform policy. Distinguish:
- enable requested,
- component powered,
- clock available,
- source programmed,
- source generating,
- sink accepting,
- data retained.

### 8.3 Security lifecycle

Debug can expose firmware, keys in registers, user data, secure memory and internal state. Production devices commonly restrict invasive debug and trace using lifecycle, authentication, certificates or fuse provisioning.

Design review:
- Can non-secure software enable trace of secure execution?
- Are secure addresses/data filtered or redacted?
- Can ETR write into protected memory?
- Does debug unlock survive warm reset?
- Can scan override lifecycle policy?
- Is authentication checked before AP/DP access?
- Are trace buffers scrubbed before ownership changes?

Locking one access path does not automatically lock boundary scan, CPU halt, trace export and memory-backed trace.

## 9. Pre-silicon verification plan

### 9.1 JTAG/TAP
- All 16 TAP states/legal transitions.
- TMS sequences for reset, IR and DR scans.
- IR length/capture pattern.
- BYPASS in multi-device chains.
- IDCODE and supported instructions.
- Chain concatenation/bit order.
- TCK frequency, pause and reset.
- Power/reset interaction and stuck-at/open-pin faults.

### 9.2 Debug module
- Halt/resume/step and back-to-back requests.
- Breakpoint/watchpoint boundary conditions.
- Valid/invalid memory accesses.
- AP wait/fault and sticky-error recovery.
- Multiple cores/harts and simultaneous requests.
- Authentication locked/unlocked/failed attempts.
- Reset during outstanding debug transaction.

### 9.3 Trace
- ETM enable/disable and trace-ID uniqueness.
- Branch, exception, context and timestamp reconstruction.
- Funnel arbitration under simultaneous sources.
- Replicator fan-out and sink backpressure.
- TMC circular/full/stop/flush behavior.
- CTI trigger propagation/channel gating.
- Overflow/error reporting.
- Clock gating/power-down during trace.
- Source reset while sink remains active.
- ETR memory writes, IOMMU permissions and coherency.

### 9.4 Illustrative assertions

```systemverilog
// Hold trace payload stable while stalled.
property p_atb_stable_when_stalled;
  @(posedge atclk) disable iff (!atresetn)
    atvalid && !atready |=> atvalid &&
      $stable({atdata, atbytes, atid});
endproperty
assert property (p_atb_stable_when_stalled);

// Example sticky overflow expectation.
// Adapt clear/set priority to the actual register specification.
property p_overflow_is_sticky;
  @(posedge pclk) disable iff (!presetn)
    overflow_event |=> overflow_status;
endproperty
assert property (p_overflow_is_sticky);
```

These are templates, not drop-in protocol checkers. Replace local signal names and verify the relevant interface semantics.

## 10. Post-silicon bring-up and failure reconstruction

### 10.1 Bring-up ladder

1. Verify connector pinout, target VREF, grounds and reset.
2. Start at conservative TCK/SWCLK.
3. Read IDCODE or DP identification; verify TAP chain order.
4. Confirm debug power-up acknowledgement.
5. Read a harmless identification/status register.
6. Halt/resume one non-secure test core.
7. Read registers and a known SRAM location.
8. Enable small ETB capture from one trace source.
9. Decode a known loop/branch test using exact ELF.
10. Add second source; verify trace-ID separation.
11. Enable CTI trigger and circular capture.
12. Move to ETR/system-memory capture; verify IOMMU/firewall permissions.
13. Test reset, clock gating, CPU idle and low-power transitions.
14. Validate production lifecycle lock-down and authorized unlock.

### 10.2 Example: intermittent audio DMA timeout

**Symptom:** audio stream occasionally stops after a DMA completion interrupt is delayed.

Capture plan:
- ETM: ISR entry/exit and driver queue updates.
- STM/software trace: stream ID, descriptor index and error-path markers.
- CTI: watchdog/timeout or DMA error triggers capture.
- TMC: circular capture preserves events before timeout.
- Bus monitor: outstanding transaction count/stall events if available.
- Timestamp source: correlate CPU trace, DMA event and audio frame counters.

Reconstruction:
1. Find last successful DMA completion.
2. Find interrupt assertion and CPU exception entry.
3. Determine whether interrupt was masked, delayed or not routed.
4. Check status acknowledgement/clear.
5. Check descriptor ownership and DMA completion ordering.
6. Correlate AXI/NoC stall or DDR starvation.
7. Check trace overflow or synchronization loss.

Do not infer a hardware DMA bug solely from delayed ISR. Root cause may be interrupt routing, CPU masking, driver locking, coherency, power transition or fabric stall.

## 11. Software and tool workflow

### 11.1 OpenOCD and GDB

OpenOCD supports JTAG and SWD transports, target declarations and TAP chains. GDB uses the remote protocol to inspect registers/memory and control execution.

```text
# Select the actual transport for the board.
transport select jtag
# or, on a target supporting Arm SWD:
transport select swd

# Use board-specific adapter and target configuration.
openocd -f interface/<adapter>.cfg -f target/<target>.cfg

# In another terminal:
gdb-multiarch firmware.elf
(gdb) target remote localhost:3333
(gdb) monitor halt
(gdb) info registers
(gdb) x/16wx 0x20000000
```

Target scripts, reset behavior, memory address and port are platform-specific. Debug scripts can assert reset or change target state.

### 11.2 Linux CoreSight and perf

Linux exposes CoreSight components on the CoreSight bus. Names commonly include ETM, funnel, replicator, TMC sink and CTI devices; actual names depend on firmware description and driver discovery.

```bash
# Discover devices
ls /sys/bus/coresight/devices/

# Inspect perf trace sources
perf list | grep -i cs_etm

# Record instruction trace for a workload
perf record -e cs_etm//u -- ./workload

# Inspect the recording
perf report --stdio --dump -i perf.data
```

Kernel configuration, permissions and platform support are required. perf stores trace in AUX data and can decode it with compatible support; OpenCSD is a commonly used open-source decoder.

### 11.3 Trace decoding prerequisites

Keep together:
- exact ELF/executable image,
- build ID and symbols,
- load address/relocation information,
- CPU/ETM architecture version,
- trace-ID mapping,
- timestamp frequency and synchronization metadata,
- trace configuration and filters,
- sink overflow/flush status.

Trace without matching software image and metadata may be insufficient for reliable source-level reconstruction.

## 12. Common silicon failure signatures

| Symptom | Likely areas | First checks |
|---|---|---|
| No IDCODE | connector, VREF, reset, TCK/TMS, chain order | probe electrical levels and TAP reset |
| IDCODE works, AP fails | debug power, DP/AP select, auth, clock | power ACK, sticky errors, access policy |
| CPU cannot halt | debug enable, reset, secure lock, clock | halt status, lifecycle, reset/clock |
| ETM enabled but no trace | source filter, ATB path, sink | source status, funnel, sink status |
| Trace ID collision | integration allocation | source ID map and decoder config |
| Trace stops early | buffer full, sink stall, ETR DMA | TMC status, pointers, memory path |
| Decode is nonsensical | wrong ELF, ETM version, lost sync | build ID, trace metadata, sync packets |
| CTI trigger does not fire | wrong input/channel/output mapping | CTI gate, channel map and wiring |
| Works only at low TCK | SI, probe loading, timing margin | cable, termination, voltage, TCK |
| Debug breaks low-power test | debug clock/power retention | compare debug-enabled and disabled behavior |

## 13. Six hands-on labs

1. **TAP scan calculator:** for three devices with IR lengths 4, 5 and 8 bits and DR lengths 1, 32 and 1 bits, calculate minimum shift clocks; add TAP navigation and estimate time at 5 MHz.
2. **TAP FSM testbench:** implement all 16 states; randomize TMS sequences and verify reset, Capture/Shift/Update behavior.
3. **Trace fabric model:** three synthetic ATB sources with unique IDs, funnel, replicator and two sinks; randomize backpressure and check no accepted packet is duplicated, reordered within a source or silently lost.
4. **Circular trace-buffer retention:** configurable byte depth and variable trace arrival rate; verify wraparound, trigger stop and pointer semantics.
5. **CTI event correlation:** connect synthetic DMA error, watchdog warning and ETM trigger through CTI/CTM; verify channel gating/fan-out.
6. **Linux trace experiment:** enumerate CoreSight devices, capture a workload with perf, inspect AUX data and decode with matching ELF.

## 14. Twenty interview questions

1. Why was boundary scan needed when ICT and bed-of-nails testing existed?
2. Difference between JTAG and processor debug architecture?
3. Explain the 16-state TAP and Capture/Shift/Update.
4. Difference between IR and DR scans?
5. Why does BYPASS matter in a multi-device chain?
6. What does BSDL describe?
7. Why is SWD not equivalent to IEEE boundary scan?
8. Explain Arm DP/AP.
9. Difference between invasive debug and non-intrusive trace?
10. Why does ETM compress instruction-flow information?
11. What is a trace ID and why must it be unique?
12. Funnel versus replicator?
13. Compare ETB, ETF and ETR.
14. What does CTI/CTM solve?
15. Why can overflow occur even if average sink bandwidth exceeds average source bandwidth?
16. How do timestamps correlate CPU and peripheral events?
17. Why does trace decoding require the exact ELF?
18. Why might IDCODE work while memory access fails?
19. How should debug authentication interact with secure lifecycle?
20. How would you use trace to root-cause an intermittent audio DMA timeout?

## 15. Normative architecture versus implementation examples

| Subject | Normative/public architecture | Implementation-specific |
|---|---|---|
| JTAG | IEEE 1149.1 TAP/boundary-scan behavior | IR length, opcodes, pin map, chain topology |
| SWD | Arm debug transport | Connector, DP revision, access policy |
| Arm debug | Arm debug architecture | AP count, address map, core features |
| CoreSight | Component/trace architecture documents | Inventory, ATB width, trace IDs, trigger wiring |
| ETM | ETM architecture/protocol version | Optional features, filters, timestamp source |
| TMC | TMC component architecture | RAM depth, modes exposed, ETR memory path |
| RISC-V debug | Ratified Debug v1.0 | Optional DM features, hart count, custom transport |
| Linux perf | Linux perf/CoreSight software interface | Kernel config, event syntax, platform topology |
| OpenOCD | Tool transport/target framework | Board scripts, adapter speed and reset behavior |

## 16. Authoritative references

1. [IEEE SA — IEEE 1149.1-1990](https://standards.ieee.org/ieee/1149.1/1727/) — board approval 15 February 1990; publication 21 May 1990.
2. [IEEE SA — IEEE 1149.1-2013](https://standards.ieee.org/ieee/1149.1/10977/) — TAP, boundary-scan and description-language architecture.
3. [IEEE 1149.1-2001 introduction](https://ftp.libre-soc.org/JTAG_IEEE-Std-1149.1-2001.pdf) — JETAG/JTAG development from 1985 through the 1990 standard.
4. [Arm — Introducing CoreSight Debug and Trace](https://documentation-service.arm.com/static/68c839cccccf2a55170181e4) — trace sources, ATB capture, funnel, replicator and sinks.
5. [Arm CoreSight Technical Introduction](https://documentation-service.arm.com/static/5f218986500e883ab8e7558f) — ETM generations and trace architecture concepts.
6. [Linux CoreSight documentation](https://docs.kernel.org/trace/coresight/index.html) — topology, sources, links, sinks, CTI and perf.
7. [Linux CoreSight perf](https://www.kernel.org/doc/html/latest/trace/coresight/coresight-perf.html) — recording and decoding.
8. [Linux CTI/CTM](https://docs.kernel.org/trace/coresight/coresight-ect.html) — cross-trigger architecture.
9. [OpenOCD Debug Adapter Configuration](https://www.openocd.org/doc/html/Debug-Adapter-Configuration.html) — JTAG and SWD transports.
10. [RISC-V Debug v1.0](https://docs.riscv.org/reference/debug/v1.0/) — ratified 21 February 2025.
11. [RISC-V DTM chapter](https://docs.riscv.org/reference/debug/v1.0/dtm.html) — TAP-based DMI access.
12. [Linaro OpenCSD](https://github.com/Linaro/OpenCSD) — open-source CoreSight trace decoder.

## 17. Session takeaways

- JTAG began as a board-level test-access solution; its TAP later became a convenient transport for other on-chip functions.
- SWD reduces debug pin count but does not provide boundary scan.
- Interactive debug changes system execution; trace preserves execution history with less intrusion.
- CoreSight is a configurable trace ecosystem, not one monolithic block.
- Funnel arbitration, trace IDs, sink backpressure, buffer depth and memory access determine whether trace remains useful under real load.
- Debug authentication and lifecycle policy must be designed into the SoC from the beginning.
- The useful result is not merely a large trace file; it is a synchronized, decodable, correctly attributed record with matching software and system metadata.

**Next:** Lesson 33 — Accelerator IP Architecture: GPU/NPU/DSP compute pipelines, command queues, local SRAM, DMA, cache/coherency, interrupts, power/performance, programming models, verification and post-silicon characterization.
