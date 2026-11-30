# Lesson 23 — USB Architecture: Enumeration, Transfers, xHCI, PHY Integration and Silicon Debug

**Curriculum:** SoC Basics-to-Masterclass  
**Session:** 23 of 38  
**Suggested duration:** 60 minutes, plus the hands-on labs  
**Level:** Protocol fundamentals through SoC integration and post-silicon validation  
**Scope:** USB 2.0 and USB 3.x host/device architecture, xHCI, DMA, UTMI/ULPI/PIPE and Type-C system integration. USB4 is introduced architecturally but is not treated as an xHCI generation.

> **Source discipline.** Protocol requirements are identified as specification-level facts. Register names and data structures are attributed to xHCI or named public implementations. Numerical examples state their assumptions. Historical statements are dated and sourced. Explanations of why a design trade-off is useful are marked as engineering interpretation, not proprietary design history.

---

## 1. Learning outcomes and 60-minute plan

By the end of this session, an engineer should be able to:

1. Explain the USB host-rooted topology and distinguish host controller, hub, device, endpoint and function.
2. Walk through device attach, reset, enumeration, descriptor parsing and configuration.
3. Decode USB 2.0 token, data and handshake packet fields at a useful RTL/debug level.
4. Select control, bulk, interrupt or isochronous transfer semantics for a workload.
5. Explain why USB 3.x added a separate SuperSpeed signaling path rather than simply increasing the USB 2.0 clock.
6. Trace a host request through xHCI command/transfer/event rings, TRBs, DMA and interrupts.
7. Distinguish xHCI, a device controller (UDC), a USB PHY, UTMI/ULPI/PIPE and a Type-C port controller.
8. Plan pre-silicon verification, board bring-up, throughput characterization and failure isolation.

| Time | Topic |
|---:|---|
| 0–6 min | Historical motivation, generations and architecture boundaries |
| 6–14 min | Topology, descriptors, endpoints and enumeration |
| 14–23 min | USB 2.0 packets and four transfer types |
| 23–31 min | SuperSpeed link, PHY interfaces and Type-C integration |
| 31–42 min | xHCI architecture, rings, TRBs, DMA and programming sequence |
| 42–50 min | Bandwidth, clocks, reset, power and common design bugs |
| 50–56 min | Verification and post-silicon debug case study |
| 56–60 min | Review questions and lab assignments |

## 2. Where USB fits in a SoC

USB is an externally visible serial interconnect and a complete ecosystem of physical, link, transaction, device-description, class and host-controller layers. It is not just a four-wire peripheral.

Typical SoC use cases include:

- Host connectivity to mass storage, keyboards, mice, cameras, audio devices, network adapters and hubs.
- Device/gadget connectivity for firmware download, debug consoles, USB audio, USB Ethernet, mass storage emulation and composite devices.
- Dual-role ports in mobile, embedded and development platforms.
- USB-to-UART bridges used for board bring-up and manufacturing.
- USB audio and camera streams, where periodic scheduling and buffer continuity matter.
- USB boot and recovery paths that must work before the normal operating system is available.

### 2.1 The important architectural roles

- **Host:** Owns bus scheduling and initiates all ordinary bus transactions. It discovers devices and assigns addresses.
- **Root hub:** The hub functionality associated with the host controller's root ports.
- **External hub:** Adds downstream ports and expands the physical tree.
- **Device:** Responds to host transactions using its configured endpoints.
- **Function:** A user-visible capability such as audio, storage or human-interface functionality. A composite device may expose multiple functions.
- **Interface:** A grouping of endpoints that implements a function or part of a function.
- **Endpoint:** A unidirectional source or sink of data, apart from the special control behavior of endpoint zero.
- **Host Controller Driver (HCD):** Software interface to host-controller hardware.
- **USB Device Controller (UDC):** Device-side hardware controlled through a gadget/device-controller driver.
- **PHY:** Analog and mixed-signal circuitry that drives and receives the electrical link.

A USB host is the root of the ordinary USB topology. USB is not a peer-to-peer bus in which arbitrary peripherals independently arbitrate for ownership. That host-centric model makes discovery and scheduling predictable, at the cost of requiring a host to coordinate ordinary traffic.

### 2.2 Host and device system stacks

~~~mermaid
flowchart TB
  A[Application] --> B[USB class driver]
  B --> C[USB core and device model]
  C --> D[Host Controller Driver]
  D --> E[xHCI host controller]
  E --> F[USB2 or SuperSpeed PHY]
  F --> G[Connector and cable]
  G --> H[Hub or USB device]
~~~

Device/gadget direction:

~~~mermaid
flowchart TB
  A[USB host on the cable] --> B[USB device PHY]
  B --> C[USB Device Controller]
  C --> D[UDC driver]
  D --> E[Linux gadget framework]
  E --> F[Function driver]
  F --> G[Composite framework or application]
~~~

The host-side HCD and device-side UDC are different hardware/software roles. An xHCI controller is a host-controller programming interface; it is not the generic name for every USB device controller.

## 3. Historical development and design rationale

### 3.1 The original problem

Before USB became ubiquitous, personal computers used a mixture of serial ports, parallel ports, keyboard/mouse connectors, game ports and vendor-specific interfaces. Installing and configuring peripherals could involve manual resource allocation, connector variation and platform-specific drivers.

**Documented design goal:** USB was developed as a low-cost, hot-pluggable, host-managed peripheral interconnect with a common connector and device model. USB-IF describes the later Type-C connector work as a response to smaller/thinner platforms and limitations of the older Type-A and Type-B connector ecosystem. See the USB-IF Type-C specification page in the references.

**Engineering interpretation:** The combination of host scheduling, hubs, standardized descriptors and class specifications is what made a broad peripheral ecosystem practical. It reduced the need for every peripheral vendor to invent a separate discovery and bus-arbitration mechanism.

### 3.2 Selected milestones

