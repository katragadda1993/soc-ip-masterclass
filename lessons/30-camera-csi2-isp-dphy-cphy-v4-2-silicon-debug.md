# Lesson 30 — Camera Subsystem Architecture: MIPI CSI-2, D-PHY/C-PHY, ISP, DMA and Silicon Debug

**Curriculum:** SoC IP Masterclass, Session 30 of 38  
**Duration:** 60 minutes  
**Perspective:** protocol, RTL integration, Linux camera pipeline, pre-silicon verification and post-silicon characterization  
**Prerequisites:** SoC interconnect, DMA, I²C/I3C, clock/reset/power, DDR, display pipeline

> **Specification boundary.** MIPI CSI-2 and MIPI PHY specifications are normative but member-controlled. This lesson describes publicly documented architecture and common implementation patterns; it does not reproduce proprietary tables or imply that every receiver supports every optional feature. Linux V4L2 behavior is a software-framework contract. Sensor registers, ISP algorithms and receiver register maps are implementation-specific.

## 60-minute plan

| Time | Topic |
|---:|---|
| 0–5 min | Why camera interfaces evolved; sensor-to-SoC architecture |
| 5–15 min | CSI-2 packet format, data types, virtual channels, ECC/CRC |
| 15–25 min | D-PHY/C-PHY, lanes, clocking, link-rate calculation |
| 25–35 min | Receiver, unpacker, ISP and memory datapath |
| 35–43 min | Sensor control, V4L2/media graph, clocks and power |
| 43–52 min | Bandwidth, buffering, synchronization and failure analysis |
| 52–60 min | Verification, bring-up, labs and interview questions |

## 1. Why a camera subsystem exists

A camera subsystem is not just a serial receiver. It must coordinate a sensor that exposes pixel samples over a high-speed link, a control path that programs sensor modes, a receiver/PHY that recovers the serial stream, image-processing stages, and a memory/compute fabric that moves frames to software or accelerators.

Typical use cases include mobile photography, video conferencing, machine vision, robotics, medical imaging, automotive ADAS and multi-camera surround-view systems.

### 1.1 Historical and design-rationale timeline

- **Before high-speed serial camera links:** parallel pixel buses (for example, sensor-specific parallel outputs) were common. They can be simple to probe but consume many pins and create board-routing and EMI pressure as pixel rates and sensor counts rise.
- **2005 — MIPI CSI-2 introduced:** MIPI describes CSI-2 as a high-performance, low-power, low-EMI image transport from image sensors to application processors. A packetized serial interface reduces pin count and allows lane scaling.
- **2010s — resolution and camera count increase:** higher-resolution sensors, higher frame rates, multiple cameras and mobile power constraints drove evolution in packet transport and PHY rates.
- **2019 — CSI-2 v3.0:** MIPI announced features including Unified Serial Link (USL), supporting more integrated sensor-module connections and system-level use cases.
- **2021 — CSI-2 v4.0:** publicly announced features included Always-On Sentinel Conduit (AOSC), Multi-Pixel Compression (MPC), RAW28 and I3C-based low-power image transfer options.
- **April 2024 — CSI-2 v4.1:** aligned with newer C-PHY capabilities and low-energy use cases.
- **December 2025 — CSI-2 v4.2:** MIPI's public page records adoption on 15 December 2025, including clarifications to MPC pseudo-code, D-PHY ECM support and event-based vision sensor protocol support.

**Documented facts:** dates and feature descriptions above are from MIPI public pages and version history.  
**Engineering interpretation:** serial lane scaling, packet framing and separate sensor-control paths are useful because they decouple image payload transport from sensor configuration. This is an architectural explanation, not a claim about confidential committee discussions.

### 1.2 Why CSI-2 is packetized

A packet protocol can identify what a payload represents (RAW pixel data, embedded data, metadata, etc.), associate traffic with a virtual channel, and delimit frame boundaries. The receiver can parse packets independently of the ISP algorithm that later interprets the pixels.

