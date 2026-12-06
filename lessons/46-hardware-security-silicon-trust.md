# Session 46 — Hardware Security and Silicon Trust: Root of Trust, Attestation, Side Channels, Fault Injection and Multi-Die Trust

**Track:** Phase II — Advanced SoC Architecture and Emerging Silicon Technologies  
**Duration:** 60 minutes  
**Status:** Published curriculum lesson  
**Scope:** Hardware security from immutable boot roots through runtime isolation, chiplet fabrics, accelerator DMA, lifecycle/debug control and silicon validation.

> This is an engineering masterclass, not a vendor-specific security certification. Normative architecture requirements, public implementation examples, vendor statements and engineering proposals are labeled separately. Register names below are conceptual interfaces unless explicitly attributed to a public implementation; no undocumented addresses or fuse encodings are invented.

## Learning objectives

By the end, you should be able to:
1. Build an asset/threat/trust-boundary model for a heterogeneous SoC.
2. Explain measured boot, verified boot, attestation, anti-rollback and recovery.
3. Design key hierarchy, entropy, lifecycle and zeroization boundaries.
4. Relate AXI/NoC firewalls, IOMMU, cache coherency and DMA ownership to isolation.
5. Identify timing, power, electromagnetic and fault-injection leakage paths.
6. Extend a trust model across UCIe-connected chiplets, CXL devices, HBM controllers and accelerators.
7. Build pre-silicon and post-silicon evidence for security claims without confusing functional correctness with resistance to physical attack.

## Prerequisites

Sessions 31 (SoC Security), 32 (Debug/Trace), 35 (Full SoC Integration), 39 (Chiplets/UCIe), 40 (CXL), 43 (Coherent NoC), 44 (RISC-V) and 45 (AI accelerators). Familiarity with boot ROM, OTP/eFuse, DMA, IOMMU, caches, privilege, reset and cryptographic primitives is assumed.

## 60-minute agenda

| Time | Topic |
|---|---|
| 00–06 | Historical problem, assets, adversaries and trust boundaries |
| 06–14 | Root of trust, verified/measured boot, update and recovery |
| 14–22 | Key hierarchy, entropy, lifecycle and attestation |
| 22–31 | Isolation across CPU, NoC, DMA, accelerators and chiplets |
| 31–38 | Side channels, fault injection and debug lifecycle |
| 38–45 | Security calculations and architecture trade-offs |
| 45–53 | RTL verification, fault campaigns and silicon characterization |
| 53–60 | Labs, review checklist and interview checkpoints |

## 1. Security is a system property

Security failures often occur at boundaries rather than inside a cryptographic block. A signature verifier can be mathematically correct while an attacker replays an old but validly signed image. A firewall can block CPU accesses while an incorrectly configured DMA stream bypasses it. A chiplet link can authenticate its peer but still accept unsafe commands from compromised firmware running on that peer.

Start with assets:
- Boot and update keys; device identity and attestation keys.
- Firmware, model weights, user data, KV caches and training data.
- Debug authorization state, lifecycle state and security policy.
- Memory contents, cache lines, descriptors, interrupt routing and telemetry.
- Availability: boot recovery, watchdog paths, reset controllers and critical interconnects.

Adversaries may include untrusted software, compromised privileged software, malicious or counterfeit peripherals, a compromised chiplet, physical access, supply-chain substitution, fault injection, side-channel observation and malicious update infrastructure. State assumptions explicitly: a lab attacker with a power probe is different from a remote network attacker.

### Threat-model workflow

1. Identify assets and security objectives: confidentiality, integrity, authenticity, availability and freshness.
2. Draw trust boundaries: CPU privilege, secure monitor, DMA, NoC, package links, external devices and debug.
3. Enumerate entry points: boot straps, update ports, JTAG, PCIe/CXL, mailbox, firmware APIs and manufacturing test.
4. Record attacker capability and cost; do not claim resistance outside the evaluated capability.
5. Assign prevention, detection, containment and recovery controls.
6. Define evidence and residual risk for each control.

## 2. Historical and design-rationale timeline

### Sourced history

