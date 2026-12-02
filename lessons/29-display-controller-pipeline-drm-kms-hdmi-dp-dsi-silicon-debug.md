# Lesson 29 — Display Controller Architecture: Pipeline, Timing, Framebuffer DMA, DRM/KMS and Silicon Debug

**Curriculum:** SoC IP Masterclass — Basics to Silicon Engineering  
**Session:** 29 of 38  
**Study time:** 60 minutes, plus six optional labs  
**Perspective:** Protocol/specification, RTL integration, Linux display stack, pre-silicon verification and post-silicon validation

> **Learning objective:** Trace a pixel from a framebuffer in DDR through a display plane, fetch engine, compositor, timing generator and output PHY; calculate memory/link bandwidth; configure the pipeline safely; and diagnose a black screen, corrupted frame, flicker or FIFO underflow.

## 1. Lesson plan

| Time | Module | Outcome |
|---:|---|---|
| 0–6 min | History and design rationale | Understand evolution from VGA/DVI/LVDS to HDMI, DP and MIPI DSI |
| 6–15 min | Display-controller pipeline | Identify planes, framebuffers, compositor, CRTC, encoder, bridge and connector |
| 15–24 min | Raster timing and pixel formats | Calculate pixel clock, line/frame timing, stride and framebuffer size |
| 24–34 min | Fetch DMA, buffering and bandwidth | Calculate DDR/NoC demand, FIFO depth and underflow margin |
| 34–43 min | External interfaces | Separate HDMI, DisplayPort and MIPI DSI controller/link/PHY responsibilities |
| 43–50 min | Registers, clocks, power and Linux | Follow a safe programming and atomic-commit sequence |
| 50–60 min | Verification and silicon debug | Build a practical validation plan and classify failure signatures |

## 2. Why a display controller exists

A display controller converts a memory-resident image into a continuous, correctly timed pixel stream. It must do this while other SoC agents compete for DDR and NoC bandwidth.

A modern display subsystem may contain framebuffer fetch engines, primary/overlay/cursor planes, format unpackers, tiling/decompression logic, crop/scale/rotate and color-space conversion blocks, an alpha blender, line buffers, output FIFOs, a timing generator, output encoders, PHY interfaces and interrupt/performance-monitoring logic.

The controller is not the panel, connector or PHY. It is the real-time image-consumption and scanout subsystem feeding those components.

### 2.1 Historical backstory and design rationale

**Before digital flat panels became common:** CRT systems generated a raster scan. Horizontal and vertical deflection had to be synchronized with pixel/video timing. The graphics engine generated a sequence of pixels and synchronization intervals. This raster model remains visible in modern timing generators even though the physical display technology changed.

**DVI and LVDS era:** Digital Visual Interface (DVI) standardized a digital video connection for computer displays. Low-voltage differential signaling (LVDS) became common for internal notebook LCD links. These addressed different integration points: DVI for external display connections and LVDS for internal panels.

