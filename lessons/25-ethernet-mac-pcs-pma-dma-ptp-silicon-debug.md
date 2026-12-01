# Lesson 25 — Ethernet: MAC, PCS/PMA, DMA, PTP and Silicon Debug

**Curriculum:** SoC Basics-to-Masterclass  
**Session:** 25 of 38  
**Suggested duration:** 60 minutes, plus hands-on labs  
**Level:** Protocol fundamentals through MAC/PHY integration, DMA, Linux driver, verification and post-silicon characterization  
**Scope:** 10/100/1000 Ethernet foundations, 10G/25G datapaths and scaling principles toward 100G/400G/800G. Higher-speed PHY details are treated as architecture examples; each PHY variant must be checked against the applicable IEEE 802.3 clause.

> **Source discipline.** IEEE 802.3 is the normative source for Ethernet MAC and PHY requirements. This lesson is an original educational explanation, not a replacement for the licensed standard. Linux documentation describes software interfaces; AMD PG292/PG210 are vendor-specific implementation examples. Engineering interpretations and illustrative register/descriptor models are labelled as such. No proprietary internal design story is asserted.

---

## 1. Learning outcomes and 60-minute plan

By the end of this lesson, an engineer should be able to:

1. Explain why Ethernet evolved from a shared coaxial medium to switched full-duplex links and high-speed serial PHYs.
2. Draw an SoC Ethernet datapath from DDR and DMA through MAC, PCS, PMA, PMD and the external medium.
3. Distinguish MAC, Reconciliation Sublayer, MII, PCS, PMA, PMD, MDI and PHY management.
4. Decode a conventional Ethernet frame, including preamble, SFD, addresses, Length/Type, VLAN tag, padding and FCS.
5. Explain the difference between historical CSMA/CD half-duplex behavior and modern switched full-duplex operation.
6. Compare MII, RMII, GMII, RGMII, SGMII, 1000BASE-X, XGMII and higher-speed serial interfaces.
7. Explain PHY reset, MDIO management, auto-negotiation, link training, PCS block lock and FEC at the appropriate speed.
8. Design a descriptor-ring DMA path and reason about ownership, memory barriers, cache coherency and IOMMU translation.
9. Explain Linux netdev, NAPI, phylib/phylink, ethtool and PTP hardware-clock integration.
10. Build a pre-silicon test plan and a disciplined post-silicon link/throughput/timestamp debug sequence.

### Suggested 60-minute schedule

| Time | Topic |
|---:|---|
| 0–5 min | Ethernet history, motivation and standardization |
| 5–12 min | SoC architecture: MAC through PHY |
| 12–20 min | Frame format, FCS, inter-packet gap and flow control |
| 20–28 min | MII family, PCS/PMA/PMD, MDIO and link establishment |
| 28–38 min | TX/RX DMA descriptor rings, AXI and coherency |
| 38–44 min | Linux driver, NAPI, RSS, offloads and PTP |
| 44–51 min | Throughput, packet-rate and latency calculations |
| 51–56 min | Verification and post-silicon failure analysis |
| 56–60 min | Design review and interview checkpoint |

---

## 2. Why Ethernet exists

Ethernet is the dominant wired LAN technology because it provides a common frame format and MAC service while allowing many physical implementations: coax, twisted pair, optical fiber, backplane and single-pair links.

Typical SoC use cases include:

- Application processors with 10/100/1000 Ethernet.
- Automotive and industrial controllers using 100BASE-T1 or 1000BASE-T1 variants.
- Network processors, switches and routers.
- Storage and compute SoCs using 10G/25G/100G Ethernet.
- Camera gateways, audio-over-IP endpoints and time-sensitive networking devices.
- FPGA/SoC platforms with an Ethernet MAC connected to an external PHY or optical module.

Ethernet is not just an RJ45 connector. The connector, magnetics, PHY, MAC and Linux network driver are separate parts of a larger system.

---

## 3. Historical backstory and design rationale

This section separates dated public history from engineering interpretation.

### 3.1 Documented milestones

| Date | Milestone | Why it mattered |
|---|---|---|
| 1973 | Ethernet developed at Xerox PARC by Robert Metcalfe and colleagues | Connected computers and shared resources over a local medium |
| 1976 | Metcalfe and David Boggs publicly presented the early Ethernet concept | Public technical communication helped establish the architecture |
| 1980 | DEC, Intel and Xerox published the DIX Ethernet specification | Created a multi-vendor ecosystem before IEEE standardization |
| 1983 | IEEE 802.3 standard approved | Formalized the MAC and physical-layer family |
| 1990 | 10BASE-T standardized | Twisted-pair structured cabling and hub/star wiring made deployment easier |
| 1995 | Fast Ethernet 100 Mb/s amendment 802.3u | Increased desktop and server access bandwidth |
| 1998 | Gigabit Ethernet amendments 802.3z/802.3ab | Brought 1 Gb/s to fiber and copper links |
| June 2002 | IEEE 802.3ae-2002 approved | Standardized 10 Gigabit Ethernet |
| 2010 | 40/100 Gigabit Ethernet amendments approved | Responded to data-center and backbone bandwidth demand |
| 2022 | IEEE 802.3-2022 consolidated edition published | Consolidated the broad standard family |
| 16 February 2024 | IEEE 802.3df-2024 approved | Added 400 Gb/s and 800 Gb/s MAC/PHY parameters |

IEEE's 2023 anniversary article identifies 1973 as the invention year and describes the original problem as connecting computers and shared printers. IEEE's own 1976 diagram archive preserves the original Ethernet presentation drawing. The 1983 standardization and later generations are documented by IEEE. See the references at the end.

### 3.2 What existed before Ethernet?

Before LAN technologies became widespread, systems used point-to-point serial links, terminal connections, modem links and vendor-specific local networking. A shared local medium offered a practical way for multiple computers to communicate without a dedicated cable between every pair.

Early Ethernet used a shared coaxial cable and carrier-sense multiple access with collision detection (CSMA/CD). Stations listened before transmitting; if a collision occurred, they stopped and retried after a backoff interval.

### 3.3 Why the architecture changed

**Documented facts:**

- IEEE 802.3 includes both historical shared-medium half-duplex behavior and full-duplex operation.
- Modern switched Ethernet links are generally point-to-point and full duplex.
- IEEE 802.3 defines a common MAC while allowing speed-specific Media Independent Interfaces and many PHY types.

**Engineering interpretation:**

- Switching removed the shared collision domain as the dominant topology.
- Serial high-speed lanes reduced the pin-count and routing burden associated with wide parallel buses at very high rates.
- Separating MAC, PCS and PMA functions allowed a common MAC service to work with different media and encoding schemes.
- Standardized interfaces and PHY negotiation made multi-vendor interoperability possible, although real interoperability still depends on matching supported modes, firmware and board design.

Do not describe CSMA/CD collision handling as a normal feature of a modern full-duplex switched MAC. It is retained in the standard for half-duplex operation, but is not used on ordinary full-duplex links.

### 3.4 Speed evolution and current standards context