| Date | Milestone | Why it mattered |
|---|---|---|
| Mid-1990s | Initial USB 1.x work | A common, hot-pluggable peripheral bus began replacing several legacy PC interfaces. |
| 1998 | USB 1.1 | Clarifications and ecosystem stabilization helped broad adoption. |
| April 2000 | USB 2.0 | High-Speed signaling raised the maximum rate to 480 Mbit/s while retaining Low-Speed and Full-Speed operation. |
| 13 August 2008 | Intel published an xHCI draft announcement | A common host-controller software interface was intended to improve interoperability across host-controller implementations. |
| November 2008 | USB 3.0 / SuperSpeed specification completed | A new higher-bandwidth, full-duplex signaling path was introduced alongside USB 2.0 compatibility. |
| July 2013 | USB 3.1 | SuperSpeed Gen 2 raised the lane signaling rate to 10 Gbit/s. |
| August 2014 | USB Type-C specification introduced | Reversible connector orientation and a more flexible connector ecosystem addressed form-factor limitations. |
| September 2017 | USB 3.2 | Two-lane operation over Type-C enabled up to 20 Gbit/s aggregate signaling. |
| September 2019 | USB4 specification published | USB4 introduced a more general architecture for dynamically sharing a high-speed link among data and display protocols, based on the Thunderbolt protocol specification contributed by Intel. |

USB-IF's 2019 promoter-group material lists USB 2.0 as April 2000, USB 3.2 as September 2017 and USB4 Version 1.0 as August 2019. Intel's 13 August 2008 release documents the xHCI 0.9 draft and its purpose as a standard interface between host-controller hardware and the USB software stack. USB-IF's 3 September 2019 announcement describes the USB4 specification and the Thunderbolt protocol contribution.

### 3.3 Architectural decisions and trade-offs

1. **Host-managed topology:** Simplifies scheduling and discovery. The trade-off is that ordinary device-to-device traffic is mediated by a host.
2. **Four transfer types:** Different applications need different combinations of latency, bandwidth reservation and delivery reliability.
3. **Descriptor-based discovery:** Devices describe configurations, interfaces and endpoints, allowing class drivers to bind without hard-coding every physical device.
4. **Backward compatibility:** New generations had to coexist with a huge installed base. USB 3.x therefore added a SuperSpeed path while retaining the USB 2.0 D+/D− path.
5. **A standard host-controller interface:** xHCI standardizes host software-visible registers and memory structures so one software stack can support different compliant host-controller implementations.
6. **PHY abstraction:** UTMI, ULPI and PIPE separate controller logic from PHY implementation details, although exact supported versions, widths and options remain integration-specific.
7. **Connector versus protocol separation:** Type-C defines connector/cable and attach/orientation behavior. USB data protocols and USB Power Delivery are related but distinct specifications. A Type-C connector alone does not guarantee USB 3.x, USB4, DisplayPort or a particular power capability.

Do not treat these design explanations as accounts of private company decisions. They are architectural interpretations grounded in published specifications and public design goals.

## 4. USB generations and physical rates

| USB generation/mode | Signaling rate | Important physical point |
|---|---:|---|
| Low-Speed USB 1.x | 1.5 Mbit/s | USB 2.0 D+/D− signaling family |
| Full-Speed USB 1.x/2.0 | 12 Mbit/s | D+/D− |
| High-Speed USB 2.0 | 480 Mbit/s | D+/D−; high-speed chirp negotiation |
| SuperSpeed USB 3.0 / USB 3.2 Gen 1x1 | 5 Gbit/s per lane | Separate SuperSpeed transmit and receive differential pairs; 8b/10b encoding |
| SuperSpeedPlus USB 3.1 / USB 3.2 Gen 2x1 | 10 Gbit/s per lane | 128b/132b encoding |
| USB 3.2 Gen 2x2 | 2 × 10 Gbit/s | Two lanes in each direction over a suitable Type-C path |

These are signaling rates, not application throughput. Packet framing, link control, flow control, scheduling, encoding, host software and the device's internal storage/processing all reduce application-level throughput.

USB 3.2 retains the earlier 3.x rate families and defines multi-lane operation. USB-IF describes 5, 10 and 20 Gbit/s product rates and states that operation falls back to the best mutual capability of the connected products.

### 4.1 USB 2.0 and SuperSpeed are not the same wire protocol

USB 2.0 uses D+ and D−. USB 3.x adds separate SuperSpeed transmit and receive differential pairs. A USB 3.x receptacle/cable can therefore carry the USB 2.0 signaling path and a separate SuperSpeed path.

This dual-path architecture is a compatibility strategy. It is not correct to model SuperSpeed as USB 2.0 with a faster bit clock.

### 4.2 USB4 boundary

USB4 builds on USB 3.2 and USB 2.0 but introduces a router/protocol-adapter architecture that can multiplex multiple protocols over a high-speed link. It is not simply another xHCI speed mode. A SoC that supports USB4 needs the appropriate USB4 router/controller and PHY architecture in addition to any USB 2.0/3.x host functionality.

## 5. USB topology, descriptors and endpoint model

### 5.1 Topology

~~~mermaid
flowchart TD
  H[Host controller] --> RH[Root hub]
  RH --> P1[Root port 1]
  RH --> P2[Root port 2]
  P1 --> D1[Keyboard]
  P2 --> HUB[External hub]
  HUB --> D2[USB audio]
  HUB --> D3[Mass storage]
  HUB --> D4[USB UART bridge]
~~~

A hub forwards traffic between its upstream and downstream ports. The host still owns bus scheduling and device addressing. High-speed hubs also perform speed-dependent transaction handling for slower downstream devices.

For USB 3.x, a hub is conceptually a combination of USB 2.0 hub functionality and an Enhanced SuperSpeed hub. The xHCI model exposes separate USB 2.0 and USB 3.x root-hub port sets.

### 5.2 Descriptor hierarchy

~~~mermaid
flowchart TD
  DEV[Device descriptor] --> CFG[Configuration descriptor]
  CFG --> IF0[Interface descriptor]
  CFG --> IF1[Another interface]
  IF0 --> EP0[Endpoint descriptors]
  IF1 --> EP1[Endpoint descriptors]
  DEV --> STR[String descriptors]
  DEV --> BOS[BOS and capability descriptors]
~~~

Important descriptors:

- **Device descriptor:** USB version fields, device class conventions, endpoint-zero maximum packet size, VID, PID and device release number.
- **Configuration descriptor:** Configuration value, attributes, power declaration and total descriptor length.
- **Interface descriptor:** Interface number, alternate setting, class, subclass and protocol.
- **Endpoint descriptor:** Endpoint address, transfer type, maximum packet size and interval.
- **String descriptor:** Human-readable manufacturer, product and serial strings.
- **BOS descriptor:** Binary Object Store and device capability descriptors, used for capabilities such as SuperSpeed and other extensions.
- **SuperSpeed Endpoint Companion descriptor:** Adds SuperSpeed endpoint capability information such as burst and stream-related parameters where applicable.

Descriptor lengths and counts must agree. The host parses descriptors; it does not infer the endpoint topology from a vendor-specific register map.

### 5.3 Endpoint address

