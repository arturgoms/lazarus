# Hardware scope

This project is an offline file analyzer. It has no serial-port dependency and
does not communicate with a battery, aircraft, adapter, charger, or test
fixture.

The UART decoder consumes samples already stored in a Sigrok `.sr` archive.
The operator must select a probe label; the tool does not identify electrical
connections from metadata. For the local `p3-1.sr`, `D2` is the channel that
decodes consistently at 115200 baud, 8N1. The capture metadata does not specify
what physical test point or product revision that probe represents.

Public research describes an external UART interface and a separate internal
SMBus connection between a battery controller and gauge. This documentation
does not provide pinout or connection instructions. The interfaces must not be
treated as interchangeable.

Pawelsky's attached historical adapter is discussed in
[research.md](research.md). Its source is not copied, its license has not been
established, and this project does not implement an adapter or battery
emulator.
