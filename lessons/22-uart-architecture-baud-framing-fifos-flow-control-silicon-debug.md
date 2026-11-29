# Lesson 22 — UART: Architecture, Baud Generation, Framing, FIFOs, Flow Control and Silicon Debug

## From teleprinter-style start/stop signaling to a programmable SoC serial subsystem

**Curriculum:** SoC IP Masterclass — Basics to Silicon Engineering  
**Session:** 22 of 38  
**Target duration:** 60 minutes  
**Level:** protocol, controller/receiver RTL, register programming, DMA/software integration, electrical interface and post-silicon validation  
**Prerequisites:** GPIO/pinctrl and pad-ring behavior (Lesson 18), I²C/SPI/I3C comparisons (Lessons 19–21), APB/AHB/AXI register interfaces, clock/reset/CDC, interrupts and DMA.

> **Scope discipline:** UART describes asynchronous character framing and serialization, not a universal electrical connector or voltage standard. A UART TX/RX pair is not automatically RS-232, RS-485, USB, or a cable-level standard. This lesson separates asynchronous data-link behavior, optional modem-control signals, electrical transceivers, and SoC integration. The 16550 register model is a widely used de facto programming interface, not a universal UART specification.

---

## 60-minute lesson plan

| Time | Topic |
|---:|---|
| 00–06 min | Historical problem, asynchronous serial and UART versus USART |
| 06–14 min | Frame format, bit order, parity, stop and break |
| 14–22 min | Baud generation, fractional dividers and RX oversampling |
| 22–31 min | TX/RX datapaths, state machines, synchronizers and FIFOs |
| 31–38 min | Register maps, programming sequence and flow control |
| 38–44 min | APB/AXI, interrupts, DMA and Linux serial integration |
| 44–54 min | Pre-silicon verification, assertions and fault injection |
| 54–60 min | Board bring-up, waveform analysis, calculations and review |

## 1. Why UART exists

A processor often needs a low-pin-count way to exchange bytes with a console, modem, GNSS receiver, microcontroller, debug adapter, sensor module or management controller. A synchronous serial link sends a clock or strobe with the data. Asynchronous serial avoids a forwarded clock: both ends agree on a nominal bit rate and character format, and each character carries framing information so the receiver can re-align its sampling phase.

The basic trade is:

- **Benefit:** few signal wires, simple shift-register datapaths, idle periods need no filler symbols, and independent TX/RX paths permit full duplex.
- **Cost:** each character spends wire time on start, optional parity and stop bits; both ends need sufficiently accurate timing; there is no universal packet length, checksum, addressing, retransmission or flow-control policy.

A UART converts parallel bytes/words into a serial bit stream and reconstructs received bits into parallel data. It does not inherently provide message boundaries beyond characters, packet checksums, device addressing, retransmission or guaranteed delivery.

### 1.1 Historical and design-rationale timeline

Historical claims below are based on dated public documentation. The broad engineering interpretation is labeled separately; no proprietary design history is implied.

| Date | Documented evidence | Engineering significance |
|---|---|---|
| Long before integrated UARTs | Teleprinter/teletype systems used start-stop asynchronous character transmission. A 13 January 1996 FreeBSD tutorial explicitly describes the start bit as a synchronization aid and relates timing tolerance to mechanical teleprinters. | A receiver can recover timing at each character boundary without a separate clock conductor. |
| 1975–1979 | Intel's 1979 Peripheral Design Handbook lists the 8251A Programmable Communication Interface and an application note for using the 8251 USART. | Programmable serial-interface ICs were already part of the early microprocessor peripheral ecosystem. The 8251 is a USART, supporting synchronous as well as asynchronous modes. |
| 1981 PC era | The IBM PC serial-adapter ecosystem made the National Semiconductor INS8250-style UART programming model broadly visible to PC software. A later Cambridge University Press chapter, *IBM-PC in the Laboratory* (print publication 1990), documents the 8250-based asynchronous communications adapter, its programmable baud generator and framing options. | A stable register interface and programmable baud generator reduced glue logic and made firmware/OS support reusable. |
| April 1989 | National Semiconductor Application Note 493 compares INS8250, NS16450 and NS16550AF variants, including compatibility, timing and FIFO/DMA differences. | The product family evolved to address bus timing, higher rates and host service overhead while retaining software compatibility. |
| 1990s onward | The 16550-compatible register model became a common PC-compatible serial programming interface; later SoCs integrate UART blocks directly rather than requiring a discrete peripheral IC. | Compatibility can be more valuable than inventing a new register model, but implementations still differ in FIFO depth, clocking, reset values and extensions. |
| Modern SoCs | OpenTitan documents a UART with separate TX/RX paths, programmable baud generation, oversampling, FIFOs, interrupts and a memory-mapped register interface. | The same core idea is now integrated with peripheral buses, clock/reset, pinmux, DMA and low-power wakeup logic. |

**Documented history:** Intel's 1979 handbook includes the 8251A USART; National Semiconductor AN-493 is dated April 1989; FreeBSD's UART tutorial is dated 13 January 1996; the Cambridge chapter describes the 8250 PC adapter.  
**Engineering interpretation:** the move from discrete UART chips to integrated SoC IP follows the general integration trend—lower board component count, shorter internal paths, shared clocks, bus-visible registers and tighter interrupt/DMA/power integration. This is an interpretation of the public architecture trend, not a claim about any one company's internal decision.

