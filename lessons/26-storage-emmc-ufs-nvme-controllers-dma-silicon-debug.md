# Lesson 26 — Storage IP: eMMC, UFS and NVMe

**Curriculum:** SoC Basics-to-Masterclass  
**Session:** 26 of 38  
**Suggested duration:** 60 minutes, plus hands-on labs  
**Level:** Managed NAND fundamentals through host-controller architecture, DMA, Linux integration and post-silicon characterization  
**Scope:** eMMC 5.1/5.1B, UFS 4.x/5.0, and NVMe 2.x. NVMe is included as a comparative PCIe-attached storage architecture; it is not an eMMC/UFS controller protocol.

> **Source discipline.** JEDEC JESD84 is normative for eMMC; JEDEC JESD220 and JESD223 are normative for UFS and UFSHCI; NVM Express specifications are normative for NVMe. MIPI M-PHY and UniPro specifications define the UFS physical/link foundation. Linux documentation and source code are implementation examples, not substitutes for those standards. Vendor performance claims are labelled as such. This lesson is an educational explanation, not a replacement for licensed specifications.

---

## 1. Learning objectives

By the end of this session, you should be able to:

1. Explain why raw NAND needs a controller and what a managed-flash device hides from the SoC.
2. Distinguish eMMC, UFS and NVMe by topology, electrical interface, command model, concurrency and target market.
3. Bring up an eMMC device from reset through identification, EXT_CSD inspection, bus-width selection and high-speed timing.
4. Explain boot partitions, general-purpose partitions, user area and RPMB without confusing their security properties.
5. Trace a UFS command from Linux SCSI/block layer through UPIU, UTRD/UCD, UniPro and M-PHY.
6. Explain UFS single-doorbell and Multi-Circular Queue (MCQ) operation.
7. Trace an NVMe command through a submission queue, doorbell, DMA data transfer and completion queue.
8. Calculate interface ceilings and explain why NAND media, firmware, queue depth, thermal limits and software can reduce observed throughput.
9. Design verification, bring-up and failure-isolation plans for storage IP.

## 2. One-hour lesson plan

| Time | Topic |
|---:|---|
| 0–6 min | NAND fundamentals, managed flash and historical rationale |
| 6–20 min | eMMC electrical interface, commands, EXT_CSD, boot and RPMB |
| 20–34 min | UFS layers, UPIUs, UFSHCI, MCQ and M-PHY |
| 34–45 min | NVMe queues, registers, PRP/SGL and PCIe DMA |
| 45–51 min | Performance, bandwidth, latency and power calculations |
| 51–56 min | SoC integration, verification and silicon debug |
| 56–60 min | Interview review and lab assignments |

---

## 3. First principles: NAND flash is not a block device

A storage controller is required because raw NAND has media-level constraints that do not match the abstraction expected by an operating system.

### 3.1 NAND organization

A simplified hierarchy is:

~~~text
Package
  └── Die / LUN
       └── Plane(s)
            └── Block(s)
                 └── Page(s)
                      └── Cell(s) / bit(s)
~~~

- **Cell:** Stores one or more bits by representing a threshold-voltage range.
- **Page:** Typical read/program unit. Actual page and plane sizes depend on the NAND generation and vendor.
- **Block:** Erase unit containing many pages.
- **Plane:** Internal organization that may permit certain parallel operations.
- **Die/LUN:** Independently selectable or scheduled NAND resources, depending on device architecture.

NAND programming is not equivalent to arbitrary byte-addressable RAM writes. In the usual erased-state model, programming changes cell states in one direction; restoring an erased state requires erasing an entire block. A page generally cannot be overwritten in place as if it were SRAM.

### 3.2 Why the Flash Translation Layer exists

The host expects logical block addresses (LBAs). NAND exposes physical pages and erase blocks. A controller therefore maintains a mapping:

~~~text
Host LBA
   |
   v
Flash Translation Layer (FTL)
   |
   +--> Logical-to-physical mapping
   +--> Wear leveling
   +--> Garbage collection
   +--> Bad-block management
   +--> ECC / read-retry policy
   +--> Power-loss recovery metadata
   |
   v
NAND channel / die / plane / block / page
~~~

The FTL is normally inside the managed-flash device, not in the SoC's eMMC or UFS host controller.

**Important consequences:**

- Two adjacent LBAs are not guaranteed to occupy adjacent NAND pages.
- A small host write can cause a larger internal NAND operation.
- Garbage collection can create latency outliers.
- Wear leveling moves data to distribute program/erase wear.
- ECC corrects a bounded number of raw media errors; the correction capability depends on the NAND and controller implementation.
- Read disturb, retention loss, program interference and bad blocks are media concerns handled by the storage controller.
- Over-provisioned capacity gives the controller workspace for garbage collection and wear management.

### 3.3 NAND cell types and reliability trade-offs

| Cell type | Bits/cell | General trade-off |
|---|---:|---|
| SLC | 1 | Larger voltage margins and high endurance; higher cost per bit |
| MLC | 2 | More density, tighter voltage margins |
| TLC | 3 | Higher density; more complex programming and endurance management |
| QLC | 4 | Still higher density; tighter margins and more demanding controller management |

This is a qualitative comparison. Endurance, retention, latency and ECC requirements depend on the specific NAND process, controller, workload, temperature and vendor qualification.

**Engineering interpretation:** As NAND stores more bits per cell, the host interface does not need to expose those physical details. Managed eMMC/UFS/NVMe devices preserve a logical-block abstraction while the controller absorbs increasing media complexity.

---

## 4. Three storage architectures — do not mix their layers

| Attribute | eMMC | UFS | NVMe |
|---|---|---|---|
| Typical use | Cost-sensitive embedded/mobile | High-performance embedded/mobile/automotive | PCIe SSDs in client, server and embedded systems |
| Host link | Parallel MMC bus | Differential serial M-PHY lanes | Usually PCIe; other NVMe transports also exist |
| Data direction | Shared bus, half-duplex data phase | Full-duplex serial link | Full-duplex PCIe link |
| Command model | MMC command/response and data phases; optional CMDQ | UFS protocol with UPIUs and task tags | Memory-resident Submission/Completion Queues |
| Host software | Linux MMC/block stack | Linux UFSHCD + SCSI midlayer + block layer | Linux NVMe driver + blk-mq + block layer |
| Media management | Internal controller/FTL | Internal controller/FTL | SSD controller/FTL |
| Boot support | Dedicated boot partitions and boot modes | Boot logical units / boot configuration | Platform firmware/UEFI NVMe boot path |
| Physical layer | CLK, CMD, DAT[7:0], power/reset | M-PHY differential TX/RX lanes and reference clock | PCIe lanes, reference clock and sideband signals |

**Critical distinction:** eMMC and UFS are embedded managed-flash device standards with their own host interfaces. NVMe is a command interface/protocol for an NVM subsystem; NVMe over PCIe is the common local SSD transport. NVMe is not a NAND electrical interface and does not define the SSD's internal NAND organization.

---

## 5. Historical and design-rationale backstory

### 5.1 NAND flash: from nonvolatile memory to managed storage

