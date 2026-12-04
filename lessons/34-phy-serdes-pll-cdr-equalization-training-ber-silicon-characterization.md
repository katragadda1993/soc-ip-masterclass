# Lesson 34 — PHY and SerDes Architecture: PLL/CDR, Equalization, Training, BER and Silicon Characterization

**Curriculum:** SoC IP Masterclass, Basics to Silicon Engineering  
**Duration:** 60 minutes | **Level:** Advanced integration and post-silicon validation

> SerDes is a broad class of serializer/deserializer links, not one universal protocol. Electrical limits, coding, training, lane bonding, power states and compliance tests come from the applicable interface specification and PHY implementation. This lesson separates reusable principles from PCIe, Ethernet and MIPI examples.

## Learning objectives and agenda

By the end, explain the PHY/PCS/PMA partition, TX/RX datapaths, PLL/CDR, equalization, NRZ/PAM4, training, lane alignment, BER and lab characterization. Be able to debug a link that works at a lower rate but fails at a higher rate.

| Time | Topic |
|---:|---|
| 0–6 min | History, motivation and PHY boundaries |
| 6–15 min | TX/RX, PLL, CDR and clocking |
| 15–24 min | Channel loss, jitter and equalization |
| 24–31 min | NRZ/PAM4, coding and BER |
| 31–38 min | Training, calibration and lane bonding |
| 38–45 min | Throughput and measurement calculations |
| 45–53 min | Integration, verification and silicon debug |
| 53–60 min | Case study, questions and labs |

## 1. Historical motivation and design rationale

Early systems moved data over many parallel wires. As edge rates and bus widths increased, designers faced pin/package cost, PCB routing congestion, clock/data skew, crosstalk and simultaneous-switching noise. Serial links reduce wire count by transmitting faster over fewer lanes. They do not eliminate channel loss, jitter or crosstalk; they exchange parallel timing problems for high-speed analog and clock-recovery problems.

Documented milestones and examples:
- PCI Express 1.0 (2003) established packetized point-to-point serial expansion as an alternative to shared parallel PCI.
- DisplayPort 1.0 (2006) used a high-speed serial main link for displays.
- MIPI C-PHY was introduced in 2014 for camera/display links using three-wire trios and embedded timing.
- IEEE 802.3ck-2022 standardized Ethernet electrical interfaces based on 100 Gb/s signaling per lane for 100G/200G/400G interfaces.
- MIPI lists D-PHY v3.6 (September 2025) and C-PHY v3.1 (December 2025).

Design trade-offs:
| Choice | Benefit | Cost |
|---|---|---|
| Differential signaling | Common-mode noise rejection | Two wires/lane; matching and termination |
| Fewer, faster lanes | Fewer pins and routes | More demanding channel and equalization |
| Forwarded clock | Known sampling relationship | Extra wires; clock/data skew |
| Embedded clock/CDR | No separate clock lane in many schemes | Receiver acquisition complexity |
| NRZ | Two levels; simpler receiver | One bit per symbol |
| PAM4 | Two bits per symbol | Three smaller vertical eyes; greater noise sensitivity |
| FEC | Corrects defined errors | Latency, power and coding overhead |

These are system trade-offs, not claims that one signaling method is universally superior.

## 2. PHY location and architecture

A conceptual partition:

```mermaid
flowchart LR
  SW[Software / driver] --> C[Protocol controller]
  C <--> PCS[PCS: coding, framing, lane logic]
  PCS <--> PMA[PMA: SerDes, PLL, CDR, analog front end]
  PMA <--> CH[Package + PCB + connector + channel]
  CH <--> R[Remote PHY / partner]
```

- Protocol controller: packets, transactions, retries, credits, enumeration and link protocol.
- PCS (Physical Coding Sublayer): coding, scrambling, block alignment, lane distribution/reassembly and sometimes FEC-related functions. Exact placement varies by standard.
- PMA (Physical Medium Attachment): serialization/deserialization and analog transmit/receive functions.
- PMD or medium-specific sublayer: optical/electrical medium details where the standard defines it.
- PHY macro: vendor integration boundary may package PCS, PMA, calibration, PLL and management registers together. Macro boundaries need not match standards boundaries.

Digital interfaces can include PIPE, XFI-like, GMII/XGMII-like, or proprietary parallel buses. Confirm interface revision, width, clocking, reset and power handshakes in the integration guide.

## 3. Transmit path

