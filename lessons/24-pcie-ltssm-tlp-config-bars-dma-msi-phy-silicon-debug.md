# Lesson 24 — PCI Express (PCIe): LTSSM, TLPs, Configuration, BARs, DMA, MSI and Silicon Debug

**Curriculum:** SoC Basics-to-Masterclass  
**Session:** 24 of 38  
**Suggested duration:** 60 minutes, plus hands-on labs  
**Level:** Protocol fundamentals through Root Complex/Endpoint integration, RTL, verification and post-silicon characterization  
**Scope:** PCIe architecture through Gen 7 context. Detailed packet examples use conventional packet-mode generations (Gen 1–5) unless Flit Mode (Gen 6+) is explicitly identified.

> **Source discipline.** PCI Express Base Specification requirements are normative only in the licensed PCI-SIG specification. This lesson is an original educational explanation, not a replacement for the specification. Public AMD and Linux documentation is used for implementation and software examples. Engineering interpretations are labelled; no proprietary vendor implementation story is asserted.

---

## 1. Learning outcomes and 60-minute plan

By the end of this lesson, an engineer should be able to:

1. Explain why PCIe replaced a shared parallel expansion bus with a point-to-point serial switched fabric.
2. Draw a Root Complex, Root Port, Switch and Endpoint topology.
3. Describe the Transaction, Data Link and Physical layers.
4. Explain Detect, Polling, Configuration, L0 and Recovery behavior in the Link Training and Status State Machine (LTSSM).
5. Describe TS1/TS2 ordered sets and link width/speed negotiation.
6. Distinguish Memory Read, Memory Write, I/O, Configuration, Message and Completion TLPs.
7. Explain posted, non-posted and completion traffic, tags, credits and replay.
8. Describe configuration-space enumeration, BDF addressing and BAR sizing.
9. Trace an Endpoint DMA request through a Root Complex and IOMMU.
10. Explain MSI/MSI-X, ordering, AER, reset, power states and common bring-up failures.
11. Relate a 64-bit PCIe address path to a 128-bit AXI data path without confusing address width, payload width and link width.

### 60-minute teaching plan

| Time | Topic |
|---:|---|
| 0–5 min | Historical motivation and PCIe topology |
| 5–12 min | Layering, lanes, PHY and LTSSM |
| 12–23 min | TLP/DLLP formats, traffic classes, credits and ordering |
| 23–31 min | Configuration space, enumeration and BARs |
| 31–40 min | DMA, IOMMU, MSI/MSI-X and AXI bridge |
| 40–47 min | Clock/reset/power, errors and AER |
| 47–55 min | Verification and post-silicon debug |
| 55–60 min | Calculations and design-review questions |

---

## 2. Historical backstory: why PCI Express exists

### 2.1 The problem before PCIe

Conventional PCI was a shared parallel bus. Multiple devices shared address/data/control resources and bus arbitration. As processor, graphics, networking and storage bandwidth increased, the shared bus became harder to scale:

- More devices competed for shared bandwidth.
- Parallel buses required many traces and careful timing across a wide bus.
- Higher clock rates increased skew and signal-integrity difficulty.
- A shared segment constrained independent point-to-point traffic.
- Platform expansion needed bridges and additional bus segments.

PCI-X extended conventional PCI for higher-throughput server I/O, while AGP served a specialized graphics role. These approaches did not provide the scalable switched serial fabric that emerging systems needed.

### 2.2 Documented milestones

| Date | Milestone | Architectural significance |
|---|---|---|
| 1992–1993 | PCI architecture standardized and adopted | A common processor-independent local I/O bus replaced many proprietary expansion buses |
| 2003 | PCI Express 1.0, 2.5 GT/s per lane | Point-to-point serial links, packetized transactions and switched topology |
| 2007 | PCIe 2.0, 5.0 GT/s | Doubled transfer rate while retaining the ecosystem and backward compatibility |
| 2010 | PCIe 3.0, 8.0 GT/s | 128b/130b encoding improved coding efficiency over 8b/10b |
| 2017 | PCIe 4.0, 16.0 GT/s | Higher bandwidth for NVMe, accelerators and networking |
| 2019 | PCIe 5.0, 32.0 GT/s | Higher data-center, storage and accelerator bandwidth; channel loss became increasingly demanding |
| 2022 | PCIe 6.0, 64.0 GT/s | PAM4, fixed-size Flit Mode, FEC and CRC address the next bandwidth step |
| 2025-06-11 | PCIe 7.0 Base Specification released to members | 128.0 GT/s generation, continuing the high-bandwidth roadmap |

The PCI-SIG historical article dated 2022-01-11 describes the multi-generation bandwidth strategy and PCIe's use across client, server, embedded, automotive and data-center markets. PCI-SIG's PCIe 7.0 specification page records the 2025-06-11 release date.

### 2.3 Central architectural decisions

**Point-to-point links:** Each link connects two ports. A switch creates a fabric of independent links rather than placing every device on one shared electrical bus.

**Serial differential lanes:** A lane has one differential transmit pair and one differential receive pair. Each direction can transfer independently (full duplex). Multiple lanes aggregate into x1, x2, x4, x8 or x16 links.

**Packetized load/store I/O:** Software still sees configuration space and memory-mapped registers, while the fabric transports requests and completions as packets.

**Layer separation:** Transaction semantics, reliable link delivery and electrical signaling are separated into layers. This lets upper layers evolve while PHY signaling changes by generation.

**Backward compatibility:** Newer ports are designed to negotiate a mutually supported speed and width with older partners. The practical limit is the common supported capability and the quality of the physical channel.

**Engineering interpretation:** The architecture trades the simplicity of one shared parallel bus for more complex link training, packet handling, buffering, flow control and PHY equalization. That complexity enables scalable switched topology and independent full-duplex links.

---

## 3. PCIe system architecture and topology

### 3.1 Main components

