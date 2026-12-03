# Accelerator IP Interview Bank — Lesson 33

Additions for Session 33. Questions are intentionally implementation-neutral unless a named public architecture is specified.

| ID | Level | Category | Question | Answer checkpoints |
|---|---|---|---|---|
| ACC-001 | Basic | Fundamentals | When would you choose a CPU, GPU, DSP, NPU or fixed-function engine? | Control-flow flexibility; data parallelism; deterministic streaming; tensor operator fit; area/power; software maturity; latency target. |
| ACC-002 | Basic | Compute | What is a MAC and why do TOPS figures differ between vendors? | Multiply-accumulate; clarify whether one MAC counts as one or two operations; precision, sparsity and clock assumptions. |
| ACC-003 | Basic | Memory | Why does an accelerator need local SRAM? | Reduce external traffic; reuse operands; predictable bandwidth/energy; capacity and banking constraints. |
| ACC-004 | Basic | Architecture | What does tiling mean in a matrix or convolution engine? | Partition tensors to fit local buffers; reuse; handle tails, padding, stride and layouts. |
| ACC-005 | Intermediate | Dataflow | Explain systolic-array dataflow. | Neighbor-to-neighbor operand movement; local partial sums; reuse; utilization/tail trade-offs. |
| ACC-006 | Intermediate | Software | What is a compiled accelerator command stream? | Target-specific operation/data-movement sequence; host provides region bases; architecture/version coupling; not a portable ISA unless specified. |
| ACC-007 | Intermediate | DMA | What information must a DMA engine validate before fetching a tensor? | Address/IOVA, length, alignment, bounds, permissions, overflow, page/burst boundaries and region ownership. |
| ACC-008 | Intermediate | Coherency | Why is a CPU memory barrier not a substitute for DMA cache synchronization? | Ordering does not clean dirty cache lines or invalidate stale lines; use platform DMA mapping/sync APIs. |
| ACC-009 | Intermediate | Performance | Define arithmetic intensity and explain the roofline bound. | Operations per byte at a specified memory boundary; min(compute peak, AI × bandwidth). |
| ACC-010 | Debug | Memory | Inference output is intermittently stale only when CPU caches are enabled. How do you isolate it? | Compare coherent/noncoherent mappings; inspect DMA API ownership transitions; cache clean/invalidate; descriptor ordering; reproduce with dirty input/stale output. |
| ACC-011 | Debug | Addressing | Large tensors fail at 4-KiB boundaries but small tensors pass. What do you inspect? | Burst splitting, page crossing, descriptor length, address truncation, IOMMU page mappings, alignment and boundary assertions. |
| ACC-012 | Debug | Performance | PMU reports low MAC utilization while DDR bandwidth is near its limit. What is your hypothesis? | Memory-bound workload; insufficient tiling/reuse; contention; inefficient bursts; layout conversion; verify counters and bytes at each memory level. |
| ACC-013 | Senior | Integration | Design a safe accelerator reset while jobs and DMA are active. | Stop submissions; quiesce/abort; drain or invalidate in-flight transactions; capture fault state; synchronize IRQ; reset; restore IOMMU/context; release buffers only after ownership ends. |
| ACC-014 | Senior | Architecture | A new NPU doubles MAC count but benchmark speed improves by only 5%. Explain. | Bandwidth roof, low operator coverage, tile inefficiency, host gaps, memory contention, thermal/DVFS throttling and precision mismatch. |
| ACC-015 | Senior | Verification | How do you verify CPU/accelerator coherency and isolation? | Dirty CPU input, stale CPU output, IOMMU deny/unmapped tests, security attributes, DMA boundary tests, randomized concurrency and fault recovery. |
| ACC-016 | Senior | System | How would you distinguish compute time from submission and memory-wait time? | Common timestamp source; host submit/start/end/IRQ markers; PMU busy/stall counters; DDR/NoC counters; separate CPU fallback intervals. |

## Cross-track prompts

- Relate NPU input/output DMA ownership to the Ethernet RX descriptor ownership model.
- Compare audio DSP real-time deadlines with throughput-oriented NPU scheduling.
- Explain how camera ISP line buffers and NPU tensor SRAM solve related data-locality problems.
- Use CoreSight or system trace to correlate an accelerator fault with an IOMMU abort and interrupt.