Kioxia's historical material records the invention of NAND flash in **1987** and commercialization of a 4-Mbit NAND product in **1991**. The motivation was dense, compact, nonvolatile semiconductor storage. NAND's page/block organization made it attractive for high-capacity storage, but it also created the need for media management and error correction. See Kioxia's [technology history](https://www.kioxia.com/en-jp/rd/technology/history.html) and [NAND history](https://www.kioxia.com/en-jp/insights/history-of-our-memory-201910.html).

### 5.2 eMMC: put the NAND controller inside the package

The embedded MMC direction combined flash with a controller and a standardized MMC-style host interface. The SoC no longer needed to implement raw-NAND ECC, bad-block tables and FTL policy for ordinary block access.

Documented milestones:

- Mid-2000s: JEDEC/MMCA embedded MMC standardization established a managed embedded-flash component model.
- **24 February 2015:** JEDEC issued eMMC 5.1. Toshiba's **24 March 2015** announcement documented products supporting optional command queuing and secure write protection. Command queuing was intended to improve random I/O when several tasks were outstanding.
- **September 2025:** JESD84-B51B (eMMC 5.1B) was published. The revision is not a new high-speed bus generation. The later CSD revision/manufacturing-date encoding update is visible in public U-Boot/Linux ecosystem changes.

