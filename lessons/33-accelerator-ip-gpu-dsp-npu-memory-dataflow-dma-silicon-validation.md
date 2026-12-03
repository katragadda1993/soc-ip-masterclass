# Lesson 33 — Accelerator IP Architecture: GPU, DSP and NPU

**Track:** SoC Basics to Silicon Masterclass  
**Duration:** 60 minutes  
**Level:** Intermediate → advanced integration and validation  
**Focus:** Architecture, data movement, memory locality, software contract, performance modeling and post-silicon root cause

> **Scope discipline:** GPU, DSP and NPU are families, not one universal microarchitecture. The examples below distinguish architectural principles from documented Arm Ethos-U and Google TPU examples. Register addresses, reset values, command encodings and timing must come from the exact licensed TRM for the integrated IP; none are invented here.

## Learning objectives

By the end, you should be able to:
1. Choose a CPU, GPU, DSP or NPU for a workload using latency, throughput, programmability, precision and power constraints.
2. Draw the control, compute, local-memory and system-memory paths of an accelerator.
3. Explain MAC arrays, SIMD/vector lanes, systolic dataflow, tiling and data reuse.
4. Estimate compute throughput and arithmetic intensity, then identify compute- or bandwidth-bound operation.
5. Trace command submission, DMA, completion, interrupt and error recovery.
6. Build a verification and silicon characterization plan that separates compiler, firmware, driver, interconnect, memory and compute faults.

## 60-minute plan

| Time | Activity |
|---|---|
| 0–5 min | Recap and accelerator taxonomy |
| 5–15 min | Historical motivation and block architecture |
| 15–27 min | Compute dataflow, memory hierarchy and software submission |
| 27–39 min | Worked throughput/bandwidth calculations |
| 39–49 min | Integration bugs and debug decision tree |
| 49–56 min | Verification plan and hands-on lab |
| 56–60 min | Interview check and takeaways |

---

## 1. Why accelerators exist

A CPU is optimized for flexible, low-latency control flow: branches, exceptions, operating-system work, irregular data structures and a broad instruction set. Many workloads instead contain large amounts of repeated data-parallel work:

- **GPU:** many independent threads/pixels/vertices, graphics and general-purpose parallel kernels.
- **DSP:** predictable streaming signal processing, MAC-heavy filters, transforms, audio/radar/communications pipelines, often with deterministic real-time constraints.
- **NPU:** tensor operations such as convolution and matrix multiplication, usually with constrained operator sets and quantized arithmetic.
- **Fixed-function engine:** one narrow function (codec, crypto, image scaler) with high efficiency but limited flexibility.
- **Vector CPU extension:** adds data-parallel instructions while retaining CPU programming and memory semantics.

The decision is not “which block has the highest TOPS?” It is “which complete system meets workload quality, deadline, memory traffic, software support, thermal and power constraints?”

### Historical and design rationale

- **1990s–early 2000s, graphics:** graphics accelerators evolved from fixed-function stages toward programmable vertex and pixel processing as 3D scenes became more complex. This created reusable parallel arithmetic capacity.
- **2006, general-purpose GPU programming:** NVIDIA introduced CUDA with the GeForce 8800 generation, making GPU compute accessible through a C-like programming model rather than forcing general workloads through graphics APIs. This is a vendor-documented milestone, not a claim that no earlier GPGPU work existed.
- **2015 deployment / 2017 publication, domain-specific inference:** Google's first-generation TPU was deployed in datacenters in 2015 and described publicly in the 2017 ISCA paper. Its systolic matrix unit and software-managed on-chip memories were selected for inference workloads and predictable latency/efficiency. This is a published implementation example, not a universal NPU template.
- **Edge inference:** embedded NPUs such as Arm Ethos-U target constrained area, memory and power. They rely on a host CPU, a compiler-generated command stream, DMA and local buffers rather than replacing the CPU.