IEEE 802.3-2022 describes a common MAC and MIB with selected operating speeds from 1 Mb/s through 400 Gb/s. IEEE 802.3df-2024 added 400 Gb/s and 800 Gb/s MAC/PHY parameters. The IEEE SA project page also lists P802.3dj as a proposed amendment covering 1.6 Tb/s MAC parameters and additional high-speed PHYs; a proposed project is not the same as an approved published standard.

The important architectural trend is not simply a faster MAC clock. Higher rates require changes in lane count, modulation, FEC, clock recovery, equalization, package/channel design and thermal/power management.

---

## 4. Ethernet in the SoC: complete block architecture

~~~mermaid
flowchart LR
  CPU[CPU / Linux network stack] --> DESC[TX/RX descriptor rings]
  DESC <--> DMA[Ethernet DMA]
  DDR[(DDR / system memory)] <--> DMA
  DMA <--> MAC[Ethernet MAC]
  MAC <--> PCS[PCS]
  PCS <--> PMA[PMA / SerDes]
  PMA <--> PMD[PMD / optical or copper front end]
  PMD <--> MDI[MDI / cable / magnetics / connector]
  MDIO[MDIO controller] --> PHY[External PHY management]
  PHY --- PMD
  CFG[AXI-Lite / APB control] --> MAC
  IRQ[IRQ / MSI / NAPI] <-- MAC
  PHC[PTP hardware clock] <--> MAC
~~~

### 4.1 Functional blocks

| Block | Responsibility |
|---|---|
| TX DMA | Reads packet buffers and descriptors from system memory |
| RX DMA | Writes received packet data and completion status to memory |
| MAC | Frame construction/parsing, addresses, FCS, filtering and MAC control |
| Reconciliation Sublayer (RS) | Adapts MAC service to the selected MII |
| MII / client interface | Transfers data and control between MAC and PHY-side logic |
| PCS | Coding/decoding, block or symbol alignment and lane distribution as applicable |
| PMA | Serializes/deserializes and performs physical-medium attachment functions |
| PMD | Medium-dependent electrical/optical signaling functions |
| MDI | Connector/cable-facing interface |
| PHY management | MDIO/MDC configuration and status access |
| PTP timestamp unit | Captures ingress/egress time at a defined hardware point |
| Statistics/interrupt block | Counts events and reports errors/completions |

A specific device may integrate MAC, PCS and PMA in one IP, use an external PHY, or connect an integrated PCS to a separate SerDes. Always read the actual product integration guide.

### 4.2 MAC versus PHY

- **MAC:** Understands Ethernet frames and link-layer control.
- **PCS:** Encodes and decodes symbols or blocks and may perform lane alignment.
- **PMA:** Handles the physical attachment and serial data path.
- **PMD:** Implements the medium-dependent signaling function.
- **PHY:** Commonly refers to the physical-layer device or integrated physical-layer implementation; its exact boundary depends on the standard clause and product architecture.

The MAC normally does not directly drive an RJ45 cable. A copper PHY performs line coding, equalization, echo cancellation and analog front-end functions required by the particular copper standard.

---

## 5. Ethernet frame format

A conventional Ethernet frame on the wire is:

~~~text
+----------+-----+----------------+----------------+-------------+------------------+------+
| Preamble | SFD | Destination    | Source         | Length/Type | Data + Pad       | FCS  |
| 7 bytes  | 1 B | MAC: 6 bytes    | MAC: 6 bytes   | 2 bytes     | 46..1500 bytes   | 4 B  |
+----------+-----+----------------+----------------+-------------+------------------+------+
~~~

| Field | Purpose |
|---|---|
| Preamble | Seven octets of alternating 1/0 pattern (commonly 0x55) for receiver synchronization |
| SFD | Start Frame Delimiter (commonly 0xD5) marks the frame boundary |
| Destination MAC | 48-bit destination address |
| Source MAC | 48-bit source address |
| Length/Type | Length in IEEE 802.3 length interpretation or EtherType in Ethernet II interpretation |
| Data/pad | Payload; padding is inserted when needed to meet minimum frame size |
| FCS | 32-bit frame check sequence using CRC-32 |

**Length accounting:**

- Minimum MAC frame: 64 bytes from Destination Address through FCS.
- Maximum conventional untagged MAC frame: 1518 bytes including FCS.
- A single 802.1Q VLAN tag adds 4 bytes, so the common tagged maximum is 1522 bytes.
- Preamble and SFD add 8 byte-times before the MAC frame.
- The minimum inter-packet gap (IPG) is 96 bit-times, equivalent to 12 byte-times at the MAC data rate.

The preamble/SFD and IPG are wire-time overhead, not part of the 64-byte minimum MAC frame count.

### 5.1 VLAN tag

A common 802.1Q tag is inserted after the source MAC address:

~~~text
Destination | Source | TPID 0x8100 | TCI | Original Length/Type | Payload | FCS
~~~

The Tag Control Information contains priority code point, drop-eligible indicator and VLAN identifier fields. Hardware may strip the VLAN header and report it as metadata; that behavior is an implementation feature, not a universal requirement for every MAC.

### 5.2 FCS and CRC

The FCS protects the frame from the destination address through the data/pad field. The preamble and SFD are not included in the CRC calculation.

The Ethernet CRC-32 generator polynomial is commonly written as:

~~~text
x^32 + x^26 + x^23 + x^22 + x^16 + x^12 + x^11
+ x^10 + x^8 + x^7 + x^5 + x^4 + x^2 + x + 1
~~~

A reflected software implementation often uses 0xEDB88320. Bit order, initialization and final complement conventions matter when comparing a software CRC with a hardware register.

A common integration choice is to strip the received FCS before writing the packet to DDR and to generate FCS during transmit. Some MACs can be configured to preserve FCS. Verify the selected IP's exact behavior before interpreting packet-buffer lengths.

### 5.3 Ethernet addresses

A 48-bit MAC address includes individual/group and universal/local address bits. Important cases:

- Unicast: one destination station.
- Multicast: group destination.
- Broadcast: FF:FF:FF:FF:FF:FF.
- Promiscuous mode: MAC accepts frames beyond its programmed address filters.

Address filtering may use exact-match registers, hash tables, perfect filters or vendor-specific classifiers.

---

## 6. MAC transmit and receive behavior

### 6.1 Transmit path

~~~mermaid
stateDiagram-v2
  [*] --> Idle
  Idle --> FetchDescriptor: TX doorbell / work available
  FetchDescriptor --> FetchPacket: descriptor valid
  FetchPacket --> BuildFrame: packet data available
  BuildFrame --> WaitForMAC: insert source/destination and optional VLAN
  WaitForMAC --> SendPreamble: MAC ready
  SendPreamble --> SendData
  SendData --> SendFCS: final payload byte
  SendFCS --> Complete: frame transmitted
  Complete --> WriteStatus: descriptor completion
  WriteStatus --> Idle
~~~

A simplified TX sequence:

1. Software prepares a packet buffer.
2. Software maps the buffer for DMA and writes descriptor fields.
3. Software publishes ownership to hardware after required memory ordering.
4. Software updates the producer/tail pointer or rings a doorbell.
5. DMA fetches descriptor and packet data.
6. MAC emits preamble/SFD, frame bytes and FCS.
7. MAC enforces IPG before the next frame.
8. DMA writes completion status and optionally raises an interrupt.

The MAC may add padding, VLAN tags, checksums or timestamps if those features are enabled and correctly described by the descriptor.

### 6.2 Receive path

~~~mermaid
stateDiagram-v2
  [*] --> RXIdle
  RXIdle --> DetectFrame: carrier / PCS receive valid
  DetectFrame --> ParseHeader: SFD detected
  ParseHeader --> Filter: destination and type available
  Filter --> Drop: filter rejects
  Filter --> WriteBuffer: frame accepted
  WriteBuffer --> CheckFCS: end of frame
  CheckFCS --> ReportGood: FCS and length valid
  CheckFCS --> ReportError: FCS / length / symbol error
  ReportGood --> WriteDescriptor
  ReportError --> WriteDescriptor
  Drop --> RXIdle
  WriteDescriptor --> RXIdle
~~~

A typical RX path:

1. PHY/PCS reports received data and status.
2. MAC identifies frame boundaries and parses headers.
3. Address/VLAN/filter logic accepts or drops the frame.
4. RX FIFO absorbs short-term bus and DMA backpressure.
5. DMA writes packet bytes into an available RX buffer.
6. Descriptor receives length, status, checksum and optional timestamp metadata.
7. Interrupt moderation may delay notification until a packet count or timer threshold.
8. Linux NAPI polls descriptors, creates/attaches an skb and passes packets up the stack.

A frame can be valid at the PHY but dropped by the MAC filter, DMA engine, descriptor starvation or Linux stack. Debug counters at each boundary.

---

## 7. Flow control and error handling

### 7.1 Pause frames

IEEE 802.3x MAC Control PAUSE is a link-level flow-control mechanism for full-duplex Ethernet. A PAUSE frame uses the MAC Control EtherType 0x8808 and PAUSE opcode 0x0001. The pause time is expressed in 16-bit quanta, where one quantum is 512 bit-times.

PAUSE is link-wide: it can pause transmission to the peer. It does not provide per-traffic-class isolation.

### 7.2 Priority Flow Control

Priority-based flow control (PFC) is defined in IEEE 802.1Qbb, not as a generic substitute for the basic 802.3x PAUSE mechanism. PFC can pause selected priority classes. It is used in some loss-sensitive data-center designs, but introduces deadlock and congestion-management considerations if configured poorly.

### 7.3 Error classes

| Error | Possible observation |
|---|---|
| FCS/CRC error | Bad-FCS counter increments |
| Alignment/symbol error | PCS or MAC receive error |
| Undersize/oversize | Length counters or frame drop |
| RX FIFO overflow | Frame dropped despite a good wire signal |
| DMA descriptor unavailable | Missed packet / no buffer condition |
| TX underrun | MAC could not be supplied data in time |
| Link down | Carrier/PCS status deasserted |
| Pause storm | Unexpected throughput collapse |
| DMA bus fault | AXI response error or IOMMU fault |

Do not infer a single root cause from one counter. Correlate MAC counters, PCS status, PHY status, DMA ring state and Linux interface statistics.

---

## 8. MII family and MAC-to-PHY interfaces

The Media Independent Interface family decouples the MAC from selected PHY implementations. Width, clocking and signaling differ.

| Interface | Typical use | Main characteristics |
|---|---|---|
| MII | 10/100 Mb/s | 4-bit TX/RX datapaths; 25 MHz at 100 Mb/s and 2.5 MHz at 10 Mb/s |
| RMII | 10/100 Mb/s | 2-bit datapaths with a 50 MHz reference clock |
| GMII | 1 Gb/s | 8-bit datapaths, 125 MHz |
| RGMII | 10/100/1000 Mb/s | 4-bit DDR data paths; clock/data skew must be handled correctly |
| SGMII | 10/100/1000 Mb/s MAC-to-PHY serial interface | 1.25 GBd line with 8b/10b encoding; carries in-band status/control |
| 1000BASE-X | 1 Gb/s fiber/backplane family | 1.25 GBd serial link with 8b/10b; related electrically to SGMII but not identical in control semantics |
| XGMII | 10 Gb/s MAC/PCS interface | 32-bit data plus 4 control bits, commonly at 156.25 MHz |
| XFI | 10 Gb/s serial interface family | Single-lane serial connection between MAC/PCS-side logic and PHY/transceiver implementations |
| QSGMII | Multiple 10/100/1000 ports | Multiplexes four SGMII-like ports over a serial link |
| USXGMII | Multi-rate serial interface family | Carries multiple Ethernet rates over a high-speed serial connection; implementation and supported rates must be checked |

**RGMII timing warning:** RGMII transfers data on both clock edges. The required clock-to-data skew must be provided exactly once by the selected PHY, MAC delay cells or PCB routing. If both ends add delay, setup/hold margin can collapse. If neither adds delay, the interface may fail at 1 Gb/s while appearing to work at lower rates.

**SGMII versus 1000BASE-X:** They may use similar serial coding and line rates, but their in-band control-word interpretation and negotiation behavior differ. Do not select one solely because the serial lane runs at 1.25 GBd.

---

## 9. PCS, PMA, PMD and high-speed PHY evolution

### 9.1 Why a PCS exists

The MAC wants a consistent frame service. The physical medium requires encoding, alignment, lane distribution and sometimes error correction. PCS provides a boundary between the MAC-side interface and the physical attachment functions.

### 9.2 Representative coding examples

| Ethernet family | Representative physical coding |
|---|---|
| 10/100BASE-T | PHY-specific line coding and analog signaling |
| 1000BASE-X | 8b/10b |
| 10GBASE-R | 64b/66b over a 10.3125 GBd serial lane |
| 25GBASE-R | 64b/66b over a 25.78125 GBd serial lane |
| 40G/100G and beyond | Multi-lane PCS distribution, lane alignment and PHY-specific FEC/coding choices |
| 400G/800G families | Multiple high-rate electrical/optical lanes; modulation and FEC depend on the specific PHY clause |

For 10GBASE-R, 64 bits of data/control are carried in a 66-bit block, so the encoded line rate is 10.3125 Gb/s to support a 10 Gb/s MAC rate. Do not generalize that every Ethernet PHY uses 64b/66b or the same lane count.

### 9.3 Auto-negotiation and link training

Auto-negotiation allows link partners to advertise and resolve supported modes. The clause and mechanism depend on the PHY family:

- Clause 28 is associated with traditional copper auto-negotiation.
- Clause 37 is used in 1000BASE-X-related auto-negotiation.
- Clause 73 is used for backplane and higher-speed link modes.
- Clause 72 link training is used by certain backplane PHYs.
- FEC support and negotiation depend on the PHY type and standard clause.

A 1G copper PHY and a 25G backplane PHY do not use identical link establishment procedures.

### 9.4 MDIO management

