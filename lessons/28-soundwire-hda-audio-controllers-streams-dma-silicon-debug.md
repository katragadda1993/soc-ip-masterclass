# Lesson 28 — SoundWire and Intel High Definition Audio (HDA)
## Multi-drop audio links, codec discovery, stream transport, DMA rings and silicon debug

**Curriculum:** SoC IP Masterclass — Basics to Silicon Engineering  
**Session:** 28 of 38  
**Suggested duration:** 60 minutes  
**Level:** Intermediate to advanced SoC/IP, RTL, validation and Linux audio engineering

> **Scope and source discipline.** This lesson studies two distinct digital-audio interconnect architectures. MIPI SoundWire is a low-pin-count, multi-drop audio peripheral bus. Intel High Definition Audio (HDA) is a PC-oriented controller/codec link and DMA architecture. They solve overlapping system problems but are not wire-compatible and should not be treated as two names for the same protocol. The complete current MIPI SoundWire specification is member-only; this lesson uses MIPI's public overview, public MIPI educational material, Linux's public implementation documentation and public vendor datasheets. Exact normative encodings and timing limits must be checked against the licensed revision used by a project.

---

## 1. Learning objectives and 60-minute plan

| Time | Topic | Outcome |
|---:|---|---|
| 0–6 min | History and design rationale | Explain why SoundWire and HDA exist |
| 6–17 min | SoundWire architecture | Understand two-wire multi-drop bus, device IDs, frames and ports |
| 17–27 min | SoundWire stream programming | Follow stream states, bank switching and clock/power behavior |
| 27–39 min | HDA architecture | Understand link signals, frame packets, codec verbs and widget topology |
| 39–48 min | HDA DMA and registers | Program CORB/RIRB, stream descriptors and BDL |
| 48–55 min | Integration and silicon debug | Diagnose clock, DMA, codec, pin and analog-path failures |
| 55–60 min | Exercises and interview review | Convert concepts into verification and bring-up tasks |

By the end, you should be able to explain an audio path from system memory or a DSP FIFO, through a DMA engine and digital audio link, into a codec, amplifier or microphone; distinguish bus-protocol failures from stream-format and analog-path failures; and build a focused pre-silicon and post-silicon validation plan.

## 2. Historical backstory: two different responses to audio-system pressure

### 2.1 SoundWire: reduce pins while supporting more audio peripherals

MIPI says SoundWire was introduced in 2014. It was designed for small, cost-sensitive audio peripherals in mobile and mobile-influenced systems: microphones, smart amplifiers, codecs and related devices. The public MIPI overview describes a two-wire clock-and-data multi-drop interface, low power, low EMI, configurable frame size, double-data-rate transfer, PCM/PDM support, multichannel streams and clock scaling.

The engineering problem was not simply “make I²S faster.” A board with several microphones, speakers, amplifiers and codecs can consume many clock/data pins if each device uses a separate I²S/PCM link. SoundWire shares a clock/data bus among multiple devices and time-multiplexes control and payload in frames. This is a documented architectural goal; claims about any particular vendor's internal design motivation would be speculation.

**Dated milestones**

- **2014:** MIPI identifies SoundWire as introduced.
- **2015:** Public MIPI educational material illustrates frame shapes, control-word placement and payload allocation.
- **2016–2017:** Linux SoundWire bus-driver work begins to appear publicly, exposing master/slave registration, device identification and stream-management abstractions.
- **September 2025:** MIPI lists SoundWire v1.3. MIPI states that DisCo information was moved into the SoundWire specification; the release description says this update does not add new protocol features.
- **July 2025:** MIPI lists SoundWire Device Class for Audio (SDCA) v1.1, intended to standardize host control of microphones, amplifiers and related devices.

**Design trade-offs**

- Two shared wires reduce pin count and routing compared with many point-to-point serial links.
- Multi-drop connectivity improves peripheral scaling but makes bus scheduling, device enumeration, loading and fault isolation more complex.
- DDR transfers use both data-clock edges, allowing useful payload rate without requiring the same rate increase in clock frequency.
- Configurable frame shapes and clock scaling allow the master to trade payload capacity, clock rate and power.
- PCM and PDM support allow both conventional audio samples and digital-microphone bitstreams to use the same physical link.
- A shared bus can couple device failures: a stuck or electrically damaged data line may affect multiple peripherals. Board topology and power sequencing therefore matter.

### 2.2 Intel HDA: replace the older PC AC'97 audio architecture

On **April 15, 2004**, Intel announced the final HDA v1.0 specification and explicitly positioned it as the successor to the aging AC'97 specification. Intel described higher bandwidth, multichannel audio, up to 192 kHz / 32-bit capabilities, improved array-microphone support, dynamic bandwidth allocation and a flexible codec architecture. Intel also reported participation by more than 80 companies in the specification effort.

The architectural response was a more discoverable controller/codec model with multiple streams, codec widgets, command/response transport, unsolicited events and DMA-backed cyclic buffers. The link is synchronous and isochronous: audio timing is predictable, but there is no per-packet flow-control handshake that can pause a sample stream after it has been scheduled.

**Dated milestones**

- **1997-era:** AC'97 became the common PC audio-codec architecture. Intel's 2004 release describes it as having been developed nearly a decade earlier.
- **January 2004:** Intel publicly discussed the next-generation HDA architecture under the development codename Azalia.
- **April 15, 2004:** Intel published HDA specification v1.0.
- **June 17, 2010:** Intel published HDA revision 1.0a, incorporating documented change notices and clarifications.

**Design trade-offs**

- A fixed synchronous link simplifies deterministic sample delivery and avoids asynchronous per-sample handshaking.
- Codec discovery and widget connection lists allow software to discover many codec topologies, but codec-specific quirks and BIOS pin configuration still affect real products.
- CORB/RIRB rings decouple software command submission from serial link activity; they introduce DMA, pointer, cache-coherency and overrun corner cases.
- Stream descriptors and BDLs support cyclic DMA with low CPU overhead; descriptor alignment and ownership must be respected.
- HDA was designed for PC platforms and a codec link, while SoundWire targets a broader small-peripheral multi-drop use case. Neither universally replaces the other.

### 2.3 What is documented versus interpretation?

| Statement | Classification |
|---|---|
| SoundWire was introduced in 2014 and MIPI lists v1.3 in September 2025 | Documented by MIPI |
| HDA v1.0 was released April 15, 2004 as an AC'97 successor | Documented by Intel |
| HDA's fixed synchronous link favors predictable sample delivery | Engineering interpretation grounded in the specified isochronous/no-flow-control link |
| SoundWire's shared two-wire bus can reduce board pin count | Documented feature and direct architectural consequence |
| A particular SoC vendor selected one bus because of an undocumented internal decision | Not asserted here |