**Engineering interpretation:** specialization trades generality for a better match between datapath, dataflow, precision and memory movement. As models change, unsupported operators and data-layout conversion can erase the theoretical compute advantage.

## 2. Accelerator system architecture

```mermaid
flowchart LR
  SW[Application / ML runtime] --> CPU[Host CPU + driver]
  COMP[Compiler / graph partitioner] --> SW
  CPU --> REG[MMIO control / doorbell]
  CPU --> IRQ[Completion / fault interrupt]
  REG --> CTRL[Command processor]
  CTRL --> SCHED[Tile / operation scheduler]
  SCHED --> MAC[MAC / vector / tensor array]
  SCHED <--> SRAM[Local SRAM / scratchpad]
  DMA[DMA engines] <--> SRAM
  DMA <--> NOC[AXI / NoC / IOMMU]
  NOC <--> DDR[System DRAM]
  MAC --> POST[Activation / requantize / elementwise]
  POST --> SRAM
  IRQ --> CPU
```

### Functional blocks

1. **Host interface:** MMIO registers, command queue, interrupt status and power/security controls.
2. **Command processor:** validates and decodes workload commands; schedules data movement and compute.
3. **Compute array:** MAC lanes, vector ALUs, accumulators, activation/normalization or specialized units.
4. **Local storage:** input/weight/output buffers, scratchpad, line buffers or banked SRAM.
5. **DMA:** fetches command/data tensors and writes outputs. May have separate channels for weights, input feature maps and output feature maps.
6. **Interconnect:** AXI/NoC paths to SRAM/DDR; QoS, outstanding requests, burst length and address translation influence delivered performance.
7. **PMU/telemetry:** cycle, stall, busy, command, DMA and error counters where implemented.

### Interfaces and signals

A typical integration can include:
- APB/AXI-Lite peripheral interface for control/status registers.
- AXI memory-mapped master ports for DMA reads/writes.
- AXI-Stream or proprietary streaming links between pipeline blocks.
- IRQ output, reset, clock, power-domain controls and optional performance-monitor access.
- Security/privilege attributes, stream IDs or IOMMU context identifiers.

Do not assume all accelerators expose the same port count, bus width, coherency model or interrupt scheme.

## 3. Compute architecture and dataflow

### MAC and tensor operation

A multiply-accumulate is:

[
acc_{next}=acc + a\times b
]

A convolution repeatedly applies this operation across input channels and kernel positions. Matrix multiplication computes:

[
C_{M\times N}=A_{M\times K}\times B_{K\times N}
]

The operation count for dense matrix multiplication is approximately (2MNK) operations when one multiply and one add are counted separately. Some vendors report MACs, others report operations; always state the convention.

### Common compute styles

| Style | Strength | Trade-off |
|---|---|---|
| SIMD/vector | Flexible data-parallel kernels | Software manages vectorization and tails |
| SIMT GPU | Many threads and broad kernel programmability | Scheduling, divergence and memory hierarchy complexity |
| Systolic array | Regular data movement and high reuse | Shape/tail utilization and data-layout constraints |
| DSP MAC pipeline | Streaming, deterministic signal operations | Less suited to irregular general-purpose graphs |
| Fixed function | Excellent efficiency for one task | Limited upgradeability and operator coverage |

### Systolic array intuition

Operands move rhythmically between neighboring processing elements. Partial sums accumulate locally. This reduces repeated reads from external memory, but requires careful tiling, padding and array utilization.

```text
A rows  ---> [PE] ---> [PE] ---> [PE]
               |         |         |
               v         v         v
             [PE] ---> [PE] ---> [PE]
               |         |         |
               v         v         v
             [PE] ---> [PE] ---> [PE]
                       B columns flow
```

This is a conceptual dataflow diagram, not a claim about every NPU's physical array.

## 4. Memory hierarchy: the real accelerator bottleneck