CSI-2 is a transport protocol; it does not define the complete image-quality pipeline or guarantee a particular ISP output.

## 2. End-to-end SoC architecture

```mermaid
flowchart LR
  subgraph Sensor_Module
    S[Image Sensor]
    L[Lens / CFA]
    CCI[CCI: I2C or supported I3C]
    L --> S
  end
  S -->|CSI-2 packets| PHY[D-PHY or C-PHY]
  PHY --> RX[PHY receiver / lane aligner]
  RX --> PARSE[CSI-2 packet parser]
  PARSE --> UNPACK[Pixel unpacker / format converter]
  UNPACK --> ISP[ISP pipeline]
  ISP --> DMA[Write DMA]
  DMA --> NOC[AXI / NoC]
  NOC --> DDR[DDR / LPDDR]
  DDR --> CPU[CPU / GPU / NPU / application]
  CPU -->|sensor controls| CCI
  CCI --> S
```

Major blocks:

1. **Sensor module:** image sensor, lens, optional actuator/EEPROM, clock and power rails.
2. **CCI control path:** I²C or supported I3C control interface for sensor registers; separate from the CSI-2 image data path.
3. **PHY receiver:** analog front end, termination, clock/data recovery or forwarded-clock handling as applicable, lane state detection and lane alignment.
4. **CSI-2 host controller:** packet header parsing, virtual-channel/data-type filtering, ECC checking, payload counting and CRC checking.
5. **Pixel unpacker:** converts packed transport words into internal pixels/AXI-stream beats.
6. **ISP:** optional pipeline such as black-level correction, lens-shading correction, defect-pixel correction, demosaic, denoise, color correction, gamma/tone mapping and statistics.
7. **DMA and memory fabric:** line/frame buffers, AXI/NoC, IOMMU, DDR and cache-coherency contract.
8. **Software:** sensor subdevice, CSI receiver, ISP, video node, media graph and userspace pipeline.

## 3. CSI-2 protocol concepts

### 3.1 Data lanes and packet boundaries

A CSI-2 link typically uses one clock lane plus one or more data lanes with D-PHY, or a number of three-wire trios with C-PHY. The exact maximum lane count and supported rates depend on the CSI-2 revision, PHY revision, implementation and board channel.

At the protocol level, CSI-2 transports short packets and long packets.

### 3.2 Short packet

A short packet is a 4-byte packet header with no payload. Common short-packet data types include:

- Frame Start (FS)
- Frame End (FE)
- Line Start (LS), where supported
- Line End (LE), where supported

The 16-bit short-packet data field is commonly used for frame/line number or data-type-specific short-packet information.

### 3.3 Long packet

A long packet consists of a 4-byte header, payload and a 2-byte packet footer containing the payload CRC.

Conceptual header fields:

| Field | Width | Purpose |
|---|---:|---|
| Data Identifier | 8 bits | Virtual Channel and Data Type |
| Word Count | 16 bits | Payload byte count |
| Header ECC | 8 bits | Header error detection/correction mechanism |

The Data Identifier contains a virtual-channel field and a data-type field. The exact field interpretation and supported VC count depend on the CSI-2 revision and PHY mapping. Do not hard-code a maximum VC count from an older implementation into a newer protocol assumption.

### 3.4 Data types

Common pixel data types include RAW6/7/8/10/12/14/16, RGB formats and YUV formats. Newer revisions add additional pixel depths and features. Embedded-data and user-defined data types may carry sensor metadata.

A receiver must use the negotiated/configured format and packet data type consistently. A RAW10 sensor mode does not mean the receiver may assume each pixel occupies a 16-bit word on the wire.

### 3.5 ECC and CRC

- **Header ECC:** protects the packet header; CSI-2 defines a header error-control mechanism.
- **Payload CRC:** detects corruption in the long-packet payload.
- **PHY-level errors:** lane synchronization, SoT/SoT-sync and electrical errors are distinct from packet CRC errors.