```mermaid
flowchart LR
  D[Parallel data] --> E[Encode / scramble]
  E --> G[Gearbox / lane mapper]
  G --> S[Serializer]
  S --> T[TX driver]
  T --> Q[Amplitude / de-emphasis]
  Q --> P[Pad and termination]
  P --> H[Channel]
```

The datapath accepts parallel words, performs standard-specific coding/scrambling, maps bits to lanes, converts to serial symbols and drives a differential waveform. TX FIR taps shape the pulse to compensate channel loss.

A simplified three-tap discrete-time model is:

[
y[n]=c_{-1}x[n+1]+c_0x[n]+c_{+1}x[n-1]
]

The coefficients represent precursor, main-cursor and postcursor contributions. Actual tap count, sign convention and constraints are implementation/specification-specific.

Too little equalization leaves inter-symbol interference (ISI). Too much can increase overshoot, crosstalk or far-end stress. Do not tune blindly; first establish channel topology, lane mapping, reference-clock quality and allowed presets.

## 4. Receive path, CDR and clock domains

```mermaid
flowchart LR
  H[Channel] --> T[Termination]
  T --> A[RX analog front end]
  A --> C[CTLE]
  C --> S[Sampler / slicer]
  S --> R[CDR]
  R --> D[Optional DFE]
  D --> Z[Deserializer]
  Z --> L[Gearbox / lane alignment]
  L --> P[PCS decode / checks]
  P --> X[Protocol controller]
```

The receiver may not receive an independent clock. Clock-data recovery (CDR) estimates sampling phase/frequency from transitions. A PLL generates or cleans clocks; a CDR tracks phase/frequency from received data. Their loop bandwidth trades tracking of low-frequency variation against rejection of high-frequency jitter.

For NRZ bit rate Rb:

[
UI=1/R_b
]

At 16 Gb/s, one unit interval is 62.5 ps. A 0.1 UI timing budget is 6.25 ps. This is an illustrative conversion, not a compliance mask.

Common domains: reference clock, PLL/VCO, serial bit/symbol clock, recovered RX clock, PCS parallel clock, controller clock and management bus clock. Multi-bit status/counters crossing domains need coherent snapshots, Gray coding or handshakes; synchronizing each bit independently is not sufficient.

## 5. Channel impairments and equalization

The channel includes TX package escape, PCB traces, vias, connectors/cables/backplanes and RX package. Important impairments:
- Insertion loss: amplitude falls with frequency and length.
- Return loss: reflections from impedance discontinuities.
- Crosstalk: coupling from neighboring aggressors.
- ISI: channel memory spreads symbol energy into adjacent UIs.
- Jitter: uncertainty in transition/sampling time.
- Supply noise: can modulate PLL phase, TX amplitude or RX thresholds.
- Common-mode disturbance: can degrade receiver margin or violate electrical limits.

| Block | Typical purpose | Caution |
|---|---|---|
| TX FIR / de-emphasis | Shape launched pulse | Can increase noise/crosstalk |
| CTLE | Boost high-frequency content relative to low frequency | Also boosts high-frequency noise |
| DFE | Cancel postcursor ISI using prior decisions | Decision error propagation |
| VGA | Adjust amplitude range | Does not remove frequency-dependent loss |
| CDR | Recover sampling phase | Acquisition and jitter tolerance are finite |

Jitter terms include random jitter (RJ), deterministic jitter (DJ), periodic jitter and duty-cycle distortion. Compliance limits and measurement methods are standard-specific.

## 6. NRZ, PAM4, coding and FEC

NRZ has two levels and one bit per symbol. PAM4 has four levels and two bits per symbol, with three vertical eye openings and smaller adjacent-level separation for a fixed total swing. PAM4 therefore increases symbol efficiency but places greater demands on linearity, noise, calibration and FEC.

| Property | NRZ | PAM4 |
|---|---|---|
| Levels | 2 | 4 |
| Bits/symbol | 1 | 2 |
| Eyes | 1 | 3 |
| Thresholds | 1 | 3 |
| Vertical margin at fixed swing | Larger | Smaller |

Examples of coding evolution:
- PCIe Gen1/2 used 8b/10b; Gen3–5 use 128b/130b; PCIe 6.0 adds PAM4 and Flit Mode with FEC/CRC mechanisms.
- Ethernet uses different PCS coding families by PHY, including 64b/66b and 256b/257b families in relevant generations.
- MIPI D-PHY and C-PHY have their own signaling/state/coding definitions. Do not transplant PCIe/Ethernet assumptions into them.

FEC corrects errors within its designed capability; it does not make a poor channel acceptable. Understand whether a counter is pre-FEC, corrected, uncorrectable or post-FEC.