The endpoint address byte contains:

- Bit 7: direction, with IN meaning device-to-host and OUT meaning host-to-device.
- Bits 3:0: endpoint number.
- Other bits are reserved in the standard endpoint-address encoding.

Endpoint zero is the default control endpoint. The endpoint number alone is not enough to identify a data pipe: direction and device/slot context also matter.

### 5.4 Four transfer types

| Transfer | Intended use | Scheduling/reliability model |
|---|---|---|
| Control | Enumeration and configuration | Structured SETUP, optional DATA and STATUS stages; protocol-defined retry/error handling |
| Bulk | Storage, printers, large non-time-critical data | Uses bandwidth left after periodic traffic; integrity and retry behavior; no guaranteed latency |
| Interrupt | Small, latency-sensitive periodic reports | Host polls according to the endpoint's service interval; periodic bandwidth is scheduled |
| Isochronous | Audio/video streams | Periodic service and bandwidth reservation; delivery errors are not retried as ordinary bulk/control data |

Important corrections:

- USB interrupt transfers are host-scheduled polling transfers. They are not asynchronous device-driven interrupt wires.
- Isochronous means time-sensitive streaming. It does not mean guaranteed successful delivery of every payload.
- Bulk is not inherently slow. It can use substantial remaining bus bandwidth but has no periodic latency/bandwidth reservation.
- Endpoint direction is from the device's point of view: IN sends data to the host; OUT receives data from the host.

## 6. Enumeration: the first real USB transaction sequence

Enumeration is the process by which a host detects a device, resets the port, obtains descriptors, assigns an address and selects a configuration.

A simplified USB 2.0-oriented sequence:

~~~mermaid
sequenceDiagram
  participant PHY as Port/PHY
  participant HC as Host controller
  participant SW as USB core
  participant DEV as Device
  PHY->>HC: Attach / line-state indication
  HC->>PHY: Port reset
  PHY-->>HC: Reset complete and speed detected
  SW->>HC: Control transfer to address 0
  HC->>DEV: GET_DESCRIPTOR (initial device descriptor bytes)
  DEV-->>HC: Initial descriptor response
  SW->>HC: SET_ADDRESS
  HC->>DEV: SET_ADDRESS status stage
  SW->>HC: Read full descriptors
  HC->>DEV: GET_DESCRIPTOR requests
  DEV-->>HC: Device/configuration/interface/endpoint descriptors
  SW->>HC: SET_CONFIGURATION
  HC->>DEV: Configure selected configuration
  SW->>SW: Bind interface drivers and start endpoints
~~~

This is a conceptual sequence, not a substitute for the exact chapter-9 procedure for each speed and device state. The host may fetch descriptor headers and full descriptor sets in multiple requests. USB 3.x has additional speed-specific link and descriptor behavior.

### 6.1 Device states to recognize

- Attached
- Powered
- Default
- Addressed
- Configured
- Suspended

The exact transition and reset behavior must be read in the relevant USB specification revision. A device is not ready for class data transfers merely because the PHY detects a cable.

### 6.2 The eight-byte SETUP packet

A control transfer starts with an eight-byte setup packet:

| Field | Width | Meaning |
|---|---:|---|
| bmRequestType | 1 byte | Direction, request type and recipient |
| bRequest | 1 byte | Standard, class or vendor request code |
| wValue | 2 bytes | Request-specific value |
| wIndex | 2 bytes | Request-specific index |
| wLength | 2 bytes | Expected data-stage length |

Multi-byte setup fields are little-endian.

Common standard requests include GET_DESCRIPTOR, SET_ADDRESS, SET_CONFIGURATION, SET_INTERFACE, GET_STATUS, CLEAR_FEATURE and SET_FEATURE.

### 6.3 Control-transfer stages

1. **SETUP:** Host sends the eight-byte setup request.
2. **DATA:** Optional stage, in the direction indicated by bmRequestType.
3. **STATUS:** Zero-length status stage in the opposite direction to the data stage, or the defined status behavior when there is no data stage.

For a no-data control request such as SET_ADDRESS, the status stage is still important. A device must apply the new address at the protocol-defined point; applying it too early can cause the status transaction to be lost.

## 7. USB 2.0 packet-level view

USB 2.0 packet framing is useful for protocol analyzer interpretation and RTL verification. Do not apply this exact packet model to SuperSpeed link traffic.

### 7.1 Token packet

A simplified token packet contains:

- SYNC
- PID
- Address field (ADDR)
- Endpoint field (ENDP)
- CRC5
- End-of-packet signaling

Token types include OUT, IN and SETUP. SOF (Start of Frame) is also a token-like packet used for frame timing.

### 7.2 Data packet

A simplified data packet contains:

- SYNC
- DATA0 or DATA1 PID
- Payload
- CRC16
- End-of-packet signaling

The DATA0/DATA1 toggle supports sequencing and duplicate detection for applicable transfer types. High-speed and later protocol details add further cases; always use the relevant specification.

### 7.3 Handshake packet

Common handshake PIDs include:

- ACK — accepted/acknowledged as defined for the transaction.
- NAK — endpoint temporarily cannot accept/return data.
- STALL — endpoint reports a halted or unsupported request condition.
- NYET — used in applicable high-speed flow-control cases.

The handshake is not a generic replacement for the data-stage state machine. It has meaning only in the relevant transaction context.

### 7.4 CRC and error handling

- Token packet CRC5 protects token fields.
- Data packet CRC16 protects the data payload.
- PID encoding includes complementary bits for error detection.
- Link/transaction error handling depends on packet type, transfer type and speed.

A protocol analyzer should be used to distinguish a malformed packet from a valid NAK, STALL, retry or timeout.

## 8. SuperSpeed USB 3.x architecture

USB 3.x introduces a separate full-duplex transmit/receive path. The USB 2.0 D+/D− path remains available for backward compatibility.

### 8.1 SuperSpeed link behavior

At a high level, SuperSpeed link bring-up includes:

1. Receiver detection and electrical-idle handling.
2. Polling and link training.
3. Ordered-set exchange and link initialization.
4. Link operation in U0.
5. Entry/exit from low-power link states as negotiated.
6. Recovery and retraining after errors or link events.

Common link states include:

- U0 — active link state.
- U1 — shallow low-power state.
- U2 — deeper low-power state.
- U3 — suspend state.
- Recovery — link recovery/training behavior.
- Polling — link initialization/training phase.

Exact state transitions and timing are specification-defined and generation-dependent.

### 8.2 USB 3.x packet/link distinction

