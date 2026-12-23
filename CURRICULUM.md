# SoC IP Masterclass — Curriculum

A sequential Basics-to-Masterclass journey from system architecture to protocol-level IP engineering, integration, verification and post-silicon debug.

## Teaching standard for every IP

Every IP/protocol lesson should include:

1. Purpose, use cases and system context.
2. Historical backstory: original problem, dated milestones, predecessor designs and documented design rationale.
3. Architecture: block diagram, sub-blocks, interfaces and data/control paths.
4. Protocol: signals, transaction types, state machines, framing, timing and error handling.
5. Registers and software: address map, reset values, programming sequence and driver interaction.
6. Performance: bandwidth, latency, buffering, arbitration, QoS and power.
7. Integration: address, clock, reset, power, interrupts, DMA, security, pinmux and PHY dependencies.
8. Verification: assertions, directed/random tests, coverage, CDC/RDC, formal and fault injection.
9. Silicon: bring-up, characterization, trace/debug methodology and common failure signatures.
10. Practical exercises, calculations, interview questions and authoritative references.

Historical claims must be sourced and dated. Distinguish normative specification requirements, documented implementation details and engineering interpretation. Never invent proprietary design stories.

## Curriculum roadmap

| Session | Module | Coverage |
|---:|---|---|
| 01 | SoC foundations | SoC anatomy, IP taxonomy, address maps, transaction journeys, clock/reset/power/boot, integration contracts |
| 02 | Interconnect foundations | Masters/hosts, targets/devices, decode, arbitration, shared bus, crossbar, bridge, ordering, backpressure |
| 03 | APB | Setup/access phases, PSEL/PENABLE/PREADY/PSLVERR, register interface, bridge, low-power rationale |
| 04 | AHB / AHB-Lite | Address/data pipelining, HTRANS, HREADY, bursts, arbitration, wait states, split/retry history |
| 05 | AXI fundamentals | Five channels, VALID/READY, independent address/data, IDs, responses, outstanding transactions |
| 06 | AXI advanced | Bursts, unaligned transfers, strobes, ordering, QoS, atomics, AXI-Lite, AXI-Stream, width conversion and performance |
| 07 | Interconnect implementation | Crossbar microarchitecture, muxing, buffering, routing, deadlock, performance and timing closure |
| 08 | NoC | Routers, links, virtual channels, packetization, topology, routing, flow control, QoS, coherent transport, deadlock and performance |
| 09 | CPU subsystem | ISA vs microarchitecture, pipeline, hazards, retirement, privilege, MMU/MPU, TLB, PMP/PMA, exceptions, interrupts, debug, boot and bus adapters |
| 10 | Cache and coherency | Cache hierarchy, write policies, snoop, directory, ACE/CHI concepts, barriers and DMA coherency |
| 11 | SRAM / ROM / OTP | Macro interfaces, banking, ECC, scrambling, retention, BIST, ROM integrity and fuse semantics |
| 12 | DDR / LPDDR | DRAM organization, ACT/PRE/RD/WR/REF commands, timing, refresh, bank scheduling, address mapping, bandwidth/latency, DDR/LPDDR/HBM trade-offs, PHY training, SI/PI, ECC/RAS and silicon characterization |
| 13 | DMA architecture | Descriptors, rings, scatter-gather, alignment, IOMMU, coherency, interrupts and throughput |
| 14 | Clock architecture | PLLs, reference sources, frequency synthesis, muxes, dividers, glitch-free switching, ICG/clock gating, jitter, phase noise, CTS topologies, skew, setup/hold, CDC/RDC, clock monitors, DVFS sequencing and silicon characterization |
| 15 | Reset architecture | POR, external/brownout/watchdog/software/debug reset sources, reset trees, asynchronous assertion/synchronous release, reset sequencing, quiesce/drain/isolation, RDC, reset-cause retention, power/clock interaction and silicon recovery |
| 16 | Power management | Power equations and historical rationale, power-domain partitioning, header/footer switches, isolation, retention, level shifters, UPF 4.0 intent, PMU FSMs, Q/P-Channel handshakes, OPP/DVFS, idle residency, wakeup, DMA/cache/NoC quiescence, power-aware verification, IR/inrush and silicon characterization |
| 17 | Interrupt controllers and timers | Edge/level, pending/active lifecycle, GICv2-v4, PLIC, AIA/APLIC/IMSIC, MSI, claim/complete/EOI/deactivate, Arm Generic Timer, RISC-V mtime/mtimecmp, watchdog, latency/jitter, AON, CDC, reset/power, verification and silicon debug |
| 18 | GPIO and pin control | GPIO versus pinctrl, 8255A-era programmable I/O context, pad-ring/I/O-cell architecture, push-pull/open-drain/Hi-Z, pulls, Schmitt input, drive/slew, voltage banks, input synchronizers and filters, interrupt/W1C behavior, pinmux groups/daisy chains, Linux pinctrl/GPIO states, straps, reset/wakeup, RC/debounce calculations, electrical validation and board-level debug |
| 19 | I2C | 1982 origin and two-wire rationale; open-drain/wired-AND pad behavior; SDA/SCL timing; 7-/10-bit addressing; START/repeated-START/STOP; ACK/NACK; multi-controller clock synchronization and arbitration; clock stretching; Standard/Fast/Fm+/Hs/UFm distinctions; pull-up RC sizing; controller/target FSMs, FIFOs, timing registers, CDC/filtering, Linux adapter/client model, bus recovery, UVM/SVA, electrical validation and silicon debug |
| 20 | SPI | Historical Motorola SPI module evidence and de facto-interface caveat; SCLK/MOSI/MISO/CS electrical topology; CPOL/CPHA modes 0–3 and first-bit timing; full-/half-duplex and 3-wire variants; target-specific framing/opcodes; serial NOR WREN/WIP/page program/read; JEDEC SFDP discovery; Dual/Quad/Octal lane phases, DTR and turnaround; controller/target FSMs, FIFOs, command segments, CS timing, APB/AXI-Lite, DMA/XIP, Linux SPI/SPI-NOR frameworks, divider/bandwidth calculations, CDC, assertions, verification and board-level debug |
| 21 | I3C | History and I2C successor rationale; pure/mixed bus electrical modes; SDA/SCL open-drain/push-pull transitions; SDR framing and T-bit parity/end-of-data; PID/BCR/DCR and ENTDAA arbitration; dynamic/reserved address table; broadcast/direct CCCs; IBI/MDB arbitration, Hot-Join and controller-role request; full-I3C versus I3C Basic HDR mode distinctions; HCI/Linux master-driver integration; reset/power/CDC, RTL verification, throughput and silicon debug |
| 22 | UART | Asynchronous serial history and UART/USART distinction; logic-level versus RS-232/RS-485 transceivers; TX/RX framing, LSB-first data, parity, stop and break; integer divisor and fractional/NCO baud generation; 16× oversampling and center sampling; synchronizers/CDC; TX/RX FSMs, FIFOs, watermarks, RTS/CTS and XON/XOFF; 16550 and OpenTitan register models; APB/AXI, interrupts, DMA, Linux serial core, security, assertions, randomized verification, waveform-based silicon bring-up and baud/FIFO/flow-control calculations |
| 23 | USB | Host/device, enumeration, descriptors, endpoints, transfers, controller DMA and PHY |
| 24 | PCIe | History and serial-fabric rationale; RC/Root Port/Endpoint/Switch topology; Transaction/Data Link/Physical layers; lanes, PIPE, refclock and SerDes; LTSSM, TS1/TS2 and equalization; TLP/DLLP formats, posted/non-posted/completion traffic, tags, credits and replay; configuration space, BDF, BAR sizing and enumeration; address translation, IOMMU, DMA, MSI/MSI-X, ordering, MPS/MRRS, AER, reset/ASPM, 64-bit PCIe address to 128-bit AXI bridge, verification, bring-up and signal-integrity characterization |
| 25 | Ethernet | 1973 Xerox PARC origin, DIX/IEEE 802.3 milestones, shared coax/CSMA-CD to switched full duplex; frame fields, VLAN/FCS/IPG; MAC/RS/MII/PCS/PMA/PMD/MDI boundaries; MII/RMII/GMII/RGMII/SGMII/1000BASE-X/XGMII; MDIO Clause 22/45; AN/link training/FEC; AXI-Stream backpressure; TX/RX DMA descriptor ownership, IOMMU, cache coherency and barriers; NAPI, PHYLIB/PHYLINK, RSS/offloads, PAUSE/PFC, IEEE 1588 PHC; clock/reset/power, throughput/pps calculations, assertions, verification, bring-up and SI/thermal characterization |
| 26 | Storage | NAND page/block physics, FTL/ECC/wear leveling; eMMC CMD/CSD/EXT_CSD, CMD0/1/2/3/6/7/8/17/18/24/25, HS200/HS400 tuning, boot0/boot1/GP/RPMB, optional CMDQ/CQE; UFS UPIUs, UTRD/UCD/PRDT, UniPro/M-PHY, UFSHCI, SDB vs MCQ, UIC/Query, Hibern8 and UFS 4.1/5.0; NVMe 2.4 SQ/CQ, phase tags, PRP/SGL, Admin/I/O queues, namespaces and PCIe DMA; IOMMU/cache coherency/barriers, bandwidth/IOPS/latency, power, verification, Linux MMC/UFS/NVMe integration, bring-up and failure analysis |
| 27 | I2S / TDM | Philips I²S history (1986/1996); three-wire synchronous PCM rationale; SCK/BCLK, WS/LRCK and SD; clock-controller versus transmitter/receiver roles; one-BCLK I²S delay, MSB-first two's-complement samples, left/right channel selection; I²S vs left-/right-justified vs PCM/DSP-style framing; TDM frame/slot architecture, frame-sync polarity/width/delay, slot masks and channel maps; sample width vs slot width vs memory container; MCLK/BCLK/WS calculations, 44.1/48-kHz clock families, fractional divider jitter; SoC serializer/deserializer, FIFO, DMA, AXI, CDC, reset and power; ALSA PCM frames/periods, ASoC CPU/codec/platform/machine drivers, DAI TDM APIs; generic register model and safe programming sequence; assertions, scoreboard, randomized verification, waveform/analog debug, characterization and six labs |
| 28 | SoundWire / HDA | SoundWire 2014 origin and two-wire multi-drop rationale; MIPI v1.3 (2025) and SDCA; 48-bit device ID and enumeration; clock/data physical bus; frame rows/columns, control word, payload slots, data ports and channel masks; PCM/PDM; stream allocation/configuration/preparation/enable/disable/deprepare/release; inactive-bank programming and synchronized bank switch; clock scaling/stop/wake; HDA 2004 AC'97 successor history; 24-MHz BCLK, 48-kHz SYNC, SDO/SDI/RST#, isochronous frames, stream tags and sample blocks; codec verbs, function groups/widgets/pin routing; CORB/RIRB rings, 32-bit verbs, 64-bit responses, BDL/BDLE, stream descriptors, CBL/LVI/LPIB, DMA coherency and position buffer; Linux SoundWire bus/ASoC and HDA/ALSA integration; bandwidth and DMA-period calculations; clock/reset/power, CDC, analog amplifier path; verification, assertions, enumeration/stream/DMA/codec debug, six labs and interview questions |
| 29 | Display controller | CRT raster-timing inheritance; DVI/LVDS predecessor roles; HDMI 1.0 (9 Dec 2002), DisplayPort 1.0 (3 May 2006), MIPI DSI (23 May 2006), DSC 1.0 (22 Apr 2014), DSI-2 and DP 2.1b / HDMI 2.2 evolution; display pipeline, framebuffer, plane, CRTC, encoder, bridge and connector; RGB/YUV formats, pitch/stride, offsets, modifiers and multi-planar NV12; H/V active, porches, sync, DE, pixel clock and vblank; crop/scale/rotate, alpha blending, CSC and HDR; fetch DMA, line buffers, FIFOs, AXI/NoC QoS, IOMMU, fences and coherency; 4K60 pixel-clock/framebuffer/bandwidth calculations, multi-plane traffic, FIFO service-gap sizing and underflow; HDMI TMDS/FRL/DDC/SCDC, DP Main Link/AUX/DPCD/MST/link training, MIPI DSI command/video modes, DCS, D-PHY/C-PHY, DSC; generic register groups and safe programming order; clocks, reset, panel power/backlight sequence and CDC; Linux DRM/KMS atomic check/commit, vblank/page flip; SVA, pixel reference model, UVM coverage, six labs, 25 interview questions, bring-up, characterization and failure-signature debug |
| 30 | Camera subsystem | 2005 CSI-2 origin and parallel-bus predecessor trade-offs; CSI-2 v4.2 (15 Dec 2025) public milestone; D-PHY v3.6/C-PHY v3.1 (2025) and PHY-version compatibility; short/long packet formats, Data Identifier, VC/data type, word count, FS/FE, ECC/CRC; D-PHY clock/data lanes and LP/HS states, C-PHY three-wire trios and symbol coding; sensor CCI over I2C/I3C, rails/reference clock/reset sequencing; receiver lane alignment, packet parser, unpacker and ISP pipeline (BLC, DPC, LSC, demosaic, denoise, WB, CCM, tone mapping, statistics); RAW10/12 wire-to-memory expansion, Bayer phase, stride and format; AXI/NoC/DDR DMA, IOMMU/coherency, line/frame buffers, FIFO service-gap sizing and multi-camera bandwidth; SOF/EOF, trigger synchronization and timestamps; Linux V4L2 subdevices/media-controller graph, controls, link-frequency/pixel-rate and stream sequencing; generic register groups and safe programming order; CDC/RDC, reset/clock/power and runtime PM; ECC/CRC/SoT/deskew failure separation; SVA, packet/pixel scoreboards, six labs, 25 interview questions, sensor/receiver/ISP/DMA bring-up, image-quality and voltage/temperature characterization |
| 31 | Security | History and threat model; immutable ROM/Root of Trust; chain of trust, signed manifests, measured vs secure boot; hashes, AES, AEAD, RSA/ECC and post-quantum transition context; KDF/domain separation, opaque key slots, entropy and key manager; OTP/eFuse provisioning, lifecycle and debug authentication; TrustZone/TEE, AXI/NoC firewalls, DMA/IOMMU isolation; rollback, authenticated update and recovery; reset/power/zeroization; UVM/SVA/formal, fault injection, bring-up and characterization |
| 32 | Debug and trace | JTAG/IEEE 1149.1 TAP and boundary-scan history; 16-state FSM, IR/DR, IDCODE/BYPASS/SAMPLE/PRELOAD/EXTEST and BSDL; JTAG vs Arm SWD, DP/AP, CPU halt/step/breakpoints/watchpoints; RISC-V Debug v1.0 DTM/DMI/DM/harts; CoreSight ETM/PTM/STM, ATB, trace IDs, funnel, replicator, CTI/CTM, TMC ETF/ETB/ETR/TPIU; trace synchronization, timestamps, packet reconstruction and exact-ELF requirements; trigger capture, bandwidth, retention and overflow calculations; generic register groups/programming order; clock/reset/power/CDC, debug authentication and lifecycle; Linux perf/CoreSight, OpenCSD, OpenOCD/GDB; UVM/SVA/formal, six labs, 20 interview questions, silicon bring-up and failure reconstruction |
| 33 | Accelerators | GPU/DSP/NPU historical evolution; fixed-function vs programmable compute; SIMD/SIMT/vector and systolic dataflow; MAC arrays, precision/quantization and operation-count conventions; command processors/streams, queues, MMIO and completion; DMA channels for commands/weights/IFM/OFM; SRAM/scratchpad/cache/DDR hierarchy, tiling, reuse, NHWC/NCHW layout and arithmetic intensity; AXI/NoC outstanding traffic, IOMMU, cache coherency, security attributes and ownership; APB/AXI-Lite control, IRQ/fault/PMU, reset/clock/power/DVFS; host CPU, compiler graph partitioning, runtime and firmware contracts; peak-vs-sustained TOPS, roofline and utilization calculations; UVM/SVA/formal, DMA boundary and fault tests, DDR contention, suspend/resume, six labs, interview questions and post-silicon performance/root-cause workflow |
| 34 | PHY and SerDes | Historical parallel-to-serial evolution; controller/PCS/PMA/PMD boundaries; TX encoder/scrambler, gearbox, serializer, driver and FIR taps; RX termination, AFE, CTLE, sampler, CDR, DFE, deserializer and lane deskew; NRZ/PAM4, UI/symbol/bit rate, coding and FEC; channel insertion/return loss, S-parameters, crosstalk, ISI, RJ/DJ and supply-induced jitter; PLL/CDR clock domains and CDC; generic training/calibration sequence with protocol-specific PCIe/USB/Ethernet/UFS/MIPI examples; reset/refclock/rail/power sequencing; lane bonding, polarity and repair; BER confidence, eye margin, PRBS and throughput calculations; illustrative register groups and safe firmware sequence; UVM/SVA, analog/mixed-signal verification, PVT, compliance, BERT/scope/VNA/TDR and silicon failure analysis |
| 35 | Full SoC integration | Historical move from board-level buses to reusable on-chip fabrics; AMBA evolution from AXI/ACE to CHI; IP integration contracts and configuration/errata control; top-level CPU/DSP/GPU/NPU/media/storage/IO architecture; address domains, decode, apertures and example physical map; coherent versus non-coherent initiators, ACE/CHI concepts, DMA ownership, IOVA/SMMU stream IDs, cache maintenance and fences; AXI/NoC topology, bridge/width/clock conversion, outstanding limits, deadlock and error propagation; traffic matrix, display/camera/audio/NPU/PCIe/Ethernet bandwidth calculations, QoS, service latency and FIFO margins; clock graph, PLL/CDC and safe switching; reset dependency, drain/quiesce, reset-cause and RDC; power domains, UPF intent, isolation, retention, level shifting and wake; boot/firmware/device-tree/register ABI; GIC interrupt mapping, security/firewall matrix, fault containment; IP/subsystem/fabric/full-chip verification, SVA/UVM/formal/CDC/RDC/power-aware checks, concurrent stress, fault injection, six labs, interview questions and silicon bring-up/triage |
| 36 | Verification masterclass | UVM, assertions, formal, coverage closure, CDC/RDC, emulation and FPGA prototyping |
| 37 | Post-silicon validation | First power-on, rail/clock/reset sequencing, boot and DDR training, IP/interface smoke and compliance, DMA/coherency, performance counters, worst-case latency/FIFO service gaps, PVT characterization, BER/margin confidence, hypothesis-driven failure isolation, automation/evidence bundles, errata and silicon signoff |
| 38 | Complete SoC engineering capstone | Product requirements and acceptance criteria; heterogeneous reference architecture; IP inventory and integration contracts; address map/register ABI; AXI/NoC/coherency/IOMMU/DMA ownership; DDR bandwidth, QoS and worst-case latency budgets; clock/reset/power dependency and recovery; secure boot and security matrix; firmware/device-tree/driver handoff; cross-IP UVM/SVA/formal/CDC/RDC and fault-injection plan; emulation/FPGA and concurrent workload strategy; post-silicon bring-up, PVT/PHY/performance characterization, evidence bundles, root-cause analysis, release gates, waivers and residual-risk signoff |