- **Registers/accumulators:** closest to arithmetic, small and fast.
- **Local SRAM/scratchpad:** explicitly managed or hardware-managed buffers.
- **Shared cache:** may be coherent or non-coherent with CPU caches.
- **System DRAM:** large capacity, higher energy and latency.
- **Nonvolatile storage:** model weights may be stored in flash and staged into RAM.

### Why tiling matters

A tile is a subset of a tensor loaded into local storage. Reusing input activations and weights while computing multiple outputs reduces DRAM traffic. The tile must fit local SRAM after accounting for double buffering, alignment, metadata and other resident tensors.

For an illustrative convolution, input feature map (IFM), weights and output feature map (OFM) can be tiled across output channels, spatial dimensions and input channels. The best tile depends on:
- Local SRAM capacity and banking.
- MAC array dimensions.
- Tensor layout (NHWC/NCHW or vendor-specific blocked layout).
- Stride, dilation and padding.
- DMA burst/alignment constraints.
- Whether intermediate tensors spill to DDR.

### Coherency and ownership

If CPU writes input tensors and a non-coherent accelerator reads DDR, software must clean relevant cache lines before submission. If accelerator writes output and CPU reads it, software must invalidate stale CPU cache lines after completion. Use the platform DMA API; do not substitute ad-hoc cache instructions without understanding the architecture.

A memory barrier orders CPU-visible descriptor/control writes. It does **not** by itself clean dirty cache lines or make a non-coherent device coherent.

## 5. Software submission and command lifecycle

A common host-driven flow is:

1. Runtime partitions the graph into accelerator-supported and CPU-executed regions.
2. Compiler lowers supported operations into a target-specific command stream and chooses tensor layouts/tiles.
3. Runtime allocates input, output, scratch and constant buffers.
4. Driver maps buffers into the device address space (IOMMU or platform DMA mapping).
5. Driver performs required cache maintenance and writes command/region addresses.
6. Driver rings a doorbell or enables the command engine.
7. Accelerator fetches commands and tensors, executes, then writes output.
8. Hardware raises completion or fault interrupt.
9. Driver acknowledges status, synchronizes output memory and wakes the waiting runtime.
10. Runtime executes remaining CPU operators or returns the inference result.

```mermaid
sequenceDiagram
  participant App as Runtime
  participant CPU as Driver / CPU
  participant NPU as Accelerator
  participant MEM as DDR / IOMMU
  App->>CPU: Submit compiled partition
  CPU->>MEM: Map buffers + cache sync
  CPU->>NPU: Program command + region bases
  CPU->>NPU: Start / doorbell
  NPU->>MEM: Fetch command and tensor data
  NPU->>NPU: Schedule tiles and MAC operations
  NPU->>MEM: Write output tensors
  NPU-->>CPU: Completion / fault IRQ
  CPU->>MEM: DMA sync for CPU access
  CPU-->>App: Completion status
```

### Registers: generic programming model

Actual names/offsets are IP-specific. A generic register model often contains:
- ID/version/configuration.
- Command-stream base and length.
- Region base-address registers.
- Start/doorbell.
- Busy/idle status.
- Interrupt enable/status/clear.
- Fault address/status.
- Performance counters.
- Power/clock and security controls.

**Safe programming order:** power/clock on → reset release → poll ready/ID → configure IOMMU/security context → map and synchronize buffers → program command and region addresses → clear stale interrupt → enable interrupt → start → poll/interrupt → read fault/status → synchronize output → release resources.

Never guess offsets or W1C semantics; inspect the exact TRM and driver.

## 6. Worked performance calculations

### Example A — peak compute

Assume:
- 256 MAC units.
- 800 MHz clock.
- One MAC = one multiply plus one add = 2 operations.

[
256\times 0.8\times 10^9 = 204.8\text{ GMAC/s}
]
[
204.8\times 2 = 409.6\text{ GOP/s}
]

This is a theoretical peak under full utilization. It is not measured application throughput.