MDIO/MDC provides a management path to PHY registers. Clause 22 and Clause 45 define management access models. A typical controller has:

- MDC output clock.
- MDIO bidirectional data.
- PHY address.
- Register/device address.
- Read/write command.
- Busy/complete status.

A typical software sequence:

1. Wait until the MDIO engine is idle.
2. Program PHY address and register/device address.
3. Issue read or write command.
4. Wait for completion with timeout.
5. Read returned data or check write completion.
6. Log PHY identifier, basic status, link status and negotiated mode.

Some PHYs require vendor-specific register sequences after reset. These must come from the exact PHY datasheet or board support package, not from generic assumptions.

---

## 10. AXI-Stream and SoC integration interfaces

Many MAC IPs expose packet streams through an AXI4-Stream-like interface and configuration through AXI4-Lite or APB.

A representative transmit stream uses:

| Signal | Meaning |
|---|---|
| TDATA | Packet data bus |
| TVALID | Source presents a valid beat |
| TREADY | Sink can accept a beat |
| TLAST | Marks the final beat of a packet |
| TKEEP | Byte-valid mask on the final or partial beat |
| TUSER | Implementation-defined metadata such as error or timestamp request |

A transfer occurs only when TVALID and TREADY are both asserted at the active clock edge. The source must keep data and sideband fields stable while TVALID is high and TREADY is low.

The exact meaning of TUSER, frame boundaries, error flags and timestamp metadata is IP-specific. Consult the vendor's port description.

### 10.1 Backpressure

If the DMA or downstream interconnect stalls, TREADY may deassert. The MAC-side stream source must retain the current beat. A packet-level FIFO is often used to isolate MAC timing from DDR/NoC latency.

Common bug: the stream source advances its byte pointer when TVALID is high rather than when TVALID && TREADY is high. Under backpressure, this drops or duplicates bytes.

---

## 11. DMA descriptor rings

Ethernet packet rates are too high for one CPU interrupt per byte or per packet at high speed. DMA and descriptor rings move packet data between the MAC and system memory.

### 11.1 Generic descriptor model

This is an illustrative descriptor, not a universal IEEE or vendor register layout.

~~~c
struct eth_desc {
    uint64_t buffer_addr;
    uint32_t buffer_len;
    uint32_t packet_len;
    uint32_t control;  /* OWN, SOF, EOF, checksum, timestamp request */
    uint32_t status;   /* done, errors, checksum result */
    uint64_t timestamp;
};
~~~

Actual descriptors may be 16, 32 or more bytes and may split addresses/flags into several words.

### 11.2 TX ownership sequence

~~~mermaid
sequenceDiagram
  participant CPU as CPU / Driver
  participant MEM as DDR
  participant DMA as Ethernet DMA
  participant MAC as Ethernet MAC
  CPU->>MEM: Write packet buffer
  CPU->>MEM: Fill descriptor address/length/flags
  CPU->>MEM: DMA write barrier; publish OWN
  CPU->>DMA: Update tail pointer / doorbell
  DMA->>MEM: Fetch descriptor and packet data
  DMA->>MAC: Stream packet
  MAC-->>DMA: Frame transmission status
  DMA->>MEM: Write completion/status
  DMA-->>CPU: Interrupt or poll-visible completion
  CPU->>MEM: Reclaim descriptor and packet buffer
~~~

A safe conceptual sequence:

1. Allocate/map packet memory for DMA.
2. Fill descriptor fields while software owns the descriptor.
3. Ensure packet data and descriptor writes are visible to the device.
4. Publish hardware ownership.
5. Ring the producer/tail pointer.
6. Reclaim only after hardware reports completion.
7. Unmap/free the buffer after no device access can remain.

### 11.3 RX ownership sequence

1. Allocate receive buffers.
2. Map buffers for DMA_FROM_DEVICE or use the correct DMA synchronization API.
3. Write buffer address/capacity into descriptors.
4. Publish descriptors to hardware.
5. DMA writes packet data and completion metadata.
6. Driver observes completion after correct ordering.
7. Synchronize streaming DMA memory for CPU access where required.
8. Build/attach an skb and pass the packet to the network stack.
9. Recycle or replace the buffer and return descriptor ownership to hardware.

### 11.4 Memory ordering and coherency

Descriptor ownership is a producer/consumer protocol between CPU and DMA.

- Use the Linux DMA API, not physical addresses guessed from CPU virtual addresses.
- Set an appropriate DMA mask for the hardware address width.
- Use coherent allocation for descriptor rings when appropriate.
- Use streaming mappings for packet buffers when appropriate.
- Use DMA barriers such as dma_wmb() before publishing ownership and dma_rmb() after observing device completion, following the driver and architecture contract.
- Use dma_sync_single_for_cpu() and dma_sync_single_for_device() for streaming mappings when required.
- Respect IOMMU mappings and IOVA address width.
- Do not free or reuse a packet buffer until the device has relinquished ownership.

Coherent memory does not eliminate the need for ordering barriers. Cache coherency and ordering are separate problems.

### 11.5 Ring sizing example

A ring with 1024 descriptors and 2048-byte buffers has 2 MiB of nominal receive-buffer capacity. That does not mean it can absorb an arbitrary pause in software service: descriptors are consumed per received packet, and small packets can exhaust descriptor count much faster than byte capacity suggests.

---

## 12. Linux network driver architecture

A typical Linux driver integrates several subsystems:

- net_device and netdev operations.
- NAPI for packet processing.
- DMA API for descriptor and packet memory.
- PHYLIB or PHYLINK for link management.
- MDIO bus support.
- ethtool for configuration and diagnostics.
- PTP clock framework for hardware timestamping.
- Device Tree or ACPI for clocks, resets, PHY connection and interface mode.

### 12.1 RX interrupt and NAPI

A common pattern:

1. MAC/DMA raises RX interrupt.
2. Driver masks or acknowledges the relevant interrupt.
3. Driver schedules NAPI.
4. NAPI poll processes up to its RX budget.
5. Driver replenishes RX descriptors.
6. If work remains, poll continues.
7. When drained, NAPI completes and interrupts are re-enabled according to the device's race-free sequence.

NAPI reduces interrupt overhead by batching packets. It does not mean interrupts are eliminated in every mode.

### 12.2 Multi-queue and RSS

Receive Side Scaling (RSS) distributes flows across RX queues using a hash and indirection table. A common Toeplitz hash uses selected header fields such as source/destination IP addresses and transport ports.

Per-queue interrupts and NAPI instances can improve parallelism. Poor CPU affinity or an unbalanced indirection table can cause one queue to saturate while others remain idle.

### 12.3 Offloads

| Offload | Function |
|---|---|
| RX/TX checksum | Computes or validates supported protocol checksums |
| TSO | Splits large TCP transmit buffers into wire-sized segments |
| GSO | Software segmentation abstraction; device may support corresponding hardware offload |
| GRO | Combines received packets in software for efficient stack processing |
| VLAN offload | Inserts/strips tags and reports VLAN metadata |
| RSS | Distributes receive flows across queues |
| Interrupt coalescing | Batches notifications |
| Hardware timestamping | Captures packet time at a defined hardware point |