## Session status

- [x] 01 — SoC Foundations ([lesson](lessons/01-soc-foundations.md))
- [x] 02 — Interconnect Foundations ([lesson](lessons/02-interconnect-foundations.md))
- [x] 03 — APB ([lesson](lessons/03-apb-protocol-deep-dive.md))
- [x] 04 — AHB / AHB-Lite ([lesson](lessons/04-ahb-ahb-lite-protocol-deep-dive.md))
- [x] 05 — AXI Fundamentals ([lesson](lessons/05-axi-fundamentals-five-channels.md))
- [x] 06 — AXI Advanced ([lesson](lessons/06-axi-advanced-transactions-performance.md))
- [x] 07 — AXI Interconnect Implementation ([lesson](lessons/07-axi-interconnect-implementation.md))
- [x] 08 — Network-on-Chip ([lesson](lessons/08-network-on-chip-deep-dive.md))
- [x] 09 — CPU Subsystem ([lesson](lessons/09-cpu-subsystem-deep-dive.md))
- [x] 10 — Cache and Coherency ([lesson](lessons/10-cache-and-coherency-deep-dive.md))
- [x] 11 — SRAM / ROM / OTP ([lesson](lessons/11-sram-rom-otp-deep-dive.md))
- [x] 12 — DDR / LPDDR ([lesson](lessons/12-ddr-lpddr-controller-phy-deep-dive.md))
- [x] 13 — DMA Architecture ([lesson](lessons/13-dma-architecture-descriptors-rings-coherency.md))
- [x] 14 — Clock Architecture ([lesson](lessons/14-clock-architecture-plls-clock-trees-cdc.md))
- [x] 15 — Reset Architecture ([lesson](lessons/15-reset-architecture-reset-trees-rdc.md))
- [x] 16 — Power Management ([lesson](lessons/16-power-management-domains-upf-dvfs-wakeup.md))
- [x] 17 — Interrupt Controllers and Timers ([lesson](lessons/17-interrupt-controllers-timers-deep-dive.md))
- [x] 18 — GPIO and Pin Control ([lesson](lessons/18-gpio-pin-control-pad-ring-pinmux.md))
- [x] 19 — I2C Bus ([lesson](lessons/19-i2c-protocol-controller-rtl-electrical-debug.md))
- [x] 20 — SPI ([lesson](lessons/20-spi-protocol-controller-rtl-flash-qspi-debug.md))
- [x] 21 — I3C ([lesson](lessons/21-i3c-protocol-daa-ccc-ibi-hdr-rtl-debug.md))
- [x] 22 — UART ([lesson](lessons/22-uart-architecture-baud-framing-fifos-flow-control-silicon-debug.md))
- [x] 23 — USB Architecture, Enumeration, xHCI and PHY ([lesson](lessons/23-usb-architecture-enumeration-xhci-phy-silicon-debug.md))
- [x] 24 — PCI Express: LTSSM, TLPs, Configuration, BARs, DMA, MSI and Silicon Debug ([lesson](lessons/24-pcie-ltssm-tlp-config-bars-dma-msi-phy-silicon-debug.md))
- [x] 25 — Ethernet MAC/PCS/PMA, DMA, PTP and Silicon Debug ([lesson](lessons/25-ethernet-mac-pcs-pma-dma-ptp-silicon-debug.md))
- [x] 26 — Storage IP: eMMC, UFS, NVMe, DMA and Silicon Debug ([lesson](lessons/26-storage-emmc-ufs-nvme-controllers-dma-silicon-debug.md))
- [x] 27 — I²S and TDM Audio Interfaces: Framing, Clocks, Slots, DMA and Silicon Validation ([lesson](lessons/27-i2s-tdm-audio-interfaces-clocking-dma-silicon-validation.md))
- [x] 28 — SoundWire and Intel High Definition Audio: Multi-drop Audio, Codec Discovery, Streams, DMA and Silicon Debug ([lesson](lessons/28-soundwire-hda-audio-controllers-streams-dma-silicon-debug.md))
- [x] 29 — Display Controller Architecture: Pipeline, Timing, Framebuffer DMA, DRM/KMS and Silicon Debug ([lesson](lessons/29-display-controller-pipeline-drm-kms-hdmi-dp-dsi-silicon-debug.md))
- [x] 30 — Camera Subsystem: MIPI CSI-2, D-PHY/C-PHY, ISP, DMA and Silicon Debug ([lesson](lessons/30-camera-csi2-isp-dphy-cphy-v4-2-silicon-debug.md))
- [x] 31 — SoC Security Architecture: Root of Trust, Secure Boot, Crypto, Isolation and Silicon Validation ([lesson](lessons/31-soc-security-root-of-trust-secure-boot-crypto-firewalls-silicon-validation.md))
- [x] 32 — Debug and Trace Architecture: JTAG, SWD, CoreSight, ETM, Trace Fabric and Silicon Observability ([lesson](lessons/32-debug-trace-architecture-jtag-swd-coresight-etm-silicon-observability.md))
- [x] 33 — Accelerator IP Architecture: GPU, DSP and NPU ([lesson](lessons/33-accelerator-ip-gpu-dsp-npu-memory-dataflow-dma-silicon-validation.md))
- [x] 34 — PHY and SerDes Architecture ([lesson](lessons/34-phy-serdes-pll-cdr-equalization-training-ber-silicon-characterization.md))
- [x] 35 — Full SoC Integration Architecture ([lesson](lessons/35-full-soc-integration-address-map-noc-coherency-clock-reset-power-bringup.md))
- [x] 36 — Verification Masterclass: UVM, SVA, Formal, Coverage, CDC/RDC and Full-Chip Signoff ([lesson](lessons/36-verification-masterclass-uvm-sva-formal-coverage-cdc-rdc-emulation.md))

