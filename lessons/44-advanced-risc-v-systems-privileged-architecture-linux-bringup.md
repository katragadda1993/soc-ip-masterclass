# Session 44 — Advanced RISC-V Systems: Privilege, Virtual Memory, Interrupts, Vectors, Debug and Linux Bring-up

> Phase II: Advanced SoC Architecture and Emerging Silicon Technologies  
> Duration: 60 minutes  
> Level: Advanced CPU/subsystem integration, firmware, verification and post-silicon engineering

## Learning objectives

By the end, you should be able to:
- Trace an instruction from U/S/VS/M privilege through exception entry, translation, protection and interconnect.
- Explain Sv39/Sv48 page walks, TLB invalidation and the distinction between PMP and PMA.
- Design an interrupt path using APLIC/IMSIC concepts and reason about interrupt virtualization.
- Explain vector-length-agnostic software and the implications of VLEN/ELEN heterogeneity.
- Integrate custom extensions without silently breaking toolchains, ABI, debug or migration.
- Bring up a Linux-capable multi-hart platform using firmware/SBI, device tree, interrupt and timer plumbing.
- Build failure-oriented verification and a silicon debug plan.

## Prerequisites

Sessions 09 (CPU), 10 (cache/coherency), 14–17 (clock/reset/power/interrupts), 31 (security), 32 (debug), 35–38 (integration, verification and bring-up), and Session 43 (coherent NoC). Familiarity with C, assembly, page tables, cache maintenance and AXI/NoC is assumed.

## 60-minute agenda

| Time | Topic |
|---|---|
| 00–06 | History, modular ISA and privilege architecture |
| 06–16 | Trap model, CSR programming and protection |
| 16–27 | Sv39/Sv48 translation, TLBs and coherency |
| 27–36 | AIA: APLIC, IMSIC, MSI and virtualization |
| 36–43 | Vector ISA, custom extensions and performance |
| 43–50 | Debug, boot chain, SBI and Linux integration |
| 50–56 | Verification, failure signatures and silicon experiments |
| 56–60 | Design review and interview checkpoints |

## 1. Historical and design rationale

### Sourced history

- RISC-V began as a research ISA at UC Berkeley. The public 2011 technical report documented the initial rationale: a clean, extensible ISA suitable for research and practical implementation. The project later moved to community governance through the RISC-V Foundation (2015); RISC-V International was established in 2019.
- The modular base-plus-extension model deliberately separates a stable software-visible contract from optional capabilities. It avoids requiring every implementation to carry every feature.
- The privileged architecture evolved separately from the unprivileged ISA. This lets the base instruction encoding remain stable while system software gains trap handling, address translation, protection and virtualization.
- AIA was ratified in June 2023. It addresses scalability and virtualization limits of legacy platform interrupt-controller approaches by defining APLIC and IMSIC mechanisms.
- The vector extension V 1.0 was ratified in 2021. Its vector-length-agnostic model lets software process arbitrary vector lengths through strip-mining rather than assuming one fixed SIMD width.

### Normative architecture facts

The ratified privileged architecture defines machine and supervisor execution environments, control/status registers, traps, address translation and optional hypervisor facilities. Sv39 and Sv48 are supervisor virtual-memory schemes; actual support is implementation-discoverable, not guaranteed by the RISC-V name alone.

PMP provides physical-memory access control regions for harts. PMAs describe attributes/constraints of physical regions (for example, supported access types, cacheability or ordering characteristics); PMAs are not a programmable replacement for PMP. Platform integration must make the physical map and attributes consistent across CPU, DMA, IOMMU and interconnect.

AIA specifies interrupt architecture including APLIC and IMSIC. IMSIC is an incoming message-signaled interrupt controller associated with a hart/interrupt file. Exact topology, privilege files and platform wiring must be taken from the implemented platform and its firmware description.

The V extension exposes 32 vector registers and vector CSRs such as vstart, vtype, vl and vlenb. VLEN and ELEN are implementation parameters. Portable code must not assume a fixed VLEN.

### Public implementation examples

- OpenSBI implements the Supervisor Binary Interface used by operating systems to request platform services.
- Linux RISC-V uses device tree/platform discovery, SBI interfaces and architecture-specific interrupt/timer plumbing.
- QEMU's virt machine is useful for software bring-up and interrupt/firmware experiments, but it does not model a particular silicon implementation's timing, analog behavior or all integration corner cases.
- OpenTitan and other open RTL projects illustrate practical hart, debug, interrupt and protection integration; their register maps are implementation-specific, not universal RISC-V registers.