- **1970s–1980s:** Public-key cryptography and practical digital signatures made it possible to authenticate firmware without embedding a shared signing secret in every device. This is the foundation for scalable signed update systems.
- **1999:** The Trusted Computing Group's predecessor Trusted Computing Platform Alliance formed; TPM concepts later standardized measurement, protected key use and platform identity.
- **2003:** The first public TPM 1.2 specification generation established a widely deployed model for measured platform state and protected key operations.
- **2011:** UEFI Secure Boot became part of the UEFI 2.3.1 ecosystem, providing an authenticated executable-loading policy in the firmware boot path.
- **2018-05-04:** NIST published SP 800-193, organizing platform firmware resiliency around protection, detection and recovery.
- **2020s:** Confidential-computing architectures extended isolation beyond the traditional application/OS and secure-world split. Arm's public RME/CCA materials describe Normal, Secure, Root and Realm execution worlds; RISC-V ecosystem work explores confidential-computing extensions and platform interfaces.
- **2020s:** OpenTitan publicly documents an open silicon Root-of-Trust design with ROM-based secure boot, OTP-backed key authorization, lifecycle controls and hardware blocks for key management and alerts.

### Design rationale and trade-offs

A symmetric device-unique secret is compact and fast but creates provisioning and key-extraction risks. Public-key verification permits one signing authority to authorize many devices, but adds signature-verification latency, algorithm-agility and revocation/rollback policy concerns. Immutable ROM anchors the chain but cannot be patched; a small immutable verifier plus authenticated mutable stages improves flexibility but increases the trusted computing base.

Measured boot records what executed; verified boot decides whether execution is allowed. They are complementary, not synonyms. Attestation is a protocol by which a verifier evaluates measurements and claims; a measurement log alone is not proof that the measured platform is trustworthy.

### Normative/public implementation/interpretation labels

- **Normative source:** NIST SP 800-193 is guidance for platform firmware resiliency, not an SoC bus protocol. Its protection/detection/recovery framing is a useful design requirement decomposition.
- **Public architecture:** Arm CCA/RME describes hardware and firmware mechanisms for Realm isolation; exact availability and feature behavior depend on implemented architectural revisions.
- **Public implementation:** OpenTitan documents a concrete secure-boot flow and OTP key-slot lifecycle. Its register names and policy are OpenTitan-specific, not universal SoC conventions.
- **Engineering interpretation:** Extending a trust policy to every die and accelerator is a system integration obligation. A protocol link being up does not establish that the remote die is authorized for a given data class.

## 3. Root of trust and boot chain

A minimal conceptual chain:

~~~mermaid
flowchart TD
  A[Reset / immutable ROM] --> B[Read lifecycle and root-key policy]
  B --> C[Authenticate first mutable stage]
  C --> D[Measure accepted image and policy]
  D --> E[Initialize secure monitor / firmware]
  E --> F[Configure isolation and memory ownership]
  F --> G[Authenticate OS / hypervisor / payload]
  G --> H[Runtime attestation and services]
  C -->|failure| R[Authenticated recovery path]
  G -->|failure| R
~~~

### Verified boot sequence

1. Reset logic holds untrusted masters and DMA engines inactive or behind deny-by-default isolation.
2. ROM reads lifecycle state and selects an authorized trust anchor.
3. ROM validates image authenticity, integrity, target compatibility and security version.
4. ROM checks anti-rollback policy before handing control to the next stage.
5. Accepted image is measured into a protected measurement mechanism or append-only log.
6. Next stage configures memory protection, interrupt ownership, debug policy, key services and DMA isolation.
7. Each subsequent stage authenticates the next stage or delegates a bounded policy decision.
8. Failure enters a recovery path that itself is authenticated and rate-limited.

**Critical boundary:** signature verification alone does not prevent downgrade. A signed image can be old. A monotonic security version, protected counter, revocation policy or equivalent freshness mechanism must be defined, including interrupted-update behavior.

### Measured boot and attestation

A measurement can be modeled as:
`M_{i+1}=H(M_i\,||\,component_i\,||\,metadata_i)`

This is a conceptual extend operation; actual measurement registers, event formats and reset semantics are platform-specific. The verifier needs trustworthy reference values, freshness (nonce/challenge), device identity, algorithm agility and a policy for unknown firmware versions.

Attestation should bind at least:
- Device identity or certified pseudonymous identity.
- Fresh verifier challenge to prevent replay.
- Boot measurements and security lifecycle state.
- Relevant debug/lockdown state and critical configuration claims.
- Firmware/measurement format version and cryptographic algorithm identifiers.

A signed report proves that a key signed a statement. It does not, by itself, prove that the key was protected, measurements were complete, sensors were honest or the platform is free from runtime compromise.