- **Root Complex (RC):** Connects the CPU/memory hierarchy to the PCIe fabric. It provides one or more Root Ports and translates between host-side address domains and PCIe transactions.
- **Root Port:** The downstream-facing port that starts a PCIe hierarchy from the Root Complex.
- **Endpoint (EP):** A device function such as an NVMe controller, NIC, GPU, FPGA accelerator, USB controller or capture device.
- **Switch:** Connects one upstream port to multiple downstream ports and routes transactions through the hierarchy.
- **Bridge:** Connects PCIe hierarchy segments or translates between PCIe and another bus/protocol.
- **Requester:** The component that initiates a TLP request.
- **Completer:** The component that receives a request and returns a Completion when the transaction type requires one.

### 3.2 Example topology

~~~mermaid
flowchart TB
  CPU[CPU complex] --> RC[Root Complex]
  MEM[System DRAM] <--> RC
  RC --> RP[Root Port]
  RP --> SW[PCIe Switch]
  SW --> EP1[NVMe Endpoint]
  SW --> EP2[Ethernet Endpoint]
  SW --> EP3[FPGA / DMA Endpoint]
~~~

A Root Complex is not necessarily a single RTL block. In a real SoC it may include configuration logic, address translation windows, an integrated PCIe controller, PHY/SerDes lanes, interrupt routing, IOMMU integration and firmware/OS interfaces.

### 3.3 Lane and link terminology

- x1: one lane.
- x4: four lanes bonded into one link.
- x8: eight lanes.
- x16: sixteen lanes.

A lane is not the same thing as a byte-wide internal bus. It is a serial differential channel. The PHY distributes and deskews data across lanes; the Data Link and Transaction layers present packet-level semantics above it.

---

## 4. Three protocol layers

~~~mermaid
flowchart TB
  APP[Application / device function] --> TL[Transaction Layer]
  TL --> DL[Data Link Layer]
  DL --> PHY[Physical Layer]
  PHY --> SER[SerDes lanes and channel]
  SER --> PHY2[Partner PHY]
  PHY2 --> DL2[Partner Data Link]
  DL2 --> TL2[Partner Transaction Layer]
~~~

### 4.1 Transaction Layer

The Transaction Layer creates and consumes Transaction Layer Packets (TLPs). It handles:

- Memory Read and Memory Write requests.
- I/O Read and I/O Write requests where supported.
- Configuration Read and Configuration Write requests.
- Message requests.
- Completion TLPs.
- Traffic Class (TC), attributes, requester/completer identity and tags.

The Transaction Layer is where software-visible load/store operations become packets.

### 4.2 Data Link Layer

The Data Link Layer provides reliable delivery across one link. In conventional packet mode it uses sequence information, link CRC (LCRC), ACK/NAK and replay buffering. It also manages link-level flow-control credits.

The Data Link Layer does not replace end-to-end transaction semantics. It protects delivery over an individual link.

### 4.3 Physical Layer

The Physical Layer handles:

- Serialization and deserialization.
- Electrical idle and receiver detection.
- Link initialization and training.
- Ordered sets.
- Lane alignment and deskew.
- Encoding and scrambling as applicable to the generation.
- Equalization and speed changes.
- Electrical compliance and signal integrity.

A PCIe controller may expose a PHY Interface for PCI Express (PIPE) interface to a separate PHY. Integrated implementations can combine controller and PHY functions.

---

## 5. Electrical interface, clocking and PHY

### 5.1 Lane signals

For each lane:

- TXP/TXN: differential transmit pair.
- RXP/RXN: differential receive pair.

A x4 link therefore has four transmit differential pairs and four receive differential pairs at each port. A link is full duplex because transmit and receive paths operate independently.

Common platform signals include:

- REFCLK: reference clock, commonly 100 MHz in conventional implementations.
- PERST#: fundamental reset input, active low.
- CLKREQ#: clock-request signaling on platforms that implement it.
- WAKE#: wake signaling on platforms that implement it.

Exact sideband requirements depend on form factor, platform design, clocking architecture and specification generation.

### 5.2 PHY building blocks

A high-speed PHY typically contains:

1. Transmitter serializer and output driver.
2. Receiver analog front end.
3. Clock/data recovery (CDR).
4. PLL and clock distribution.
5. Equalization blocks such as CTLE/DFE, depending on implementation.
6. Lane alignment and deskew.
7. Electrical-idle detection and receiver detection.
8. Calibration, adaptation and diagnostic controls.

**Do not confuse PIPE with the external PCIe lane.** PIPE is a digital controller-to-PHY interface; the lane is the electrical serial channel.

### 5.3 Reference clock architectures

Common arrangements include:

- Common Clock: both link partners use a shared reference clock source.
- Separate Refclk with Independent SSC (SRIS): independent reference clocks with spread-spectrum behavior.
- Separate Refclk with No SSC (SRNS): independent reference clocks without spread-spectrum behavior.

The permitted mode and clock architecture must match the controller, PHY, board and platform design. Do not assume that any two endpoints can be connected with arbitrary reference-clock wiring.

### 5.4 Signal-integrity consequences

As the generation increases, channel insertion loss, reflections, crosstalk, jitter and connector/package discontinuities become more difficult. Board routing, via stubs, package escape, connector quality, retimers/redrivers and PHY equalization become system-level design variables.

---

## 6. LTSSM: Link Training and Status State Machine

The LTSSM is a central piece of PCIe bring-up. It is not the same as a device driver's software state machine.

### 6.1 High-level states

~~~mermaid
stateDiagram-v2
  [*] --> Detect
  Detect --> Polling: Receiver detected
  Polling --> Configuration: Training sequence exchange
  Configuration --> L0: Link configured and initialized
  L0 --> Recovery: Retrain / speed change / error recovery
  Recovery --> L0: Recovery succeeds
  L0 --> L0s: Low-power entry when supported
  L0s --> L0: Wake / exit
  L0 --> L1: Low-power entry when supported
  L1 --> L0: Wake / exit
  Detect --> Disabled: Disable / failure path
  Polling --> Detect: Timeout / restart
  Configuration --> Detect: Failure / restart
  Recovery --> Detect: Recovery failure
~~~

This diagram is intentionally simplified. The Base Specification defines substates, timers and conditions that vary with generation and feature set.

### 6.2 Detect

The downstream port performs receiver detection to determine whether a receiver termination is present. A board issue, powered-off partner, incorrect lane mapping or PHY problem can prevent receiver detection.

### 6.3 Polling