### Engineering interpretation

The ISA is only one layer. A working system requires a consistent contract across core RTL, cache/MMU, coherent NoC, interrupt fabric, debug module, boot ROM, SBI firmware, device tree, Linux, compiler and debugger. Most bring-up failures occur at these boundaries rather than in an isolated instruction decoder.

## 2. System architecture

```mermaid
flowchart TB
  H0[Hart 0: M/S/U + MMU + TLB] --> C[Coherent cache / NoC]
  H1[Hart 1: M/S/U + MMU + TLB] --> C
  V[Vector execution units] --> H0
  C --> M[DDR / HBM / coherent memory]
  C --> D[MMIO devices and DMA]
  D --> IOM[IOMMU / I/O protection]
  IOM --> C
  A[APLIC: wired sources] --> IMS[IMSIC interrupt files]
  P[PCIe / device MSI] --> IMS
  IMS --> H0
  IMS --> H1
  DBG[Debug transport + Debug Module] --> H0
  DBG --> H1
  ROM[Boot ROM] --> FW[OpenSBI / platform firmware]
  FW --> H0
  FW --> H1
  FW --> DT[Device tree / ACPI platform description]
  DT --> OS[Linux kernel]
```

The diagram is conceptual. Platforms may use different interrupt routing, debug transport, memory hierarchy, IOMMU placement and firmware boot architecture.

## 3. Privilege, traps and CSR programming model

### Execution environments

- **M-mode:** highest standard privilege; machine firmware, low-level trap handling and platform initialization.
- **S-mode:** operating system kernel.
- **U-mode:** applications.
- **HS/VS modes:** hypervisor and virtual-supervisor execution environments when the H extension is implemented.

Privilege is per hart. Multi-hart software must coordinate shared state explicitly; writing a CSR on one hart does not automatically update another hart's CSR.

### Trap path

A synchronous exception (illegal instruction, page fault, access fault, breakpoint, environment call) or asynchronous interrupt causes control transfer to a trap handler selected by privilege/delegation configuration.

Important machine-level CSR families include:
- `mstatus`: global interrupt enables, previous privilege and status controls.
- `mtvec`: trap vector base and direct/vectored mode.
- `mepc`: saved exception program counter.
- `mcause`: interrupt flag and cause code.
- `mtval`: supplementary trap value where defined.
- `medeleg` / `mideleg`: delegation controls.
- `mie` / `mip`: interrupt enable/pending state.
- `satp`: supervisor address-translation mode, ASID and root page-table PPN.
- `stvec`, `sepc`, `scause`, `stval`, `sstatus`: supervisor trap state.

These are architectural CSR names, not memory-mapped peripheral addresses. A CSR's presence, writable fields and WARL behavior must be checked against the implemented ISA extensions.

### Trap entry sequence (conceptual)

1. Hardware records the fault/interrupt context in the target privilege's trap CSRs.
2. Hardware updates privilege and interrupt-enable stack state.
3. PC transfers to the configured trap vector.
4. Assembly entry saves caller state and identifies the cause.
5. Handler services device/exception and acknowledges the source using the correct controller semantics.
6. Return instruction restores architectural privilege/interrupt state.

A common bug is acknowledging the peripheral but not the interrupt controller (or vice versa). For level-triggered sources, the level must be deasserted; otherwise the interrupt immediately re-pends.

### Safe configuration sequence

1. Execute from known-good physical memory with interrupts controlled.
2. Configure trap vector and early exception diagnostics.
3. Configure PMP entries before transferring control to less-trusted software.
4. Build page tables with valid permissions and memory attributes.
5. Publish page-table writes with required ordering, then perform the required address-translation fence.
6. Program `satp`; perform the architecturally required translation synchronization.
7. Verify a known virtual-to-physical mapping before enabling general interrupts.
8. Enable delegated traps and interrupt sources only after handlers and controller state are ready.

Do not copy a generic CSR sequence blindly: exact fence scope, delegation and extension availability are platform-specific.

## 4. Physical protection: PMP versus PMA

**PMP** is a per-hart protection mechanism. Entries define physical address regions and access permissions for lower privilege modes. Common matching modes include OFF, TOR, NA4 (where supported) and NAPOT. Entry priority and matching rules matter: overlapping regions can create surprising access outcomes.