## 4. Key hierarchy, entropy and lifecycle

Conceptual hierarchy:

~~~mermaid
flowchart TD
  E[Entropy source] --> K[Root key derivation / key manager]
  P[Device-unique secret or asymmetric identity] --> K
  K --> B[Boot verification key policy]
  K --> A[Attestation key]
  K --> D[Data-encryption key slots]
  K --> L[Lifecycle and debug authorization]
  D --> X[Inline crypto / memory encryption / accelerator]
~~~

Prefer opaque key handles over exporting raw key material. Use domain separation so a key derived for storage encryption cannot be reused as an attestation key. Bind derivation to purpose, device identity, lifecycle and version context. Separate manufacturing, field, recovery and RMA authority.

Entropy-source requirements include health testing, startup behavior, conditioning and a defined response to failure. A deterministic PRNG seeded from inadequate entropy does not become a true entropy source merely because its output looks random.

### Lifecycle states

A common conceptual lifecycle includes manufacturing/test, development, production, end-of-life and authorized return/repair. Names and transition rules are implementation-defined. Transitions should be monotonic where appropriate, authenticated, auditable and resistant to power interruption.

**What if power fails during lifecycle transition?** Use an atomic/transactional state representation with redundancy or a commit protocol. Never infer that partially programmed OTP means the transition succeeded. Define a safe fail-closed state and a controlled recovery process.

### Zeroization

Zeroization is a system sequence, not just clearing a key register:
- Stop new transactions using the key.
- Drain or abort in-flight crypto operations according to documented semantics.
- Invalidate key slots and derived-key caches.
- Clear plaintext staging buffers, accelerator SRAM and DMA descriptors as required by the threat model.
- Invalidate cache lines or memory ownership before reassignment.
- Confirm completion through trusted status and audit evidence.
- Handle reset/power loss while zeroization is pending.

## 5. Isolation across the SoC

~~~mermaid
flowchart LR
  CPU[CPU / secure monitor] --> N[NoC + policy firewalls]
  GPU[GPU / NPU] --> N
  DMA[PCIe / CXL / media DMA] --> I[IOMMU / stream-ID checks]
  I --> N
  N --> M[Memory controllers]
  N --> C[Crypto / key manager]
  N --> S[Secure SRAM / ROM / OTP]
  N --> U[UCIe / chiplet bridge]
  U --> R[Remote die policy + authenticated endpoint]
~~~

### Bus and memory isolation

A firewall decision may depend on initiator identity, privilege/security attributes, address range, operation type and lifecycle state. The identity must be trustworthy across bridges. If an AXI ID is remapped or discarded at an interconnect boundary, do not assume it remains a security principal.

IOMMU/SMMU protects address translation and DMA reachability, but it is not a replacement for device authentication, stream-ID assignment policy, cache coherency or descriptor validation. A malicious device may still attack the driver, exploit allowed buffers or cause denial of service.

Coherent paths add subtlety: a CPU cache hit may avoid a memory firewall that only observes DRAM transactions. Security policy must cover cacheable aliases, snoop traffic, debug access and ownership transitions. Cache maintenance and memory barriers are correctness tools; they are not cryptographic protection.

### Chiplet trust

For a multi-die system, model each die as a security principal:
- Authenticate die identity and firmware state before enabling privileged traffic.
- Bind link/session keys to peer identity, protocol role and reset epoch.
- Define whether the package substrate, bridge die and service processor are in the trusted computing base.
- Separate link integrity/confidentiality from endpoint authorization.
- Revoke a peer after reset, link retraining, hot replacement or failed attestation.
- Prevent stale transactions from an old session from being accepted after rekey.

A secure UCIe/CXL deployment must respect the actual specification's security features and product implementation. Do not infer that every physical link supports encryption or mutual authentication by default.

## 6. Side channels and fault injection

### Side-channel classes

- **Timing:** secret-dependent branches, memory accesses or arbitration.
- **Power:** data-dependent switching activity and workload correlation.
- **Electromagnetic:** near-field emissions from local activity.
- **Cache/NoC contention:** shared-resource occupancy and latency.
- **Thermal:** slower, lower-bandwidth leakage through temperature and throttling.
- **Acoustic/other physical channels:** platform-dependent and often outside basic SoC validation.