Debug distinction:
- ECC errors concentrated at the header may indicate lane alignment, signal integrity or parser/PHY issues.
- CRC errors with otherwise valid headers may indicate payload corruption, lane skew, SI, clocking or receiver sampling margin.
- A valid transport with incorrect colors often points later in the pipeline: Bayer order, unpacking, stride, format negotiation or ISP configuration.

## 4. D-PHY versus C-PHY

### 4.1 D-PHY concept

D-PHY uses a clock lane and one or more differential data lanes. It supports low-power and high-speed signaling states. In forwarded-clock operation, the clock lane accompanies data lanes. Newer D-PHY versions also define embedded-clock-related capability; support must be checked against the selected CSI-2/PHY revision and IP.

Common integration signals at the digital PHY interface may include:
- byte/word clock or PHY clock,
- per-lane data valid,
- per-lane data buses,
- lane stop-state indications,
- ULPS indications,
- escape/control signaling,
- reset and test controls.

Names and widths are PHY-IP interface specific; do not assume one vendor's PPI signal naming is universal.

### 4.2 C-PHY concept

C-PHY uses three-wire trios and three-phase symbol encoding with embedded clock. It trades a different signaling/coding implementation for high data efficiency per physical wire and low EMI. C-PHY symbol rate is not interchangeable with D-PHY bit rate.

MIPI's public C-PHY page lists v3.1 (December 2025). It describes 6-wirestate and 18-wirestate coding modes; 18-wirestate mode transports 32 bits over nine symbols. A C-PHY trio is not simply three independent D-PHY data lanes.

### 4.3 Selection trade-offs

| Consideration | D-PHY | C-PHY |
|---|---|---|
| Physical grouping | Differential clock/data lanes | Three-wire trios |
| Clocking | Forwarded clock in common mode; newer options vary | Embedded clock |
| Receiver design | Differential receivers and clock/data lane logic | Multi-phase symbol decoder |
| Board/IP ecosystem | Very broad deployed ecosystem | Attractive efficiency/EMI trade-offs |
| Rate arithmetic | Lane bit rate × lane count | Symbol rate × coding efficiency × trios |
| Debug | Clock lane, data lane, LP/HS transitions | Trio state transitions, symbol decode and calibration |

Use the PHY and CSI-2 versions actually implemented by both endpoints. A sensor advertising a newer mode does not make an older receiver compatible.

## 5. Sensor configuration and bring-up sequence

A common sensor startup flow (implementation-specific; verify the sensor datasheet):

1. Enable required power rails in specified order.
2. Enable reference clock (often called XVCLK/MCLK).
3. Assert/deassert reset and power-down pins with required delays.
4. Identify sensor over CCI (I²C/I3C).
5. Read chip ID and revision.
6. Program PLL, analog settings, crop/window, binning, exposure defaults and output format.
7. Configure lane count and link frequency.
8. Configure receiver PHY and CSI-2 host for matching lane mapping, data type, VC and link rate.
9. Configure ISP input format, Bayer phase, crop and output format.
10. Allocate/queue DMA buffers.
11. Start receiver and downstream pipeline in the platform-defined safe order.
12. Start sensor streaming.
13. Verify FS/FE, packet counters, frame sequence, DMA completion and image content.

Do not treat this sequence as a universal register recipe. Some platforms require receiver readiness before sensor streaming; some drivers use framework-managed stream ordering.

## 6. Register programming model

There is no universal CSI-2 host-controller register map. A typical implementation has register groups like these:

| Register group | Typical purpose |
|---|---|
| PHY control | lane count, settle timing, reset, stop-state |
| PHY status | lane stop state, ULPS, errors |
| Host control | enable, reset, timeout |
| VC/data-type filter | select accepted packet streams |
| Packet monitor | FS/FE, word count, ECC and CRC counters |
| Error status | W1C error bits, interrupt status |
| Unpacker | pixel format, packing mode, alignment |
| ISP | per-stage enable, coefficients, crop and statistics |
| DMA | base address, stride, height, format, start |
| Interrupt | frame end, overflow, error, DMA completion |

Safe programming principles:
- Respect reset/clock prerequisites before accessing registers.
- Program PHY timing from the actual PHY reference clock and IP integration guide.
- Program sensor output mode and receiver data type/word count consistently.
- Clear sticky status using the documented W1C semantics.
- Program DMA buffers and IOMMU mappings before enabling writes.
- Start/stop streaming with frame-boundary semantics where supported.
- Never invent register offsets or reset values; use the exact SoC TRM and IP integration manual.

## 7. ISP pipeline

A representative Bayer ISP may contain:

1. **Black-level correction (BLC):** subtract sensor black offset.
2. **Defect-pixel correction (DPC):** identify and replace defective photosites.
3. **Lens-shading correction (LSC):** compensate spatial illumination/color falloff.
4. **Demosaic:** reconstruct missing color components from CFA samples.
5. **Denoise:** spatial/temporal filtering.
6. **White balance:** channel gain.
7. **Color correction matrix (CCM):** transform sensor color space.
8. **Gamma/tone mapping:** map dynamic range to output encoding.
9. **Sharpening and scaling:** application-dependent output processing.
10. **Statistics:** histogram, AE/AWB/AF statistics and other feedback to 3A algorithms.

Not every ISP uses this exact ordering. Some stages are fused, moved before/after demosaic, or split into hardware/software blocks. The pipeline is a documented implementation pattern, not a CSI-2 requirement.

### Bayer order matters

A 2×2 Bayer tile may be RGGB, GRBG, GBRG or BGGR. Crop offsets, horizontal/vertical flips and sensor mode can change the effective Bayer phase. A correct RAW10 stream interpreted as the wrong Bayer order produces color artifacts even if the PHY and packet parser are perfect.

## 8. Bandwidth and lane-rate calculations

### 8.1 Single-camera example

Assume:
- 3840 × 2160 active pixels,
- 30 frames/s,
- RAW10,
- one stream,
- ignore embedded metadata and packet overhead initially.

Pixel rate:

[
3840 	imes 2160 	imes 30 = 248{,}832{,}000 	ext{pixels/s}
]

Payload bit rate:

[
248.832 	ext{Mpixel/s} 	imes 10
= 2.48832 	ext{Gbit/s}
]

For four D-PHY data lanes, ideal payload rate per lane:

[
2.48832/4 = 622.08 	ext{Mbit/s/lane}
]

This is a lower bound. Add packet overhead, embedded data, blanking behavior where transmitted, PHY margin, implementation constraints and any protocol-specific encoding/efficiency effects. Do not choose a PHY rate exactly at the ideal payload floor.

### 8.2 RAW12 example

Same resolution and frame rate:

[
248.832 	ext{Mpixel/s} 	imes 12
= 2.985984 	ext{Gbit/s}
]

Four-lane ideal payload rate is 746.496 Mbit/s per lane.

### 8.3 Frame-buffer bandwidth

If the receiver writes each RAW10 pixel into a 16-bit memory container:

[
248.832 	ext{Mpixel/s} 	imes 2 	ext{bytes}
= 497.664 	ext{MB/s}
]

This differs from packed RAW10 storage (1.25 bytes/pixel). The memory bandwidth depends on the unpacker and storage format, not merely the sensor's wire encoding.

For two such cameras, raw write traffic is approximately 995.328 MB/s before stride padding, metadata, ISP intermediate buffers, reads and other agents.

### 8.4 Multi-camera budget