---

## 3. SoundWire architecture

### 3.1 Purpose and system placement

SoundWire connects a SoundWire Master interface in the SoC to one or more SoundWire Slave interfaces in peripheral devices. Typical endpoints include:

- Audio codecs with ADCs and DACs.
- Digital microphones and microphone arrays.
- Smart amplifiers with telemetry and speaker-protection controls.
- Modem or communications audio devices.
- Devices that transport PCM audio, PDM audio or supported non-audio/control payloads.

A stream is a logical connection, not necessarily a dedicated physical wire. Linux's SoundWire documentation describes streams between system memory, DSP memory, FIFOs and codecs, and permits one stream to be distributed to multiple ports/devices.

### 3.2 Block-level architecture

```mermaid
flowchart LR
  CPU[CPU / Firmware] --> ASoC[ALSA / ASoC]
  DSP[Audio DSP] --> FIFO[Audio FIFO]
  DDR[System DDR] <--> DMA[Audio DMA]
  ASoC --> SWCORE[SoundWire bus / stream manager]
  DMA <--> SWCORE
  FIFO <--> SWCORE
  SWCORE --> MASTER[SoundWire Master IP]
  MASTER --> PADS[Clock + Data pads]
  PADS --> MIC[Digital microphone]
  PADS --> CODEC[Audio codec]
  PADS --> AMP[Smart amplifier]
  CODEC --> ANALOG[ADC / DAC / analog routing]
  AMP --> SPEAKER[Speaker]
  MIC --> PADS
```

The SoC master commonly contains:

1. Register/control interface to the SoC bus.
2. Command engine for SoundWire register reads/writes.
3. Frame generator and clock divider.
4. Device enumeration and status monitor.
5. Data-port/stream scheduler.
6. Port FIFOs or datapath adapters.
7. Interrupt, wake and error reporting.
8. Clock-stop, clock-scale and low-power control.
9. Optional DMA/FIFO connection to an audio hub or DSP.

A slave peripheral commonly contains:

1. SoundWire physical/link interface.
2. Device-ID and standard register block.
3. Control/status and interrupt registers.
4. One or more data ports.
5. PCM/PDM or other payload logic.
6. Peripheral-specific registers and analog/digital function blocks.
7. Power-state and wake logic.

### 3.3 Physical signals and topology

The basic bus has two shared signals:

| Signal | Typical source | Purpose |
|---|---|---|
| CLK | Master | Bus timing reference |
| DATA | Master or selected transmitting device, according to slot/direction | Control and payload bits |

The master owns bus timing. Multiple slaves share the link. The data line carries both control traffic and payload traffic in scheduled frame positions. It is not equivalent to a point-to-point I²S SD line: the frame and port configuration decide which device may source or consume particular payload bit positions.

Electrical limits, edge timing, pull/drive requirements, supported voltage and clock-stop sequences are revision- and implementation-specific. Use the selected MIPI specification and the endpoint datasheet for sign-off; do not infer pad electrical limits from a Linux driver.

### 3.4 Device identification and enumeration

A SoundWire slave exposes a **48-bit device identifier** through read-only device-ID registers. The identifier carries manufacturer/part identity and a mechanism to distinguish otherwise identical devices. The bus manager reads identity information and assigns a logical device number through the SoundWire enumeration procedure.

Practical distinctions:

- The device ID identifies the component; the assigned device number is the bus address used for subsequent transactions.
- Device IDs are scoped to a link in the software model; a multi-link controller also needs link/controller context.
- Firmware description (ACPI/Device Tree/platform data) is still important for physical topology, especially when devices may be powered off and therefore cannot respond during initial enumeration.
- Enumeration failure can be caused by power, reset, clock, wiring, device-ID response or bus-master initialization—not only by a bad codec driver.

Do not hard-code a universal device-number policy from one Linux kernel version. Reserved/group/broadcast assignments and implementation handling must be checked against the exact protocol revision and controller.

### 3.5 Frame shape, control word and payload

A SoundWire frame is organized as a two-dimensional matrix of bit slots, commonly described by rows and columns. Public MIPI educational material illustrates column counts such as 2, 4, 6, 8 and larger supported shapes, with the control word occupying the first 48 bit positions of column 0 in the illustrated frame model. Remaining available positions carry payload according to the configured transport.

Conceptually:

```text
One SoundWire frame
+----------------------+-------------------------------+
| Control / command    | Payload bit slots             |
| status / response    | PCM / PDM / supported data    |
+----------------------+-------------------------------+
       scheduled control       scheduled port channels
```

Important concepts:

- **Frame shape:** row/column geometry that defines available bit slots.
- **Control word:** carries bus control/status information.
- **Data port:** logical source/sink endpoint inside a master or slave.
- **Channel/bit-slot allocation:** maps stream channels into frame payload positions.
- **Transport parameters:** describe how a port's data is placed and consumed.
- **Clock scaling:** changes the clock rate to match bus capacity and power needs.
- **Banked configuration:** allows a new configuration to be programmed in an inactive bank and activated at a defined switch point.

The exact field encodings, legal frame shapes and timing limits are normative-spec matters. The public 2015 MIPI overview is useful for understanding the matrix concept, but it is not a substitute for the current licensed specification.

### 3.6 PCM and PDM transport

**PCM:** A stream contains discrete sample words. All channels in one Linux SoundWire stream are configured with the same sample rate and sample size. Channel mapping determines which port/slot carries each channel.

**PDM:** A digital microphone emits a high-rate one-bit density-modulated stream. A SoC decimator converts it into PCM samples. SoundWire can transport PDM payloads, but the decimator and clocking may live in a digital-microphone block or audio hub rather than in the SoundWire master itself.

Example: four PDM microphones each produce 3.072 Mbit/s raw payload.

[
4 	imes 3.072 = 12.288 	ext{Mbit/s}
]

This is raw microphone payload only. Add frame/control overhead and any other active streams before selecting a frame shape and clock. Do not assume the entire nominal bus line rate is available to PCM/PDM payload.

### 3.7 Data ports and stream mapping

A stream may use one port for multiple channels or multiple ports for separate channels. Linux documents examples where:

- One master port sends stereo to one slave port.
- A slave sends stereo capture data to the master.
- One stereo stream is distributed to two slaves, each consuming one channel.
- Two master ports feed one slave port.
- Multiple masters and slaves participate in a coordinated stream.

A sink may consume the same bit slots as another sink in supported topologies; source ports must not drive conflicting bit-slot allocations. The platform/machine driver often configures slot masks using the ASoC DAI TDM-slot API.

A practical mapping table should be maintained for each product:

| Stream | Direction | Channels | Master port | Slave port | Frame slots |
|---|---|---:|---:|---:|---|
| Playback 0 | SoC → amp L/R | 2 | DPn | DPm | slots A/B |
| Capture 0 | mic → SoC | 1 | DPx | DPy | slot C |
| Capture 1 | mic → SoC | 1 | DPx | DPz | slot D |
| Telemetry | amp → SoC | implementation-specific | DPt | DPt | allocated separately |

Do not copy port numbers or slot locations from another codec: they are endpoint capability and product-configuration dependent.

### 3.8 Stream lifecycle and bank switching

Linux's public SoundWire stream-management model provides a useful implementation example:

```mermaid
stateDiagram-v2
  [*] --> ALLOCATED
  ALLOCATED --> CONFIGURED
  CONFIGURED --> PREPARED
  PREPARED --> ENABLED
  ENABLED --> DISABLED
  DISABLED --> PREPARED
  DISABLED --> DEPREPARED
  PREPARED --> DEPREPARED
  DEPREPARED --> RELEASED
  RELEASED --> [*]
```

The key operations are:

1. **ALLOCATED:** create a stream runtime and record stream type/parameters.
2. **CONFIGURED:** attach master/slave runtime data, port numbers and channel masks.
3. **PREPARED:** calculate bus bandwidth, frame shape, clock frequency and transport parameters. Program the inactive configuration bank; preserve the already-active streams in that bank; initiate a bank switch; prepare ports.
4. **ENABLED:** configure the inactive bank with the new channel enables and all existing streams, then switch banks so the new stream becomes active at the coordinated boundary.
5. **DISABLED:** remove the stream's channel enables using an alternate bank and switch.
6. **DEPREPARED:** release port preparation and recalculate bus bandwidth/frame allocation.
7. **RELEASED:** release ports and stream runtime resources.

**Why bank switching matters:** If the master changed active frame geometry or port offsets in the middle of a frame, already-running audio streams could be corrupted. Programming an inactive bank and switching at a protocol-defined point lets the bus reconfigure while preserving active traffic. This is an architectural explanation of the documented Linux implementation flow, not a claim that every master uses identical internal registers.

### 3.9 SoundWire programming sequence

A generic master/codec sequence is:

1. Enable the relevant power domain and reference clock.
2. Deassert the peripheral reset in the required sequence.
3. Initialize master link registers and supported clock range.
4. Configure bus topology from firmware/platform data.
5. Run device discovery/enumeration and read device capabilities.
6. Bind the slave driver using vendor/part ID.
7. Configure codec-specific controls and power states.
8. Allocate the PCM/PDM stream.
9. Attach master/slave ports and channel masks.
10. Compute bandwidth/frame/clock/transport parameters.
11. Program inactive bank and perform the coordinated switch.
12. Prepare the ports.
13. Enable channel payload and switch bank.
14. Start DMA/FIFO flow at the intended audio trigger point.
15. On stop, disable ports, deprepare and release resources in a safe order.

A bus driver handles MIPI-defined registers and common bus management. A slave driver handles device-specific controls. Linux's SoundWire documentation explicitly separates master hardware operations from the bus layer and describes unique device IDs and stream states.

---

## 4. SoundWire clock, power, timing and performance

### 4.1 Clocking

The master generates the bus clock. A product may support multiple clock rates, clock scaling and clock-stop modes. Stream configuration must account for all currently active streams, not only the new stream being added.

Questions to answer in an integration review:

- Which PLL or audio clock root drives the SoundWire master?
- Is the master clock independent of the DSP/audio PLL?
- Can the clock be scaled while streams are active?
- Which clock-stop modes are supported by each slave?
- How is a wake event reported when the bus clock is stopped?
- Does the master preserve the active bank and stream state across retention?
- Is frame synchronization shared across multiple SoundWire links?

### 4.2 Bandwidth calculation

For PCM payload:

[
R_{payload}=N_{ch}	imes F_s	imes B_{sample}
]

Example: 8 channels, 96 kHz, 24-bit PCM:

[
8	imes 96,000	imes24=18.432 	ext{Mbit/s}
]

This is useful payload only. The selected frame shape must also carry control/status overhead and accommodate other streams. The usable payload depends on the clock, frame shape, port allocation and protocol overhead.

For a 4-channel, 48-kHz, 24-bit capture stream:

[
4	imes48,000	imes24=4.608 	ext{Mbit/s}
]

At the system-memory side, if samples are stored in 32-bit containers:

[
4	imes48,000	imes4=768,000 	ext{bytes/s}
]

The link payload uses 24 bits per sample; DMA memory traffic uses 32 bits per sample in this example. Never confuse wire bandwidth with memory bandwidth.

### 4.3 Clock-stop and power-state considerations

SoundWire supports low-power operation and clock management, but the exact legal transition sequence is device- and revision-dependent. Before stopping a clock:

- Quiesce or pause the stream according to the supported device capability.
- Ensure no pending command/response transaction is being abandoned.
- Put the slave and master into compatible states.
- Preserve or save the configuration required for resume.
- Ensure the wake/interrupt path remains powered.
- On resume, restore clock and bus state before re-enabling data ports.

A common failure is to gate the master clock because software believes the audio stream is idle while a codec still expects a frame, is holding a wake request, or has not completed a control transaction.

---

## 5. Intel High Definition Audio architecture

### 5.1 Purpose and system placement

HDA separates the host controller from one or more codec devices. The controller is usually integrated into a chipset/SoC or exposed as a PCI function. Codec devices provide ADC/DAC conversion, pin widgets, mixers, selectors, power controls and other audio functions.

```mermaid
flowchart LR
  CPU[CPU / OS audio stack] --> HDAREG[HDA controller registers]
  DDR[System memory] <--> DMA[HDA DMA engine]
  HDAREG --> CORB[CORB command ring]
  CORB --> LINK[HDA link controller]
  LINK --> RIRB[RIRB response ring]
  DMA <--> BDL[BDL / cyclic PCM buffers]
  LINK --> SDO[SDO: controller to codecs]
  SDI[SDI: codec to controller] --> LINK
  SDO --> CODEC[HDA codec]
  CODEC --> ANALOG[ADC / DAC / widgets / pins]
  ANALOG --> JACK[Headphone / speaker / mic]
  RIRB --> CPU
```

### 5.2 Link signals

| Signal | Direction | Purpose |
|---|---|---|
| BCLK | Controller → codec | 24.00-MHz link clock |
| SYNC | Controller → codec | 48-kHz frame sync and outbound stream-tag signaling |
| SDO | Controller → codecs | Shared/bussed serial output data |
| SDI | Codec → controller | Point-to-point serial input data; controller has a weak pull-down |
| RST# | Controller → codec | Active-low link reset |