**PMA** describes what the physical target supports. A memory region may be cacheable normal memory, strongly ordered I/O, executable or non-executable, atomic-capable or not. These attributes must agree with the interconnect and cache system.

Example policy (illustrative only):
- ROM: readable/executable, no writes.
- Secure SRAM: M-mode only until authenticated handoff.
- DRAM: S/U access after page-table setup.
- MMIO: non-executable, device ordering, constrained access widths.
- Debug/OTP/key registers: lifecycle and security policy enforced in addition to address protection.

**Challenge:** CPU PMP protects CPU accesses, not automatically DMA. Use IOMMU/IOPMP/firewall mechanisms for devices. Verify that DMA aliases, debug access and alternate coherent agents cannot bypass the intended policy.

## 5. Sv39 and Sv48 virtual memory

### Translation walk

Sv39 uses a three-level page table with 9-bit VPN indices at each level and a 12-bit page offset. Sv48 uses four 9-bit levels. PTEs encode validity, permissions, user/supervisor access, accessed/dirty state, global mapping, superpage alignment and physical page number.

```mermaid
flowchart TD
  VA[Virtual address] --> TLB{TLB hit?}
  TLB -->|Yes| PERM[Check permissions / privilege]
  TLB -->|No| ROOT[Read satp: mode, ASID, root PPN]
  ROOT --> L2[Read top-level PTE]
  L2 --> V{Valid and legal?}
  V -->|No| PF[Page fault]
  V -->|Yes| NEXT[Next-level PTE or leaf]
  NEXT --> LEAF{Leaf permissions and alignment valid?}
  LEAF -->|No| PF
  LEAF -->|Yes| UPDATE[Accessed/dirty handling per implementation]
  UPDATE --> CACHE[Install translation in TLB]
  CACHE --> PERM
  PERM --> PA[Physical address]
```

### Address-width calculations

Assume 4 KiB base pages and conventional 9-bit indices:
- Sv39: 9 × 3 = 27 VPN bits; plus 12 offset bits = 39-bit virtual address.
- Sv48: 9 × 4 = 36 VPN bits; plus 12 offset bits = 48-bit virtual address.
- A fully populated Sv39 root has 512 entries. A worst-case single 4 KiB mapping with no huge pages can require up to three page-table pages (root + middle + leaf) for a sparse isolated region, but real allocation depends on sharing and mapping density.

A 1 GiB-aligned leaf at an upper level can reduce page-table footprint and TLB pressure, but requires physical alignment and appropriate leaf encoding. Do not assume all page sizes are supported by every implementation.

### TLB shootdown and coherence

Page-table memory is ordinary memory from the point of view of caches, but translation caches are separate state. Updating a PTE does not necessarily invalidate cached translations on other harts.

A safe unmap/protection-change workflow conceptually includes:
1. Serialize software page-table updates.
2. Write PTE changes.
3. Publish them with appropriate memory ordering.
4. Execute local translation invalidation.
5. Send remote-hart shootdown IPIs to all harts that may hold the ASID/address translation.
6. Each target executes the required `SFENCE.VMA` scope and acknowledges.
7. Reuse the physical page only after all relevant acknowledgements complete.

**What if a hart is asleep or hot-unplugged?** The OS must coordinate CPU hotplug and shootdown masks so that stale translations cannot survive into a later execution context.

### Address/coherency boundary

The CPU page walker, coherent cache, NoC and DRAM path must agree on memory attributes and ordering. Page-table writes by a DMA agent require an explicit coherency/ownership protocol. A non-coherent device modifying page tables without cache maintenance can leave stale PTE lines in CPU caches.

## 6. Advanced Interrupt Architecture (AIA)

### Why AIA?

Legacy PLIC-style designs are effective for simpler systems but can become expensive or awkward with many harts, MSI-heavy devices and virtual machines. AIA separates wired interrupt conversion/routing (APLIC) from per-hart incoming MSI delivery (IMSIC).

```mermaid
flowchart LR
  GPIO[GPIO / UART / timer wired IRQ] --> APLIC[APLIC]
  APLIC -->|MSI delivery| IMSIC[IMSIC interrupt file]
  PCIE[PCIe MSI/MSI-X] --> IMSIC
  IMSIC --> M[Machine external interrupt]
  IMSIC --> S[Supervisor external interrupt]
  IMSIC --> VS[Virtual supervisor interrupt file]
```