The partners exchange training ordered sets, notably TS1 and TS2, to establish communication and negotiate link parameters. Polling substate behavior includes receiver lock and configuration progression.

### 6.4 Configuration

The link configures lane numbers, link numbers and width-related information. Lane mapping and lane bonding must be correct for the negotiated width.

### 6.5 L0

L0 is the normal active link state. Data Link initialization and flow-control initialization must complete before ordinary traffic is fully operational.

### 6.6 Recovery

Recovery is used for retraining, speed changes, receiver re-lock and equalization procedures. Gen 3 and later introduced more explicit equalization phases. A link that repeatedly enters Recovery can indicate marginal signal integrity, clocking, equalization or partner interoperability.

### 6.7 Ordered sets

- **TS1:** Training Sequence 1.
- **TS2:** Training Sequence 2.
- **SKP:** Skip ordered set used for clock tolerance compensation in applicable generations.
- Other ordered sets support link and PHY functions.

The exact ordered-set fields and transition rules are normative specification material. A protocol analyzer or PHY debug interface is usually required to diagnose detailed training failures.

---

## 7. Transaction Layer Packets (TLPs)

### 7.1 Transaction classes

| TLP class | Posted? | Completion expected? | Typical use |
|---|---|---|---|
| Memory Write | Yes | No | Endpoint writes host memory or Root Complex writes an Endpoint BAR |
| Memory Read | No | Yes | Endpoint reads host memory or CPU reads an Endpoint BAR |
| I/O Read/Write | Non-posted | Yes | Legacy I/O space where implemented |
| Configuration Read/Write | Non-posted | Yes | Enumeration and configuration |
| Message | Depends on message semantics | Depends on message | Power, error, interrupt and other messages |
| Completion | Response | It is the response | Completes a non-posted request |

**Posted request:** A request that does not require a Completion TLP. A Memory Write is the canonical example.

**Non-posted request:** A request that requires a Completion. Memory Read and Configuration Read are examples.

**Completion:** A response associated with a prior non-posted request. A requester uses the Requester ID and Tag to match a Completion to the outstanding request.

### 7.2 Memory Read walkthrough

1. Requester emits a Memory Read TLP with address, length, byte enables, Requester ID and Tag.
2. The request travels through switches and reaches the completer.
3. The completer accesses its target memory/register space.
4. The completer returns one or more Completion-with-Data TLPs.
5. The requester matches the Tag and Requester ID.
6. The requester reassembles the requested data and retires the outstanding transaction.

A large read may be returned as multiple split Completions. Completion Byte Count and Lower Address fields help the requester understand the returned portion.

### 7.3 Memory Write walkthrough

1. Requester emits a Memory Write TLP with address, length, byte enables and payload.
2. The link layer protects the packet on each link.
3. The completer accepts the write into its target path.
4. No Completion TLP is returned for an ordinary posted Memory Write.

This has a major bridge implication: a posted PCIe write does not provide a remote target-completion response. An internal bridge must define carefully when it returns an upstream bus response and how it handles later link errors.

---

## 8. TLP header anatomy

### 8.1 Common header concepts

- Fmt: identifies header format and whether payload is present.
- Type: identifies Memory, I/O, Configuration, Completion, Message, etc.
- TC: Traffic Class.
- Attr: transaction attributes, including ordering-related attributes.
- Length: payload length in Dwords for applicable packet types.
- Requester ID: Bus/Device/Function identity of the requester.
- Tag: identifies an outstanding non-posted request.
- First/Last DW Byte Enable: select valid bytes in the first and last Dword.
- Address: 32-bit or 64-bit address format as selected by the header.

### 8.2 3-Dword and 4-Dword request headers

- A 3-Dword header is commonly used for a 32-bit address request.
- A 4-Dword header is commonly used for a 64-bit address request.

A simplified Memory Write request contains:

1. Dword 0: Fmt/Type, TC, attributes, length.
2. Dword 1: Requester ID, Tag, byte enables.
3. Dword 2 or Dwords 2–3: address.
4. Payload: one or more Dwords when present.

The exact bit positions are specification-defined. Do not use this conceptual field list as a substitute for the Base Specification's bit diagrams.

### 8.3 Completion header concepts

A Completion header includes:

- Completer ID.
- Completion status.
- Byte Count.
- Requester ID.
- Tag.
- Lower Address.
- Optional payload for Completion with Data.

Completion status commonly distinguishes Successful Completion, Unsupported Request and Completer Abort. Completion Timeout is detected by the requester when a required Completion does not arrive within the applicable timeout.

### 8.4 Request splitting and limits

- Max Payload Size (MPS) constrains payload size for applicable TLPs.
- Max Read Request Size (MRRS) constrains Memory Read request size.
- A request must obey the specification's address-boundary and byte-enable rules.
- A DMA engine should split requests at required boundaries and respect the other request-size and alignment constraints.
- The completer may return a read using multiple Completion TLPs.

---

## 9. Data Link Layer: sequence, CRC, ACK/NAK and replay

### 9.1 Conventional packet-mode behavior

For conventional PCIe generations, the Data Link Layer adds link sequence information and LCRC to TLPs. The receiver checks integrity and returns ACK or NAK information through DLLPs. If the transmitter receives a NAK or detects that an expected acknowledgement did not arrive, it can replay buffered packets according to the link rules.

### 9.2 Why replay exists

A high-speed serial channel can experience bit errors. Link-level retry makes the link more robust without requiring every upper-layer requester to understand each physical transmission error.

Replay is link-local. It is distinct from a software retry of a device command.

### 9.3 Credit-based flow control

PCIe uses receiver-advertised credits to prevent a transmitter from overrunning receiver buffers. Credit classes include:

- Posted Header (PH)
- Posted Data (PD)
- Non-Posted Header (NPH)
- Non-Posted Data (NPD)
- Completion Header (CplH)
- Completion Data (CplD)

Credits are managed per applicable Virtual Channel. A transmitter must have sufficient credits before sending the corresponding traffic.

**Common integration bug:** A receiver advertises credits that do not match its real buffering. Under load, this can cause buffer overflow or a deadlock-like stall.

### 9.4 PCIe 6.0+ Flit Mode

