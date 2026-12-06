# Session 45 — AI Accelerator Architecture for Transformers: Dataflow, Memory, Runtime and Silicon Performance

**Track:** Phase II — Advanced SoC Architecture and Emerging Silicon Technologies  
**Duration:** 60 minutes  
**Status:** Published curriculum lesson  
**Scope:** Transformer training/inference accelerator architecture from model graph to RTL, package, HBM, compiler, runtime, driver and silicon characterization.

> This is an architecture and engineering lesson, not a claim that one vendor's implementation is universal. Vendor-specific examples are labeled. Numerical examples state assumptions and are not product benchmark results.

## Learning objectives

By the end, you should be able to:
1. Trace a transformer layer through projection GEMMs, attention, normalization and MLP.
2. Explain why prefill and decode have different compute, memory and scheduling profiles.
3. Derive KV-cache capacity, bandwidth, arithmetic intensity and a roofline-style bound.
4. Compare systolic, SIMD/vector and programmable tensor-core-like execution.
5. Design tiling, scratchpad banking, DMA and NoC paths that avoid starvation and bank conflicts.
6. Explain quantization/scaling, sparsity, compiler/runtime/driver contracts and correctness risks.
7. Build a verification and post-silicon plan for throughput, tail latency, power and thermal limits.

## Prerequisites

Sessions 33 (accelerators), 35 (SoC integration), 41 (HBM), 42 (advanced packaging), 43 (coherent NoC) and 44 (RISC-V systems). Familiarity with matrix multiplication, caches, DMA descriptors, interrupts and basic neural-network terminology is assumed.

## 60-minute agenda

| Time | Topic |
|---|---|
| 00–05 | Workload decomposition and historical/design rationale |
| 05–13 | Transformer computation: GEMM, attention, MLP and KV cache |
| 13–22 | Dataflow, tiling, precision and sparsity |
| 22–31 | SRAM/HBM hierarchy, NoC, DMA and package limits |
| 31–38 | Compiler, runtime, firmware and driver contract |
| 38–45 | Performance/energy calculations and scheduling |
| 45–53 | Verification, failure-first debug and silicon characterization |
| 53–60 | Labs, design review and interview checkpoints |

## 1. Why transformer accelerators are different

A transformer layer repeatedly applies large matrix operations, reductions, normalization and data movement. A simplified decoder block contains:
- Q, K and V projections from the input activation;
- attention score computation and softmax;
- weighted value aggregation;
- output projection;
- residual and normalization;
- feed-forward/MLP projections, often with a gated activation.

For a batch of tokens, projection and MLP operations can be represented as GEMMs. Attention has a sequence-dependent interaction: each query attends to allowed keys and combines corresponding values. The accelerator must move weights, activations, intermediate tiles and cached keys/values while keeping compute units occupied.

**Important distinction:** peak multiply-accumulate throughput is not application throughput. A system may be limited by HBM traffic, SRAM capacity, NoC contention, launch overhead, synchronization, sequence lengths, batch composition, thermal throttling or software scheduling.

## 2. Historical and design-rationale timeline

### Sourced history