SuperSpeed has its own packet framing, link commands, flow control and link power-management behavior. It is incorrect to expect USB 2.0 ACK/NAK token-level sequencing to explain every SuperSpeed event.

At the architecture level, separate these layers:

- Transaction layer: transfer intent and endpoint semantics.
- Link layer: packet framing, link commands, flow control and error handling.
- Physical layer: serial symbols, equalization, receiver detection, clock recovery and electrical compliance.

### 8.3 Type-C integration

USB Type-C adds:

- Reversible plug orientation.
- Configuration Channel (CC) pins for attach/orientation and role-related detection.
- High-speed lane routing/orientation requirements.
- Optional USB Power Delivery negotiation.

USB Type-C connector, USB data protocol and USB Power Delivery are not synonyms. A Type-C port may support only USB 2.0 data; a USB-C cable may have different data-rate capabilities; PD power negotiation is separate from USB endpoint transfers.

For dual-role ports, the SoC may need:

- Type-C Port Controller (TCPC) or equivalent CC logic.
- Port-role switch.
- VBUS source/sink and over-current control.
- SuperSpeed orientation mux.
- USB host controller and device controller.
- PHY power/reset/clock sequencing.
- Software role-switch and extcon/typec integration.

## 9. PHY and controller interfaces: UTMI, ULPI and PIPE

The controller should not implement analog transmitter/receiver behavior directly. A PHY contains mixed-signal circuits for termination, drivers, receivers, PLL/clock recovery and electrical detection.

### 9.1 UTMI / UTMI+

UTMI is a parallel digital interface commonly used between a USB 2.0 controller and PHY. Depending on implementation, the data bus can be 8 or 16 bits and includes transmit/receive control, line-state and PHY configuration/status signals.

Common signal families include:

- DataIn/DataOut
- TxValid and TxReady
- RxValid, RxActive and RxError
- LineState
- XcvrSelect, TermSelect and OpMode
- SuspendM and Reset

Signal names and exact widths must be checked against the supported UTMI revision and PHY integration guide.

### 9.2 ULPI

ULPI is a reduced-pin-count interface between a USB 2.0 link/controller and PHY. It commonly uses an 8-bit data bus with a 60 MHz clock and control signals such as DIR, NXT and STP.

ULPI reduces pin count compared with a wide parallel UTMI implementation but adds its own protocol and timing behavior. Verify turnaround cycles, register access and bus ownership transitions.

### 9.3 PIPE

PIPE is a common parallel interface between a SuperSpeed USB controller/link and PHY. Depending on the PIPE revision and implementation, it exposes transmit/receive data, control, status, power-state and electrical-idle/receiver-detect signals.

Typical signal groups include:

- PCLK
- TXDATA and TXDATAK
- TXELECIDLE
- TXDETECTRX
- RXDATA and RXDATAVALID
- RXSTATUS
- RXELECIDLE
- PHYSTATUS
- POWERDOWN and rate controls

Do not assume one universal PIPE width or clock. The PHY may use a configurable width and rate to meet the target line rate.

### 9.4 Interface selection trade-offs

| Interface | Typical use | Trade-off |
|---|---|---|
| UTMI/UTMI+ | USB 2.0 controller-to-PHY | Wider parallel interface, relatively direct |
| ULPI | USB 2.0 controller-to-PHY | Fewer pins, more interface protocol/timing |
| PIPE | SuperSpeed controller-to-PHY | High-speed parallel interface with PHY-specific clocking/status |
| Integrated PHY | Controller and PHY integrated | Fewer top-level pins; less physical modularity |

## 10. xHCI host-controller architecture

xHCI (eXtensible Host Controller Interface) defines a standardized software-visible interface to host-controller hardware. It describes register spaces, contexts, command structures, transfer structures, event reporting and scheduling behavior.

It is not the USB wire protocol. It is the host-controller programming interface.

### 10.1 Host system block diagram

~~~mermaid
flowchart TB
  CPU[CPU and OS] --> HCD[xHCI driver]
  HCD --> MMIO[MMIO registers]
  HCD --> MEM[Host memory: rings and contexts]
  MEM <--> XHC[xHCI controller]
  MMIO --> XHC
  XHC --> DMA[DMA engine / interconnect]
  DMA <--> DDR[System DRAM]
  XHC --> PHY2[USB2 PHY]
  XHC --> PHY3[SuperSpeed PHY]
  PHY2 --> PORT[USB connectors and hubs]
  PHY3 --> PORT
~~~

### 10.2 Major xHCI structures

- **DCBAA (Device Context Base Address Array):** Slot-indexed array of pointers to device contexts.
- **Device Context:** Holds slot and endpoint context information for a device.
- **Input Context:** Software-provided context used for commands that configure/update device or endpoint state.
- **Command Ring:** Software posts commands for the host controller.
- **Transfer Ring:** Software posts transfer work for an endpoint or stream.
- **Event Ring:** Host controller posts completion and port/device events for software.
- **ERST (Event Ring Segment Table):** Describes event-ring segments.
- **TRB (Transfer Request Block):** A 16-byte work/event structure used by xHCI.
- **Doorbell registers:** Notify the controller that software has posted work or a command.

### 10.3 Command examples

Common command TRBs include:

- Enable Slot
- Disable Slot
- Address Device
- Configure Endpoint
- Evaluate Context
- Reset Endpoint
- Stop Endpoint
- Set Transfer Ring Dequeue Pointer
- No-op Command

Commands are submitted on the Command Ring and completion is reported using a Command Completion Event on the Event Ring.

### 10.4 Transfer rings and TDs

A Transfer Descriptor (TD) consists of one or more TRBs. Examples include Normal, Setup Stage, Data Stage, Status Stage, Isoch and Link TRBs.

The Transfer Ring is a producer/consumer structure:

- Software is the producer and advances the enqueue position.
- xHCI is the consumer and advances the dequeue position.
- Cycle bits distinguish current entries from stale entries after wrap.
- A Link TRB can connect ring segments or wrap execution to the beginning.
- A doorbell tells xHCI that work has been added; it is not itself the payload.

### 10.5 Event ring

The controller writes Transfer Events, Command Completion Events, Port Status Change Events and other events to the Event Ring. Software processes them and advances the Event Ring Dequeue Pointer (ERDP).

The Event Ring is not a software command queue. Its producer is hardware and its consumer is software.

### 10.6 Why cycle bits matter

A ring wraps. The same physical TRB address will be reused. A cycle-state bit lets producer and consumer distinguish a newly posted entry from an old entry left from a previous traversal.

