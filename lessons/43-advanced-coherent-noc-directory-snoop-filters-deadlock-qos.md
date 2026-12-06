# Session 43 — Advanced Coherent NoC: Distributed Home Agents, Directory/Snoop Filters, Deadlock, QoS and Multi-Die Coherence

> **Track:** Phase II — Advanced SoC Architecture and Emerging Silicon Technologies  
> **Duration:** 60 minutes  
> **Level:** Advanced architecture, RTL, verification and post-silicon engineering  
> **Prerequisites:** Sessions 08, 10, 13, 24, 35–37, 39–42. Understand AXI, cache states, DMA, address mapping, CXL/UCIe and package-level constraints.

## 1. Learning objectives

By the end of this session, you should be able to:

1. Partition a coherent address space across distributed home agents (HAs) and explain why address ownership is also an ordering boundary.
2. Compare broadcast snooping, directory-based coherence and filtered/directory hybrids.
3. Explain request, snoop, response and data paths, including transient states and transaction tracking.
4. Design a virtual-channel (VC) and buffer policy that avoids protocol/network deadlock, not merely routing deadlock.
5. Analyze head-of-line blocking, credit starvation, congestion, fairness and QoS under mixed CPU/GPU/DMA traffic.
6. Build a latency and bandwidth model and interpret useful NoC performance counters.
7. Plan verification and silicon experiments for reset, retry, stale-directory, multi-die and degraded-network failures.

## 2. Sixty-minute agenda

| Time | Topic |
|---:|---|
| 0–6 min | Why coherent NoCs evolved; historical/design rationale |
| 6–14 min | Topology, nodes, home agents and address ownership |
| 14–23 min | Directory/snoop-filter operation and transaction state |
| 23–32 min | Routing, virtual networks, credits and deadlock |
| 32–39 min | QoS, congestion, fairness and latency calculations |
| 39–46 min | Multi-die coherence, clock/reset/power and integration |
| 46–54 min | Verification plan, failure signatures and silicon debug |
| 54–60 min | Labs, design review questions and answer checkpoints |

## 3. Historical and design rationale

### 3.1 The original problem

Early shared-memory multiprocessors could broadcast an invalidate or read request to every cache. This is conceptually simple and can be fast for a small number of agents. As core counts, accelerators and memory controllers increased, the number of potential snoop destinations and response traffic grew. A centralized shared bus also became a bandwidth and electrical scalability bottleneck.

The industry therefore separated two concerns:

- **Coherence:** who owns a line, who may cache it, and how a read/write is serialized.
- **Transport:** how requests, snoops, data and acknowledgements move through a scalable fabric.

A coherent NoC is not simply an AXI crossbar with extra message types. It is a distributed transaction system with resource dependencies and ordering rules.

### 3.2 Dated public milestones and evidence