The HDA specification describes a controller-synchronous, purely isochronous link with no flow control and a 48-kHz framing period. At the nominal 24-MHz BCLK:

[
T_{frame}=1/48,000=20.8333 mu s
]

There are 500 BCLK periods in a 48-kHz frame. Outbound data is double-pumped, giving 1000 outbound bit times per frame; inbound data is single-pumped, giving 500 inbound bit times per frame. The specification lists 48 Mbit/s outbound per SDO and 24 Mbit/s inbound per SDI, before accounting for command/control and stream framing.

### 5.3 HDA frame and stream packet

An HDA frame contains command/response information and zero or more stream packets, with unused space filled by null fields.

A stream packet contains:

- A stream tag identifying the stream.
- One or more sample blocks.
- Each sample block contains one sample for every channel in the stream.
- Padding may be required for inbound packet byte alignment, such as a 20-bit mono sample padded to 24 bits.

Outbound stream tags are conveyed through SYNC and identify the following SDO sample data. An inbound stream tag is 10 bits: a 4-bit stream ID and 6-bit data-length field, followed by the associated sample block(s).

This is a link framing mechanism, not an Ethernet-like packet with a destination address and CRC. The stream descriptor determines sample format and cadence; the link multiplexes stream packets into fixed-rate frames.

### 5.4 Codec topology and verbs

The HDA codec is discoverable through function groups and widgets. Common widget types include:

- Audio input converter (ADC).
- Audio output converter (DAC).
- Mixer.
- Selector.
- Pin complex.
- Power widget.
- Volume/amp widget.
- Vendor-defined widgets.

A connection-list capability describes signal routing between widgets. Software discovers codec vendor/device identity, function groups, widgets, pin defaults and connection lists, then configures a route.

Codec verbs are 32-bit commands. The controller transports the command; the codec interprets the verb and returns a response where applicable. Verb encodings have different layouts depending on the command family, so do not assume one universal verb/parameter split.

**Example conceptual path:**

```text
Playback:
PCM buffer → HDA output stream DMA → SDO stream tag/sample block
→ codec DAC converter → mixer/selector → pin widget → amplifier → speaker

Capture:
Microphone → codec pin widget → selector/mixer → ADC converter
→ SDI stream packet → HDA input stream DMA → PCM buffer
```

A digital link can be perfectly functional while the analog route is muted, the pin widget is misconfigured, the external amplifier is disabled or the jack-retasking path is wrong.

---

## 6. HDA controller registers and DMA programming

### 6.1 Global register map (selected offsets)

The Intel HDA specification defines a memory-mapped controller register block. Important selected offsets are:

| Offset | Register | Purpose |
|---:|---|---|
| 0x00 | GCAP | Global capabilities |
| 0x08 | GCTL | Global control/reset |
| 0x0C | WAKEEN | Wake enable |
| 0x0E | STATESTS | Codec state/status |
| 0x20 | INTCTL | Interrupt control |
| 0x24 | INTSTS | Interrupt status |
| 0x30 | WALCLK | 32-bit wall clock |
| 0x38 | SSYNC | Stream synchronization |
| 0x40–0x4E | CORB registers | Command ring base, pointers, control, status and size |
| 0x50–0x5E | RIRB registers | Response ring base, pointers, control, status and size |
| 0x60–0x68 | Immediate command registers | Optional immediate command path |
| 0x70–0x74 | DPLBASE / DPUBASE | DMA position buffer base |
| 0x80 onward | Stream descriptors | Per-stream control, status, position, format and BDL pointer |

Always use the controller's reported capabilities and the exact spec revision. Some optional features may be absent.

### 6.2 CORB — Command Output Ring Buffer

CORB is a circular memory buffer containing 32-bit codec verbs. The software producer advances CORBWP; hardware fetches entries and advances CORBRP.

Key rules from the HDA specification:

- CORB starts on a 128-byte boundary.
- The ring can support up to 256 entries, subject to advertised size capability.
- Each command entry is 4 bytes.
- Software writes the command(s), performs required DMA visibility/order operations, then updates CORBWP.
- Software must not overwrite entries that hardware has not fetched.
- Reset and enable sequencing must be followed.

### 6.3 RIRB — Response Input Ring Buffer

RIRB is written by controller DMA and read by software.

- Each entry is 64 bits (8 bytes).
- It contains the codec's 32-bit response plus controller metadata such as codec identity and solicited/unsolicited indication.
- It can contain solicited command responses and unsolicited codec events.
- Hardware maintains the write pointer; software maintains its consumed position.
- Overrun means responses may be dropped. RIRBOIS/RIRB status must be diagnosed and cleared as specified.
- RIRB starts on a 128-byte boundary and its DMA memory must obey the system's coherency requirements.

A common driver bug is to treat every RIRB entry as a response to the most recently issued command. Unsolicited events can arrive independently; software must distinguish them.

### 6.4 BDL — Buffer Descriptor List

The HDA BDL describes pieces of the cyclic PCM buffer.

The specification states:

- At least two BDL entries and up to 256 entries.
- BDL base aligned to 128 bytes.
- Each BDLE is 16 bytes.
- Each BDLE contains the buffer address, buffer length and interrupt-on-completion indication.
- The described buffers start on 128-byte boundaries and their lengths are an integer number of words.
- Do not modify the BDL while the stream RUN bit is set.

Conceptual BDLE:

| Field | Meaning |
|---|---|
| Buffer address | DMA address of this segment |
| Length | Number of bytes in the segment |
| IOC | Request interrupt on completion |

### 6.5 Stream descriptor registers

Each stream descriptor has fields for:

- CTL: stream reset, RUN, stream tag and interrupt control.
- STS: stream status and error/interrupt indications.
- LPIB: link position in current buffer.
- CBL: cyclic buffer length.
- LVI: last valid BDL index.
- FIFOS: FIFO size/capability.
- FMT: sample rate, base rate, multiplier/divisor, sample width and channel count.
- BDPL/BDPU: BDL DMA address.

The exact bit positions and reset semantics must be taken from the HDA revision and controller programming guide.

### 6.6 HDA programming sequence

A robust generic initialization sequence is:

1. Map controller registers and read GCAP/version/capabilities.
2. Bring controller and link clocks/power domains up.
3. Assert/deassert global reset using the required handshake; wait for reset completion.
4. Observe codec state/status and allow codec initialization/address assignment.
5. Allocate CORB and RIRB memory with required alignment and DMA mapping.
6. Stop the rings before changing base/size registers.
7. Program ring base addresses and supported sizes.
8. Reset CORB/RIRB pointers and verify completion.
9. Enable CORB and RIRB DMA and response interrupts.
10. Issue codec verbs to discover vendor ID, function groups, widgets, pin defaults and connection lists.
11. Configure power, converter format, routing, pin widget, amplifier and jack state.
12. Allocate BDL and PCM cyclic buffers; map them for DMA.
13. Program stream tag, format, CBL, LVI and BDL pointer while RUN is clear.
14. Synchronize/clean descriptor and sample memory as required by the platform.
15. Enable the stream RUN bit and verify it becomes active.
16. Monitor LPIB or DMA position buffer, FIFO status and interrupts.
17. On stop, clear RUN and wait for the hardware to stop at a legal frame boundary before freeing or reusing memory.