PCIe 6.0 introduced PAM4 signaling and a fixed 256-byte Flit. The Flit carries TLPs and Data Link Layer payload/control information with CRC and FEC protection. This supports fixed-size FEC processing and a low-latency retry model.

Do not mix conventional sequence-number/LCRC packet-mode explanations with the Gen 6 Flit format as if the framing were identical. Upper-level transaction concepts remain recognizable, but link framing and error-protection machinery change.

---

## 10. Configuration space and enumeration

### 10.1 BDF identity

A PCIe function is identified by:

- Segment/Domain.
- Bus number.
- Device number.
- Function number.

Linux commonly displays this as **0000:03:00.0** (domain:bus:device.function).

A multifunction device can expose several functions under one device number. A switch/bridge introduces additional bus hierarchy.

### 10.2 Configuration space

A conventional PCI-compatible configuration header occupies the first 256 bytes. PCIe extended configuration space extends to 4 KiB per function.

Selected conventional header offsets for a Type 0 Endpoint header:

| Offset | Field |
|---:|---|
| 0x00 | Vendor ID / Device ID |
| 0x04 | Command / Status |
| 0x08 | Revision ID / Class Code |
| 0x0C | Cache Line Size / Latency Timer / Header Type / BIST |
| 0x10–0x24 | BAR0–BAR5 |
| 0x2C | Subsystem Vendor ID / Subsystem ID |
| 0x34 | Capabilities Pointer |
| 0x3C | Interrupt Line / Interrupt Pin |

A Type 1 bridge header has a different layout, including Primary, Secondary and Subordinate Bus Number fields.

### 10.3 Capabilities

A capability list describes optional features. Examples include:

- PCI Express Capability.
- MSI Capability.
- MSI-X Capability.
- Power Management Capability.
- PCIe Extended Capabilities such as AER and SR-IOV.

The capability list is discovered through pointers; software must not assume every device has every capability.

### 10.4 Enumeration sequence

~~~mermaid
sequenceDiagram
  participant FW as Firmware / OS PCI Core
  participant RC as Root Complex
  participant EP as Endpoint
  FW->>RC: Enumerate bus / read Vendor ID
  RC->>EP: Configuration Read TLP
  EP-->>RC: Completion with Vendor/Device ID
  FW->>RC: Probe BAR by writing all ones
  RC->>EP: Configuration Write to BAR
  FW->>RC: Read BAR mask
  RC->>EP: Configuration Read
  EP-->>RC: BAR size mask
  FW->>RC: Assign address and enable decode
  RC->>EP: Configuration Write
  FW->>RC: Enable Memory Space / Bus Master
~~~

A practical sequence:

1. Discover Vendor ID and Device ID.
2. Determine function/header type and bridge hierarchy.
3. Discover capabilities.
4. Size BAR apertures.
5. Assign bus numbers and address windows.
6. Program BARs and bridge windows.
7. Enable Memory Space and/or I/O Space as required.
8. Enable Bus Master when the function is permitted to initiate DMA.
9. Configure MPS/MRRS and interrupt mode as supported.
10. Bind the device driver and initialize its functional block.

### 10.5 BAR sizing

A BAR describes an address aperture exposed by a function. For sizing, software temporarily writes all ones to a BAR (with decoding controlled appropriately), reads back the implemented mask and derives the aperture size. A 64-bit BAR consumes a pair of BAR registers.

**Important:** A BAR is not the device's DMA address. A BAR is a host-assigned address range used by the host to access the Endpoint's register or memory aperture.

---

## 11. Address domains, MMIO and DMA

### 11.1 Two different directions

**Host accesses Endpoint:**

CPU load/store → host address translation → Root Complex → Memory Read/Write TLP → Endpoint BAR aperture → Endpoint registers/memory.

**Endpoint accesses host:**

Endpoint DMA engine → DMA address → Memory Read/Write TLP → Root Complex/IOMMU → host memory.

### 11.2 Address translation

A platform may have several address domains:

- CPU virtual address.
- CPU physical address.
- DMA address / IOVA.
- PCIe bus address.
- Endpoint-local address.

These are not interchangeable. Linux drivers should use the DMA API rather than assume a CPU physical address is directly usable by a PCIe device.

### 11.3 IOMMU

An IOMMU can translate device-visible IOVAs to host physical pages and enforce access permissions. Depending on platform capabilities, PCIe features such as ATS, PASID and PRI can support more advanced device address translation and process address-space use cases.

### 11.4 DMA direction examples

- Endpoint reads host memory: Endpoint issues Memory Read TLPs.
- Endpoint writes host memory: Endpoint issues posted Memory Write TLPs.
- Host reads Endpoint BAR: Root Complex issues Memory Read TLP; Endpoint returns Completion with Data.
- Host writes Endpoint BAR: Root Complex issues posted Memory Write TLP.

### 11.5 Coherency

PCIe by itself does not make every DMA operation cache-coherent with every CPU cache. Platform-specific coherent interconnects or features may provide additional behavior, but the driver must use the platform DMA/coherency contract.

For a non-coherent path, software may need DMA map/unmap or synchronization operations so that caches and device-visible memory agree.

**Common bug:** The Endpoint writes a descriptor completion to DRAM, but the CPU reads an old cache line because the buffer was not synchronized using the correct DMA API.

---

## 12. MSI and MSI-X

### 12.1 Why message-signaled interrupts exist

Legacy INTx uses level-signaled interrupt pins and can be shared. MSI replaces the pin event with a special Memory Write transaction to a programmed address and data value. MSI-X extends the model with a table of independently programmable vectors and masking controls.

### 12.2 MSI

- Device is programmed with an interrupt message address and data.
- When an event occurs, the device issues a Memory Write carrying the interrupt message.
- The Root Complex/platform interrupt logic routes it to the appropriate CPU interrupt mechanism.

### 12.3 MSI-X

- MSI-X Table resides in a BAR-mapped region.
- Each vector has an address, data and vector-control state.
- Pending Bit Array (PBA) records pending events when masked.
- MSI-X supports many independently controlled vectors.

### 12.4 Linux driver view

Use the Linux PCI API to allocate vectors rather than hard-code platform interrupt routing. A driver normally:

1. Enables the device.
2. Requests resources.
3. Sets DMA masks.
4. Allocates MSI/MSI-X vectors.
5. Registers handlers.
6. Initializes queues and clears stale device status.
7. Enables device interrupt generation only after the handler and queues are ready.

MSI/MSI-X are not just an interrupt pin with a different name; they are memory-write transactions with ordering and address-routing implications.

---

## 13. Ordering, tags, traffic classes and performance

### 13.1 Outstanding requests and tags

A requester can issue multiple non-posted requests and use Tags to associate returned Completions with the original requests. More outstanding requests can improve throughput by hiding round-trip latency, provided the device, bridge and Root Complex have enough resources.

### 13.2 Ordering

PCIe defines ordering rules across transaction classes and attributes. Posted writes, non-posted requests and Completions cannot be arbitrarily reordered. Relaxed Ordering and other attributes can permit additional reordering where supported and correctly used.

The application/bridge must not assume that all TLPs behave like a single strongly ordered CPU instruction stream.

### 13.3 Traffic Class and Virtual Channel

Traffic Class labels traffic. Virtual Channels provide separate flow-control resources and arbitration paths where implemented. A system must avoid credit/resource dependencies that can create deadlock.

### 13.4 Performance model

Useful throughput depends on:

- Negotiated generation.
- Negotiated lane width.
- Encoding and Flit overhead.
- TLP header/payload ratio.
- MPS and MRRS.
- Completion latency and tag count.
- Credit availability.
- Switch/Root Complex buffering.
- AXI/NoC bandwidth and arbitration.
- DMA descriptor efficiency.
- IOMMU translation and memory-controller behavior.

A link's headline bandwidth is not the same as application payload bandwidth.

---

## 14. Practical SoC integration: 64-bit PCIe address and 128-bit AXI data

This case study connects PCIe to a common SoC DMA architecture.

### 14.1 Example block diagram

~~~mermaid
flowchart LR
  CPU[CPU / Driver] --> RC[PCIe Root Complex]
  RC --> PHY[PCIe PHY / SerDes]
  PHY --> LINK[PCIe x4 Link]
  LINK --> EP[PCIe Endpoint]
  EP --> TLP[TLP Request / Completion Engine]
  TLP --> BR[PCIe-to-AXI Bridge]
  BR --> AXI[AXI 128-bit Data Path]
  AXI --> DMA[DMA Engine]
  DMA --> DDR[System DDR]
~~~

Assumptions:

- PCIe address path: 64 bits.
- AXI address path: 64 bits.
- AXI data width: 128 bits.
- AXI clock: 500 MHz.
- PCIe link: Gen 4 x4.
- DMA buffers are mapped by the host DMA API.
- This is a generic integration example, not a description of a specific vendor core.

### 14.2 AXI bandwidth

A 128-bit AXI data bus transfers 16 bytes per beat.

At 500 MHz:

**16 bytes × 500,000,000 beats/s = 8,000,000,000 bytes/s = 8 GB/s**

This is the theoretical peak for one data channel assuming one beat per cycle with no bubbles.

### 14.3 PCIe Gen 4 x4 line-coded bandwidth

Gen 4 is 16 GT/s per lane and uses 128b/130b encoding.

Per lane, before TLP/DLLP overhead:

**16 GT/s × (128/130) ÷ 8 = 1.969 GB/s**

For x4:

**1.969 GB/s × 4 = 7.877 GB/s per direction**

The internal AXI path is nominally 8 GB/s, so the PCIe link is slightly below the theoretical AXI beat rate before PCIe packet overhead. Actual payload throughput is lower.

### 14.4 Bridge responsibilities

The bridge must define:

- How a PCIe Memory Read becomes an AXI read.
- How returned AXI data is packetized into Completion TLPs.
- How PCIe Memory Writes become AXI writes.
- How byte enables map to AXI WSTRB.
- How 3-Dword/4-Dword headers are parsed.
- How tags and outstanding requests are tracked.
- How AXI IDs are allocated and mapped.
- How split Completions are generated.
- How non-posted request buffers and posted write buffers are sized.
- How ordering is preserved across the bridge.
- How errors map to PCIe Completion Status or local AXI responses.
- How reset drains or discards outstanding work safely.
- How inbound and outbound address windows are translated.

### 14.5 Critical posted-write caveat

A PCIe Memory Write is posted and does not receive a Completion TLP. The bridge may return an AXI write response when the write is safely accepted into a defined internal buffer or after a stronger implementation-specific condition. That behavior must be documented. It must not be mistaken for proof that the final remote destination has completed the write.

### 14.6 4 KiB boundary and burst splitting

DMA engines and bridges must split requests according to PCIe request constraints and downstream AXI burst rules. A robust design calculates the remaining bytes to the next 4 KiB boundary and limits each request accordingly.

Example: address **0x1FF0**, requested length 64 bytes.

Bytes until the next 4 KiB boundary:

**0x2000 - 0x1FF0 = 0x10 = 16 bytes**

The request is split into a 16-byte segment at 0x1FF0, then a 48-byte segment at 0x2000, subject to the other request-size and alignment constraints.

---

## 15. Clock, reset and power integration

### 15.1 Clock

The design typically includes:

- Reference clock for the PHY.
- PHY recovered/parallel interface clocks.
- PCIe user/application clock.
- AXI/NoC clock.
- Management/configuration clock.

Clock-domain crossings must be handled between PHY, controller, AXI and management domains. The exact clocking architecture is core- and PHY-specific.

### 15.2 Reset

Common reset concepts:

- PERST# from the platform.
- PHY reset.
- Controller/core reset.
- AXI/application reset.
- Function-Level Reset (FLR), where supported.
- Hot reset and link reset behavior.

A safe reset sequence must account for reference-clock stability, PHY readiness, controller initialization, LTSSM entry and software enumeration. Resetting the AXI side while a TLP or DMA operation is in flight requires a documented drain, abort or reinitialization policy.

### 15.3 Power management

- L0: active.
- L0s: shallow link power state where supported.
- L1: deeper link idle state.
- L1 substates: platform/device-supported low-power refinements.
- L2/L3 Ready: transition toward deeper power removal conditions.
- Device D-states: D0 through D3hot/D3cold in platform power management.