### Components

- **APLIC:** handles wired interrupt sources, priorities/targets and delivery, with direct or MSI-oriented arrangements as defined by the architecture/platform.
- **IMSIC:** receives interrupt messages and maintains interrupt-pending/enable state for a hart/privilege interrupt file.
- **MSI:** a write-like message to a platform-defined interrupt target. Address/data programming is platform and firmware-described; never infer it from a generic hart ID.
- **Virtualization:** virtual interrupt files and hypervisor controls can reduce expensive exits for guest interrupt delivery.

AIA was ratified in June 2023; the public specification library records later clarification updates. Platform integration still defines interrupt source numbering, MSI address windows, hart mapping and firmware exposure.

### Programming model and bring-up checklist

Architectural CSR controls include interrupt enables/pending state and AIA-specific controls where implemented. APLIC and IMSIC also have memory-mapped programming interfaces whose layout and accessibility depend on the AIA version and platform configuration. Use the platform's device tree/ACPI and the official AIA specification for exact register definitions—this lesson intentionally does not invent a universal base address.

Bring-up order:
1. Discover hart topology and interrupt-controller nodes.
2. Establish M-mode firmware routing and privilege files.
3. Configure wired source polarity/trigger and target.
4. Configure MSI delivery/interrupt file identity.
5. Test one interrupt source with a known handler.
6. Test concurrent sources, priorities and masking.
7. Test affinity changes, CPU hotplug and suspend/resume.
8. Test guest delivery if virtualization is supported.

**Non-obvious failure:** the device successfully writes an MSI, but the MSI address is routed to the wrong interrupt file after firmware changes hart numbering. Validate the end-to-end mapping: device requester → IOMMU/MSI translation → IMSIC target → hart/privilege file → Linux IRQ domain.

## 7. Vector extension and dataflow

The V extension is not simply a fixed-width SIMD unit. Software configures:
- `vtype`: selected element width (SEW), register grouping (LMUL) and policies.
- `vl`: active vector length for the current operation.
- `vstart`: restart position for certain interrupted/restartable operations.
- `vlenb`: vector register length in bytes.
- `vxsat`, `vxrm`, `vcsr`: fixed-point saturation/rounding state.

### Vector-length-agnostic loop

Conceptual strip-mined loop:
```c
for (size_t i = 0; i < n; ) {
    size_t vl = vsetvl(n - i);
    load_vector(v, src + i, vl);
    transform_vector(v, vl);
    store_vector(dst + i, v, vl);
    i += vl;
}
```

Actual compiler intrinsics/assembly depend on toolchain and target. The loop must handle a final partial vector. Tail and mask policies affect whether inactive elements are preserved or agnostic; code must not rely on unspecified inactive values.

### Performance example

Assume a vector implementation processes 16 lanes of 32-bit elements per cycle at 1.5 GHz, one result per lane per cycle:
- Peak element rate = 16 × 1.5 GHz = 24 G elements/s.
- For one 32-bit add, nominal data traffic is 2 input reads + 1 output write = 12 bytes/element.
- Required bandwidth at peak = 24 G × 12 B = 288 GB/s, ignoring cache reuse and write-allocate effects.
- If sustainable memory bandwidth is 200 GB/s, the memory roof limits throughput to 200/12 = 16.67 G elements/s.

This is an illustrative roofline estimate, not a product benchmark. FMA operation-count conventions, vector issue width, load/store ports, cache reuse and frequency throttling change the result.

### Vector context and OS

Vector state is architectural thread context. The OS must manage save/restore and lazy/eager context policies correctly. Heterogeneous harts may implement different VLEN/ELEN or optional extensions; migration of a task with live vector state between incompatible harts is unsafe unless the OS constrains affinity or the platform provides a compatible contract.

## 8. Custom extensions: freedom with a cost

Two implementation strategies:

| Strategy | Advantages | Costs / risks |
|---|---|---|
| Custom opcode extension | Efficient datapath, compact instruction sequence, compiler intrinsic can expose it | Decoder/RTL verification, toolchain/binutils/LLVM support, debug disassembly, ABI and migration constraints |
| Memory-mapped accelerator or coprocessor queue | Reuses standard load/store and driver model, easier isolation/versioning | DMA setup, synchronization, latency and coherency overhead |