If software publishes a TRB before its fields are visible to the controller, hardware may consume stale or partially initialized data. Descriptor ownership, cache synchronization and memory barriers are therefore correctness requirements, not optional performance tuning.

## 11. xHCI register programming sequence

The xHCI specification defines capability, operational, runtime and doorbell register spaces. Common register names include:

| Register/group | Purpose |
|---|---|
| CAPLENGTH / HCIVERSION | Capability-register length and interface version |
| HCSPARAMS / HCCPARAMS | Host-controller capabilities |
| DBOFF / RTSOFF | Doorbell and runtime-register offsets |
| USBCMD / USBSTS | Run/Stop, reset and controller status |
| CRCR | Command Ring Control Register |
| DCBAAP | Device Context Base Address Array Pointer |
| CONFIG | Enabled device-slot count |
| IMAN / IMOD | Interrupter management/moderation |
| ERSTSZ / ERSTBA / ERDP | Event Ring Segment Table and dequeue pointer |
| PORTSC | Root-port status and control |

Do not copy register offsets from one controller wrapper into another. xHCI standard registers are distinct from vendor-specific global registers in integrated controller IP such as DWC3.

### 11.1 Simplified host initialization sequence

1. Discover xHCI capabilities and operational/runtime/doorbell offsets.
2. Confirm required clocks and resets are valid; initialize PHY and port wrapper according to the SoC integration guide.
3. Allocate DMA-visible, correctly aligned DCBAA, command ring, event ring/ERST and required contexts.
4. Initialize ring entries and cycle-state ownership.
5. Program DCBAAP and CRCR.
6. Program event-ring segment table size/base and event-ring dequeue pointer.
7. Configure interrupters and interrupt moderation as required.
8. Configure enabled device-slot count.
9. Set Run/Stop and wait for the controller's running status.
10. Inspect root-port status and process connect/status-change events.
11. Reset the port as required, determine speed and issue Enable Slot.
12. Populate contexts, submit Address Device and subsequent configuration commands.
13. Enable endpoint transfer rings, submit TDs, ring the appropriate doorbell and process Event Ring completions.

This is an architectural sequence. Exact ordering, waits, timeouts and register semantics must follow the selected xHCI revision and SoC integration manual.

## 12. DMA, address mapping, coherency and ordering

USB host controllers are bus masters. They read commands, contexts and transfer buffers and write received payloads and events.

### 12.1 Address domains

Keep these address types separate:

- CPU virtual address
- CPU physical address
- DMA address returned by the DMA API
- IOVA when an IOMMU is present
- Interconnect address seen by the controller

Never assume a CPU virtual pointer is a valid hardware DMA address.

### 12.2 Descriptor publication sequence

A safe conceptual sequence is:

1. Allocate/map DMA memory using the platform DMA API.
2. Initialize all TRB fields and buffer addresses.
3. Perform required cache synchronization for non-coherent systems.
4. Ensure descriptor contents are visible before ownership/cycle publication.
5. Publish the TRB with the correct cycle state.
6. Apply the required ordering barrier.
7. Ring the controller doorbell.
8. On completion, observe the event, synchronize receive buffers for CPU access and reclaim the descriptor only after hardware ownership has ended.

Exact barriers and DMA synchronization calls depend on the OS, architecture and coherency model. Use the Linux DMA API rather than hand-written cache operations in a portable driver.

### 12.3 Common integration hazards

- DMA mask too small for the system address map.
- IOMMU mapping missing or permissions incorrect.
- Descriptor alignment or boundary rules violated.
- Cache not cleaned before device reads.
- Receive buffer not invalidated/synchronized before CPU reads.
- Event ring not initialized before enabling interrupts.
- Cycle bit toggled at the wrong wrap point.
- Software advances ERDP incorrectly.
- Controller reset while DMA is still active.
- Ring memory freed while controller still owns descriptors.

## 13. Device-side controller and gadget integration

A USB device controller exposes endpoint hardware to device-side software. Linux's gadget framework separates:

- UDC hardware driver
- Gadget/function driver
- Composite framework
- Class/function implementation

A gadget function responds to setup requests, provides descriptors, configures endpoints and queues IN/OUT requests. The UDC driver handles registers, FIFOs, DMA and endpoint interrupts.

This separation lets a device expose CDC ACM, mass storage, HID, Ethernet, audio or composite functions without each function reimplementing PHY/controller details.

The device controller is not xHCI. Dual-role SoCs may integrate both host and device functionality and switch role through Type-C/OTG control.

## 14. SoC integration: clocks, resets, power and address map

### 14.1 Typical integration dependencies

- Reference clock and PHY PLL.
- USB2 PHY and/or SuperSpeed PHY.
- UTMI/ULPI/PIPE interface timing.
- AXI/AHB master interface to system memory.
- APB/AHB/AXI-Lite register interface.
- DMA address width and IOMMU.
- Interrupt line(s) and MSI/interrupt routing where applicable.
- Reset controller and power-domain manager.
- VBUS power switch and over-current input.
- Type-C controller and SuperSpeed orientation mux where applicable.
- Pinmux and package routing.
- Firmware/boot policy and secure recovery policy.

### 14.2 Reset and clock sequencing

A practical integration sequence generally includes:

1. Keep controller and PHY in reset while supplies/reference clocks stabilize.
2. Enable required reference clocks and PHY rails.
3. Release PHY reset according to the PHY integration guide.
4. Wait for PLL/calibration/ready indications.
5. Configure PHY mode, controller mode, lane orientation and power state.
6. Release controller reset.
7. Initialize controller registers and rings.
8. Enable interrupts and port monitoring.

The exact order is IP-specific. Some PHYs require controller clocks before calibration; others require explicit reset handshakes. Follow the actual databook rather than treating the list as normative for every IP.

### 14.3 Low-power behavior

USB 2.0 has suspend and Link Power Management (L1) behavior. SuperSpeed adds U1, U2 and U3 link power states. These are link-level states and must be coordinated with SoC clock gating and power domains.

A port cannot simply gate its PHY clock at an arbitrary time. It must complete the required link transition, preserve state as required and support wakeup detection.

### 14.4 Type-C power is a separate control plane

VBUS switching, over-current handling, source/sink role and USB Power Delivery negotiation are not ordinary endpoint transactions. The SoC may have a PMIC, load switch, TCPC and policy engine that coordinate power separately from xHCI.

## 15. Throughput and latency calculations

All calculations below are theoretical ceilings or explicit illustrative assumptions, not guaranteed application throughput.