**Ordering matters:** The controller must not fetch stale descriptors. A CPU memory barrier alone does not clean a non-coherent cache; use the DMA API and platform-specific coherency rules.

---

## 7. HDA timing, bandwidth and synchronization calculations

### 7.1 Frame timing

At 48 kHz:

[
T_{frame}=20.8333 mu s
]

At 24 MHz BCLK:

[
24,000,000/48,000=500 	ext{BCLK periods/frame}
]

The link uses double-pumped outbound signaling and single-pumped inbound signaling. Intel's published capabilities list 48 Mbit/s per SDO outbound and 24 Mbit/s per SDI inbound.

### 7.2 PCM payload example

8 channels × 96 kHz × 24 bits:

[
8	imes96,000	imes24=18.432 	ext{Mbit/s}
]

This is below the nominal 48-Mbit/s outbound rate of one SDO, before stream tags, control and other traffic. The actual stream configuration must also satisfy codec and controller payload capabilities.

Stereo, 192 kHz, 32-bit:

[
2	imes192,000	imes32=12.288 	ext{Mbit/s}
]

### 7.3 DMA buffer example

4 channels × 96 kHz, stored in 32-bit containers:

[
4	imes96,000	imes4=1,536,000 	ext{bytes/s}
]

For a 4-ms ALSA period:

[
1,536,000	imes0.004=6,144 	ext{bytes/period}
]

This is a useful starting point for FIFO sizing and interrupt-rate analysis. The actual buffer period, number of periods and DMA burst size are platform choices.

### 7.4 Wall clock and stream position

HDA provides a 32-bit wall-clock counter incremented at the link bit-clock rate. At nominal 24 MHz, wrap occurs in approximately:

[
2^{32}/24,000,000approx178.96 	ext{s}
]

The wall clock can help correlate streams and timestamps within a system. It is not a substitute for an indefinitely monotonic software clock; account for wraparound.

---

## 8. Linux software integration

### 8.1 SoundWire with ALSA/ASoC

Linux separates:

- SoundWire bus core.
- Master/controller driver.
- Slave device and codec driver.
- ASoC DAI and machine/card topology.
- DMA/audio-hub platform driver.

The bus core handles standard MIPI registers and stream-management operations. The master driver implements controller-specific message transfer, clock setup and port operations. The slave driver handles vendor-specific device functions, commonly through regmap.

Typical ASoC flow:

1. Discover master and slave devices from ACPI/Device Tree.
2. Match slave by device ID.
3. Allocate a stream in startup.
4. Add master/slave and port configuration during hardware-parameter setup.
5. Prepare stream, compute bandwidth and program banked configuration.
6. Enable stream at trigger/start.
7. Disable/deprepare/release on stop/free.

Linux SoundWire stream state is a software framework model; it should not be confused with a single universal RTL state machine inside every vendor controller.

### 8.2 HDA with ALSA

The Linux HD-audio stack includes controller transport, codec parsing, PCM stream management, mixer controls and codec-specific fixups. The codec proc file is valuable because it reports vendor/device IDs, widget types, capabilities and topology information.

Useful debug interfaces and tools include:

- /proc/asound/card*/codec#*
- hda-verb
- hda-analyzer
- ALSA info collection
- Linux HDA tracepoints such as command-send, response-get, bus-reset and unsolicited-event traces

The Linux HD-audio documentation specifically discusses DMA-position problems, codec fixups, external amplifier enable, capture mixer setup, power-save click/pop behavior and tracepoints.

---

## 9. SoC integration dependencies

### 9.1 Clocks and resets

For both interfaces, document:

- Audio PLL/reference clock source.
- Link clock divider and allowed frequency changes.
- Clock-domain crossings between APB/AXI, audio DMA, DSP and link clock.
- Reset assertion/deassertion order.
- Whether codec reset is shared or independent.
- Wake/interrupt path availability during low power.
- Retention requirements for device IDs, stream state and codec register state.

Never synchronize a multi-bit audio sample bus with independent two-flop synchronizers per bit. Use a proper asynchronous FIFO or a protocol-safe clock-domain bridge.

### 9.2 DMA and memory coherency

Audio DMA is latency-sensitive even when bandwidth is modest.

Check:

- DMA address width and IOMMU translation.
- Descriptor and buffer alignment.
- Cache clean/invalidate requirements.
- Producer/consumer ownership.
- AXI burst length and outstanding transactions.
- FIFO watermarks and backpressure.
- Interrupt moderation versus period deadlines.
- Memory QoS under CPU/GPU/display traffic.

For HDA, CORB, RIRB, BDL and PCM buffers are all DMA-visible structures. For SoundWire, the DMA may be in an audio hub/DSP path rather than inside the SoundWire master itself.

### 9.3 Pinmux and board-level considerations

SoundWire needs its clock/data pins configured to the correct function and voltage domain. HDA requires correct link routing and reset/clock connectivity. In both cases:

- Verify pad mux ownership.
- Verify I/O voltage compatibility.
- Check reset pull behavior and sequencing.
- Inspect signal integrity and edge quality.
- Confirm codec/amp power rails and analog supplies.
- Validate speaker-amplifier enable, EAPD/GPIO and mute sequencing.

---

## 10. Common silicon and RTL failure modes

| Symptom | Likely causes | First evidence to collect |
|---|---|---|
| SoundWire slave not enumerated | Clock/reset/power, topology, device-ID read failure, wrong link | CLK/DATA capture, reset waveform, master status, firmware topology |
| Slave enumerates but no audio | Port direction/slot mismatch, stream not enabled, wrong sample format | Port registers, stream state, frame decode |
| Existing stream glitches when adding another | Incorrect bank-switch sequence or active-stream parameters not preserved | Bank status, switch completion, active-port map |
| Capture data is all zeros | PDM/PCM mode mismatch, wrong source port, decimator clock or channel map | Mic clock, port status, DMA buffer |
| SoundWire clock-stop resume fails | Unsupported mode, wake path not retained, restore sequence wrong | Clock-stop status, wake IRQ, device state |
| HDA codec absent | Reset/link clock, SDI connect/address sequence, codec power | RST#, BCLK, SYNC, SDI, STATESTS |
| CORB commands stop progressing | Ring pointer, DMA mapping, alignment, bus-master or cache issue | CORBWP/CORBRP, CORBSTS, DMA fault |
| RIRB overrun | Software not consuming responses, interrupt loss, DMA stalled | RIRBWP, software RP, RIRBSTS, IRQ count |
| HDA stream underrun/overrun | BDL, CBL/LVI, FIFO, DMA latency or memory coherency | LPIB, stream status, DMA trace, FIFO state |
| DMA position jumps or stalls | Position-buffer coherency or LPIB implementation issue | Compare LPIB with position buffer and DMA trace |
| Digital samples valid but no speaker output | Codec route, mute, pin widget, EAPD, external amp/power | Codec widgets/verbs, GPIO, amp rail, analog output |
| Pop/click on resume | Power sequencing, mute ramp, bias/amp sequencing | Power-state trace and analog scope capture |

