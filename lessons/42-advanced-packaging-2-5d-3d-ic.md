# Session 42 — Advanced Packaging: 2.5D and 3D IC: Interconnect, Materials, Thermal/Mechanical Co-Design and Failure Analysis

**Track:** Phase II — Advanced SoC Architecture and Emerging Silicon Technologies  
**Duration:** 60 minutes  
**Level:** Advanced SoC, package, PHY, SI/PI, reliability and post-silicon engineering

> **Scope and source discipline:** This is an engineering tutorial, not a package-process recipe. Process windows, material formulations, design-rule decks and supplier-specific stack-ups are proprietary and product-dependent. Values in examples are explicitly illustrative. Public technology descriptions are cited; engineering proposals are labelled as such.

## 1. Learning objectives

By the end, you should be able to:

1. Select among organic-substrate MCM, silicon-interposer 2.5D, embedded bridge, RDL/fan-out and vertical 3D integration.
2. Trace electrical, thermal, mechanical and power-delivery paths across die, interconnect, interposer, substrate, lid and board.
3. Explain microbumps, TSVs, RDL, underfill and hybrid bonding at the architectural level.
4. Build a first-order interconnect density, IR-drop, thermal-resistance and yield budget.
5. Recognize warpage, delamination, void, TSV and bond-interface failure signatures.
6. Create a cross-layer verification and silicon/package characterization plan.

## 2. Prerequisites and pre-read

- Sessions 39–41: UCIe/chiplets, CXL and HBM.
- Session 34: PHY/SerDes, BER and signal integrity.
- Session 35: full-SoC integration, clock/reset/power and coherency.
- Session 37: post-silicon validation and failure isolation.
- Basic knowledge of flip-chip assembly, CMOS BEOL, PCB stack-ups and thermal resistance.

## 3. Timed 60-minute agenda

| Time | Topic | Expected output |
|---:|---|---|
| 0–6 min | Why packaging became a system architecture problem | Requirements and historical context |
| 6–16 min | 2.5D/3D architecture families | Select a candidate topology |
| 16–26 min | Interconnect, assembly and physical constraints | Trace signal/power paths |
| 26–35 min | SI/PI, thermal and thermo-mechanical co-design | First-order budgets |
| 35–43 min | Manufacturing, inspection, test and yield | Defect-to-signature map |
| 43–52 min | Verification and post-silicon debug | Failure-isolation plan |
| 52–60 min | Design challenge, labs and interview checkpoints | Defensible architecture decision |

## 4. Historical and design rationale

### 4.1 The original problem

Traditional single-die scaling improves transistor density but does not guarantee that a large monolithic die is economical or that off-package memory bandwidth and energy remain acceptable. Large reticles, yield multiplication, long global wires, heterogeneous process requirements and memory proximity all create pressure to integrate multiple dies in one package.

Packaging evolved from a mostly protective/electrical boundary into a system-level interconnect fabric. The package now determines achievable die-to-die pitch, routing density, power delivery, cooling geometry, assembly yield, test access and repairability.

### 4.2 Dated public milestones

