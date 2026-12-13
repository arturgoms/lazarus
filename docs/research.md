# Research notes and provenance

## Evidence categories

- **Capture observations:** claims directly reproducible from
  [`captures/p3-1.sr`](../captures/p3-1.sr) using
  this analyzer. These establish bytes, timing, framing, CRC validity, and
  command counts for this file only.
- **Historical implementation:** statements by contributors and code shared in
  public discussions. These document what those authors said or implemented;
  they do not establish universal compatibility.
- **Hypotheses:** plausible interpretations that need independent evidence.
- **Unknowns:** questions not answered by the available capture and public
  material. Unknown fields remain raw bytes in analyzer output.

## Pawelsky adapter provenance

The adapter ZIP was attached by Pawelsky to
[comment #812569706](https://github.com/o-gs/dji-firmware-tools/issues/17#issuecomment-812569706)
on April 2, 2021:

> “Then I believe this is the code I've used for the video (on Teensy). Not sure
> if it still works, haven't touched it since 2016.”

The attachment is
[Phantom3BatteryAdapter.zip](https://github.com/o-gs/dji-firmware-tools/files/6250083/Phantom3BatteryAdapter.zip).
The nearby discussion links to
[Pawelsky's demo video](https://www.youtube.com/watch?v=inKlEuTi9cA); a requester
confirms that the video demonstrates the setup they meant.

In [comment #303194874](https://github.com/o-gs/dji-firmware-tools/issues/17#issuecomment-303194874)
from May 2017, Pawelsky said he had simulated “most of the communication” with
an Arduino board, “enough to start the motors.” When asked to share the code,
he replied in [comment #303200736](https://github.com/o-gs/dji-firmware-tools/issues/17#issuecomment-303200736)
that he did not want to make it “shareable.” The later ZIP is described as code
used in the earlier video, so the public record links it to that historical
implementation rather than establishing an independent project.

The author did not identify specific Phantom 3 aircraft models or battery-board
revisions supported by the adapter. The thread says the code may no longer
work. The attachment has **no established license**; the upstream repository's
license is not assumed to cover files attached to comments. This project does
not reproduce adapter source or its static response arrays.

## Transport notes

Pawelsky described external Phantom 3 battery communication as serial at 115200
baud in [comment #303194874](https://github.com/o-gs/dji-firmware-tools/issues/17#issuecomment-303194874)
and again in [comment #811006628](https://github.com/o-gs/dji-firmware-tools/issues/17#issuecomment-811006628).
The public board research also distinguishes the external UART link from the
internal MCU-to-gauge SMBus link. Keep those interfaces distinct.

## Capture limitations

[`captures/p3-1.sr`](../captures/p3-1.sr) is the included Sigrok capture. Its
metadata says archive version 2, 4 MHz, eight digital probes, and `unitsize=1`.
It does not identify who recorded it, the aircraft or battery model, or probe
wiring. The data decodes consistently on `D2` and validates against the frame
parser and CRC described in [protocol.md](protocol.md); that does not
independently prove the physical source or model.

The issue also contains a Mavic 2 Pro firmware-update capture package
([comment #805768386](https://github.com/o-gs/dji-firmware-tools/issues/17#issuecomment-805768386)).
It is explicitly described as Mavic 2 Pro material and is not evidence for
Phantom 3 behavior.
