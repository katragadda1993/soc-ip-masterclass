# Lesson 31 — SoC Security Architecture: Root of Trust, Secure Boot, Cryptographic Engines, Isolation and Silicon Validation

**Curriculum:** SoC IP Masterclass, Basics to Silicon Engineering  
**Duration:** 60 minutes  
**Level:** Intermediate → advanced SoC integration and post-silicon validation  
**Perspective:** Hardware architecture, protocol/register contracts, RTL verification and defensive silicon validation

> **Scope and source discipline.** This lesson teaches defensive platform-security engineering. It does not provide instructions for bypassing protections, extracting secrets or attacking deployed devices. Normative cryptographic standards, platform recommendations and reference-implementation details are explicitly distinguished. A real product's threat model, algorithms, key sizes, lifecycle policy and certification target must be set by its security architect and applicable standards.

## Learning outcomes

By the end, you should be able to:

1. Draw a hardware Root of Trust (RoT) and explain what must be immutable, isolated and measurable.
2. Trace a secure-boot chain from reset ROM to an authenticated operating-system image.
3. Distinguish signature verification, hashing, encryption, key derivation, attestation and measured boot.
4. Explain the roles of ROM, OTP/eFuse, key manager, lifecycle controller, secure SRAM, crypto accelerators and debug authentication.
5. Design the security attributes and access-control points around AXI/NoC, DMA, memory, peripherals and debug.
6. Define register programming and reset/zeroization requirements without exposing key material to normal software.
7. Build a pre-silicon verification plan and a post-silicon security-validation matrix.

## 60-minute lesson plan

| Time | Topic |
|---:|---|
| 0–7 min | History, threat model and security properties |
| 7–15 min | RoT, boot ROM and chain of trust |
| 15–25 min | Cryptographic primitives, key hierarchy and OTP |
| 25–35 min | Isolation, firewalls, DMA and TrustZone/TEE |
| 35–43 min | Lifecycle, rollback, update and debug policy |
| 43–53 min | RTL verification, fault handling and silicon validation |
| 53–60 min | Worked example, calculations and review questions |

---

## 1. Why SoC security became a hardware architecture problem

A modern SoC executes code before the operating system is running. Boot ROM, first-stage firmware, storage controllers, DMA engines, debug logic, lifecycle state and key storage are all security-relevant. If the first code that runs can be replaced or if a DMA-capable peripheral can read protected memory, software-only checks later in the boot process cannot restore the original trust assumption.

### Historical backstory

- **1970s–1990s — software and physical protection foundations.** Systems relied on passwords, privilege rings, memory protection and physical control of devices. Embedded products often had limited update paths, making immutable firmware and manufacturing provisioning important.
- **2000 — AES competition selection.** NIST selected Rijndael in 2000 as the Advanced Encryption Standard (AES); FIPS 197 was published on 26 November 2001. AES is a symmetric block cipher, not a digital-signature algorithm.
- **2004-era Arm TrustZone adoption.** Arm's TrustZone architecture provided hardware-supported Secure and Normal world separation. It is an infrastructure for building a security model, not a complete security solution by itself.
- **2011 onward — UEFI Secure Boot ecosystem.** Platform firmware increasingly used authenticated image loading and signature databases, allowing firmware vendors, OS vendors and platform owners to establish an interoperable trust policy.
- **4 May 2018 — NIST SP 800-193.** NIST published platform firmware resiliency guidance organized around protecting firmware against unauthorized change, detecting changes and recovering securely.
- **2024 — post-quantum standards.** NIST published FIPS 203 (ML-KEM), FIPS 204 (ML-DSA) and FIPS 205 (SLH-DSA) on 13 August 2024. Their existence matters to long-lived device planning; it does not mean every SoC should immediately replace its deployed signature scheme.

**Design rationale (documented versus interpretation):** Public standards document goals and interfaces, not confidential internal chip-company design meetings. A reasonable architectural interpretation is that hardware RoT, isolation and lifecycle controls became more important as devices became network-connected, updateable, remotely managed and deployed for many years. Do not present that interpretation as a quotation from a vendor.