A custom extension needs:
- A documented encoding allocation/ownership plan; do not collide with standard or other vendor extensions.
- Feature discovery through an agreed ISA string/platform contract.
- Compiler, assembler, disassembler, debugger and simulator support.
- Precise exception behavior and privilege/security policy.
- Context-switch and virtualization semantics.
- Formal checks for illegal encodings and side effects.
- Stable ABI or explicit software-versioning strategy.

**What if firmware advertises an extension that the active hart lacks?** A binary can trap with illegal instruction after migration. Test CPU-feature discovery, scheduler affinity and heterogeneous-core policy, not just a single-hart boot.

## 9. Debug and trace architecture

RISC-V Debug architecture separates the external debug transport from the Debug Module and hart behavior. Common concepts include:
- Debug Transport Module (DTM), often JTAG DTM.
- Debug Module Interface (DMI).
- Debug Module (DM) with hart selection, halt/resume and abstract commands.
- Program Buffer and System Bus Access where implemented.
- Trigger module for breakpoints/watchpoints.
- Optional trace infrastructure, with separate trace encoding/transport standards or implementation choices.

A hart may be unavailable, reset, powered down or locked by lifecycle policy. Debug software must distinguish “hart absent,” “hart unavailable,” “debug authentication denied” and “transport failure.”

### Failure-first debug

- **Cannot halt one hart:** check hart selection, reset/power, debug authentication, clock availability and DM status before assuming a core RTL bug.
- **Single-step diverges:** inspect trigger state, exception priority, interrupt timing and debug spec version.
- **Trace has gaps:** calculate source bandwidth versus sink bandwidth; identify overflow and timestamp synchronization.
- **Debug changes timing:** use non-invasive trace/performance counters where possible; compare with minimally instrumented runs.

Never expose secrets through debug registers or trace. Lifecycle policy must gate debug and system-bus access consistently.

## 10. Firmware, SBI and Linux bring-up

### Typical boot chain

```mermaid
flowchart TD
  R[Reset vector] --> ROM[Boot ROM: straps, minimal init]
  ROM --> FW[M-mode firmware / OpenSBI]
  FW --> H[Hart coordination and platform setup]
  H --> DT[Device tree or ACPI tables]
  DT --> K[Linux S-mode entry]
  K --> MMU[Page tables, satp, TLB setup]
  MMU --> IRQ[Interrupt domains and timer]
  IRQ --> DRV[Drivers, DMA and IOMMU]
  DRV --> APP[User-space workloads]
```

The SBI is the firmware-to-supervisor interface. It standardizes services such as hart management, timer programming, inter-processor messaging and system reset depending on implemented extensions. Linux should use SBI/platform abstractions rather than assuming a specific machine-mode firmware implementation.

### Platform description dependencies

Device tree/ACPI must accurately describe:
- `riscv,isa` / `riscv,isa-extensions` or equivalent current binding conventions supported by the kernel.
- CPU hart IDs and interrupt-controller relationships.
- Memory ranges and reserved regions.
- APLIC/IMSIC topology and interrupt parent relationships.
- Timer and IPI mechanisms.
- PLIC (if used), UART console, PCIe, IOMMU and cache coherency.
- NUMA/memory affinity when applicable.

Bindings evolve. Validate the exact schema version used by the target Linux tree; do not copy an old DTS fragment without schema checks.

### Linux first-boot checklist

1. Confirm ROM handoff address, privilege mode, hart ID and boot arguments.
2. Verify firmware console before Linux.
3. Verify secondary-hart release and SBI calls.
4. Validate memory map, reserved memory and page-table attributes.
5. Confirm timer tick and interrupt delivery.
6. Bring up one serial console and one storage/network device.
7. Enable SMP, IOMMU and DMA only after basic boot is stable.
8. Test CPU hotplug, suspend/resume, reset and watchdog recovery.
9. Run vector tests and heterogeneous-hart migration tests only when capability contracts are established.

## 11. Clock, reset and power integration

- Each hart may have independent clock gating or power state. Debug, interrupt wake and timer sources need always-on or retention-aware paths.
- Reset release must ensure instruction fetch, TLB, cache tags, PMP state, debug state and interrupt state reach defined architectural reset conditions.
- A hart reset while it owns a lock or has outstanding coherent transactions can strand the system. Platform reset must coordinate quiesce/drain or define transaction-abort semantics.
- Clock-domain crossings include interrupt signals, debug requests, performance counters, memory responses and inter-hart IPIs.
- Power collapse must preserve or reconstruct firmware-visible state. A wakeup interrupt must be deliverable before the target clock domain is fully active.