A useful system budget must include:
- sensor wire payload,
- receiver unpacking expansion,
- ISP read/write passes,
- frame-buffer format,
- line/frame buffer reuse,
- CPU/GPU/NPU consumers,
- DDR refresh and arbitration loss,
- AXI burst efficiency,
- IOMMU/cache behavior.

A 128-bit AXI interface at 400 MHz has theoretical peak:

[
16 	ext{bytes} 	imes 400 	ext{MHz} = 6.4 	ext{GB/s}
]

At an assumed 75% sustained efficiency, usable bandwidth is 4.8 GB/s. This is an assumption for budgeting, not a guaranteed efficiency.

## 9. Buffering, line timing and backpressure

Camera sensors generally cannot be stalled arbitrarily while emitting a frame. The CSI receiver must absorb the incoming stream and downstream processing must sustain average and burst rates.

Important buffers:
- PHY/packet elastic buffers,
- pixel unpacker FIFO,
- ISP line buffers,
- DMA write FIFO,
- DDR frame buffers.

A FIFO-depth estimate for a service interruption:

[
D_{	ext{bytes}} ge R_{	ext{incoming}} 	imes T_{	ext{service-gap}}
]

Example: at 500 MB/s input and 8 µs worst-case service gap:

[
D ge 500 	imes 10^6 	imes 8 	imes 10^{-6}
= 4000 	ext{bytes}
]

Add margin for arbitration uncertainty, clock-domain crossing, burst granularity and implementation-specific occupancy thresholds. If no backpressure reaches the sensor, overflow is a frame-integrity failure, not merely a throughput dip.

## 10. Multi-camera synchronization

Multiple sensors may use:
- shared external trigger,
- FSIN/trigger input,
- common reference clock,
- synchronized start commands,
- timestamps and frame counters.

A common reference clock alone does not guarantee exposure alignment. Exposure start, rolling-shutter readout, trigger latency, sensor PLL phase and transport latency all matter.

Validation should compare:
- trigger edge at each sensor,
- exposure/frame-start behavior,
- CSI-2 FS packet arrival,
- receiver timestamps,
- DMA completion timestamps,
- frame sequence and dropped-frame counters.

For stereo/depth/ADAS, characterize skew over reset cycles, temperature, voltage and sensor mode changes.

## 11. Linux camera software architecture

Linux commonly represents a camera pipeline as a media graph:
- sensor subdevice,
- CSI-2 receiver subdevice,
- ISP subdevice(s),
- video capture node,
- links/pads and formats.

Key concepts:
- **V4L2 subdevice:** sensor/receiver/ISP block configuration.
- **Media controller:** graph topology and link management.
- **Pad formats:** media-bus code, dimensions and field.
- **Controls:** exposure, gain, blanking, test pattern, link frequency, pixel rate.
- **Video node:** userspace buffer queue and streaming interface.
- **Request API:** coordinated per-frame controls where supported.
- **DMA-BUF:** sharing frame buffers across devices without unnecessary copies.

Sensor driver responsibilities typically include power, clock, reset, CCI register access, supported modes, controls, frame format and stream on/off. Receiver driver responsibilities include PHY/host configuration, lane mapping, virtual channel/data type, error IRQs and downstream routing.

### 11.1 Link-frequency relationship

For common D-PHY DDR operation, Linux documentation describes the relationship:

[
pixel_rate = rac{link_freq 	imes 2 	imes lanes}{bits_per_sample}
]

This is a framework-level calculation convention for the relevant sensor/receiver mode. Confirm whether a particular driver uses link frequency, lane bit rate or another derived clock, and account for format packing and platform-specific constraints.

## 12. Clock, reset and power integration

Clock domains may include:
- sensor reference clock,
- PHY byte/word clock,
- CSI host clock,
- ISP core clock,
- AXI/NoC clock,
- DDR clock,
- CCI clock.

Use explicit CDC handling for status/interrupts and asynchronous FIFOs for streaming data where clocks differ. Reset release must be synchronized in each destination domain.