Constant-time software reduces some timing leakage but does not guarantee constant power, EM or microarchitectural behavior. Hardware balancing and masking have area, power, timing and testability costs.

### Fault-injection classes

Voltage/clock/EM/laser/glitch/temperature perturbations may cause instruction skips, corrupted state, reset anomalies or data errors. A fault attack is not the same as a normal random bit error: an attacker may control timing and repeat conditions.

Defenses include redundant computation, control-flow integrity, temporal diversity, sensors, error-detecting codes, safe-state transitions and authenticated recovery. Sensors themselves need coverage analysis and resistance to spoofing or saturation.

### Debug lifecycle

Debug is a privileged access path. Design separate policies for production, development and RMA. Lockdown should be authenticated, lifecycle-aware and fail-safe. Consider JTAG, trace, scan, DMI, mailbox, crash dump, firmware console, boot straps and test-mode muxes. A locked JTAG TAP does not imply that every alternate debug path is closed.

## 7. Configuration/programming model (generic, not a register map)

Define functional groups in the architecture specification:
- Boot policy: trust-anchor selection, image class, version and recovery source.
- Lifecycle: current state, permitted transitions, transition result.
- Key manager: opaque slot allocation, derivation request, purpose/context, completion/error.
- Firewall: initiator class, address region, permissions and lock/commit behavior.
- IOMMU: stream identity, translation context, fault reporting and invalidation.
- Attestation: challenge input, measurement snapshot, report generation and completion.
- Debug auth: challenge/response, authorization scope, timeout and audit.
- Alert/zeroization: alert class, escalation, key invalidation and completion.

These are design groups, not universal register names or offsets. For a real chip, use its TRM/security manual and document reset values, write-once semantics, privilege, atomicity, lock order, error response and access path.

### Safe boot configuration order

1. Keep untrusted initiators isolated.
2. Establish entropy and lifecycle validity.
3. Authenticate and measure firmware.
4. Initialize key manager and protected memory.
5. Configure firewalls and IOMMU contexts.
6. Configure interrupt and error routing.
7. Apply debug lifecycle policy.
8. Release selected masters only after policy commit.
9. Record measurement/configuration evidence.
10. Enter runtime and enable attestation service.

## 8. Clocks, reset, power and recovery

Security state must survive or deliberately reset across power transitions. Separate always-on lifecycle/monotonic state from volatile session state. Define which reset sources clear session keys, invalidate attestation sessions, preserve audit counters and lock debug.

A partial reset is especially dangerous: one die may reset while another retains outstanding transactions. Use a reset epoch or session generation in cross-die transaction context where architecture permits. Quiesce traffic, drain responses, revoke old session state, re-attest and only then re-enable privileged paths.

Power gating can erase volatile keys, but retention RAM may preserve sensitive data. Isolation cells and clamp values must not leak secret-dependent activity or expose stale data. Clock gating must not prevent alert handling, timeout logic or zeroization completion.

## 9. Performance and security calculations

### Signature verification budget

Assume an image is 64 MiB and a measured implementation verifies/authenticates at 80 MiB/s. Approximate data-processing time:
`64 MiB / 80 MiB/s = 0.8 s`

This excludes storage read time, public-key operation, hashing setup, decompression and boot policy. It is an illustrative measured-throughput assumption, not a standard or vendor claim. Benchmark worst-case signed image size and cold-boot conditions.

### Firewall table cost

Assume 32 initiators, 16 regions and 4 permission bits per initiator-region pair:
`32 × 16 × 4 = 2048 bits = 256 bytes`

This is only the permission bitmap. Address comparators, attributes, lock state, replication, ECC and timing dominate actual implementation cost. A centralized firewall minimizes duplicated policy but can become a latency/fanout bottleneck; distributed checks improve locality but create policy-consistency risk.

### Attestation freshness

Assume a verifier uses a uniformly random 128-bit nonce. For one billion independent challenges, birthday-bound collision probability is approximately:
`n(n-1)/(2 × 2^128) ≈ 1.47 × 10^-21`

This only models nonce collision probability. It does not protect against weak entropy, nonce reuse, compromised signing keys or replay if the nonce is not actually bound into the signed report.

### Side-channel averaging

If an attacker averages N independent traces and noise is uncorrelated, standard error ideally falls proportional to `1/√N`. Increasing traces 100× can reduce standard error about 10×. Real traces are correlated and leakage is not necessarily Gaussian; use this as intuition, not a guaranteed attack complexity.