Never advertise an offload to Linux unless the hardware actually performs it correctly for the advertised packet formats.

---

## 13. PTP and hardware timestamping

IEEE 1588 Precision Time Protocol is used for clock synchronization in industrial, telecom, automotive and data-center systems.

Ethernet MAC hardware can timestamp ingress and egress packets close to the wire. A PTP-capable SoC may include:

- Free-running time-of-day counter.
- Sub-second/nanosecond counter or fractional increment.
- Adjustable clock addend/frequency control.
- TX timestamp request and completion FIFO.
- RX timestamp metadata.
- Event interrupt.
- Linux PTP Hardware Clock (PHC) registration.

### 13.1 One-step and two-step

- **Two-step:** The event packet is transmitted; hardware reports the actual TX timestamp separately, and the protocol exchange communicates that timestamp.
- **One-step:** Hardware updates the appropriate timestamp field during transmission where the packet format and implementation support it.

Ingress timestamp location matters. A timestamp at the MAC client interface is not identical to one at the PHY medium boundary. Cable, PHY and PCS latency can affect end-to-end synchronization.

### 13.2 Timestamp correlation

TX timestamp requests can complete asynchronously. The driver must associate the hardware timestamp with the original packet/request, often using a FIFO, tag or sequence correlation mechanism. A stale timestamp entry can be attached to the wrong packet if the completion queue is mishandled.

Linux exposes PHC functionality through the PTP clock framework and socket timestamping APIs.

---

## 14. Register map and programming sequence

There is no universal Ethernet MAC register map. Registers vary by Synopsys, Cadence, AMD/Xilinx, Intel, NXP, TI and custom SoC implementations.

A generic register grouping may contain:

| Register group | Typical purpose |
|---|---|
| DMA software reset/status | Reset and engine state |
| DMA TX/RX control | Start/stop, burst length, store-and-forward |
| TX/RX descriptor base | Ring base address |
| TX/RX tail/producer | Publish new descriptors |
| MAC configuration | Speed, duplex, pad/FCS behavior |
| MAC address | Station address |
| Frame filter | Promiscuous, multicast, broadcast policy |
| Flow control | PAUSE/PFC-related controls where supported |
| VLAN | Insert, strip and filter configuration |
| Interrupt status/mask | DMA and MAC events |
| MDIO control/data | PHY management transactions |
| Statistics | Frame, byte, error and drop counters |
| PTP | Timestamp counter, increment, addend and event status |

### 14.1 Typical bring-up programming order

This is a generic order; follow the exact controller integration guide for reset and enable sequencing.

1. Enable required bus, MAC, PCS, SerDes and reference clocks.
2. Deassert resets in the documented dependency order.
3. Configure pinmux or serial transceiver lane routing.
4. Reset and identify the external PHY over MDIO.
5. Configure PHY interface mode and supported link advertisements.
6. Configure PCS and wait for block lock/auto-negotiation as applicable.
7. Allocate and map TX/RX descriptor rings and packet buffers.
8. Program descriptor base addresses, ring lengths and DMA masks.
9. Program station MAC address, frame filter, MTU and offloads.
10. Configure pause/flow-control policy consistently with the link partner.
11. Clear stale status and configure interrupt masks.
12. Enable RX path and DMA according to IP requirements.
13. Enable TX path.
14. Register/activate Linux netdev only after initialization is complete.
15. Verify link state, counters and packet traffic.

A driver must not expose a network device to userspace before the device state and resources are ready.

---

## 15. Clock, reset and power architecture

An SoC Ethernet subsystem may contain independent clock domains:

- AXI/AHB system clock.
- MAC client clock.
- PCS clock.
- SerDes reference clock.
- MDIO management clock.
- PTP timebase clock.
- PHY reference clock.
- Optional timestamp or statistics clock.

Use asynchronous FIFOs or approved CDC structures when data crosses unrelated clocks. Synchronize status/control handshakes and treat reset deassertion as a clock-domain problem.

### Reset dependencies

A common dependency graph is:

~~~mermaid
flowchart TD
  AON[Always-on / reset controller] --> REF[Reference clock valid]
  REF --> PLL[PLL / SerDes lock]
  PLL --> PCS[PCS reset release]
  PCS --> MAC[MAC reset release]
  MAC --> DMA[DMA and descriptor engine]
  PHY[External PHY reset / MDIO configuration] --> LINK[Auto-negotiation / link]
  PCS --> LINK
  LINK --> RUN[Traffic enabled]
  DMA --> RUN
~~~

This is a conceptual dependency model, not a universal mandatory reset order.

### Power concerns

- PHY power-down and wakeup latency.
- SerDes PLL lock time.
- MAC clock gating.
- PTP clock retention or continuity requirements.
- Wake-on-LAN behavior where supported.
- Energy Efficient Ethernet Low Power Idle (LPI) support.
- Isolation when the Ethernet domain is power-gated.
- Descriptor and packet-buffer retention/reinitialization.

Do not power down a DMA or MAC clock while descriptors remain owned by hardware.

---

## 16. Performance calculations

### 16.1 Minimum-frame packet rate

A minimum Ethernet MAC frame is 64 bytes. Add 8 byte-times for preamble/SFD and 12 byte-times for minimum IPG:

~~~text
Wire occupancy = 64 + 8 + 12 = 84 byte-times
Bits per minimum-frame slot = 84 × 8 = 672 bits
~~~

At 1 Gb/s:

~~~text
Packets/s = 1,000,000,000 / 672
          ≈ 1.488095 million packets/s
~~~

At 10 Gb/s:

~~~text
Packets/s ≈ 14.88095 million packets/s
~~~

This is why packet rate, not just bandwidth, is critical for descriptor engines and interrupt/NAPI design.

### 16.2 Large-frame efficiency at 10 Gb/s

For a 1500-byte payload in a conventional untagged frame:

- Ethernet header: 14 bytes.
- Payload: 1500 bytes.
- FCS: 4 bytes.
- Preamble/SFD: 8 byte-times.
- IPG: 12 byte-times.

Total wire occupancy = 1538 byte-times.

Payload efficiency:

~~~text
1500 / 1538 ≈ 97.53%
~~~

The ideal payload bit rate is approximately 9.753 Gb/s before IP, TCP, application and implementation overhead.

### 16.3 AXI bandwidth

For a 128-bit AXI datapath at 250 MHz:

~~~text
128 bits × 250,000,000 cycles/s
= 32,000,000,000 bits/s
= 4 GB/s
~~~

A 10 Gb/s Ethernet MAC has a raw byte rate of 1.25 GB/s, so this AXI datapath has nominal theoretical bandwidth headroom. Real throughput is lower due to arbitration, burst gaps, descriptor fetches, memory contention and clock-domain crossings.

### 16.4 RX ring exhaustion

At 10 Gb/s minimum-frame rate, approximately 14.88 million packets/s arrive. A 1024-entry RX ring would be consumed in:

~~~text
1024 / 14,880,950 ≈ 68.8 microseconds
~~~