- **2017:** The Transformer architecture was introduced in *Attention Is All You Need*, replacing recurrence with attention-based sequence processing and enabling highly parallel training. [Paper](https://arxiv.org/abs/1706.03762).
- **2017 onward:** NVIDIA CUTLASS provides composable abstractions for high-performance GEMM and hierarchical tiling/data movement. Its public documentation describes device, kernel, collective, tiled MMA/copy and atom levels. [CUTLASS GEMM API](https://docs.nvidia.com/cutlass/latest/media/docs/cpp/gemm_api_3x.html).
- **2022:** FlashAttention described exact attention using IO-aware tiling to reduce high-bandwidth-memory reads/writes by avoiding materialization of the full attention matrix. [Paper](https://arxiv.org/abs/2205.14135).
- **2023:** FlashAttention-2 improved work partitioning and parallelism. [Paper](https://arxiv.org/abs/2307.08691).
- **9 September 2025:** MLCommons announced MLPerf Inference v5.1, including DeepSeek-R1 reasoning, Llama 3.1 8B and Whisper Large V3 tests, and expanded interactive scenarios. [Announcement](https://mlcommons.org/2025/09/mlperf-inference-v5-1-results/).
- **2025 public vendor example:** NVIDIA's Blackwell architecture brief describes a second-generation Transformer Engine and FP4-oriented scaling techniques. This is a vendor-described feature, not a universal accelerator requirement. [Architecture brief](https://resources.nvidia.com/en-us-blackwell-architecture).

### Design rationale and trade-offs

The original bottleneck changed over time:
1. Early neural accelerators emphasized multiply-accumulate throughput and weight reuse.
2. Larger models exposed external-memory capacity and bandwidth constraints.
3. Attention exposed intermediate-matrix traffic and sequence scaling.
4. Inference exposed KV-cache capacity, decode latency, batching and tail-latency constraints.
5. Quantization and sparsity increase effective work per byte only when hardware, compiler and numerical behavior support them efficiently.

Two broad architectural approaches:

| Strategy | Strengths | Costs/risks |
|---|---|---|
| Fixed-function/systolic dataflow | Dense GEMM efficiency, predictable local reuse, high utilization for regular shapes | Shape sensitivity, difficult support for irregular attention, costly redesign as operators evolve |
| Programmable SIMD/vector/tensor execution | Flexibility, easier operator fusion and irregular workloads | Instruction/control overhead, register pressure, compiler complexity and potentially lower peak density |

A practical design often combines a dense matrix engine with vector/scalar units, DMA engines, local SRAM and programmable control. The right balance depends on workload mix, power envelope, software maturity and product lifetime.

## 3. Transformer computation and dataflow

### Decoder-layer conceptual path

```mermaid
flowchart TD
  X[Input tokens / activations] --> N1[Normalization]
  N1 --> QKV[Q K V projection GEMMs]
  QKV --> A[Attention score and mask]
  A --> S[Softmax / normalization]
  S --> AV[Weighted value aggregation]
  AV --> O[Output projection]
  O --> R1[Residual]
  R1 --> N2[Normalization]
  N2 --> M1[MLP up / gate projections]
  M1 --> ACT[Activation / gating]
  ACT --> M2[MLP down projection]
  M2 --> R2[Residual output]
```

For one head, scaled dot-product attention is:

[
Attention(Q,K,V)=softmax(QK^T/sqrt{d_k}+Mask)V
]

where the mask enforces causal or application-specific visibility. Multi-head attention repeats this across heads; grouped-query or multi-query variants share K/V heads among multiple query heads.

### Prefill versus decode

- **Prefill:** processes many prompt tokens. Matrix dimensions are larger; compute parallelism is abundant. Attention may have substantial quadratic sequence work for dense causal attention.
- **Decode:** commonly generates one or a few tokens per sequence step. Weight and KV-cache reads can dominate. Batch scheduling and memory bandwidth strongly affect tokens/s and per-token latency.
- **Continuous batching:** admits and retires sequences dynamically. It improves utilization but creates variable-length memory access, allocator pressure and fairness challenges.

Do not report one aggregate tokens/s number without stating prompt length, output length, batch/concurrency, quantization, accuracy constraints, warmup, power mode and latency percentile.

## 4. KV cache: capacity is an architecture parameter

For a decoder model, a first-order KV-cache capacity estimate is:

[
Bytes_{KV}=2 	imes L 	imes B 	imes S 	imes H_{kv} 	imes D_h 	imes BytesPerElement
]

Assumptions:
- 2 represents key and value;
- L is layer count;
- B is number of resident sequences;
- S is cached tokens per sequence;
- Hkv is number of K/V heads;
- Dh is head dimension;
- element size is the stored cache precision.

**Worked example (illustrative):** L=32, B=8, S=8192, Hkv=8, Dh=128, BF16=2 bytes.

[
2 	imes 32 	imes 8 	imes 8192 	imes 8 	imes 128 	imes 2
= 8,589,934,592 bytes approx 8 GiB
]

This excludes allocator metadata, alignment, fragmentation, temporary buffers, replication and implementation-specific layout. A full multi-head K/V cache with more K/V heads would be larger; grouped-query attention reduces it.

**Engineering consequence:** cache capacity competes with weights, activations, runtime workspaces and other tenants. A capacity planner must consider maximum context, concurrency, cache precision, fragmentation and admission policy together.

### Cache layout choices

- Contiguous per-sequence allocation: simple address arithmetic and efficient long contiguous access, but growth/compaction can be difficult.
- Paged/block allocation: supports dynamic sequence growth and sharing/reuse of blocks, but adds page-table/indirection overhead, fragmentation and allocator synchronization.

Test block-boundary crossings, sequence cancellation, prefix sharing, eviction, reuse-after-free and device reset during outstanding writes.

## 5. Attention implementation: materialize or stream

A naive implementation materializes score/probability matrices. For sequence length S, one head's score matrix has S² elements. This can cause large temporary storage and repeated memory traffic.

An IO-aware tiled algorithm processes query/key/value blocks, maintains online softmax statistics and avoids writing the entire score matrix to external memory. FlashAttention is an algorithmic example; it does not change the mathematical attention result, though finite-precision order can change rounding.

**Trade-off:** streaming/tiled attention reduces external-memory traffic but requires careful tile sizing, synchronization, online normalization and handling of masks/variable lengths. A simple materialized path can be easier to validate and may be acceptable for short sequences or small matrices.

## 6. Matrix engine and tiling

For GEMM (C_{M	imes N}=A_{M	imes K}B_{K	imes N}), a tile computes (C_{Bm	imes Bn}) while iterating over K chunks of Bk.

A representative hierarchy:
- HBM/LPDDR: model weights, large KV cache and persistent tensors;
- shared LLC or system cache (if present): cross-engine reuse;
- accelerator-local SRAM/scratchpad: tiles, accumulators, staging buffers;
- register files: operands, fragments and accumulators;
- MAC/tensor array: dense multiply-accumulate execution.

```mermaid
flowchart LR
  H[HBM / external memory] <-->|DMA bursts| S[On-chip SRAM banks]
  S <-->|banked operand feeds| T[Tensor / systolic array]
  S <-->|vector loads/stores| V[Vector and scalar units]
  C[Command processor / scheduler] --> D[DMA engines]
  C --> T
  C --> V
  T --> S
  V --> S
  S <--> N[NoC / shared cache]
```

### Tile selection

Larger tiles improve reuse and amortize address/control overhead, but consume more SRAM/registers and may reduce occupancy. Smaller tiles improve flexibility and concurrent residency but increase transfer overhead and edge waste.

For a tile, estimate:
- bytes loaded for A and B;
- bytes written for C;
- accumulator storage;
- bank conflicts and port demand;
- number of concurrent resident tiles;
- alignment and tail handling for dimensions not divisible by tile sizes.

### Non-obvious challenge 1 — SRAM bank conflict despite adequate aggregate bandwidth

A design can have enough theoretical SRAM bytes/cycle but still stall because operand strides map multiple lanes to the same bank.

**Approach:** derive bank index from address/word size, sweep representative tensor strides, and measure per-bank conflict counters. Compare XOR-based bank hashing, padding and compiler-controlled swizzles. Hashing may reduce pathological conflicts but complicates debug and address reasoning; padding costs capacity. Validate with adversarial strides and real model shapes.

## 7. Precision, quantization and numerical correctness

Common formats include FP32, TF32-like modes, FP16, BF16, FP8 variants and low-bit integer/float formats. Exact support, rounding, accumulation precision, saturation and scaling are implementation-specific.

Quantization may use:
- per-tensor scales;
- per-channel scales;
- group/block scales;
- dynamic activation scaling;
- mixed-precision accumulation.

A lower bit-width reduces operand storage and potentially memory traffic, but scale metadata, outliers, conversion cost and accuracy loss matter. For an N-bit payload, ideal raw storage is N/8 bytes per value; actual storage includes scale/zero-point metadata, padding and alignment.

**Validation must include:** calibration distribution shift, rare outliers, long-context drift, accumulation overflow, saturation, NaN/Inf behavior, deterministic replay and task-level accuracy. Peak low-precision TOPS must never be compared directly with higher-precision measured application throughput without explaining precision and sparsity assumptions.

### Non-obvious challenge 2 — locally acceptable quantization causes long-horizon quality collapse

Layer-level error may appear small but repeated autoregressive steps can amplify small logit changes, changing token choices and later context.

**Approach:** compare layerwise tensor error, logit divergence, token-level agreement and task metrics across prompt/context lengths. Use mixed precision selectively for sensitive layers or outlier channels. Cost: more formats/scales and slower kernels. Validate with fixed seeds plus representative prompts and long generations; do not infer quality from one calibration set.

## 8. Sparsity: only useful if the whole path agrees

Unstructured sparsity reduces nonzero count but needs indices/metadata and irregular gathers. Structured sparsity can map more cleanly to hardware but constrains pruning/model structure.

Compare:
- dense execution with predictable bandwidth and utilization;
- structured sparse execution with compressed metadata and specialized compute;
- dynamic sparse execution with runtime discovery and potentially high control overhead.

A nominal 50% zero count does not imply 2× speedup. Measure useful operations, metadata bytes, load imbalance, decoder overhead and end-to-end latency.

## 9. NoC, DMA and memory system

Accelerator traffic classes compete:
- weights streamed from HBM;
- activations and partial sums;
- KV-cache reads/writes;
- command and descriptor fetches;
- output tensors and host-visible status;
- telemetry and debug traffic.

A single best-effort virtual channel can allow bulk weight traffic to block latency-sensitive completion or cache requests. Separate traffic classes and QoS may help, but excessive reservation wastes bandwidth and can create starvation elsewhere.

DMA descriptor contract should define:
- source/destination address spaces and IOVA;
- byte count, alignment, stride and tensor layout;
- format/quantization metadata;
- ownership and completion semantics;
- error, timeout, cancellation and reset behavior;
- cache maintenance/coherency requirements.

Never assume a DMA engine is coherent merely because the CPU and accelerator share physical DRAM. Specify whether buffers are coherent, non-coherent with explicit cache maintenance, or managed by an IOMMU/SMMU.

### Non-obvious challenge 3 — completion interrupt precedes data visibility

A completion bit may become visible before writes are globally observable if the implementation or software contract lacks correct ordering.

**Approach:** define the completion ordering contract, use appropriate interconnect barriers/fences and coherent or explicit cache synchronization. Verify with litmus tests that poll completion then consume output under CPU cache pressure. Trade-off: stronger ordering may reduce throughput; use the narrowest correct fence and document it.

### Non-obvious challenge 4 — thermal throttling creates a positive feedback loop

A scheduler increases batch size to improve throughput; higher utilization increases power and temperature; throttling reduces frequency; longer execution extends high activity and worsens tail latency.

**Approach:** feed temperature, power and throttling state into admission control. Compare fixed batch, thermal-aware batch and token-budget policies. Validate with sustained workloads and controlled ambient/cooling conditions. Avoid using a short burst benchmark as a sustained-performance claim.

## 10. Clock, reset, power and package interactions

- Separate compute, NoC, SRAM and memory-interface clock domains where justified; define CDC protocols and reset release dependencies.
- DVFS must coordinate voltage/frequency operating points, PLL lock, timing closure, memory interface limits and software-visible performance state.
- Clock gating must not strand outstanding DMA or partial tensor operations.
- Power collapse requires save/restore or explicit invalidation for command queues, SRAM contents, cache metadata, KV cache and in-flight completion state.
- HBM and accelerator package thermal coupling can throttle memory and compute together. Session 41/42 package lessons apply directly.
- Emergency thermal reset must preserve enough always-on status to distinguish thermal trip, watchdog, software reset and brownout.

A safe quiesce sequence is conceptually: stop new submissions → drain/abort accepted work according to contract → stop DMA → flush or invalidate required state → isolate → gate clocks/remove power. The exact sequence is implementation-defined and must be validated against reset/power intent.

## 11. Compiler, runtime, firmware and driver contract

```mermaid
flowchart TD
  M[Model graph / framework] --> C[Compiler: graph lowering, fusion, layout, quantization]
  C --> B[Binary kernels and command streams]
  R[Runtime: memory pools, batching, scheduling] --> D[Driver API]
  B --> D
  D --> F[Firmware / command processor]
  F --> Q[Queues, DMA and tensor engine]
  Q --> H[HBM / SRAM / NoC]
  H --> I[Completion, fault and telemetry]
  I --> D
  D --> R
```

Contracts to freeze and version:
- supported operator shapes, layouts and dtypes;
- alignment, tiling and scratchpad constraints;
- command format and ABI version;
- firmware compatibility and feature discovery;
- memory registration, IOMMU mapping and lifetime;
- timeout, cancellation and reset semantics;
- error codes, fault address and recovery policy;
- performance counters and thermal/power telemetry.

**Register model:** use documented implementation-specific register maps only. At architecture level, expect groups for identity/capabilities, queue base/size/doorbell, completion, fault status/address, interrupt mask/status, reset, power/clock state and performance counters. Do not infer offsets or reset values from another vendor.

## 12. Performance calculations

### A. Dense GEMM operation count

For (C_{M	imes N}=A_{M	imes K}B_{K	imes N}), conventional operation accounting is approximately (2MNK) FLOPs (one multiply plus one add per element). Some vendors count MACs rather than FLOPs; state the convention.

Example: M=4096, N=4096, K=4096:

[
2 	imes 4096^3 = 137,438,953,472 approx 137.4 GFLOP
]

This is mathematical work, not elapsed time.

### B. Ideal weight traffic for one GEMM

Assume A and B are BF16 (2 bytes/element), C is BF16, no cache reuse outside this operation, and each matrix is transferred once:

[
Bytes approx 2MK + 2KN + 2MN
]

For 4096³, approximately 100.7 MB decimal. Arithmetic intensity is roughly 137.4 GFLOP / 100.7 MB ≈ 1,365 FLOP/byte. Actual traffic can be higher due to rereads, spills, padding and intermediate writes, or lower due to reuse/fusion and cache residency.

### C. Roofline bound

[
Performance leq min(PeakCompute, Bandwidth 	imes ArithmeticIntensity)
]

Assume an illustrative accelerator peak of 500 TFLOP/s and sustained memory bandwidth of 3 TB/s. At 100 FLOP/byte, bandwidth bound is 300 TFLOP/s; at 300 FLOP/byte it is 900 TFLOP/s, so compute peak limits at 500 TFLOP/s. These are hypothetical values, not a product specification.

### D. Decode KV read lower bound

Assume the 8 GiB KV cache from Section 4 is read once per generated token for a single decode step across eight resident sequences. At 3 TB/s sustained bandwidth, the ideal transfer lower bound is:

[
8 GiB / 3 TB/s approx 2.86 ms
]

This is an intentionally simplified aggregate lower bound. Real access may be lower/higher depending on batching, cache residency, GQA, layout, compression, bandwidth sharing, memory efficiency and whether all cached data is read. It excludes compute and synchronization. Do not convert this into a promised token latency.

### E. Tokens/s versus latency

For a batch producing B tokens over interval T, aggregate throughput is B/T tokens/s. Per-request inter-token latency and time-to-first-token are separate metrics. Report p50/p95/p99, concurrency, input/output lengths, warm/cold state, power/thermal steady state and quality/precision.

## 13. Failure signatures and debug

| Symptom | Candidate layers | Discriminating experiment |
|---|---|---|
| High TOPS counter, low tokens/s | launch overhead, memory, synchronization, low occupancy | isolate GEMM; compare kernel time with end-to-end trace |
| Prefill fast, decode slow | KV bandwidth/layout, small GEMM utilization, scheduler | sweep context and batch independently |
| Only long context fails | KV allocator, address width, page boundary, accumulation/numerics | boundary tests; replay with reduced context and guarded buffers |
| Rare wrong output | race, stale cache, quantization overflow, uninitialized SRAM | deterministic replay, poison buffers, high-precision reference |
| Throughput falls after minutes | thermal, power limit, HBM throttling | log clocks/temperature/power and repeat with cooling |
| Hang after reset | orphaned DMA, queue ownership, firmware/driver epoch mismatch | inject reset at every command phase; inspect queue generation |
| One model shape is slow | tiling, bank conflicts, padding, compiler fallback | correlate shape metadata, selected kernel and bank counters |
| Data corruption under CPU load | IOMMU, cache coherency, completion ordering | CPU/accelerator litmus tests with cache pressure |

### Failure-first debug order

1. Preserve logs and reset/power/thermal cause before clearing status.
2. Identify model, graph, compiler build, firmware, driver and device revision.
3. Separate time-to-first-token, prefill, decode and queue wait.
4. Check command completion, DMA errors, IOMMU faults and memory ownership.
5. Correlate NoC stalls, HBM bandwidth, SRAM conflicts, occupancy and clocks.
6. Reproduce with deterministic inputs and a high-precision software reference.
7. Change one variable at a time; retain a known-good baseline.

## 14. Pre-silicon verification strategy

- Reference-model scoreboards for GEMM, attention, masks, softmax and quantization.
- Random shapes including M/N/K tails, zero dimensions where legal, odd strides and misalignment.
- SVA for descriptor ownership, queue bounds, completion ordering and no duplicate completion.
- Backpressure at every DMA/NoC boundary; verify no dropped/duplicated beats.
- Reset and power fault injection during command fetch, DMA, compute, writeback and interrupt.
- ECC/parity injection in SRAM and metadata; validate containment and error reporting.
- Formal properties for queue pointer safety, deadlock freedom under stated fairness assumptions and isolation between tenants.
- CDC/RDC and low-power intent checks.
- Performance tests with simultaneous CPU, display, camera, network and HBM traffic.

Coverage should cross operator shape × dtype × layout × alignment × cache state × queue depth × reset phase × backpressure × power state.

## 15. Post-silicon bring-up and characterization

1. Confirm rails, reference clocks, reset release, PLL lock and device identity.
2. Validate SRAM BIST/ECC, DMA loopback and interrupt path before model execution.
3. Run small deterministic GEMM and compare against trusted reference.
4. Validate attention masks, softmax stability and long-sequence correctness.
5. Verify HBM training/health and measure bandwidth with controlled access patterns.
6. Characterize prefill and decode separately across context, batch and concurrency.
7. Run sustained thermal soak and correlate clocks, voltage, temperature and throttling.
8. Stress CPU/accelerator shared memory, IOMMU isolation and reset recovery.
9. Capture counters and traces with low observer effect; compare instrumented and uninstrumented runs.
10. Publish reproducible results with exact software, firmware, model, precision and system configuration.

## 16. Practical labs

### Lab 1 — Transformer arithmetic worksheet
Calculate QKV projection and MLP GEMM dimensions for a decoder layer. Estimate operation count and tensor bytes. Compare prefill and single-token decode.

### Lab 2 — KV-cache capacity planner
Implement the Section 4 formula. Sweep layer count, GQA ratio, context length, concurrency and cache dtype. Add allocator overhead and fragmentation as explicit parameters.

### Lab 3 — Tiling experiment
Use a CPU/GPU GEMM implementation or simulator. Sweep tile sizes; measure runtime, memory traffic, occupancy and tail waste. Explain why the largest tile is not always best.

### Lab 4 — Attention IO experiment
Compare a materialized attention reference with a tiled/streaming implementation. Verify output tolerance and count intermediate bytes. Include causal masks and non-multiple tile lengths.

### Lab 5 — DMA ordering and reset campaign
Build a producer/consumer test: CPU submits descriptors, accelerator writes output and completion, CPU consumes output. Add cache pressure, delayed writes and reset injection. Prove no stale output is accepted.

### Lab 6 — Roofline and thermal characterization
Plot measured kernel performance against arithmetic intensity. Repeat short burst and sustained workloads; record thermal steady state and p95/p99 latency.

## 17. Interview questions with answer checkpoints

1. **Why can an accelerator with high peak TOPS deliver poor tokens/s?**  
   Checkpoint: memory bandwidth, KV reads, utilization, launch/sync overhead, shape, batching, thermal and software.

2. **Why are prefill and decode different?**  
   Checkpoint: large parallel prompt processing versus incremental token generation with KV-cache reads and small GEMMs.

3. **How do you estimate KV-cache capacity?**  
   Checkpoint: layers × batch × sequence × KV heads × head dimension × element bytes × 2, with layout/metadata overhead.

4. **Why does GQA reduce KV-cache pressure?**  
   Checkpoint: fewer K/V heads shared across query heads; quantify ratio and verify model semantics.

5. **What does FlashAttention optimize?**  
   Checkpoint: IO/memory traffic via tiling and online softmax, not a different attention equation.

6. **When is systolic dataflow preferable to programmable vector execution?**  
   Checkpoint: regular dense shapes and reuse versus irregular operators and flexibility.

7. **Why can a larger GEMM tile reduce performance?**  
   Checkpoint: SRAM/register footprint, occupancy, bank conflicts, edge waste.

8. **Why does 4-bit quantization not guarantee 4× speedup?**  
   Checkpoint: metadata, scale conversion, unsupported kernels, bandwidth/compute balance and accuracy constraints.

9. **How would you validate structured sparsity?**  
   Checkpoint: actual supported pattern, metadata overhead, utilization, accuracy and end-to-end speed.

10. **What is the danger of reporting peak TOPS as application performance?**  
    Checkpoint: theoretical arithmetic rate ignores data movement, non-GEMM work, utilization and system overhead.

11. **How can completion ordering corrupt output?**  
    Checkpoint: completion observed before writes are visible; specify fence/coherency contract and test litmus cases.

12. **What must survive or be invalidated on accelerator reset?**  
    Checkpoint: queues, DMA ownership, cache/KV metadata, command epochs, interrupts, in-flight operations and error cause.

13. **How do you distinguish HBM bandwidth saturation from SRAM bank conflicts?**  
    Checkpoint: correlate external memory counters with bank conflict/stall counters and controlled traffic patterns.

14. **Why measure p99 latency and sustained performance?**  
    Checkpoint: batching, contention, thermal/power throttling and sequence variance affect service-level behavior.

15. **What software ABI must be versioned?**  
    Checkpoint: command format, capabilities, tensor layouts/dtypes, memory mapping, queue semantics, firmware and error recovery.

## 18. Design review checklist

- [ ] Model shapes and target workloads are explicit.
- [ ] Prefill, decode and mixed traffic have separate budgets.
- [ ] Peak, sustained and measured performance are clearly distinguished.
- [ ] KV-cache sizing includes concurrency and fragmentation.
- [ ] Tile/precision/sparsity choices are validated for accuracy.
- [ ] SRAM bank mapping and NoC QoS are measured under contention.
- [ ] DMA coherency and completion ordering are specified.
- [ ] Compiler/runtime/firmware/driver ABI is versioned.
- [ ] Reset, timeout, cancellation and power collapse are tested.
- [ ] Thermal steady-state and p99 latency are characterized.
- [ ] Telemetry is sufficient without materially perturbing execution.
- [ ] Security isolation and multi-tenant memory ownership are verified.

## References and source discipline

1. Vaswani et al., *Attention Is All You Need* (2017): https://arxiv.org/abs/1706.03762
2. Dao et al., *FlashAttention: Fast and Memory-Efficient Exact Attention with IO-Awareness* (2022): https://arxiv.org/abs/2205.14135
3. Dao, *FlashAttention-2* (2023): https://arxiv.org/abs/2307.08691
4. NVIDIA CUTLASS documentation, GEMM API and hierarchical decomposition: https://docs.nvidia.com/cutlass/latest/media/docs/cpp/gemm_api_3x.html
5. PyTorch scaled dot-product attention API and backend selection: https://docs.pytorch.org/docs/stable/generated/torch.nn.functional.scaled_dot_product_attention.html
6. MLCommons, MLPerf Inference v5.1 results announcement (9 Sep 2025): https://mlcommons.org/2025/09/mlperf-inference-v5-1-results/
7. NVIDIA Blackwell architecture technical brief (vendor-published implementation claims): https://resources.nvidia.com/en-us-blackwell-architecture

**Evidence labels:** papers describe algorithms; CUTLASS/PyTorch describe public software APIs; MLPerf describes benchmark methodology/results; vendor architecture briefs describe vendor claims. The numerical examples above are engineering calculations with stated assumptions, not measured accelerator results. Register offsets, proprietary microarchitecture and undocumented implementation behavior are intentionally not asserted.