- **22 March 2012:** Altera and TSMC announced a heterogeneous CoWoS test vehicle, explicitly describing integration of logic and memory through a silicon interposer. [TSMC/Altera announcement](https://pr.tsmc.com/english/news/1710).
- **9 October 2012:** TSMC announced CoWoS design-flow readiness and silicon-validated multi-die reference flows. [TSMC announcement](https://pr.tsmc.com/english/news/1745).
- **2012:** TSMC's annual report states CoWoS process/package qualification was completed and transferred to production; it also documents package electrical and thermal design enablement. [TSMC 2012 annual report](https://investor.tsmc.com/static/annualReports/2012/english/e_5_2.html).
- **2012 onward:** TSMC describes CoWoS volume production beginning in 2012, with subsequent silicon-interposer and RDL-interposer variants. [TSMC CoWoS technology overview](https://3dfabric.tsmc.com/english/dedicatedFoundry/technology/cowos.htm).
- **2024:** imec publicly reported die-to-wafer hybrid-bonding work at 2 µm Cu interconnect pad pitch, a research demonstration rather than a universal production design rule. [imec 3D integration overview](https://www.imec-int.com/en/expertise/cmos-advanced/connect/3d-integration).
- **2025–2026:** Public industry work increasingly emphasizes hybrid-bond overlay, surface preparation, fine-pitch metrology and scalable die-to-wafer/wafer-to-wafer process control. See the [IEEE EPS hybrid-bonding discussion](https://eps.ieee.org/wp-content/uploads/2026/03/EM_Hybrid-Bonding_Apr26.pdf).

### 4.3 Separate the evidence classes

**Documented history:** the dated announcements above establish public milestones, not a complete account of every company's internal motivation.

**Technology facts:** the physical structures described below are generic architectural descriptions. Actual process details vary by supplier, product generation and qualified flow.

**Public implementation examples:** CoWoS, EMIB, fan-out/RDL, Foveros/SoIC and hybrid-bond research illustrate different ways to realize heterogeneous integration. Brand names do not imply identical stack-ups or interchangeable process flows.

**Engineering interpretation:** choose the least complex package that meets electrical, thermal, mechanical, yield and cost targets. Denser routing is not automatically the best system solution.

## 5. Packaging taxonomy and architecture choices

### 5.1 Conventional MCM on organic substrate

Multiple dies attach to a laminate substrate. Substrate routing connects the dies and external package balls.

Advantages:
- Mature supply chain and comparatively large routing geometries.
- Lower interconnect density may reduce process complexity and cost.
- Useful where die-to-die bandwidth and reach are moderate.

Limitations:
- Organic routing pitch and electrical loss constrain very wide, short-reach interfaces.
- Longer routes increase parasitics and may require more PHY power or equalization.
- Substrate routing congestion can limit placement and escape routing.

### 5.2 2.5D silicon interposer

Dies sit side-by-side on a silicon interposer. Fine-pitch interposer wiring connects logic chiplets and HBM; TSVs may carry signals/power from the interposer to the package substrate.

```mermaid
flowchart TB
  subgraph TOP["Top-side assembly"]
    L["Compute die"] --- I["Silicon interposer"]
    H1["HBM stack"] --- I
    H2["HBM stack"] --- I
    N["I/O or cache die"] --- I
  end
  I --> T["Interposer TSVs / C4 connections"]
  T --> S["Organic package substrate"]
  S --> B["BGA / board"]
  L -. heat .-> C["Lid / TIM / cold plate"]
  H1 -. heat .-> C
```

Strengths:
- Fine-pitch, dense lateral routing.
- Short die-to-die paths; attractive for HBM and wide interfaces.
- A large interposer can act as a passive high-density wiring plane.

Costs:
- Large silicon area and TSV/interposer process complexity.
- Interposer size, reticle constraints, assembly and known-good-die strategy matter.
- Thermal and power-delivery design must account for a dense, high-power assembly.

### 5.3 Embedded silicon bridge

A small silicon bridge is embedded in an organic substrate or mold structure only where dense die-to-die wiring is needed.

Strengths:
- Fine-pitch local interconnect without a full-area silicon interposer.
- Potentially less interposer silicon and more flexible package routing.

Trade-offs:
- Bridge placement and die alignment are critical.
- The rest of the route still uses substrate wiring.
- Local density does not remove package-wide PI, thermal or mechanical constraints.

Intel publicly describes EMIB as embedded silicon bridges in package substrates; use the vendor's own overview for the specific implementation rather than generalizing it to all bridges: [Intel advanced packaging overview](https://www.intel.com/content/www/us/en/newsroom/news/intel-foundry/intels-us-advanced-packaging-enables-next-generation-ai-semiconductors.html).

### 5.4 RDL and fan-out

Redistribution layers reroute die pads to a new pitch/placement. Fan-out processes embed dies in a reconstituted wafer or panel and build RDL across the molded region.

Potential benefits:
- Thin package profiles and flexible die placement.
- RDL interposers can provide a different cost/size trade-off from silicon.
- Suitable for heterogeneous integration when the required routing density is compatible with the process.

Risks:
- RDL line/space, dielectric loss, layer count and routing congestion.
- Mold/die shift and warpage during process steps.
- Fine-pitch reliability and CTE mismatch at interfaces.

### 5.5 Vertical 3D stacking

Dies are stacked face-to-face or face-to-back. Connections can use microbumps plus TSVs, or direct/hybrid bonding for very fine pitch.

```mermaid
flowchart TB
  D1["Top die"] --> V["Vertical interconnects"]
  V --> D2["Base / logic die"]
  D2 --> P["Package substrate"]
  P --> PCB["Board"]
  D1 -. heat path .-> H["Lid / heat spreader"]
  D2 -. heat path .-> H
```

Two distinct approaches:

- **Microbump + TSV:** established vertical interconnect approach with solder joints and through-silicon vias. Easier to reason about as a sequence of die, bump, underfill and TSV structures, but bump pitch and parasitics constrain density.
- **Hybrid bonding:** dielectric-to-dielectric bonding plus embedded metal-to-metal connections, eliminating conventional solder bumps at the bonded interface. It enables very fine pitch, but surface cleanliness, planarity, Cu recess/protrusion, overlay and void control become critical.

Wafer-to-wafer bonding can offer alignment/throughput advantages when die sizes and known-good-die constraints permit. Die-to-wafer offers more flexibility for heterogeneous die sizes and selection, but pick/place throughput and placement accuracy become important. These are general process trade-offs, not universal yield rankings.

## 6. Physical interconnect building blocks

| Element | Role | Main design concerns |
|---|---|---|
| Microbump | Solder-based die-to-die or die-to-interposer connection | Pitch, fatigue, electromigration, voids, underfill |
| TSV | Conductive vertical path through silicon | Keep-out zone, stress, liner/barrier, resistance, via reveal |
| RDL | Lateral redistribution wiring | Line/space, dielectric, parasitics, current density |
| Silicon interposer | Fine-pitch passive wiring plane | TSV density, routing, warpage, cost |
| Organic substrate | Package routing and external connection | Layer count, escape, CTE, loss, via reliability |
| Underfill | Mechanical support around bump joints | Void, adhesion, cure, CTE and modulus |
| Hybrid bond | Direct dielectric and metal bond | Surface prep, overlay, planarity, contamination |
| TIM/lid | Heat transfer and mechanical interface | Thickness, voiding, pressure, aging, flatness |

### 6.1 Signal path is not just a wire

A die-to-die channel includes transmitter output impedance, bump/bridge/interposer trace, return path, receiver termination, coupling and reference discontinuities. At high edge rates, a short route can still fail due to impedance discontinuity, crosstalk, reference-plane interruption or simultaneous-switching noise.

The package design kit must provide extracted models and signoff rules for the actual stack-up. Avoid treating a marketing interconnect pitch as proof of signal integrity.

### 6.2 Power path

Power flows from board VRM through package balls, substrate planes/vias, interposer/bridge distribution and die-level grids. The path has frequency-dependent impedance. Low-frequency droop, package inductance and fast current transients require different mitigation strategies.

Decoupling placement is a system problem: package capacitors, on-die capacitance and board capacitors work across different frequency ranges. A decap that is physically close can still be ineffective if its connection inductance or anti-resonance is poor.

## 7. Co-design: SI, PI, thermal and mechanical

### 7.1 SI and return current

Review:
- Insertion/return loss and channel bandwidth.
- Crosstalk and simultaneous switching.
- Reference plane continuity and return-via placement.
- Bump escape routing and via stubs.
- Clock distribution, skew and jitter.
- Power-supply-induced jitter and correlated aggressors.

**Architecture comparison:** a full silicon interposer can support dense, short links but increases the area of silicon requiring process control. A bridge concentrates fine-pitch routing locally, but routes outside the bridge still need their own channel budget. Compare complete extracted channels, not just interconnect density.

### 7.2 PI and electromigration

Use a frequency-dependent impedance target and current-density checks. Analyze:
- DC IR drop and transient droop.
- Package/board PDN impedance and anti-resonances.
- TSV/bump current sharing and local current crowding.
- Power-up inrush, sequencing and partial power states.
- EM under worst-case current and temperature.

**Non-obvious challenge 1 — electrically good at room temperature, bad under concurrent load:** one chiplet's current step can couple through shared package impedance into a neighboring PHY/PLL rail. The symptom may appear as a BER increase rather than a conventional functional reset. Correlate rail telemetry, aggressor activity and error counters; repeat with controlled phase alignment of load steps. Trade-off: extra decoupling and isolation consume area/cost and can move resonances.

### 7.3 Thermal path and hotspot interaction

Heat path includes junction, die attach/bond, neighboring die, TIM, lid/spreader, cold plate or heatsink and ambient. Stacked logic can place a high-power die behind another die, increasing thermal resistance and creating vertical temperature gradients.

Thermal design must consider:
- Average power and burst power.
- Hotspot location, not only package-average temperature.
- HBM temperature limits and refresh/performance interactions.
- TIM aging, pump-out and bond-line thickness.
- Thermal sensor placement, calibration and lag.
- Power throttling and performance fairness.

**Non-obvious challenge 2 — sensor says cool, interface is hot:** a sensor near the base die can miss a top-die hotspot or a localized bond defect. Proposed experiment: compare on-die sensors with calibrated IR/thermal transient measurements and workload-localized power maps. Trade-off: extra sensors/telemetry cost area and routing; external IR cannot see through opaque package materials without a suitable test setup.

### 7.4 Thermo-mechanical behavior

Different materials expand differently. Silicon, copper, mold compound, underfill, organic substrate and lid have different coefficients of thermal expansion (CTE), modulus and moisture response.

Temperature cycling can create:
- Bump fatigue and interfacial cracks.
- Die/interposer warpage.
- Underfill delamination or void growth.
- TSV stress and nearby transistor parameter shifts.
- Hybrid-bond interface defects.
- Package/board solder fatigue.

Warpage is temperature- and process-dependent. Room-temperature flatness alone is insufficient; assembly, reflow, operating temperature and board attachment conditions all matter.

**Non-obvious challenge 3 — package passes electrical test but fails after board assembly:** board-level constraint changes package deformation and solder-joint stress. Correlate package shadow-moiré warpage, board strain, temperature cycling and failure location. Trade-off: more mechanical instrumentation and test vehicles increase cost but prevent misattributing board/package failures to silicon RTL.

## 8. First-order calculations (illustrative assumptions)

### 8.1 Interconnect bandwidth

Assume an interface has 256 data lanes, each at 16 GT/s, with 1 bit transferred per lane per transfer interval and no coding overhead:

[
BW_{raw}=256\times16\;Gb/s=4096\;Gb/s=512\;GB/s
]

If protocol framing, retry, idle and flow-control overhead leave 85% useful payload:

[
BW_{payload}=512\times0.85=435.2\;GB/s
]

This is a constructed example, not a claim about a specific package or UCIe product. Real payload depends on encoding, protocol, burst size, directionality, lane repair and workload.

### 8.2 PDN voltage drop

Assume a simplified path resistance of 0.35 mΩ and a 180 A transient:

[
\Delta V=IR=180\times0.00035=0.063\;V=63\;mV
]

This ignores inductance, distributed current, frequency response and local grid effects. It demonstrates why a DC resistance-only model is not sufficient.

### 8.3 Thermal resistance

Assume a die dissipates 250 W and the effective junction-to-coolant thermal resistance is 0.12 °C/W:

[
\Delta T=P\theta=250\times0.12=30\ ^\circ C
]

If coolant is 25 °C, the simplified estimate is 55 °C junction. This lumped estimate hides spatial hotspots, interface resistance and transient behavior; use multi-die thermal simulation and measured thermal impedance for signoff.

### 8.4 Yield multiplication

For a simplified assembly with four independently good dies, each with yield 98%, and an assembly process yield of 95%:

[
Y_{module}=0.98^4\times0.95\approx87.3\%
]

This assumes independent die yield and no repair/redundancy. Real yield depends on die area, correlated wafer defects, screening escape, assembly process and known-good-die test coverage. The calculation explains why known-good-die screening and repair strategy can be economically decisive.

## 9. Clocks, resets and power sequencing

Package topology changes clock and reset distribution:
- Reference clocks may originate on one die and cross package links, or each die may use local PLLs.
- Inter-die clock forwarding requires defined phase/jitter budgets and link training assumptions.
- Reset must not release a receiver before its reference clock, rail and package link are stable.
- A reset on one die must not silently leave its neighbor waiting forever for credits or a completion.
- Power gating requires isolation and protocol quiescence before removing a rail.
- Retained state and link state must be reconciled after partial power loss.

A robust conceptual bring-up sequence:

1. Validate package rails and power-good.
2. Start reference clocks and verify clock monitors.
3. Release local resets in dependency order.
4. Initialize die-local controllers and PHYs.
5. Train inter-die links and validate lane repair.
6. Enumerate/activate chiplet services.
7. Enable traffic only after address, security and coherency policy is installed.
8. Run health checks, thermal checks and error-counter baselines.

This is an architectural sequence, not a normative state machine for a particular protocol.

## 10. Configuration and observability model

There is no universal advanced-package register map. Do not invent addresses or assume that a package vendor exposes process controls to firmware. A product may expose die-local PHY registers, link status, temperature sensors, error counters, repair status, power monitors and security state through vendor-defined interfaces.

Build a register/telemetry inventory with:
- Owner (die, package controller, PMU, firmware or BMC).
- Access permissions and lifecycle restrictions.
- Reset domain and retention behavior.
- Clock domain and read side effects.
- Counter width, saturation/wrap behavior and clear semantics.
- Timestamp source and cross-die synchronization.
- Safe diagnostic access while traffic is active.

Suggested generic status categories (not register names or offsets):
- Rail/clock/reset readiness.
- Link training and lane health.
- Correctable/uncorrectable error counters.
- Thermal sensors and throttle state.
- Power/current telemetry.
- Repair/remap status.
- Package health and fault containment.

**Non-obvious challenge 4 — counters reset with the failing domain:** an intermittent link error disappears from the log because a local reset clears the evidence. Proposed fix: retain a minimal always-on event record with timestamp, reset cause, die/link identity and pre-reset counters. Validate by injecting reset at controlled points. Trade-off: retention flops/firmware complexity and security review.

## 11. Addressing, coherency and ordering across the package

A package is not automatically a coherent system. Coherency is provided by the protocol and system architecture (for example, a coherent fabric or explicit software ownership), not by physical proximity.

For each die-to-die path define:
- Physical link identity and logical endpoint.
- Address aperture and translation point.
- Security attributes, requester identity and access control.
- Ordering domain and fence/barrier semantics.
- Cacheability/shareability and snoop participation.
- Error response and poison/fault propagation.
- Reset/replay semantics for in-flight transactions.

For a DMA producer on one die and a CPU consumer on another, specify ownership transfer, cache maintenance or coherent DMA contract, completion ordering and what happens if either endpoint resets mid-transaction.

## 12. Manufacturing, inspection, test and yield

### 12.1 Known-good-die is necessary, not sufficient

Wafer probe screens die before assembly, but not all defects are observable at wafer test. Assembly introduces new defects: bump opens/shorts, TSV reveal defects, bond voids, die shift, warpage and underfill voids. Package test must exercise the assembled paths.

Test strategy layers:
1. Wafer sort and die characterization.
2. Known-good-die screening with adequate coverage.
3. Interconnect continuity and structural test.
4. Package-level functional test.
5. Die-to-die link training and stress.
6. System-level workload and thermal/power validation.
7. Reliability qualification and failure analysis.

### 12.2 Inspection methods and limits

Depending on structure and failure mode:
- X-ray/CT: package interconnect and gross void inspection; resolution and material contrast limit detection.
- Scanning acoustic microscopy: delamination/void screening; requires suitable geometry and interpretation.
- Cross-section/FIB/SEM: destructive, localized physical analysis.
- Thermal imaging/transient thermal test: hotspot and thermal-path clues.
- Electrical continuity/chain structures: open/short and resistance trends.
- Warpage metrology: shape versus temperature/process stage.
- TDR/VNA/BERT: electrical channel characterization.

No single inspection method detects every defect. Use electrical signature to choose the physical analysis method.

### 12.3 Failure-signature table

| Symptom | Candidate causes | Discriminating experiment |
|---|---|---|
| Link fails only at hot temperature | CTE movement, channel margin, PLL/rail drift | Temperature sweep with lane/error/rail telemetry |
| One lane repeatedly retrains | Local bump/bridge defect, crosstalk, lane-specific SI | Lane swap/remap if supported; PRBS and channel correlation |
| Failures after thermal cycling | Bump fatigue, delamination, substrate/board stress | Acoustic scan, warpage, cross-section |
| High BER during neighboring die bursts | Shared PDN noise or crosstalk | Phase-controlled aggressor and rail-noise capture |
| HBM errors under sustained load | Thermal hotspot, power droop, interface margin | Correlate stack temperature, rail, ECC and workload |
| Intermittent cold/warm boot | reset/clock sequencing, bond/interconnect marginality | Repeatable ramp/reset matrix and retained event log |
| Package passes test but fails on board | board constraint, solder fatigue, reflow warpage | Compare package-only and board-mounted tests |
| Localized hotspot/throttle | TIM void, die power concentration, cooling asymmetry | Thermal transient and workload-localized power map |

## 13. Pre-silicon verification strategy

### 13.1 Verification layers

- **RTL/IP:** link controller, reset FSM, error handling, lane repair, PMU and telemetry.
- **Package-aware SI:** extracted channel models, crosstalk, return path and timing budgets.
- **PI:** DC drop, transient droop, impedance, resonance and EM.
- **Thermal:** multi-die power maps, transient workload and throttle control.
- **Mechanical:** warpage, stress, bump/TSV reliability and board interaction.
- **System:** firmware ordering, partial die reset, degraded mode, coherency and security.
- **Manufacturing:** test access, known-good-die coverage, structural test and repair flow.

### 13.2 High-value corner cases

1. One die powers up late while neighbors are already clocked.
2. Link loses one lane after initialization while traffic is outstanding.
3. Thermal throttling changes link/compute activity during a memory burst.
4. Reset occurs after request acceptance but before completion.
5. One rail browns out while another die continues driving an interface.
6. Telemetry counter wraps exactly as the error interrupt is serviced.
7. Package link is marginal only under simultaneous aggressor switching.
8. Repair/remap changes logical lane mapping; software diagnostics must report both logical and physical identity.

### 13.3 Assertions and coverage ideas

Use implementation-specific signals, but assert architectural invariants:
- No traffic before power/clock/reset/link readiness.
- No isolation removal before receiver readiness.
- No power-off request while non-cancellable transactions remain.
- Every accepted request eventually completes or reports a defined error/timeout.
- Reset flushes or safely terminates outstanding work.
- Error counters are monotonic except documented clear/reset behavior.
- Lane remap preserves packet ordering and endpoint identity.
- Thermal throttling cannot violate protocol safety.

Coverage crosses die reset state, link state, power state, traffic class, temperature bin, lane repair state and error injection. Avoid an unbounded Cartesian product: use risk-based crosses and targeted pairwise coverage.

## 14. Post-silicon bring-up and characterization

### Phase A — Package sanity
- Inspect assembly records, package revision, die IDs and known-good-die data.
- Validate board rails, current draw, shorts/opens and power sequencing.
- Check package/board mechanical condition and thermal attachment.

### Phase B — Clock/reset and die-local health
- Measure reference clock frequency/jitter at accessible test points.
- Verify rail sequencing and power-good thresholds.
- Confirm reset causes and die-local boot status.
- Read safe telemetry before enabling high traffic.

### Phase C — Interconnect
- Train links at conservative settings.
- Run PRBS or protocol loopback where supported.
- Characterize each lane, then aggressor combinations.
- Sweep voltage/temperature and record error counters, retrains and margin.

### Phase D — System workload
- Enable UCIe/other die links, HBM and CXL-related paths as applicable.
- Run compute, memory and I/O traffic concurrently.
- Correlate package telemetry, die-local PMUs, link errors and application performance.
- Test degraded operation and recovery, not only peak bandwidth.

### Phase E — Reliability
- Thermal cycling, power cycling and sustained workload stress.
- Track drift in resistance, BER, retraining, temperature and power.
- Preserve failing samples and correlate physical analysis to electrical evidence.

**Failure-first rule:** do not replace a chiplet or rework a package based only on a software timeout. First classify whether the failure follows die identity, physical lane, package location, board location, temperature, voltage or workload.

## 15. Architecture decision exercise

You must integrate two compute chiplets, four HBM stacks and an I/O die.

Compare:
- **Option A:** full silicon interposer.
- **Option B:** embedded bridges for compute-to-compute links plus a package routing solution for HBM.
- **Option C:** vertically stacked compute/cache with 2.5D HBM around the base assembly.

For each option score:
- Die-to-die bandwidth and channel loss.
- HBM escape routing and placement.
- Package area and substrate complexity.
- Thermal path from stacked dies.
- Power delivery and decoupling.
- Assembly steps, known-good-die and repairability.
- Test coverage and debug access.
- Supply-chain capacity, yield risk and cost.

Do not select a winner from bandwidth alone. Define measurable acceptance limits and a test vehicle that can falsify your assumptions.

## 16. Practical labs

### Lab 1 — Package topology trade study
Draw full-interposer, embedded-bridge and hybrid 3D+2.5D alternatives. Create a weighted decision matrix. Change one requirement (HBM count, die power or package outline) and explain how the choice changes.

### Lab 2 — PDN transient experiment
Use a simple R-L-C model or SPICE. Inject a current step from one die and measure droop at a neighboring PHY rail. Sweep decap location/ESR/ESL. Identify anti-resonance and propose damping.

### Lab 3 — Thermal network
Create a two-die RC thermal model. Increase top-die power and vary interface thermal resistance. Compare average and peak temperatures; propose sensor placement.

### Lab 4 — Failure correlation
Given synthetic telemetry (temperature, voltage, BER, lane retrains, workload and reset cause), classify whether the leading hypothesis is SI, PI, thermal, mechanical or sequencing. State what additional measurement would disprove it.

### Lab 5 — Yield economics
Calculate module yield for different die yields and assembly yield. Compare no screening, known-good-die screening and repair. Explicitly state independence assumptions and test escape rates.

## 17. Interview questions with answer checkpoints

1. **Why is 2.5D not simply a larger PCB?**  
   Checkpoint: silicon interposer enables much finer routing pitch and shorter, denser connections; process, parasitic and mechanical behavior differ.

2. **When might an embedded bridge beat a full interposer?**  
   Checkpoint: when high-density links are localized and full-area interposer cost/area is not justified; validate substrate routes and channel budgets.

3. **Why can a shorter channel still have worse BER?**  
   Checkpoint: discontinuities, return-path breaks, crosstalk, impedance mismatch, rail noise and jitter.

4. **What is the role of underfill?**  
   Checkpoint: mechanical support and stress distribution around joints; material/void/adhesion behavior matters.

5. **Why are TSVs not ideal wires?**  
   Checkpoint: resistance, capacitance, stress/keep-out, coupling and process variation.

6. **What makes hybrid bonding difficult?**  
   Checkpoint: surface planarity/cleanliness, overlay, metal recess/protrusion, void and defect control.

7. **Why does package warpage change across temperature?**  
   Checkpoint: CTE mismatch and temperature-dependent material properties/process history.

8. **How do you separate SI from PI failures?**  
   Checkpoint: controlled aggressor patterns, rail measurement, channel/lane dependence, voltage sensitivity and frequency correlation.

9. **Why is known-good-die insufficient?**  
   Checkpoint: assembly introduces new defects and package-level paths are not present at wafer probe.

10. **Why can one die reset deadlock the whole package?**  
    Checkpoint: outstanding credits/requests, peer state, stale routing or missing completion; define reset isolation and recovery contract.

11. **What does a thermal sensor fail to tell you?**  
    Checkpoint: sensor location, calibration, response time and spatial gradients.

12. **What is a useful package-level test vehicle?**  
    Checkpoint: representative channel structures, daisy chains, thermal/mechanical structures, power delivery and accessible test points.

13. **Why does module yield multiply across dies?**  
    Checkpoint: independent-good-die approximation; assembly yield and screening escape also matter.

14. **What should be retained across a reset for debug?**  
    Checkpoint: reset cause, timestamp, endpoint/lane identity, pre-reset counters and minimal safe fault context.

15. **What is the most dangerous architectural assumption?**  
    Checkpoint: treating package proximity as a guarantee of coherency, thermal safety, power integrity or recoverability.

## 18. Answer checkpoints

You have mastered this session if you can:
- Draw all five topology families and trace signal, return, power and heat paths.
- Explain why the best topology depends on link locality, HBM count, die power, package size and yield.
- Calculate a first-order bandwidth, IR-drop, thermal-rise and module-yield estimate with assumptions.
- Build a reset/partial-power failure matrix across dies.
- Propose a validation experiment that distinguishes SI, PI, thermal, mechanical and software causes.
- Explain what must be measured at wafer, package and board level.

## 19. Further reading and dated sources

1. TSMC/Altera, **22 March 2012**, heterogeneous CoWoS test vehicle: https://pr.tsmc.com/english/news/1710
2. TSMC, **9 October 2012**, CoWoS design infrastructure readiness: https://pr.tsmc.com/english/news/1745
3. TSMC 2012 Annual Report, CoWoS qualification/production and package integration: https://investor.tsmc.com/static/annualReports/2012/english/e_5_2.html
4. TSMC 3DFabric, CoWoS-S/R/L technology overview and production history: https://3dfabric.tsmc.com/english/dedicatedFoundry/technology/cowos.htm
5. imec, 3D integration and hybrid-bonding research overview (includes 2024 2 µm die-to-wafer demonstration and 2026 research update): https://www.imec-int.com/en/expertise/cmos-advanced/connect/3d-integration
6. Intel Foundry, public EMIB overview and advanced packaging discussion: https://www.intel.com/content/www/us/en/newsroom/news/intel-foundry/intels-us-advanced-packaging-enables-next-generation-ai-semiconductors.html
7. IEEE Electronics Packaging Society, hybrid bonding discussion and industry challenges (2026): https://eps.ieee.org/wp-content/uploads/2026/03/EM_Hybrid-Bonding_Apr26.pdf
8. IEEE Xplore, 2026 CoWoS/HBM3 manufacturing and process optimization paper abstract: https://ieeexplore.ieee.org/abstract/document/11690015/

**Source limitations:** supplier process manuals, detailed stack-up rules, bond recipes and proprietary package design kits are not publicly reproduced here. Public vendor pages describe their own branded implementations; they should not be interpreted as a universal standard.

---

**Next session:** Session 43 — Advanced Coherent NoC: distributed home agents, directory/snoop filters, coherent routing, virtual channels, deadlock avoidance, QoS, congestion, fairness, multi-die coherence and verification.