**Architecture choice:** per-hart power islands improve idle energy but increase reset/retention/interrupt complexity. Shared cluster power simplifies coherence and wake sequencing but can raise idle leakage and wake energy. Measure residency and wake latency, not only static power.

## 12. Failure-signature matrix

| Symptom | Likely layers | First discriminating experiment |
|---|---|---|
| Boot hangs immediately after enabling satp | page table, PMP/PMA, TLB, memory attributes | Keep trap logging in physical mode; map one known page; inspect fault PC/address/cause |
| Works on hart 0, fails on hart 1 | hart-local CSR, reset, cache/TLB, firmware hart mapping | Pin workload; compare CSR snapshots and per-hart reset/clock status |
| Random stale mapping after unmap | TLB shootdown, IPI routing, memory ordering | Force synchronous shootdown and log per-hart acknowledgements |
| Interrupt storms | level deassertion, APLIC source config, IMSIC pending/enable | Mask source, inspect peripheral raw status and controller pending independently |
| MSI lost only under IOMMU | MSI translation, requester ID, interrupt-file mapping | Compare translated MSI address/data with known-good firmware delivery |
| Illegal instruction on migrated task | ISA discovery, heterogeneous harts, scheduler | Pin to compatible hart; log per-hart ISA extension set and ELF requirements |
| Vector data corruption at tail | vl/tail/mask policy, compiler/runtime | Test lengths 0, 1, VLMAX−1, VLMAX, VLMAX+1 and non-multiples |
| Debug cannot access one hart | power/reset/authentication/hart enumeration | Read DM status and platform power/reset telemetry independently |
| Secondary CPU never online | SBI HSM, hart ID, release address, cache coherency | Trace firmware request/response and secondary boot ROM marker |
| Suspend/resume loses timer | always-on timer, SBI, interrupt routing | Measure timer continuity and wake source at each power-state boundary |

## 13. Pre-silicon verification plan

### Architectural and directed tests
- Privilege transitions, delegation, nested traps and return paths.
- Illegal CSR access, WARL fields and unsupported extension encodings.
- PMP overlap, TOR/NAPOT boundaries, locked entries and M-mode bypass policy.
- Sv39/Sv48 page walks: invalid PTE, permission, superpage misalignment, ASID/global mappings, A/D update modes and page-table races.
- Local/remote TLB invalidation, ASID reuse and hart hotplug.
- APLIC/IMSIC wired and MSI delivery, priority, masking, pending state, virtualization and reset.
- Vector lengths and element widths, masks, tails, restart behavior and context switching.
- Debug halt/resume during cache misses, interrupts, WFI and power transitions.

### Assertions / formal properties (conceptual)
- No lower-privilege access succeeds outside the configured PMP region.
- A denied translation cannot issue an external memory transaction.
- A completed shootdown acknowledgement implies the target has executed the required invalidation.
- An accepted interrupt is eventually either serviced or explicitly masked/cleared under the platform's fairness assumptions.
- No stale MSI can be delivered to a reassigned hart/interrupt file.
- Context switch preserves architecturally visible vector state.
- Reset cannot release a hart into an undefined translation/protection state.

### Stress and fault injection
- Randomize reset during page walk, outstanding cache miss, interrupt delivery and debug halt.
- Inject dropped/delayed IPI and MSI delivery; ensure bounded recovery or diagnosable timeout.
- Randomize memory response latency and NoC congestion during page-table walks.
- Exercise simultaneous DMA, CPU page-table update and cache maintenance.
- Run mixed scalar/vector workloads across harts with power-state transitions.

## 14. Post-silicon bring-up and characterization

Capture a reproducible evidence bundle:
- Silicon stepping, fuse/lifecycle state, clock/rail/temperature and reset-cause registers.
- Hart enumeration, ISA strings, CSR snapshots, debug status and firmware build IDs.
- Device tree/ACPI dump, SBI implementation/version and Linux commit/config.
- Page-fault logs including `sepc`, `scause`, `stval`, `satp`, PMP and relevant PTE walk.
- Interrupt source, APLIC target, IMSIC pending/enable and Linux IRQ counters.
- TLB shootdown latency, IPI latency, interrupt latency distribution and vector throughput.
- Performance counters, cache/NoC events, memory bandwidth and power/thermal telemetry.