- [x] 37 — Post-Silicon Validation Masterclass: Bring-up, Characterization, Performance and Root-Cause Debug ([lesson](lessons/37-post-silicon-validation-bringup-characterization-debug-signoff.md))

## Session status

- [x] 38 — Complete SoC Engineering Capstone ([lesson](lessons/38-complete-soc-engineering-capstone-reference-design-integration-verification-silicon-signoff.md))
- [x] 39 — Chiplet Architecture and UCIe 4.0 ([lesson](lessons/39-chiplet-architecture-ucie-4-die-to-die-phy-package-codesign-silicon-debug.md))

## Core curriculum completion

**Sessions 01–38 are complete.** Lesson 38 remains the final synthesis capstone of the original Basics-to-Masterclass track. The original 38-session sequence is preserved without renumbering.

## Phase II — Advanced SoC Architecture and Emerging Silicon Technologies

Phase II extends the completed core curriculum. It focuses on multi-die systems, advanced memory/interconnect, packaging, AI compute, security, DFT and reliability. Session numbers continue sequentially from 39.

| Session | Module | Coverage |
|---:|---|---|
| 39 | Chiplet Architecture and UCIe 4.0 | Chiplet partitioning; MCM, 2.5D interposer, embedded bridge and 3D hybrid bonding; UCIe protocol/adapter/PHY layers; PCIe/CXL/streaming/raw mappings; UCIe.mem; link training and recovery; package SI/PI, address/coherency, reset/power, security, known-good-die, DFT, bandwidth calculations and silicon debug |
| 40 | CXL Architecture | CXL.io, CXL.cache and CXL.mem; host/device topology; Type 1/2/3 device models; HDM decoders; memory expansion and pooling; coherency, ordering, RAS, IDE/security, enumeration, firmware, Linux integration and validation |
| 41 | HBM Architecture and Controller | HBM generations and stack organization; channels/pseudochannels; command/address and data paths; PHY/controller; TSV and microbump integration; refresh, ECC, repair, bandwidth, thermal constraints, training and silicon characterization |
| 42 | Advanced Packaging: 2.5D and 3D IC | CoWoS, silicon interposer, RDL, EMIB, fan-out, TSV, microbumps and hybrid bonding; package design rules; warpage, stress, underfill, thermal paths, power delivery, assembly yield, inspection and failure analysis |
| 43 | Advanced Coherent NoC | Distributed home agents; directory/snoop filters; coherent routing; virtual channels; deadlock avoidance; QoS, congestion and fairness; multi-die coherence; latency modeling, performance counters and verification |
| 44 | Advanced RISC-V Systems | Privileged architecture; Sv39/Sv48 translation; PMP/PMA; AIA and IMSIC; vector extension; custom extensions; cache coherence, debug, interrupt/exception flows, Linux bring-up and verification |
| 45 | AI Accelerator Architecture: Transformers | Attention and matrix multiplication; dataflow and tiling; KV cache; quantization; sparsity; SRAM/HBM hierarchy; NoC/DMA; compiler/runtime/driver contract; TOPS, tokens/s, arithmetic intensity and thermal/power limits |
| 46 | Hardware Security and Silicon Trust | Side-channel analysis; fault injection; secure boot and attestation; chiplet trust; key management; debug lifecycle; secure interconnect; threat modeling, countermeasures and validation |
| 47 | Advanced DFT and Manufacturing Test | Scan architecture; ATPG; stuck-at and transition faults; MBIST/LBIST; memory repair; boundary scan; die-to-die test; known-good-die; package test; yield learning and silicon diagnosis |
| 48 | Advanced Low-Power and Power Integrity | Dynamic/leakage power; DVFS; clock/power domain architecture; UPF; IR drop, electromigration, inrush and decoupling; power sequencing; thermal throttling; power-aware verification and lab measurement |
| 49 | Silicon Reliability and Performance Characterization | PVT corners; aging; BTI/HCI/EM; voltage/frequency margin; thermal behavior; BER and link margin; RAS; telemetry; stress testing; failure analysis and lifetime modeling |
| 50 | Multi-Die SoC Engineering Capstone | Complete chiplet-based SoC architecture; package and protocol selection; CXL/HBM/UCIe; address/coherency/security; clocks/resets/power; verification, DFT, bring-up, characterization, cost/yield trade-offs and release signoff |