### 15.1 USB 2.0 High-Speed

Signaling rate:

~~~text
480 Mbit/s ÷ 8 = 60 MB/s raw byte-rate ceiling
~~~

Protocol overhead, handshakes, inter-packet timing, host scheduling and transaction structure reduce actual throughput.

For a 1 MiB payload at the raw ceiling:

~~~text
1,048,576 bytes ÷ 60,000,000 bytes/s = 17.48 ms
~~~

This is a lower-bound estimate, not a benchmark expectation.

### 15.2 USB 3.0 SuperSpeed Gen 1

5 Gbit/s with 8b/10b encoding:

~~~text
5.0 Gbit/s × 8/10 = 4.0 Gbit/s
4.0 Gbit/s ÷ 8 = 500 MB/s
~~~

This is the encoded data-symbol ceiling before packet/link overhead.

At an illustrative 70% application efficiency:

~~~text
500 MB/s × 0.70 = 350 MB/s
1 MiB ÷ 350 MB/s ≈ 2.996 ms
~~~

The 70% is an explicit modeling assumption, not a USB specification guarantee.

### 15.3 USB 3.2 Gen 2 and Gen 2x2

For 10 Gbit/s with 128b/132b encoding:

~~~text
10 Gbit/s × 128/132 ≈ 9.697 Gbit/s
9.697 Gbit/s ÷ 8 ≈ 1.212 GB/s
~~~

For two 10 Gbit/s lanes, the aggregate encoded data ceiling is approximately 2.424 GB/s before link and protocol overhead.

Actual throughput depends on endpoint type, burst behavior, controller implementation, cable, hub topology, host memory and target device performance.

### 15.4 USB audio example

Stereo, 48 kHz, 24-bit PCM:

~~~text
2 channels × 48,000 samples/s × 24 bits
= 2,304,000 bits/s
= 288,000 bytes/s
~~~

The audio stream is modest compared with USB 2.0 High-Speed raw capacity, but it has periodic service and latency requirements. An isochronous endpoint is normally appropriate; buffering and clock synchronization/feedback must still be designed correctly.

### 15.5 xHCI interrupt moderation trade-off

- More frequent interrupts can reduce completion latency but increase CPU overhead.
- Batching more events reduces interrupt overhead but increases completion-notification latency.
- Event Ring capacity must absorb bursts during software service delays.
- A controller must not overwrite unconsumed events.

## 16. Common design bugs and failure signatures

| Symptom | Likely causes | First evidence to collect |
|---|---|---|
| No connect detected | VBUS absent, pull-up/termination, CC role, PHY reset, pinmux | Port status, VBUS, CC, D+/D− or receiver detect |
| Connect but no enumeration | Reset timing, speed negotiation, EP0, descriptor response | Protocol analyzer, port reset status, setup transactions |
| Device gets address but not configured | Bad descriptor lengths, SET_CONFIGURATION handling, endpoint setup | Full descriptor dump, control-transfer trace |
| Works at USB 2.0 but not SuperSpeed | PIPE/PHY clock, lane mux, receiver detect, equalization, cable | LTSSM/link state, PHY status, compliance analyzer |
| Bulk OUT stalls | Endpoint state, buffer/TRB length, packet-size handling, DMA mapping | Endpoint context, TRB status, completion code |
| Bulk IN returns short data unexpectedly | Short packet/ZLP semantics, device function behavior | Actual length, packet trace, endpoint descriptors |
| Audio/video underruns | Isochronous scheduling, ring starvation, interrupt moderation, buffer sizing | Service interval, TRB queue depth, per-packet status |
| Random DMA corruption | IOMMU, cache coherency, address width, descriptor ordering | IOVA mappings, cache API usage, memory trace |
| Works after cold boot only | Reset/clock/PHY sequencing, stale state, suspend/resume bug | Reset-cause log, PHY-ready status, power trace |
| Disconnect crashes driver | In-flight URBs/TRBs not cancelled or reclaimed safely | HCD trace, event ring, driver lifetime/refcounts |
| Type-C orientation-dependent failure | Mux control or lane polarity/orientation mismatch | CC state, orientation switch, PHY polarity status |

### 16.1 A particularly subtle bug: stale event/TRB ownership

A common software/hardware contract failure is to recycle a TRB or buffer before the controller has completed the associated work. Another is to read an event before the DMA write is visible on a non-coherent system.

Debug using:
- TRB address and cycle state.
- Transfer Event completion code.
- Event Ring enqueue/dequeue progress.
- DMA mapping and IOMMU permissions.
- Cache synchronization and memory barriers.
- Controller reset/stop state.

## 17. Pre-silicon verification plan

### 17.1 Verification environment

Build a layered environment:

- USB host/device BFM or protocol VIP.
- Controller register model.
- PHY/PIPE or UTMI interface model.
- AXI DMA memory model.
- Interrupt agent.
- Hub and multi-device topology model.
- Scoreboard for descriptors, transactions and data integrity.
- Assertions for ring ownership and controller state transitions.

### 17.2 Functional scenarios

1. Cold reset and first attach.
2. Full enumeration at each supported speed.
3. Multiple configurations and alternate settings.
4. Control requests with and without data stages.
5. Bulk IN/OUT, short packets and zero-length packets.
6. Interrupt polling at supported intervals.
7. Isochronous traffic with sustained queueing and deliberate underrun/overrun.
8. Hub attach/detach and downstream port reset.
9. Suspend/resume and remote wakeup.
10. Active disconnect while DMA and interrupts are pending.
11. Error injection: CRC, timeout, STALL, malformed descriptor, babble and link recovery.
12. Ring wrap, cycle-bit transitions and Event Ring pressure.
13. IOMMU fault, DMA error and cache-coherency stress.
14. Role switch between host and device where supported.

### 17.3 Example assertions (conceptual)

~~~systemverilog
// A doorbell must not be issued before the descriptor is published.
// This property is illustrative; bind it to the actual software/RTL
// handshake used by the implementation.
property doorbell_after_publish;
  @(posedge clk) disable iff (!rst_n)
    doorbell_write |-> descriptor_published;
endproperty

assert property (doorbell_after_publish);

// Do not consume a completion event when the event ring is empty.
property event_pop_requires_valid;
  @(posedge clk) disable iff (!rst_n)
    event_pop |-> event_valid;
endproperty

assert property (event_pop_requires_valid);

// Do not enable endpoint traffic until the endpoint context is valid.
property endpoint_enable_requires_context;
  @(posedge clk) disable iff (!rst_n)
    endpoint_enable |-> endpoint_context_valid;