## 10. Architecture alternatives and trade-offs

| Decision | Option A | Option B | Trade-off |
|---|---|---|---|
| Boot anchor | Immutable ROM public-key verifier | Small immutable ROM + authenticated mutable verifier | ROM simplicity vs patchability and larger mutable TCB |
| Isolation | Centralized bus firewall | Distributed endpoint firewalls | Single policy point vs locality and configuration consistency |
| Key access | Export key bytes to clients | Opaque key handles and hardware services | Flexibility vs exposure and auditability |
| Attestation | Static device identity report | Fresh challenge + measured runtime state | Low complexity vs freshness and stronger claims |
| Multi-die trust | Trust package as one boundary | Per-die identity and attestation | Simpler boot vs containment and supply-chain granularity |
| Side-channel defense | Constant-time software | Hardware masking/balancing plus software discipline | Low area vs power/area/test complexity |

No single choice is universally superior. Select against threat model, latency, power, cost, lifecycle and recovery requirements.

## 11. Four non-obvious engineering challenges

### Challenge A — Firewall bypass through a coherent cache hit

**Symptom:** DRAM firewall logs show no denied access, yet a requester observes data from a protected cache line.

**Hypothesis:** Policy is enforced only at the memory controller; a coherent cache or snoop path serves the data without traversing that check.

**Approach:** Place policy at coherent home/point-of-coherency boundaries or prove that every path enforces equivalent permissions. Verify cache aliases, snoops, evictions and DMA ownership transitions.

**Trade-off:** Distributed checks increase area and timing pressure; a central point may not see all hits. Experiment with directed cache-resident protected-line accesses from every initiator and formal path-coverage properties.

### Challenge B — Reset splits a chiplet security session

**Symptom:** Link retrains after one die reset, but delayed packets from the prior session are accepted.

**Approach:** Bind authorization to a reset/session epoch; flush or quarantine outstanding traffic; invalidate session keys; re-attest peer and protocol role before opening protected channels.

**Trade-off:** Longer recovery and state storage versus preventing stale-session acceptance. Inject reset at every transaction phase and replay captured old-epoch traffic in simulation/emulation.

### Challenge C — Authenticated firmware update bricks the device

**Symptom:** New image signature is valid, but a brownout during metadata/counter update leaves neither old nor new image bootable.

**Approach:** Use A/B slots or journaled metadata, commit marker written last, monotonic rollback state updated only after the new image is verified and bootable, plus authenticated recovery.

**Trade-off:** Extra flash capacity and update complexity versus recoverability. Sweep power interruption across every write/erase/commit boundary; prove at least one authenticated boot path remains.

### Challenge D — Security telemetry leaks secrets

**Symptom:** Debug counters or trace timestamps correlate with secret-dependent crypto operations.

**Approach:** Classify telemetry, aggregate or coarsen sensitive counters, restrict trace by lifecycle, rate-limit reads and use access audit. Preserve enough observability for safety/security diagnosis.

**Trade-off:** Reduced debug precision versus lower leakage. Compare attack classifier accuracy with telemetry enabled/disabled and evaluate debug utility for fault triage.

## 12. Failure-signature table

| Symptom | Candidate causes | Discriminating experiment |
|---|---|---|
| Boot verification fails only after update | Wrong image class, version policy, interrupted metadata, stale key revocation | Verify signed manifest, version state and A/B commit record independently |
| Device attestation replays | Nonce not bound to report, stale session key, weak verifier challenge | Repeat report with fresh nonce and inspect signed transcript |
| DMA accesses secure memory | Stream-ID alias, IOMMU bypass, stale translation, bridge drops security attribute | Probe each bridge and inject same IOVA from distinct initiators |
| Debug locked but data still exposed | Trace, scan, mailbox, crash dump or firmware console path | Enumerate all debug/test ingress paths in production lifecycle |
| Key survives unexpected reset | Retention/backup path or reset-domain omission | Reset matrix across POR, warm, watchdog, subsystem and power collapse |
| Side-channel leakage increases at low voltage | Timing changes, regulator noise, clock stretching, throttling | Correlate traces with rail/clock/temperature and operation class |
| Chiplet peer intermittently unauthorized | Identity mismatch, reset epoch race, key derivation context mismatch | Force independent die reset and re-attestation under traffic |
| Recovery image rejected | Recovery key policy, rollback floor, format incompatibility | Validate recovery chain and version policy using controlled test images |