**9 December 2002 — HDMI 1.0:** The HDMI founders released the final HDMI 1.0 specification. The documented motivation was to carry uncompressed high-definition digital video and multichannel audio over one consumer-electronics cable. HDMI built on DVI capabilities and added consumer-electronics-oriented features. The rationale was ecosystem simplification, not replacement of the internal framebuffer or display-composition pipeline. Sources: [HDMI 1.0 history](https://www.hdmi.org/blog/detail/151) and [Toshiba's 9 December 2002 announcement](https://www.global.toshiba/ww/news/corporate/2002/12/pr0902.html).

**3 May 2006 — DisplayPort 1.0:** VESA released DisplayPort as a common digital interface for internal and external display connections. The public rationale included low-voltage operation, scalability and reducing fragmentation between proprietary internal LVDS links and external DVI-style connections. DisplayPort uses a packetized Main Link and an AUX channel rather than HDMI's original TMDS-oriented transport. Sources: [DisplayPort 1.0 announcement](https://news.lenovo.com/pressroom/press-releases/top-pc-companies-support-new-vesa-displayport-standard/) and [DisplayPort history white paper](https://i.dell.com/sites/content/business/solutions/whitepapers/en/Documents/wp-displayport.pdf).

**23 May 2006 — MIPI DSI:** MIPI released its Display Serial Interface for mobile phones. The documented goal was a low-power, low-EMI, scalable serial connection between an application processor and a display module, reducing pin count compared with wide parallel interfaces. DSI uses D-PHY and defines command- and video-oriented display transport behavior. Sources: [contemporary report on the MIPI DSI release](https://www.edn.com/mipi-alliance-unveils-mobile-display-standard/) and [MIPI DSI overview](https://www.mipi.org/specifications/dsi).

**22 April 2014 — VESA Display Stream Compression (DSC) 1.0:** Increasing resolution, refresh rate and color depth made raw pixel transport expensive in bandwidth and power. VESA and MIPI collaborated on a low-latency, visually lossless display compression standard suitable for multiple display transports. DSC is not an offline media codec; it is designed for predictable, low-latency display transport. Source: [VESA/MIPI DSC announcement, 22 April 2014](https://vesa.org/featured-articles/vesa-and-mipi-alliance-announce-the-adoption-of-vesas-new-display-stream-compression-standard/).

**January 2016 — MIPI DSI-2:** DSI-2 extended the mobile display interface for higher bandwidth and broader use cases. MIPI's current public overview lists D-PHY, C-PHY and A-PHY as possible physical layers and documents modern video/command modes, compression and high-resolution support. Source: [MIPI DSI-2](https://www.mipi.org/specifications/dsi-2).

**2022–2025 — higher-rate external links:** VESA announced DisplayPort 2.1 in October 2022 and later updates including DP 2.1b cable provisions. HDMI Forum released HDMI 2.2 on 25 June 2025, specifying up to 96 Gbit/s and Ultra96 cable capability. These link-rate increases do not automatically increase display-controller DDR bandwidth: scanout, composition and link transport are separate bottlenecks. Sources: [VESA DP 2.1 announcement](https://vesa.org/press/vesa-releases-displayport-2-1-specification/), [VESA DP 2.1b FAQ](https://www.displayport.org/faq/) and [HDMI 2.2 release, 25 June 2025](https://hdmiforum.org/hdmi-forum-releases-version-2-2-of-the-hdmi-specification/).

**Engineering interpretation:** The evolution is a progression of system trade-offs: parallel buses offered simple pixel timing but consumed pins; serial differential links reduced pin count and improved reach/noise behavior; packetized transports and compression improved scalability. Modern display controllers therefore separate pixel composition from physical-link transport. This interpretation follows public standards history; it is not a claim about any vendor's private design decisions.

## 3. Display subsystem block architecture

~~~mermaid
flowchart LR
    CPU[CPU / GPU / compositor] --> FB[Framebuffer objects in DDR]
    FB --> IOMMU[IOMMU / address translation]
    IOMMU --> DMA[Plane fetch DMA]
    DMA --> BUF[Line buffers / FIFOs]
    BUF --> FMT[Format unpack / decompress]
    FMT --> SCALE[Crop / scale / rotate / CSC]
    SCALE --> BLEND[Alpha blender / compositor]
    BLEND --> CRTC[CRTC / timing generator]
    CRTC --> ENC[Output encoder / packetizer]
    ENC --> PHY[PHY / SerDes]
    PHY --> LINK[Panel or external display]
    REG[APB / AXI-Lite registers] --> DMA
    REG --> BLEND
    REG --> CRTC
    REG --> ENC
    IRQ[IRQ / vblank / underflow] <-- CRTC
    IRQ --> CPU
~~~

### 3.1 Functional blocks

| Block | Responsibility | Typical implementation concern |
|---|---|---|
| Framebuffer | Pixel storage description | Format, pitch, offsets, modifier and IOVA |
| Plane fetch | Reads pixels from memory | Burst length, outstanding reads, stride and QoS |
| Unpack/decompress | Converts stored representation to pixels | Packed formats, tiled layouts and vendor compression |
| Crop/scaler | Selects and resamples source rectangle | Filter taps, edge handling and phase precision |
| CSC | Converts RGB/Y'CbCr and color ranges | BT.601/709/2020 matrix and limited/full range |
| Blender | Combines layers | Alpha semantics, z-order and premultiplied alpha |
| CRTC | Produces raster timing | Pixel clock, sync widths, porches and vblank |
| Encoder | Encodes pixels into DSI/DP/HDMI transport | Packetization, metadata and link state |
| PHY | Drives electrical signaling | PLL/CDR, lane mapping, equalization and SI |
| Interrupt/status | Reports vblank, completion and errors | W1C semantics, interrupt latency and lost events |

### 3.2 Linux DRM/KMS object mapping

The Linux DRM/KMS model is a useful software abstraction, not a universal hardware register map.

| DRM/KMS object | Conceptual hardware meaning |
|---|---|
| Framebuffer | Pixel storage description: format, dimensions, pitches and offsets |
| Plane | Image source, including source/destination rectangles and blending properties |
| CRTC | Active scanout/timing pipeline |
| Encoder | Converts CRTC output into a display-link format |
| Bridge | Connects stages in a display output chain |
| Connector | User-visible display endpoint and its capabilities |
| Panel | Integrated display module with power, reset and timing requirements |

A primary plane typically provides the main image. Overlay planes provide additional images such as video. A cursor plane supports a small independently positioned image. Hardware may expose fewer or more planes than the software model suggests.

Linux KMS describes planes as framebuffer-backed image sources that can be cropped, scaled and positioned over a CRTC. Atomic validation must account for shared resources such as PLLs, lanes, total memory bandwidth and FIFO capacity. See [Linux DRM/KMS documentation](https://docs.kernel.org/gpu/drm-kms.html).

## 4. Pixel formats, framebuffers and memory layout

A display controller consumes a memory layout, not merely a width and height.

### 4.1 Common formats

| Format | Typical storage | Notes |
|---|---:|---|
| RGB565 | 16 bits/pixel | 5:6:5 color; common in embedded displays |
| RGB888 | 24 bits/pixel | Packed three-byte pixels; awkward alignment for some buses |
| XRGB8888 | 32 bits/pixel | 8 bits each for B/G/R plus unused X byte |
| ARGB8888 | 32 bits/pixel | Alpha plus RGB |
| XRGB2101010 | 32 bits/pixel | 10-bit RGB plus unused bits |
| NV12 | 12 bits/pixel average | Y plane plus interleaved subsampled UV plane |
| YUYV | 16 bits/pixel average | Packed 4:2:2 YUV |

Exact channel naming and byte order must be checked against the API's format definition and hardware byte-lane interpretation. Do not infer endianness from the name alone.

### 4.2 Pitch, offsets and modifiers

For a linear packed framebuffer:
- Width is the number of pixels in a row.
- Height is the number of rows.
- Bytes per pixel depends on format.
- Pitch/stride is the byte distance between starts of adjacent rows.
- Offset locates a plane within the backing object.
- A modifier may describe tiled, compressed or otherwise non-linear layout.

A common mistake is programming pitch as width × bytes-per-pixel when the allocation has alignment padding. The DMA engine must use the actual pitch supplied by the allocator/driver.

For multi-planar formats such as NV12, each plane has its own offset and possibly its own pitch. The UV plane is not simply a continuation of the luma row without regard to alignment.

### 4.3 Example framebuffer size

For 3840 × 2160 XRGB8888:
- Active bytes per line = 3840 × 4 = 15,360 bytes.
- One frame = 15,360 × 2160 = 33,177,600 bytes.
- One frame is approximately 31.64 MiB.
- Triple buffering requires approximately 99,532,800 bytes, or 94.93 MiB, before allocator alignment and auxiliary metadata.

Triple buffering can reduce producer/consumer contention, but it increases memory footprint and may add latency if queueing is not controlled.

## 5. Raster timing: pixel clock, HSync, VSync and DE

A raster display transmits pixels in a defined sequence. A conventional mode describes horizontal active pixels, horizontal front porch, horizontal sync width, horizontal back porch, vertical active lines, vertical front porch, vertical sync width, vertical back porch, sync polarity and interlace/progressive behavior.

~~~text
One horizontal line:

|<----------------------- H total ----------------------->|
|<-- active pixels -->| front porch | HSync | back porch |
                       ^             ^
                       |             |
                    blanking      blanking

One frame:
V total = active lines + V front porch + VSync + V back porch
~~~

For a progressive mode:
- Htotal = Hactive + Hfront + Hsync + Hback.
- Vtotal = Vactive + Vfront + Vsync + Vback.
- Pixel clock = Htotal × Vtotal × refresh rate.

The pixel clock includes blanking intervals. Framebuffer memory is usually fetched for active image pixels, not for every blanking pixel. Link encoding and packet overhead are separate calculations.

### 5.1 Worked 4K60 timing example

Use a common 3840 × 2160 progressive timing with totals of 4400 × 2250 at 60 frames/s. This is an illustrative timing mode; reduced-blanking modes and sink-specific timings can use different totals.

- Pixel clock = 4400 × 2250 × 60 = 594,000,000 pixels/s.
- Horizontal line rate = 2250 × 60 = 135,000 lines/s.
- Frame period = 1 / 60 = 16.667 ms.
- Line period = 1 / 135,000 ≈ 7.407 µs.

For 8-bit RGB at 24 bits/pixel, active pixel payload rate is:

3840 × 2160 × 60 × 3 bytes = 1,492,992,000 bytes/s ≈ 1.493 GB/s.

For XRGB8888 at 4 bytes/pixel:

3840 × 2160 × 60 × 4 = 1.991 GB/s.

The scanout controller's internal memory bandwidth depends on the number of simultaneously fetched planes, format, scaling, compression, cache reuse and bus efficiency. Do not multiply the external link bit rate by a guessed factor to obtain DDR bandwidth.

## 6. Planes, scaling, blending and color conversion

### 6.1 Plane source and destination rectangles

A plane may read a source rectangle from a framebuffer and place it in a destination rectangle on the CRTC.

- Source coordinates address the framebuffer.
- Destination coordinates address display coordinate space.
- Scaling is implied when source and destination dimensions differ.
- Cropping occurs when only part of the source is selected.
- Rotation may require special hardware support or a pre-rotated buffer.

Linux KMS expresses source coordinates in 16.16 fixed-point units for standard atomic plane properties. The driver must validate that the source rectangle fits within the framebuffer and that scaling/placement is supported. See [DRM/KMS plane properties](https://docs.kernel.org/gpu/drm-kms.html).

### 6.2 Alpha blending

For straight alpha, a simplified per-channel blend is:

Cout = α × Cforeground + (1 − α) × Cbackground.

With premultiplied alpha, foreground color channels are already multiplied by alpha, and the blend equation changes. Mixing these conventions creates dark fringes around transparent edges.

The hardware must define pixel alpha versus constant plane alpha, premultiplied versus straight alpha, z-order, global versus per-pixel blending and the color-space in which blending occurs.

### 6.3 Color-space conversion

Display pipelines may convert between RGB and Y'CbCr and between color primaries/transfer functions. The correct matrix depends on colorimetry and range.

Common sources of incorrect color include:
- BT.601 coefficients used for BT.709 content.
- Full-range RGB treated as limited-range Y'CbCr.
- Incorrect 10-bit packing.
- Wrong chroma siting or subsampling interpretation.
- Applying gamma/transfer-function conversion in the wrong stage.

HDR metadata and transfer functions are not interchangeable with simple RGB-to-YUV conversion. The output interface may carry static or dynamic metadata through protocol-specific mechanisms.

## 7. Framebuffer DMA, AXI/NoC and memory bandwidth

The display engine is a real-time DMA consumer. Unlike a CPU load, a missed display deadline can become a visible line or frame defect.

### 7.1 Fetch path

~~~mermaid
sequenceDiagram
    participant SW as Driver / CPU
    participant D as Display DMA
    participant N as AXI / NoC
    participant M as DDR
    participant F as Line FIFO
    participant T as Timing generator
    SW->>D: Program IOVA, pitch, format and dimensions
    T->>D: Request pixels for upcoming active region
    D->>N: Burst read requests
    N->>M: Address/data transactions
    M-->>N: Read data
    N-->>D: AXI read responses
    D->>F: Unpack pixels and fill FIFO
    T->>F: Consume pixels at pixel cadence
    F-->>T: Pixel stream
~~~

### 7.2 Multi-plane bandwidth example

Assume three full-screen 4K60 XRGB8888 planes, each fetched once per frame:

- One plane: 1.991 GB/s.
- Three planes: 5.972 GB/s.
- Add 30% engineering headroom for burst inefficiency, arbitration, refresh and other effects: 5.972 × 1.30 = 7.763 GB/s.

Now consider a 128-bit AXI data path at 500 MHz:

- Theoretical bandwidth = 128 / 8 × 500 MHz = 8.0 GB/s.
- At an assumed 80% sustained efficiency = 6.4 GB/s.

This configuration is not sufficient for the example workload with the 30% headroom assumption. The system needs more effective memory bandwidth, a wider/faster path, compression, reduced plane traffic, better memory efficiency or a different composition strategy.

**Important:** The 30% margin and 80% efficiency are illustrative engineering assumptions, not protocol guarantees. Measure the real platform under concurrent GPU, CPU, camera and storage traffic.

### 7.3 FIFO sizing and underflow

A useful first-order sizing relationship is:

FIFO bytes ≥ peak consumption rate × worst-case memory service gap + burst/CDC margin.

At a 594 MHz pixel clock and 4 bytes per pixel, the active-pixel consumption rate is 2.376 GB/s.

- A 2 µs service gap consumes 4,752 bytes.
- A 16 KiB FIFO represents about 6.9 µs of data at that peak rate.

This simple calculation does not replace burst scheduling analysis. Real designs must include line boundaries, arbitration, outstanding transactions, refresh, clock crossings and worst-case backpressure.

### 7.4 QoS and arbitration

Display fetches are deadline-sensitive. A long burst from a CPU or accelerator can delay display reads even when average DDR bandwidth appears sufficient.

Integration options include a dedicated display QoS class or priority, bounded maximum latency for display reads, sufficient outstanding read requests, burst splitting to avoid excessive head-of-line blocking, separate read channels or memory ports where available, bandwidth reservation/admission control and performance counters for FIFO low-watermark and underflow.

A high priority is not a substitute for adequate bandwidth. It can also starve other agents if configured without system-level analysis.

## 8. External display interfaces: HDMI, DisplayPort and MIPI DSI

The display controller's internal pixel pipeline is separate from the external link protocol. The same CRTC output may feed different encoders/bridges depending on SoC capabilities.

### 8.1 HDMI

Typical HDMI source path:
- Pixel stream and timing from the display engine.
- HDMI transmitter packetizes video and audio.
- TMDS is used by older and many established HDMI modes.
- Fixed Rate Link (FRL) is used for higher-rate HDMI modes.
- DDC provides EDID/communication functions.
- SCDC is used for link configuration/status in applicable modes.
- HDCP is a separate content-protection protocol/feature, not the pixel blender.

HDMI 1.0 was released on 9 December 2002 and combined uncompressed HD video and multichannel audio on one cable. HDMI 2.2 was released on 25 June 2025 and specifies up to 96 Gbit/s with Ultra96 cable capability. Actual modes depend on source, sink, cable, color format, bit depth and negotiated transport. Sources: [HDMI 2.2 overview](https://www.hdmi.org/spec/hdmi2) and [HDMI 2.2 release](https://hdmiforum.org/hdmi-forum-releases-version-2-2-of-the-hdmi-specification/).

### 8.2 DisplayPort

DisplayPort is a packetized display transport.

Important concepts:
- Main Link carries isochronous display stream data.
- AUX channel carries link management and sideband communication.
- DPCD registers describe sink capabilities and link state.
- EDID can be accessed through I²C-over-AUX.
- Link training configures rate, lane count and equalization.
- MST supports multiple streams over a shared link.
- DSC can reduce required link payload.

DisplayPort 2.1b supports UHBR20 signaling at up to 20 Gbit/s per lane and VESA reports a maximum payload of 77.37 Gbit/s for four lanes. That figure is a protocol capability, not guaranteed application throughput. Sources: [VESA DisplayPort 2.1b FAQ](https://www.displayport.org/faq/) and [VESA DP 2.1 announcement](https://vesa.org/press/vesa-releases-displayport-2-1-specification/).

### 8.3 MIPI DSI / DSI-2

DSI is widely used for embedded panels in mobile, tablet, laptop, automotive and wearable systems.

Key concepts:
- DSI host controller connects the SoC display pipeline to a panel/DDIC.
- D-PHY or C-PHY carries high-speed serial traffic; DSI-2 also identifies A-PHY for applicable longer-reach applications.
- DSI command mode sends updates/commands to a display controller that may retain image state.
- DSI video mode streams pixels with timing-related packetization.
- DCS provides standard display-control commands.
- Low-power and high-speed signaling states serve different control and payload needs.
- Packet headers include ECC; long-packet payload integrity uses CRC as defined by the applicable specification.
- Lane count, data rate, blanking behavior and packet schedule must fit the panel and PHY capabilities.

MIPI's current DSI-2 overview lists v2.2 features including Video Hybrid Mode, variable refresh behavior, adaptive refresh panel support and newer pixel formats. Detailed normative specifications are available through MIPI's specification access model. Sources: [MIPI DSI](https://www.mipi.org/specifications/dsi) and [MIPI DSI-2](https://www.mipi.org/specifications/dsi-2).

### 8.4 Link comparison

| Feature | HDMI | DisplayPort | MIPI DSI |
|---|---|---|---|
| Common use | TVs, monitors, AV receivers | PCs, monitors, docks, embedded DP | Internal/embedded panels |
| Transport | TMDS or FRL | Packetized Main Link | DSI packets over PHY |
| Sideband | DDC, SCDC, CEC where used | AUX | DCS/control transactions and LP signaling |
| Multi-stream | Not equivalent to DP MST | MST supported | Multiple-panel/virtual-channel configurations depend on implementation |
| PHY | HDMI electrical/link PHY | DP high-speed PHY | D-PHY/C-PHY and supported DSI-2 PHY options |
| Typical SoC block | HDMI TX | DP source | DSI host |

Do not confuse connector, protocol, PHY and display-controller pipeline. USB-C can carry DisplayPort Alternate Mode, but USB-C is not itself DisplayPort.

## 9. DSC and bandwidth reduction

Display Stream Compression is a low-latency, visually lossless display compression standard introduced in 2014. It can be used with supported display transports such as DisplayPort/eDP and MIPI DSI. It is not automatically available on every source/sink pair.

~~~text
Framebuffer fetch
    ↓
Pixel format conversion
    ↓
DSC encoder (slice-based)
    ↓
Link packetizer
    ↓
PHY
    ↓
Sink DSC decoder
    ↓
Panel pixels
~~~

The source and sink must agree on DSC capability, slice configuration, bits-per-pixel target, chunk size and related parameters. The Picture Parameter Set (PPS) conveys configuration information in the applicable transport.

Compression reduces link bandwidth and can reduce internal traffic if the display engine stores or fetches compressed surfaces. Do not assume that enabling link DSC automatically reduces DDR framebuffer reads.

Sources: [VESA DSC overview](https://vesa.org/vesa-display-compression-codecs/dsc/) and [VESA/MIPI DSC launch](https://vesa.org/featured-articles/vesa-and-mipi-alliance-announce-the-adoption-of-vesas-new-display-stream-compression-standard/).

## 10. Register architecture and programming sequence

There is no universal display-controller register map. The following is a **generic implementation model**, not a normative standard. Real offsets, reset values, bit encodings and sequencing must come from the specific SoC reference manual.

### 10.1 Typical register groups

| Register group | Example fields | Purpose |
|---|---|---|
| Global control | enable, soft reset, busy | Block-level control |
| Clock control | pixel divider, PLL select | Pixel and link clock source |
| Timing | H total, H sync start/end, V total, V sync start/end | Raster timing |
| Active window | H active start/end, V active start/end | Visible image region |
| Plane control | enable, format, alpha, z-order | Plane configuration |
| Framebuffer | base address low/high, pitch, offsets | DMA source |
| Scaling | source/destination size, phase, filter | Resampling |
| CSC | coefficients, offsets, clamp | Color conversion |
| FIFO | watermark, level, underflow status | Real-time buffering |
| IRQ | vblank, frame done, underflow, fault | Event handling |
| Link | lane count, rate, mode, training state | Output transport |
| PHY | power, reset, calibration request/status | Electrical interface control |

### 10.2 Safe programming sequence

1. Discover the sink/panel and supported modes.
2. Validate resolution, refresh, format, plane scaling and link constraints.
3. Reserve clocks, PLLs, lanes and bandwidth.
4. Map framebuffer objects into the display DMA address space (IOVA if an IOMMU is used).
5. Wait for producer fences/render completion.
6. Program framebuffer base, offsets, pitch and pixel format.
7. Program plane crop/destination, scaling, alpha and z-order.
8. Program CSC and output colorimetry.
9. Program CRTC totals, sync widths, polarity and active region.
10. Configure output encoder and PHY; perform link training/handshake where required.
11. Enable fetch and allow FIFO to reach a safe watermark.
12. Enable the CRTC at a defined frame boundary/vblank where supported.
13. Enable vblank and error interrupts.
14. Confirm stable frame counters, link state and zero underflow.
15. Enable panel backlight only after panel-specific power/reset/video sequencing requirements are met.

For a live update, use shadow registers or latch-at-vblank mechanisms where the hardware provides them. Updating a framebuffer base or timing register in the middle of scanout can produce tearing or a partial frame.

## 11. Clocks, reset, power and CDC

### 11.1 Clock domains

A typical subsystem has several independent clock domains:
- AXI/NoC clock for register access and memory transactions.
- Display fetch/processing clock.
- Pixel clock for the CRTC and parallel pixel output.
- PHY reference clock and high-speed lane clocks.
- AUX/sideband clock for link management.
- Panel or external frame-sync domain where applicable.

Use asynchronous FIFOs or well-defined clock-domain crossing structures between unrelated clocks. Do not synchronize a multi-bit pixel bus by placing two flip-flops on every bit; that does not preserve bus coherence.

### 11.2 Reset domains

A reset sequence may include SoC power-on reset, display-controller reset, pixel-clock reset, PHY reset, panel reset GPIO and external bridge reset.

A common failure is releasing the controller before its clocks or PHY calibration are stable. Reset deassertion must be synchronized in each destination domain, and status polling should confirm readiness.

### 11.3 Power sequencing

Display power is not one enable bit. A panel may require regulator rails in a specified order, reset asserted during rail stabilization, reference clock before link initialization, DSI LP commands or DP AUX transactions, video stream enabled and backlight enabled only after valid video.

The exact order and delays are panel-module-specific. Use the panel datasheet and board power design; never generalize one vendor sequence to every panel.

Low-power features may include panel self-refresh, adaptive refresh, DisplayPort Panel Replay, DSI command mode, PHY lane power-down and display-domain clock gating.

## 12. Linux DRM/KMS and driver integration

A modern Linux display driver commonly connects:
- DRM device and mode configuration.
- Plane objects and framebuffer formats.
- CRTC and vblank handling.
- Encoder/bridge chain.
- Connector detection and EDID.
- Panel/backlight/regulator/clock/reset resources.
- IOMMU and DMA mapping.
- Atomic check and atomic commit operations.

### 12.1 Atomic modesetting

An atomic update describes a consistent new display state. The driver checks that the requested combination is possible before committing it.

Atomic check should validate mode and timing limits, plane format/modifier support, source/destination rectangles, scaling ratio and filter limits, shared PLL and clock constraints, available PHY lanes and link rate, total DDR/NoC bandwidth, FIFO depth/watermarks and required compression/color-space support.

The commit path then programs the new state, commonly synchronized with vblank for visible changes. The exact commit tail and hardware latch behavior are driver-specific.

### 12.2 Useful Linux tools

~~~bash
# Inspect DRM devices and connectors
ls -l /sys/class/drm/

# Inspect connector status and modes
for f in /sys/class/drm/card*-*/status; do
    echo "$f: $(cat "$f")"
done

# List modes exposed by connectors
for f in /sys/class/drm/card*-*/modes; do
    echo "== $f =="; cat "$f"
done

# Inspect DRM debug categories (kernel configuration dependent)
cat /sys/module/drm/parameters/debug

# Inspect kernel messages for display, bridge, panel and PHY
dmesg | grep -Ei 'drm|display|hdmi|dp|dsi|panel|phy|underflow|vblank'
~~~

For controlled lab use, modetest from libdrm can enumerate connectors, planes, CRTCs and properties and can attempt a modeset. Avoid changing a production display configuration without a recovery path.

## 13. Common design and integration bugs

| Symptom | Likely causes | First checks |
|---|---|---|
| Completely black screen | Clock/reset/PHY/panel sequence, wrong mode | PLL lock, reset state, link state, panel rails |
| Backlight on but no image | Invalid video timing or missing stream | DE, HSync/VSync, active window, link training |
| Image shifted horizontally | Wrong porch/sync totals or pixel delay | Timing registers and captured waveform |
| Image shifted vertically | Wrong VSync polarity/height or frame boundary | V total, VSync width, frame counter |
| Repeated line / horizontal tear | FIFO underflow or bad stride | Underflow counter, pitch, AXI read latency |
| Diagonal/garbled image | Incorrect pitch, format, endian or burst alignment | Framebuffer layout and DMA address |
| Wrong colors | RGB/YUV or range mismatch, channel swap | Format, CSC coefficients, bit depth |
| Flicker during page flip | Unsafe base-address update | Vblank latch and atomic commit |
| Cursor corruption | Cursor format, hotspot or stride mismatch | Cursor plane state and address |
| Random corruption under GPU load | DDR/NoC QoS, IOMMU or cache issue | Concurrent bandwidth, IOVA and coherency |
| DSI panel does not wake | LP command, reset or power timing | DCS command sequence and panel reset |
| DP link repeatedly retrains | Cable/channel, AUX, lane mapping or equalization | DPCD, training status and SI |
| HDMI mode rejected | EDID, SCDC, FRL/TMDS or sink capability | EDID, selected link mode and sink status |

## 14. Pre-silicon verification plan

### 14.1 Directed tests

- Reset and clock startup/shutdown.
- Minimum and maximum supported modes.
- All supported pixel formats and byte orders.
- Non-default pitch and framebuffer offsets.
- Multiple planes with different z-order.
- Alpha blending with known color patterns.
- Crop at each edge of the framebuffer.
- Up/down scaling boundary ratios.
- RGB/YUV conversion and full/limited range.
- Interlaced mode if supported.
- Vblank-synchronized base-address update.
- Underflow injection and recovery.
- Link training success, timeout and retry.
- Hot-plug/disconnect/reconnect.
- Power collapse and wakeup.

### 14.2 Assertions and scoreboards

The following are conceptual properties; adapt signal names, latency and reset semantics to the implementation.

~~~systemverilog
// Conceptual: active pixel valid must not be asserted during blanking.
property active_video_has_valid_pixel;
  @(posedge pixel_clk) disable iff (!pixel_reset_n)
    data_enable |-> pixel_valid;
endproperty
assert property (active_video_has_valid_pixel);

// Conceptual: timing counters stay within configured totals.
property h_count_in_range;
  @(posedge pixel_clk) disable iff (!pixel_reset_n)
    h_count < h_total;
endproperty
assert property (h_count_in_range);

// Conceptual: vblank-latched state changes only at frame boundary.
property shadow_state_latches_at_vblank;
  @(posedge pixel_clk) disable iff (!pixel_reset_n)
    $changed(active_fb_addr) |-> $past(vblank_latch);
endproperty
assert property (shadow_state_latches_at_vblank);

// Conceptual: underflow is sticky until software clears it.
property underflow_sticky;
  @(posedge pixel_clk) disable iff (!pixel_reset_n)
    underflow_status && !underflow_clear |=> underflow_status;
endproperty
assert property (underflow_sticky);
~~~

Additional coverage:
- Every format × pitch alignment × resolution combination.
- Every plane enable/disable transition.
- Every supported scaling-ratio boundary.
- FIFO occupancy at low/high watermark.
- Concurrent CPU/GPU/camera/storage traffic.
- Link rate/lane count and training outcomes.
- Reset assertion during idle, active and recovery states.
- Clock gating and power-collapse entry/exit.
- IOMMU fault and invalid DMA address injection.

### 14.3 Reference-model checking

Build a software pixel model that:
1. Generates deterministic framebuffer patterns.
2. Applies crop and scaling rules.
3. Applies color conversion and alpha blending.
4. Predicts expected output pixels.
5. Compares the RTL output stream frame-by-frame.

Use color bars, checkerboards, one-pixel borders, gradients, alpha ramps and coordinate-coded pixels. These patterns make bit shifts, channel swaps and off-by-one errors obvious.

## 15. Post-silicon bring-up and characterization

### 15.1 Bring-up order

1. Confirm display power rails and reset polarity at the board.
2. Confirm reference clocks and PLL lock.
3. Read controller and PHY identification/status registers.
4. Enable an internal color-bar or test-pattern generator if available.
5. Verify CRTC timing with a scope or logic analyzer on accessible parallel signals.
6. Verify DSI/DP/HDMI link training and sink detection.
7. Bring up a simple single-plane framebuffer.
8. Check format, pitch, base address and IOMMU mapping.
9. Enable one overlay plane, then scaling and CSC.
10. Add concurrent DDR/NoC traffic and observe FIFO watermarks.
11. Exercise page flips, hot-plug and suspend/resume.
12. Repeat across voltage and temperature corners.

### 15.2 Useful observability

| Counter/status | What it tells you |
|---|---|
| Frame counter | CRTC is progressing |
| Line counter | Raster timing is advancing |
| Vblank counter | Frame-boundary events are generated |
| FIFO current/minimum level | Buffering margin |
| Underflow count | Missed pixel-consumption deadline |
| DMA outstanding reads | Fetch-engine utilization |
| AXI latency histogram | Memory service delay |
| Link training state | External interface readiness |
| PHY PLL/CDR lock | Physical-layer readiness |
| CRC/error counter | Link/data integrity |
| IOMMU fault status | Invalid or inaccessible framebuffer mapping |

### 15.3 Characterization matrix

| Dimension | Sweep / observe |
|---|---|
| Resolution | 720p, 1080p, 1440p, 4K and supported extremes |
| Refresh | 30/60/90/120 Hz and variable refresh where supported |
| Format | RGB565, 888, 10-bit, NV12/YUV |
| Planes | Primary only, then overlays and cursor |
| Memory load | Idle, GPU stress, camera capture and storage traffic |
| Link | Lane count, rate, cable/panel variation |
| Environment | Voltage and temperature corners |
| Power | Cold boot, warm reset, suspend/resume, panel-off idle |
| Stability | Long-duration scanout and repeated mode changes |

## 16. Six hands-on labs

### Lab 1 — Display timing calculator

Write a Python or C program that accepts active dimensions, porches, sync widths and refresh rate. Calculate Htotal, Vtotal, pixel clock, line time and frame time. Reject inconsistent or overflowing inputs.

### Lab 2 — Framebuffer bandwidth calculator

Calculate memory traffic for one to four planes, RGB565/XRGB8888/NV12, refresh rate and an adjustable efficiency/headroom assumption. Compare the result with an AXI bus width and clock.

### Lab 3 — AXI fetch-engine model

Build a transaction model that fetches a line using bursts, applies pitch at each line boundary and fills a FIFO. Inject variable DDR response latency and verify no underflow for a chosen service-gap bound.

### Lab 4 — Timing-generator RTL

Implement H/V counters, sync polarity, active-window detection and frame/line interrupts. Verify exact counts with a scoreboard and assertions.

### Lab 5 — Linux DRM/KMS investigation

Use modetest and DRM debug output to enumerate planes, formats, connectors and modes. Perform a simple modeset and inspect vblank/underflow behavior. Use a recoverable lab setup.

### Lab 6 — Link bring-up and failure triage

Capture panel reset, DSI LP/HS activity or DP AUX/link-training status. Separate a controller timing problem from a PHY/link/panel power problem.

## 17. Interview questions

1. What is the difference between a display controller, encoder and PHY?
2. Explain framebuffer, plane, CRTC, connector and bridge in DRM/KMS.
3. Why does the pixel clock include blanking intervals?
4. Calculate pixel clock for a mode with given totals and refresh rate.
5. What is the difference between active-pixel bandwidth and link bandwidth?
6. Why is pitch not always width multiplied by bytes-per-pixel?
7. Explain linear versus tiled framebuffer layout.
8. What is the difference between RGB888 and XRGB8888?
9. How is NV12 laid out in memory?
10. Explain alpha blending and premultiplied alpha.
11. Why does a display pipeline need a line buffer?
12. What causes FIFO underflow even when average DDR bandwidth is adequate?
13. How would you size a FIFO for a bounded DDR service gap?
14. What is the purpose of display QoS on an AXI/NoC fabric?
15. What does vblank synchronization prevent?
16. Explain a page flip and why an atomic commit is useful.
17. What does DRM atomic_check validate?
18. Compare HDMI TMDS and FRL at a high level.
19. What are the Main Link and AUX channel in DisplayPort?
20. What is the difference between DSI command mode and video mode?
21. Why does DSI use LP and HS signaling states?
22. What problem does DSC solve?
23. How do you distinguish a black screen caused by the PHY from one caused by framebuffer DMA?
24. What counters would you add to debug intermittent display underflow?
25. How would you validate a 4K60 display while the GPU and camera are saturating DDR?

## 18. Design-review checklist

- [ ] All supported modes have validated H/V totals and pixel clocks.
- [ ] Framebuffer formats, pitches, offsets and modifiers are documented.
- [ ] IOVA mapping and DMA permissions are correct.
- [ ] Cache coherency and producer fences are handled.
- [ ] Plane/scaler/CSC/blender constraints are checked atomically.
- [ ] DDR/NoC bandwidth and worst-case service latency are budgeted.
- [ ] FIFO depth and low-watermark are justified by analysis.
- [ ] Clock domains and reset release are verified.
- [ ] PHY/link training and panel power sequencing are specified.
- [ ] Vblank/page-flip update semantics are defined.
- [ ] Underflow, link error and IOMMU fault counters are observable.
- [ ] Suspend/resume, hot-plug and repeated modesets are tested.
- [ ] Voltage/temperature and concurrent-traffic characterization is planned.

## 19. Normative specifications versus implementation examples

| Source | What it is authoritative for | What it is not |
|---|---|---|
| HDMI specification | HDMI transport, signaling and interoperability requirements | Internal SoC plane/AXI architecture |
| VESA DisplayPort specification | DP Main Link, AUX, link training and transport | Universal display-controller registers |
| MIPI DSI / DSI-2 | DSI packet, command/video and PHY interface requirements | Every panel's power sequence |
| VESA DSC | Compression coding and configuration requirements | A guarantee of system DDR bandwidth reduction |
| Linux DRM/KMS docs | Linux software object model and driver contracts | A hardware register specification |
| AMD/Xilinx UG934 | Documented AXI4-Stream video implementation example | A universal protocol rule for every display IP |
| SoC reference manual | Particular controller registers, reset values and programming order | A cross-vendor register standard |

## 20. Authoritative references and further study

### Historical and standards sources
1. [HDMI v1.0 20th-anniversary history](https://www.hdmi.org/blog/detail/151) — 9 December 2002 release history.
2. [Toshiba HDMI v1.0 release announcement](https://www.global.toshiba/ww/news/corporate/2002/12/pr0902.html) — HDMI founders and DVI relationship.
3. [DisplayPort 1.0 announcement](https://news.lenovo.com/pressroom/press-releases/top-pc-companies-support-new-vesa-displayport-standard/) — 3 May 2006.
4. [MIPI DSI release report](https://www.edn.com/mipi-alliance-unveils-mobile-display-standard/) — 23 May 2006.
5. [MIPI DSI specification overview](https://www.mipi.org/specifications/dsi).
6. [MIPI DSI-2 specification overview](https://www.mipi.org/specifications/dsi-2).
7. [VESA DSC history and specification overview](https://vesa.org/vesa-display-compression-codecs/dsc/).
8. [VESA/MIPI DSC 1.0 announcement](https://vesa.org/featured-articles/vesa-and-mipi-alliance-announce-the-adoption-of-vesas-new-display-stream-compression-standard/) — 22 April 2014.
9. [VESA DisplayPort 2.1 announcement](https://vesa.org/press/vesa-releases-displayport-2-1-specification/) — 17 October 2022.
10. [VESA DisplayPort 2.1b FAQ](https://www.displayport.org/faq/).
11. [HDMI 2.2 specification overview](https://www.hdmi.org/spec/hdmi2).
12. [HDMI 2.2 release announcement](https://hdmiforum.org/hdmi-forum-releases-version-2-2-of-the-hdmi-specification/) — 25 June 2025.

### Linux and implementation references
13. [Linux DRM/KMS documentation](https://docs.kernel.org/gpu/drm-kms.html) — planes, framebuffers, CRTCs, connectors and atomic state.
14. [AMD/Xilinx AXI4-Stream Video Design Guide UG934](https://docs.amd.com/r/en-US/ug934_axi_videoIP/Output-Stream-Generation-for-Pixel-Data-from-Frame-Buffer) — framebuffer readout, timing alignment and stream synchronization.
15. [HDMI Forum](https://www.hdmi.org/).
16. [VESA](https://vesa.org/).
17. [MIPI Alliance](https://www.mipi.org/).

**Specification-access note:** HDMI, DisplayPort and MIPI detailed normative specifications may require membership, adopter access or licensing. Public overview pages are useful for history and feature summaries but do not replace the normative specification or licensed compliance test specification.

## 21. Key takeaways

1. A display controller is a deadline-driven DMA consumer, not merely a timing generator.
2. Pixel clock, active-pixel memory bandwidth and external-link bit rate are three different quantities.
3. Pitch, format, plane offsets and memory modifiers must agree across allocator, driver and hardware.
4. Multiple planes, scaling and color conversion can change bandwidth and internal pipeline requirements.
5. FIFO underflow is often a worst-case latency/QoS problem, not simply an average-bandwidth problem.
6. HDMI, DisplayPort and MIPI DSI are different transport ecosystems; none defines the SoC's internal framebuffer architecture.
7. Linux DRM/KMS atomic validation is a useful model for checking shared resources before a visible update.
8. Post-silicon debug should isolate power/clock/reset, timing, DMA/memory, controller, link and panel in that order.

**Next session:** Lesson 30 — Camera Subsystem Architecture: MIPI CSI-2, D-PHY/C-PHY, sensor control, packet parsing, ISP, line buffers, DMA, synchronization and silicon validation.