Power sequencing commonly includes sensor analog/digital/I/O rails, reference clock, reset, PHY analog rails and ISP/receiver domains. The exact order and delays are sensor/module specific.

Low-power states may include sensor standby, PHY LP/ULPS-related states, clock gating and ISP power gating. Ensure wake/stream-on ordering is validated across repeated suspend/resume and runtime-PM transitions.

## 13. Common design and integration bugs

| Symptom | Likely causes | First evidence |
|---|---|---|
| No packets | sensor not streaming, reset/clock/power, lane map | sensor status, PHY stop-state, CCI readback |
| PHY never leaves stop state | wrong lane count, sensor not driving, clock issue | PHY lane status, scope |
| SoT/sync errors | settle timing, SI, polarity/lane mapping | PHY error counters, eye/scope |
| ECC errors | header corruption, lane alignment | header ECC counter, lane deskew |
| CRC errors | payload corruption, SI, timing margin | CRC counter, temperature/rate sweep |
| FS but no FE | truncated frame, sensor mode/word count mismatch | packet trace, timeout counters |
| Correct packets, wrong colors | Bayer phase, RAW unpacking, stride | raw dump and known test pattern |
| Green/purple image | wrong Bayer order or bit alignment | RAW pixel decoder |
| Frame drops | DMA starvation, FIFO overflow, IRQ/queue bug | FIFO high-water, DMA status |
| Corrupt rows | stride, line length, burst boundary or buffer reuse | memory dump, IOVA and descriptor |
| Two cameras drift | trigger skew, independent clocks, frame-sync logic | timestamps and trigger scope |
| Works cold, fails hot | PHY margin, PLL/termination, sensor timing | thermal sweep, error counters |

## 14. Pre-silicon verification plan

### 14.1 CSI-2 receiver tests

- Valid short packets FS/FE/LS/LE.
- Valid long packets for supported data types.
- Variable word counts and line lengths.
- Multiple virtual channels and interleaving where supported.
- Header ECC correctable/error cases.
- Payload CRC pass/fail.
- SoT/synchronization and lane deskew corner cases.
- Lane swap/polarity configuration if supported.
- Missing FS/FE, truncated packet and timeout.
- Unsupported data type and malformed word count.
- Reset during idle and during streaming.
- Clock-stop/LP transitions and resume.

### 14.2 ISP and DMA tests

- RAW8/10/12/14 unpacking against a software golden model.
- Bayer phase and crop/flip transformations.
- Line/frame boundary and stride/padding.
- Saturation, black-level and coefficient corner cases.
- FIFO almost-full/overflow.
- AXI backpressure and long DDR service gaps.
- IOMMU unmapped/protected address.
- DMA abort, reset and buffer ownership.
- Multi-camera arbitration and frame association.

### 14.3 Assertions and coverage ideas

Conceptual SVA examples (adapt signal names to the RTL):

```systemverilog
// A frame-end must not be accepted before a frame-start
property fe_requires_fs;
  @(posedge pixel_clk) disable iff (!rst_n)
    frame_end |-> frame_active;
endproperty
assert property (fe_requires_fs);

// DMA must not write when no buffer is armed
property dma_requires_buffer;
  @(posedge axi_clk) disable iff (!rst_n)
    dma_write_valid |-> buffer_owned_by_hw;
endproperty
assert property (dma_requires_buffer);

// FIFO overflow is never silently ignored
assert property (@(posedge pixel_clk) disable iff (!rst_n)
  fifo_overflow |-> error_status_set);
```

Coverage crosses should include data type × VC × lane count × word count boundary × error type × reset/stream state. Add functional coverage for all supported Bayer orders and output formats.

## 15. Post-silicon bring-up sequence