## 7. Generic training and calibration sequence

This is a conceptual sequence, not a universal standards-defined FSM:
1. Power rails stable and reference clock valid.
2. Assert/deassert resets in documented order.
3. Program supported rate, lane count and mode.
4. Enable PLL; wait for lock.
5. Perform analog calibration (termination, offset, bias, VCO band or PVT compensation).
6. Detect partner/receiver termination as specified.
7. Establish signal detect and clock recovery.
8. Run protocol-specific training/equalization.
9. Align lanes and deskew.
10. Verify PCS block/code alignment and error counters.
11. Enter active data state.
12. Monitor health and recovery conditions.

Multi-lane links distribute data across lanes with different package/PCB delays. Alignment markers or protocol-specific mechanisms let the receiver reassemble data. Lane reversal, polarity, deskew buffer overflow/underflow and marker loss are common failure modes.

## 8. Reset, clock and power integration

Identify:
- Analog/digital supply rails and ramp constraints.
- Reference clock frequency, accuracy, jitter and spread-spectrum rules.
- PLL lock and calibration-done semantics.
- POR, analog reset, digital reset and per-lane reset.
- Isolation and level shifters between power domains.
- Clock gating conditions and retention requirements.
- Wakeup latency and retraining policy.
- Thermal monitoring and throttling.

Never infer reset release order from a register name. Follow the actual PHY guide. A PLL-lock bit may be synchronized, sticky or require a defined clear/read sequence.

## 9. Performance calculations

### Four lanes at 16 Gb/s
[
R_{raw}=4	imes16=64 Gb/s=8 GB/s
]
This is raw line rate, not application payload.

### 128b/130b coding efficiency
[
eta=128/130=98.4615%
]
[
R_{coded}=64	imes128/130=63.015 Gb/s
]
Then subtract packet headers, framing, flow control, idle and protocol overhead.

### PAM4 at 32 Gbaud
[
R_{raw}=32	imes2=64 Gb/s
]
Before coding/FEC/protocol overhead.

### BER confidence
With zero observed errors in N tested bits, a common approximate 95% upper confidence bound is:

[
BER_{upper}approx3/N
]

To support an upper bound near 1e-12 requires about 3e12 error-free bits. At 25 Gb/s, ideal continuous test duration is 120 seconds. This is a statistical approximation; compliance testing follows the applicable standard's patterns, confidence and equipment rules.

## 10. Register and firmware programming model

There is no universal SerDes register map. Typical vendor-specific groups include:

| Group | Illustrative fields |
|---|---|
| Common | PHY_RESET, PHY_ENABLE, MODE, RATE |
| PLL | REFCLK_SEL, PLL_ENABLE, PLL_LOCK |
| Lane | LANE_ENABLE, POLARITY, TX_SWING |
| TX EQ | TX_PRE, TX_MAIN, TX_POST |
| RX adaptation | RX_CTLE, RX_DFE_ENABLE, RX_ADAPT_START |
| Status | SIGNAL_DETECT, CDR_LOCK, CAL_DONE |
| Diagnostics | PRBS_MODE, ERROR_COUNT, EYE_MONITOR |
| Power | PSTATE, IDLE, WAKE, RETENTION |

Generic safe sequence:
1. Confirm rails, refclock and reset prerequisites.
2. Keep datapath/link disabled.
3. Select a documented supported mode/rate.
4. Configure lane map, polarity and clock source.
5. Program approved TX/RX presets or adaptation policy.
6. Release reset and enable PLL.
7. Poll lock/calibration with timeout and error capture.
8. Enable lanes and start protocol training.
9. Confirm CDR, alignment, PCS lock and link state.
10. Enable traffic and monitor counters.
11. Save configuration, temperature, voltage and status snapshots.

Use actual vendor masks, reserved-bit rules, write ordering and readback semantics.

## 11. Protocol ecosystem integration

| Ecosystem | PHY context | Digital boundary to inspect |
|---|---|---|
| PCIe | NRZ through Gen5; PAM4 in Gen6 | PIPE revision, LTSSM ownership, equalization and lane map |
| USB | USB2 analog PHY; USB3/4 serial PHYs | UTMI/ULPI or PIPE, LFPS, power states |
| Ethernet | Multiple PMD/PCS options; NRZ/PAM4 by rate | PCS interface, AN, FEC, MDIO |
| UFS | M-PHY plus UniPro | Gear, HS/PWM, hibernation and UIC |
| MIPI CSI-2/DSI | D-PHY or C-PHY | LP/HS transitions, lane/trio count, clock behavior |
| Die-to-die | Standard-specific PHYs | Training, repair, lane map and sideband |