### Phase II session status

- [x] 39 — Chiplet Architecture and UCIe 4.0 ([lesson](lessons/39-chiplet-architecture-ucie-4-die-to-die-phy-package-codesign-silicon-debug.md))
- [x] 40 — CXL Architecture: Memory Expansion, Pooling and Coherency ([lesson](lessons/40-cxl-architecture-memory-expansion-pooling-coherency.md))
- [x] 41 — HBM Architecture, PHY and Controller ([lesson](lessons/41-hbm-architecture-phy-controller-silicon-characterization.md))
- [x] 42 — Advanced Packaging: 2.5D and 3D IC ([lesson](lessons/42-advanced-packaging-2-5d-3d-ic.md))
- [x] 43 — Advanced Coherent NoC ([lesson](lessons/43-advanced-coherent-noc-directory-snoop-filters-deadlock-qos.md))
- [x] 44 — Advanced RISC-V Systems ([lesson](lessons/44-advanced-risc-v-systems-privileged-architecture-linux-bringup.md))
- [x] 45 — AI Accelerator Architecture: Transformers ([lesson](lessons/45-ai-accelerator-architecture-transformers-dataflow-memory-runtime.md))
- [x] 46 — Hardware Security and Silicon Trust ([lesson](lessons/46-hardware-security-silicon-trust.md))
- [ ] 47 — Advanced DFT and Manufacturing Test
- [ ] 48 — Advanced Low-Power and Power Integrity
- [x] 49 — Silicon Reliability and Performance Characterization ([lesson](lessons/49-silicon-reliability-performance-characterization.md))
- [ ] 50 — Multi-Die SoC Engineering Capstone