1. Validate rails, reference clock, reset polarity and sensor power-down pins.
2. Read sensor ID through CCI; verify register writes/readback.
3. Configure sensor test pattern before using a real optical scene.
4. Check PHY lane stop-state and clock/lane activity.
5. Configure receiver lane count, settle timing, polarity and VC/data-type filters.
6. Confirm packet counters: FS, FE, word count, ECC and CRC.
7. Capture raw/unprocessed pixels if hardware permits.
8. Validate unpacking and Bayer order with a known pattern.
9. Enable ISP stages one by one; compare intermediate outputs.
10. Enable DMA and verify IOVA, stride, buffer size, cache ownership and frame sequence.
11. Run sustained streaming and monitor FIFO/AXI/DDR performance.
12. Repeat across lane rates, resolutions, frame rates, voltage and temperature.
13. For multi-camera systems, measure trigger-to-frame and frame-to-frame skew.
14. Exercise reset, suspend/resume, sensor stop/start and error recovery.

### Useful instruments

- Oscilloscope with suitable differential probes and bandwidth.
- Protocol analyzer where available.
- Logic analyzer for CCI, trigger and reset.
- PHY/CSI error counters and receiver trace.
- DDR/NoC performance counters.
- Software raw-frame capture and offline Bayer decoder.
- Thermal chamber and programmable supplies.

## 16. Six hands-on labs

### Lab 1 — CSI-2 bandwidth calculator
Write a small script or spreadsheet for resolution × frame rate × bits/pixel × camera count. Add packet overhead and an explicit margin. Compare RAW10 packed memory against 16-bit unpacked memory.

### Lab 2 — Packet decoder
Given a synthetic CSI-2 trace, decode Data Identifier, VC, data type, word count, FS/FE and payload length. Detect malformed packet sequences.

### Lab 3 — RAW10 unpacker
Implement a reference unpacker and verify pixel ordering against a known byte sequence. Test odd/even pixel counts and line padding.

### Lab 4 — Bayer phase checker
Generate an RGGB test mosaic, apply crop offsets and flips, and determine the effective Bayer phase. Explain the visible artifact if the receiver uses the wrong phase.

### Lab 5 — FIFO/DDR service-gap model
Model a pixel stream and variable DDR service latency. Find minimum FIFO depth for a target worst-case service gap and add safety margin.

### Lab 6 — Linux camera pipeline
Use media-controller tools and V4L2 utilities to inspect the graph, enumerate formats, configure links and capture a test pattern. Record the exact sensor mode, link frequency, lane count and receiver error counters.

## 17. Interview questions

1. Why was CSI-2 introduced instead of using a wide parallel pixel bus?
2. What is the difference between CSI-2 and D-PHY?
3. How does C-PHY differ from D-PHY electrically and in coding?
4. What is the structure of a CSI-2 short packet?
5. What fields are in a long-packet header?
6. What is the difference between header ECC and payload CRC?
7. What is a virtual channel and when is it useful?
8. How do you calculate ideal lane rate for a RAW10 sensor?
9. Why does RAW10 on the wire sometimes become 16-bit pixels in DDR?
10. Why can valid CSI packets still produce a corrupted image?
11. What is Bayer phase and how can crop/flip change it?
12. What is the role of the ISP demosaic stage?
13. Why does a sensor need a separate I²C/I3C control path?
14. What is the relationship between link frequency and pixel rate in a common D-PHY mode?
15. Why can a camera receiver not simply backpressure a sensor indefinitely?
16. How would you size a line FIFO for a known DDR service gap?
17. How do you distinguish PHY errors from CSI packet errors?
18. How would you synchronize two rolling-shutter cameras?
19. What is the role of V4L2 subdevices and the media controller?
20. How would you debug a system that works at RAW8 but fails at RAW12?
21. Why must DMA buffer ownership and cache coherency be correct?
22. What changes when multiple virtual channels are interleaved?
23. How do you verify a receiver's behavior when FS or FE is missing?
24. What would you characterize over voltage and temperature?
25. How do you prove a frame drop is caused by DDR starvation rather than the sensor?

## 18. Debug checklist