ASPM policy, device power state and platform clock/power gating must be coordinated. A device can be logically enabled but not ready to accept traffic after a low-power transition until the required wake and link recovery sequence completes.

---

## 16. Register programming and software model

PCIe does not have one universal controller register map. Separate these register/configuration spaces:

1. **PCIe Configuration Space:** standardized header, BARs and capabilities.
2. **PCIe Controller Management Registers:** implementation-specific LTSSM, link status, error, PHY and interrupt registers.
3. **Endpoint BAR Registers:** device-specific functional registers exposed to the host.
4. **Root Complex Registers:** implementation/platform-specific outbound and inbound windows, bus configuration, interrupt and IOMMU controls.

### 16.1 Example configuration fields

| Field | Purpose |
|---|---|
| Vendor ID / Device ID | Identifies function |
| Command | Enables memory/I/O decode and bus mastering |
| Status | Reports status/capability information |
| BAR0…BAR5 | Advertises Endpoint apertures |
| Capability Pointer | Starts conventional capability chain |
| PCIe Capability | Link/device capability and status |
| MSI / MSI-X Capability | Interrupt configuration |
| AER Extended Capability | Advanced error reporting |
| SR-IOV Extended Capability | Virtual Function configuration, when implemented |

### 16.2 Linux driver initialization outline

~~~c
static int my_pci_probe(struct pci_dev *pdev,
                        const struct pci_device_id *id)
{
    int ret;

    ret = pci_enable_device_mem(pdev);
    if (ret)
        return ret;

    ret = pci_request_regions(pdev, "my_pcie_dev");
    if (ret)
        goto err_disable;

    ret = dma_set_mask_and_coherent(&pdev->dev, DMA_BIT_MASK(64));
    if (ret)
        goto err_regions;

    /* Allocate vectors before enabling device-side interrupts. */
    ret = pci_alloc_irq_vectors(pdev, 1, 8,
                                PCI_IRQ_MSI | PCI_IRQ_MSIX);
    if (ret < 0)
        goto err_regions;

    /* Map BARs, allocate DMA rings, initialize queues,
       register handlers, clear stale status, then enable engines. */

    pci_set_master(pdev);
    return 0;

err_regions:
    pci_release_regions(pdev);
err_disable:
    pci_disable_device(pdev);
    return ret;
}
~~~

This is an illustrative skeleton, not a complete production driver. A real driver must track which resources were successfully acquired and unwind them in reverse order. It must also register IRQ handlers, map BARs, allocate DMA buffers, configure queue state, stop engines during removal and free all resources safely.

### 16.3 Linux APIs worth knowing

- **pci_enable_device_mem()**
- **pci_request_regions()**
- **pci_iomap() / pcim_iomap_regions()**
- **dma_set_mask_and_coherent()**
- **dma_alloc_coherent()**
- **dma_map_single() / dma_unmap_single()**
- **pci_alloc_irq_vectors()**
- **request_irq()**
- **pci_set_master()**
- **pci_save_state() / pci_restore_state()**

Use current kernel documentation and the target kernel's headers/source for exact API details.

---

## 17. Common design bugs and failure signatures

| Symptom | Likely causes | First checks |
|---|---|---|
| No receiver detected | Power, PERST#, lane wiring, PHY termination, refclk | Check rails, refclk, PERST#, Rx detect |
| Stuck in Polling | Signal integrity, clocking, TS1/TS2 mismatch | LTSSM trace, PHY status, analyzer |
| Stuck in Configuration | Lane mapping, width negotiation, training sequence issue | Lane numbers, polarity, width status |
| Repeated Recovery | Equalization, jitter, channel loss, partner mismatch | Link speed, equalization status, eye |
| Link trains x1 instead of x4 | Failed lanes, board routing, lane reversal configuration | Per-lane status and lane mapping |
| Device not enumerated | Config TLP failure, bus numbering, reset timing | Config reads, Vendor ID, Root Port logs |
| BAR read returns all ones | Device absent, decode disabled, invalid mapping | BDF, link status, BAR sizing |
| DMA reads wrong data | IOVA/physical confusion, IOMMU, cache sync | DMA API, IOMMU fault log, descriptors |
| DMA write appears delayed | Posted-write buffering, missing fence/readback | Ordering attributes and completion contract |
| Completion Timeout | Missing completer response, dropped TLP, tag issue | Tags, completion timeout, AER |
| Unsupported Request | Invalid address/type/length/attribute | Capture TLP header and endpoint decode |
| MSI not received | Wrong address/data, vector mask, interrupt routing | MSI/MSI-X capability and platform route |
| Throughput below target | Small payloads, few tags, credit stalls, AXI bottleneck | MPS/MRRS, outstanding reads, counters |
| AER Receiver Error storm | Marginal channel, jitter, equalization | Per-lane BER/error counters and eye |
| Works at Gen 3 but not Gen 4 | Channel margin or PHY preset issue | Equalization, loss, reference clock, retimer |

---

## 18. Pre-silicon verification plan

### 18.1 LTSSM and PHY-facing tests

- Receiver detection pass/fail.
- TS1/TS2 exchange and timeout.
- x1/x2/x4/x8/x16 width negotiation as designed.
- Supported speed negotiation and fallback.
- Lane reversal and polarity inversion.
- Gen 3+ equalization and Recovery.
- Hot reset and fundamental reset.
- Link down/up and surprise removal.
- ASPM entry/exit and wakeup.

### 18.2 Transaction-layer tests

- 3-Dword and 4-Dword Memory requests.
- Posted Memory Writes.
- Non-posted Memory Reads.
- Split Completion handling.
- Tag allocation, exhaustion and reuse.
- Byte enables, alignment and boundary splitting.
- MPS/MRRS limits.
- Unsupported Request and Completer Abort.
- Completion Timeout.
- Traffic Class and Virtual Channel behavior.
- Ordering and Relaxed Ordering cases.
- Poisoned TLP and ECRC cases where supported.

### 18.3 DMA and bridge tests

- 32-bit and 64-bit DMA addresses.
- IOMMU enabled/disabled configurations.
- Read/write data integrity under random backpressure.
- Unaligned buffers and partial byte enables.
- 4 KiB boundary splitting.
- Descriptor ring wrap and ownership.
- AXI ID exhaustion and response reordering.
- Reset while requests are outstanding.
- Posted-write buffering and drain.
- MSI/MSI-X after DMA completion.
- Cache-coherency and memory-barrier scenarios.

