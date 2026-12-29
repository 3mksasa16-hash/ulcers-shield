# Four-sensor acquisition on Raspberry Pi Pico W

Status: Phase 2 recommendation; hardware selection requires team confirmation. No component has been added, obtained, wired, or assigned a Pico W GPIO in this phase.

Four independent analog channels are required for P1-P4. Pico W exposes three external 12-bit ADC inputs, so four direct analog connections are insufficient. The board's internal supply-monitor connection is not a fourth available sensor input. [Raspberry Pi documentation](https://www.raspberrypi.com/documentation/microcontrollers/pico-series.html)

| Option | Advantages | Limitations |
| --- | --- | --- |
| External four-channel ADC, candidate ADS1115 | Four single-ended inputs through one I2C peripheral; a consistent acquisition path for P1-P4; integrated reference and programmable gain. | Extra board and I2C integration; conversions are sequential, not simultaneous; input voltage, source impedance, gain, and conversion timing must be checked. Native counts differ from the current transport format. |
| Analog multiplexer, candidate CD74HC4051, into a Pico W ADC | Routes multiple analog signals to one ADC; retains the onboard converter. | Adds selection signals and channel-switch timing; switch resistance, leakage, source impedance, and settling can affect readings; acquisition still depends on the onboard ADC. |
| Revised sensing arrangement | A three-sensor design could use the exposed ADC inputs directly. | Changes the required four physical locations and existing P1-P4 feature/map assumptions. It needs a separate scope decision and is not recommended for this project. |

ADS1115 supports four single-ended channels, I2C, and conversion rates up to 860 samples/second shared across its multiplexed inputs. Its 16-bit output does not imply 16-bit measurement accuracy. [TI ADS1115 datasheet](https://www.ti.com/lit/ds/symlink/ads1115.pdf) CD74HC4051 is an 8:1 analog switch; its switching characteristics must be considered in an acquisition design. [TI CD74HC4051](https://www.ti.com/product/CD74HC4051)

Recommendation: obtain team agreement on an ADS1115 breakout suitable for 3.3 V operation. This is an engineering judgment: one four-channel ADC keeps the four-sensor arrangement and avoids an additional external switching/settling path. At a candidate 128 conversions/second, four conversion periods total about 31.25 ms before bus and software overhead, comfortably below the existing 500 ms sensing interval on paper. Actual timing and signal quality remain unverified. A slower conversion rate may be needed after noise testing.

Before Phase 3, the team must obtain or confirm:

- Raspberry Pi Pico W and the agreed ADC/module, including genuine part identification and module documentation.
- Four Velostat voltage-divider arrangements, expected voltage range and source impedance; whether buffering is needed.
- Compatible supply and I2C pullup levels, address, gain/range, sampling rate, channel ordering, and conversion-ready behavior.
- Final bus and sensor wiring after hardware review. GPIO and ADC-channel assignments remain unset.
- A normalization design for the new ADC. Existing experimental ADC points and legacy normalization constants must not be transferred blindly.
- Version 2.0 backend integration that preserves native raw codes and normalized 0-1 inputs without rescaling existing datasets.

Not physically verified because the Raspberry Pi Pico W is not currently available.