**Current status:** 45 sessions published across the core and advanced tracks. The core 38-session curriculum is complete; Phase II is active. Sessions 39–46 are complete; next is Session 47 — Advanced DFT and Manufacturing Test.

## Reference design philosophy

Use public reference implementations such as OpenTitan, lowRISC Ibex, CVA6, open-source RISC-V SoCs and public vendor documentation to connect theory to real RTL. Clearly label which details are specific to a reference implementation and which are protocol requirements.


## Phase II progress — updated after Session 47

- Sessions 39–47: complete and published.
- Session 48: next — Advanced Low-Power and Power Integrity.
- Session 49: Silicon Reliability and Performance Characterization.
- Session 50: Multi-Die SoC Engineering Capstone.

Session 47 lesson: [Advanced DFT and Manufacturing Test](lessons/47-advanced-dft-manufacturing-test-scan-atpg-mbist-3d-test-yield.md).

The original Sessions 01–38 remain the completed core curriculum. Sessions 39–50 extend the track without renumbering or replacing earlier lessons.


## Phase II progress — updated after Session 48

- Sessions 39–48: complete and published.
- Session 49: next — Silicon Reliability and Performance Characterization.
- Session 50: Multi-Die SoC Engineering Capstone.

Session 48 lesson: [Advanced Low-Power and Power Integrity](lessons/48-advanced-low-power-power-integrity-dvfs-upf-ir-drop.md).