### Example B — memory bandwidth ceiling

Assume a 128-bit AXI path at 500 MHz:

[
16\text{ bytes/cycle}\times 500\text{ MHz}=8\text{ GB/s}
]

At 70% sustained efficiency, the usable estimate is 5.6 GB/s. Arbitration, read/write turnaround, burst gaps, DDR refresh, competing masters and IOMMU translation can lower it further.

### Example C — arithmetic intensity and roofline

Arithmetic intensity (AI) is operations divided by bytes moved from the chosen memory level.

Assume a tile performs 2.0 GOP and transfers 0.5 GB from DDR:

[
AI=2.0/0.5=4\text{ operations/byte}
]

At 5.6 GB/s effective bandwidth, the bandwidth roof is:

[
4\times 5.6=22.4\text{ GOP/s}
]

If compute peak is 409.6 GOP/s, this example is bandwidth-bound at the DDR boundary. Improving MAC count alone will not solve it. Improve reuse, tiling, compression where valid, burst efficiency or memory service.

### Example D — utilization

If measured throughput is 102.4 GOP/s against a 409.6 GOP/s peak:

[
U=102.4/409.6=25\%
]

Investigate unsupported operators, small tiles, tails/padding, DMA stalls, SRAM bank conflicts, command gaps, low clock, thermal throttling and host synchronization.

## 7. Integration dependencies and common bugs

| Symptom | Candidate causes | Evidence to collect |
|---|---|---|
| No completion IRQ | Clock/reset, IRQ routing, command not started, interrupt masked | ID/ready, busy, IRQ status, clock/reset |
| Immediate fault | Invalid IOVA, region bounds, alignment, security permission | Fault address, IOMMU log, descriptor/region dump |
| Correct small tensors, corrupt large tensors | Length truncation, stride/overflow, 4-KiB boundary, burst splitting | DMA traces, address/length assertions |
| Intermittent stale output | Missing cache synchronization or ownership race | CPU/device cache state, DMA API calls |
| Low TOPS | DDR bottleneck, poor tiling, unsupported fallback, low utilization | PMU counters, DDR bandwidth, operator partition |
| Hangs under concurrency | Deadlock, resource exhaustion, queue starvation, lock ordering | Queue state, outstanding transactions, NoC QoS |
| Fails after suspend/resume | Lost context, stale firmware, reset/clock order, IOMMU context not restored | Runtime-PM trace, register snapshot |
| Only fails at high temperature | Timing margin, memory errors, thermal throttling | Frequency/temperature, ECC, PMU and voltage logs |

### Integration checklist

- Address width, IOVA width and alignment.
- AXI IDs, outstanding depth, burst length and boundary rules.
- Cacheability/shareability and snoop support.
- IOMMU stream/context assignment and fault handling.
- SRAM bank conflicts and ECC.
- Clock-domain crossing and reset-domain crossing.
- Power-domain isolation, retention and state restore.
- Secure/non-secure access and firmware trust.
- IRQ affinity, moderation and completion races.
- Watchdog, timeout, abort and recovery behavior.

## 8. Pre-silicon verification plan

**Block-level tests**
- Command parser legal/reserved opcodes and malformed lengths.
- DMA alignment, zero length, maximum length, address overflow and page boundary.
- Tensor dimensions, stride, padding, dilation and odd/tail shapes.
- SRAM bank conflicts, arbitration and simultaneous read/write.
- Reset during idle, busy, DMA and completion.
- Clock gating/wakeup and power collapse/recovery.

**System tests**
- CPU cache dirty input / stale output scenarios.
- IOMMU unmapped and permission-denied transactions.
- Multiple concurrent contexts/queues if supported.
- DDR contention with display, camera, audio and CPU masters.
- Interrupt masked, delayed, repeated and cleared-at-boundary cases.
- Thermal/DVFS transitions while work is queued.