A reusable analog macro can support several protocols only when its electrical modes, rates, clocking and compliance requirements match.

## 12. Common bugs

- Wrong reference-clock frequency, jitter or SSC setting.
- PLL supply/decoupling issue.
- Reset released before reference clock stabilizes.
- Wrong lane polarity, swap or lane count.
- Incorrect termination/common-mode configuration.
- TX preset inappropriate for channel loss.
- RX adaptation disabled, stuck or converging poorly.
- CDR lock mistaken for PCS lock or protocol link-up.
- CDC bug on multi-bit status/counter.
- Deskew buffer sizing error.
- Power-state exit without restoring calibration.
- Firmware selects unsupported rate/register value.
- Controller and PHY disagree on interface revision or datapath width.
- Thermal/supply variation removes margin.

## 13. Pre-silicon verification

Digital:
- Reset and all supported mode sequences.
- Lane enable/disable, polarity and mapping.
- Training transitions, timeouts and error paths.
- PCS encode/decode, scrambling and alignment.
- Gearbox width conversion and backpressure.
- CDC/RDC, register access and sticky status.
- Power entry/exit and retention.
- Inject loss of signal, block-lock loss, lane fault and deskew failure.

Analog/mixed signal:
- PLL lock across PVT.
- Jitter generation/tolerance.
- TX swing, common mode, rise/fall and eye.
- RX sensitivity, adaptation convergence and CDR acquisition.
- Channel/package S-parameters, crosstalk and aggressor scenarios.
- Monte Carlo/mismatch where applicable.

Illustrative pseudo-SVA; adapt legal traffic to the actual standard and interface:
```systemverilog
property pll_lock_bounded;
  @(posedge mgmt_clk) disable iff (!mgmt_rst_n)
    pll_enable |-> ##[1:PLL_TIMEOUT] pll_lock;
endproperty
assert property (pll_lock_bounded);

property config_stable_while_active;
  @(posedge mgmt_clk) disable iff (!mgmt_rst_n)
    link_active |-> $stable({rate_cfg, lane_cfg, polarity_cfg});
endproperty
assert property (config_stable_while_active);
```

Do not assert that no TX traffic occurs before generic phy_ready if the protocol legally sends training sequences before that indication. Define the state/traffic matrix first.

## 14. Post-silicon bring-up and lab tools

Instrumentation:
- High-bandwidth real-time oscilloscope and appropriate differential probes.
- BERT with supported pattern generation/error detection.
- VNA/TDR for channel characterization.
- Protocol analyzer for ordered sets/packets/link states.
- On-die eye monitor/margining if available.
- Thermal chamber, programmable supplies, JTAG/trace and firmware logging.
- Board schematic, stack-up, package model and S-parameters.

Bring-up order:
1. Inspect board, reference clock and rails.
2. Read PHY revision and fuse/strap configuration.
3. Verify reset and clock sequencing.
4. Confirm PLL lock and calibration.
5. Test one lane at conservative supported rate.
6. Check TX waveform and RX signal detect.
7. Run PRBS where supported and validate counters.
8. Add lanes; verify alignment/deskew.
9. Enable protocol training and inspect state progression.
10. Run traffic with counters and analyzer.
11. Sweep rate, voltage, temperature and channel conditions.
12. Repeat across boards/samples and preserve raw data/configuration.

| Symptom | Investigation |
|---|---|
| No PLL lock | Refclock, rails, reset, mode strap, calibration |
| PLL locks, no CDR | TX activity, lane routing, termination, signal detect |
| CDR locks, PCS fails | Equalization, coding, polarity, alignment |
| Low rate works, high rate fails | Channel loss, jitter, EQ, reference clock, SI |
| One lane fails | Routing, package escape, termination, local calibration |
| Cold works, hot fails | PVT margin, PLL range, leakage, channel and adaptation |
| PRBS passes, protocol fails | PCS/controller integration, training, coding, reset/power |
| Intermittent recovery | BER margin, supply noise, jitter, thermal, connector/board |

## 15. Characterization matrix

Record silicon revision, board revision, PHY revision, firmware, temperature, voltage and channel for every result.

| Dimension | Sweep |
|---|---|
| Rate | Every supported rate and fallback |
| Lane count | x1/x2/x4 or applicable modes |
| Voltage | Nominal and approved min/max |
| Temperature | Cold, room and hot corners |
| Channel | Short/nominal/long approved channels |
| TX EQ | Supported presets/tap combinations |
| RX EQ | Adaptation modes and bounded settings |
| Refclock | Allowed tolerance, jitter and SSC cases |
| Power | Active, idle, retention, suspend/resume |
| Errors | PRBS BER, corrected/uncorrectable FEC, protocol recovery |