This idealized estimate assumes one descriptor per packet and no replenishment. It demonstrates why interrupt moderation, NAPI, queue parallelism and prompt buffer recycling matter.

### 16.5 PAUSE quanta

One PAUSE quantum is 512 bit-times.

At 1 Gb/s, one quantum is 512 ns. A maximum 16-bit pause value of 65535 represents approximately 33.55 ms.

At 10 Gb/s, one quantum is 51.2 ns, so the same maximum value represents approximately 3.355 ms.

### 16.6 PTP counter resolution

A 156.25 MHz timestamp clock has a period of:

~~~text
1 / 156.25 MHz = 6.4 ns
~~~

A simple counter updated once per tick has 6.4 ns granularity. A finer timestamp implementation may use phase interpolation or a higher-rate timebase; actual accuracy also depends on timestamp location, clock quality and calibration.

---

## 17. Common integration bugs and failure signatures

| Symptom | Likely causes | First checks |
|---|---|---|
| PHY ID reads as 0xFFFF | MDIO pinmux, MDC timing, PHY reset, wrong PHY address | Scope MDC/MDIO; check straps and reset |
| Link never comes up | Wrong interface mode, reference clock, AN advertisement, PCS reset | PHY status, PCS block lock, clock presence |
| Link at 100M but not 1G | RGMII skew, bad cable pair, PHY configuration, SI margin | RGMII timing, PHY counters, cable test |
| Link comes up but no RX packets | MAC filter, RX disabled, ring not initialized, DMA address fault | MAC counters, descriptor OWN, IOMMU |
| RX CRC errors | Cable/SI issue, PHY analog problem, PCS alignment | PHY error counters, PCS status, cable |
| TX underrun | AXI backpressure, FIFO too small, DMA starvation | Stream TVALID/TREADY, FIFO watermark |
| Random packet corruption | Descriptor reuse race, cache maintenance, missing barrier | DMA ownership and memory visibility |
| Good traffic at low load only | RX ring starvation, bus bandwidth or interrupt overload | NAPI budget, ring occupancy, DDR contention |
| Throughput far below line rate | Small packets, CPU bottleneck, poor queue distribution, offload mismatch | Packet size, pps, RSS, ethtool |
| PTP offset jumps | Timestamp FIFO mismatch, clock adjustment, wrong timestamp point | PHC, TX timestamp tags, clock source |
| Link flaps with temperature | Marginal SI, PLL/refclock, power integrity | Eye/BER, rails, temperature sweep |

### 17.1 RGMII timing bug

If the MAC and PHY both insert the required clock delay, or neither does, the interface can violate setup/hold at the receiving side. Verify whether delay is provided by:

- MAC internal delay setting.
- PHY internal delay setting.
- PCB trace skew.

Document the selected mode in the board design and device tree.

### 17.2 Descriptor ownership bug

If software reuses an RX buffer before DMA completion, the packet can be overwritten. If software publishes OWN before descriptor fields are visible to DMA, hardware may fetch stale address or length fields.

### 17.3 NAPI interrupt race

If the driver unmasks interrupts before draining/acknowledging pending device status correctly, it may lose an event or generate an interrupt storm. Follow the device's clear-on-read/W1C and NAPI completion contract.

---

## 18. Pre-silicon verification plan

### 18.1 MAC functional tests

- Minimum, maximum and tagged frames.
- Unicast, multicast and broadcast filtering.
- Promiscuous mode.
- FCS generation/checking.
- Padding and undersize/oversize behavior.
- Back-to-back frames and minimum IPG.
- Pause frame generation/reception.
- VLAN insertion/stripping.
- TX abort and reset during traffic.
- RX FIFO overflow and TX underrun.

### 18.2 DMA tests

- Ring wraparound.
- One descriptor and multi-descriptor packet.
- Split packet buffers.
- Misaligned buffers where supported.
- Descriptor prefetch and tail-pointer update races.
- AXI backpressure and response errors.
- IOMMU translation fault.
- Cache-coherent and non-coherent memory configurations.
- Reset while descriptors are owned by hardware.
- Interrupt coalescing thresholds.

### 18.3 PCS/PHY tests

- Supported speed and duplex combinations.
- Auto-negotiation success/failure.
- PCS block lock/loss of lock.
- Lane alignment and polarity.
- Local/remote fault.
- FEC corrected and uncorrectable errors where supported.
- Clock loss and PLL unlock.
- Link down/up during traffic.

### 18.4 Example assertions

Illustrative SystemVerilog properties; adapt signal names and reset semantics to the actual IP.

~~~systemverilog
// A stream beat must remain stable while stalled.
property p_tx_stable_when_stalled;
  @(posedge tx_clk) disable iff (!tx_rst_n)
    tx_tvalid && !tx_tready |=> tx_tvalid &&
      $stable(tx_tdata) && $stable(tx_tkeep) &&
      $stable(tx_tlast) && $stable(tx_tuser);
endproperty
assert property (p_tx_stable_when_stalled);

// Do not publish a descriptor before its fields are initialized.
// This is a conceptual checker; the implementation needs an explicit
// descriptor-publish event and ownership signal.
property p_owned_descriptor_has_valid_length;
  @(posedge axi_clk) disable iff (!axi_rst_n)
    desc_publish |-> desc_length inside {[1:MAX_FRAME_BYTES]};
endproperty
assert property (p_owned_descriptor_has_valid_length);

// A frame completion must eventually produce a descriptor completion.
// Add a bounded latency appropriate to the implementation.
property p_rx_frame_completes;
  @(posedge dma_clk) disable iff (!dma_rst_n)
    rx_frame_accepted |-> ##[1:MAX_COMPLETION_LATENCY] rx_desc_done;
endproperty
assert property (p_rx_frame_completes);
~~~

Also verify:

- No duplicate descriptor completion.
- No descriptor consumed twice without ownership return.
- No packet byte loss or duplication under random backpressure.
- TX and RX FIFOs do not overflow/underflow without a reported error.
- PTP timestamp metadata remains associated with the correct packet.
- CDC/RDC paths are covered by structural analysis and reset scenarios.

---

## 19. Post-silicon bring-up and characterization

### 19.1 Bring-up order

1. Verify rails and reference clocks.
2. Verify MAC/PCS/SerDes reset state.
3. Read PHY identifier and basic status through MDIO.
4. Verify strap pins and PHY address.
5. Configure PHY interface mode and auto-negotiation.
6. Verify PCS block lock and link status.
7. Configure MAC address and frame filters.
8. Initialize DMA rings and verify descriptor fetch.
9. Run loopback at the MAC, PCS and PHY levels where available.
10. Run external cable/partner traffic.
11. Check RX/TX byte and error counters.
12. Run throughput and packet-rate tests.
13. Validate interrupt coalescing and NAPI CPU load.
14. Validate PTP timestamps and PHC synchronization.
15. Repeat across voltage, temperature and supported link modes.

### 19.2 Useful Linux commands

~~~bash
# Link state and negotiated mode
ip link show dev eth0
ethtool eth0