The original Sessions 01–38 remain complete and unchanged. Phase II advances one sequential lesson per publication.


## Phase II progress — updated after Session 49

- Sessions 39–49: complete and published.
- Session 50: next — Multi-Die SoC Engineering Capstone.

Session 49 lesson: [Silicon Reliability and Performance Characterization](lessons/49-silicon-reliability-performance-characterization.md).

The original Sessions 01–38 remain complete and unchanged. Session 50 is the final Phase II capstone.


## Phase II completion — Sessions 39–50

The advanced architecture sequence is complete. The final capstone integrates chiplets/UCIe, CXL, HBM, advanced packaging, coherent NoC, RISC-V, transformer accelerators, silicon trust, DFT, power integrity and reliability into a single system-level engineering exercise.

| Session | Module | Status |
|---:|---|---|
| 39 | Chiplet Architecture and UCIe 4.0 | Complete |
| 40 | CXL Architecture | Complete |
| 41 | HBM Architecture, PHY and Controller | Complete |
| 42 | Advanced Packaging: 2.5D and 3D IC | Complete |
| 43 | Advanced Coherent NoC | Complete |
| 44 | Advanced RISC-V Systems | Complete |
| 45 | AI Accelerator Architecture: Transformers | Complete |
| 46 | Hardware Security and Silicon Trust | Complete |
| 47 | Advanced DFT and Manufacturing Test | Complete |
| 48 | Advanced Low-Power and Power Integrity | Complete |
| 49 | Silicon Reliability and Performance Characterization | Complete |
| 50 | [Multi-Die SoC Engineering Capstone](lessons/50-multi-die-soc-engineering-capstone.md) | Complete — final session |