- **1990s–2000s:** directory protocols and scalable multiprocessor interconnects became established research and commercial approaches as shared-bus snooping limits became more important. This is broad historical context, not a claim that one date or paper invented directory coherence.
- **2014 onward:** Arm's AMBA 5 CHI introduced a packet-based, layered coherent hub interface with Home Nodes coordinating requests, snoops and memory access. The public CHI specification describes configurable topology and snoop-filter/directory-based scaling. [Arm CHI architecture specification](https://documentation-service.arm.com/static/5f914ecbf86e16515cdc2b4d)
- **2017–2021 public CHI revisions:** Arm's public CHI material describes request, home and subordinate node roles, QoS, retry, data forwarding and power-aware signaling. [Arm, Learn the architecture — Introducing AMBA CHI](https://documentation-service.arm.com/static/63299d8f2541e15bcc229c49)
- **2021 public CHI examples:** CHI documentation describes direct cache transfer and direct memory transfer as ways to remove a data-forwarding hop where supported. [Arm CHI specification excerpt](https://documentation-service.arm.com/static/6295e03db334256d9ea8ae86)
- **2024:** Arm published the AMBA CHI Chip-to-Chip architecture, extending coherent interface concepts across chip boundaries. Its public text describes explicit coherency connect/disconnect states. [Arm CHI C2C specification](https://documentation-service.arm.com/static/691c2cfd69f16e048ca621a4)
- **Current public document index:** Arm's CHI specification page lists Issue H as the latest listed issue at the time of preparation. Always check the live index and errata before a design freeze. [Arm CHI specification and issue index](https://support.arm.com/documentation/ihi0050/h/?sc_lang=en)

### 3.3 Keep evidence categories separate

**Architectural/specification facts:** CHI defines protocol roles and transaction behavior. The exact requirements are those in the applicable licensed specification issue and errata, not this tutorial.

**Public implementation examples:** Arm's CCN documentation describes a fully coherent Home Node with a Point of Serialization/Point of Coherency and a snoop filter that can convert broadcasts into directed snoops. [Arm CCN-508 HN-F description](https://developer.arm.com/documentation/100020/0001/functional-description/about-the-functions/fully-coherent-home-node?lang=en)

**Open-source modeling examples:** gem5 Ruby separates coherence protocol state machines, cache structures and network topology; it includes CHI protocol modeling and Garnet network models. [gem5 Ruby](https://www.gem5.org/documentation/general_docs/ruby/) [gem5 interconnection network](https://www.gem5.org/documentation/general_docs/ruby/interconnection-network/)

**Engineering interpretation:** a distributed HA is attractive when bandwidth and physical locality matter, but it increases the number of independent queues, clocks, reset domains and failure-containment boundaries. The correct choice depends on workload locality, topology and verification budget.

### 3.4 Why the architecture changed

| Strategy | Strength | Cost / failure exposure |
|---|---|---|
| Broadcast snoop | Simple directory-free lookup; good for small clusters | Snoop fanout, response bandwidth and power scale poorly |
| Central directory | Clear ownership point and straightforward serialization | Central hotspot, long physical wires and queue concentration |
| Distributed directory/HA | Localized bandwidth and address ownership | Hashing/placement complexity, cross-HA traffic, distributed reset/recovery |
| Snoop filter + directory | Avoids many unnecessary snoops while retaining flexible cache placement | Filter false positives cost bandwidth; false negatives are correctness bugs |

Do not assume a snoop filter may produce false negatives. A conservative filter may produce false positives (extra snoops) but must not omit a potentially cached sharer unless the protocol has another correctness mechanism.

## 4. System architecture and node roles

A generic coherent fabric has request nodes, home nodes and subordinate nodes. Names vary across protocols and vendors; do not map a generic block name directly to a specific CHI node type without checking the chosen interface.

```mermaid
flowchart LR
  subgraph Requesters
    C0["CPU cluster 0<br/>private caches"]
    C1["CPU cluster 1<br/>private caches"]
    GPU["GPU / NPU"]
    IO["I/O coherent DMA"]
  end
  subgraph Fabric["Coherent NoC"]
    R0["Router R0"]
    R1["Router R1"]
    R2["Router R2"]
    R3["Router R3"]
  end
  subgraph Homes["Distributed home agents"]
    H0["HA0<br/>directory + ordering"]
    H1["HA1<br/>directory + ordering"]
    H2["HA2<br/>directory + ordering"]
  end
  subgraph Memory
    M0["Memory controller 0"]
    M1["Memory controller 1"]
    LLC["Shared LLC slices"]
  end
  C0 --> R0
  C1 --> R1
  GPU --> R2
  IO --> R3
  R0 <--> R1
  R1 <--> R2
  R2 <--> R3
  R0 <--> H0
  R1 <--> H1
  R3 <--> H2
  H0 --> M0
  H1 --> M1
  H2 --> LLC
```

### 4.1 Home agent responsibilities

A home agent typically participates in:

- Mapping an address to its home/serialization domain.
- Tracking directory or snoop-filter state.
- Ordering conflicting transactions to a cache line.
- Issuing snoops/invalidation requests and collecting responses.
- Obtaining data from an LLC, peer cache or memory subordinate.
- Managing outstanding transactions, retry and timeout policy.
- Reporting errors and maintaining observability.

A home agent is not necessarily the physical DRAM controller. It can be logically separate from the memory controller and LLC.

### 4.2 Address ownership

A common design maps cache-line addresses to HA slices using address bits, XOR hashing or a system-specific interleave function.

Illustrative mapping only:

```text
line_address = physical_address >> log2(cache_line_bytes)
home_id      = hash(line_address) mod number_of_homes
local_index  = remaining mapped address bits
```

The hash must be consistent across requesters, IOMMUs, LLC slices, memory controllers, firmware maps and debug tools. A mismatch can look like random coherency corruption.

**Boundary checks:** test the first/last line of each region, interleave boundaries, address aliases, high physical-address bits, encrypted-memory address transforms and hotplug/remap transitions. Do not assume simple modulo mapping in a real product.

## 5. Directory and snoop-filter operation

### 5.1 Illustrative directory entry

For a 64-byte illustrative cache line, a conceptual directory record might contain:

- Tag or address identity.
- Valid/allocated bit.
- State: uncached, shared, exclusive/modified owner, transient.
- Sharer vector or compressed sharer representation.
- Owner identifier, if any.
- Pending transaction identifier / transient-state metadata.
- Poison/error or security-domain metadata as required by implementation.

This is an explanatory structure, not a normative register layout or a claim about a vendor implementation.

### 5.2 Example read and ownership upgrade

Assume CPU0 owns a line in modified state and CPU1 requests a read. The home must ensure CPU1 receives the latest data and that ownership metadata is updated consistently. The owner may supply data; memory may be stale. A read miss cannot blindly fetch DRAM and ignore the modified owner.

For a write upgrade when other sharers exist, the home must collect the required invalidation responses before granting the exclusive permission according to the selected protocol.

```mermaid
sequenceDiagram
  participant C0 as CPU0 cache (owner)
  participant H as Home agent
  participant C1 as CPU1 cache
  participant M as Memory/LLC
  C1->>H: ReadShared(line X)
  H->>C0: Snoop: provide/forward data
  C0-->>H: Data + response
  H-->>C1: Data + permission
  H->>M: Optional writeback/update (policy dependent)
  Note over H: Directory records both sharers
  C1->>H: RequestUnique(line X)
  H->>C0: Invalidate(line X)
  C0-->>H: Invalidation acknowledgement
  H-->>C1: Grant unique permission
```

The exact message names and legal state transitions are protocol-specific. This sequence is conceptual; do not treat it as a CHI normative flow chart.

### 5.3 Transient states and transaction tracking

Stable states alone are insufficient. While a request is outstanding, a line can be in a transient state such as:

- Waiting for data from memory.
- Waiting for owner data.
- Waiting for one or more snoop acknowledgements.
- Waiting for write data or downstream completion.
- Retrying because a protocol resource is unavailable.

A transaction buffer entry (TBE or equivalent) associates the address, source, transaction ID, expected responses, timeout state and any data buffer. TBE exhaustion can stall an otherwise healthy NoC.

**Critical invariant:** do not free or reuse a transaction ID / TBE while a late response can still legally arrive. Define cancellation, timeout and retry behavior so that stale responses cannot be mistaken for a newer transaction.

## 6. Transport: routers, virtual channels and flow control

### 6.1 Typical packet/flit path

A protocol message is adapted to a network packet, segmented into flits if needed, routed hop-by-hop and reassembled at the destination interface. Physical details vary: some fabrics use flit-level links; others use fixed-width packet interfaces or proprietary transport.

Typical router stages:

1. Input buffering and route computation.
2. Virtual-channel allocation.
3. Switch allocation.
4. Crossbar traversal.
5. Link traversal.
6. Credit return / buffer release.

### 6.2 Why virtual channels exist

Virtual channels provide logically separate buffering over shared physical links. They can prevent one blocked message class from occupying every buffer and can break dependency cycles when correctly designed.

A useful conceptual partition might be:

- Request traffic.
- Forwarded snoops / invalidations.
- Responses / acknowledgements.
- Data responses.

This is only a design example. Do not infer that every protocol mandates four VCs, or that message class alone proves deadlock freedom.

### 6.3 Credit-based flow control

A sender may transmit only when the downstream receiver has advertised buffer capacity. A credit represents permission to consume a buffer slot (or a defined unit of storage).

For a link with (B) receiver slots, a sender must maintain the credit count within ([0,B]). A lost, duplicated or mis-accounted credit can cause either overflow or permanent under-utilization.

**Reset requirement:** both ends must agree on initial credit state. Resetting one endpoint while the other retains stale credits can create phantom capacity or a zero-credit deadlock. Use a defined link reinitialization handshake and invalidate old epoch traffic.

### 6.4 Deadlock is a system dependency problem

There are at least three interacting dependency graphs:

1. **Routing/channel dependency:** a packet holds one channel while waiting for another.
2. **Protocol dependency:** a controller waits for a response while retaining a resource needed by that response.
3. **Resource dependency:** a TBE, reorder slot, snoop slot or data buffer is exhausted.

A routing algorithm can be deadlock-free while the complete coherence protocol still deadlocks because a controller holds a TBE while waiting for a message that cannot allocate the buffer needed to complete it.

**Method:** construct a wait-for graph including VC buffers, protocol queues, TBE pools, snoop slots and downstream credits. Identify cycles under the actual allocation/hold rules. Prove that at least one edge in every cycle is broken by an escape resource, ordering rule, guaranteed progress path or resource release.

### 6.5 Escape paths and trade-offs

- **Dedicated escape VC:** strong reasoning and simpler proof; consumes buffer and bandwidth resources.
- **Virtual networks by message class:** isolates protocol dependencies; may fragment bandwidth when one network is idle.
- **Adaptive routing:** can avoid hotspots; complicates ordering and proof, and may cause starvation without fairness constraints.
- **Deterministic routing:** easier to verify and reason about; can create predictable hotspots and longer paths.

Never claim that adding more VCs automatically removes deadlock. The channel dependency graph and protocol resource rules must be analyzed together.

## 7. QoS, congestion and fairness

### 7.1 QoS is end-to-end

A priority tag at the requester is not enough. Arbitration and queue policy must preserve the intended service class at every stage: network interface, router, home agent, LLC, memory controller and return path.

Possible policies:

- Strict priority: low latency for critical traffic, but starvation risk.
- Weighted round robin: predictable shares, but not necessarily deadline guarantees.
- Deficit round robin: handles variable packet sizes more fairly.
- Age-based arbitration: improves starvation resistance, but can disrupt latency-sensitive classes.
- Admission control / bandwidth reservation: provides stronger bounds at cost of utilization flexibility.

A practical system often combines class separation, weighted arbitration and aging rather than relying on a single policy.

### 7.2 Head-of-line blocking

If a queue's head packet targets a congested output, packets behind it may be blocked even if their outputs are free. Per-VC queues, virtual output queues or more intelligent scheduling can reduce this effect, at area and buffer cost.

### 7.3 Fairness must be measured

Measure per-source service, not just aggregate throughput. A high average bandwidth can hide starvation of one CPU cluster or a DMA client. Track maximum wait, tail latency, service share, retry count and queue occupancy distributions.

## 8. Quantitative modeling

All values below are illustrative assumptions, not a product specification.

### 8.1 Serialization and hop latency

Assume:
- Flit width = 256 bits = 32 bytes.
- Link clock = 1 GHz.
- Packet payload = 128 bytes, excluding headers.
- Four flits required for payload serialization.
- Each router contributes 2 cycles of pipeline latency.
- Route crosses 4 routers and 3 links.
- Ignore credit round-trip stalls and endpoint processing initially.

Payload serialization time:

[
T_{ser} = 4 	imes 1	ext{ ns} = 4	ext{ ns}
]

Router pipeline contribution:

[
T_{router} = 4 	imes 2	ext{ ns} = 8	ext{ ns}
]

The minimum simplified one-way estimate is at least 12 ns plus link, endpoint and protocol delays. Real latency can be much higher due to queueing, arbitration, snoop completion, data source and credit stalls.

### 8.2 Raw link bandwidth

Assume one 256-bit flit per cycle at 1 GHz:

[
BW_{raw}=32	ext{ bytes}	imes10^9=32	ext{ GB/s}
]

If measured payload efficiency is 70% under a specified workload:

[
BW_{payload}=32	imes0.70=22.4	ext{ GB/s}
]

The 70% is a hypothetical measured efficiency for this exercise, not a protocol constant. Count headers, idle bubbles, replay, credit stalls and competing traffic to calculate real efficiency.

### 8.3 Bandwidth-delay product

At 22.4 GB/s and a 100 ns round-trip completion time:

[
BDP=22.4	imes10^9 	imes100	imes10^{-9}=2240	ext{ bytes}
]

Approximately 2.2 KiB of in-flight payload is needed to sustain that rate under these assumptions. More outstanding data may be required after accounting for packet headers, bank conflicts, response latency and scheduling gaps.

### 8.4 Directory storage cost

Assume 64 GiB of managed memory, 64-byte lines, and a conceptual 16-byte metadata entry per line:

[
N_{lines}=rac{64	imes2^{30}}{64}=2^{30}
]

[
Storage=2^{30}	imes16approx16	ext{ GiB}
]

This deliberately extreme example shows why a full SRAM-resident directory for every system-memory line is generally impractical. Real systems use sparse, cached, hierarchical, compressed or otherwise engineered tracking structures. The exact choice trades metadata capacity, lookup latency, false-positive snoops and eviction complexity.

## 9. Clock, reset and power integration

### 9.1 Clock domains

A NoC may have separate clocks for requester clusters, routers, home agents, LLC and memory controllers. Asynchronous boundaries need correctly designed CDC structures and reset release. Multi-bit packet transfer must preserve atomicity and ordering across the CDC.

### 9.2 Reset and partial initialization

Failure-first checklist:

- Requester resets while its old snoop responses remain in flight.
- One router resets and loses credits while neighbors retain theirs.
- HA resets after accepting a write but before recording completion.
- LLC is reset but directory metadata survives (or vice versa).
- One die reboots while another continues issuing snoops.

Use reset epochs or equivalent transaction invalidation, drain/quiesce protocols, link reinitialization, state reconciliation and explicit error containment. A local reset must not silently erase ownership state that other agents rely upon.

### 9.3 Power gating

Before gating a node or link:
1. Stop new admission.
2. Drain or safely retain outstanding transactions.
3. Ensure snoop and response obligations are resolved.
4. Preserve required directory/credit state or perform a defined disconnect.
5. Gate clocks/power only after acknowledgement.
6. Restore power, clocks, link state and coherency participation in a controlled order.

The exact legal sequence is protocol- and implementation-specific. A low-power state that is safe for an idle router may be unsafe for a home agent with a pending transaction.

## 10. Multi-die coherent NoC

Session 39 introduced UCIe and Session 42 covered package integration. A multi-die coherent system adds another layer: the transport may be reliable at the link level while the end-to-end coherence system still fails because reset, ordering, address ownership or directory state is inconsistent.

```mermaid
flowchart LR
  subgraph DieA["Compute die A"]
    A0["CPU cluster"]
    HA0["Local HA"]
    RA["NoC router"]
    A0 <--> HA0
    HA0 <--> RA
  end
  subgraph Package["Package die-to-die link"]
    PHY["Die-to-die adapter / PHY"]
  end
  subgraph DieB["I/O / memory die B"]
    RB["NoC router"]
    HB["Home agent"]
    MC["Memory controller"]
    RB <--> HB
    HB --> MC
  end
  RA <--> PHY
  PHY <--> RB
```

Questions to answer before implementation:

- Is the coherence domain global, partitioned or dynamically connected?
- Which die owns each physical address range?
- Are remote snoops allowed during power-down or reset?
- How are transaction IDs scoped across links?
- What happens if the link retrains with requests outstanding?
- Is the remote HA a home for the line, or a proxy to another home?
- How are poison, machine-check and timeout errors propagated?

For a multi-die design, link retry/replay must not cause duplicate protocol side effects. Link-level replay and coherence-level retry are different mechanisms; document the boundary between them.

## 11. Register and configuration programming model

There is no universal coherent-NoC register map. Do not invent addresses or bit fields. Use the selected vendor integration manual and generated address map.

A safe software/firmware configuration sequence commonly has these conceptual stages:

1. Keep request admission disabled or the coherency domain isolated.
2. Program topology and address-region ownership.
3. Configure routing tables, VC/queue allocation and arbitration policy.
4. Configure snoop-filter/directory geometry and memory mapping.
5. Configure security/firewall and error-reporting policy.
6. Initialize link state, credits and clock/reset domains.
7. Clear stale error status using documented write semantics.
8. Enable subordinate nodes and memory paths.
9. Enable requesters only after homes and response paths are ready.
10. Read back configuration and verify traffic with a known-safe test region.

**Do not use read-modify-write on write-one-to-clear status registers unless the manual explicitly permits it.** A generic register model should record reset value, access type, side effects, clock domain, privilege and safe programming order.

## 12. Failure-signature matrix

| Symptom | Plausible causes | Discriminating experiment |
|---|---|---|
| One line hangs forever | Missing snoop response, lost credit, TBE leak | Trace transaction ID and all expected responses |
| High latency only under mixed traffic | HOL blocking, unfair arbitration, HA hotspot | Per-VC occupancy and per-source latency histogram |
| Rare stale data | Directory false negative, lost invalidation, reset race | Force owner/sharer transitions with reset injection |
| Throughput drops after long run | Credit leak, queue leak, counter wrap, thermal throttling | Credit conservation checks and long-duration counters |
| Only cross-die traffic fails | Link replay/epoch issue, address-home mismatch | Compare same workload local vs remote, trace link sequence |
| One requester starves | Strict priority, arbitration bug, admission imbalance | Measure service share and max wait by source |
| Deadlock only at saturation | Dependency cycle across VC and protocol buffers | Wait-for graph plus full-buffer stress |

## 13. Pre-silicon verification strategy

### 13.1 Protocol correctness

- Build a reference scoreboard for line owner, sharers and memory data.
- Assert no two agents simultaneously hold incompatible permissions.
- Check that invalidation completion precedes exclusive grant when required by the protocol.
- Check response/transaction ID matching, uniqueness and legal lifetime.
- Inject reordered and delayed responses within the permitted protocol behavior.
- Verify retry, timeout, poison and error propagation.

### 13.2 Network correctness

- Credit conservation: sent flits minus returned credits equals occupied capacity, accounting for pipeline credits.
- No buffer overflow/underflow.
- Packet integrity across segmentation/reassembly.
- Route legality and no forbidden turn.
- VC dependency graph review and formal deadlock analysis.
- Saturation tests with adversarial destinations and traffic classes.

### 13.3 System and reset tests

- Reset requester, router, HA and subordinate independently.
- Interrupt transactions at each handshake boundary.
- Clock-gate with empty and non-empty queues.
- Power-cycle one die while another remains active.
- Exercise address interleave boundaries and remapping.
- Run CPU/GPU/DMA coherence litmus tests with randomized delays.

### 13.4 Coverage

Track cross coverage of:
- Request type × initial directory state × final state.
- Number of sharers × response ordering.
- Queue occupancy × arbitration class.
- Reset point × outstanding transaction count.
- Link retry × transaction phase.
- Address region × HA × memory subordinate.
- Error type × recovery action.

## 14. Post-silicon bring-up and characterization

1. Verify clocks, resets, link training and basic register readback.
2. Enable one requester and one HA; validate a small uncached/safe memory region.
3. Add coherent CPU traffic, then DMA, GPU and remote-die traffic incrementally.
4. Run cache-coherence litmus tests and data-integrity stress.
5. Sweep outstanding request depth and traffic mix.
6. Measure latency percentiles, payload bandwidth, per-VC occupancy, retries and fairness.
7. Stress thermal and voltage corners while monitoring error rates and link margins.
8. Inject supported error conditions and verify RAS containment.
9. Repeat warm reset, partial reset and power-state transitions under load.
10. Preserve traces before clearing counters; correlate transaction ID, address hash, requester, HA, router and timestamp.

**Minimum useful telemetry:** per-port flit counts, stall cycles, credit starvation, VC occupancy high-water marks, arbitration grants, route selection, retry counts, TBE occupancy, snoop-filter hit/miss/false-positive estimate, HA queue depth, timeout source and reset epoch. Counter names and implementation are design-specific.

## 15. Out-of-the-box engineering challenges

### Challenge A — The directory is correct in steady state but wrong after a partial reset

**Scenario:** a requester cache retains dirty data while the HA loses its owner entry.

**Proposal:** define a reset epoch and an explicit coherency-domain rejoin protocol. Before the requester becomes active, either invalidate its retained cache state or reconcile ownership using a trusted recovery mechanism.

**Trade-off:** extra reset latency and metadata versus preventing silent stale-data corruption.

**Experiment:** inject HA-only reset at every phase of a dirty-line writeback; compare the recovered data against a reference memory model.

### Challenge B — Adaptive routing improves average latency but creates a rare coherence timeout

**Scenario:** request and response paths take different congested routes; one response class is starved.

**Proposal:** reserve a progress-guaranteed response/escape resource and bound arbitration wait for completion-critical messages.

**Trade-off:** reserved capacity can be idle under normal traffic; strict guarantees reduce peak opportunistic bandwidth.

**Experiment:** run adversarial hotspot traffic with randomized routing seeds; record maximum response age, not just mean latency.

### Challenge C — Snoop filter saves bandwidth but becomes a physical-design hotspot

**Scenario:** a centralized filter reduces snoop traffic but adds long wires, access contention and power.

**Proposal:** bank or shard the filter with the HA address map; optionally use a conservative coarse filter in front of a precise local directory.

**Trade-off:** duplicated metadata and possible false-positive snoops versus shorter wires and parallel lookup.

**Experiment:** compare a centralized filter with 2/4/8 shards using the same trace set; measure area, lookup latency, snoop bytes, power estimate and worst-case queue depth.

### Challenge D — Counter telemetry changes the behavior being measured

**Scenario:** high-resolution tracing increases toggle activity and perturbs timing or power.

**Proposal:** use sampled event capture, per-source hardware histograms and trigger-based trace windows; validate counter overflow and sampling bias.

**Trade-off:** lower observability resolution versus less perturbation and storage.

**Experiment:** compare benchmark performance and power with telemetry disabled, always-on counters and triggered tracing.

## 16. Practical labs

### Lab 1 — Directory state machine

Create a small two-requester, one-home model for a single line. Implement stable and transient states. Randomize request/response delays. Prove that a write grant never occurs while another requester retains a valid shared copy.

**Deliverable:** state-transition table, assertions and a failing trace for an intentionally injected bug.

### Lab 2 — VC and deadlock analysis

Model a 2×2 mesh with finite buffers and at least three message classes. Construct the channel dependency graph. Compare deterministic XY routing with an adaptive scheme and an escape VC.

**Deliverable:** graph, saturation results, maximum packet age and a documented progress argument.

### Lab 3 — HA placement and hashing

Generate synthetic CPU/GPU/DMA address traces. Compare contiguous address partitioning, simple interleave and XOR-based HA hashing.

**Deliverable:** per-HA load distribution, hotspot rate and a discussion of locality versus balance.

### Lab 4 — gem5 experiment

Use gem5 Ruby/Garnet to vary topology, network model, virtual networks and traffic. Keep the coherence protocol and workload fixed while changing one network parameter at a time.

References: [Ruby documentation](https://www.gem5.org/documentation/general_docs/ruby/), [Garnet 2.0](https://www.gem5.org/documentation/general_docs/ruby/garnet-2/), [Garnet standalone](https://www.gem5.org/documentation/general_docs/ruby/Garnet_standalone/).

### Lab 5 — Failure-first reset campaign

Inject reset at requester, router, HA and subordinate boundaries with 0, 1, and many outstanding transactions. Check no stale response is accepted after reinitialization and no dirty line is silently discarded.

**Deliverable:** reset matrix, expected recovery behavior, measured recovery latency and unresolved observability gaps.

## 17. Interview questions with answer checkpoints

1. **Why does a coherent NoC need a home agent?**  
   Checkpoint: per-address serialization, directory/ownership tracking, snoop coordination and subordinate access.

2. **Why is a directory more scalable than broadcast snooping?**  
   Checkpoint: targets only relevant sharers; metadata and lookup complexity replace broad snoop traffic.

3. **Can a snoop filter return a false negative?**  
   Checkpoint: not if it is the sole correctness tracker; false positives are generally safe but costly.

4. **Why are transient states required?**  
   Checkpoint: outstanding messages and incomplete ownership transitions cannot be represented by stable states alone.

5. **What is the difference between routing deadlock and protocol deadlock?**  
   Checkpoint: channel dependency cycles versus resource/transaction dependency cycles; both must be analyzed.

6. **Why do virtual channels help?**  
   Checkpoint: separate buffering and break selected dependency cycles; more VCs do not automatically prove progress.

7. **What is head-of-line blocking?**  
   Checkpoint: a blocked packet at queue head prevents unrelated packets behind it from advancing.

8. **How would you debug a single transaction timeout?**  
   Checkpoint: follow ID/address/epoch through requester, router, HA, snoop targets and subordinate; inspect credits and expected response bitmap.

9. **Why can average latency be misleading?**  
   Checkpoint: tail latency, starvation and rare long dependency chains are hidden by averages.

10. **How do you validate fairness?**  
    Checkpoint: per-source service share, maximum wait, latency distribution and adversarial traffic.

11. **What is dangerous about resetting only one home agent?**  
    Checkpoint: directory state can diverge from requester cache state and outstanding transaction state.

12. **Why distinguish link replay from protocol retry?**  
    Checkpoint: transport recovery must not duplicate coherence side effects or violate transaction lifetime.

13. **How does multi-die packaging affect coherent NoC design?**  
    Checkpoint: link latency, credits, power/reset isolation, error containment and physical locality become protocol-level concerns.

14. **What counters are most useful for a congestion issue?**  
    Checkpoint: per-VC occupancy, credit starvation, stall cycles, arbitration grants, queue age and per-source latency.

15. **How would you prove deadlock freedom?**  
    Checkpoint: model channel and protocol resource dependencies; prove an acyclic dependency graph or a guaranteed escape/progress mechanism under stated assumptions.

## 18. Answer checkpoints and design review

A strong design review should be able to answer:

- Which component owns serialization for every coherent address?
- What is the exact invariant for directory and cache state?
- Which resources can be held while waiting for each message class?
- What is the deadlock proof boundary: router only, protocol only or complete system?
- How are credits initialized and reconciled after reset?
- Which traffic classes have bounded service and which are best effort?
- What is the maximum outstanding transaction capacity per requester and HA?
- What evidence distinguishes a protocol bug from a routing, SI, PI or firmware issue?
- What happens when one die is unavailable?
- Can the system fail safely without silently returning stale data?

## 19. References and source discipline

1. Arm, **AMBA 5 CHI Architecture Specification**, public specification material and issue index: [Issue H and errata index](https://support.arm.com/documentation/ihi0050/h/?sc_lang=en).
2. Arm, **Learn the architecture — Introducing AMBA CHI**, public guide: [PDF](https://documentation-service.arm.com/static/63299d8f2541e15bcc229c49).
3. Arm, **AMBA CHI C2C Architecture Specification**, public document: [PDF](https://documentation-service.arm.com/static/691c2cfd69f16e048ca621a4).
4. Arm, **CoreLink CCN-508 Technical Reference Manual**, HN-F and snoop-filter description: [Home Node documentation](https://developer.arm.com/documentation/100020/0001/functional-description/about-the-functions/fully-coherent-home-node?lang=en).
5. gem5, **Ruby memory system**: [Documentation](https://www.gem5.org/documentation/general_docs/ruby/).
6. gem5, **Interconnection network and flow control**: [Documentation](https://www.gem5.org/documentation/general_docs/ruby/interconnection-network/).
7. gem5, **Garnet 2.0 router/network model**: [Documentation](https://www.gem5.org/documentation/general_docs/ruby/garnet-2/).

**Specification caution:** CHI and vendor NoC programming guides may be subject to their own terms and revisions. This lesson is an original educational explanation. It does not reproduce restricted tables, bit fields, state tables or proprietary register maps. For implementation, use the exact protocol issue, integration manual and errata selected by the project.

---

## Session takeaway

A coherent NoC is a distributed correctness machine transported over a finite-resource network. The most dangerous bugs live at boundaries: directory versus cache state, protocol versus VC dependencies, reset versus outstanding transactions, local versus remote home ownership, and average performance versus tail progress. Design the invariants and failure recovery first; optimize routes and bandwidth only after the system can prove forward progress.