endproperty

assert property (endpoint_enable_requires_context);
~~~

These are verification intent examples, not universal USB protocol assertions. Adapt them to the controller's actual internal handshakes.

### 17.4 Coverage points

- Every supported speed and link state.
- Every endpoint transfer type and direction.
- Descriptor length and endpoint-number boundary values.
- EP0 control stages and request types.
- TRB type, cycle-state wrap and ring-full/empty transitions.
- Completion code and error recovery.
- Port connect/disconnect during active traffic.
- Suspend/resume and wakeup source.
- DMA address boundary, IOMMU and coherency configurations.
- Type-C orientation and role combinations if supported.

## 18. Post-silicon bring-up and characterization

### 18.1 Bring-up order

1. Verify power rails, reference clock and reset polarity.
2. Read controller/PHY identification and capability registers.
3. Verify PHY ready/calibration and controller mode.
4. Check VBUS source/sink and over-current path.
5. Confirm Type-C attach, role and orientation if applicable.
6. Start host controller and verify root-port status.
7. Attach a known-good low-complexity device.
8. Capture enumeration and descriptor traffic.
9. Validate bulk transfers with a checksum pattern.
10. Validate interrupt transfers and isochronous streams.
11. Validate hubs, disconnect and reconnect.
12. Run suspend/resume and wakeup.
13. Measure throughput and CPU/interrupt utilization.
14. Repeat across voltage, temperature, cable and board variants.

### 18.2 Linux diagnostics

Useful tools and interfaces include:

~~~sh
# Show devices and their descriptors
lsusb
lsusb -v

# Show topology and negotiated speed
lsusb -t

# Kernel messages
dmesg -w

# USB packet tracing (where usbmon is enabled)
mount -t debugfs none /sys/kernel/debug
modprobe usbmon
cat /sys/kernel/debug/usb/usbmon/0u

# Inspect available trace events
grep -i usb /sys/kernel/tracing/available_events
~~~

Exact trace-event names and debugfs paths depend on the kernel configuration and controller driver.

For DWC3-based systems, the Linux driver documentation describes trace events and debugfs register dumps. Capture them before reproducing the issue so the initial attach and reset sequence is not lost.

### 18.3 Lab instruments

- USB protocol analyzer for packet/transaction decoding.
- Oscilloscope with appropriate differential probes for USB2/USB3 electrical checks.
- USB-IF compliance fixtures and test software.
- VBUS current/power analyzer.
- High-quality known-good cables and hubs.
- Board-level clock and reset probes.
- JTAG/trace and SoC register dump capability.

Never probe a high-speed differential pair with an unsuitable passive probe or long ground lead and then conclude the PHY is defective. Probe loading can create the failure.

## 19. Worked integration case study: USB audio plus USB-to-UART adapter

Assume an SoC host connects through a hub to:
- A USB Audio Class device: isochronous IN/OUT endpoints.
- A USB-to-UART bridge: bulk IN/OUT endpoints and possibly an interrupt notification endpoint.

### 19.1 Architecture

~~~mermaid
flowchart TB
  CPU[CPU / Linux USB core] --> XHCI[xHCI]
  XHCI <--> DDR[DDR buffers and TRB rings]
  XHCI --> HUB[USB hub]
  HUB --> AUDIO[USB audio device]
  HUB --> UART[USB UART bridge]
  AUDIO --> ISO[Isochronous endpoints]
  UART --> BULK[Bulk IN/OUT endpoints]
~~~

### 19.2 Debug scenario

Symptom: audio glitches when a large file is copied to USB storage and serial logging is active.

Investigate in this order:

1. Confirm negotiated link speed and topology.
2. Check whether the hub is shared with other high-bandwidth devices.
3. Inspect periodic bandwidth reservation and audio alternate setting.
4. Inspect isochronous service intervals and per-packet completion status.
5. Check transfer-ring queue depth and event-ring interrupt moderation.
6. Measure memory/NoC contention and DMA latency.
7. Check interrupt affinity and CPU scheduling.
8. Check audio feedback/clock synchronization where the class protocol requires it.
9. Compare isolated audio, isolated storage and combined stress tests.

The likely issue may be scheduling, memory contention or queue starvation—not necessarily a PHY error.

## 20. Hands-on labs

### Lab 1 — Decode enumeration

Capture a USB device attach and identify:
- Port reset.
- Initial GET_DESCRIPTOR.
- SET_ADDRESS.
- Full configuration descriptor read.
- SET_CONFIGURATION.
- First class endpoint transfer.

Deliverable: a timestamped transaction table and a short explanation of every control request.

### Lab 2 — Descriptor parser

Write a small C or Python parser that:
- Reads a raw configuration descriptor byte array.
- Validates wTotalLength.
- Walks variable-length descriptors safely.
- Prints interfaces, alternate settings and endpoint directions/types.
- Rejects zero-length, truncated or overrun descriptors.

### Lab 3 — xHCI ring model

Implement a software model of:
- Producer/consumer pointers.
- Link TRB.
- Cycle bit.
- Ring wrap.
- Event generation and dequeue advancement.

Inject wraparound and stale-cycle errors.

### Lab 4 — USB bandwidth estimator

Create a calculator for:
- USB2 High-Speed raw rate.
- USB3 Gen1 encoded payload ceiling.
- USB3 Gen2 encoded payload ceiling.
- Two-lane Gen2x2 aggregate ceiling.
- Assumed efficiency and transfer setup overhead.

Keep signaling rate, encoded rate and application throughput as separate outputs.

### Lab 5 — Controller verification

Build a test plan for:
- EP0 enumeration.
- Bulk short packet.
- Isochronous underrun.
- Disconnect during active DMA.
- Suspend/resume.
- IOMMU translation failure.

### Lab 6 — Linux bring-up

On a development board:
- Enumerate a USB UART adapter.
- Capture lsusb -t and verbose descriptors.
- Run a bulk/serial loopback test.
- Capture usbmon or controller trace.
- Repeat with disconnect during active traffic.
- Produce a concise failure-analysis report.

## 21. Interview questions