## 13. Pre-silicon verification strategy

### Directed and constrained-random tests

- Valid/invalid signatures, wrong key, wrong image class, malformed manifest and truncated image.
- Old signed image, revoked key, version wrap/boundary and interrupted OTP/lifecycle transition.
- Entropy health failure and key-manager busy/error/timeout behavior.
- Firewall allow/deny for read/write/execute, privilege, secure attribute and every initiator.
- IOMMU invalidation races, ATS/device translation where applicable, DMA reset and stale descriptor tests.
- Attestation nonce replay, report truncation, algorithm mismatch and concurrent challenge handling.
- Debug authorization timeout, partial response, lifecycle transitions and alternate access paths.
- Chiplet reset, link loss, replay, rekey and stale packet injection.
- Power interruption during update, key zeroization and recovery.

### Assertions and formal properties

Examples of properties to adapt to the implementation:
- No untrusted initiator reaches a protected region without an explicit authorization grant.
- A denied transaction produces no side effect at the target.
- Key export is impossible through architectural interfaces.
- Debug unlock requires successful authentication and permitted lifecycle state.
- A session key is invalid after its owning reset epoch changes.
- Firmware handoff occurs only after authentication and policy commit.
- Recovery never boots an image below the enforced security floor.
- Zeroization completion implies no outstanding use of the target key slot.

Formal proof needs assumptions about identity integrity, reset behavior, clock domains and analog sensor trust. Assertions alone cannot prove resistance to physical side channels.

### Coverage model

Cross lifecycle × initiator × address class × operation × privilege × reset type × power state × response. Add fault injection point and recovery outcome. Track unreachable combinations explicitly rather than silently waiving them.

## 14. Post-silicon bring-up and characterization

1. Validate lifecycle/OTP provisioning on controlled engineering samples; maintain irreversible-fuse handling procedures.
2. Confirm ROM trust anchor and signed boot with known-good and intentionally invalid test images.
3. Exercise anti-rollback and recovery with dedicated test keys/images.
4. Verify firewall/IOMMU decisions with CPU, PCIe, CXL, NPU, media and debug initiators.
5. Test warm reset, watchdog, brownout and independent chiplet reset while traffic is active.
6. Validate key invalidation and memory sanitization across power collapse and retention modes.
7. Measure boot latency and secure-service overhead at voltage/temperature corners.
8. Run authorized side-channel/fault-injection assessment against documented attacker capabilities.
9. Verify alert routing, audit persistence and recovery evidence.
10. Record silicon revision, firmware hash, lifecycle state, board, instruments, calibration, environmental conditions and reproducible test scripts.

Never use production secrets or uncontrolled destructive fault experiments on field devices. Maintain an explicit authorization, sample-handling and data-retention plan.

## 15. Practical labs

### Lab 1 — Threat model for an AI SoC
Draw trust boundaries among CPU, NPU, HBM, CXL memory, UCIe chiplets, DMA and debug. List five assets, three adversaries and a mitigation/evidence pair for each.

### Lab 2 — Verified boot and rollback simulator
Build a small state-machine model with ROM key, image signature, security version, A/B slot and recovery. Inject power loss at each state transition. Verify that at least one authenticated boot route remains.

### Lab 3 — Firewall/IOMMU matrix
Create initiator × region × operation test vectors. Include cacheable aliases, coherent accesses and DMA. Demonstrate that a denied access has no side effect.

### Lab 4 — Attestation freshness
Implement a nonce-bound signed report model. Test replay, stale measurements, key rotation and unsupported algorithm identifiers.

### Lab 5 — Chiplet reset epoch
Model two dies with session key and transaction IDs. Reset one die with outstanding requests. Verify stale traffic cannot be accepted after re-attestation.

### Lab 6 — Side-channel measurement discipline
Use a public test workload and synthetic/no-secret data to compare timing or power distributions across operating conditions. Document noise sources, sample count and limitations. Do not treat absence of visible correlation as proof of no leakage.

## 16. Interview questions with answer checkpoints

1. **Verified boot vs measured boot?**  
   Verified boot enforces authorization before execution; measured boot records what executed. Both can be used together.

2. **Why is signature verification insufficient for anti-rollback?**  
   An old image can have a valid signature. A protected version/freshness policy is required.