References: NIST [FIPS 197](https://csrc.nist.gov/pubs/fips/197/final), [SP 800-193](https://csrc.nist.gov/pubs/sp/800/193/final), Arm [TrustZone hardware architecture](https://support.arm.com/documentation/PRD29-GENC-009492/latest/TrustZone-Hardware-Architecture/Overview), UEFI [specifications](https://uefi.org/specifications), and NIST [post-quantum cryptography standards](https://csrc.nist.gov/projects/post-quantum-cryptography).

## 2. Security properties and threat model

Security design starts by stating assets, adversaries, interfaces and acceptable failure behavior.

| Property | Meaning | SoC example |
|---|---|---|
| Confidentiality | Unauthorized agents cannot learn secret data | Root key cannot be read over APB |
| Integrity | Unauthorized modification is prevented or detected | Signed boot image verified before execution |
| Authenticity | Identity or origin is verified | Firmware signature chains to an enrolled trust anchor |
| Availability | Required services remain usable | Secure recovery path after interrupted update |
| Freshness | Old but valid content is rejected when policy requires | Monotonic anti-rollback version |
| Isolation | One domain cannot access another domain's assets | Non-secure DMA cannot read secure SRAM |
| Auditability | Security-relevant state/events can be reviewed | Boot measurement and lifecycle status |

Threat-model examples include malicious or compromised firmware, a compromised normal-world OS, untrusted DMA-capable devices, incorrect manufacturing provisioning, accidental debug unlock, fault conditions, physical access and supply-chain substitution. Side-channel and fault-injection resistance require a product-specific evaluation; a cryptographic accelerator alone does not provide it.

### Security boundary map

Identify all paths that cross the boundary:
- CPU instruction and data accesses.
- AXI/AHB/NoC transactions and bridge metadata.
- DMA read/write requests and IOMMU translation.
- Debug, trace, scan and test access.
- Boot media and firmware update paths.
- Interrupts, mailbox messages and shared-memory buffers.
- Clock, reset, power and lifecycle control signals.

A design is only as strong as its weakest boundary. A CPU's secure execution state is insufficient if an untrusted bus master can issue transactions that bypass the memory firewall.

## 3. Root of Trust architecture

A hardware Root of Trust is a small set of hardware and immutable or tightly controlled code that establishes initial trust. It commonly contains:
- Immutable Boot ROM and ROM integrity protection.
- OTP/eFuse or another protected provisioning store.
- Hardware cryptographic engine(s).
- Key manager or hardware key ladder.
- Lifecycle controller.
- Secure boot policy and measurement logic.
- Access-control/firewall configuration.
- Alert and reset handling.
- Authenticated debug policy.

### Reference block diagram

```mermaid
flowchart TD
  POR[Power-on reset] --> ROM[Immutable Boot ROM]
  FUSE[OTP / eFuse provisioning] --> ROM
  FUSE --> KM[Key manager / KDF]
  ROM --> HASH[Hash engine]
  ROM --> SIG[Signature verification engine]
  HASH --> SIG
  SIG --> DEC{Image authenticated?}
  DEC -->|No| REC[Restricted recovery / fail closed]
  DEC -->|Yes| MEAS[Boot measurement log]
  MEAS --> NEXT[Authenticate next boot stage]
  NEXT --> FW[Trusted firmware]
  LC[Lifecycle controller] --> ROM
  LC --> KM
  LC --> DBG[Debug authentication]
  FW --> TZ[Secure / Normal world partition]
  TZ --> FWALL[Interconnect firewalls and memory attribution]
  FWALL --> DMA[DMA and peripheral access control]
```

The diagram is a generic teaching architecture, not a claim that all commercial SoCs use this exact topology. Some products have ROM extension stages, external secure elements, discrete TPMs, a secure enclave, or a dedicated security island.

### Trust-anchor design questions

1. Where is the first verification key or its hash stored?
2. Can ordinary software read the secret provisioning material?
3. Is the immutable boot code itself protected against modification and fault?
4. How are key revocation and key rotation represented?
5. What happens if OTP provisioning is blank, inconsistent or partially programmed?
6. Can a manufacturing/test lifecycle accidentally ship with debug enabled?
7. How does secure recovery authenticate the recovery image?

**Important distinction:** A public verification key is not secret. The integrity and authorization of the public key (or its hash) are critical. Private signing keys should normally remain off-device in a controlled signing environment. Device-unique symmetric secrets, if used, should be derived or used inside a hardware boundary that does not expose them to software.

## 4. Secure boot: chain of trust

Secure boot verifies each stage before transferring control to it. Each stage is authorized by a trust anchor established by the previous trusted stage.

### Generic sequence

1. Reset vector enters immutable ROM.
2. ROM samples lifecycle and boot-source policy.
3. ROM validates its required configuration and reads authenticated trust-anchor metadata.
4. ROM locates the next-stage image and its manifest.
5. ROM validates manifest bounds, version, target, load address and permitted attributes.
6. ROM hashes the exact authenticated byte range.
7. Signature verification checks the digest against an authorized public key.
8. Policy checks key status, image version, lifecycle and rollback counter.
9. Only after all required checks pass does ROM transfer execution.
10. The next stage repeats authentication for the following stage.

```mermaid
sequenceDiagram
  participant R as Reset / ROM
  participant O as OTP / Key store
  participant C as Crypto engine
  participant M as Boot media
  participant S as Next stage
  R->>O: Read public-key hashes, lifecycle and policy
  R->>M: Read bounded image and manifest
  R->>R: Validate lengths, offsets and target
  R->>C: Hash authenticated image bytes
  C-->>R: Digest
  R->>C: Verify manifest signature using authorized public key
  C-->>R: PASS / FAIL
  R->>O: Check revocation and monotonic version policy
  alt All checks pass
    R->>S: Transfer control with authenticated parameters
  else Any check fails
    R->>R: Record cause, restrict access, enter recovery/fail-closed path
  end
```

### Signature verification is not encryption

- **Hash:** maps a message to a fixed-length digest; by itself it does not authenticate the sender.
- **Digital signature:** provides authenticity/integrity under a public-key trust model. Verify with a public key; sign with the corresponding private key.
- **Encryption:** protects confidentiality; it does not automatically authenticate firmware.
- **MAC:** integrity/authentication using a shared secret.
- **KDF:** derives purpose-specific keys from key material and context.
- **Attestation:** makes a verifiable statement about device identity or measured state.
- **Measured boot:** records measurements; by itself it need not block execution of untrusted code.
- **Secure boot:** enforces an authorization policy before execution.

A signed image can be plaintext and still have authenticity/integrity. If confidentiality is also required, use an authenticated encryption construction and a well-defined key lifecycle.

### Manifest fields

A signed image manifest may contain:
- Magic and format version.
- Image type and hardware compatibility identifier.
- Image length and load/entry addresses.
- Hash algorithm and digest.
- Signature algorithm and signature.
- Signing-key identifier.
- Security version / rollback index.
- Dependencies and minimum bootloader version.
- Flags controlling debug, recovery or execution policy.

The exact wire format is product-specific. Parse it defensively: validate every length and offset before pointer arithmetic, reject integer overflow, reject overlapping regions unless explicitly allowed, and authenticate all policy-critical fields.

## 5. Cryptographic engine architecture

A typical accelerator has a bus/register interface, command/control logic, key input path, data input/output FIFOs, datapath, status/error logic, interrupt generation and a protected key interface.

```mermaid
flowchart LR
  CPU[Secure firmware] --> REG[APB / AXI-Lite registers]
  REG --> CMD[Command FSM]
  MEM[Secure SRAM / DMA] --> IN[Input FIFO]
  IN --> CORE[Crypto datapath]
  KEY[Key manager] --> CORE
  CMD --> CORE
  CORE --> OUT[Output FIFO]
  OUT --> MEM
  CORE --> STATUS[Status / error / alert]
  STATUS --> IRQ[Secure interrupt]
```

### Common algorithm families

| Function | Common standards/examples | Purpose |
|---|---|---|
| Symmetric block cipher | AES (FIPS 197) | Bulk encryption/decryption |
| Authenticated encryption | AES-GCM, ChaCha20-Poly1305 (where supported) | Confidentiality plus integrity |
| Hash | SHA-2 (FIPS 180-4), SHA-3 (FIPS 202) | Digest and measurement |
| Public-key signature | RSA, ECDSA; newer ML-DSA | Firmware authorization |
| Key agreement | ECDH; newer ML-KEM | Establish shared secret |
| KDF | HKDF (RFC 5869), SP 800-108 family | Derive domain-separated keys |
| Randomness | Approved DRBGs and entropy sources | Nonces, keys and challenges |

Do not assume every algorithm is appropriate for every use. Follow the product's current cryptographic policy, security certification requirements, key sizes, protocol profile and deprecation guidance.

### Register model (illustrative, not normative)

| Register group | Example fields | Security rule |
|---|---|---|
| CTRL | START, MODE, KEYSEL | Only authorized secure caller may launch |
| STATUS | BUSY, DONE, ERROR | Clear semantics; avoid ambiguous W1C behavior |
| INPUT | FIFO/data port | Validate length and backpressure |
| OUTPUT | FIFO/data port | Restrict reads to authorized domain |
| KEYSEL | Opaque key slot ID | Never expose raw key bits |
| IV/NONCE | Mode-specific nonce | Enforce uniqueness policy where required |
| LENGTH | Byte/block count | Reject overflow and illegal lengths |
| IRQ_ENABLE/STATUS | Completion/error | Secure routing and documented clear |
| ALERT | Fatal misuse/zeroization | Sticky, auditable and fail-safe |

### Safe programming sequence

1. Confirm lifecycle permits the requested operation.
2. Check engine idle and previous error state.
3. Select an authorized opaque key slot.
4. Configure mode, nonce/IV and exact input/output lengths.
5. Validate buffer ownership, alignment and security attributes.
6. Populate input data or securely configure DMA.
7. Apply required memory barriers and cache maintenance.
8. Set START only after all inputs are stable.
9. Wait by secure interrupt or bounded timeout.
10. Check DONE and all error/status bits.
11. Consume output only after successful completion.
12. Clear transient state and release buffers; zeroize temporary key/state material as policy requires.

A hardware API must prevent a caller from selecting arbitrary key slots or reading key registers simply by changing a software-controlled address.

## 6. Key hierarchy, OTP/eFuse and lifecycle

A common model is a hierarchy rather than a single global key.

```text
Manufacturing-provisioned root secret (protected)
                 |
        Hardware key derivation
                 |
       +---------+----------+
       |         |          |
    Boot key   Storage key  Attestation key
       |         |          |
   Image policy  Data       Device identity
```

A KDF should include domain-separation context (purpose, device identity, lifecycle, version or protocol) so a key derived for one function cannot be accidentally reused in another. Exact derivation design belongs to the security architecture and approved cryptographic profile.

### OTP/eFuse design concerns

- One-time programming behavior and read margins.
- Redundant encoding or ECC for critical policy bits.
- Lock bits and irreversible lifecycle transitions.
- Power-fail behavior during programming.
- Provisioning audit and manufacturing station authorization.
- Test-mode restrictions and RMA policy.
- Safe behavior for blank, corrupted or partially programmed fields.

### Lifecycle state machine

A teaching example:

```mermaid
stateDiagram-v2
  [*] --> TEST
  TEST --> DEV: authorized personalization
  DEV --> PROD: production lock and provisioning checks
  PROD --> RMA: authenticated service transition
  RMA --> PROD: controlled return-to-service
```

Actual lifecycle state names and transition rules vary. Transitions may be irreversible and should be authenticated, logged and verified against manufacturing policy. Never assume a generic state machine is a normative standard.

## 7. Isolation: TrustZone, firewalls and DMA

Security must travel with transactions. A bus fabric may carry attributes such as Secure/Non-secure, privilege, transaction ID, source ID, VMID or implementation-specific domain tags. Every bridge must preserve or deliberately transform attributes according to an approved rule.

### Example access-control matrix

| Initiator | Secure ROM | Secure SRAM | Normal DDR | Crypto key interface |
|---|---:|---:|---:|---:|
| Secure CPU | R/X | R/W | Policy | Opaque commands |
| Normal CPU | Deny | Deny | R/W | Deny |
| Untrusted DMA | Deny | Deny | Assigned buffers | Deny |
| Secure DMA channel | Policy | Policy | Policy | No raw-key read |
| Debug | Lifecycle policy | Lifecycle policy | Lifecycle policy | Never raw secret |

R = read, W = write, X = execute. This is a teaching example; real access depends on the transaction attributes, address range, privilege and lifecycle state.

### Firewall placement

Consider enforcement at:
- CPU/MMU/MPU boundary.
- AXI/NoC ingress for each master.
- DMA channel and descriptor fetch path.
- Memory controller and SRAM controller.
- Peripheral bridge and debug/test access path.
- Interrupt routing and mailbox interfaces.

**Classic integration bug:** CPU data accesses are protected by a TrustZone-aware interconnect, but a DMA master reaches DDR through a path whose security attribute is tied off as Non-secure or whose source identity is not checked. The CPU's page tables do not automatically constrain a separate DMA master.

### TrustZone versus TEE

TrustZone is a hardware architecture for partitioning resources into Secure and Normal states. A Trusted Execution Environment is a broader hardware/software execution environment with authenticated code, isolation and APIs. GlobalPlatform's TEE architecture describes how a TEE coexists with a rich execution environment. Neither label alone proves that all peripherals, DMA, debug and shared buffers are correctly isolated.

## 8. Anti-rollback, authenticated update and recovery

Signature verification alone accepts an older image if it is still correctly signed. Anti-rollback adds freshness policy.

A generic version check is:

[
V_{image} ge V_{minimum_allowed}
]

The minimum version may be held in monotonic OTP, a protected secure counter, a rollback index in authenticated storage, or a hardware-backed trusted state. Each choice has endurance, atomicity and recovery trade-offs.

### Update state machine (conceptual)

1. Receive candidate image into an inactive slot.
2. Validate bounds and authenticate image/manifest.
3. Check compatibility and rollback policy.
4. Mark candidate as pending using an atomic or recoverable metadata update.
5. Boot candidate in a controlled trial state.
6. Confirm health using an authenticated success path.
7. Commit the new active version and advance rollback state.
8. If interrupted or unhealthy, recover only to an authorized image.

Do not advance an irreversible rollback counter before the recovery policy can guarantee that at least one authorized bootable image remains. Power-loss injection at every update boundary is a required test.

NIST SP 800-193 frames platform resiliency as **protect, detect and recover**. That is a useful way to structure update and recovery requirements.

## 9. Debug, trace, scan and test security

Debug is a privileged interface. JTAG/SWD, trace funnels, scan chains, memory test ports, boot straps and manufacturing test modes can expose internal state or alter execution.

A secure debug architecture may include:
- Lifecycle-dependent debug policy.
- Authenticated unlock with scoped permissions.
- Challenge-response or certificate-based authorization.
- Debug disable/lock after production transition.
- Separate invasive debug, non-invasive trace and test permissions.
- Audit/event reporting.
- Secret-aware trace filtering and scan protection.
- Time-limited or session-scoped unlock.
- RMA-specific recovery procedures.

A critical rule: a debug lock must be enforced in hardware at every relevant access path, not only in a debugger application or bootloader.

## 10. Clocks, reset, power and zeroization

Security blocks have special reset and power requirements:
- Root-key storage must not be reset into a readable default.
- Reset sequencing must not create a transient access-control bypass.
- Firewall policy should be secure before untrusted masters are released.
- Clock gating must not interrupt an in-flight crypto operation in an undefined state.
- Brownout and watchdog resets must leave lifecycle and monotonic state coherent.
- Power collapse must clear volatile keys and intermediate state as required.
- Retention SRAM must have an explicit trust and integrity policy.
- Zeroization must be observable through status/alert behavior without revealing secret data.

### Security reset sequence (illustrative)

1. Hold non-secure bus masters in reset or isolation.
2. Establish secure clock and reset for the RoT.
3. Validate lifecycle and provisioning state.
4. Configure and lock critical firewalls.
5. Initialize entropy/crypto/key-manager services.
6. Authenticate the next boot stage.
7. Release only the authorized masters and domains.

The order is product-specific; verify it against the actual reset tree, power domains and interconnect topology.

## 11. Pre-silicon verification plan

### Core properties

- No unauthenticated image reaches its entry point.
- Signature failure always takes the documented fail-closed path.
- Normal-world accesses cannot read/write secure memory or key registers.
- DMA cannot bypass the configured security policy.
- Key material is never returned on a software-readable bus.
- Lifecycle transitions reject unauthorized or illegal transitions.
- Reset during crypto or update cannot leave a permissive state.
- Rollback policy rejects versions below the protected minimum.
- Debug permissions match lifecycle and authorization state.
- Error and alert paths remain functional when clocks/power are transitioning.

### Example SystemVerilog Assertions (illustrative)

```systemverilog
// A rejected image must never cause the boot handoff.
property no_handoff_on_auth_fail;
  @(posedge clk) disable iff (!rst_n)
    auth_fail |-> !boot_handoff;
endproperty
assert property (no_handoff_on_auth_fail);

// A non-secure request must not be granted access to secure SRAM.
property deny_nonsecure_secure_sram;
  @(posedge clk) disable iff (!rst_n)
    (req_valid && req_nonsecure && addr_is_secure_sram)
      |-> !req_grant;
endproperty
assert property (deny_nonsecure_secure_sram);

// A locked key interface must not return key material.
property key_data_hidden_when_locked;
  @(posedge clk) disable iff (!rst_n)
    key_if_locked |-> (key_read_data == '0);
endproperty
assert property (key_data_hidden_when_locked);
```

These are conceptual examples; adapt signal semantics, reset behavior, latency and assertion sampling to the real design. A bus protocol may have a registered response, so a same-cycle assertion may be incorrect.

### Test matrix

| Area | Directed/random test | Fault injection / coverage |
|---|---|---|
| Boot parser | Valid/invalid manifest, lengths, offsets | Integer overflow, truncation, overlap |
| Signature | Valid, wrong key, corrupted digest | Bit flips in every authenticated region |
| Rollback | Current, newer and older versions | Power loss around counter update |
| Firewall | All initiators × all regions | Attribute drop across each bridge |
| DMA | Legal/illegal descriptors | Boundary crossing, descriptor tamper |
| Key manager | Legal slots and purposes | Illegal slot, reset during operation |
| OTP | Blank/provisioned/revoked | ECC error, partial provisioning model |
| Lifecycle | Legal and illegal transitions | Reset and power interruption |
| Debug | Allowed and denied policy | Unauthorized unlock and stale session |
| Zeroization | Normal completion and error | Reset, timeout, tamper alert |

Use formal verification for access-control invariants and state-machine reachability. Use UVM or equivalent simulation for end-to-end boot flows and fault injection. Use emulation/FPGA for realistic boot software and peripheral integration, while remembering that analog side-channel and physical fault behavior cannot be fully validated in ordinary RTL simulation.

## 12. Post-silicon bring-up and validation

### Staged plan

**Stage A — manufacturing/lifecycle sanity**
- Read non-secret lifecycle and provisioning status.
- Confirm expected test/production state.
- Confirm debug policy and boot-source straps.
- Check OTP ECC/status without exposing secret words.

**Stage B — ROM and crypto**
- Confirm reset vector and ROM integrity status.
- Run approved known-answer tests for hash/AES/signature engines.
- Validate entropy health tests and error handling.
- Verify protected key-slot selection through opaque operations.

**Stage C — secure boot**
- Boot a correctly signed test image.
- Reject an image with a modified payload.
- Reject an image signed by an untrusted key.
- Verify rollback rejection and recovery behavior.
- Confirm no handoff occurs on authentication failure.

**Stage D — isolation**
- Exercise secure and non-secure CPU accesses.
- Exercise each DMA master against secure and non-secure ranges.
- Verify firewall violation reporting and interrupt routing.
- Confirm bridges preserve security attributes.

**Stage E — debug and lifecycle**
- Validate debug behavior for each authorized lifecycle state.
- Confirm locked debug cannot read protected memories.
- Validate RMA/service flow only with approved credentials and procedures.

### Failure-signature table

| Symptom | Likely area | First checks |
|---|---|---|
| Boot ROM never reaches image verification | Reset/ROM/clock | Reset cause, ROM integrity, clock ready |
| Correct image rejected | Manifest/crypto/policy | Exact signed range, key ID, algorithm profile, version |
| Image verifies but crashes after handoff | Load/entry contract | Address bounds, alignment, memory attributes, cache state |
| DMA reads secure data | Firewall/interconnect | All ingress paths, source identity, attribute propagation |
| Crypto engine hangs | Clock/reset/FIFO | Busy state, clock gate, FIFO backpressure, timeout |
| Key slot unexpectedly unavailable | Lifecycle/provisioning | Slot state, policy, key-manager state |
| Debug remains open in production | Lifecycle/debug | Hardware lock points, reset defaults, test bypasses |
| Update bricks after power loss | Atomic metadata/recovery | Commit ordering, rollback counter timing, fallback image |

### Characterization matrix

| Dimension | Sweep | Record |
|---|---|---|
| Voltage | Min/nominal/max qualified rails | Crypto errors, boot success, timing |
| Temperature | Qualified cold/room/hot points | Boot time, crypto latency, error rate |
| Clock | Supported frequencies/OPPs | Throughput, timeout margin, jitter sensitivity |
| Reset | POR, watchdog, software, brownout | Lifecycle retention, zeroization, recovery |
| Power | Idle, active, collapse/wake | Key clearing, isolation and wake sequence |
| Firmware | Valid, revoked, old, corrupted | Exact failure reason and recovery |
| Bus stress | CPU + DMA + peripherals | Isolation, latency, starvation and deadlock |

Do not use real production private keys or secrets in lab debug. Use dedicated test provisioning and a documented test-key lifecycle.

## 13. Worked example: authenticated boot image

Assume a hypothetical boot image:
- Payload: 2 MiB.
- Hash: SHA-256 (32-byte digest).
- Signature: a platform-approved public-key signature scheme.
- Image security version: 12.
- Protected minimum allowed version: 10.
- ROM trusts a public-key hash provisioned during manufacturing.

The ROM reads the manifest and image, validates that the payload length is within the allowed boot partition, hashes exactly the authenticated bytes, verifies the signature and checks the version. Since 12 ≥ 10, the image passes the version condition. The ROM then validates the entry address and transfers control.

If a single authenticated payload bit changes, the computed digest changes with overwhelming probability; signature verification should fail. If the image is correctly signed but has version 9, signature verification may pass while rollback policy rejects it. These are two independent checks.

### Throughput calculation

For a 2 MiB image and a hash engine sustaining 200 MiB/s:

[
T_{hash} = rac{2 	ext{MiB}}{200 	ext{MiB/s}} = 0.01 	ext{s} = 10 	ext{ms}
]

If the boot storage read rate is 80 MiB/s:

[
T_{read} = rac{2}{80} = 25 	ext{ms}
]

Ignoring setup and signature-verification latency, the lower-bound sequential time is approximately 35 ms. If hashing can be pipelined with storage reads, the idealized bound approaches the slower stage (25 ms), but only if the data path, buffering and verification interface support streaming without weakening the authenticated-range checks.

## 14. Register and integration checklist

For each security IP, obtain the actual programming guide and complete this table before driver development:

| Contract | Questions |
|---|---|
| Address map | Which bus, security attribute and privilege are required? |
| Reset values | Are lock bits safe immediately after reset? |
| Clock | Which clock is required; can it be gated while busy? |
| Reset | Is reset synchronous/asynchronous; what state is retained? |
| Power | What is lost during collapse; what must be zeroized? |
| DMA | Who owns descriptors and buffers; how are attributes checked? |
| Interrupt | Secure target, clear semantics, timeout and fatal alerts? |
| Errors | Which are recoverable; which force reset or lifecycle action? |
| Key interface | Opaque slot or raw key; who may select and use it? |
| Debug | Which lifecycle states permit which debug capabilities? |
| Software | ROM, secure monitor, TEE, kernel or userspace ownership? |

Never invent register offsets or reset values. Those are implementation-specific and must come from the exact SoC reference manual.

## 15. Hands-on labs

1. **Secure-boot manifest parser:** Write a host-side parser that validates lengths, offsets, address ranges, image type and version before handing data to a cryptographic library. Include malformed-input tests.
2. **Chain-of-trust model:** Draw a three-stage boot chain. Identify each verifier, trust anchor, signed region and failure action.
3. **AXI firewall testbench:** Create a simple initiator/target model and verify secure/non-secure access decisions for multiple address windows and masters.
4. **Rollback state model:** Model candidate image, active image and protected minimum version. Inject reset at every update transition.
5. **Crypto accelerator register model:** Build a synthesizable or behavioral command FSM with opaque key-slot selection, busy/done/error and zeroization behavior. Do not implement home-grown cryptography.
6. **Security validation plan:** Write test cases for DMA isolation, debug lifecycle, key access, reset and power-loss recovery.

## 16. Interview questions

1. What is a hardware Root of Trust?
2. Why should the first boot stage be immutable?
3. Why is hashing alone not secure boot?
4. What is the difference between secure boot and measured boot?
5. Why is a public key not required to be secret?
6. Where should a firmware signing private key normally live?
7. What is the difference between AES and ECDSA?
8. Why use a KDF instead of reusing one root key everywhere?
9. What is domain separation?
10. What is anti-rollback and why does a valid signature not prevent rollback?
11. What happens if the rollback counter is advanced before a new image is recoverable?
12. What is the purpose of OTP/eFuse lifecycle bits?
13. Why must DMA be included in the security threat model?
14. How can an AXI bridge accidentally weaken a security attribute?
15. What is the difference between TrustZone and a TEE?
16. Why must debug policy be enforced in hardware?
17. What should happen to volatile key state on reset or power collapse?
18. Which security properties are suitable for formal verification?
19. Why are side-channel properties difficult to prove using RTL simulation?
20. How would you debug a validly signed image that still fails boot?

## 17. Review checklist

- [ ] Trust anchors and provisioning are defined.
- [ ] Boot stages authenticate the next stage before handoff.
- [ ] All manifest bounds and integer operations are checked.
- [ ] Signature, hash, encryption and KDF roles are distinct.
- [ ] Key material is opaque to unauthorized software.
- [ ] Rollback policy is protected and power-fail safe.
- [ ] Every CPU, DMA, debug and peripheral path is covered by access control.
- [ ] Security attributes survive bridges and interconnect conversion.
- [ ] Reset/power transitions cannot open a transient access window.
- [ ] Debug and test permissions match lifecycle.
- [ ] Failure paths are fail-closed and recoverable where designed.
- [ ] Pre-silicon and post-silicon plans include fault and boundary cases.

## 18. Authoritative references

### Standards and government guidance

- [NIST FIPS 197 — Advanced Encryption Standard](https://csrc.nist.gov/pubs/fips/197/final) — AES, originally 26 Nov 2001; editorial update 9 May 2023 with no algorithmic change.
- [NIST SP 800-193 — Platform Firmware Resiliency Guidelines](https://csrc.nist.gov/pubs/sp/800/193/final) — published 4 May 2018; protect, detect and recover.
- [NIST FIPS 180-4 — Secure Hash Standard](https://csrc.nist.gov/pubs/fips/180-4/upd1/final) — SHA family.
- [NIST FIPS 202 — SHA-3 Standard](https://csrc.nist.gov/pubs/fips/202/final) — SHA-3 and SHAKE.
- [NIST Post-Quantum Cryptography](https://csrc.nist.gov/projects/post-quantum-cryptography) — FIPS 203/204/205 publications and transition material.
- [UEFI specifications](https://uefi.org/specifications) — authenticated variables and Secure Boot architecture.

### Architecture and implementation references

- [Arm TrustZone hardware architecture](https://support.arm.com/documentation/PRD29-GENC-009492/latest/TrustZone-Hardware-Architecture/Overview) — Secure/Normal world infrastructure.
- [GlobalPlatform TEE System Architecture v1.3](https://globalplatform.org/wp-content/uploads/2022/05/GPD_SPE_009-GPD_TEE_SystemArchitecture_v1.3_PublicRelease_signed.pdf) — REE/TEE separation and TEE properties.
- [OpenTitan secure boot](https://opentitan.org/book/doc/security/specs/secure_boot/) — public reference flow, ROM stages, lifecycle and key manager. Implementation-specific; not a universal secure-boot standard.
- [OpenTitan key manager](https://opentitan.org/book/hw/ip/keymgr/) — public RTL/specification example for hardware-managed key derivation.
- [OpenTitan lifecycle controller](https://opentitan.org/book/hw/ip/lc_ctrl/) — lifecycle-state reference implementation.
- [OpenTitan alert handler](https://opentitan.org/book/hw/ip/alert_handler/) — security alert architecture.

### Source classification

- **Normative algorithm facts:** NIST FIPS documents.
- **Platform resiliency recommendations:** NIST SP 800-193.
- **Architecture model:** Arm TrustZone and GlobalPlatform documents.
- **Concrete RTL/register examples:** OpenTitan documentation.
- **Engineering interpretation:** explicitly labeled throughout this lesson; validate against the chosen SoC threat model and implementation.

---

**Next lesson — Session 32: Debug and Trace Architecture.** JTAG, IEEE 1149.1 boundary scan, CoreSight-style trace, trace funnels/replicators, ETM/STM concepts, triggers, debug authentication, scan/MBIST, bandwidth and trace-buffer sizing, clock/power interactions, Linux debug tooling, verification and post-silicon observability.