---

## 11. Pre-silicon verification plan

### 11.1 SoundWire verification

**Directed tests**

- Reset and enumeration with one and multiple slaves.
- Duplicate part IDs with distinct unique device IDs.
- Slave absent, powered off, late power-up and re-enumeration.
- Register read/write and broadcast control.
- PCM playback and capture.
- PDM capture with multiple microphones.
- Multiple streams sharing a frame.
- Channel mask and source/sink port allocation.
- Dynamic frame/clock reconfiguration.
- Alternate-bank programming and switch at a safe boundary.
- Clock stop, wake and resume.
- Slave interrupt/status notification.
- Bus error and recovery injection.

**Assertions and checks**

- No two source ports drive the same payload slot simultaneously.
- A port is not enabled before required preparation succeeds.
- A bank switch only commits a fully programmed legal configuration.
- Active streams remain configured across an unrelated stream addition/removal.
- Stream payload sample count matches the programmed sample interval.
- Reset and clock-stop transitions do not create unintended payload.
- Every accepted command receives the expected completion/error behavior within the applicable timeout.

### 11.2 HDA verification

**Directed tests**

- Global reset and codec connect/address assignment.
- One and multiple codec responses.
- CORB empty/full/wrap and pointer reset.
- RIRB solicited and unsolicited responses.
- RIRB overrun and interrupt threshold.
- Codec verb read/write and malformed command handling.
- Widget discovery and connection-list traversal.
- Playback/capture stream start/stop.
- BDL with minimum and maximum supported entries.
- BDL boundary, alignment and IOC interrupt cases.
- 44.1-kHz and 48-kHz sample-rate families.
- 20-bit sample padding and multichannel streams.
- Position-buffer and LPIB consistency.
- DMA starvation and backpressure.
- Controller/link reset while streams are active.

**Assertions and checks**

- CORB DMA never fetches beyond the published producer pointer.
- RIRB write pointer only advances when a response is committed.
- RIRB overrun is reported and status is cleared with correct W1C semantics.
- BDL is not modified while RUN is active.
- Stream RUN is not asserted before all required descriptor/format fields are valid.
- DMA never writes outside the programmed cyclic buffer.
- Stream stop completes according to the specified frame-boundary behavior.
- Codec responses are associated with the correct codec and solicited/unsolicited class.

### 11.3 Coverage model

Cross at least these dimensions:

| Dimension | Example bins |
|---|---|
| Direction | Playback / capture |
| Sample rate | 44.1 / 48 / 96 / 192 kHz where supported |
| Width | 16 / 20 / 24 / 32 bits |
| Channels | Mono / stereo / 4 / 6 / 8 / endpoint maximum |
| Stream count | 1 / 2 / maximum supported |
| Power state | Active / idle / clock-stop / suspend / resume |
| DMA | Coherent / non-coherent / IOMMU / boundary split |
| Errors | Timeout / FIFO error / link reset / overrun / missing endpoint |

---

## 12. Post-silicon bring-up playbook

### 12.1 SoundWire bring-up order

1. Confirm rails and reset at the peripheral.
2. Confirm master clock and data pin mux.
3. Capture CLK/DATA with an oscilloscope or protocol-capable analyzer.
4. Read master link status and error counters.
5. Run enumeration and record the 48-bit device ID.
6. Read standard capabilities and verify driver match.
7. Read/write a harmless codec register.
8. Configure one low-rate mono stream.
9. Verify frame/port allocation and bank switch.
10. Capture PCM/PDM data into memory and inspect sample progression.
11. Add channels and concurrent streams one at a time.
12. Test clock scaling, suspend/resume and wake.
13. Characterize across voltage/temperature and multiple devices/cable/board conditions.

### 12.2 HDA bring-up order

1. Verify controller PCI/SoC discovery and BAR/register mapping.
2. Verify controller clock and reset handshake.
3. Scope BCLK, SYNC, SDO, SDI and RST#.
4. Confirm codec connect and address assignment.
5. Read codec vendor/device ID using a verb.
6. Initialize CORB/RIRB and verify pointer movement.
7. Read widget topology and pin defaults.
8. Configure a simple headphone route before a complex speaker path.
9. Program one output stream and verify BDL/LPIB progression.
10. Capture loopback or microphone data for input validation.
11. Validate unsolicited jack events.
12. Add multichannel and high-rate streams.
13. Test runtime PM, suspend/resume and repeated cold boots.
14. Correlate digital samples with analog output, amplifier enable and power rails.

### 12.3 Useful Linux commands

```bash
# Audio cards and devices
cat /proc/asound/cards
aplay -l
arecord -l

# ALSA PCM and codec information
cat /proc/asound/pcm
cat /proc/asound/card0/codec#0

# Capture/playback capability information
aplay --dump-hw-params -D hw:0,0 /dev/zero

# Collect system and driver information
dmesg | grep -Ei 'soundwire|hda|codec|snd|audio'
alsa-info.sh --no-upload

# Trace HDA events where the kernel exposes these tracepoints
mount -t tracefs nodev /sys/kernel/tracing 2>/dev/null || true
echo 1 > /sys/kernel/tracing/events/hda/enable
cat /sys/kernel/tracing/trace
```

Device numbers and card names vary. Do not assume card0 or codec#0 is the target on every platform.

---

## 13. Practical case study: four microphones, two amplifiers and a DSP

**System requirements**

- Four digital microphones.
- Two smart speaker amplifiers.
- 48-kHz, 24-bit PCM capture/playback.
- DSP performs noise reduction and echo cancellation.
- SoC DDR stores diagnostic recordings.
- Low-power always-listening capture.

**SoundWire architecture**

- One SoundWire master connects to the microphones and amplifiers.
- Microphones expose PDM or supported PCM data ports.
- Amplifiers receive playback streams and may return telemetry.
- Device IDs identify the actual endpoint components.
- Frame/port configuration maps each microphone channel and amplifier channel.
- The audio hub/DSP decimates PDM when needed and manages DMA.