- [ ] Correct sensor rails and power sequence
- [ ] Reference clock frequency and duty cycle
- [ ] Reset and power-down timing
- [ ] CCI chip ID and register readback
- [ ] Sensor mode, crop, bit depth and frame rate
- [ ] Lane count, mapping, polarity and link frequency
- [ ] PHY stop-state and lane activity
- [ ] PHY settle/deskew and error counters
- [ ] CSI-2 VC, data type and word count
- [ ] ECC/CRC and FS/FE counters
- [ ] Pixel unpacking and Bayer order
- [ ] ISP configuration and intermediate outputs
- [ ] DMA IOVA, stride, buffer size and ownership
- [ ] AXI/NoC/DDR throughput and FIFO occupancy
- [ ] Frame sequence, timestamps and multi-camera skew
- [ ] Suspend/resume and repeated stream start/stop
- [ ] Voltage/temperature/rate characterization

## 19. Normative specifications and implementation references

### Protocol and PHY
- [MIPI CSI-2 official overview and version history](https://www.mipi.org/specifications/csi-2) — public page lists CSI-2 v4.2, adopted 15 December 2025. The full specification is member-controlled.
- [MIPI D-PHY](https://www.mipi.org/specifications/d-phy) — public page lists D-PHY v3.6 (September 2025).
- [MIPI C-PHY](https://www.mipi.org/specifications/c-phy) — public page lists C-PHY v3.1 (December 2025).
- [MIPI CSI-2 version history table](https://www.mipi.org/hubfs/Specification-Feature-Tables/MIPI-CSI-2-Version-History-Table-March-2026.pdf) — feature/version matrix.
- [MIPI CSI-2 v4.0 announcement](https://www.mipi.org/press-releases/major-update-to-mipi-csi-2-camera-specification-enables-next-generation-of-always-on-low-power-machine-vision-applications) — historical feature context.

### Linux software contracts
- [Linux V4L2 CSI-2 documentation](https://www.kernel.org/doc/html/latest/driver-api/media/csi2.html) — transmitter link-frequency/pixel-rate controls and stream callback.
- [Linux V4L2 sub-device API](https://www.kernel.org/doc/html/next/driver-api/media/v4l2-subdev.html) — sensor/receiver/ISP subdevice model.
- [Linux Media Controller](https://docs.kernel.org/userspace-api/media/mediactl/media-controller.html) — graph and link model.
- [Linux V4L2 controls](https://docs.kernel.org/userspace-api/media/v4l/control.html) — controls and sensor parameters.

### Implementation examples
- [Raspberry Pi camera software documentation](https://www.raspberrypi.com/documentation/computers/camera_software.html) — libcamera pipeline and camera stack.
- [AMD MIPI CSI-2 Receiver Subsystem documentation](https://docs.amd.com/r/en-US/pg232-mipi-csi2-rx) — example receiver architecture and integration.
- [Linux media subsystem](https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/drivers/media) — public sensor, receiver and ISP driver examples.

## 20. Key takeaways

1. CSI-2 is a packetized image transport; the PHY is a separate electrical/signaling specification.
2. Sensor control over CCI and image data over CSI-2 are separate paths with different timing and failure modes.
3. PHY lock does not prove packet correctness; packet correctness does not prove pixel-format correctness; valid pixels do not prove ISP image quality.
4. Wire bandwidth and DDR bandwidth differ because unpacking, stride, intermediate ISP passes and frame buffering change memory traffic.
5. Camera validation must cross protocol, image quality, DMA/memory, synchronization, power and environmental corners.
6. A reproducible bring-up sequence starts at rails/clock/reset, proves CCI, then PHY, packets, raw pixels, ISP, DMA and finally application behavior.

---

**End of Session 30.** Next: **Session 31 — SoC Security Architecture: Secure Boot, Root of Trust, Crypto Engines, Key Management, Firewalls and Lifecycle.**