### 18.4 Assertions and coverage

Example protocol-level properties for a generic AXI-stream TLP interface:

~~~systemverilog
// Once a packet beat is presented, its payload and sidebands
// remain stable until the receiver accepts it.
property p_tlp_stable_when_stalled;
  @(posedge user_clk) disable iff (!user_reset_n)
    tvalid && !tready |=> tvalid &&
      $stable({tdata, tkeep, tlast, tuser});
endproperty
assert property (p_tlp_stable_when_stalled);

// A Completion must match an outstanding request tag.
// The scoreboard owns the outstanding-tag table.
~~~

Additional checks:

- No duplicate outstanding Tag allocation within the applicable requester context.
- No Completion accepted for an unknown Tag.
- No buffer overrun when credits are exhausted.
- No request crosses an illegal boundary.
- No descriptor is reused before ownership returns.
- Reset clears or safely retires outstanding state.
- MSI/MSI-X is not emitted before queue state and interrupt routing are valid.

Coverage should cross speed × width × TLP type × payload size × tag occupancy × backpressure × reset/error scenario.

---

## 19. Post-silicon bring-up and characterization

### 19.1 Bring-up order

1. Validate power rails and reference clock.
2. Confirm PERST# timing and reset release.
3. Check receiver detection.
4. Observe LTSSM state progression.
5. Confirm negotiated link width and speed.
6. Confirm Data Link initialization and flow-control state.
7. Enumerate configuration space.
8. Read Vendor ID, Device ID and BAR assignments.
9. Test BAR MMIO reads/writes.
10. Enable bus mastering and verify DMA.
11. Enable MSI/MSI-X and validate interrupts.
12. Run sustained traffic and error-injection tests.
13. Exercise reset, hot-plug, ASPM and recovery.
14. Characterize across voltage, temperature, board and device lots.

### 19.2 Debug instruments

- PCIe protocol analyzer: TLP/DLLP, training sequences, replay and link events.
- High-bandwidth oscilloscope with differential probes: eye, jitter, amplitude and channel behavior.
- BERT or PHY diagnostics: BER and margining.
- JTAG/embedded logic analyzer: internal controller/AXI signals.
- Firmware/OS logs: enumeration, AER, IOMMU faults and driver recovery.
- Performance counters: payload bytes, outstanding requests, replay, credit stalls and latency.

### 19.3 AER interpretation

Advanced Error Reporting distinguishes correctable and uncorrectable errors, with uncorrectable errors further classified by severity. Linux AER support gathers error information, reports it and coordinates recovery through driver callbacks.

Examples include:

- Receiver Error.
- Bad TLP / Bad DLLP.
- Replay Timer Timeout.
- Completion Timeout.
- Unsupported Request.
- Completer Abort.
- Poisoned TLP.
- Surprise Down.

AER logs should be correlated with the TLP header, LTSSM trace, PHY counters and the exact traffic being exercised. AER is a symptom/reporting mechanism; it does not automatically identify the physical root cause.

### 19.4 Characterization matrix

| Dimension | Sweep / observe |
|---|---|
| Speed | Gen 1 through maximum supported generation |
| Width | x1, x2, x4, x8, x16 as implemented |
| Voltage | Platform min/nominal/max within qualification limits |
| Temperature | Qualified cold/room/hot points |
| Channel | Board, connector, cable, retimer and package variants |
| Traffic | Read-heavy, write-heavy, mixed, small and large payload |
| Concurrency | Tags, DMA queues, multiple functions and switch paths |
| Power | L0, ASPM, D-state transitions and wakeup |
| Reliability | Long-duration traffic, retrain, reset and fault injection |

---

## 20. Hands-on labs

### Lab 1 — Decode enumeration

Use **lspci -nnvv** and configuration-space dumps to identify Vendor ID, Device ID, class code, BARs, capabilities, link speed and width. Explain each field you inspect.

### Lab 2 — Decode a Memory Read

Given a captured Memory Read TLP, identify Fmt/Type, Requester ID, Tag, Length, First/Last DW Byte Enable and address. Then match the Completion(s) using Requester ID and Tag.

### Lab 3 — BAR sizing and MMIO

Write a small Endpoint model or use a public FPGA PCIe example. Implement a BAR aperture, verify sizing and perform host MMIO reads/writes. Test unmapped offsets and access permissions.

### Lab 4 — DMA descriptor engine

Build a descriptor ring with producer/consumer indices. Implement 64-bit DMA addresses, 4 KiB boundary splitting, posted writes, read completions and MSI notification. Add backpressure and reset tests.

### Lab 5 — AXI/PCIe bridge

Model a 128-bit AXI data path and 64-bit address path. Map AXI reads to PCIe Memory Reads and Completions back to AXI R responses. Map AXI writes to posted Memory Writes and document exactly when the bridge asserts AXI BVALID.

### Lab 6 — Bring-up failure triage

Create three injected failures: PERST# released before the clock is stable, a DMA descriptor using the wrong address domain, and an incorrect MSI-X vector mapping. For each, define expected LTSSM/OS/driver evidence and a debug sequence.

---

## 21. Interview questions

1. Why did PCIe replace the shared parallel PCI bus?
2. What is the difference between a lane and a link?
3. Explain the Transaction, Data Link and Physical layers.
4. What is the LTSSM? Describe Detect, Polling, Configuration, L0 and Recovery.
5. What are TS1 and TS2 ordered sets used for?
6. What is the difference between a TLP and a DLLP?
7. Explain posted, non-posted and Completion transactions.
8. Why does a Memory Read require a Completion but a Memory Write normally does not?
9. What is a Tag and why can multiple Tags be outstanding?
10. What are PH, PD, NPH, NPD, CplH and CplD credits?
11. Explain 3-Dword versus 4-Dword TLP headers.
12. What is a BAR? How is its size discovered?
13. What is BDF addressing?
14. Explain Endpoint-initiated DMA versus CPU-initiated BAR access.
15. What is the difference between a CPU physical address and a DMA address?
16. How do MSI and MSI-X differ from legacy INTx?
17. Why can a posted write create subtle bridge response semantics?
18. How do MPS, MRRS, tags and completion latency affect throughput?
19. What changes in PCIe 6.0 Flit Mode compared with conventional packet mode?
20. A link trains at Gen 1 x1 instead of Gen 4 x4. What is your debug sequence?