3. **What does attestation prove?**  
   It proves a trusted key signed claims bound to a challenge; confidence depends on key protection, measurement completeness and verifier policy.

4. **Why use opaque key handles?**  
   They prevent clients from reading raw keys and centralize usage policy/audit, at the cost of service latency and dependency.

5. **Why isn't an IOMMU enough?**  
   It controls translation/reachability but not device identity, driver vulnerabilities, coherency correctness or all cache/snoop paths.

6. **How can a coherent cache bypass a DRAM firewall?**  
   A cache hit may be served before reaching DRAM. Policy must be enforced at the relevant coherent point of access.

7. **What is a reset epoch?**  
   A generation identifier that distinguishes transactions/session state before and after reset; stale traffic is rejected.

8. **Why is constant-time code not sufficient?**  
   Power, EM, contention, cache and analog behavior may still depend on secret data.

9. **What is a fault-injection countermeasure trade-off?**  
   Redundancy and sensors improve detection but add area/power, latency and potential false positives.

10. **Why must recovery firmware be authenticated?**  
    Otherwise recovery becomes an attacker-controlled downgrade or persistence path.

11. **What makes chiplet trust harder?**  
    More vendors, firmware, dies, links, reset domains and manufacturing stages expand the trust and supply-chain boundary.

12. **How should debug be handled in production?**  
    Authenticated, lifecycle-aware, least-privilege and auditable; include trace, scan, mailboxes and alternate debug routes.

13. **What if power fails during OTP programming?**  
    Use a documented atomic/monotonic transition protocol, redundant encoding and safe recovery; never guess the resulting state.

14. **How do you validate zeroization?**  
    Exercise every reset/power path, inspect all key-bearing storage and caches, verify completion evidence, and test that subsequent operations cannot use prior keys.

15. **How do you scope a security claim?**  
    State attacker capabilities, assets, boundary, implementation revision, test method, coverage and residual risk.

## 17. Design-review checklist

- [ ] Threat model identifies assets, adversaries, entry points and assumptions.
- [ ] Immutable root and all mutable boot stages are documented.
- [ ] Verified boot, measured boot, rollback and recovery semantics are distinct.
- [ ] Key hierarchy, entropy, lifecycle and zeroization are specified.
- [ ] Every CPU, DMA, accelerator, debug and chiplet path has an identity and policy.
- [ ] Coherent cache/snoop paths enforce the intended security boundary.
- [ ] Reset/power transitions revoke stale sessions and preserve required monotonic state.
- [ ] Attestation includes freshness and explicit claims.
- [ ] Side-channel and fault-injection claims state evaluated capabilities.
- [ ] Debug, trace, scan, manufacturing and RMA lifecycle are covered.
- [ ] Formal, simulation, emulation and silicon evidence are traceable.
- [ ] Recovery and failure containment are tested under interrupted initialization.

## 18. Authoritative references and source discipline

1. **NIST SP 800-193, Platform Firmware Resiliency Guidelines**, published 4 May 2018. Protection, detection and recovery model for platform firmware.  
   https://csrc.nist.gov/pubs/sp/800/193/final
2. **Arm Learn the Architecture — Realm Management Extension Guide**, public version history includes 23 June 2021 initial release, 2 October 2024 extensions update and 26 September 2025 update. RME/CCA architecture overview and documented extensions.  
   https://support.arm.com/documentation/den0126/latest/
3. **Linux kernel documentation — Arm Confidential Compute Architecture**, describes Linux integration and Normal/Secure/Root/Realm world model.  
   https://www.kernel.org/doc/html/latest/arch/arm64/arm-cca.html
4. **OpenTitan Secure Boot**, public implementation example covering OTP-backed creator key slots, key states and boot verification. OpenTitan-specific, not a universal register model.  
   https://opentitan.org/book/doc/security/specs/secure_boot/
5. **NIST SP 800-193 PDF**, roots of trust and protection/detection/recovery discussion.  
   https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-193.pdf

Standards and architecture manuals evolve. Check the revision implemented by the target silicon. Public guides do not expose every licensed specification detail; this lesson uses original explanations and public summaries rather than reproducing restricted tables or diagrams.

---

**Session 46 takeaway:** Trust is not a boot-ROM feature. It is an end-to-end contract spanning reset, firmware, key management, coherent fabrics, DMA, chiplets, accelerators, debug, update and recovery. A security claim is only as strong as its least-verified boundary.
