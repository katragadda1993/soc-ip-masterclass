# Session 48 — Advanced Low-Power and Power Integrity: DVFS, UPF, PDN and Silicon Measurement

**Track:** Phase II — Advanced SoC Architecture and Emerging Silicon Technologies  
**Duration:** 60 minutes  
**Scope:** Transistor switching, RTL power intent, package/board power delivery, firmware policy, Linux energy models, laboratory instrumentation and sustained workload behavior.

> This is an engineering masterclass, not a replacement for licensed IEEE standards, foundry signoff manuals or PMIC datasheets. Configuration groups and sequences are conceptual unless tied to a public interface. No undocumented addresses, voltage limits or vendor-specific PMIC programming values are invented.

## Learning objectives

1. Separate dynamic, short-circuit, leakage, memory, IO and regulator power.
2. Compare clock gating, power gating, DVFS and adaptive voltage control.
3. Explain power intent across RTL, isolation, retention, level shifters, switches and verification.
4. Trace voltage droop from workload current transient through package/board PDN impedance to timing and protocol symptoms.
5. Estimate power, energy/task, regulator loss, IR drop, transient droop and decoupling with explicit assumptions.
6. Design safe power transitions coordinating NoC/DMA drain, coherency, reset, clocks, firmware and OS policy.
7. Distinguish static IR, dynamic droop, ground bounce, electromigration and thermal throttling.
8. Build power-aware verification and post-silicon characterization plans.

## Prerequisites

Sessions 14–16 (clock/reset/power), 35–37 (integration, verification, post-silicon), 41–43 (HBM, packaging, coherent NoC), 45 (AI accelerator) and 47 (DFT). CMOS switching, clocks, regulators, decoupling, AXI/NoC backpressure and firmware state machines are assumed.

## 60-minute agenda

| Time | Topic |
|---|---|
| 00–07 | History, motivation and power taxonomy |
| 07–16 | DVFS, clock/power domains, UPF and implementation choices |
| 16–25 | PDN from regulator to on-die grid; IR, transient droop and EM |
| 25–33 | Power-state transaction, firmware/OS contracts and sequencing |
| 33–42 | Power, droop, decap and energy calculations |
| 42–51 | Verification, failure-first debug and lab measurement |
| 51–60 | Multi-die AI workload, labs and interview checkpoints |

## 1. Historical motivation and design rationale

CMOS integration initially benefited from voltage and geometry scaling: reducing voltage lowered switching energy while smaller devices enabled more logic. As voltage scaling slowed, leakage, interconnect delay and power density became increasingly important. Frequency-only performance scaling became thermally and electrically expensive. Clock gating, power gating, DVFS, heterogeneous compute and workload-aware scheduling became architectural tools rather than late implementation optimizations.