1. Why is USB host-centric?
2. What is the difference between a device, function, interface and endpoint?
3. Why does endpoint zero exist?
4. What is the difference between endpoint number and endpoint address?
5. Why is an IN endpoint device-to-host?
6. Compare control, bulk, interrupt and isochronous transfers.
7. Why is an interrupt transfer still host scheduled?
8. Why are isochronous packets not retried like bulk data?
9. What is the role of SET_ADDRESS?
10. Why must descriptors be self-consistent?
11. What is the difference between USB2 D+/D− and SuperSpeed pairs?
12. Why does USB3.x retain the USB2 path?
13. What is xHCI, and how is it different from the USB protocol?
14. Explain DCBAA, Device Context and Input Context.
15. What is a TRB and how can a TD contain multiple TRBs?
16. Explain Command Ring, Transfer Ring and Event Ring ownership.
17. Why are cycle bits needed?
18. What is the role of a doorbell register?
19. Why are DMA mapping and cache synchronization important?
20. Compare UTMI, ULPI and PIPE.
21. What is the role of the root hub?
22. Why can a Type-C connector still operate only at USB2 speed?
23. What is the difference between USB Type-C, USB Power Delivery and USB4?
24. What are U0, U1, U2 and U3?
25. How would you debug a device that enumerates at USB2 but fails at SuperSpeed?
26. How would you debug an xHCI Event Ring overrun?
27. Why can a large bulk transfer disturb an isochronous stream?
28. What is the difference between HCD and UDC?
29. What would you capture before reporting a DWC3 failure?
30. How would you separate a PHY issue from a descriptor, DMA or driver issue?

## 22. Design-review checklist

### Protocol and descriptors
- [ ] Supported USB revisions and speeds are explicit.
- [ ] EP0 behavior and maximum packet size are correct.
- [ ] Descriptor lengths, counts and endpoint directions agree.
- [ ] All required standard requests are handled.
- [ ] Transfer-type semantics are implemented correctly.

### Controller and DMA
- [ ] xHCI revision/capabilities are known.
- [ ] Ring sizes, alignment and DMA masks are correct.
- [ ] IOMMU mappings and permissions are validated.
- [ ] Cache synchronization and barriers are correct.
- [ ] Cycle-bit ownership and event-ring advancement are verified.
- [ ] Reset and disconnect safely terminate outstanding DMA.

### PHY and board
- [ ] Reference clocks, PLL and reset sequence match the PHY guide.
- [ ] UTMI/ULPI/PIPE revision, width and timing are agreed.
- [ ] Type-C orientation and role switching are validated.
- [ ] VBUS source/sink and over-current are validated.
- [ ] Cable and connector capability is known.
- [ ] Electrical compliance and signal-integrity margin are measured.

### Software and system
- [ ] Host and gadget roles are correctly represented.
- [ ] Device Tree/ACPI resources and PHY references are correct.
- [ ] Interrupts and DMA channels are mapped correctly.
- [ ] Suspend/resume and wakeup are validated.
- [ ] Active disconnect, error recovery and repeated enumeration are tested.
- [ ] Logs include speed, port, endpoint, completion code and DMA context.

## 23. Normative specifications versus implementation references

### Protocol and ecosystem references

1. **USB-IF USB 3.2:** Official overview and specification downloads. It documents 5, 10 and 20 Gbit/s rates, two-lane operation and backward compatibility.
   - https://usb.org/usb-32-0
2. **USB-IF USB Type-C Cable and Connector Specification:** Connector rationale, reversible orientation and cable ecosystem.
   - https://www.usb.org/usb-type-cr-cable-and-connector-specification
3. **USB-IF USB4:** Architecture based on the Thunderbolt protocol contribution and multi-protocol link sharing.
   - https://usb.org/usb4
4. **USB-IF USB4 announcement, 3 September 2019:** Dated publication announcement.
   - https://www.usb.org/sites/default/files/2019-09/USB-IF_USB4%20spec%20announcement_FINAL.pdf

### Host-controller reference

5. **Intel xHCI Requirements Specification, Revision 1.2b, April 2023:** Capability/operational/runtime registers, contexts, command/transfer/event rings, TRBs and doorbells.
   - https://cdrdv2-public.intel.com/625472/625472_xHCI_Rev1_2b.pdf

   The publicly hosted copy is marked Intel Confidential in its cover pages. It is useful as a technical reference, but product implementation teams must verify access rights and use the appropriate authorized revision. Do not reproduce proprietary tables or diagrams.

### Software and implementation references

6. **Linux USB host-side API:** Device model, endpoints, transfer types, URBs, HCD abstraction and DMA requirements.
   - https://docs.kernel.org/driver-api/usb/usb.html
7. **Linux USB Gadget API:** UDC/gadget architecture, setup requests, descriptors and endpoint configuration.
   - https://docs.kernel.org/driver-api/usb/gadget.html
8. **Linux DWC3 controller documentation:** Host/peripheral/dual-role configurations, endpoint/TRB behavior, trace events and debugfs diagnostics.
   - https://docs.kernel.org/driver-api/usb/dwc3.html

### Historical references

9. **Intel, 13 August 2008:** xHCI 0.9 draft announcement and interoperability rationale.
   - https://www.intel.com/pressroom/archive/releases/2008/20080813corp.htm
10. **USB-IF Promoter Group Specifications overview, 2019:** Dated milestone table for USB 2.0, USB 3.2 and USB4.
    - https://www.usb.org/sites/default/files/D1T1-1%20-%20Welcome%20Keynote%20Taipei.pdf
11. **Intel, SuperSpeed USB and Beyond:** Public retrospective on USB 3.0 and USB 3.1 performance motivations.
    - https://www.intel.com/content/dam/www/public/us/en/documents/articles/superspeed-usb-and-beyond-article.pdf

**Specification discipline:** The USB-IF base specifications and applicable class specifications define wire-level normative behavior. xHCI defines the host-controller software interface. Linux and DWC3 documents describe software APIs and particular implementations. UTMI/ULPI/PIPE versions and controller register maps must be matched to the actual licensed IP and PHY integration documents.

---

## 24. Session summary

USB engineering spans much more than packet decoding. A working SoC port requires correct device discovery, descriptors, endpoint scheduling, host-controller rings, DMA coherency, PHY configuration, reset/clock sequencing, Type-C role/orientation control and robust recovery.

The key debug discipline is to identify the failing layer before changing RTL or firmware:

1. Electrical attach and VBUS.
2. PHY reset, calibration and link state.
3. Port reset and speed negotiation.
4. Enumeration and descriptors.
5. Endpoint configuration and transfer scheduling.
6. xHCI rings, DMA and interrupts.
7. Class driver and application behavior.

**Next lesson:** Session 24 — PCI Express (PCIe): link training, configuration space, BARs, TLPs, DMA, MSI/MSI-X, ordering, AER and post-silicon LTSSM/debug.