Sources:
- [Intel 1979 Peripheral Design Handbook](https://www.bitsavers.org/components/intel/_dataBooks/1979_Intel_Peripheral_Design_Handbook.pdf), 8251A listing and USART application note.
- [National Semiconductor AN-493, April 1989 — INS8250 / NS16450 / NS16550AF comparison](https://www.alldatasheet.com/html-pdf/1731698/NSC/INS8250A/63/1/INS8250A.html).
- [FreeBSD Serial and UART Tutorial, 13 January 1996](https://docs.freebsd.org/en/articles/serial-uart/).
- [Cambridge University Press — 8250/8251 Programmable Communication Interface, *IBM-PC in the Laboratory*](https://www.cambridge.org/core/books/abs/ibmpc-in-the-laboratory/82508251-programmable-communication-interface/96AD89F44243E18BB961ACA4AE129A14).
- [OpenTitan UART documentation](https://opentitan.org/book/hw/ip/uart/index.html).

### 1.2 UART versus USART

| Term | Meaning | Typical distinction |
|---|---|---|
| UART | Universal Asynchronous Receiver/Transmitter | Asynchronous character framing; no forwarded serial clock required |
| USART | Universal Synchronous/Asynchronous Receiver/Transmitter | May support both asynchronous framing and synchronous clocked modes |
| Serial line driver/transceiver | Electrical interface device | Converts logic-level signals to the voltage/current/differential signaling required by a cable or bus |
| Terminal/TTY layer | Software abstraction | Provides line discipline, buffering and character-device semantics |

Do not assume that a USART's synchronous mode is simply another UART baud-rate setting. Synchronous mode has different clocking and framing rules.

---

## 2. Electrical and logical interfaces

### 2.1 Minimum two-wire UART

~~~text
SoC UART                         External UART device
---------                        --------------------
TXD  --------------------------> RXD
RXD  <--------------------------  TXD
GND  ---------------------------  GND
~~~

TXD and RXD are separate unidirectional signals. Both can operate simultaneously. There is no shared bit clock.

**Idle polarity:** the common UART logic-level line is high while idle. A start bit is a low level. The receiver detects a high-to-low transition, synchronizes its local sampling process, and samples near the center of each bit.

### 2.2 UART logic is not RS-232 voltage signaling

This distinction prevents board damage.

| Interface at the SoC boundary | Typical electrical meaning |
|---|---|
| LVCMOS UART | Single-ended logic levels, e.g. a pad bank operating at 1.8 V or 3.3 V |
| RS-232 | Inverted, bipolar line signaling with voltages outside normal SoC GPIO limits; requires an RS-232 transceiver |
| RS-485 | Differential signaling through an external transceiver; driver-enable/receiver-enable and bus termination/biasing matter |
| USB-to-UART adapter | USB on the PC side and logic-level UART on the adapter's UART side; adapter voltage must match the target |

Never connect a true RS-232 line directly to an SoC GPIO/UART pad. Use the appropriate level-translating transceiver. Verify the adapter's TX/RX voltage level and common-ground requirements before connecting it.

### 2.3 Optional modem-control signals

Names are traditionally active-low on many 16550-style interfaces; the suffix `_n` is used here to make polarity explicit.

| Signal | Common direction at a DTE | Purpose |
|---|---|---|
| RTS_n | Output | Request-to-send / receiver-ready convention, depending on configured flow-control semantics |
| CTS_n | Input | Clear-to-send gate for local transmitter |
| DTR_n | Output | Data-terminal-ready status |
| DSR_n | Input | Data-set-ready status |
| DCD_n | Input | Carrier-detect status |
| RI_n | Input | Ring-indicator status |

**Hardware flow-control convention:** a local UART typically pauses TX when its CTS input indicates the peer is not ready. Its RTS output can advertise local RX readiness. The exact active polarity and board-level cross-connection must follow the selected UART/transceiver convention. RTS/CTS are not automatically enabled merely because the pins exist.

---

## 3. Character frame format

A common configuration is **8N1**: eight data bits, no parity, one stop bit.

~~~text
Idle   Start       Data bits, LSB first                 Stop   Idle
  1      0       d0 d1 d2 d3 d4 d5 d6 d7                  1      1
--------\_______|__|__|__|__|__|__|__|___________________________
          one bit per cell; line is high between characters
~~~

For a general character:

1. Idle state: logic 1.
2. Start bit: logic 0 for one bit period.
3. Data field: commonly 5–8 bits in classic UARTs; some IP supports 9-bit modes.
4. Optional parity bit: even or odd parity.
5. Stop field: logic 1 for one, 1.5 or two bit periods in implementations that support those choices.

Many modern SoC UARTs implement a narrower subset. For example, OpenTitan documents 8 data bits, optional even/odd parity and one stop bit. Do not infer that every UART IP implements every legacy word length or stop-bit option.

### 3.1 Bit order and parity

- The common 16550-style convention sends the least-significant data bit first.
- Even parity sets the parity bit so the total number of ones in data plus parity is even.
- Odd parity sets the parity bit so the total number of ones is odd.
- Parity detects some bit errors but is not a checksum, CRC or error-correction code. An even number of bit flips can go undetected.

Example: byte 0x53 = binary 0101_0011, transmitted LSB first as 1,1,0,0,1,0,1,0.
- Data contains four ones.
- Even parity bit = 0.
- Odd parity bit = 1.

### 3.2 Error conditions

| Condition | Meaning | Typical hardware indication |
|---|---|---|
| Parity error | Received parity does not match configured parity rule | Parity-error status/interrupt |
| Framing error | Stop-bit sample is not high | Framing-error status/interrupt |
| Break | RX remains low for longer than a character/break threshold | Break status/interrupt |
| RX overrun | A new completed character cannot be stored because the receive buffer/FIFO is full | Overrun/overflow status |
| False start | A short low glitch is detected but the line returns high before the expected start-bit center | Receiver rejects the candidate frame |
| RX timeout | FIFO has partial data but no new byte arrives for a programmed interval | Timeout interrupt on implementations that support it |

A framing error does not prove that the remote device used the wrong baud rate; noise, disconnection, line inversion, wrong pinmux, clock error or an incomplete/break condition can cause it.

---

## 4. Baud rate and timing

### 4.1 Baud rate versus payload throughput

For ordinary binary UART NRZ signaling, one symbol carries one bit, so baud and line bit rate are numerically equal. Payload throughput is lower because start, parity and stop bits consume bit periods.

For 8N1:
- 1 start bit
- 8 data bits
- 0 parity bits
- 1 stop bit
- Total = 10 transmitted bit periods per payload byte

Therefore:

\[
R_{payload} = \frac{R_{baud}}{10}\quad\text{bytes/s}
\]

At 115,200 baud, ideal 8N1 payload throughput is 11,520 bytes/s, not 115,200 bytes/s.

At 3,000,000 baud, ideal 8N1 payload throughput is 300,000 bytes/s before software, flow-control, idle-gap and system overhead.

### 4.2 Integer divisor baud generator

A classic 16550-style implementation commonly derives a 16× receive/transmit timing clock from a source clock:

\[
D = \frac{f_{uart\_clk}}{16 \times R_{baud}}
\]

The divisor is an integer in the implementation's supported range. The actual baud is:

\[
R_{actual} = \frac{f_{uart\_clk}}{16D}
\]

Example:
- UART clock = 48 MHz
- Requested baud = 115,200
- Ideal divisor = 48,000,000 / (16 × 115,200) = 26.04167
- Programmed divisor = 26
- Actual baud = 48,000,000 / 416 = 115,384.615
- Error = +0.1603%

\[
Error(\%) = 100 \times \frac{R_{actual}-R_{requested}}{R_{requested}}
\]

The divider is only one part of the error budget. Include oscillator tolerance, PLL error, divider quantization, temperature drift, jitter and the remote transmitter's error.

### 4.3 Fractional/NCO baud generation

A fractional divider or numerically controlled oscillator (NCO) can approximate a requested baud rate more accurately than a coarse integer divisor. A phase accumulator emits a tick when its accumulated phase crosses a threshold. The average tick rate can be fractional relative to the input clock; individual tick intervals may alternate between adjacent integer clock counts.

OpenTitan documents this NCO relation for its 16-bit NCO and 16× oversampling architecture:

\[
NCO = \frac{16 \times 2^{16} \times R_{baud}}{f_{pclk}}
     = \frac{2^{20} \times R_{baud}}{f_{pclk}}
\]

The programmed field is integer, so the implementation must calculate the quantization error and verify that the requested rate is representable. Use 64-bit arithmetic for the intermediate multiplication; the OpenTitan programmer guide explicitly warns about 32-bit overflow and field truncation.

Example using the documented equation:
- pclk = 24 MHz
- baud = 115,200
- NCO ideal = 1,048,576 × 115,200 / 24,000,000 = 5,033.1648
- NCO programmed = 5,033
- The implementation's exact realized rate should be computed from the actual NCO recurrence and field width, not guessed from the rounded register value.

A generic NCO is not automatically equivalent to every 16550 divisor generator. Use the exact IP's formula, width, accumulator behavior and clock assumptions.

### 4.4 RX oversampling and center sampling

A common receiver samples RX at 16× the configured baud rate.

1. Synchronize the asynchronous RX input into the UART clock domain.
2. Detect a high-to-low transition.
3. Wait approximately half a bit (8 oversample ticks).
4. Confirm the line is still low; otherwise reject a false start.
5. Sample data bit 0 at the center of its bit cell.
6. Sample each following data bit one bit period later.
7. Sample optional parity and stop bits.
8. Push the completed character and status into the RX FIFO.

For 16× oversampling, relative to the falling start edge:
- Start-center confirmation: 8 ticks.
- Data bit 0 center: 24 ticks.
- Data bit 1 center: 40 ticks.
- …
- Data bit 7 center: 136 ticks.
- Stop-bit center for 8N1: 152 ticks.

A majority filter around the center sample can reject narrow noise pulses. It costs logic and may change exact sampling placement; verify it against the intended timing budget.

The OpenTitan theory-of-operation document derives an approximate receiver tolerance of about ±5% if one side is ideal and about ±2.5% per side when both endpoints may have opposite errors, for its stated 16× sampling and frame assumptions. Treat this as an illustrative timing analysis, not a universal guarantee for every word length, filter or UART implementation.

---

## 5. Block-level architecture

~~~mermaid
flowchart LR
  BUS[APB / AXI-Lite / TL-UL] --> REG[Register decoder and control]
  REG --> TXFIFO[TX FIFO]
  REG --> RXFIFO[RX FIFO]
  REG --> BAUD[Baud generator / NCO]
  TXFIFO --> TXFSM[TX FSM and shift register]
  BAUD --> TXFSM
  RXPIN[RXD asynchronous pin] --> SYNC[Input synchronizer / noise filter]
  SYNC --> RXFSM[RX FSM and sampler]
  BAUD --> RXFSM
  RXFSM --> RXFIFO
  TXFSM --> TXPIN[TXD pin]
  REG --> FLOW[RTS / CTS / modem control]
  FLOW --> TXFSM
  RXFIFO --> IRQ[Interrupt and timeout logic]
  TXFIFO --> IRQ
  REG --> IRQ
  IRQ --> CPU[Interrupt controller / CPU]
  TXFIFO <--> DMA[Optional DMA request / data path]
  RXFIFO <--> DMA
~~~

A practical UART IP may contain:

- Bus interface and register decoder.
- TX holding register/FIFO and TX shift register.
- RX synchronizer/filter, sampling counter, RX shift register and FIFO.
- Baud-rate divider or NCO.
- Parity generation/checking.
- Stop-bit and break detection.
- Flow-control/modem-status logic.
- Interrupt state/enable logic.
- Optional DMA request/acknowledge signals.
- Optional loopback, test and pin-override controls.

**Implementation variation:** FIFO depth, bus protocol, clocking, register offsets, modem controls, DMA interface, oversampling ratio and parity/word-length options are implementation-specific.

---

## 6. TX and RX state machines

### 6.1 Transmitter

Conceptual states:

| State | Behavior |
|---|---|
| TX_IDLE | Drive TXD high; wait for FIFO data and CTS permission if enabled |
| TX_START | Load shift register and drive start bit low |
| TX_DATA | Shift one data bit per baud tick, LSB first in the common format |
| TX_PARITY | Emit computed parity if enabled |
| TX_STOP | Drive high for configured stop duration |
| TX_NEXT | Start next character or return to idle |

Critical RTL rule: a byte entering the TX FIFO is not necessarily transmitted immediately. A separate shift register owns the active character. Do not pop a FIFO entry until the transmitter can safely capture it.

The TX-empty and TX-done meanings must be distinguished:
- FIFO empty: no queued bytes remain.
- TX done/serializer idle: the final stop bit has completed and the line is idle.
A software console that powers down the UART as soon as the FIFO becomes empty can truncate the last character.

### 6.2 Receiver

Conceptual states:

| State | Behavior |
|---|---|
| RX_IDLE | Wait for synchronized RXD low |
| RX_START_CHECK | Re-sample near start-bit center; reject glitch if high |
| RX_DATA | Sample configured number of data bits at bit centers |
| RX_PARITY | Capture and check parity if enabled |
| RX_STOP | Validate stop bit(s) |
| RX_PUSH | Write data and per-character error status to FIFO |
| RX_RECOVER | Return to idle; handle break or continuous-low condition |

Store status with the character or in an explicitly defined error/status queue. If software reads data and a separate status register without a defined association, back-to-back bytes can make the error appear attached to the wrong character.

### 6.3 Synchronizer and CDC

RXD is asynchronous to the UART peripheral clock. A typical implementation uses a two-flop synchronizer before edge detection. A synchronizer reduces metastability propagation probability; it does not make metastability mathematically impossible. Use library-approved synchronizer cells/attributes and CDC constraints.

If UART has a separate functional clock, do not independently synchronize multi-bit FIFO data buses bit-by-bit. Use a proper asynchronous FIFO or handshake for multi-bit transfers.

---

## 7. FIFOs, interrupts and DMA

### 7.1 Why FIFOs matter

Without a FIFO, the CPU may need to service each received character before the next one completes. At high baud rates, interrupt latency can exceed the time available to prevent overwrite.

A FIFO:
- Absorbs short CPU/interrupt latency bursts.
- Allows watermark interrupts instead of one interrupt per byte.
- Supports DMA bursts.
- Separates serial bit timing from bus timing.

FIFO depth is not a throughput increase by itself. It increases the time available for software or DMA to service the data.

For a receive FIFO of depth N and 8N1 framing:

\[
T_{buffer} = \frac{10N}{R_{baud}}
\]

For a 64-byte FIFO at 115,200 baud:
- Buffering time = 640 / 115,200 = 5.556 ms.

For a 64-byte FIFO at 3 Mbaud:
- Buffering time = 640 / 3,000,000 = 213.3 µs.

The actual safe service deadline depends on FIFO occupancy at the moment the interrupt/DMA request is asserted, not simply the full FIFO depth.

### 7.2 Interrupt sources

Typical sources:
- RX watermark / data available.
- TX watermark / holding FIFO space available.
- TX complete.
- RX timeout.
- RX overflow/overrun.
- Parity error.
- Framing error.
- Break detected.
- Modem-status change.

A W1C (write-one-to-clear) interrupt register is common, but not universal. Read the selected IP register specification before writing a handler. A read of the data register may pop the FIFO; a status read may be clear-on-read in some legacy implementations.

### 7.3 DMA integration

- RX DMA drains the RX FIFO into a memory buffer.
- TX DMA fills the TX FIFO from a memory buffer.
- RX timeout can be useful to flush a short final packet that never reaches the watermark.
- DMA buffers need the platform's cache-coherency/synchronization rules.
- Peripheral register accesses and DMA buffer memory have different ordering/coherency requirements.
- For cyclic RX DMA, software must track producer/consumer position and prevent overwrite.

A common bug is to configure a high RX watermark but omit a timeout or end-of-packet mechanism. A short message can remain buffered forever if it never reaches the watermark.

---

## 8. Register programming

### 8.1 16550-compatible register model

The classic 16550 model reuses register offsets based on read/write direction and the DLAB (Divisor Latch Access Bit) in the Line Control Register.

| Offset | DLAB=0 read | DLAB=0 write | DLAB=1 read/write |
|---:|---|---|---|
| 0x0 | RBR — receive buffer | THR — transmit holding | DLL — divisor low |
| 0x1 | IER — interrupt enable | IER — interrupt enable | DLM — divisor high |
| 0x2 | IIR — interrupt identification | FCR — FIFO control | Implementation-specific behavior |
| 0x3 | LCR — line control | LCR — line control | LCR — line control |
| 0x4 | MCR — modem control | MCR — modem control | MCR — modem control |
| 0x5 | LSR — line status | Often reserved/implementation-specific | Same |
| 0x6 | MSR — modem status | Often reserved/implementation-specific | Same |
| 0x7 | SCR — scratch | SCR — scratch | Same |

This table is a compatibility-oriented reference. Verify register stride, access width, reserved bits, FIFO semantics, interrupt priorities and DLAB behavior in the exact implementation's datasheet.

### 8.2 Example OpenTitan register map

OpenTitan's public UART uses a different register map. The following offsets are an implementation example, not a generic UART standard.

| Offset | Register | Purpose |
|---:|---|---|
| 0x00 | INTR_STATE | Interrupt state; selected error/done fields are W1C |
| 0x04 | INTR_ENABLE | Interrupt enables |
| 0x08 | INTR_TEST | Interrupt test |
| 0x0C | ALERT_TEST | Alert test |
| 0x10 | CTRL | TX/RX enables, NCO, parity and loopback controls |
| 0x14 | STATUS | Live status |
| 0x18 | RDATA | Read RX data |
| 0x1C | WDATA | Write TX data |
| 0x20 | FIFO_CTRL | FIFO reset and watermark levels |
| 0x24 | FIFO_STATUS | FIFO occupancy/status |
| 0x28 | OVRD | TX pin override |
| 0x2C | VAL | Oversampled values |
| 0x30 | TIMEOUT_CTRL | RX timeout control |

OpenTitan documents a 64×8-bit RX FIFO, 32×8-bit TX FIFO, programmable baud rate, 8-bit data, optional even/odd parity and one stop bit. Those are properties of that reference IP.

### 8.3 Safe initialization sequence

A generic firmware sequence is:

1. Enable the UART peripheral clock and release its reset.
2. Configure pinmux and pad electrical settings for TX/RX; configure RTS/CTS if used.
3. Disable TX/RX while changing format and baud settings.
4. Reset/flush TX and RX FIFOs using the documented reset mechanism.
5. Program baud divisor/NCO using the actual peripheral clock frequency.
6. Program data width, parity and stop format.
7. Program FIFO watermark and timeout behavior.
8. Clear stale error/interrupt state using the documented semantics.
9. Enable required UART interrupt sources and the CPU interrupt route.
10. Enable RX and TX.
11. Start DMA only after descriptors and buffers are correctly initialized and visible to the DMA engine.

Do not copy the OpenTitan sequence or offsets into a 16550 or vendor UART driver. The register programming model must match the selected IP.

---

## 9. Flow control and throughput planning

### 9.1 RTS/CTS

Hardware flow control prevents the sender from overrunning the receiver when software or downstream processing cannot keep up.

A useful design bound is:

\[
FreeSlots \ge \left\lceil \frac{R_{baud}\times T_{reaction}}{BitsPerCharacter} \right\rceil + Margin
\]

Example:
- Baud = 3,000,000
- 8N1 = 10 bits/character
- Peer reaction time after RTS changes = 100 µs
- In-flight characters = 3,000,000 × 100 µs / 10 = 30 bytes
- Reserve at least 30 free FIFO slots plus shift-register/cable/implementation margin.

This is an illustrative sizing calculation. The real reaction time must include peer sampling, remote FIFO, remote serializer, board delay and any bytes already in flight.

### 9.2 Software flow control

XON/XOFF uses in-band control characters (commonly 0x11 and 0x13 in traditional ASCII-based terminal conventions). It consumes the same data channel and can conflict with arbitrary binary payloads unless the protocol escapes or reserves those values. Hardware RTS/CTS does not consume payload characters.

### 9.3 When UART is the wrong transport

UART is useful for console, control and modest streaming rates. It is not a replacement for USB, Ethernet, PCIe or a high-speed synchronous serial interface when high throughput, addressing, robust packet framing, retransmission or standardized discovery is required.

---

## 10. SoC integration dependencies

~~~mermaid
flowchart TD
  CPU[CPU / firmware] --> BUS[Peripheral bus]
  BUS --> UART[UART register and datapath]
  CLK[Clock controller] --> UART
  RST[Reset controller] --> UART
  PINS[Pinmux / pad ring] <--> UART
  UART --> IRQ[Interrupt controller]
  UART <--> DMA[DMA engine, if supported]
  DMA <--> MEM[System memory]
  PWR[Power manager] --> UART
  PWR --> PINS
  UART --> TX[TXD / optional RTS]
  RX[RXD / optional CTS] --> UART
~~~

Review these contracts during integration:

- **Address map:** register base, aperture, access width, endianness and privilege/security attributes.
- **Clock:** source frequency, clock gating, rate changes and baud recalculation.
- **Reset:** FIFO, interrupt, output-idle and modem-control reset values.
- **Power:** wake-on-RX requirements, pad retention and whether the UART clock is available in sleep.
- **Pinmux:** correct peripheral function, drive strength, input enable and voltage bank.
- **Interrupt:** polarity, level/edge behavior, routing, priority and W1C handling.
- **DMA:** request thresholds, burst behavior, memory coherency, timeout/partial-buffer policy.
- **Debug:** console UART should remain available early enough for boot diagnostics; avoid circular dependency where boot debug requires a clock or pinmux configuration that has not yet been initialized.

---

## 11. Pre-silicon verification strategy

### 11.1 Directed tests

- Reset defaults and FIFO reset.
- TX 0x00, 0xFF, 0x55, 0xAA and walking-bit patterns.
- RX and TX at minimum/maximum supported baud.
- All supported data widths, parity and stop configurations.
- Back-to-back characters with minimum legal inter-character gap.
- TX FIFO full/empty and RX FIFO full/empty.
- FIFO watermark boundary conditions.
- CTS deassertion in idle, start, data and stop phases.
- RTS threshold transitions.
- Parity error, framing error, break, false start and overrun.
- Loopback mode.
- Reset during active TX and RX.
- Clock gating and wake-on-RX.
- DMA with aligned, unaligned and boundary-crossing buffers as supported.

### 11.2 Randomized tests

Randomize:
- TX and RX baud offsets independently within and beyond the intended tolerance.
- Start-bit phase relative to the UART peripheral clock.
- Noise pulses of varying widths and locations.
- Parity/stop settings and character values.
- FIFO fill/drain timing.
- CTS transitions and remote reaction delay.
- Interrupt masking and service latency.
- Reset assertion at each state.
- Clock frequency changes and low-power entry/exit.

### 11.3 Scoreboard

The reference model should reconstruct a character from the serial pin using the configured baud/format, then compare:
- received data,
- parity/frame/break status,
- FIFO ordering,
- interrupt behavior,
- TX pin waveform and bit-cell duration,
- no duplicate, dropped or reordered characters.

### 11.4 Useful assertions (illustrative SystemVerilog)

~~~systemverilog
// TX must remain high while idle and no transmission is active.
property tx_idle_high;
  @(posedge clk) disable iff (!rst_n)
    (tx_idle && !tx_active) |-> txd;
endproperty
assert property (tx_idle_high);

// A FIFO push must not occur when the FIFO is full.
property no_rx_push_when_full;
  @(posedge clk) disable iff (!rst_n)
    rx_fifo_full |-> !rx_fifo_push;
endproperty
assert property (no_rx_push_when_full);

// A TX FIFO pop must correspond to a transmitter load/accept event.
property tx_pop_has_consumer;
  @(posedge clk) disable iff (!rst_n)
    tx_fifo_pop |-> tx_load;
endproperty
assert property (tx_pop_has_consumer);

// The TX line is low for the start bit after a launch.
property tx_start_bit;
  @(posedge baud_tick) disable iff (!rst_n)
    tx_start_launch |=> !txd;
endproperty
assert property (tx_start_bit);
~~~

These are conceptual examples. Adapt sampling regions, pulse semantics, FIFO handshake definitions and reset style to the actual RTL. Do not assert a one-cycle condition if the design intentionally uses a registered handshake with a later acceptance cycle.

### 11.5 Coverage

Cover:
- every TX/RX FSM transition,
- all supported frame formats,
- FIFO occupancy at 0, 1, watermark−1, watermark, depth−1 and depth,
- all error flags,
- CTS changes at every TX state,
- reset in every active state,
- baud error bins and start-edge phase bins,
- RX false-start pulse widths,
- simultaneous TX and RX,
- interrupt masking/unmasking and pending events,
- DMA partial-buffer timeout and watermark completion.

---

## 12. Post-silicon bring-up and debug

### 12.1 First-light checklist

1. Confirm peripheral power and clock.
2. Read the UART peripheral identification/version register if one exists.
3. Confirm reset has completed and TXD idles high.
4. Verify pinmux, pad input enable, voltage bank and board routing.
5. Confirm the external adapter uses logic-level UART, not RS-232 voltage directly.
6. Connect common ground and cross TX-to-RX.
7. Configure both ends identically (baud, data, parity, stop).
8. Start with a conservative baud such as 115200, 8N1.
9. Send 0x55 repeatedly; this produces alternating transitions and is useful for bit-time measurement.
10. Capture TXD/RXD with a logic analyzer or oscilloscope.
11. Verify FIFO and interrupt status before enabling DMA.
12. Increase baud only after timing and signal integrity are understood.

### 12.2 Waveform-based diagnosis

| Observation | Likely causes to investigate |
|---|---|
| TXD never toggles, remains high | TX disabled, FIFO not written, wrong clock/reset, wrong pinmux, wrong pad output enable |
| TXD stuck low | Break/override active, reset polarity issue, pinmux conflict, pad short or incorrect output control |
| Correct TX waveform but no RX data | TX/RX not crossed, wrong adapter voltage, missing ground, RX pinmux/input enable, wrong baud/format |
| Repeated framing errors | Baud mismatch, inverted logic, noise, wrong stop configuration, wrong sampling clock |
| Parity errors only | Parity enable/polarity mismatch, data corruption, sampling margin issue |
| Data lost at high rate | FIFO too shallow, watermark too high, interrupt latency, DMA request bug, CTS ignored |
| Last byte truncated during sleep | Firmware used FIFO-empty instead of serializer-idle/TX-done |
| RX works at low rate only | Baud error, oversampling/NCO limit, clock drift, pad bandwidth or signal integrity |
| Random first-byte corruption | RX synchronizer/false-start handling, receiver enabled mid-frame, stale FIFO or reset release |

### 12.3 Measurement

For a 115200-baud signal:

\[
T_{bit} = \frac{1}{115200} \approx 8.6806\ \mu s
\]

For 3-Mbaud:

\[
T_{bit} = \frac{1}{3,000,000} \approx 333.33\ ns
\]

Measure a long run of alternating bits or the 0x55 pattern. Do not infer baud from a single edge if the waveform includes rise/fall delay, ringing or trigger uncertainty.

### 12.4 Characterization matrix

Sweep:
- baud rate,
- TX/RX clock source and divider/NCO setting,
- voltage and temperature,
- cable length and adapter,
- logic voltage and edge rate,
- RX noise filter setting,
- FIFO watermark and interrupt service latency,
- CTS reaction time,
- clock source tolerance.

Record the maximum error-free baud and the failure signature, not merely a pass/fail result.

---

## 13. Worked engineering examples

### Example A — 115200 baud, 8N1

- Bit time = 8.6806 µs.
- Character time = 10 × 8.6806 µs = 86.806 µs.
- Payload rate = 11,520 bytes/s.
- A 64-byte FIFO represents 5.556 ms of data from empty to full.

### Example B — 3 Mbaud, 8N1

- Bit time = 333.33 ns.
- Character time = 3.333 µs.
- Payload rate = 300,000 bytes/s.
- A 32-byte FIFO represents about 106.7 µs from empty to full.
- At this rate, a 100 µs software service delay can consume nearly the entire 32-byte buffer. DMA or hardware flow control may be required.

### Example C — CTS reaction budget

At 3 Mbaud, 8N1 and 100 µs peer reaction:
- 30 additional characters can arrive after local flow-control deassertion.
- Add remote serializer and pipeline margin.
- Assert RTS while enough free FIFO space remains; do not wait until the FIFO is nearly full.

### Example D — UART versus audio bandwidth

A single 3-Mbaud 8N1 UART carries at most 300 kB/s of payload before higher-layer overhead. A 32-channel, 48-kHz, 32-bit audio stream is:

\[
32 \times 48,000 \times 4 = 6,144,000\ bytes/s
\]

A UART is not suitable for this raw audio stream. Use the appropriate audio serial interface and DMA architecture (I²S/TDM, SoundWire or HDA as applicable).

---

## 14. Common design bugs and their root causes

1. **Off-by-one baud counter:** first bit or stop bit is one clock too short/long.
2. **Wrong first-bit timing:** the receiver does not center-sample after start detection.
3. **No RX synchronizer:** asynchronous input metastability reaches FSM logic.
4. **Synchronizer bypassed by loopback:** internal loopback and external RX path have different timing; test both.
5. **FIFO pop before data capture:** first byte is duplicated or lost.
6. **RX error/data association bug:** error status is delayed by one character or overwritten.
7. **Incorrect TX-empty meaning:** power manager disables clock before final stop bit.
8. **CTS sampled only at character launch:** transmission continues despite CTS changing, contrary to intended flow-control behavior.
9. **RTS asserted too late:** in-flight bytes overflow RX FIFO.
10. **NCO truncation/overflow:** requested baud is not representable; integer arithmetic overflows.
11. **Wrong source clock assumption:** firmware calculates divisor using nominal rather than actual peripheral clock.
12. **Break detection off by one:** long-low input produces repeated framing errors rather than one break event.
13. **W1C misuse:** firmware clears an unrelated pending error or loses an event during read-modify-write.
14. **Clock gating race:** TX/RX FSM stops mid-character.
15. **Pinmux/pad mismatch:** internal UART works in simulation but package pin does not toggle.
16. **Electrical mismatch:** true RS-232 levels are connected directly to a low-voltage SoC pad.
17. **DMA tail loss:** final partial RX packet never reaches watermark and timeout is not configured.
18. **FIFO reset while active:** in-flight TX/RX state and FIFO contents become inconsistent.

---

## 15. Security and robustness considerations

UART is often exposed as a boot console or debug port. Review:
- Whether boot ROM permits an unrestricted command shell.
- Whether debug console access is disabled or authenticated in production lifecycle states.
- Whether sensitive boot logs, keys, memory addresses or credentials are printed.
- Whether a break condition can enter a ROM monitor or recovery mode.
- Whether console input can overflow software parsers or trigger unsafe command handlers.
- Whether the UART remains powered/clocked in secure low-power states.
- Whether DMA can access protected memory and whether the DMA path obeys IOMMU/firewall policy.

The UART electrical protocol does not provide encryption, authentication or integrity protection. Those properties must be supplied by the higher-level protocol and system security architecture.

---

## 16. Hands-on labs

### Lab 1 — Decode a serial waveform
Capture 0x55, 0xA3 and 0x00 at 115200 8N1. Mark start, data, stop, bit period and LSB-first order. Repeat with even parity.

### Lab 2 — Baud generator calculator
Write a script to calculate:
- integer divisor,
- actual baud,
- percentage error,
- NCO field,
- NCO quantization error,
for a set of peripheral clock frequencies and requested baud rates. Reject values outside the actual IP field range.

### Lab 3 — RTL TX controller
Implement TX idle/start/data/parity/stop states, a shift register and a programmable baud tick. Verify no gaps are inserted between queued characters unless required.

### Lab 4 — RX oversampling
Implement a two-flop synchronizer, 16× sampler, start-bit qualification, center sampling and framing/parity error reporting. Inject narrow glitches.

### Lab 5 — FIFO and flow control
Integrate TX/RX FIFOs, watermark interrupts and RTS/CTS. Model a peer with 100 µs reaction delay and prove no overflow under the selected threshold.

### Lab 6 — DMA and Linux
Use an RX DMA ring with a timeout for short packets. Add the UART to the Linux serial core using the platform's actual register/IRQ/clock resources. Measure interrupt rate and CPU load with and without DMA.

---

## 17. Interview questions

1. Why does UART need a start bit if there is no clock?
2. Why is the UART line idle high?
3. What is the difference between baud rate and payload throughput?
4. Why is 8N1 ten bit periods per byte?
5. Why does a receiver sample near the center of each bit?
6. Why use 16× oversampling? Is 16× mandatory?
7. How does a fractional NCO improve baud accuracy?
8. What happens if TX and RX baud rates differ by 3%?
9. What is the difference between parity error, framing error, break and overrun?
10. Why does a FIFO reduce interrupt pressure?
11. Why is FIFO empty different from TX complete?
12. How should RTS/CTS thresholds account for in-flight bytes?
13. What is DLAB in a 16550-compatible UART?
14. Why is the 16550 register map called de facto rather than universal?
15. Why must RXD pass through a synchronizer?
16. Why should a multi-bit FIFO not be synchronized one bit at a time?
17. How can a baud-rate change corrupt a character already in flight?
18. What is the difference between a logic-level UART and RS-232?
19. Why might RX DMA need a timeout in addition to a watermark?
20. How would you debug a UART that works at 115200 but fails at 3 Mbaud?

---

## 18. Design-review checklist

- [ ] UART feature set and supported frame formats are documented.
- [ ] Baud generator formula, width, range and error are verified.
- [ ] RX synchronizer and CDC constraints are reviewed.
- [ ] Start-bit qualification and center sampling are verified.
- [ ] FIFO depth and watermark are sized for worst-case service latency.
- [ ] Error status is associated with the correct received character.
- [ ] TX FIFO empty and serializer complete are separate status conditions.
- [ ] CTS/RTS polarity, timing and in-flight byte margin are specified.
- [ ] Register offsets, reset values, W1C and read-pop semantics are documented.
- [ ] Interrupt priority, masking and clearing are verified.
- [ ] DMA tail/timeout and cache synchronization are addressed.
- [ ] Clock, reset, pinmux, pad voltage and wakeup dependencies are reviewed.
- [ ] Production debug-console security policy is defined.
- [ ] Board-level TX/RX voltage compatibility is checked.
- [ ] Post-silicon baud, voltage, temperature and error-rate characterization is planned.

---

## 19. Normative requirements versus implementation examples

| Topic | General UART convention | Implementation-specific example |
|---|---|---|
| Start/stop framing | Asynchronous character framing uses start and stop indication | OpenTitan uses one start, 8 data, optional parity, one stop |
| Bit order | Common UART/16550 convention is LSB first | Verify the selected IP's configured data path |
| Oversampling | Receiver commonly oversamples and center-samples | OpenTitan uses 16× |
| Baud generator | Both ends must use compatible nominal timing | 16550 integer divisor versus OpenTitan NCO |
| FIFO | Optional buffering | OpenTitan RX 64 bytes, TX 32 bytes |
| Register map | No universal UART register map | 16550 offsets or OpenTitan offsets |
| Electrical level | Not specified by UART character framing itself | LVCMOS, RS-232 transceiver or RS-485 transceiver |
| Flow control | Optional | RTS/CTS, XON/XOFF or no flow control |

---

## 20. Authoritative and implementation references

### Historical sources
1. [Intel 1979 Peripheral Design Handbook](https://www.bitsavers.org/components/intel/_dataBooks/1979_Intel_Peripheral_Design_Handbook.pdf) — 8251A USART and peripheral-system context.
2. [National Semiconductor AN-493 (April 1989)](https://www.alldatasheet.com/html-pdf/1731698/NSC/INS8250A/63/1/INS8250A.html) — 8250/16450/16550AF evolution, timing and compatibility.
3. [FreeBSD Serial and UART Tutorial (13 January 1996)](https://docs.freebsd.org/en/articles/serial-uart/) — asynchronous framing and practical serial subsystem background.
4. [Cambridge University Press — 8250/8251 Programmable Communication Interface](https://www.cambridge.org/core/books/abs/ibmpc-in-the-laboratory/82508251-programmable-communication-interface/96AD89F44243E18BB961ACA4AE129A14) — documented PC serial-adapter architecture.

### RTL and register-level implementation
5. [OpenTitan UART overview](https://opentitan.org/book/hw/ip/uart/index.html).
6. [OpenTitan UART theory of operation](https://opentitan.org/book/hw/ip/uart/doc/theory_of_operation.html).
7. [OpenTitan UART programmer's guide](https://opentitan.org/book/hw/ip/uart/doc/programmers_guide.html).
8. [OpenTitan UART register map](https://opentitan.org/book/hw/ip/uart/doc/registers.html).

### Software integration
9. [Linux low-level serial driver API](https://docs.kernel.org/driver-api/serial/driver.html).
10. [Linux serial core and UART driver interfaces](https://docs.kernel.org/driver-api/serial/driver.html).

### Reading discipline
- Use the OpenTitan register map only for OpenTitan-compatible hardware.
- Use the National Semiconductor documentation for 16550-family behavior and compatibility details.
- Use the Linux serial API for OS driver structure, not as a hardware protocol specification.
- Confirm electrical voltage and transceiver requirements from the board schematic and component datasheets.
- Do not treat UART as a packet protocol or assume a universal register map.

---

## 21. Session summary

The key design insight is that UART is a small IP with several system-level contracts: an asynchronous pin must be synchronized; a baud generator must meet an error budget; TX/RX FSMs must sample/launch at the correct bit centers; FIFOs must absorb service latency; flow control must account for bytes already in flight; and software must distinguish FIFO state from wire completion.

**Next lesson — Session 23: USB Architecture.** We will move from a simple asynchronous point-to-point serial link to a host-controlled, packetized, enumerated bus with endpoints, transfer types, DMA, controller state machines and a high-speed PHY.