# MAC/PHY counters and driver statistics
ethtool -S eth0
ip -s -s link show dev eth0

# Driver, firmware and bus information
ethtool -i eth0
ethtool -d eth0

# Traffic generation and capture
iperf3 -c <peer-address>
tcpdump -i eth0 -nn -e

# PTP clock and timestamp capabilities
ethtool -T eth0
ptp4l -i eth0 -m
phc2sys -s eth0 -c CLOCK_REALTIME -m
~~~

Use the actual peer address and interface name for the target board. Register-dump support is driver-dependent; do not assume ethtool -d is implemented.

### 19.3 Characterization matrix

| Dimension | Test points |
|---|---|
| Speed | 10/100/1000, 2.5G, 5G, 10G, 25G as supported |
| Frame size | 64 B, 128 B, 512 B, 1500 B, jumbo if supported |
| Traffic | Unicast, multicast, broadcast, mixed flows |
| Duplex/flow control | Full duplex, pause on/off, PFC only if implemented |
| Temperature | Minimum, nominal and maximum operating conditions |
| Voltage | Nominal and specified min/max rails |
| PHY | Copper/fiber module and supported link partners |
| DMA | Single queue, multi-queue, IOMMU on/off where supported |
| Power | Normal, EEE/LPI, wakeup and reset recovery |
| PTP | Offset, drift, TX/RX timestamp accuracy and asymmetry |

### 19.4 Silicon observability

Capture these counters together:

- MAC RX/TX frame and byte counts.
- FCS, alignment, length and symbol errors.
- RX FIFO overflow and TX underrun.
- DMA descriptor starvation and bus errors.
- PCS block lock, high-BER and FEC counters.
- PHY link state and negotiated speed.
- Pause frames sent/received.
- Queue occupancy and NAPI work.
- PTP timestamp FIFO overflow and PHC status.

A useful debug rule: compare counters at adjacent boundaries. If PHY receives frames but MAC RX counters do not increment, investigate PCS/MAC interface and reset/clock. If MAC receives frames but DMA completion does not occur, investigate RX DMA and descriptor ownership. If DMA writes memory but Linux sees no packets, investigate interrupt/NAPI and software buffer handling.

---

## 20. Worked integration case study: 10G Ethernet SoC

### 20.1 Target architecture

Assume:

- 10GBASE-R MAC + PCS.
- External SerDes/transceiver or integrated high-speed PHY.
- 128-bit AXI4-Stream MAC client interface.
- 128-bit AXI memory interface.
- 64-bit DMA address support.
- DDR packet buffers.
- Four RX queues and four TX queues.
- MSI or GIC interrupt routing.
- PTP hardware timestamp support.

This is an illustrative architecture, not a claim about a particular vendor's internal design.

~~~mermaid
flowchart TB
  LINUX[Linux network stack] --> NAPI[NAPI / queue handlers]
  NAPI <--> RINGS[TX/RX descriptor rings]
  RINGS <--> DMA[Multi-queue Ethernet DMA]
  DDR[(DDR memory / packet buffers)] <--> DMA
  DMA <--> AXIS[128-bit AXI-Stream]
  AXIS <--> MAC[10G MAC]
  MAC <--> PCS[10GBASE-R PCS]
  PCS <--> SERDES[SerDes / PMA]
  SERDES <--> PHY[PMD / optical module or PHY]
  CFG[AXI-Lite control] --> MAC
  IRQ[MSI / GIC] --> NAPI
  PHC[PTP clock + timestamp FIFO] <--> MAC
  MDIO[MDIO / MDC] --> PHY
~~~

### 20.2 Bandwidth budget

10 Gb/s line rate corresponds to 1.25 GB/s raw MAC data rate. A 128-bit AXI interface at 125 MHz provides:

~~~text
16 bytes/cycle × 125 million cycles/s = 2 GB/s
~~~

That is nominally above 1.25 GB/s, but sustained packet throughput also depends on AXI efficiency, DMA descriptor fetches, memory arbitration, clock crossings and packet metadata.

### 20.3 Failure scenario

**Symptom:** Link is up at 10G, MAC RX counters increase, but Linux drops packets under minimum-frame traffic.

Debug sequence:

1. Verify PCS block lock and PHY error counters.
2. Compare MAC RX good-frame count with RX DMA completion count.
3. Inspect RX ring producer/consumer indices and OWN bits.
4. Check descriptor starvation and interrupt coalescing.
5. Check NAPI budget exhaustion and CPU affinity.
6. Measure DDR/NoC bandwidth and AXI backpressure.
7. Check whether the RX buffer recycle path is delayed.
8. Verify DMA memory synchronization and descriptor barriers.
9. Repeat with larger frames to distinguish packet-rate bottlenecks from byte-bandwidth bottlenecks.

If large packets pass but minimum frames drop, descriptor/interrupt/CPU packet-rate capacity is a stronger suspect than raw DDR bandwidth.

---

## 21. Hands-on labs

### Lab 1 — Ethernet frame decoder

Write a Python program that accepts a byte array and prints destination/source MAC, Length/Type, optional VLAN tag, payload length and FCS bytes. Add checks for minimum frame size and common malformed input. Do not claim to validate FCS unless you implement the correct CRC convention.

### Lab 2 — Packet-rate calculator

Create a calculator for 1G, 2.5G, 10G and 25G. Inputs: frame size, preamble/SFD, IPG and optional VLAN overhead. Outputs: packets/s, payload throughput and wire utilization.

### Lab 3 — Descriptor-ring simulator

Implement a software model with producer and consumer indices, OWN state, wraparound, RX starvation, TX completion and reset. Add random delays between descriptor publication and hardware consumption.

### Lab 4 — AXI-stream MAC wrapper

Build a synthesizable packet-stream wrapper with TDATA/TVALID/TREADY/TLAST/TKEEP. Randomize TREADY and prove that no beat is lost or duplicated under backpressure.

### Lab 5 — Linux bring-up

On a supported development board, inspect ethtool link state and counters, run iperf3 with different frame sizes, capture traffic with tcpdump and correlate software statistics with MAC counters.

### Lab 6 — PTP timestamping

Inspect ethtool timestamp capabilities, identify the PHC device, run ptp4l and compare hardware timestamping with software timestamping. Record the timestamp point and expected resolution.

---

## 22. Interview questions

1. What is the difference between Ethernet MAC and PHY?
2. What are PCS, PMA, PMD and MDI?
3. Why does modern full-duplex Ethernet not use CSMA/CD?
4. What is the minimum Ethernet frame size and why is padding required?
5. Is preamble part of the 64-byte minimum MAC frame?
6. What is the purpose of FCS and which fields are covered?
7. What is the difference between Length and EtherType?
8. How does an 802.1Q VLAN tag change the frame?
9. What is the difference between MII, GMII and RGMII?
10. Why can RGMII work at 100 Mb/s but fail at 1 Gb/s?
11. What is the difference between SGMII and 1000BASE-X?
12. What functions does a PCS perform?
13. What is MDIO and how is it different from the packet datapath?
14. What is auto-negotiation and why is it needed?
15. What is the difference between PAUSE and PFC?
16. Why do Ethernet controllers use descriptor rings?
17. What is the difference between coherent and streaming DMA mappings?
18. Why are memory barriers required when publishing descriptors?
19. How does NAPI reduce interrupt overhead?
20. How does RSS distribute packets across CPU queues?
21. What is the difference between checksum offload, TSO and GRO?
22. Why is hardware PTP timestamping more precise than a timestamp taken in a late software receive path?
23. How do you debug a link that is up but receives no packets?
24. How do you distinguish a PHY error from an RX DMA starvation problem?
25. Why can minimum-frame throughput be limited by packet rate even when DDR bandwidth is sufficient?