**Scoreboard**
Use a bit-accurate or tolerance-defined reference model. For quantized inference, compare exact integer outputs when the rounding/saturation semantics are fully specified; for floating-point or implementation-dependent accumulation, define numerical tolerances and explain why.

### Example assertions (illustrative interface names)

```systemverilog
// A request remains stable while back-pressured.
property req_stable_until_accept;
  @(posedge clk) disable iff (!rst_n)
    req_valid && !req_ready |=> req_valid &&
      $stable({req_addr, req_len, req_id});
endproperty
assert property (req_stable_until_accept);

// Completion must not be reported while the command engine
// still owns an unfinished command (adapt to actual protocol).
```

Do not paste generic assertions into a real testbench without adapting reset, handshake and cancellation semantics to the IP specification.

## 9. Post-silicon bring-up and root-cause method

1. **Power/clock/reset:** verify rails, reference clocks, reset release, isolation and ready/ID registers.
2. **Minimal workload:** run one known-good, small tensor with known expected output.
3. **Memory validation:** test CPU-written input, DMA readback and output visibility; verify IOMMU mappings and cache synchronization.
4. **Command path:** inspect command base/length, alignment, start, busy and completion.
5. **Compute correctness:** compare intermediate/output tensors, not only final application accuracy.
6. **Performance:** record cycles, busy/stall counters, bytes read/written, DDR bandwidth and clock frequency.
7. **Stress:** large tensors, odd dimensions, concurrent masters, repeated runs, suspend/resume and temperature/voltage corners.
8. **Recovery:** inject invalid mapping/timeout where safe; verify fault capture, abort, reset and resource cleanup.

### Audio-silicon diagnostic tie-in

For a DSP/NPU-assisted audio pipeline, timestamp each boundary:
- microphone/ADC capture,
- DMA completion,
- DSP/NPU input-ready,
- accelerator start/end,
- output DMA completion,
- playback FIFO consumption.

A total latency increase can originate from buffering, scheduling or memory contention rather than MAC execution. Use a common timebase or calibrated clock correlation before comparing timestamps across domains.

## 10. Hands-on lab: roofline and tile calculator

Use Python to calculate compute peak, memory roof and utilization. Change MAC count, frequency, bus width, bus clock, efficiency and arithmetic intensity.

```python
macs = 256
freq_hz = 800e6
ops_per_mac = 2

peak_gops = macs * freq_hz * ops_per_mac / 1e9

axi_bytes = 16
axi_hz = 500e6
efficiency = 0.70
effective_gbs = axi_bytes * axi_hz * efficiency / 1e9

arithmetic_intensity = 4.0  # operations per byte
memory_roof_gops = arithmetic_intensity * effective_gbs
achieved_gops = min(peak_gops, memory_roof_gops)

print(f"Peak: {peak_gops:.1f} GOP/s")
print(f"Effective memory: {effective_gbs:.2f} GB/s")
print(f"Bandwidth roof: {memory_roof_gops:.1f} GOP/s")
print(f"Estimated bound: {achieved_gops:.1f} GOP/s")
```

**Expected output**
- Peak: 409.6 GOP/s
- Effective memory: 5.60 GB/s
- Bandwidth roof: 22.4 GOP/s
- Estimated bound: 22.4 GOP/s

**Exercises**
1. Double arithmetic intensity without changing the bus. What is the new roof?
2. Keep arithmetic intensity fixed and double DDR efficiency. What changes?
3. Explain why a 2× MAC increase may show almost no speedup in the given bandwidth-bound example.
4. Add a second competing DMA master and model reduced effective bandwidth.
5. List counters needed to distinguish compute idle, DMA wait and host submission gaps.

## 11. Interview questions with answer checkpoints