**Raw PCM capture payload after decimation**

[
4	imes48,000	imes24=4.608 	ext{Mbit/s}
]

**Stereo playback payload**

[
2	imes48,000	imes24=2.304 	ext{Mbit/s}
]

Combined useful PCM payload is 6.912 Mbit/s, excluding control/framing overhead and any additional telemetry/PDM streams.

**Validation sequence**

1. Enumerate each endpoint and verify its identity.
2. Read each device's supported port and sample capabilities.
3. Bring up one microphone at a time.
4. Confirm channel order and polarity using known acoustic stimulus.
5. Bring up one amplifier and verify a low-level sine wave.
6. Add the second amplifier and check for slot collision.
7. Start DSP processing and validate latency.
8. Enable always-listening low-power mode.
9. Trigger wake and verify the first post-wake samples are not truncated.
10. Run long-duration capture/playback and inspect drift, glitches and FIFO counters.

**HDA comparison**

On a PC-style platform, an HDA controller would instead use stream descriptors and BDL DMA for PCM streams, CORB/RIRB for codec verbs and a discoverable widget topology for routing. It is a useful architecture for understanding DMA-based audio links, but it is not a substitute for the SoundWire multi-drop device bus in the above mobile-style topology.

---

## 14. Interview questions

1. Why was SoundWire introduced when I²S and TDM already existed?
2. What are the two physical SoundWire signals and who controls the bus clock?
3. What does the 48-bit SoundWire device ID represent?
4. Why is a device ID different from an assigned bus device number?
5. Explain the SoundWire frame-shape concept.
6. What is the role of the control word?
7. What is a SoundWire data port?
8. How do you map a stereo stream across two slave devices?
9. Why does SoundWire use banked configuration and bank switching?
10. What is the difference between PCM and PDM transport?
11. How do you calculate payload bandwidth for an eight-channel stream?
12. What is the difference between SoundWire bus core and master driver responsibilities in Linux?
13. Why did Intel introduce HDA as an AC'97 successor?
14. What are BCLK, SYNC, SDO, SDI and RST#?
15. Why is HDA described as isochronous and without flow control?
16. What are CORB and RIRB?
17. Why is an RIRB entry 64 bits when the codec response is 32 bits?
18. What is an unsolicited response?
19. What is a BDL and why does it need at least two entries?
20. What is the role of CBL, LVI, LPIB and RUN?
21. How can DMA cache coherency corrupt audio while the link waveform looks correct?
22. How would you debug a codec that enumerates but produces no sound?
23. How do you distinguish a digital stream failure from a pin-widget or amplifier failure?
24. Why can runtime power management cause audible pops?
25. How would you validate simultaneous capture and playback across suspend/resume?

---

## 15. Hands-on labs

### Lab 1 — SoundWire topology and enumeration model

Create a small software model with one master, two microphones and two amplifiers. Store each endpoint's 48-bit ID, assigned logical address, supported ports and capabilities. Implement a discovery report and negative tests for absent devices and duplicate IDs.

**Deliverable:** topology table, enumeration log and failure-injection results.

### Lab 2 — Frame/slot bandwidth calculator

Write a Python or spreadsheet calculator that accepts sample rate, channels, sample width, number of streams and framing overhead assumptions. Compare 48-kHz stereo, 96-kHz eight-channel and four-microphone PDM cases.

**Deliverable:** payload calculation, overhead budget and selected clock/frame assumptions.

### Lab 3 — SoundWire stream lifecycle model

Model ALLOCATED → CONFIGURED → PREPARED → ENABLED → DISABLED → DEPREPARED → RELEASED. Add an alternate bank and verify that adding a second stream does not alter the active stream's slot mapping before the bank switch.

**Deliverable:** state-transition coverage and assertions.

### Lab 4 — HDA CORB/RIRB ring simulator

Implement a circular CORB with 32-bit entries and RIRB with 64-bit entries. Add producer/consumer pointers, wraparound, reset and overrun behavior. Inject unsolicited events between solicited responses.

**Deliverable:** ring trace and overrun test.

### Lab 5 — HDA BDL and PCM DMA simulator

Create at least two 16-byte BDLEs, a cyclic buffer and a stream descriptor model. Simulate playback and capture, LPIB progression, IOC interrupts and RUN stop at a frame boundary.

**Deliverable:** DMA trace, buffer ownership checks and boundary assertions.

### Lab 6 — Real Linux audio debug

On a Linux machine with HDA or SoundWire hardware, collect codec identity, widget topology, PCM capabilities, kernel logs and ALSA information. Trace codec commands and responses where supported. Compare headphone, speaker and microphone paths.

**Deliverable:** a bring-up report separating link, DMA, codec-routing and analog-power evidence.

---

## 16. RTL and verification starter patterns

These are conceptual properties; adapt signal names, reset polarity and protocol timing to the selected implementation.

### SoundWire stream/bank safety

```systemverilog
// A bank switch must not be accepted until the inactive
// configuration has been completely written and validated.
property bank_switch_requires_valid_config;
  @(posedge bus_clk) disable iff (!rst_n)
    bank_switch_req |-> inactive_bank_valid;
endproperty
assert property (bank_switch_requires_valid_config);

// A source port must not be enabled with an illegal slot map.
property enabled_port_has_legal_slots;
  @(posedge bus_clk) disable iff (!rst_n)
    port_enable |-> slot_map_legal;
endproperty
assert property (enabled_port_has_legal_slots);
```

### HDA DMA safety

```systemverilog
// The BDL programming interface is locked while the stream runs.
property no_bdl_update_while_running;
  @(posedge hda_clk) disable iff (!rst_n)
    stream_run |-> !bdl_write;
endproperty
assert property (no_bdl_update_while_running);

// A stream cannot start before descriptor programming completes.
property run_requires_valid_bdl;
  @(posedge hda_clk) disable iff (!rst_n)
    run_set |-> bdl_valid && format_valid && buffer_valid;
endproperty
assert property (run_requires_valid_bdl);
```

### HDA ring invariants

- CORB read pointer advances only after a command is fetched.
- CORB write pointer is never advanced over uninitialized entries.
- RIRB write pointer advances only after a valid response entry is committed.
- RIRB overrun sets status and does not silently masquerade as a successful response.
- Pointer reset is only performed with the corresponding DMA engine stopped.
- DMA-visible memory is aligned and mapped to the address space seen by the controller.

---

## 17. Debug decision trees

### SoundWire: no capture samples