---

## 23. Design-review checklist

### Architecture
- [ ] Correct MAC/PCS/PHY variant selected.
- [ ] Interface mode and speed capabilities match the board.
- [ ] MAC address filtering and VLAN behavior documented.
- [ ] DMA queue count and descriptor format documented.
- [ ] PTP timestamp point and clock source documented.

### Integration
- [ ] AXI/AXI-Lite address map reviewed.
- [ ] DMA address width and IOMMU mapping reviewed.
- [ ] Clock/reset/CDC/RDC analysis complete.
- [ ] PHY reset, straps, MDIO and reference clock verified.
- [ ] RX/TX FIFO depth and backpressure behavior reviewed.
- [ ] Interrupt and NAPI design reviewed.

### Verification
- [ ] Minimum/maximum/VLAN frames covered.
- [ ] FCS, length, filter and pause behavior covered.
- [ ] DMA ring wrap, starvation and coherency covered.
- [ ] Link loss/reset during traffic covered.
- [ ] PCS/PHY faults and recovery covered.
- [ ] PTP timestamp association and overflow covered.

### Silicon
- [ ] MDIO read/write and PHY ID verified.
- [ ] Link partner negotiation verified.
- [ ] MAC/PCS/PHY counters correlated.
- [ ] Packet-rate and throughput characterized.
- [ ] Voltage/temperature and power-state tests complete.
- [ ] PTP offset and drift characterized.

---

## 24. Normative specifications versus implementation examples

| Source | How to use it |
|---|---|
| IEEE 802.3 | Normative Ethernet MAC/PHY requirements and clause-specific behavior |
| IEEE 802.1Q | VLAN, bridging and priority-related behavior |
| IEEE 802.1Qbb | Priority-based flow control |
| IEEE 1588 | Precision Time Protocol |
| Linux kernel networking documentation | Software driver contracts, NAPI, PHYLINK, statistics and PTP APIs |
| AMD PG292 / PG210 | Vendor-specific MAC/PCS ports, registers, clocks, resets, FEC and timestamp examples |
| Board schematic and exact PHY datasheet | Electrical levels, straps, delays, clocking and vendor-specific initialization |

A generic Ethernet MAC register map must never be presented as universal. Always use the exact controller's programming guide and errata.

---

## 25. Authoritative references and further study

### Standards and history

1. [IEEE 802.3-2022 — Standard for Ethernet](https://standards.ieee.org/ieee/7003/10422/) — common MAC, MIB, MII and PHY family. Published 29 July 2022.
2. [IEEE SA — Ethernet 50th anniversary](https://standards.ieee.org/beyond-standards/ethernet-50th-anniversary/) — dated historical overview of 1973 development and later standards. Published 24 May 2023.
3. [IEEE 802.3 Ethernet diagram archive](https://www.ieee802.org/3/ethernet_diag.html) — Metcalfe/Boggs 1976 presentation drawing.
4. [IEEE P802.3ae task force](https://www.ieee802.org/3/ae/) — approval of 10 Gb/s Ethernet amendment in June 2002.
5. [IEEE P802.3df task force](https://www.ieee802.org/3/df/) — approval of 400/800 Gb/s amendment on 16 February 2024.
6. [IEEE 802.3 project page](https://standards.ieee.org/ieee/802.3/10422/) — active standard and amendment/project status.

### MAC/PCS implementation example

7. [AMD PG292 — 1G/10G/25G Switching Ethernet Subsystem](https://docs.amd.com/r/2.7-English/pg292-ethernet-1-10-25g/1G/10G/25G-Supported-Features) — AXI4-Stream, AXI4-Lite, MAC/PCS, auto-negotiation, link training, FEC, statistics and register-map navigation. Version 2.7 released 11 December 2024.
8. [AMD PG210 — 10G/25G Ethernet Subsystem](https://docs.amd.com/r/en-US/pg210-25g-ethernet/10G/25G-Runtime-Switchable-IP-features) — 64-bit AXI4-Stream examples, PCS variants, FEC and timestamp feature matrix.
9. [AMD PG292 register-space navigation](https://docs.amd.com/r/2.7-English/pg292-ethernet-1-10-25g/Configuration-and-Status-Register-Map-1G/10G/25G-Ethernet-Subsystem) — concrete vendor-specific register examples.

### Linux software and PHY management

10. [Linux — Network Devices, the Kernel, and You](https://www.kernel.org/doc/html/latest/networking/netdevices.html) — netdev lifecycle and driver contract.
11. [Linux NAPI](https://docs.kernel.org/6.9/networking/napi.html) — polling, budget, IRQ mitigation and busy polling.
12. [Linux PHY Abstraction Layer](https://docs.kernel.org/7.2/networking/phy.html) — PHYLIB and MAC/PHY integration.
13. [Linux PHYLINK](https://docs.kernel.org/networking/sfp-phylink.html) — fixed links, SFP, in-band negotiation and PCS abstraction.
14. [Linux network statistics](https://docs.kernel.org/networking/statistics.html) — standard and driver-defined counters.
15. [Linux PTP hardware clock infrastructure](https://docs.kernel.org/next/driver-api/ptp.html) — PHC and userspace clock interface.
16. [Linux timestamping](https://docs.kernel.org/networking/timestamping.html) — socket and hardware timestamping interfaces.

### Suggested source-reading order

- First read the IEEE 802.3 MAC overview and frame format.
- Then study the exact PHY clause for the intended link (for example, 1000BASE-T, 1000BASE-X or 10GBASE-R).
- Read the selected MAC IP product guide for port timing, register map, reset and clocking.
- Read Linux NAPI, PHYLINK and DMA API documentation before writing the driver.
- Finally, use the board schematic and PHY datasheet for electrical and reset details.

---

## 26. Session checkpoint

You should now be able to trace one packet end-to-end:

**DDR buffer → TX descriptor → DMA → AXI-Stream → Ethernet MAC → PCS → PMA/SerDes → PHY/MDI → cable**, and in the reverse direction for RX.

The most important silicon-engineering lesson is that Ethernet failures are cross-layer failures. A PHY can report link-up while DMA is starved; MAC counters can increment while Linux drops packets; PTP can be logically enabled while timestamps are taken at the wrong point. Correlate evidence across the physical link, PCS, MAC, DMA, memory system and software driver.

**Next: Session 26 — Storage IP: eMMC, UFS and NVMe.**