IEEE 1801 was created to describe power intent independently of RTL. IEEE 1801-2024 was approved on 26 September 2024 and published 4 March 2025. IEEE describes the standard as defining syntax and semantics for power intent used in specification, validation, implementation, verification, modeling and analysis. Public UPF open-source material is available. [IEEE 1801-2024](https://standards.ieee.org/ieee/1801/7466/) · [IEEE publication record](https://ieeexplore.ieee.org/abstract/document/10910082).

RISC-V RPMI v1.0 was ratified on 16 July 2025. Its public working-group material describes a modular messaging interface between supervisor software and a platform management controller, including power-management services. RPMI is a platform interface, not an ISA extension. [RISC-V RPMI working group](https://riscv.atlassian.net/wiki/spaces/PMIX/pages/2409037829/PoW+-+Platform+Management+Interface+RPMI+TG).

Linux Energy Model documentation describes a common interface between drivers that know device power at performance states and kernel subsystems making energy-aware decisions. It is a model interface, not a regulator driver or a guarantee of measured power. [Linux Energy Model v6.8](https://www.kernel.org/doc/html/v6.8/power/energy-model.html).

**Sourced facts:** IEEE 1801 expresses power intent; Linux Energy Model exposes power-cost abstractions; RPMI defines a modular platform-management interface.

**Engineering interpretation:** optimize useful work per joule while preserving timing margin, thermal limits, availability and predictable tail latency—not merely minimum instantaneous watts.

## 2. Power taxonomy and architecture choices

Dynamic switching power is approximated by:

\[
P_{dyn}=\alpha C V^2 f
\]

where alpha is activity, C effective switched capacitance, V supply and f clock frequency. Short-circuit power arises during transitions; leakage includes subthreshold, gate and junction components. Memory, IO termination and regulator losses must be considered separately.

| Technique | Benefit | Cost / limitation | Best fit |
|---|---|---|---|
| Clock gating | Removes clock switching | State and leakage remain | Short idle intervals |
| Power gating | Removes most domain leakage | Isolation, retention, switch area, wake latency and inrush | Long idle residency |
| DVFS | Reduces dynamic power while retaining state | PLL/voltage transition latency | Variable throughput |
| Adaptive voltage control | Tracks process/aging margin | Sensor calibration and loop stability | Margin optimization |
| Workload migration | Moves work to efficient compute | Data movement and cache warm-up | Heterogeneous SoC |

Clock gating is usually lowest latency. Power gating can win for long idle periods but requires state-loss management. DVFS may not help memory-bound workloads or leakage-dominated states.

A domain partition should reflect independent residency and wake requirements, not just RTL hierarchy. Example domains include always-on reset/wake/PMU logic, CPU cluster, NPU, HBM controller/PHY and high-speed IO. Every boundary needs a contract for supply, isolation, retention, level shifting, clock, reset, wake source and in-flight transactions.

## 3. Power intent and implementation model

IEEE 1801/UPF is a power-intent language. Exact commands and semantics are version-specific. The following is a conceptual flow, not a complete UPF recipe.

~~~mermaid
flowchart TB
  RTL[RTL hierarchy] --> PI[Power intent]
  PI --> PD[Domains and supplies]
  PI --> ISO[Isolation]
  PI --> RET[Retention]
  PI --> LS[Level shifting]
  PI --> SW[Power switches]
  PD --> PNR[Physical implementation]
  ISO --> PNR
  RET --> PNR
  LS --> PNR
  SW --> PNR
  PNR --> PA[Power-aware verification and signoff]
~~~

- **Isolation:** clamps outputs from an OFF domain so powered logic never treats invalid values as valid transactions.
- **Retention:** saves architecturally required state; retaining every flop increases area, leakage and restore complexity.
- **Level shifters:** translate between voltage domains; direction, legal range and power-off behavior matter.
- **Power switches:** connect/disconnect virtual rails; topology affects IR, area and inrush.
- **Always-on logic:** must remain powered while controlling switched domains.

The configuration model describes domains/supplies, legal power states, isolation and retention strategies, switch controls and transition constraints. Validate elaborated intent against libraries and physical implementation. A UPF state name does not itself create a regulator or guarantee a rail voltage.

## 4. PDN: regulator, board, package, bumps and on-die grid

~~~mermaid
flowchart LR
  VRM[Board VRM] --> PCB[PCB planes and decaps]
  PCB --> PKG[Package planes, bumps and decaps]
  PKG --> GRID[On-die power grid]
  GRID --> SW[Local switch / domain rail]
  SW --> LOAD[Logic, SRAM, PHY and compute loads]
  LOAD -->|current transient| GRID
~~~

For a lumped resistive path, Vdrop = I × R. A distributed grid requires spatial analysis: current density, via/bump resistance, mesh pitch and load placement matter. Die-average voltage can hide local hotspots.

Dynamic droop is driven by the frequency-dependent PDN impedance:

\[
\Delta V(f)=I_{step}(f) Z_{PDN}(f)
\]

A time-domain approximation includes resistive drop, inductive L·di/dt and capacitor discharge. Real PDNs contain resonances and frequency-dependent losses.

A first-order target impedance is:

\[
Z_{target}=\frac{\Delta V_{allowed}}{\Delta I}
\]

This is a planning bound across relevant transient frequencies, not a complete signoff method. Anti-resonance and impedance peaks require frequency-domain and time-domain validation.

Decoupling must be distributed across on-die, package and board frequency bands. More capacitance is not automatically better: ESR/ESL and mounting inductance can create anti-resonance.

## 5. Power-state transition as a system transaction

~~~mermaid
stateDiagram-v2
  [*] --> ACTIVE
  ACTIVE --> QUIESCE: idle request
  QUIESCE --> DRAIN: stop new work
  DRAIN --> SAVE: outstanding traffic drained
  SAVE --> ISOLATE: context saved
  ISOLATE --> CLOCK_OFF: isolation acknowledged
  CLOCK_OFF --> RAIL_OFF: clock stopped
  RAIL_OFF --> OFF
  OFF --> RAIL_ON: wake
  RAIL_ON --> POWER_GOOD: rail stable
  POWER_GOOD --> CLOCK_STABLE: PLL/clock ready
  CLOCK_STABLE --> RESTORE: reset and state restore
  RESTORE --> DEISOLATE: dependencies valid
  DEISOLATE --> ACTIVE
  DRAIN --> ACTIVE: timeout / abort
  SAVE --> ACTIVE: save failure / abort
~~~

Correctness invariants:

1. No new requests are accepted after quiesce acknowledgement.
2. Outstanding reads/writes and coherence probes drain or are preserved/replayed under a documented protocol.
3. DMA stops descriptor fetch before memory power is removed.
4. Dirty cache lines are written back or preserved in retained state.
5. Interrupt/wakeup ownership remains in an always-on domain.
6. Isolation is asserted before source power becomes invalid and removed only after destination rail, clock and reset are valid.
7. Clock stop and reset sequencing follow the IP and clock-controller requirements.
8. Timeout or unexpected reset reaches a defined safe state; isolation is never blindly released.

**Architecture alternatives:** a central PMU FSM simplifies global ordering but creates a dependency bottleneck; distributed local sequencers scale but complicate deadlock and timeout reasoning; a hybrid central policy plus local sequencers and completion tokens balances the two at the cost of interface complexity.

## 6. Clock, reset, address, coherency and software dependencies

Voltage must be in range before increasing frequency. Frequency reduction should precede voltage reduction; voltage increase should precede frequency increase. Exact sequencing is platform-specific. PLL lock is not identical to downstream clock-tree stability. Reset release must respect destination clock requirements.

A domain-off event must account for:
- stopping new DMA descriptors;
- draining AXI/NoC outstanding transactions;
- cache maintenance or preservation of coherent state;
- invalidating/revoking stale IOVA mappings when context is removed;
- producer/consumer visibility fences;
- interrupt and queue ownership;
- shared directory/home-agent state.

A powered-down accelerator may still own dirty lines, outstanding responses or IOMMU translations. Power state is therefore part of the memory-consistency and device-lifecycle contract.

Typical software stack:
1. Linux driver/runtime submits work and expresses performance/latency needs.
2. CPUFreq/devfreq or device policy selects an operating point.
3. Firmware/PMU validates rail, clock and domain dependencies.
4. Regulator and clock providers perform platform-specific transitions.
5. Driver is notified after hardware reaches a valid state.
6. Thermal framework may cap performance.
7. Telemetry reports residency, frequency and energy.

Linux Energy Model is a power-cost interface. RPMI is a possible platform-management path where implemented; do not assume every RISC-V platform uses it.

## 7. Quantitative calculations (illustrative assumptions)

All values below are teaching examples, not product measurements or signoff limits.

**A. Dynamic power:** assume Ceff = 2.0 nF, alpha = 0.15, V = 0.80 V, f = 1 GHz.

P = 0.15 × 2.0 nF × 0.8² × 1 GHz = **192 mW**.

If V falls to 0.70 V and f to 0.8 GHz, holding C and alpha constant:

P2/P1 = (0.70/0.80)² × 0.8 = 0.6125.

Estimated dynamic power is **117.6 mW**, a 38.75% reduction. Leakage, regulator efficiency and changed throughput are excluded.

**B. Energy per task:** assume 10 ms at 4 W: 40 mJ. A lower OPP takes 14 ms at 2.8 W: 39.2 mJ. Energy falls only 2% while latency rises 40%. For latency-constrained work, this may be a poor trade.

**C. Static IR:** assume 30 A through effective 0.8 mΩ: Vdrop = 24 mV. This lumped estimate hides spatial variation; signoff requires extracted grid resistance and current maps.

**D. Target impedance:** assume 25 mV allowed droop for a 20 A step: Ztarget = 1.25 mΩ. This is a frequency-dependent envelope, not a promise that one capacitor can meet it.

**E. Ideal decoupling:** assume capacitor alone supplies 10 A for 100 ns with 20 mV droop: C = I·dt/dV = 50 µF. ESR, ESL, regulator response, package inductance and distributed current paths are ignored. This illustrates why a multi-level PDN is necessary.

**F. Regulator loss:** at 90% efficiency, a 20 W load requires 22.22 W input and dissipates about 2.22 W in conversion. Thermal design must include regulator loss.

## 8. Non-obvious engineering challenges

### Challenge 1 — DVFS creates a coherency timeout
**Symptom:** rare cache-line timeout only during frequency change under DMA load.  
**Hypotheses:** timeout counter clock basis changed; clock switch paused protocol progress; credits were not drained; CDC latency changed.  
**Experiment:** timestamp in an always-on timebase, capture outstanding IDs and credits, freeze transition until drain acknowledgement, randomize phase relationships.  
**Trade-off:** conservative drain adds transition latency; asynchronous bridges add buffering and CDC complexity.

### Challenge 2 — More decoupling worsens the PDN
**Symptom:** board revision with extra capacitors introduces narrow-band droop.  
**Hypothesis:** ESR/ESL and plane inductance created anti-resonance.  
**Experiment:** measure impedance, correlate regulator loop response, vary damping and placement in simulation/hardware.  
**Trade-off:** damping reduces Q but dissipates energy and can increase steady loss.

### Challenge 3 — Average rail passes while one island fails
**Symptom:** whole-rail telemetry is nominal, but one SRAM bank corrupts under simultaneous NPU/HBM traffic.  
**Hypothesis:** local IR or ground bounce; sensor is remote or too slow.  
**Experiment:** correlate local droop monitors, activity counters, ECC syndromes and package-aware extraction.  
**Trade-off:** sensors improve localization but consume area, power and routing.

### Challenge 4 — Power-state software race
**Symptom:** runtime reports suspend while completion interrupt is pending.  
**Hypothesis:** driver, runtime and firmware disagree on final completion/interrupt ownership.  
**Experiment:** define one transition owner, generation counter, completion fence and timeout recovery; stress suspend/resume under queue saturation.  
**Trade-off:** handshakes add latency but skipping them risks data loss or stale interrupts.

### Challenge 5 — Thermal-control oscillation
**Symptom:** frequency toggles around a temperature threshold and throughput collapses.  
**Hypothesis:** sensor noise, insufficient hysteresis, thermal lag or competing controllers.  
**Experiment:** characterize sensor lag, add hysteresis/rate limits, coordinate CPU/NPU/PHY policy and test bursty loads.  
**Trade-off:** wider hysteresis reduces oscillation but can permit higher peak temperature.

## 9. Failure-signature table

| Signature | Likely layers | Discriminating experiment |
|---|---|---|
| Fails only at high frequency/activity | PDN, timing, clock | Sweep frequency at fixed voltage, then voltage at fixed frequency |
| Fails only after power-gate wake | Isolation, retention, reset, clock | Compare retained and cold init; capture handshake timeline |
| Brownout during NPU + HBM burst | Package/board PDN, regulator | Phase-align workloads and measure rail transient |
| ECC bursts correlate with temperature | Thermal, memory, voltage margin | Hold frequency constant while controlling temperature |
| PLL unlock during rail transition | Analog supply, sequencing | Observe PLL rail and lock with high-bandwidth scope |
| DVFS works idle but hangs under DMA | Driver, NoC, coherency | Track outstanding IDs, credits and drain acknowledgements |
| Thermal throttling oscillates | Sensors, firmware, OS policy | Log raw sensor, policy decisions and actual OPP |
| Power estimate disagrees with input power | Activity model, leakage, regulator | Measure per-rail power and compare activity-based estimates |

## 10. Pre-silicon verification

Power-aware simulation:
- Assert isolation before power-off and deassert only after power-good, reset and clock validity.
- Verify retention save/restore and reset interactions.
- Inject power-good loss in every transition state.
- Randomize outstanding AXI/NoC traffic, interrupts and DMA completions during quiesce.
- Verify no accepted request is lost or duplicated across transition.
- Check no powered receiver consumes invalid OFF-domain signals.
- Verify clock-gating enable changes only under safe conditions.
- Verify wake events remain observable in always-on logic.

Illustrative assertions (adapt clocks, reset semantics and legal abort behavior to the implementation):

~~~systemverilog
assert property (@(posedge aon_clk)
  power_off |-> isolation_active);

assert property (@(posedge aon_clk)
  !power_good |-> !domain_clock_enable);

assert property (@(posedge aon_clk)
  power_down_commit |-> outstanding_count == 0);

assert property (@(posedge aon_clk)
  de_isolate |-> power_good && reset_released && clock_stable);
~~~

These properties are not sufficient alone. Define legal timeout, abort, retention, unexpected-reset and wakeup behavior for every state.

Physical/signoff analysis:
- vector-based power with representative workload activity;
- static/dynamic IR with extracted package/board/on-die PDN;
- EM at bumps, vias, straps, switches and high-current cells;
- thermal analysis with package, TIM, heatsink and airflow assumptions;
- MCMM timing across voltage/temperature corners and droop guardbands;
- power-aware equivalence and gate-level isolation/retention checks.

## 11. Post-silicon bring-up and characterization

1. Verify rail sequence, power-good, reset and clock stability before traffic.
2. Measure idle, retention, active and peak power per rail.
3. Sweep OPPs with fixed workloads; record throughput, latency, voltage, current and temperature.
4. Stress simultaneous CPU, NPU, HBM and high-speed IO transitions.
5. Measure load-step response and correlate with PDN simulation.
6. Exercise repeated power-gate/wake, brownout recovery and watchdog reset.
7. Compare on-die monitors with calibrated external instruments.
8. Characterize voltage/temperature and sensor offset/aging margin.
9. Verify thermal throttling, power caps and degraded-mode behavior.
10. Preserve timestamps, firmware version, workload hash, board revision and instrument calibration in every evidence bundle.

Measurement cautions: probe ground inductance can create apparent ringing; a remote test point may not represent die-side voltage; current-probe bandwidth and degaussing affect transients; sensor polling aliases short droop; probe placement can perturb the PDN.

## 12. Multi-die AI SoC example

A compute die with NPU tiles, an IO die with HBM controllers and a coherent NoC must coordinate NPU queue quiesce, DMA completion, dirty-cache ownership, HBM PHY requirements, UCIe link state, PLL dependencies, thermal budget, security state and firmware/OS notification.

A local NPU clock gate is not equivalent to powering off its domain. A die-level power event may invalidate link state and require retraining or re-attestation depending on the implementation contract.

Compare:
- **Aggressive per-tile power gating:** strong leakage reduction and fine residency; higher switch/retention/isolation overhead.
- **Coarse cluster gating plus DVFS:** simpler sequencing; may keep idle SRAM and fabric leakage alive.
- **Hybrid:** fine clock gating, coarse domain power gating and workload-aware DVFS; often a practical starting point, but validate against actual residency and transition costs.

## 13. Practical labs

1. **DVFS energy/latency explorer:** sweep OPPs; plot energy/task and latency; find where lower watts stop improving energy.
2. **Power-state FSM fault injection:** inject reset, power-good loss, timeout and wake in every state; verify safe recovery without premature de-isolation.
3. **PDN target impedance:** calculate target Z and model a simple RLC network; observe anti-resonance as ESR/ESL changes.
4. **Concurrent workload droop:** phase-align CPU, MAC and memory bursts; correlate current, droop and error counters.
5. **Telemetry calibration:** compare on-die monitor with calibrated rail measurements across temperature/load.
6. **Linux/firmware policy contract:** model OPP table, energy cost and suspend/resume; inject timeout and verify queue/interrupt ownership.

## 14. Interview questions with answer checkpoints

1. Why does dynamic power scale with V squared? **Switched-capacitance energy is proportional to CV²; event rate scales with activity and frequency.**
2. When is clock gating better than power gating? **Short idle, low wake latency, retained state and high power-gating overhead.**
3. What does UPF add beyond RTL? **Domains, supplies, states, isolation, retention, level shifting and implementation/verification intent.**
4. Why can extra decaps worsen PDN? **ESR/ESL and distributed inductance create resonance/anti-resonance.**
5. Define target impedance. **Allowed droop divided by current transient; a frequency-dependent design target.**
6. Why drain DMA before domain-off? **Descriptors, writes and completions may be outstanding; power removal can lose or reorder work.**
7. Static IR versus dynamic droop? **DC resistive drop versus time/frequency-dependent transient response.**
8. Why can average power hide a hotspot? **Spatial current concentration and local thermal resistance.**
9. What is inrush? **Charging virtual rails/decaps after switch enable; can droop shared rails.**
10. Why raise voltage before frequency? **Timing needs adequate voltage margin before increasing clock; exact sequence is platform-specific.**
11. Why thermal hysteresis? **Avoid oscillation from sensor noise, thermal lag and policy delay.**
12. Separate PDN failure from RTL timing bug? **Correlate droop/activity/errors and voltage/frequency sweeps; reproduce with stable rails.**
13. Why can power gating break coherency? **Dirty ownership, probes, outstanding responses or directory state may be lost.**
14. What belongs in a power evidence bundle? **Board, calibration, firmware, workload, OPP, temperature, clocks, traces and counters.**
15. How decide if lower OPP is more efficient? **Measure total energy per completed task, not instantaneous watts.**

## 15. Design-review checklist

- [ ] Domains align with independent residency/wake requirements.
- [ ] Every crossing has isolation, level-shift and retention intent.
- [ ] AON wake/reset/PMU remains powered and clocked.
- [ ] Power FSM has timeout, abort and unexpected-reset recovery.
- [ ] NoC, DMA, caches and interrupts have explicit quiesce/drain ownership.
- [ ] Voltage/frequency ordering and PLL lock criteria are documented.
- [ ] Static/dynamic IR and EM include package/board assumptions.
- [ ] Decap network is checked for anti-resonance.
- [ ] Thermal analysis includes local hotspots and regulator loss.
- [ ] Firmware, driver and OS agree on OPP and suspend/resume ownership.
- [ ] Telemetry has sufficient bandwidth and time resolution.
- [ ] Post-silicon tests include simultaneous workloads and repeated transition stress.

## References and source discipline

1. IEEE, **IEEE 1801-2024**, approved 26 September 2024; published 4 March 2025. [IEEE Standards Association](https://standards.ieee.org/ieee/1801/7466/).
2. IEEE Xplore, **IEEE 1801-2024**, DOI 10.1109/IEEESTD.2025.10910082, published 4 March 2025. [Publication record](https://ieeexplore.ieee.org/abstract/document/10910082).
3. IEEE UPF open-source project. [IEEE Open Source](https://opensource.ieee.org/upf).
4. Linux kernel, **Energy Model**, v6.8 documentation. [Kernel documentation](https://www.kernel.org/doc/html/v6.8/power/energy-model.html).
5. RISC-V International, **Platform Management Interface (RPMI) Technical Group**; RPMI v1.0 ratification recorded 16 July 2025. [RPMI working group](https://riscv.atlassian.net/wiki/spaces/PMIX/pages/2409037829/PoW+-+Platform+Management+Interface+RPMI+TG).
6. RISC-V SBI specification, PMU extension. [Ratified SBI documentation](https://docs.riscv.org/reference/sbi/v1.0.0/ext-pmu.html).

**Source classification:** IEEE 1801 is a normative power-intent standard; Linux Energy Model and SBI/RPMI are public software/platform interfaces; equations are engineering models; numerical examples and architecture proposals are illustrative, not vendor claims or signoff limits.

---
**Session 48 complete. Next: Session 49 — Silicon Reliability and Performance Characterization.**