Characterize:
1. Frequency/voltage/temperature effects on boot and interrupt latency.
2. TLB miss/page-walk latency under NoC/DRAM contention.
3. IPI and remote shootdown tail latency across cluster/die boundaries.
4. Vector throughput versus VLEN, memory bandwidth and clock throttling.
5. Debug/trace bandwidth and perturbation.
6. Recovery from hart-local reset, watchdog reset and partial power collapse.

Do not use a single average latency as signoff. Report distribution, worst observed value, sample count, confidence and workload conditions.

## 15. Non-obvious design/debug proposals

### Proposal A — Translation-shootdown observability token
Attach a monotonically increasing software epoch to shootdown requests and acknowledgements in debug telemetry. This can reveal missing/late acknowledgements without exposing page contents. Cost: counter storage and trace bandwidth. Experiment: inject delayed IPIs and verify epoch accounting detects stale-TLB risk.

### Proposal B — Interrupt-path loopback mode
Provide a lifecycle-gated test route from a test MSI generator through the same address translation and IMSIC ingress as real devices. Cost: additional mux/verification surface and strict security gating. Experiment: compare loopback and PCIe MSI latency and error counters across reset/affinity changes.

### Proposal C — Heterogeneous capability contract
Generate one machine-readable capability manifest from RTL configuration, firmware and kernel-visible ISA descriptions. CI compares compiler target flags, per-hart feature sets, vector parameters and migration policy. Cost: build-system complexity. Experiment: intentionally remove one extension from a secondary hart and ensure CI/scheduler policy catches it.

### Proposal D — Reset-safe coherent hart retirement
Before hart power-down/reset, require a platform handshake for cache/coherence quiesce, outstanding transaction drain, interrupt reassignment and debug-state handling. Cost: wake/reset latency. Experiment: random reset at every transaction phase and verify no directory owner, lock or interrupt is orphaned.

These are engineering proposals, not requirements of the RISC-V ISA.

## 16. Practical labs

1. **Sv39 page-table lab:** create mappings for normal RAM and MMIO; trigger permission, invalid and misaligned superpage faults. Record `scause/stval/sepc`.
2. **PMP lab:** configure TOR and NAPOT regions in a small M/S/U test; test boundary byte/word accesses and overlapping entries.
3. **TLB shootdown lab:** run two harts; change a mapping on hart 0 and force hart 1 to access it. Add delayed IPI injection and measure acknowledgement latency.
4. **AIA lab:** on a platform/emulator that implements AIA, route a wired source and an MSI to distinct interrupt files; test masking, priority, affinity and reset.
5. **Vector lab:** run vector add/reduction for lengths 0, 1, VLMAX−1, VLMAX, VLMAX+1 and large unaligned buffers. Compare compiler output and bandwidth.
6. **Linux bring-up lab:** boot a RISC-V virt platform with OpenSBI and Linux; inspect boot log, hart topology, SBI version, interrupt controllers, timer and device tree.
7. **Failure injection lab:** reset one secondary hart while it has outstanding coherent traffic; verify the platform's documented recovery behavior and collect NoC/interrupt/debug telemetry.

## 17. Interview questions with answer checkpoints

1. **Why separate unprivileged and privileged ISA specifications?**  
   Checkpoint: software-visible execution instructions can evolve independently of OS/firmware and platform control mechanisms.

2. **What is the difference between PMP and PMA?**  
   Checkpoint: PMP enforces per-hart physical access permissions; PMA describes physical-region capabilities/attributes.

3. **How many page-table levels are used by Sv39 and Sv48?**  
   Checkpoint: three and four 9-bit VPN levels respectively, with a 12-bit base-page offset.

4. **Why can changing a PTE not be enough to revoke access?**  
   Checkpoint: cached TLB translations may remain on local/remote harts until appropriate invalidation completes.

5. **What does ASID solve and what does it not solve?**  
   Checkpoint: distinguishes address spaces in TLB tags; it does not eliminate required invalidation on ASID reuse or mapping changes.

6. **Why is PMA not simply a global cache-enable bit?**  
   Checkpoint: it characterizes region access properties and supported operations; it must agree with platform/interconnect behavior.

7. **Why did AIA introduce IMSIC alongside APLIC?**  
   Checkpoint: scalable MSI-centric per-hart/privilege interrupt delivery and virtualization, while APLIC handles wired sources.