**Phase II completion criteria:** architecture trade study; package and protocol selection; address/coherence/order contract; security and lifecycle model; clock/reset/power integration; pre-silicon verification; DFT/manufacturing test; post-silicon bring-up and characterization; cost/yield analysis; recovery/degraded-mode validation; documented release signoff.

**Next session:** None — Phase II Sessions 39–50 are complete. Preserve Sessions 01–38 and all prior Phase II lessons unchanged.


## Executable multi-die SoC reference implementation

Phase II Sessions 39–50 are complete. The next stage is an executable reference
project derived from Session 50. The first milestone is a dependency-free,
transaction-level Python model; it is deliberately not a cycle-accurate SoC or
a licensed UCIe/CXL/CHI/HBM implementation.

- [Reference design overview and run instructions](reference_design/README.md)
- [Milestone roadmap](reference_design/ROADMAP.md)
- [Platform contract](reference_design/platform.json)
- [Transaction-level model](reference_design/model/__init__.py)
- [Deterministic tests](reference_design/test_model.py)
- [Bandwidth/latency estimator](reference_design/perf_model.py)

Run from the repository root with Python 3.10+:
`python3 -m unittest reference_design.test_model -v` and
`python3 reference_design/perf_model.py`.

M0 covers address aperture checks, bounded credits/backpressure, directory
ownership transitions and reset-epoch stale-completion rejection. RTL,
concurrent coherence, firmware/OS integration and simulator-backed validation
are explicitly planned follow-on milestones. No CI workflow is enabled by M0.


### M1 implementation progress

The executable reference project has advanced to an RTL transport endpoint:
[SystemVerilog source](reference_design/rtl/credit_rv_endpoint.sv),
[self-checking testbench](reference_design/tb/tb_credit_rv_endpoint.sv), and
[implementation guide](reference_design/README.md). This is a practical
implementation follow-on, not a new numbered curriculum session. The RTL
contract is an abstract ready/valid + credit mechanism, not a claim of UCIe,
CXL or other protocol compliance.
