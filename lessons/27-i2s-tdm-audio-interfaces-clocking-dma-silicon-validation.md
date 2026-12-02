# Lesson 27 — I²S and TDM Audio Interfaces
## Framing, clocks, slot maps, sample packing, DMA, Linux ASoC and silicon validation

**Curriculum:** SoC IP Masterclass — Basics to Silicon Engineering  
**Session:** 27 of 38  
**Estimated study time:** 60 minutes, plus six practical labs  
**Primary perspective:** SoC audio-controller RTL, integration, driver bring-up, post-silicon validation and characterization  
**Reference date:** 2 December 2026

---

## Learning outcomes

By the end of this lesson, you should be able to:

1. Explain why Philips developed I²S and what problem its three-wire synchronous serial interface solved.
2. Distinguish I²S, left-justified, right-justified, PCM-style framing and TDM. Do not assume they are interchangeable protocol names.
3. Read BCLK, WS/LRCLK/FSYNC and SD waveforms, including the defining one-bit I²S delay.
4. Separate the clock-controller role from the data-transmitter and data-receiver roles.
5. Calculate BCLK, MCLK, frame duration, payload bandwidth, DMA buffer size and interrupt cadence.
6. Explain sample width versus slot width, channel masks, slot maps, sign extension and wire packing.
7. Trace an audio sample from an ALSA PCM buffer through DMA, FIFO, serializer and codec DAC—and reverse the path for capture.
8. Identify the clock, reset, power, pinmux, CDC, DMA and software dependencies of an SoC audio interface.
9. Build a verification plan and diagnose channel swaps, one-bit shifts, truncation, FIFO underruns, clock-rate errors and audible noise.
10. Distinguish the I²S normative interface definition from vendor-specific TDM modes and register implementations.

## One-hour lesson plan

| Time | Topic |
|---:|---|
| 0–5 min | Historical context and interface purpose |
| 5–13 min | I²S signals, roles and waveform |
| 13–22 min | I²S variants and TDM framing |
| 22–30 min | Clock tree, calculations and sample packing |
| 30–38 min | SoC controller, FIFO, DMA and ASoC |
| 38–45 min | Registers, programming sequence and integration |
| 45–53 min | RTL verification and silicon debug |
| 53–60 min | Worked case study and interview review |

---

# 1. Historical backstory: why I²S exists

## 1.1 The problem in the 1980s

Digital audio equipment was moving from analog signal paths toward digital processing. A typical system could contain:

- An analog-to-digital converter (ADC)
- A digital signal processor (DSP)
- Digital filters and sample-rate conversion
- Error-correction or digital recording logic
- A digital-to-analog converter (DAC)

The chips needed to exchange sample words. A parallel bus could transfer many bits simultaneously, but it required many package pins and board traces. An asynchronous serial link would need clock recovery or additional framing conventions. A simple synchronous serial audio link could use a shared clock and a small number of signals.

Philips Semiconductors documented this problem in the introduction to its I²S specification. The specification states that the bus was developed for digital audio ICs and uses three lines: serial clock, word select and serial data. The original specification is dated **1 February 1986**, with a second version dated **5 June 1996**. NXP reconstructed and republished it as UM11732 Rev. 3.0 on **17 February 2022**.

**Documented facts:** the specification's revision history, stated use cases and three-wire design are in NXP UM11732.

**Engineering interpretation:** separating audio sample transport from control/status traffic made the data interface simple and predictable. Codec register configuration could use a separate control bus such as I²C or SPI, while I²S carried time-critical sample data.