8. **Why might an MSI be lost even if the device issued it?**  
   Checkpoint: wrong address/data, IOMMU/MSI translation, routing or interrupt-file mapping, masking or reset race.

9. **What makes vector-length-agnostic code portable?**  
   Checkpoint: software loops over returned `vl`, does not assume fixed VLEN and handles tails/masks correctly.

10. **Why is vector context a scheduler issue?**  
    Checkpoint: vector registers/CSRs are architectural thread state; save/restore and hart compatibility matter.

11. **What is the danger of a custom instruction without compiler/debugger support?**  
    Checkpoint: toolchain may mis-encode/disassemble, optimizer may not preserve semantics, debug and migration become inconsistent.

12. **Why is SBI important?**  
    Checkpoint: standard supervisor-to-firmware service boundary, reducing dependence on one machine-mode implementation.

13. **Why does a hart-local reset threaten system coherency?**  
    Checkpoint: outstanding requests, cache ownership, locks and interrupt routing can outlive the hart unless explicitly retired/recovered.

14. **How would you debug a Linux page fault that occurs only under DMA load?**  
    Checkpoint: correlate PTE/cache coherency, IOMMU, memory attributes, page-table writer ownership and NoC ordering; reduce to controlled DMA and cache-maintenance experiments.

15. **How would you prove a remote shootdown is complete?**  
    Checkpoint: request/ack protocol, correct hart set, architectural fence on each target, no page reuse before acknowledgements, stress with hotplug/reset.

## 18. Design review checklist

- [ ] Implemented ISA extensions and versions are explicitly enumerated per hart.
- [ ] M/S/U and optional H privilege behavior is verified.
- [ ] Trap vectors and delegation policy are tested for nested faults.
- [ ] PMP and physical memory attributes agree with interconnect/firewall policy.
- [ ] Sv39/Sv48 page-table walker handles legal and illegal PTEs.
- [ ] TLB invalidation and remote shootdown cover CPU hotplug and ASID reuse.
- [ ] CPU and DMA page-table coherency is defined.
- [ ] APLIC/IMSIC topology, MSI routing and Linux IRQ domains agree.
- [ ] Vector context and heterogeneous VLEN/ELEN migration policy are defined.
- [ ] Custom extensions have toolchain, ABI, debug and security contracts.
- [ ] Debug lifecycle, authentication and trace confidentiality are reviewed.
- [ ] SBI, device tree/ACPI and Linux versions are pinned and schema-validated.
- [ ] Reset/power sequencing drains or safely aborts outstanding coherent traffic.
- [ ] Post-silicon telemetry captures per-hart, interrupt, translation and NoC evidence.

## 19. References and source discipline

1. RISC-V International, *Ratified Specifications* — current specification library and status definitions: https://riscv.org/specifications/ratified/
2. RISC-V International, *Privileged Architecture Specification* — ratified modules and version history: https://docs.riscv.org/reference/isa/priv/priv-preface.html
3. RISC-V International, *Advanced Interrupt Architecture* — ratified June 2023; public specification library: https://docs.riscv.org/reference/aia/colophon.html
4. RISC-V International, *Vector Extension V 1.0*: https://docs.riscv.org/reference/isa/unpriv/v-st-ext
5. RISC-V International, *RISC-V Debug Specification*: https://github.com/riscv/riscv-debug-spec
6. OpenSBI documentation and source: https://github.com/riscv-software-src/opensbi
7. Linux kernel RISC-V documentation: https://docs.kernel.org/arch/riscv/
8. Linux device-tree schema documentation: https://docs.kernel.org/devicetree/bindings/
9. QEMU RISC-V system emulator documentation: https://www.qemu.org/docs/master/system/target-riscv.html
10. Berkeley RISC-V project and historical technical reports: https://riscv.org/

**Version discipline:** The official RISC-V specification library is authoritative for ratification status. The privileged manual's current public release may contain newer ratified modules than older PDFs mirrored elsewhere. Pin the exact ISA version, extension set and platform profile in a product specification. A draft or intermediate release must not be silently treated as ratified.

**Standards boundary:** This lesson paraphrases public architectural concepts and points to official specifications. It does not reproduce restricted vendor manuals or imply that implementation-specific register maps are universal.

---
*End of Session 44. Next: Session 45 — AI Accelerator Architecture: Transformers.*
