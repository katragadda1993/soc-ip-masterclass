# Upstream and Architecture Trend Watch

**Updated:** 2026-12-04  
**Scope:** Publicly documented accelerator architecture and software integration trends relevant to Session 33.

## 1. GPU programmability became a general compute platform

NVIDIA's public CUDA programming guide describes the transition from fixed-function graphics toward programmable pipeline stages and CUDA's 2006 introduction. The architectural trend is the separation of highly parallel compute from graphics-only APIs, while retaining a host CPU and explicit memory/programming model.

Source: [CUDA Programming Guide — Introduction](https://docs.nvidia.com/cuda/cuda-c-programming-guide/)

## 2. Domain-specific inference accelerators optimize data movement as well as arithmetic

The 2017 Google TPU paper documents a first-generation inference ASIC deployed in 2015, with a 65,536-element 8-bit MAC matrix unit and 28 MiB of software-managed on-chip memory. Its analysis emphasizes deterministic execution and the role of on-chip storage. These figures describe that published generation, not current products or a universal NPU design.

Source: [Jouppi et al., In-Datacenter Performance Analysis of a Tensor Processing Unit](https://research.google/pubs/in-datacenter-performance-analysis-of-a-tensor-processing-unit/)

## 3. Embedded NPU integration is compiler/runtime/driver co-design

Arm's Ethos-U public integration material describes graph partitioning, target-specific Vela compilation, command streams, runtime-provided memory-region bases, driver submission, DMA, completion/fault interrupts and PMU access. The key integration trend is that model compilation and tensor placement are part of the hardware performance contract.

Sources:
- [CMSIS Ethos-U integration guide](https://arm-software.github.io/CMSIS-Ethos-U/main/general/index.html)
- [Ethos-U driver interface](https://arm-software.github.io/CMSIS-Ethos-U/main/driver/index.html)
- [Ethos-U command stream](https://support.arm.com/documentation/102420/latest/Programmers-model/Command-stream)

## 4. Linux accelerator device support is becoming more explicit

The Linux kernel documents a DRM accelerator subsystem for compute devices, separate from display and render-node roles. Driver interfaces and subsystem status evolve; consult the target kernel version rather than assuming a new upstream API exists in an older product kernel.

Source: [Linux accelerator subsystem introduction](https://www.kernel.org/doc/html/next/accel/introduction.html)

## Engineering implications for silicon teams

- Record command submission gaps separately from device busy time.
- Measure bytes and stalls at each memory boundary, not only peak TOPS.
- Validate cache ownership and IOMMU mappings with negative tests.
- Preserve intermediate tensor dumps and compiler/runtime version metadata for reproducibility.
- Test unsupported-operator fallback and CPU/accelerator synchronization.
- Characterize thermal/DVFS effects under sustained workloads.

**Evidence discipline:** This file summarizes public documentation. It does not claim access to proprietary vendor roadmaps or unpublished implementation details.