Official source: [NXP UM11732 — I²S bus specification](https://www.nxp.com/docs/en/user-manual/UM11732.pdf).

## 1.2 Why the design uses three signals

The classic I²S interface has:

- **SCK / BCLK:** continuous serial bit clock
- **WS / LRCK:** word-select signal identifying the channel
- **SD:** serial audio data

The data line carries two time-multiplexed channels in the basic I²S format. The word-select line identifies which channel is currently being transferred.

This is a compact synchronous interface: the receiver does not need to recover a clock from the audio data stream.

## 1.3 I²S is not I²C

The names look similar but the protocols are unrelated.

| Property | I²C | I²S |
|---|---|---|
| Main purpose | Control/configuration | Digital audio sample transport |
| Signals | SDA, SCL | SD, SCK, WS |
| Electrical convention | Open-drain, pull-ups | Usually push-pull CMOS |
| Transactions | Address, R/W, ACK, data | Continuous framed sample stream |
| Arbitration | Multi-controller bus arbitration | Usually one clock controller per link |
| Typical use | Codec register programming | ADC/DAC/codec sample data |

An audio codec may use **I²C to configure registers** and **I²S to transfer PCM samples**. They are two separate interfaces with separate timing and failure modes.

## 1.4 Why TDM became useful

A two-channel I²S link is simple, but a system with several microphones, ADC channels, amplifiers or DSP streams may need more channels without adding one serial data pin for every channel.

Time-division multiplexing (TDM) places multiple channel slots inside one repeating frame. A shared bit clock and frame-sync signal identify the slot boundaries. One or more serial data lanes carry the slots.

TDM is a general multiplexing technique used in communications well before modern SoC audio controllers. Audio devices adopted TDM-style frame structures to scale channel count while keeping pin count low.

**Important standards distinction:** NXP UM11732 defines the classic two-channel I²S format. There is no single universal TDM framing specification shared by every SoC and codec. TDM slot count, frame-sync polarity/width, first-slot delay, active-slot masks and channel mapping must be checked against the particular controller and peripheral documentation.

---

# 2. Where I²S/TDM sits in a SoC

A typical audio subsystem is more than an I²S peripheral.

~~~mermaid
flowchart LR
    CPU[CPU / Audio Driver] --> PCM[ALSA PCM Buffer]
    PCM --> DMA[Audio DMA]
    DMA <--> DDR[System DDR]
    DMA <--> FIFO[TX/RX FIFO]
    FIFO <--> SER[Serializer / Deserializer]
    SER <--> PINS[Pinmux / Pad Ring]
    PINS <--> CODEC[External Codec / ADC / DAC]
    CTRL[APB / AXI-Lite Registers] --> SER
    CTRL --> DMA
    CLK[Audio PLL / Clock Controller] --> SER
    CLK --> CODEC
    CODEC --> ANALOG[Microphone / Speaker / Headphone]
~~~

A more complete SoC path may include:

- CPU or DSP
- Audio DMA engine
- AXI/AHB interconnect
- DDR or SRAM audio buffers
- I²S/TDM controller
- Audio DSP or mixer
- Codec control bus
- Codec ADC/DAC
- Amplifier and speaker
- Digital microphones through a separate PDM path

The I²S/TDM link transports samples. It does not define the complete audio processing pipeline, codec register map, DMA descriptor format or analog amplifier behavior.

## 2.1 Playback path

1. Application writes PCM samples.
2. ALSA exposes a PCM ring buffer.
3. Audio DMA reads samples from memory.
4. The controller receives words through its TX FIFO.
5. The serializer maps words to channel/slot positions.
6. SD changes according to the selected frame format.
7. The codec receives serial samples.
8. The codec DAC converts digital samples to analog output.

## 2.2 Capture path

1. Codec ADC samples the analog input.
2. Codec serial transmitter drives SD.
3. SoC I²S/TDM receiver samples data.
4. Deserializer reconstructs channel words.
5. RX FIFO buffers the samples.
6. DMA writes samples to the PCM buffer.
7. Period interrupts notify software that data is ready.

---

# 3. I²S signals and roles

## 3.1 Signal definitions

| Signal | Common names | Function |
|---|---|---|
| SCK | BCLK, BCK | Shifts serial data bits |
| WS | LRCK, LRCLK | Selects left/right word in basic I²S |
| SD | SDATA, DOUT, DIN | Serial audio data |
| MCLK | SYSCLK, master clock | Optional codec/system reference clock |

Signal names vary across vendors. A codec may label its input as DACDAT and output as ADCDAT. A SoC may label the same wires TXD and RXD. Check the data-sheet direction table, not only the signal name.

## 3.2 Clock controller is not the same as data transmitter

A frequent integration mistake is assuming the device transmitting audio samples must also generate BCLK and WS.

There are separate roles:

- **Clock controller:** generates BCLK and WS/FSYNC.
- **Data transmitter:** drives SD.
- **Data receiver:** samples SD.

The clock controller can be the SoC or the codec. The transmitter can be either device depending on playback/capture direction.

For example:

| Direction | Data transmitter | Data receiver | Clock controller |
|---|---|---|---|
| Playback, SoC clocks | SoC | Codec DAC | SoC |
| Playback, codec clocks | SoC | Codec DAC | Codec |
| Capture, SoC clocks | Codec ADC | SoC | SoC |
| Capture, codec clocks | Codec ADC | SoC | Codec |

The actual combination must be supported by both endpoints. In full-duplex designs, playback and capture may share clocks or use separate clocks, depending on the controller and codec.

NXP UM11732 explicitly separates the system-controller function from the transmitter/receiver function.

## 3.3 Direction and pin naming

A full-duplex controller commonly has separate pins:

- TX serial data output
- RX serial data input
- BCLK
- WS/FSYNC

Some designs use one bidirectional data pin or multiple data lanes. These are implementation choices, not assumptions to make from the word I²S alone.

---

# 4. Classic I²S waveform and bit alignment

## 4.1 Defining behavior

The most important I²S rule is:

**WS changes one bit-clock period before the MSB of the next word is transmitted.**

In the standard format:

- WS = 0 identifies the left/channel-1 word.
- WS = 1 identifies the right/channel-2 word.
- Data is two's-complement PCM and transmitted MSB first.
- The receiver latches data on the leading/rising edge of SCK.
- The transmitter normally changes data on the opposite/falling edge to provide setup time.
- The MSB follows the WS transition by one BCLK period.

NXP's specification allows data synchronization details subject to its timing requirements; the receiver sampling edge and one-clock WS-to-MSB relationship are the key points.

## 4.2 Simplified I²S timing

The diagram below is conceptual. It shows the one-bit delay, not every clock edge or electrical timing parameter.

~~~text
BCLK:  _/‾\_/‾\_/‾\_/‾\_/‾\_/‾\_/‾\_/‾\_
WS:    _________|‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾
Channel: LEFT       RIGHT

SD:    ... LSB | -- | MSB R | R-1 | R-2 | ...
                    ^
                    First bit of right word follows
                    WS transition by one BCLK period
~~~

The first bit after a WS transition is not the MSB in the same clock interval as the transition. That extra bit-clock period is the signature of classic I²S.

## 4.3 Why the one-bit delay exists

The delay gives the receiver time to recognize the word boundary before the next word's MSB arrives. It also accommodates differences in transmitter and receiver word lengths.

The NXP specification explains that the MSB has a fixed position relative to WS while the LSB position depends on the word length. This allows devices with different supported word lengths to interoperate when configured correctly.

## 4.4 Common off-by-one bug

If the RTL updates the shift register on the WS edge and also shifts on the same bit-clock edge, the first bit may be transmitted one BCLK too early or too late.

Symptoms:

- Audio is noisy or distorted.
- Left and right channels may be shifted.
- The waveform looks almost correct on a logic analyzer.
- A one-bit data displacement is visible when decoded.
- A codec may interpret the wrong sample sign bit.

Always verify the WS transition, first MSB, sample width and last bit together.

---

# 5. I²S, left-justified and right-justified formats

These formats are related but not identical.

| Format | Word-boundary relationship | Alignment |
|---|---|---|
| I²S | WS changes one BCLK before MSB | MSB first, one-bit delay |
| Left-justified | WS transition aligns with MSB boundary | MSB immediately follows boundary |
| Right-justified | Word is aligned toward the end of its slot | LSB alignment at slot end |
| PCM/DSP-style | Frame-sync pulse identifies frame/slot boundary | Device-specific delay and polarity |

A codec may support multiple serial formats selected through a register. The SoC controller must be configured to match the codec.

### Example: one sample, different alignments

Suppose the sample is a signed 16-bit value, transferred in a 32-bit channel slot.

- In I²S, the MSB begins one BCLK after WS changes.
- In left-justified mode, the MSB is aligned to the slot boundary.
- In right-justified mode, the LSB is aligned to the end of the slot.

The serial bit stream may contain the same numerical sample but at a different position within the 32-bit slot.

**Debug rule:** Never change only the WS polarity and assume the format has changed from I²S to left-justified. The bit alignment and frame convention must also change.

---

# 6. TDM framing and slot architecture

## 6.1 TDM frame concept

A TDM frame contains a fixed number of time slots. Each slot is a bit window assigned to a channel or stream.

~~~mermaid
flowchart TB
    FS[Frame Sync / FSYNC] --> F[Repeated TDM Frame]
    F --> S0[Slot 0]
    F --> S1[Slot 1]
    F --> S2[Slot 2]
    F --> S3[Slot 3]
    F --> S4[Slot 4]
    F --> S5[Slot 5]
    F --> S6[Slot 6]
    F --> S7[Slot 7]
~~~

For an eight-slot frame with 32 BCLKs per slot:

~~~text
Frame n:
| Slot 0 | Slot 1 | Slot 2 | Slot 3 | Slot 4 | Slot 5 | Slot 6 | Slot 7 |
| 32 clk | 32 clk | 32 clk | 32 clk | 32 clk | 32 clk | 32 clk | 32 clk |

Frame n+1:
| Slot 0 | Slot 1 | Slot 2 | Slot 3 | Slot 4 | Slot 5 | Slot 6 | Slot 7 |
~~~

Each frame carries one sample position per active channel. The frame-sync signal identifies the start of a new frame.

## 6.2 TDM parameters

A TDM implementation generally needs configuration for:

- Number of slots per frame
- Width of each slot
- Frame-sync polarity
- Frame-sync pulse width or duration
- Delay from frame sync to first data bit
- Bit order
- Active TX slots
- Active RX slots
- Slot-to-channel mapping
- Data alignment within each slot
- Clock controller direction

These details are often programmed independently in the SoC DAI and external codec.

## 6.3 Frame-sync conventions

Different devices use different conventions:

- One-BCLK-wide frame-sync pulse
- One-bit delay after frame sync
- No delay after frame sync
- High-active or low-active pulse
- Pulse at the start of a frame
- Longer frame-sync interval

Some codecs and SoC controllers call these DSP_A and DSP_B. The exact meaning of those labels is implementation/vendor-specific. Confirm the timing diagrams for both endpoints.

Do not infer that every TDM bus uses the same frame-sync width or polarity.

## 6.4 Slot masks

A controller may have eight physical slots but only four active channels.

Example:

- TX mask = 0x0F: transmit slots 0–3.
- RX mask = 0xF0: receive slots 4–7.

This is only an example of a common mask convention. Some register maps use the opposite bit numbering or have separate channel-map registers. Confirm the implementation.

Linux ASoC exposes TDM slot configuration through the DAI API, including TX/RX masks, slot count and slot width.

---

# 7. Sample width, slot width and memory packing

These three concepts must be kept separate.

| Term | Meaning |
|---|---|
| Sample width | Number of meaningful audio bits, e.g. 16, 20, 24 or 32 |
| Slot width | Number of BCLK periods allocated to a channel slot |
| Container width | Number of bits used to store a sample in memory, e.g. 16 or 32 |

A 24-bit sample may be transported in a 32-bit slot and stored in a 32-bit CPU memory container.

These widths need not be equal.

## 7.1 Example: 24-bit sample in a 32-bit slot

A possible wire representation is:

~~~text
32-bit slot:
| D23 D22 D21 ... D2 D1 D0 | padding |
|<------ 24 valid bits ---->|<--8--->|
~~~

The exact position of the padding depends on the selected serial format and the controller's data formatter.

In a typical signed PCM memory representation, the sample may be sign-extended in a 32-bit container. That does **not** mean the serializer should blindly transmit all 32 memory bits. It may need to transmit only the 24 valid sample bits and pad the remaining slot clocks.

Check:

1. ALSA PCM format and container layout.
2. DMA bus width and endian behavior.
3. Controller word-length configuration.
4. Serializer alignment.
5. Codec's accepted sample width.
6. Slot width and frame timing.

## 7.2 Sign extension and truncation

For a signed 24-bit two's-complement sample:

- Bit 23 is the sign bit.
- A negative sample has bit 23 = 1.
- If converted to signed 32-bit memory format, the upper bits are sign-extended.
- If the serial formatter expects 24 valid bits, it must select the correct 24-bit range.

A formatter that selects bits [23:0] from a left-aligned memory word instead of bits [31:8] can produce incorrect audio.

This is a common source of low-level distortion that can be mistaken for codec noise.

---

# 8. Clock architecture and calculations

## 8.1 Clock signals

Typical clocks are:

- **MCLK/SYSCLK:** codec or audio subsystem reference clock.
- **BCLK:** serial bit clock.
- **WS/LRCLK/FSYNC:** frame/sample-rate clock.
- **Internal audio clock:** controller or DSP processing clock.
- **DMA/interconnect clock:** memory movement clock.

MCLK is not necessarily a pin in every interface. It may be an internal clock or an external codec reference.

Linux ASoC describes MCLK/SYSCLK as the audio master clock and BCLK as the DAI bit clock. The frame clock runs at the sample rate.

Reference: [Linux ASoC Audio Clocking](https://docs.kernel.org/sound/soc/clocking.html).

## 8.2 Fundamental formulas

For a fixed-slot TDM frame:

\[
BCLK = F_s \times N_{slots} \times W_{slot}
\]

Where:

- \(F_s\) = sample/frame rate
- \(N_{slots}\) = slots per frame
- \(W_{slot}\) = BCLK periods per slot

For a two-channel I²S interface with 32-bit slots:

\[
BCLK = F_s \times 2 \times 32
\]

The PCM payload rate is:

\[
R_{payload} = F_s \times N_{channels} \times W_{sample}
\]

Memory bandwidth in bytes per second is:

\[
BW_{memory} =
\frac{F_s \times N_{channels} \times W_{container}}{8}
\]

The memory-container width may be larger than the meaningful sample width.

## 8.3 Worked example A — Stereo I²S, 48 kHz, 32-bit slots

Assumptions:

- Sample rate = 48,000 frames/s
- Channels = 2
- Slot width = 32 bits
- Valid sample width = 24 bits

\[
BCLK = 48,000 \times 2 \times 32
\]

\[
BCLK = 3,072,000 \text{ Hz} = 3.072 \text{ MHz}
\]

Frame period:

\[
T_{frame} = \frac{1}{48,000} = 20.833\ \mu s
\]

Bit period:

\[
T_{bit} = \frac{1}{3.072\ MHz} \approx 325.52\ ns
\]

If MCLK is configured to 256 × Fs:

\[
MCLK = 256 \times 48,000 = 12.288\ MHz
\]

MCLK/BCLK = 4.

## 8.4 Worked example B — Four-channel TDM, 48 kHz, 32-bit slots

\[
BCLK = 48,000 \times 4 \times 32
\]

\[
BCLK = 6.144\ MHz
\]

The frame still lasts 20.833 µs. Each of the four slots occupies 32 bit clocks.

## 8.5 Worked example C — Eight-channel TDM, 48 kHz, 32-bit slots

\[
BCLK = 48,000 \times 8 \times 32
\]

\[
BCLK = 12.288\ MHz
\]

There are 256 BCLK periods per frame.

If a codec also needs MCLK at 512 × Fs:

\[
MCLK = 512 \times 48,000 = 24.576\ MHz
\]

MCLK/BCLK = 2, so an exact integer divide is possible in this example.

## 8.6 Payload versus serial line rate

For eight channels, 48 kHz, 24 valid bits:

\[
R_{payload} = 8 \times 48,000 \times 24
\]

\[
R_{payload} = 9.216\ Mbit/s
\]

But the serial clock is based on eight 32-bit slots:

\[
R_{wire} = 8 \times 48,000 \times 32
= 12.288\ Mbit/s
\]

The slot utilization is:

\[
\frac{24}{32} = 75\%
\]

The remaining 25% is slot padding or unused bit positions in this example.

## 8.7 44.1 kHz family

For eight slots of 32 bits at 44.1 kHz:

\[
BCLK = 44,100 \times 8 \times 32
= 11.2896\ MHz
\]

If MCLK = 512 × Fs:

\[
MCLK = 22.5792\ MHz
\]

Audio clocks often use 44.1-kHz and 48-kHz families. A clock tree that supports one family exactly may need another PLL/divider setting for the other.

## 8.8 Fractional dividers and jitter

If the parent clock is not an integer multiple of the required clock, a fractional divider may be used. It can produce the correct average frequency while alternating between adjacent integer divider values.

That can create deterministic period variation. A codec or external ADC/DAC may be sensitive to clock jitter.

The ESP-IDF I²S documentation gives a practical explanation of divider-induced jitter and why choosing an MCLK multiple divisible by the BCLK ratio can help.

Reference: [Espressif I²S clocking and jitter guidance](https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/peripherals/i2s.html).

**Engineering rule:** validate average sample rate and cycle-to-cycle clock quality. A frequency counter alone cannot characterize jitter.

---

# 9. Audio controller block architecture

A practical SoC I²S/TDM controller commonly contains the following blocks.

~~~mermaid
flowchart TB
    REG[APB / AXI-Lite Register Bank] --> CFG[Format / Clock / Slot Configuration]
    CFG --> FSM[Frame and Slot Controller]
    TXDMA[TX DMA] --> TXFIFO[TX FIFO]
    TXFIFO --> TXMAP[TX Channel Mapper]
    TXMAP --> SER[Serializer]
    RXSD[Serial Data Input] --> DES[Deserializer]
    DES --> RXMAP[RX Channel Mapper]
    RXMAP --> RXFIFO[RX FIFO]
    RXFIFO --> RXDMA[RX DMA]
    FSM --> SER
    FSM --> DES
    CLK[Clock Divider / Clock Mux] --> FSM
    CLK --> SER
    CLK --> DES
    IRQ[Interrupt / Error Logic] <-- TXFIFO
    IRQ <-- RXFIFO
    IRQ <-- FSM
~~~

## 9.1 Main sub-blocks

### Register interface

Configures:

- Enable/disable
- Clock direction
- Clock divider
- Sample rate or frame ratio
- I²S/left-justified/TDM format
- Slot count and width
- TX/RX masks
- Channel mapping
- FIFO threshold
- Interrupt enables
- DMA request enables

### Frame/slot counter

Tracks:

- BCLK position
- Slot index
- Frame boundary
- WS/FSYNC polarity and pulse width
- Data start delay
- Slot completion

### Serializer

Loads a parallel sample from TX FIFO and shifts bits onto SD according to the configured format.

### Deserializer

Samples SD on the configured edge, reconstructs a word and pushes it into RX FIFO.

### Channel mapper

Routes logical audio channels to physical TDM slots. It may support sparse slots or channel remapping.

### FIFOs

Decouple DMA/interconnect latency from the deterministic serial stream.

### Clock generator

Produces BCLK and WS or accepts them from an external controller. It may also provide an internal clock enable for the serializer/deserializer.

### Interrupt and error logic

Reports:

- TX FIFO underrun
- RX FIFO overrun
- Frame sync error
- Clock/configuration error
- DMA completion or error
- Unexpected frame/slot condition

The exact register names and error bits are IP-specific.

---

# 10. Transaction walkthrough: one playback sample

Assume a 16-bit stereo stream using 32-bit I²S slots.

1. DMA reads the next PCM frame from memory.
2. The TX FIFO receives left and right samples.
3. Frame controller detects the left-channel WS interval.
4. Serializer waits for the I²S one-bit delay.
5. It drives the left sample MSB first.
6. Receiver/codec samples the data on the rising BCLK edge.
7. Serializer continues through the configured sample width.
8. Remaining slot bits are padded or ignored according to configuration.
9. WS changes to the right channel.
10. The right sample is transmitted.
11. At the next frame boundary, the sequence repeats.

A 32-bit slot with a 16-bit sample does not mean the controller should accidentally consume the next sample during the remaining 16 bit clocks.

## 10.1 Capture walkthrough

1. Codec drives the serial data output.
2. SoC detects frame/slot boundaries.
3. Deserializer samples on the configured edge.
4. It shifts the selected sample bits into a word.
5. Slot mapper selects the destination channel.
6. Completed words enter RX FIFO.
7. DMA drains RX FIFO into the memory ring.
8. Period interrupt reports completed audio frames.

---

# 11. DMA, FIFO and memory architecture

## 11.1 Why DMA is required

Audio streams are periodic and continuous. CPU-driven register writes for every sample create unnecessary interrupt and instruction overhead.

DMA moves sample data between memory and the audio FIFO without requiring the CPU to service every word.

~~~mermaid
flowchart LR
    DDR[DDR / SRAM PCM Ring] <--> DMA[Audio DMA]
    DMA <--> AXI[AXI Interconnect]
    AXI <--> FIFO[Audio FIFO]
    FIFO <--> I2S[I²S / TDM Engine]
    I2S <--> CODEC[Codec]
    IRQ[DMA / FIFO IRQ] --> CPU[CPU / ALSA]
    CPU --> DMA
~~~

## 11.2 ALSA PCM frame and period

An ALSA frame is one sample instant across all channels.

For stereo, 16-bit PCM:

- One frame = 2 channels × 2 bytes = 4 bytes.

For eight channels, 32-bit containers:

- One frame = 8 × 4 = 32 bytes.

A period is a group of frames after which the hardware typically generates an interrupt or period notification.

Example:

- Fs = 48 kHz
- Period size = 256 frames
- Period duration = 256 / 48,000 = 5.333 ms
- Period event rate = 187.5 events/s

The buffer is a ring. While DMA consumes one region, software can refill a region that has already completed.

Reference: [ALSA Frames and Periods](https://www.alsa-project.org/wiki/FramesPeriods).

## 11.3 Memory bandwidth example

Eight channels, 48 kHz, 32-bit memory containers:

\[
BW = 8 \times 48,000 \times 32 / 8
\]

\[
BW = 1.536\ MB/s
\]

This is modest compared with DDR bandwidth. However, real-time latency and burst service matter more than peak bandwidth.

A 200-µs DMA service gap may cause an underrun even when average memory bandwidth is very low.

## 11.4 FIFO safety calculation

Assume:

- Eight channels
- 48 kHz
- One 32-bit sample word per channel per frame
- FIFO stores 64 sample words

The word consumption rate is:

\[
R_{words} = 8 \times 48,000 = 384,000\ words/s
\]

FIFO time margin:

\[
T_{margin} = 64 / 384,000
\approx 166.7\ \mu s
\]

If the DMA/interconnect cannot refill the FIFO within this time while it is draining, underrun becomes possible.

This calculation assumes one FIFO word per channel sample and a full 64-word FIFO at the start of the service gap. Actual controller FIFO semantics may count bytes, words, frames or packed entries.

## 11.5 DMA descriptor design

A typical audio DMA descriptor may contain:

- Buffer base address
- Transfer length
- Next descriptor address
- Interrupt-on-completion flag
- End-of-ring flag
- Ownership or valid bit

These are generic descriptor concepts. The actual descriptor layout is specific to the DMA engine.

Important integration checks:

- Address alignment
- DMA address width
- IOMMU mapping
- Cache maintenance or coherent allocation
- Descriptor ownership ordering
- Buffer wrap-around
- Period interrupt timing
- Playback/capture direction
- Suspend/resume handling

---

# 12. Generic register architecture and programming sequence

There is no universal I²S register map. A controller may expose different offsets, reset values, field encodings and W1C behavior.

A generic register set might look like this:

| Register | Example fields |
|---|---|
| CTRL | Enable, TX enable, RX enable, reset |
| FORMAT | I²S, left-justified, right-justified, TDM |
| CLK_CFG | BCLK divider, clock source, clock direction |
| FRAME_CFG | WS polarity, frame length, frame-sync width |
| SLOT_CFG | Number of slots, slot width |
| TX_SLOT_MASK | Active TX slots |
| RX_SLOT_MASK | Active RX slots |
| CH_MAP | Logical channel to slot mapping |
| TX_FIFO | Playback data |
| RX_FIFO | Capture data |
| FIFO_CTRL | Threshold, flush |
| INT_STATUS | Underrun, overrun, frame error |
| INT_ENABLE | Interrupt enables |
| DMA_CTRL | TX/RX DMA request enables |

## 12.1 Example programming sequence

This is a generic sequence, not a vendor register prescription.

1. Assert controller reset or disable the block.
2. Gate or hold the interface clock while configuration is changed, as required by the IP.
3. Select the audio clock parent.
4. Program MCLK/SYSCLK and BCLK divider.
5. Configure clock-controller direction.
6. Select I²S or TDM frame format.
7. Program WS/FSYNC polarity and delay.
8. Program slot count and slot width.
9. Configure TX/RX active-slot masks.
10. Configure channel mapping.
11. Configure sample width and packing.
12. Configure FIFO thresholds and clear stale status.
13. Program DMA addresses/descriptors and prepare buffers.
14. Enable DMA request paths.
15. Enable TX/RX and the serial interface in the documented order.
16. Start the ALSA PCM stream.
17. Verify BCLK, WS/FSYNC and SD with a scope or logic analyzer.

Some controllers require clocks before enabling serializers; others have a start sequence tied to DMA or a frame-sync event. Follow the IP programming guide.

## 12.2 Safe reconfiguration

Do not change slot count, BCLK divider or frame format while a stream is active unless the IP explicitly supports glitch-free live reconfiguration.

A safe general pattern is:

1. Stop new DMA submissions.
2. Drain or discard pending FIFO contents.
3. Disable the stream.
4. Wait for idle status.
5. Change clock and frame configuration.
6. Reinitialize DMA/FIFO state.
7. Re-enable at a frame boundary.

---

# 13. Linux ALSA and ASoC integration

## 13.1 ASoC component model

Linux ASoC separates reusable audio components.

~~~mermaid
flowchart TB
    APP[Userspace ALSA Application] --> PCM[ALSA PCM Core]
    PCM --> MACHINE[ASoC Machine / Card Driver]
    MACHINE --> CPUDAI[CPU DAI Driver]
    MACHINE --> CODECDAI[Codec DAI Driver]
    MACHINE --> PLATFORM[Platform / Audio DMA Driver]
    CPUDAI --> I2S[I²S / TDM Controller]
    PLATFORM --> DMA[DMA Engine]
    CODECDAI --> CODEC[Codec Registers and DAI]
    I2S <--> CODEC
    DMA <--> MEM[PCM Memory Buffer]
~~~

### CPU DAI driver

Describes the SoC digital audio interface and configures:

- Format
- Clock direction
- TDM slots
- Channel mapping
- System clock

### Codec DAI driver

Describes the codec's serial audio interface and configures codec-side format, clocks and sample capabilities.

### Platform/audio DMA driver

Implements the SoC PCM data movement and DMA operations.

### Machine driver

Connects the CPU DAI, codec DAI and platform components. It describes board-specific audio routing, clocks, GPIOs, regulators and amplifier controls.

### DSP integration

A DSP may expose front-end PCM streams and route them dynamically to back-end DAIs such as I²S, PDM or SoundWire.

References:
- [ASoC overview](https://docs.kernel.org/sound/soc/overview.html)
- [ASoC platform driver](https://docs.kernel.org/6.15/sound/soc/platform.html)
- [ASoC machine driver](https://docs.kernel.org/next/sound/soc/machine.html)
- [ASoC codec driver](https://docs.kernel.org/5.3/sound/soc/codec.html)
- [ASoC DPCM](https://docs.kernel.org/sound/soc/dpcm.html)

## 13.2 Important DAI configuration APIs

Common ASoC DAI operations include:

- set DAI format
- set system clock
- set BCLK ratio
- set TDM slot count and width
- set TX/RX channel map
- set clock divider

For TDM, Linux's DAI API includes TX and RX masks, slot count and slot width. Bit 0 represents slot 0, bit 1 slot 1 and so on in that API convention.

A driver must still translate those settings into the particular hardware register format.

---

# 14. Clock-domain crossing, reset and power

## 14.1 Clock-domain architecture

An audio subsystem may contain:

- CPU/interconnect clock domain
- DMA clock domain
- Audio controller register clock domain
- BCLK domain
- Codec MCLK domain
- DSP clock domain

BCLK may be generated by the SoC or originate from an external codec. If BCLK and the controller's internal clock are asynchronous, use an appropriate CDC architecture.

Common implementation choices:

- Dual-clock asynchronous FIFO
- Gray-coded pointers
- Synchronizers for status/control signals
- Handshake-based configuration transfer
- Reset synchronization per clock domain

Do not synchronize every serial data bit independently and expect a coherent sample word. Use a properly designed data-path CDC boundary.

## 14.2 Reset behavior

Verify:

- Reset polarity and assertion timing
- Synchronous or asynchronous release
- FIFO pointer reset
- Serializer/deserializer idle values
- BCLK/WS behavior during reset
- DMA request deassertion
- Interrupt status clearing
- External codec reset coordination

A reset in the middle of a frame can leave a codec and SoC in different slot phases. The recovery procedure may need to stop the stream and restart at a known frame boundary.

## 14.3 Power management

Audio devices often need low-latency wakeup and continuous clocking for active capture.

Power decisions may include:

- Keep MCLK running during capture.
- Gate BCLK when no stream is active.
- Keep a low-power microphone path active.
- Power down unused DAC/ADC channels.
- Retain DSP state or audio buffers during suspend.
- Restore codec clock and register state on resume.

A low-power always-listening microphone path may use PDM or SoundWire instead of a conventional I²S connection, depending on the design.

---

# 15. Common design and integration bugs

| Symptom | Likely causes | First debug action |
|---|---|---|
| No audio | No BCLK/WS, mute, wrong pinmux, codec not powered | Scope clocks and check codec power |
| Very low volume | Wrong sample alignment, width mismatch, gain setting | Capture raw samples and inspect bit positions |
| White noise | Wrong sampling edge, clock mismatch, data shifted | Decode SD against BCLK/WS |
| Left/right swapped | WS polarity or channel map wrong | Check WS polarity and slot mapping |
| One-bit shift | Incorrect I²S delay or frame-sync offset | Measure WS-to-MSB relationship |
| Periodic click/pop | FIFO underrun, DMA service gap, stream restart | Inspect FIFO and DMA counters |
| Capture channels duplicated | Incorrect RX slot map or serializer fanout | Compare raw per-slot capture |
| 24-bit distortion | Container/valid-bit alignment or truncation | Inspect sample bits before serializer |
| Works at 48 kHz but fails 44.1 kHz | Clock family/divider/PLL issue | Measure MCLK/BCLK and divider values |
| Works on one codec only | Device-specific format or timing assumption | Compare both codec timing tables |
| Works at low BCLK only | SI, edge margin, drive strength or timing closure | Scope rise/fall and setup/hold margin |
| Audio breaks after suspend | Clock/power/codec restore sequence | Trace resume and DAI reinitialization |

## 15.1 Noise versus protocol error

Not all audible noise is a digital-protocol bug.

Possible sources include:

- Incorrect digital sample alignment
- Clock jitter
- Poor clock duty cycle
- Ground bounce
- Analog power supply noise
- Codec PLL unlock
- Incorrect analog gain or bias
- PCB coupling from switching regulators
- Poor return path or signal integrity

Use a controlled test:

1. Generate a known digital sine wave.
2. Capture serial data.
3. Decode samples independently.
4. Compare the decoded sample values with the source.
5. Measure BCLK/MCLK quality.
6. Measure analog output separately.

This separates digital corruption from analog noise.

---

# 16. Pre-silicon verification plan

## 16.1 Directed tests

- I²S standard format
- Left-justified format
- Right-justified format
- TDM with 2, 4, 8 and maximum supported slots
- Multiple slot widths
- Sample widths smaller than slot widths
- Sparse TX/RX slot masks
- Non-contiguous channel maps
- All-zero, all-one, alternating and walking-bit patterns
- Positive and negative full-scale PCM values
- Frame-sync polarity and pulse-width combinations
- TX-only, RX-only and full-duplex operation

## 16.2 Assertions

The following are conceptual SystemVerilog properties. Adapt clocking, reset and parameter names to the actual RTL.

~~~systemverilog
// BCLK toggles only when the interface is enabled,
// except where the implementation explicitly allows free-running clocks.
property bclk_stable_when_disabled;
  @(posedge clk) disable iff (!rst_n)
    !i2s_enable |-> $stable(bclk_out);
endproperty

// A completed slot must advance the slot index.
property slot_advance;
  @(posedge bclk_internal) disable iff (!rst_n)
    slot_complete |=> slot_index == $past(slot_index) + 1'b1
                    || frame_start;
endproperty

// FIFO underflow must never be silently accepted.
property no_tx_underflow;
  @(posedge bclk_internal) disable iff (!rst_n)
    tx_pop |-> !tx_fifo_empty;
endproperty

// RX FIFO write must never occur when full.
property no_rx_overflow;
  @(posedge bclk_internal) disable iff (!rst_n)
    rx_push |-> !rx_fifo_full;
endproperty
~~~

For classic I²S, add a checker that validates the configured one-BCLK delay between WS transition and the next sample MSB.

## 16.3 Scoreboard

A useful scoreboard should:

1. Generate a sequence of logical PCM frames.
2. Apply the configured channel/slot map.
3. Apply sample-width and padding rules.
4. Generate expected serial bits.
5. Compare sampled SD bits against expected bits.
6. Reconstruct received words.
7. Compare captured DMA words with the original samples.

This catches both wire-level and memory-packing errors.

## 16.4 Randomized scenarios

Randomize:

- Sample rate
- Slot count
- Slot width
- Sample width
- Channel masks
- Channel map
- TX/RX direction
- FIFO backpressure
- DMA service latency
- Reset timing
- Clock start/stop
- Clock-controller role

Include reset and reconfiguration at frame boundaries and, if supported, fault injection in the middle of a frame.

## 16.5 Coverage points

Track:

- Every supported format
- Every slot index
- Every supported sample width
- Every TX/RX mask pattern class
- FIFO empty/full/threshold events
- Underrun/overrun recovery
- Clock master and target configurations
- All supported sample rates
- DMA wrap-around and period completion
- Reset while idle and during stream activity

---

# 17. Post-silicon bring-up and characterization

## 17.1 Bring-up order

1. Confirm power rails and codec reset.
2. Confirm pinmux and pad voltage.
3. Enable the audio clock source.
4. Measure MCLK if present.
5. Enable the controller and measure BCLK.
6. Measure WS/FSYNC frequency and polarity.
7. Confirm slot/frame ratio.
8. Transmit a known digital pattern.
9. Capture SD with a logic analyzer.
10. Verify the first MSB and last bit of each sample.
11. Configure codec data format and clock role.
12. Start a low-rate, low-channel-count PCM stream.
13. Verify playback and capture.
14. Increase sample rate, channel count and slot width.
15. Enable DMA and verify period cadence.
16. Stress concurrent audio streams and memory traffic.
17. Test suspend/resume and clock gating.

## 17.2 Oscilloscope checks

Use a scope for:

- BCLK frequency and duty cycle
- MCLK frequency
- WS/FSYNC period
- Setup/hold around the sampling edge
- Rise/fall time
- Overshoot/undershoot
- Ringing and crosstalk
- Clock jitter

Use a logic analyzer for:

- WS-to-MSB delay
- Bit order
- Slot position
- Channel map
- Sample packing
- Frame-sync pulse width

A logic analyzer can decode protocol but may not reveal analog signal integrity or jitter problems.

## 17.3 Characterization matrix

| Parameter | Test sweep | Observe |
|---|---|---|
| Sample rate | 8 kHz to maximum supported | Rate accuracy and lock |
| Slot count | 2, 4, 8, maximum | Correct channel mapping |
| Slot width | 16, 24, 32 bits | Bit alignment |
| Clock source | PLL, crystal, external | Jitter and stability |
| Voltage | Allowed operating range | Signal margins |
| Temperature | Product operating range | Clock and codec stability |
| DMA load | Idle to heavy DDR contention | FIFO underruns |
| Power state | Active, idle, suspend/resume | Recovery and pop/click |

## 17.4 Performance counters

If available, collect:

- TX FIFO underrun count
- RX FIFO overrun count
- DMA bus errors
- DMA descriptor completion count
- Period interrupt count
- Frame-sync error count
- Clock lock/loss count
- DSP overrun/late processing count

A clean audio waveform under idle memory conditions does not prove the subsystem is robust. Repeat under CPU, GPU, network and storage DMA contention.

---

# 18. Worked SoC case study: eight-channel TDM audio

## 18.1 Requirements

Design a playback/capture interface with:

- 48 kHz sample rate
- Eight TDM slots
- 32-bit slot width
- 24-bit valid PCM samples
- Full-duplex operation
- 128-bit AXI data path
- DMA ring buffers in DDR
- Codec as clock target
- SoC as clock controller

## 18.2 Clock calculation

\[
BCLK = 48,000 \times 8 \times 32 = 12.288\ MHz
\]

Frame period:

\[
T_{frame} = 20.833\ \mu s
\]

BCLK period:

\[
T_{bit} = 81.38\ ns
\]

For an MCLK of 512 × Fs:

\[
MCLK = 24.576\ MHz
\]

The divider from MCLK to BCLK is 2.

## 18.3 Memory bandwidth

Using 32-bit memory containers:

\[
BW_{one\ direction} =
8 \times 48,000 \times 4
= 1.536\ MB/s
\]

For simultaneous playback and capture:

\[
BW_{total} = 3.072\ MB/s
\]

This is small relative to a 128-bit AXI bus, but the bus must provide bounded service latency.

## 18.4 DMA period

For 256 frames per period:

\[
Period\ bytes = 256 \times 8 \times 4
= 8192\ bytes
\]

\[
Period\ time = 256/48,000 = 5.333\ ms
\]

A period interrupt occurs approximately 187.5 times per second for each stream.

## 18.5 Integration checklist

- Is BCLK generated from the intended clock parent?
- Is MCLK required by the codec?
- Does the codec support eight slots at the selected rate?
- Is frame sync high- or low-active?
- Is there a one-bit delay after frame sync?
- Are only 24 valid bits transmitted?
- Is the 24-bit sample aligned correctly in the 32-bit container?
- Does the channel map match the board wiring?
- Is the DMA buffer address reachable by the audio DMA?
- Is the buffer coherent or explicitly cache-maintained?
- Are DMA period interrupts enabled?
- Can the FIFO tolerate worst-case DDR service latency?
- Are codec registers programmed before unmuting?
- Is the clock stopped only after the stream is safely drained?

## 18.6 Failure-injection exercise

Introduce these faults one at a time:

1. Invert WS polarity.
2. Remove the I²S one-bit delay.
3. Swap slots 0 and 1.
4. Configure 24-bit samples as 32-bit valid samples.
5. Reduce FIFO threshold.
6. Stall DMA for 200 µs.
7. Change MCLK divider to a non-integer-compatible source.
8. Assert reset in the middle of a frame.

For each fault, record:

- Register state
- Waveform evidence
- FIFO counters
- DMA state
- Audible result
- Recovery procedure

---

# 19. Comparison with PDM, SoundWire and HDA

I²S/TDM is one part of a larger SoC audio landscape.

| Interface | Primary purpose | Typical architecture |
|---|---|---|
| I²S | Digital PCM sample transport | Synchronous serial data and clocks |
| TDM | Multiple channels in frame slots | Shared frame/bit clocks and slot multiplexing |
| PDM | Digital microphone bitstream | High-rate one-bit stream, followed by decimation |
| SoundWire | Scalable audio peripheral interconnect | Two-wire multi-drop bus with control and audio streams |
| HDA | Host-to-codec audio link | Command/response and stream-oriented codec architecture |

MIPI states that SoundWire was introduced in 2014 and targets low-power, low-pin-count audio peripherals, including microphone arrays and amplifiers. Its v1.3 specification was adopted in September 2025.

Reference: [MIPI SoundWire](https://www.mipi.org/specifications/soundwire).

SoundWire and HDA will be covered in Lesson 28. This lesson stays focused on I²S/TDM.

---

# 20. Practical lab exercises

## Lab 1 — Decode a standard I²S waveform

Input: BCLK, WS and SD capture.

Tasks:
- Determine sample rate.
- Determine BCLK.
- Identify left/right channel.
- Find the one-bit delay.
- Reconstruct a signed PCM sample.

Deliverable: decoded sample table and annotated waveform.

## Lab 2 — Build a TDM clock calculator

Inputs:
- Sample rate
- Slot count
- Slot width
- MCLK multiple

Outputs:
- BCLK
- MCLK
- Frame period
- Bit period
- Payload bandwidth
- Slot utilization

## Lab 3 — Design an I²S serializer

Implement:
- Parallel sample input
- Shift register
- WS generator
- BCLK edge selection
- One-bit I²S delay
- Configurable sample width

Test 16-, 24- and 32-bit samples.

## Lab 4 — Add TDM slot mapping

Implement:
- Programmable slot count
- Slot width
- TX/RX masks
- Channel-to-slot mapping
- Frame-sync pulse control

Test sparse channel maps and maximum supported slot count.

## Lab 5 — Integrate DMA and FIFO

Implement:
- TX/RX FIFO
- DMA request threshold
- Circular PCM buffer
- Period completion
- Underrun/overrun status

Inject bus stalls and verify recovery.

## Lab 6 — Linux ASoC bring-up

Tasks:
- Identify CPU DAI, codec DAI and platform DMA driver.
- Configure format and clock role.
- Configure TDM slots and channel map.
- Run a playback and capture stream.
- Capture BCLK, WS and SD.
- Compare waveform decoding with the ALSA buffer.

---

# 21. Interview questions

1. What problem did I²S solve in digital audio systems?
2. Why are I²S and I²C unrelated despite their names?
3. What are SCK, WS and SD?
4. What is the defining one-bit delay in I²S?
5. Why is data transmitted MSB first?
6. Does the data transmitter have to generate BCLK?
7. What is the difference between sample width and slot width?
8. How is 24-bit audio transported in a 32-bit slot?
9. What is the difference between I²S and left-justified format?
10. What is the difference between I²S and DSP/TDM framing?
11. How do you calculate BCLK for eight-channel TDM?
12. Why might MCLK be 256 × Fs or 512 × Fs?
13. What happens if the clock divider uses a fractional ratio?
14. Why is a FIFO required between DMA and the serializer?
15. How do you calculate FIFO underrun tolerance?
16. What is an ALSA frame and what is a period?
17. How do TX/RX slot masks work in ASoC?
18. What is the purpose of the machine driver?
19. How do you debug a one-bit-shifted audio stream?
20. How do you distinguish digital protocol corruption from analog noise?
21. Why might audio work at 48 kHz but fail at 44.1 kHz?
22. What CDC issues arise when BCLK is external?
23. How do you test channel mapping?
24. How do you verify DMA coherency and period timing?
25. What would you inspect first if a TDM microphone array produces repeated channels?

---

# 22. Review checklist

Before declaring an I²S/TDM interface integrated:

- [ ] Confirm protocol format on both endpoints.
- [ ] Confirm controller/transmitter/receiver roles.
- [ ] Confirm BCLK and WS polarity and frequency.
- [ ] Confirm I²S one-bit delay or TDM frame-sync offset.
- [ ] Confirm slot count and slot width.
- [ ] Confirm valid sample width and memory container width.
- [ ] Confirm channel and slot mapping.
- [ ] Confirm MCLK and PLL accuracy.
- [ ] Confirm FIFO depth and thresholds.
- [ ] Confirm DMA addressability and cache coherency.
- [ ] Confirm interrupts and period timing.
- [ ] Confirm reset and suspend/resume sequencing.
- [ ] Run digital loopback and known-tone tests.
- [ ] Measure analog output and clock quality.
- [ ] Stress with concurrent memory traffic.
- [ ] Characterize across voltage and temperature.

---

# 23. Normative references and implementation examples

## Protocol and historical sources

1. **NXP UM11732, I²S bus specification, Rev. 3.0, 17 February 2022.** Reconstructed from Philips' February 1986 specification and June 1996 revision. This is the primary reference for classic I²S signals, word select, MSB-first transfer and timing.  
   https://www.nxp.com/docs/en/user-manual/UM11732.pdf

2. **Philips Semiconductors, I²S bus specification, February 1986; revised 5 June 1996.** Historical source reproduced by NXP in UM11732.  
   https://www.nxp.com/docs/en/user-manual/UM11732.pdf

## Linux software architecture

3. **Linux ASoC Audio Clocking.** MCLK/SYSCLK, BCLK and frame-clock relationships.  
   https://docs.kernel.org/sound/soc/clocking.html

4. **Linux ASoC Platform Driver.** Audio DMA, SoC DAI and DSP platform responsibilities.  
   https://docs.kernel.org/6.15/sound/soc/platform.html

5. **Linux ASoC Machine Driver.** Component binding, board routing, clocks, GPIOs and regulators.  
   https://docs.kernel.org/next/sound/soc/machine.html

6. **Linux ASoC Codec Driver.** Codec DAI, register-map control, mixer and DAPM responsibilities.  
   https://docs.kernel.org/5.3/sound/soc/codec.html

7. **Linux ASoC Dynamic PCM.** Routing PCM front ends through DSPs to different DAIs.  
   https://docs.kernel.org/sound/soc/dpcm.html

8. **ALSA Frames and Periods.** PCM frame, period and ring-buffer semantics.  
   https://www.alsa-project.org/wiki/FramesPeriods

## Public implementation examples

9. **Espressif I²S driver documentation.** Standard-mode slot widths, MCLK ratios and fractional-divider jitter considerations.  
   https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/peripherals/i2s.html

10. **TI Processor SDK Linux McASP documentation.** I²S/TDM operation, slot configuration and synchronous/asynchronous clock modes.  
    https://software-dl.ti.com/jacinto7/esd/processor-sdk-linux-jacinto7/11_02_00_04/exports/docs/linux/Foundational_Components/Kernel/Kernel_Drivers/Audio.html

11. **ST STM32U3 reference manual RM0487.** Example of a vendor-specific SAI TDM implementation and slot/data-register organization.  
    https://www.st.com/resource/en/reference_manual/rm0487-stm32u3-series-armbased-32bit-mcus-stmicroelectronics.pdf

12. **AMD Audio I²S IP.** Public transmitter/receiver IP example for FPGA and adaptive SoC platforms.  
    https://www.amd.com/en/products/adaptive-socs-and-fpgas/intellectual-property/audio-i2s.html

13. **MIPI SoundWire.** Context for the next audio-interface lesson; current public overview lists v1.3 adopted September 2025.  
    https://www.mipi.org/specifications/soundwire

## Source interpretation

- **Protocol facts:** use NXP UM11732 for classic I²S behavior.
- **Software API facts:** use Linux ALSA/ASoC documentation for PCM and DAI integration.
- **Implementation examples:** TI McASP, STM32 SAI, AMD I²S and Espressif I²S are vendor-specific implementations.
- **Engineering interpretation:** clock-tree, FIFO sizing, DMA latency and debug recommendations are derived engineering methods; they are not universal register or protocol requirements.
- **TDM caution:** confirm the target controller and codec documentation for frame-sync timing, slot map and packing. Do not treat a vendor's DSP_A/DSP_B naming as a universal TDM standard.

---

## Lesson 27 completion criteria

You have completed this lesson when you can:

1. Decode a real I²S waveform without guessing the sample alignment.
2. Calculate BCLK for a specified TDM slot configuration.
3. Explain why 24-bit samples can occupy 32-bit slots.
4. Configure an ASoC DAI link with the correct clock role and TDM masks.
5. Trace DMA samples into the serializer and back into capture memory.
6. Diagnose a one-bit shift, channel swap, clock mismatch and FIFO underrun using register state and waveforms.

**Next: Lesson 28 — SoundWire and Intel High Definition Audio (HDA):** enumeration, control/status registers, frames, streams, dataports, CORB/RIRB, DMA, interrupts, codec integration and post-silicon audio debug.