---

## 22. Design-review checklist

### Architecture
- [ ] RC/EP/Switch topology and lane allocation documented.
- [ ] Supported speed and width match the PHY and board.
- [ ] Address windows and BAR apertures reviewed.
- [ ] Inbound/outbound translation and IOMMU policy documented.

### Transactions and DMA
- [ ] Posted/non-posted behavior and Completion handling reviewed.
- [ ] Tag, credit, MPS and MRRS resources sized.
- [ ] Ordering and Relaxed Ordering use reviewed.
- [ ] 4 KiB splitting and byte enables verified.
- [ ] DMA address domain and cache coherency documented.
- [ ] MSI/MSI-X routing and masking verified.

### PHY and platform
- [ ] Refclk architecture and SSC mode match.
- [ ] PERST# and power sequencing reviewed.
- [ ] Lane mapping, polarity and equalization validated.
- [ ] ASPM, wake and reset interactions reviewed.

### Verification and debug
- [ ] LTSSM, TLP, flow-control and error coverage closed.
- [ ] CDC/RDC and reset-in-flight cases tested.
- [ ] AER and recovery behavior tested.
- [ ] Protocol analyzer and PHY observability available.
- [ ] Voltage/temperature/channel characterization planned.

---

## 23. Normative specification versus implementation examples

| Topic | Source of truth |
|---|---|
| TLP/DLLP formats, LTSSM, flow control, ordering, electrical requirements | Applicable PCI Express Base Specification and ECNs |
| AXI-stream TLP descriptors and port widths | Vendor IP documentation, e.g. AMD PG213 |
| BAR/configuration enumeration and driver APIs | PCI firmware/platform requirements and Linux PCI documentation |
| AER recovery callbacks | PCIe AER specification plus OS driver model |
| PHY presets, equalization controls and register offsets | Selected PHY/controller vendor documentation |

Do not assume that an AMD, Intel, Synopsys or Cadence controller exposes the same internal register map or AXI-side descriptor format. The PCIe protocol may be interoperable while implementation interfaces differ.

---

## 24. Authoritative references

### Standards and historical sources

1. [PCI-SIG — PCI Express Base Specification Revision 7.0](https://pcisig.com/PCIExpress/Spec/Base/_7.0) — released to members 2025-06-11; defines electrical, protocol, platform architecture and programming-interface requirements.
2. [PCI-SIG — Evolution of the PCI Express Specification](https://pcisig.com/blog/evolution-pci-express-specification-its-sixth-generation-third-decade-and-still-going-strong) — historical and design-rationale article, 2022-01-11.
3. [PCI-SIG — PCIe 7.0 v0.9 final draft announcement](https://pcisig.com/blog/pcie-70-specification-version-09-final-draft-now-available-member-review) — 2025-03-18.
4. [PCI-SIG — PCIe 6.0 specification overview](https://pcisig.com/pci-express-6.0-specification) — PAM4, Flit Mode, FEC and CRC.
5. [PCI-SIG — What is Flit Mode?](https://pcisig.com/what-flit-mode-and-why-did-pci-sig-move-unit-data-exchange) — fixed 256-byte Flit rationale.

### Public implementation documentation

6. [Linux kernel — How To Write PCI Drivers](https://docs.kernel.org/PCI/pci.html) — enumeration, configuration, resources, DMA and driver lifecycle.
7. [Linux kernel — MSI Driver Guide](https://docs.kernel.org/PCI/msi-howto.html) — MSI/MSI-X driver APIs.
8. [Linux kernel — PCIe AER Driver Guide](https://docs.kernel.org/6.12/PCI/pcieaer-howto.html) — error reporting and recovery.
9. [AMD PG213 — UltraScale+ Devices Integrated Block for PCI Express](https://docs.amd.com/r/en-US/pg213-pcie4-ultrascale-plus/Requester-Request-Interface) — AXI4-Stream request/completion interfaces, configuration and interrupt integration. This is a vendor implementation example, not the PCIe normative specification.
10. [AMD PG213 — Configuration Status Interface](https://docs.amd.com/r/en-US/pg213-pcie4-ultrascale-plus/Configuration-Status-Interface) — link status, negotiated width and speed.
11. [AMD PG213 — Receive Transaction Ordering](https://docs.amd.com/r/en-US/pg213-pcie4-ultrascale-plus/Receive-Transaction-Ordering) — implementation-level ordering behavior.

### Reading discipline

PCI-SIG Base Specifications are member-access controlled. Public PCI-SIG articles and FAQs explain selected architecture choices but do not replace the normative specification. For design sign-off, use the exact specification revision, applicable ECNs, compliance requirements and the licensed PHY/controller integration guide for the silicon generation being implemented.

---

## 25. Session summary

PCIe is more than a fast serial PHY. It is a layered, packetized, credit-controlled, full-duplex switched I/O fabric. Correct SoC integration requires the PHY and LTSSM to establish a reliable link, the Data Link Layer to deliver packets reliably, the Transaction Layer to preserve request/completion semantics, and the Root Complex/Endpoint software contract to map addresses, manage DMA, route interrupts and recover from errors.

The most important debugging habit is to separate the failure into layers:

1. **Electrical/PHY:** Is there a valid receiver and a stable link?
2. **LTSSM/Data Link:** Did training and Data Link initialization complete?
3. **Transaction:** Are TLPs valid, credited, routed and completed?
4. **Address/DMA:** Are BARs, IOVAs, IOMMU and cache semantics correct?
5. **Interrupt/software:** Are MSI/MSI-X, driver ordering and recovery correct?

A system can have a perfectly trained link and still fail every DMA transfer because its address translation or coherency contract is wrong. Conversely, correct RTL and software cannot compensate for a marginal high-speed channel.

**Next lesson: Session 25 — Ethernet MAC/PCS/PMA, DMA rings, descriptors, timestamping, flow control, link training and silicon debug.**