Sources: [Toshiba/Kioxia eMMC 5.1 announcement](https://apac.kioxia.com/en-apac/business/news/2015/20150324-1.html), [JESD84-B51B catalogue preview](https://store.accuristech.com/products/preview/3029343), and [public U-Boot support discussion](https://lists.denx.de/pipermail/u-boot/2026-February/609174.html).

**Design rationale:** retain a relatively simple parallel bus and MMC command model, while integrating the flash translation and reliability functions in the package. This is attractive where cost, pin count, boot simplicity and moderate throughput matter more than highly parallel I/O.

### 5.3 UFS: move embedded storage to a high-speed serial architecture

JEDEC announced UFS publication on **24 February 2011**, targeting high-performance, low-power embedded and removable flash storage. The original announcement highlighted command queuing and an initial target throughput of 300 MB/s. UFS adopted a layered architecture based on the SCSI architectural model, with MIPI UniPro for transport/link and M-PHY for the physical layer.

Milestones:

- **2011:** UFS 1.0 publication.
- **2007:** MIPI UniPro first released; **2011:** M-PHY v1.0 released.
- **2022:** UFS 4.0 used UniPro 2.0 and M-PHY 5.0 improvements.
- **8 January 2025:** JEDEC announced UFS 4.1 and UFSHCI 4.1.
- **2026:** UFS 5.0 (JESD220H) and UFSHCI 5.0 (JESD223G) entered the published standard set. MIPI's February 2026 release of UniPro 3.0/M-PHY 6.0 describes the supporting link technology. Kioxia announced UFS 5.0 samples on 24 February 2026 and commercial samples on 29 July 2026.

Sources: [JEDEC's 2011 UFS announcement](https://www.prnewswire.com/news-releases/jedec-announces-publication-of-universal-flash-storage-ufs-standard-116807933.html), [JEDEC UFS 4.1 announcement](https://www.eetimes.com/jedec-announces-updates-to-universal-flash-storage-and-memory-interface-standards/), [MIPI UniPro](https://www.mipi.org/specifications/unipro-specifications), [MIPI M-PHY](https://www.mipi.org/specifications/m-phy), and [Kioxia UFS 5.0 product update](https://www.kioxia.com/en-us/business/news/2026/20260729-1.html).

**Design rationale:** full-duplex serial lanes, layered transport, task concurrency and lower pin count per unit bandwidth better suit high-performance mobile storage than a shared parallel bus. This is an engineering interpretation consistent with the documented UFS goals; it is not a claim about private vendor design decisions.

### 5.4 NVMe: design the host command path for low-latency nonvolatile memory

NVMe was created to avoid carrying the command/queue overhead of legacy disk-oriented host interfaces into PCIe-attached solid-state storage. The NVM Express overview records NVMe 1.0 publication on **1 March 2011**. Its memory-resident queue model enables many outstanding commands and multiple queues without requiring a register read for every completion.

Milestones:

- **2009:** enterprise NVMHCI technical work began.
- **2011:** NVMe 1.0 released.
- **2016:** NVMe over Fabrics 1.0 released.
- **2024–2025:** NVMe 2.0, 2.1, 2.2 and 2.3 revisions expanded command-set and transport modularity.
- **31 July 2026:** NVMe Base Specification 2.4 ratified. The 2026 specification set includes Base 2.4, NVM Command Set 1.3 and PCIe Transport 1.4, among other command/transport specifications. The August 2026 release added updates across security, manageability and sustainability, including post-quantum cryptography support, local-SSD subsystem migration, rate limiting and voltage monitoring.

Sources: [NVM Express overview](https://nvmexpress.org/wp-content/uploads/NVMe_Overview.pdf), [current specification list](https://nvmexpress.org/specification/nvm-express-base-specification/), and [31 July 2026 release](https://nvmexpress.org/temp-author-7).

**Design rationale:** use host memory for queues and DMA data pointers, permit many independent queues, and minimize MMIO operations in the command path. This matches PCIe/CPU multi-core systems and low-latency SSDs better than a legacy single-command register interface.

---

## 6. eMMC architecture and electrical interface

### 6.1 Block architecture

~~~text
                SoC
  +----------------------------------+
  | CPU / Linux MMC + block layer    |
  |               |                  |
  |        MMC host controller       |
  |        +----------------+        |
  |        | command engine |        |
  |        | data engine    |        |
  |        | FIFO / DMA     |        |
  |        | CRC / timeout  |        |
  |        +----------------+        |
  +---------------|------------------+
                  |
          CLK / CMD / DAT[7:0]
                  |
  +---------------|------------------+
  |              eMMC                |
  |  MMC protocol + command decoder  |
  |  EXT_CSD / boot / RPMB / cache   |
  |  FTL + ECC + wear leveling       |
  |  NAND channels / dies            |
  +----------------------------------+
~~~

### 6.2 Signals

| Signal | Direction at host | Purpose |
|---|---|---|
| CLK | Output | Host-supplied bus clock |
| CMD | Bidirectional | Command and response |
| DAT[0:7] | Bidirectional | Data bus; width depends on negotiated mode |
| DS | Device to host | Data strobe used by HS400 timing |
| RST_n | Output | Optional hardware reset, if enabled/configured |
| VCC | Power | Main device supply |
| VCCQ | Power | I/O supply |

Board design must check the exact device's voltage ranges, power sequencing, reset requirements, bus loading, trace topology and timing. Do not infer electrical compatibility from the eMMC version number alone.

### 6.3 Command/response structure

MMC commands are sent over CMD. The command encoding includes a start bit, transmission/direction information, command index, argument, CRC and end bit. Response format depends on the command: short responses and long responses carry different information.

Useful command examples:

| Command | Mnemonic | Purpose |
|---:|---|---|
| CMD0 | GO_IDLE_STATE | Reset protocol state to idle |
| CMD1 | SEND_OP_COND | Negotiate operating conditions / OCR |
| CMD2 | ALL_SEND_CID | Read card identification |
| CMD3 | SET_RELATIVE_ADDR | Assign RCA |
| CMD6 | SWITCH | Change an EXT_CSD-controlled setting |
| CMD7 | SELECT/DESELECT_CARD | Select card |
| CMD8 | SEND_EXT_CSD | Read the 512-byte EXT_CSD |
| CMD9 | SEND_CSD | Read CSD |
| CMD13 | SEND_STATUS | Query card status |
| CMD17 / CMD18 | READ_SINGLE / READ_MULTIPLE_BLOCK | Read block(s) |
| CMD23 | SET_BLOCK_COUNT | Set transfer block count / related mode bits |
| CMD24 / CMD25 | WRITE_BLOCK / WRITE_MULTIPLE_BLOCK | Write block(s) |
| CMD12 | STOP_TRANSMISSION | Stop an ongoing multi-block transfer |

**Do not confuse MMC CMD8 with SD CMD8.** The command index is reused with different semantics across the MMC and SD families. Confirm which protocol the host has identified.

### 6.4 Data phase

A simplified read transaction:

~~~text
Host CMD18 + argument (starting sector)
        |
        v
Device response
        |
        v
DAT bus: data block 0 + CRC
        |
        v
DAT bus: data block 1 + CRC
        |
        v
... requested blocks ...
        |
        v
Host checks completion/status
~~~

For a write, the host drives data and CRC on DAT; the device returns a data-response/status indication and may remain busy while internal programming proceeds. The host must obey the standard's busy and timeout rules.

### 6.5 EXT_CSD: the important configuration/status register space

EXT_CSD is 512 bytes. It describes capabilities, device configuration and status. The following offsets are useful examples from the Linux MMC definitions; always verify the exact JESD84 revision and the device's advertised capabilities.

| EXT_CSD byte | Field | Engineering purpose |
|---:|---|---|
| 15 | CMDQ_MODE_EN | Command queue mode enable |
| 177 | BOOT_BUS_WIDTH | Boot bus width / boot bus behavior |
| 179 | PARTITION_CONFIG | Boot partition selection and access partition |
| 183 | BUS_WIDTH | Bus-width and DDR selection |
| 184 | STROBE_SUPPORT | Enhanced-strobe capability |
| 185 | HS_TIMING | Timing mode selection |
| 192 | EXT_CSD_REV | EXT_CSD revision |
| 196 | CARD_TYPE | Supported card timing types |
| 212–215 | SEC_COUNT | Sector count for high-capacity devices |
| 226 | BOOT_SIZE_MULT | Boot partition sizing multiplier |
| 246 | BKOPS_STATUS | Background operations status |
| 249–252 | CACHE_SIZE | Cache size field |

Reference implementation: [Linux mmc.h EXT_CSD definitions](https://github.com/torvalds/linux/blob/master/include/linux/mmc/mmc.h).

### 6.6 Typical eMMC initialization and high-speed transition

This is a conceptual host sequence; exact voltage negotiation, timing transitions and tuning steps depend on the host and card capabilities.

1. Apply VCC/VCCQ in the required sequence and keep the bus in the defined initial state.
2. Apply hardware reset if the board/device configuration uses RST_n.
3. Provide the initial identification clock.
4. Send CMD0.
5. Poll CMD1 until the device reports ready and the operating-condition negotiation succeeds.
6. Read CID using CMD2.
7. Assign RCA with CMD3.
8. Read CSD with CMD9 and select the device with CMD7.
9. Read EXT_CSD with CMD8 and inspect capacity, timing modes, bus widths, partitions, cache and optional features.
10. Switch to a supported bus width using CMD6; coordinate the host controller's width change at the correct point.
11. Select a supported timing mode. HS200 requires tuning/sample-point calibration at the host.
12. For HS400, follow the standard-defined transition sequence, including the intermediate timing/bus-width configuration and strobe behavior where applicable.
13. Validate data with repeated reads/writes, CRC/status checks and performance measurements.
14. Enable optional cache/CMDQ only when both host and device support it and software handles flush/error semantics correctly.

**Common bring-up trap:** Changing the host bus width or clock before the card has accepted the corresponding EXT_CSD switch can make the next command undecodable. Treat the device-side and host-side transitions as a coordinated state machine.

### 6.7 Boot partitions, user area, GP partitions and RPMB

| Area | Typical purpose |
|---|---|
| User area | Main block storage |
| Boot partition 1 / boot0 | Early boot firmware |
| Boot partition 2 / boot1 | Redundant or alternate boot firmware |
| General-purpose partitions | Optional configured storage regions |
| RPMB | Authenticated replay-protected storage |

The two boot partitions are distinct logical areas. The boot configuration selects which boot area is used by the device's boot operation. Boot configuration is security-sensitive: incorrect writes can prevent a board from booting.

**RPMB is not an ordinary filesystem partition.** It uses authenticated request/response frames and a write counter to provide replay protection. A key is provisioned during manufacturing/provisioning; key programming is generally one-time and must be controlled. RPMB is suitable for small authenticated records such as rollback counters or security metadata, not bulk file storage. It does not mean that all user-area data is automatically encrypted.

Linux exposes eMMC boot partitions as devices such as /dev/mmcblkXboot0 and /dev/mmcblkXboot1 and defaults them to read-only to reduce accidental bricking. See [Linux MMC device partitions](https://docs.kernel.org/next/driver-api/mmc/mmc-dev-parts.html).

### 6.8 eMMC command queuing

Without command queuing, the host commonly has one active data command at a time. With the optional command-queue feature and a compatible host Command Queue Engine (CQE), the host can submit several tasks. The device may schedule the work to improve media parallelism and reduce random-I/O latency.

~~~text
CPU / block layer
      |
      v
Host CQE: task descriptors
      |
      v
eMMC command queue
      |
      +--> task A: read LBA range
      +--> task B: read another LBA range
      +--> task C: write LBA range
      |
      v
Device reports task completion/status
~~~

Queue depth is capability-dependent. Do not hard-code a queue depth from an example device. The host must honor task tags, completion notifications, error recovery and flush/barrier semantics.

---

## 7. UFS architecture: protocol layers and host controller

### 7.1 Layered architecture

~~~text
Linux block layer / SCSI midlayer
             |
             v
UFS host driver (UFSHCD)
             |
             v
UFS Host Controller Interface (UFSHCI)
  - Transfer Request List / MCQ
  - Task Management Request List
  - UIC command interface
  - Interrupt and status registers
             |
             v
UFS protocol
  - Command / Response UPIUs
  - Data-in / Data-out UPIUs
  - Query / Task Management UPIUs
             |
             v
MIPI UniPro link / transport
             |
             v
MIPI M-PHY
             |
      Differential lanes
             |
             v
UFS device controller + FTL + NAND
~~~

The Linux UFS driver uses the SCSI midlayer as its command model and forms UPIUs for UFS transfers. See the [Linux UFS documentation](https://docs.kernel.org/scsi/ufs.html).

### 7.2 Physical signals and link

A typical UFS device connection includes:

- Differential transmit lane(s) from host to device.
- Differential receive lane(s) from device to host.
- Reference clock input as required by the M-PHY/device implementation.
- Reset and power rails.
- Optional board/device-specific control and test provisions.

UFS uses a point-to-point, full-duplex serial link. The exact lane count, supported gears, signaling modes, reference clock and power states are capability- and generation-dependent.

### 7.3 UFS protocol information units

UPIU means UFS Protocol Information Unit. Common categories include:

| UPIU category | Purpose |
|---|---|
| Command | Carry a SCSI/UFS command to the device |
| Response | Return command status and response information |
| Data-out | Transfer host-to-device payload |
| Data-in | Transfer device-to-host payload |
| Query request/response | Read or change device descriptors, attributes and flags |
| Task management | Abort or manage outstanding tasks |
| UIC command path | Configure/control UniPro/M-PHY link attributes and operations |

A simplified READ(10) flow:

~~~text
Host driver creates SCSI READ command
       |
       v
Command UPIU (LUN, task tag, CDB)
       |
       v
UFS device accepts command
       |
       +---- Data-In UPIU(s) carrying payload
       |
       v
Response UPIU (status / residual / sense context)
       |
       v
Host completes block request
~~~

A command can be associated with a task tag. Multiple requests can be outstanding, subject to the device, host controller and UFSHCI capabilities.

### 7.4 UFSHCI descriptors

Important structures in the host-controller model:

- **UTRD — UTP Transfer Request Descriptor:** describes a transfer request and points to its command descriptor.
- **UCD — UTP Command Descriptor:** contains request UPIU, response UPIU area and PRDT information.
- **PRDT — Physical Region Descriptor Table:** describes data buffers for DMA.
- **UTMRD — UTP Task Management Request Descriptor:** describes a task-management request.

The UFSHCI controller fetches descriptors and moves data using DMA. Descriptor alignment, endianness, address width, memory visibility and ownership must follow the applicable UFSHCI revision and controller integration guide.

### 7.5 Single Doorbell and Multi-Circular Queue (MCQ)

Legacy UFSHCI operation uses a transfer request list and doorbell model. The host prepares a UTRD, publishes it, then rings the transfer-request doorbell. The controller processes the request and reports completion through status/interrupt state.

UFSHCI 4.0 added MCQ support. MCQ provides multiple Submission Queues and Completion Queues, allowing host software to scale across CPU cores and reduce contention around one shared submission/completion path. The exact number of queues is implementation-defined and bounded by the standard/controller capabilities.

~~~text
CPU 0 ---> SQ0 ---> UFS Controller ---> CQ0 ---> CPU 0
CPU 1 ---> SQ1 ---> UFS Controller ---> CQ1 ---> CPU 1
CPU 2 ---> SQ2 ---> UFS Controller ---> CQ2 ---> CPU 2
                         |
                         v
                  UniPro / M-PHY
~~~

Each SQ is a circular queue of transfer descriptors. Software publishes entries and updates the relevant doorbell/tail state; hardware consumes them and places completions in the associated CQ. Interrupt/event signaling and queue ownership rules must be followed.

The 2022 Linux MCQ work describes the implementation motivation and queue structure: [Linaro MCQ overview](https://www.linaro.org/blog/multi-circular-queue-mcq-support-gets-added-to-the-ufs-subsystem/) and [Linux kernel MCQ patch series](https://lkml.iu.edu/2212.1/01077.html).

### 7.6 UFS device discovery and programming sequence

A simplified initialization flow:

1. Power rails and reference clock become valid.
2. Release reset according to the device timing requirements.
3. Enable the UFS host controller and wait for controller readiness.
4. Issue UIC/link-startup operations; establish UniPro/M-PHY link.
5. Read device and geometry descriptors using Query requests.
6. Discover supported gears, lane count, power modes, attributes and flags.
7. Configure the link power mode and data rate supported by both ends.
8. Configure transfer/task-management request structures and DMA memory.
9. Register logical units (LUs), including user LUs and any boot/RPMB-related well-known LUNs supported by the device.
10. Enable normal command traffic and handle UPIU responses, task management and errors.

This is an architectural sequence, not a universal register-by-register recipe. Vendor-specific PHY calibration, clock sequencing and controller quirks are common.

### 7.7 UFS power management

UFS supports low-power link states such as Hibern8 and power-mode changes. The host and device must coordinate transitions. A power-management bug can look like a storage timeout even when the NAND itself is healthy.

Check:
- Link startup and exit-from-Hibern8 timing.
- Reference-clock availability and gating.
- Gear/lane configuration consistency.
- Host/device power-mode agreement.
- Runtime suspend/resume sequencing.
- Reset recovery after fatal link/controller errors.
- Thermal throttling and device background operations.

### 7.8 UFS generations — current context as of 2 December 2026

| Generation | Link technology context | Notes |
|---|---|---|
| UFS 2.x | Earlier M-PHY/UniPro generations | Mobile high-performance replacement for eMMC |
| UFS 3.x | Higher M-PHY gears and link efficiency | Increased throughput |
| UFS 4.0 | UniPro 2.0 / M-PHY 5.0 ecosystem | Higher bandwidth and lower startup latency |
| UFS 4.1 | JEDEC JESD220G / UFSHCI 4.1 | Published January 2025 |
| UFS 5.0 | UniPro 3.0 / M-PHY 6.0 HS-G6 | 2026 generation; vendor sample/product claims must be separated from guaranteed system throughput |

MIPI's February 2026 announcement describes M-PHY v6.0 HS-G6 at up to 46.694 Gbit/s per lane and UniPro v3.0 support. Kioxia's July 2026 product announcement gives an approximately 10.8 GB/s effective dual-lane figure for its UFS 5.0 solution. That is a vendor product claim, not a guarantee that every UFS 5.0 host/device pair sustains 10.8 GB/s.

---

## 8. NVMe architecture: memory-resident queues over PCIe

NVMe is included because it is the key comparison for PCIe-attached SSDs and uses the DMA, PCIe and cache concepts covered in earlier lessons.

### 8.1 Host/controller architecture

~~~text
CPU / Linux block layer / blk-mq
              |
              v
NVMe host driver
  - Admin Submission Queue
  - Admin Completion Queue
  - I/O Submission Queues
  - I/O Completion Queues
              |
              +---- MMIO doorbells (PCIe BAR)
              |
              v
PCIe Root Complex / fabric
              |
              v
NVMe SSD controller
  - Queue fetch / command decode
  - DMA engine
  - Namespace / NVM command set
  - FTL / ECC / NAND channels
              |
              v
             NAND
~~~

### 8.2 NVMe queue entries

- Submission Queue Entry (SQE): 64 bytes.
- Completion Queue Entry (CQE): 16 bytes.

The host creates queue memory in system memory and tells the controller where it is. The controller accesses queues and payload buffers using DMA. Queue entries are not copied through a software-written command register one at a time.

### 8.3 Controller registers and enable sequence

The PCIe NVMe controller exposes a register interface through its PCIe BAR, typically BAR0. Important register categories include:

| Register | Purpose |
|---|---|
| CAP | Controller capabilities, including queue and doorbell properties |
| VS | Version |
| CC | Controller configuration and enable |
| CSTS | Controller status, including ready state |
| AQA | Admin queue attributes |
| ASQ | Admin Submission Queue base |
| ACQ | Admin Completion Queue base |
| Doorbell registers | SQ tail and CQ head updates |

Conceptual initialization:

1. Enumerate PCIe function and map BAR0.
2. Read CAP/VS and determine supported features, queue entry sizes and doorbell stride.
3. Allocate DMA-coherent Admin SQ and Admin CQ memory.
4. Program AQA, ASQ and ACQ.
5. Configure CC and enable the controller.
6. Poll CSTS.RDY with timeout/error handling.
7. Issue Identify Controller and Identify Namespace commands.
8. Create I/O Completion Queues and Submission Queues using Admin commands.
9. Map queues to CPU/interrupt vectors and configure MSI/MSI-X.
10. Submit normal read/write commands.

The exact controller-enable sequence and register semantics must follow the applicable NVMe Base and PCIe Transport revisions.

### 8.4 Submission and completion lifecycle

~~~text
Host software                         NVMe controller
-------------                         ---------------
Build 64-byte SQE
Write SQE into host-memory SQ
DMA/cache visibility barrier
Update SQ tail doorbell  ------------>
                                      Fetch SQE by DMA
                                      Decode command
                                      Fetch/write data by DMA
                                      Execute NVM command
                                      Write 16-byte CQE
                                      Update CQ phase/status
MSI/MSI-X or polling  <---------------
Check CQ phase tag
Read completion status/result
Advance CQ head
Write CQ head doorbell  ------------>
~~~

**Ownership rules matter.** The host must not reuse a submission entry before it is consumed according to queue semantics. The controller must not overwrite a completion entry that the host has not consumed. Phase tags distinguish new entries from stale entries after ring wraparound.

### 8.5 Read/write command fields

A typical NVM Read/Write command contains:
- Opcode.
- Command Identifier (CID).
- Namespace Identifier (NSID).
- Data pointer (PRP or SGL).
- Starting LBA (SLBA).
- Number of logical blocks (NLB).
- Command-specific control and metadata fields.

The command is a logical-block request. The SSD controller maps it to internal NAND operations. Host LBA is not a physical NAND row/page address.

### 8.6 PRP and SGL

**PRP — Physical Region Page** pointers describe page-based DMA buffers. PRP1 identifies the first data page/address; PRP2 may identify a second page or a PRP list depending on transfer size/alignment.

**SGL — Scatter Gather List** descriptors describe data segments and can represent more flexible buffer layouts when supported.

Do not assume a CPU virtual address is a DMA address. The device sees a DMA address, potentially an IOVA translated by an IOMMU.

### 8.7 NVMe transports and namespaces

NVMe is not limited to a local PCIe SSD. The NVMe Base architecture separates command semantics from transport. Common transports include:
- NVMe over PCIe.
- NVMe over RDMA.
- NVMe over TCP.

A **namespace** is a logical NVM address space exposed by a subsystem. A controller can expose one or more namespaces. A namespace is not necessarily a separate physical NAND die or chip.

As of **31 July 2026**, NVM Express lists Base Specification 2.4 and separate command-set and transport specifications. Revision 2.4 adds updates in areas including security, virtualization/migration, rate limiting and voltage monitoring; support is feature- and device-dependent.

---

## 9. Compare the command paths

| Stage | eMMC | UFS | NVMe over PCIe |
|---|---|---|---|
| Software request | MMC/block request | SCSI/block request | blk-mq/NVMe request |
| Command representation | MMC command index + argument | Command UPIU carrying CDB | 64-byte SQE |
| Submission | CMD line transaction | UTRD / UFSHCI queue | SQ memory + doorbell |
| Payload description | Host DMA/data engine | PRDT in UCD | PRP or SGL |
| Completion | Response/status/busy | Response UPIU + completion status | CQE + phase tag |
| Physical transport | Parallel CLK/CMD/DAT | UniPro over M-PHY | PCIe TLPs over SerDes |
| Typical concurrency | Legacy single task or optional CMDQ | Task tags; single-doorbell or MCQ | Multiple SQ/CQ pairs and outstanding commands |

**Do not compare only the interface bit rate.** The actual result depends on media parallelism, queue depth, command latency, flash translation, garbage collection, thermal limits, power state, data size, host software and test methodology.

---

## 10. Performance calculations

### 10.1 eMMC HS400 theoretical bus bandwidth

Assume:
- 8 data bits.
- 200 MHz clock.
- DDR transfer on both clock edges.

~~~text
Bandwidth = bus_width × clock × transfers_per_cycle / 8
          = 8 × 200,000,000 × 2 / 8
          = 400,000,000 bytes/s
          = 400 MB/s
~~~

This is a bus-level ceiling before command, CRC, turnaround, device busy time and NAND-media overhead.

### 10.2 UFS 5.0 vendor-reported dual-lane performance

Kioxia describes up to approximately **10.8 GB/s** effective read/write performance for a dual-lane UFS 5.0 solution using M-PHY 6.0 HS-G6 and UniPro 3.0. Treat it as a vendor's interface/product capability claim. Sustained application throughput depends on host support, device implementation, NAND parallelism, workload and thermal/power conditions.

### 10.3 NVMe PCIe Gen5 x4 line-coded ceiling

Assume 32 GT/s per lane and 128b/130b encoding:

~~~text
Raw transfer bits/s = 32 × 10^9 × 4
After encoding      = 128 × 10^9 × (128/130)
Bytes/s             = 128 × 10^9 × (128/130) / 8
                    ≈ 15.754 GB/s per direction
~~~

This is before TLP/DLLP, flow-control, packet, software and SSD-media overhead. It is not the same as a benchmark result.

### 10.4 IOPS and bandwidth

For 4 KiB random I/O at 1,000,000 IOPS:

~~~text
Payload bandwidth = IOPS × bytes_per_IO
                  = 1,000,000 × 4096
                  = 4,096,000,000 bytes/s
                  = 4.096 GB/s
~~~

If average end-to-end latency is 100 microseconds, Little's law gives an approximate outstanding I/O requirement:

~~~text
Average outstanding I/O = IOPS × latency_seconds
                        = 1,000,000 × 0.0001
                        = 100 I/Os
~~~

This is a queueing estimate, not a promise that a queue depth of 100 alone achieves the target. CPU, interrupt, lock, flash and tail-latency behavior all matter.

### 10.5 DMA buffer alignment and page count

For a 1 MiB transfer with 4 KiB pages:

~~~text
Pages = 1 MiB / 4 KiB = 256 pages
~~~

A PRP list must represent all pages beyond the first PRP page(s), with alignment and list chaining handled according to NVMe rules. A fragmented buffer may require SGLs if the controller supports them.

---

## 11. SoC integration dependencies

### 11.1 Addressing and DMA

- eMMC/UFS use logical block addresses for media data. Their host controllers DMA between system memory and the device data path.
- NVMe uses PCIe DMA and PRP/SGL descriptors for host memory buffers.
- The IOMMU/SMMU must map the device's DMA address space correctly.
- Check DMA mask, address width, alignment, boundary restrictions and segment limits.
- A CPU pointer is not automatically a valid DMA address.
- On non-coherent systems, clean/flush before device reads and invalidate before CPU reads device-written buffers, using the platform DMA API.
- Descriptor fields and payload buffers may require different cache-maintenance operations.

### 11.2 Memory ordering and ownership

A typical producer sequence is:

1. Fill the descriptor and payload.
2. Make them visible to the DMA agent (cache maintenance if non-coherent).
3. Apply the required DMA write barrier.
4. Ring the controller doorbell or launch the request.
5. Wait for completion.
6. Apply the required DMA read barrier and invalidate/synchronize as required.
7. Consume the completion and payload.
8. Recycle the descriptor only after ownership returns.

A missing barrier can cause rare corruption: the doorbell reaches the controller before the descriptor contents become visible.

### 11.3 Clock, reset and power

| Subsystem | Key checks |
|---|---|
| eMMC | VCC/VCCQ sequencing, CLK, RST_n, bus timing and tuning |
| UFS | Reference clock, M-PHY power, UniPro link startup, Hibern8 exit, gear/lane agreement |
| NVMe | PCIe reference clock, PERST#, link training, BAR access, controller ready, ASPM and device power states |
| DMA | AXI clock, reset release, outstanding transactions and abort/drain |
| DDR | Memory training complete, firewall/IOMMU mapping and cache visibility |
| Interrupts | Completion interrupt routing, affinity, masking and moderation |

### 11.4 Security and boot dependencies

- Boot partitions and boot configuration are part of the trusted boot chain.
- RPMB keys must be provisioned and protected; do not place key material in ordinary logs or debug output.
- Secure boot should authenticate firmware before execution; a storage interface alone does not provide secure boot.
- Rollback protection requires a trusted monotonic state and authenticated update process.
- NVMe namespaces and controller security features must be configured according to platform policy.
- Sanitization, secure erase and crypto erase semantics must be checked against the device's supported features and actual threat model.

---

## 12. Register/programming model summary

### eMMC host-side programming checklist

1. Configure pinmux and I/O voltage.
2. Enable host clock and reset.
3. Configure DMA descriptor/data path.
4. Identify device and read CID/CSD/EXT_CSD.
5. Select bus width and timing mode supported by both ends.
6. Execute tuning where required.
7. Configure block size, transfer count and DMA address.
8. Launch command and monitor response/data completion.
9. Check card status and error bits.
10. Flush device cache when the data-integrity contract requires it.

### UFS host-side programming checklist

1. Enable host controller and clocks.
2. Establish UniPro/M-PHY link using UIC operations.
3. Read descriptors, attributes and flags.
4. Configure power mode, lanes and gear.
5. Allocate UTRD/UCD/PRDT and task-management structures.
6. Program transfer-list base and enable request processing.
7. Submit UPIUs and ring the appropriate doorbell.
8. Process completion status/interrupt.
9. Handle task abort, device reset, host reset and link recovery.
10. Enter/exit low-power state using coordinated host/device transitions.

### NVMe host-side programming checklist

1. Enumerate PCIe function and enable memory-space/bus-master operation.
2. Map controller BAR and inspect CAP/VS.
3. Allocate Admin SQ/CQ DMA memory.
4. Program AQA/ASQ/ACQ.
5. Set CC.EN and wait for CSTS.RDY.
6. Issue Identify commands.
7. Create I/O CQ/SQ pairs and map interrupts.
8. Map data buffers to DMA addresses and build PRP/SGL.
9. Write SQE, order memory and ring SQ doorbell.
10. Process CQE phase/status, update CQ head and handle errors.

---

## 13. Common integration and silicon bugs

| Symptom | Likely causes | First checks |
|---|---|---|
| eMMC not identified | Power/voltage, reset, CMD pull-up/drive, clock, CMD1 timeout | Scope rails/CLK/CMD; inspect host response/error registers |
| eMMC works at low speed but fails HS200/HS400 | Tuning window, drive strength, PCB skew, voltage or strobe timing | Capture tuning result, sweep sample delay, inspect eye/margin |
| eMMC boot fails but Linux can read user area | Wrong boot partition selection, boot bus config, boot ACK, ROM timing | Read EXT_CSD boot fields; verify reset-to-boot waveform |
| eMMC data corruption after suspend | Incorrect power-off notification/cache flush, reset/clock sequence, stale DMA | Check cache state, power sequence and data comparison |
| UFS link startup timeout | Reference clock, reset timing, M-PHY power, lane wiring or UniPro configuration | Check refclk, reset, UIC result and PHY status |
| UFS works at low gear only | Signal integrity, lane margin, equalization/calibration, unsupported gear | Inspect negotiated gear/lane and PHY diagnostics |
| UFS commands time out after runtime PM | Hibern8 transition, clock gating, device/host power mismatch | Trace link state, PM callbacks and UIC errors |
| UFS MCQ-only failures | Queue mapping, head/tail, queue interrupt routing, tag/ownership bug | Compare SDB vs MCQ; inspect each SQ/CQ and ESI |
| NVMe controller never becomes ready | Admin queue address/size, DMA mapping, CC fields, reset or PCIe issue | Read CAP, CC, CSTS, AQA, ASQ, ACQ and AER |
| NVMe I/O hangs under load | Queue wrap, phase tag, doorbell, MSI-X, PRP/SGL, IOMMU or timeout | Inspect SQ/CQ memory, doorbells, interrupt vectors and DMA faults |
| Corruption only with caches enabled | Missing DMA synchronization or memory barrier | Compare coherent/non-coherent paths; audit DMA API use |
| Sequential throughput low | Link width/speed, media channels, queue depth, CPU copy, thermal limit | Separate link ceiling, device benchmark and application result |
| Random IOPS low | Queue depth, command scheduling, FTL GC, CPU/IRQ contention | Measure latency histogram, queue occupancy and CPU utilization |
| Device disappears after suspend/resume | Reset/power/clock ordering or incomplete error recovery | Trace power rails, reset, controller status and link retraining |

### Debug method: isolate the layer

Do not immediately blame NAND.

1. **Board/electrical:** rails, reference clock, reset, lane polarity, termination and SI.
2. **PHY/link:** tuning, link startup, negotiated rate, CRC/gear/lane status.
3. **Host controller:** register programming, descriptor base, doorbells and interrupt state.
4. **DMA/memory:** IOMMU mapping, cache maintenance, barriers, alignment and descriptor lifetime.
5. **Protocol:** command fields, response status, task tag, queue phase and timeout rules.
6. **Media/device firmware:** background operations, wear, bad blocks, ECC correction, thermal throttling and device health.
7. **Software/block layer:** request merging, queue depth, scheduler, filesystem and power management.

---

## 14. Pre-silicon verification plan

### 14.1 Common storage-controller tests

- Reset sequencing and register reset values.
- Invalid command, timeout and CRC/error injection.
- Descriptor alignment, address-width and boundary cases.
- DMA read/write data integrity with randomized addresses and lengths.
- IOMMU translation and permission faults.
- Cache-coherency and memory-ordering tests.
- Interrupt masking, coalescing, lost/duplicate interrupt checks.
- Queue wraparound, full/empty and concurrent producer/consumer stress.
- Power-down during idle, busy and error recovery.
- Clock gating and reset during outstanding transactions.
- Backpressure and long-latency response handling.
- Recovery after controller/device reset.

### 14.2 Protocol-specific scenarios

**eMMC**
- CMD1 negotiation timeout and retry.
- CMD6 switch success/failure and host/card timing synchronization.
- CMD17/CMD18/CMD24/CMD25 data integrity.
- CMD23 block-count and CMD12 stop behavior.
- HS200 tuning sweep and HS400 transition.
- CMDQ task issue, completion, abort and recovery.
- Boot partition selection and write protection.
- RPMB authentication, nonce, counter and replay rejection.

**UFS**
- Link startup and UIC command errors.
- Query descriptor/attribute/flag access.
- UPIU request/response and task-tag matching.
- PRDT scatter-gather boundary conditions.
- Single-doorbell list full/empty behavior.
- MCQ multiple queue concurrency, wraparound and interrupt routing.
- Task management abort/reset and fatal error recovery.
- Hibern8 entry/exit and runtime PM.
- Gear/lane negotiation and PHY error injection.

**NVMe**
- Controller enable/disable and reset.
- Admin command Identify and queue creation.
- SQ/CQ wraparound and phase-tag rollover.
- Multiple queues and CPU/IRQ affinity.
- PRP1/PRP2 boundary and PRP-list chaining.
- SGL segment/list handling when supported.
- Out-of-order command completion.
- Namespace capacity and invalid LBA.
- Abort, timeout, reset and AER handling.
- MSI-X and polling completion paths.

### 14.3 Example SystemVerilog assertions

These are conceptual property templates. Adapt signal names, reset semantics and sampling clocks to the actual design.

~~~systemverilog
// A submitted descriptor must remain stable while valid
// and the consumer has not accepted it.
property p_desc_stable_until_accept;
  @(posedge clk) disable iff (!rst_n)
    desc_valid && !desc_ready |=> $stable(desc_payload);
endproperty
assert property (p_desc_stable_until_accept);

// A completion must refer to a request that is outstanding.
// outstanding[tag] is a verification scoreboard abstraction.
property p_completion_has_owner;
  @(posedge clk) disable iff (!rst_n)
    cpl_valid |-> outstanding[cpl_tag];
endproperty
assert property (p_completion_has_owner);

// A doorbell must not be issued before descriptor publication.
// publish_seen is set by the testbench/verification monitor.
property p_doorbell_after_publish;
  @(posedge clk) disable iff (!rst_n)
    doorbell_write |-> publish_seen;
endproperty
assert property (p_doorbell_after_publish);
~~~

For a real design, also prove that every accepted request eventually completes or reports a defined error within the permitted timeout/recovery model.

---

## 15. Post-silicon bring-up and characterization

### Phase A — before protocol traffic

- Verify VCC/VCCQ or UFS rails and sequencing.
- Verify reset and reference clock at the package/board.
- Confirm pinmux/strap state and boot ROM configuration.
- Check controller clock/reset status.
- Verify DDR and IOMMU are ready for DMA.

### Phase B — first device discovery

- eMMC: inspect CMD/CLK response, CID/CSD/EXT_CSD and card status.
- UFS: inspect controller ready, UIC/link startup, device descriptor and negotiated gear/lanes.
- NVMe: inspect PCIe enumeration, BAR, CAP/VS, CC/CSTS and Admin queue.

### Phase C — controlled I/O

1. Read a known test region.
2. Write a disposable test region.
3. Read back and compare.
4. Test aligned and unaligned buffers where supported.
5. Increase block size and queue depth gradually.
6. Test random and sequential workloads separately.
7. Repeat across warm reset, cold boot and runtime suspend/resume.

### Phase D — performance characterization

Record:
- Sequential read/write bandwidth.
- Random read/write IOPS at multiple block sizes.
- Average, p95, p99 and p99.9 latency.
- Queue depth and outstanding command count.
- CPU utilization and interrupt rate.
- DMA/DDR bandwidth and contention.
- Device/controller temperature and throttling.
- Power in idle, active and low-power states.
- Error counters, retries, ECC corrections and reset events where exposed.

### Useful Linux tools

~~~sh
# eMMC identity / EXT_CSD (requires mmc-utils and suitable permissions)
mmc extcsd read /dev/mmcblk0

# eMMC block devices and boot partitions
lsblk -o NAME,SIZE,RO,TYPE,MOUNTPOINTS
cat /sys/block/mmcblk0boot0/force_ro

# UFS controller and device visibility
dmesg | grep -iE 'ufs|ufshcd|scsi'
ls /sys/bus/platform/drivers/ufshcd/ 2>/dev/null

# NVMe discovery and health
nvme list
nvme id-ctrl /dev/nvme0
nvme id-ns /dev/nvme0n1
nvme smart-log /dev/nvme0

# Block performance (choose a disposable test file/device carefully)
fio --name=seqread --filename=/path/to/testfile --rw=read \
    --bs=1M --iodepth=16 --ioengine=libaio --direct=1 \
    --size=1G --runtime=30 --time_based
~~~

**Safety:** Never run destructive write/format/sanitize tests against a production root device or irreplaceable data. Use a dedicated test partition, file or sacrificial device. Do not change eMMC boot partition protection or RPMB provisioning casually.

---

## 16. Six hands-on labs

### Lab 1 — eMMC command and EXT_CSD decoder

Input: a captured CMD/response trace and a 512-byte EXT_CSD dump.

Tasks:
- Decode CMD1 readiness and OCR.
- Identify CID/CSD/EXT_CSD transactions.
- Extract CARD_TYPE, BUS_WIDTH, HS_TIMING, PARTITION_CONFIG and SEC_COUNT.
- Explain the difference between card capability and the mode actually negotiated by the host.

Deliverable: a Python decoder that prints field name, raw value, decoded meaning and source revision.

### Lab 2 — eMMC bandwidth and tuning experiment

- Calculate HS400 bus ceiling.
- Measure sequential and random read/write.
- Sweep host sampling delay/tuning taps.
- Plot pass/fail window and select a center point.
- Repeat at voltage and temperature corners if the board and lab setup permit.

Deliverable: tuning-window plot and characterization report.

### Lab 3 — UFS UPIU/descriptor walkthrough

- Decode a command UPIU, response UPIU and data UPIU.
- Trace task tag from request to completion.
- Follow UTRD → UCD → PRDT.
- Explain how the controller obtains payload addresses.

Deliverable: descriptor and UPIU sequence diagram.

### Lab 4 — UFS MCQ queue simulator

Implement a software ring simulator with:
- Two or more SQ/CQ pairs.
- Producer/consumer pointers.
- Wraparound.
- Tag allocation and completion.
- Interrupt or polling completion.
- Queue-full and queue-empty handling.

Deliverable: tests that prove no descriptor is overwritten before ownership returns.

### Lab 5 — NVMe SQ/CQ and PRP simulator

- Implement 64-byte SQE and 16-byte CQE data structures.
- Simulate phase-tag wraparound.
- Build PRP1/PRP2 and PRP-list descriptions for a fragmented transfer.
- Simulate out-of-order completions.

Deliverable: C or Python simulator with unit tests.

### Lab 6 — DMA coherency and failure injection

- Create a descriptor in cacheable memory.
- Demonstrate stale data when cache synchronization is intentionally omitted in a non-coherent model.
- Add DMA map/sync and memory barriers.
- Inject invalid IOVA, alignment error and timeout.
- Verify that the driver recovers without reusing an owned descriptor.

Deliverable: failure-injection matrix and corrected DMA sequence.

---

## 17. Interview questions

1. Why can raw NAND not be treated like SRAM?
2. What is the difference between a NAND page and erase block?
3. What work is performed by an FTL?
4. What is the difference between eMMC and raw NAND?
5. Why is eMMC usually half-duplex while UFS is full-duplex?
6. What is EXT_CSD and why is it important during bring-up?
7. What is the purpose of eMMC HS200 tuning?
8. Why does HS400 use a data strobe?
9. What are eMMC boot0 and boot1?
10. What security property does RPMB provide, and what does it not provide?
11. What is eMMC CMDQ and why is host CQE support required?
12. What is the relationship between UFS, UniPro and M-PHY?
13. What is a UPIU?
14. What are UTRD, UCD and PRDT?
15. What is the difference between UFS single-doorbell and MCQ?
16. What is Hibern8 and what can go wrong when exiting it?
17. Why does UFS use a SCSI command model?
18. Why does NVMe use memory-resident submission and completion queues?
19. What is the difference between an NVMe namespace and a physical NAND die?
20. Explain PRP1, PRP2 and SGL.
21. Why must software use DMA addresses rather than CPU virtual addresses?
22. What memory barriers are needed before ringing a storage-controller doorbell?
23. How do you debug a device that enumerates but fails under sustained DMA?
24. Why can random 4 KiB IOPS be low even when sequential bandwidth is high?
25. How would you distinguish a PHY/link problem from an FTL/firmware latency problem?

---

## 18. Design review checklist

### Architecture
- [ ] Storage type chosen for cost, power, throughput, endurance and boot requirements.
- [ ] Host controller and device generations are compatible.
- [ ] Required lane count, bus width and speed modes are supported.
- [ ] Boot, user, GP and RPMB areas are planned.

### Electrical / PHY
- [ ] Power rails and sequencing reviewed.
- [ ] Reference clock and reset timing reviewed.
- [ ] eMMC bus loading/length or UFS/PCIe differential routing reviewed.
- [ ] Voltage, termination, impedance and SI constraints checked.
- [ ] Tuning/equalization and test access planned.

### DMA / interconnect
- [ ] DMA mask and IOMMU mappings correct.
- [ ] Descriptor alignment and boundary constraints satisfied.
- [ ] Cache maintenance and barriers documented.
- [ ] Outstanding transaction and queue-depth limits sized.
- [ ] DDR/NoC QoS and contention analyzed.

### Software / security
- [ ] Boot firmware and OS use compatible device configuration.
- [ ] Linux driver and device-tree/ACPI integration reviewed.
- [ ] RPMB key provisioning and rollback policy documented.
- [ ] Firmware update and power-fail recovery tested.
- [ ] Destructive test safeguards in place.

### Validation
- [ ] Cold/warm boot, suspend/resume and reset tests pass.
- [ ] Sequential and random workloads measured.
- [ ] Tail latency and thermal throttling characterized.
- [ ] Error injection and recovery verified.
- [ ] Multiple vendors/device revisions tested where possible.

---

## 19. Authoritative references and implementation examples

### Normative standards / standards organizations

1. [JEDEC standards portal](https://www.jedec.org/standards-documents) — JESD84 eMMC, JESD220 UFS and JESD223 UFSHCI. Obtain the applicable revision for sign-off.
2. [MIPI M-PHY specification overview](https://www.mipi.org/specifications/m-phy) — current M-PHY version and link capabilities.
3. [MIPI UniPro specification overview](https://www.mipi.org/specifications/unipro-specifications) — UFS link/transport foundation.
4. [NVM Express Base Specification](https://nvmexpress.org/specification/nvm-express-base-specification/) — current NVMe Base and revision set.
5. [NVM Express revision changes](https://nvmexpress.org/specification/nvm-express-revision-changes/) — revision-by-revision feature changes.

### Linux implementation documentation

6. [Linux MMC device partitions](https://docs.kernel.org/next/driver-api/mmc/mmc-dev-parts.html) — boot partition exposure and write-protection behavior.
7. [Linux MMC core source](https://github.com/torvalds/linux/blob/master/drivers/mmc/core/mmc.c) — initialization, EXT_CSD decoding and timing-mode selection.
8. [Linux MMC definitions](https://github.com/torvalds/linux/blob/master/include/linux/mmc/mmc.h) — command and EXT_CSD definitions.
9. [Linux UFS documentation](https://docs.kernel.org/scsi/ufs.html) — UFSHCD, UPIU, error handling and QEMU testing.
10. [Linux NVMe PCI driver](https://github.com/torvalds/linux/blob/master/drivers/nvme/host/pci.c) — SQ/CQ, PRP/SGL and DMA implementation examples.

### Dated history and ecosystem evidence

11. [Kioxia NAND technology history](https://www.kioxia.com/en-jp/rd/technology/history.html) — 1987 invention and 1991 commercialization milestones.
12. [JEDEC UFS publication announcement, 24 February 2011](https://www.prnewswire.com/news-releases/jedec-announces-publication-of-universal-flash-storage-ufs-standard-116807933.html).
13. [Toshiba eMMC 5.1 announcement, 24 March 2015](https://apac.kioxia.com/en-apac/business/news/2015/20150324-1.html).
14. [MIPI UniPro v3.0 and M-PHY v6.0 announcement, 24 February 2026](https://www.mipi.org/press-releases/mipi-releases-unipro-v3-and-mphy-v6-accelerating-jedec-ufs-performance-for-edge-ai-mobile-pc-automotive).
15. [Kioxia UFS 5.0 commercial-sample announcement, 29 July 2026](https://www.kioxia.com/en-us/business/news/2026/20260729-1.html).
16. [NVM Express specifications, current as of 31 July 2026](https://nvmexpress.org/specification/nvm-express-base-specification/).

---

## 20. Session 26 takeaway

- **eMMC:** simple, managed embedded flash over a parallel MMC bus; good fit for cost-sensitive systems and straightforward boot/storage needs.
- **UFS:** high-performance, full-duplex embedded storage built on UFS protocol, UniPro and M-PHY; designed for higher concurrency and bandwidth.
- **NVMe:** queue-oriented NVM command interface, commonly transported over PCIe; designed for scalable low-latency SSD I/O.

The storage IP is not just a bus controller. It is a coordinated system involving protocol state machines, DMA ownership, memory ordering, cache coherency, PHY/link training, flash translation, power management, firmware, block software and secure boot/update policy.

**Next lesson:** Session 27 — I²S / TDM Audio Interfaces: framing, BCLK/LRCLK, slots, sample packing, clock-master/slave operation, DMA and silicon-level audio validation.