Never exceed absolute maximum ratings or use undocumented analog settings. Use approved compliance plans.

## 16. Case study — PCIe Gen4 falls back to Gen1

Observation: endpoint enumerates at Gen1 but does not remain at Gen4.

Investigation:
1. Confirm both ends advertise Gen4 and expected width.
2. Verify refclock mode, frequency, jitter and SSC compatibility.
3. Check reset timing, PLL and calibration.
4. Inspect Gen3/Gen4 equalization phases and preset/coefficient exchange in LTSSM logs.
5. Check per-lane signal detect, CDR lock and polarity.
6. Inspect TX/RX equalization status and margin telemetry.
7. Use scope/BERT and board channel model to isolate loss/reflections.
8. Compare lanes, boards, voltage and temperature.
9. Identify whether fallback follows training failure, receiver errors or recovery.
10. Change one controlled variable at a time and preserve evidence.

Do not conclude “bad PHY” from fallback alone. Root cause may be board channel, clock source, package, reset, firmware preset, analog margin or controller/PHY integration.

## 17. Interview questions

1. Difference between PHY, PCS, PMA and protocol controller?
2. Why move from wide parallel buses to serial links?
3. Define UI; calculate it at 25 Gb/s.
4. Bit rate versus symbol rate?
5. Why does PAM4 have three eyes?
6. PLL versus CDR?
7. Random versus deterministic jitter?
8. Why does CTLE amplify noise?
9. What is DFE and error propagation?
10. What is TX de-emphasis?
11. Why can PRBS pass while protocol training fails?
12. What is lane deskew?
13. Distinguish PLL lock, CDR lock, PCS lock and link-up.
14. What evidence supports a BER claim?
15. Why does zero errors in a short test not prove very low BER?
16. FEC benefits and costs?
17. Why might a link work at low generation but fail at high generation?
18. How do reset/power/refclock affect training?
19. Which settings belong to firmware versus adaptation hardware?
20. How would you characterize a PHY across PVT and multiple boards?

## 18. Hands-on labs

- **Lab A — Rate/UI calculator:** accept lane count, bit rate, modulation, coding ratio and overhead; report UI, symbol rate and payload ceiling.
- **Lab B — BER confidence:** calculate bits and duration for zero-error upper bounds of 1e-6, 1e-9 and 1e-12 at 10 and 25 Gb/s.
- **Lab C — Training FSM:** model reset, PLL wait, calibration, signal detect, CDR lock, lane alignment, PCS lock, active and recovery with timeouts.
- **Lab D — Lane fault injection:** inject polarity inversion, delayed marker, loss of signal and intermittent bursts.
- **Lab E — Debug report:** investigate a link that works nominal/room but fails hot/low voltage; list hypotheses, controls and evidence.

## 19. References and source discipline

- [PCI-SIG specifications](https://pcisig.com/specifications)
- [IEEE 802.3 standards](https://standards.ieee.org/ieee/802.3/10422/)
- [IEEE 802.3ck-2022: electrical interfaces based on 100 Gb/s signaling](https://standards.ieee.org/ieee/802.3ck/10628/)
- [MIPI D-PHY](https://www.mipi.org/specifications/d-phy) — v3.6, September 2025.
- [MIPI C-PHY](https://www.mipi.org/specifications/c-phy) — v3.1, December 2025.
- [MIPI current specifications](https://www.mipi.org/current-specifications)
- [USB-IF documents](https://www.usb.org/documents)
- [OIF Implementation Agreements](https://www.oiforum.com/technical-work/implementation-agreements-ias/)

**Normative facts:** The applicable official standard defines electrical limits, state machines, timing, training and compliance.  
**Implementation examples:** Vendor PHY guides, PIPE documents, evaluation boards and Linux drivers describe a particular implementation; they do not redefine the standard.  
**Engineering interpretation:** Cross-protocol comparisons and debug heuristics here are reusable reasoning aids, not guaranteed vendor behavior.

## Closing principle

A serial link is not “up” merely because a PLL locks. Reliable operation requires reference clock, analog TX/RX, channel, CDR, equalization, PCS, lane alignment, protocol training, reset/power sequencing and software to work with margin across PVT and production variation.

**The silicon engineer's job is to prove margin, not just demonstrate one successful link-up.**