```mermaid
flowchart TD
  A[No capture samples] --> B{Slave enumerated?}
  B -- No --> C[Check rails, reset, CLK/DATA, device ID and topology]
  B -- Yes --> D{Port configured and prepared?}
  D -- No --> E[Check stream state, port direction, channel mask and bank switch]
  D -- Yes --> F{Data visible on bus?}
  F -- No --> G[Check frame shape, slot allocation, clock and slave source]
  F -- Yes --> H{DMA buffer changes?}
  H -- No --> I[Check FIFO, DMA request, IOMMU, cache and address mapping]
  H -- Yes --> J[Check PDM decimation, channel order and PCM format]
```

### HDA: codec detected but playback silent

```mermaid
flowchart TD
  A[Codec detected, no sound] --> B{CORB/RIRB works?}
  B -- No --> C[Check ring base, pointers, DMA and reset]
  B -- Yes --> D{Stream DMA advances?}
  D -- No --> E[Check BDL, CBL, LVI, RUN, FIFO and IOMMU]
  D -- Yes --> F{SDO stream data present?}
  F -- No --> G[Check stream tag, format and link payload]
  F -- Yes --> H{Codec route enabled?}
  H -- No --> I[Check widgets, connection list, pin config and amp verbs]
  H -- Yes --> J[Check EAPD/GPIO, external amp rail, mute and analog path]
```

---

## 18. Review checklist for an IP design review

### SoundWire
- [ ] Current MIPI specification revision and licensed requirements identified.
- [ ] Master/slave topology and firmware description reviewed.
- [ ] Device-ID discovery and address assignment verified.
- [ ] Legal frame shapes and bandwidth budget calculated.
- [ ] Data-port/channel allocation documented.
- [ ] Bank-switch behavior verified with active streams.
- [ ] Clock-stop, wake and resume sequences reviewed.
- [ ] PDM/PCM paths and DMA placement documented.
- [ ] CDC/RDC, reset and low-power checks complete.
- [ ] Pre-silicon and post-silicon failure recovery defined.

### HDA
- [ ] HDA revision and optional capabilities identified.
- [ ] Link signals and clock/reset sequence verified.
- [ ] Codec discovery and widget topology captured.
- [ ] CORB/RIRB alignment, size and pointer behavior verified.
- [ ] Unsolicited response handling implemented.
- [ ] BDL alignment, entry count and IOC behavior verified.
- [ ] DMA coherency and IOMMU mapping reviewed.
- [ ] Stream format, tag, CBL, LVI and RUN sequence verified.
- [ ] LPIB/position-buffer behavior characterized.
- [ ] Analog pin, EAPD and external amplifier sequencing tested.

---

## 19. Normative specifications, implementation examples and references

### Normative / primary architecture references

1. **MIPI SoundWire specification overview** — MIPI lists SoundWire v1.3 (September 2025), describes the two-wire multi-drop architecture, DDR, frame configurability, PCM/PDM, clock scaling and use cases. The complete member specification is required for normative field encodings and electrical/timing sign-off.  
   https://www.mipi.org/specifications/soundwire

2. **MIPI SoundWire Device Class for Audio (SDCA)** — MIPI lists SDCA v1.1 (July 2025), a device-class specification for standardized host control of SoundWire microphones, amplifiers and related devices.  
   https://www.mipi.org/specifications/mipi-soundwire-device-class-audio

3. **Intel High Definition Audio Specification, Revision 1.0a, June 17, 2010** — primary source for link signals, controller registers, CORB/RIRB, BDL, stream descriptors and codec transport.  
   https://www.intel.com/content/dam/www/public/us/en/documents/product-specifications/high-definition-audio-specification.pdf

4. **Intel, April 15, 2004 — HDA final specification announcement** — dated history and design context for the AC'97 successor.  
   https://www.intel.com/pressroom/archive/releases/2004/20040415tech.htm

### Public implementation and software references

5. **Linux SoundWire stream documentation** — stream topology, port mapping, stream states and alternate-bank configuration.  
   https://docs.kernel.org/driver-api/soundwire/stream.html

6. **Linux SoundWire subsystem summary** — master/slave registration, 48-bit device ID, bus responsibilities and driver separation.  
   https://docs.kernel.org/driver-api/soundwire/summary.html

7. **MIPI SoundWire overview webinar (2015)** — public frame-shape and control-word educational material.  
   https://www.mipi.org/hubfs/Webinars/MIPI-SoundWire-Overview-2015.pdf

8. **Linux HD-Audio documentation** — controller/codec troubleshooting, DMA-position issues, codec fixups, power saving and tracepoints.  
   https://docs.kernel.org/sound/hd-audio/index.html  
   https://docs.kernel.org/sound/hd-audio/notes.html

9. **Intel 800 Series PCH public datasheet, SoundWire interface** — an example of a modern PC chipset exposing SoundWire interfaces and device-class support. This is an implementation example, not a generic protocol requirement.  
   https://edc.intel.com/content/www/us/en/design/products/platforms/details/arrow-lake-s/800-series-chipset-family-platform-controller-hub-pch-datasheet-volume/

### How to use the references

- Treat the MIPI member specification and Intel HDA specification as the authority for normative protocol/register requirements.
- Treat Linux documentation as the software framework and implementation model, not as a replacement for the protocol specification.
- Treat chipset datasheets and codec datasheets as implementation-specific capabilities.
- Label all calculated bandwidths as payload estimates unless framing, control, clock tolerance and physical overhead are explicitly included.

---

## 20. Session summary

SoundWire and HDA both connect digital audio processing to codecs, but their architecture differs:

| Dimension | SoundWire | Intel HDA |
|---|---|---|
| Primary context | Mobile, embedded, PC peripherals | PC controller/codec link |
| Physical topology | Two-wire multi-drop | Controller-to-codec link with shared SDO and codec SDI paths |
| Clocking | Master clock with scaling/low-power modes | Fixed nominal 24-MHz BCLK and 48-kHz frame |
| Discovery | 48-bit device ID and enumeration | Codec connect/address and codec identity/verb discovery |
| Payload model | Frame/port/bit-slot allocation | Stream tags and sample blocks in fixed frames |
| Control | SoundWire control/status transactions | Codec verbs over command/response channel |
| DMA | Often audio hub/DSP/platform dependent | Controller stream descriptors and BDL |
| Reconfiguration | Banked configuration and synchronized switch | Stream descriptor and codec programming |
| Software | Linux SoundWire bus + ASoC | Linux HD-audio core + ALSA |

The key silicon-engineering lesson is that **a working audio link does not prove a working audio path**. Validate, independently and in order: power/reset/clock, endpoint discovery, control transactions, stream configuration, port/slot or stream-tag mapping, DMA/FIFO movement, codec routing, amplifier control and analog output/input quality.

**Next session: Lesson 29 — Display Controller Architecture: planes, timing generator, blending, memory fetch, bandwidth, underflow, DSI/DP and silicon validation.**