| Difficulty | Question | Answer checkpoint |
|---|---|---|
| Basic | CPU vs GPU vs DSP vs NPU? | Flexibility, parallelism, streaming determinism, tensor specialization |
| Basic | What is a MAC? | Multiply plus accumulation; state whether counted as 1 or 2 ops |
| Basic | Why local SRAM? | Reuse, lower energy/latency than repeated DRAM access |
| Basic | What is tiling? | Partition tensors to fit local storage and reuse data |
| Intermediate | What limits realized TOPS? | Compute utilization, data movement, operator coverage, clocks |
| Intermediate | Why command stream? | Compact target-specific work description consumed by control engine |
| Intermediate | What is arithmetic intensity? | Operations per byte moved at a defined memory boundary |
| Intermediate | Why does IOMMU matter? | Isolates and translates device DMA addresses |
| Debug | Output is stale only with cache enabled. Why? | Missing DMA sync, wrong mapping attributes or ownership ordering |
| Debug | Large tensors fail at page boundaries. Why? | Burst/page split, length/address overflow, descriptor boundary handling |
| Senior | How would you prove bandwidth starvation? | Correlate DMA wait/stall counters, DDR traffic, compute busy and achieved throughput |
| Senior | What is the cost of unsupported graph operators? | CPU fallback, extra transfers, layout conversions and synchronization |
| Senior | How do you safely reset an active accelerator? | Stop submissions, quiesce/abort DMA, drain or invalidate work, capture fault, reset, restore context |
| Senior | How do you verify coherency across CPU and accelerator? | Dirty input, stale output, barriers, DMA API and IOMMU/cache attribute tests |

## 12. Normative facts vs implementation examples

- **ISA/specification facts:** RISC-V Vector is a standardized data-parallel ISA extension; it is not itself a dedicated NPU microarchitecture.
- **Documented implementation example:** Google's first-generation TPU paper describes a 65,536-element 8-bit MAC matrix unit and 28 MiB of software-managed on-chip memory.
- **Documented implementation example:** Arm Ethos-U uses a host CPU, DMA, local buffers and a command stream; the exact MAC configuration and command-stream format vary by product generation/configuration.
- **Engineering interpretation:** local memory and data reuse are often central to accelerator efficiency, but the exact cache/scratchpad arrangement is implementation-specific.

## 13. References

1. NVIDIA, [CUDA Programming Guide — GPU evolution and compute programming](https://docs.nvidia.com/cuda/cuda-c-programming-guide/).
2. NVIDIA, [Fermi architecture whitepaper — GPU computing history](https://www.nvidia.com/content/PDF/fermi_white_papers/P.Glaskowsky_NVIDIA%27s_Fermi-The_First_Complete_GPU_Architecture.pdf).
3. Jouppi et al., Google, [In-Datacenter Performance Analysis of a Tensor Processing Unit (ISCA 2017)](https://research.google/pubs/in-datacenter-performance-analysis-of-a-tensor-processing-unit/).
4. Arm, [ML Developers Guide for Cortex-M and Ethos-U](https://documentation-service.arm.com/static/662f63a1f022d5726b45b456).
5. Arm, [Ethos-U55 command stream and programmer's model](https://support.arm.com/documentation/102420/latest/Programmers-model/Command-stream).
6. Arm, [CMSIS Ethos-U integration and runtime flow](https://arm-software.github.io/CMSIS-Ethos-U/main/general/index.html).
7. Arm, [Ethos-U driver interface](https://arm-software.github.io/CMSIS-Ethos-U/main/driver/index.html).
8. RISC-V International, [Vector Extension v1.0](https://docs.riscv.org/reference/isa/unpriv/v-st-ext).
9. Linux kernel, [DRM accelerator subsystem](https://www.kernel.org/doc/html/next/accel/introduction.html).

---

## Lesson takeaway

An accelerator is not just a MAC array. It is a coordinated system of compiler, runtime, command processor, DMA, local SRAM, interconnect, DRAM, interrupts, power management and recovery. Silicon validation must measure the complete data path and prove correctness at ownership, address-translation and memory-coherency boundaries—not merely confirm that arithmetic outputs look plausible.
