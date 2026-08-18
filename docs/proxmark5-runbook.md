# Proxmark5 Runbook

Setup, verification results and known traps for the Proxmark5 Iceman Edition.

Everything here was run on real hardware and checked against the source, the session log or
upstream. Nothing is repeated from a forum post. Where something is unproven, it says so.

**Verified:** 2026-08-17, client `v4.20728-94-g6df95a2dc`.
**Companion:** `proxmark5-beginners-guide.md`, same folder.

| | |
|---|---|
| Hardware | Proxmark5. Enumerates as a PM3. See below |
| Firmware | `v4.20728-94-g6df95a2dc-dirty`, the shipped vendor image |
| Client | `~/proxmark3`, pinned at `6df95a2dc` |
| State | LF, HF, sniffing and emulation all pass |

---

## Flashing

Three rules. The first is hard, the other two are context.

### 1. Never flash mainline onto a PM5

Master does not support this hardware. The PR author says so directly:

> Currently, only the client and firmware of this PR can support PM5. Please do not use the
> client and firmware from the master branch to flash PM5 for the time being.

Someone tried it anyway. Issue [#3460](https://github.com/RfidResearchGroup/proxmark3/issues/3460):
brew-installed `v4.21611`, device in bootloader mode, ran `pm3-flash-all`, got
`Unexpected reply 0x00fe NACK (expected ACK)`. They were following the standard published
install instructions on a supported OS. That is the point. You do not have to be careless
to hit this.

Mainline's four platforms are all AT91SAM7S with Xilinx FPGAs. This board is a Cortex-M4
with a GOWIN part. Wrong silicon, wrong bitstream.

### 2. The PM5 branch is flashable and people flash it every day

PR #3449 built with `PLATFORM=PM5` is the normal development workflow, not a stunt.

- Testers file bugs against "freshly built-and-flashed `PLATFORM=PM5` firmware", iterating
  bootrom and fullimage while bisecting.
- The author ships FPGA bitstream fixes to apply with `hw fpga config -f <file>.bin`. That
  command, along with `hw fpga pwrpwm` and `hw ant_pm5`, exists **only in the PM5 branch**.
  You will not find it in the mainline client you built above.
- Core maintainers build the branch.

### 3. You cannot easily brick this thing

From the PR's development doc:

> The Proxmark5 does not require J-Link or similar tools for unbricking. Simply connect it
> via USB, power it on, and hold the button for 6 seconds to enter ISP mode. You can then
> use the AT32 ISP tool to flash the complete firmware.

No debug probe. No soldering. Full procedure in the next section.

### So what is the real risk

**Losing this unit's shipped image. Not the device.**

- The firmware ends in `-dirty`. It was built from a tree with uncommitted changes, so no
  public commit reproduces it.
- The client cannot read the ARM image off the board, so you cannot back it up first.
- Overwrite it and you are on community firmware permanently, unless the vendor publishes
  the original.

That is a one-way door and worth respecting. It is not the same as destroying the device.

**Position on this unit: stay on the vendor image.** It works, it is verified end to end,
and nothing needed is missing. Flash the PM5 branch when there is a concrete reason: a bug
fix you need, or UHF and BWM support landing. That is a planned upgrade with a documented
recovery path.

**Ignore the client's nag.** `hw version` prints
`Make sure to flash a correct and up-to-date version` every session. It is comparing against
mainline, which is the one image you must never use.

---

## Flash and recovery modes

| Mode | How |
|---|---|
| **Flash mode** | Hold the button, connect USB, wait 3 seconds until `LED_B` and `LED_D` light, release. The 3 second hold exists so the PM5 power button still works |
| **ISP recovery** | Hold the button 6 to 8 seconds with USB in **the port on the button side**, not the CEP port. Device reboots into ISP mode. Flash bootrom + fullimage as HEX with the [Artery AT32 ISP tool](https://www.arterychip.com/file/download/1764), then replug |

ISP recovery needs the Artery DFU driver installed first. It ships with the tool.

---

## Where PM5 support lives

There is no separate Proxmark5 repository. That is why proxmark5.com links to
`RfidResearchGroup/proxmark3`. The work is a draft PR into mainline.

| | |
|---|---|
| PR | [#3449](https://github.com/RfidResearchGroup/proxmark3/pull/3449) "Proxmark5 & Proxmark3 Hardware abstraction layer" |
| Branch | `xianglin1998:proxmark5` -> `RfidResearchGroup:master` |
| State | Open, draft, not merged as of 2026-08-17. 131 commits, 316 files |
| Activity | Opened 2026-08-01, committed to daily |

The commit count moves daily. Treat it as a timestamp, not a fact.

From that branch's `common_arm/Makefile.hal`:

```
| PM5             | Proxmark5 ICEMAN Edition       |
else ifeq ($(PLATFORM),PM5)
    PLATFORM_DEFS = -DWITH_FLASH -DPM5 -DCHIP_AT32F435_37
```

`-DCHIP_AT32F435_37` confirms the MCU independently of anything measured on the device.

It is still a draft. There are in-progress markers in the source, including a TODO saying
not to compile i2c yet, and real open bugs. Good reason to wait. Not a reason to be afraid
of it.

This unit's firmware is dated 2026-05-26, two months before the PR opened. The shipped image
is a private ancestor of this work, not a build of it.

---

## What this device actually is

It never says it is a Proxmark5. It presents the legacy Proxmark3 USB ID and reports
`PM3 GENERIC`. Convenient, because the stock Kali udev rule already covers it. Also
misleading.

| Signal | Reported | What it means |
|---|---|---|
| USB ID | `9ac4:4b8f` "proxmark3" | Legacy PM3 ID, kept for driver compatibility |
| firmware | `PM3 GENERIC` | Build target of the vendor image, not the hardware |
| FPGA image | `2s30vq100` | A Xilinx Spartan-II bitstream string |
| `[ Hardware ]` block | `ARM7TDMI`, 8K SRAM, 907% used | Garbage. The 907% is the tell. `ARM7TDMI` is exactly as trustworthy |
| `BigBuf_size` | `498984` | The number that settles it |
| FPGA mode | `All-In-One` | Not a mode mainline prints. Matches the single-bitstream GOWIN design |
| transfer rate | `1024000 bytes/s` | Faster than an AT91SAM7S sustains |

### Why BigBuf settles it

`armsrc/BigBuf.c:81` sizes the buffer as `_stack_start - __bss_end__`, meaning all remaining
SRAM. No AT91SAM7S part has more than 64 KB of SRAM total. A 487 KB buffer is physically
impossible on a Proxmark3. Roughly 512 KB matches the AT32F435 in the published PM5 spec.

The device contradicts itself: it cannot have 8 KB of SRAM and a 487 KB buffer living inside
it. BigBuf is computed from real linker symbols in memory the firmware actually uses. The
chip ID is a decode of one register. The buffer wins.

A version-matched client returns byte-identical garbage, so the bad block is firmware-side.
No client will fix it.

The vendor's own development notes confirm both points. Note 21: *"Proxmark5's SRAM is much
larger than RDV4's (8 times larger), so Bigbuf will also be much larger"*, with a warning
that any `uint16_t` holding a BigBuf size or index will overflow on PM5. Note 6: *"The
client-side logic for identifying the chip capacity of the AT32F435 is not yet complete"*,
which is the `907% used` line.

---

## Building the client

You need a client built at the exact commit the vendor branched from. Not a recent client.
The matching one.

**Do not use the distro package.** Kali shipped `v4.18994` (September 2024) through most of
2026, which fails against this firmware and produces a false `Antenna tuning failed`. On
2026-08-17 Kali moved to `4.21611-0kali1`, which is dated April 2026 and therefore *newer*
than this firmware's base commit. It mismatches in the other direction. No distro package
can be right here.

That update also refreshes the `proxmark3-firmwares` package on disk to `v4.21611`, which is
the exact image that failed in #3460. Another reason to leave the packaged flasher alone.

**Finding the commit.** The device reports `v4.20728-94-g6df95a2dc`. That is 94 commits past
tag `v4.20728`, at commit `6df95a2dc`, which exists in mainline (30 Oct 2025, "ident a
payment card"). Build there, not at the tag.

```bash
# deps actually missing on current Kali
sudo apt install --no-install-recommends -y \
  libreadline-dev libbz2-dev libbluetooth-dev libgd-dev qtbase5-dev

git clone https://github.com/RfidResearchGroup/proxmark3.git ~/proxmark3
cd ~/proxmark3
git checkout 6df95a2dc9a8e529037ebe75256e8dee5555f60d

make client -j$(nproc)      # client only. never `make all`, never `sudo make install`

cd ~/proxmark3 && ./pm3
```

- **Client only.** `make client` produces no firmware image, so there is nothing on disk to
  flash by accident.
- **No `make install`.** Leave the distro package installed as a fallback. Run `./pm3` from
  the repo.
- **Skip the ARM toolchain.** `gcc-arm-none-eabi` and newlib are firmware dependencies.

Resulting versions, as close as you get without the vendor's tree:

```
device: Iceman/master/v4.20728-94-g6df95a2dc-dirty-suspect
client: Iceman/HEAD/v4.20728-94-g6df95a2dc-suspect
```

`HEAD` vs `master` is the detached checkout. `-dirty` is the vendor's patches.

---

## Problems hit, and what fixed them

| Symptom | Cause | Fix |
|---|---|---|
| `hw tune` says `Antenna tuning failed` | Packaged Kali client `v4.18994` against May-2026 firmware. Transport was fine, `hw ping` returned in 12 ms, but structured responses had drifted | Build at `6df95a2dc`. Worked immediately |
| apt installed nothing at all | `libnewlib-dev` has no candidate on current Kali. apt aborts the whole transaction when one name fails to resolve | Drop it. It is a firmware dependency. `picolibc-arm-none-eabi` is the modern name |
| `lf t55xx dump` returned empty tables | T55xx commands read config cached by `lf t55xx detect` **for that session only**. Separate invocations lose the cache | Put both in one command script, run with `-s <file>` |
| Device stopped answering mid-session | One wedge. Cause not established. See below | Press the button. If that fails, replug |
| Port `claimed by another process` | An interactive `./pm3` was open in another terminal. Only one process can hold the port | `quit` it, or find it with `fuser -v /dev/ttyACM0` |
| `hf 14a info` printed nothing | Not a fault. With no card present `infoHF14A()` logs at DEBUG and returns | Place a card, or use `lf search` for an explicit "nothing found" |

### The one wedge

The device wedged once, on 2026-08-16. Cause unknown. Here is the whole sequence, spinner
noise stripped:

```
pm3 --> hf search
    Searching for ThinFilm / Topaz / LTO-CM / ISO14443-A ...
    UID: 6A 0B 1F 5E    Magic capabilities... Gen 1a / Gen 4 GDM x2
    Valid ISO 14443-A tag found
    ... LEGIC / TEXKOM / Fuji-Xerox / ISO14443-B / ISO15693 / iCLASS / FeliCa
pm3 --> hf 14a info                      <- hf search RETURNED. Script advanced.
    UID: 6A 0B 1F 5E    Magic capabilities... Gen 1a / Gen 4 GDM x2
[!!] UART:: write time-out               <- wedge starts HERE
[!] failed to set device debug loglevel
[!!] UART:: write time-out
```

Read that carefully, because it rules out the obvious suspect.

1. **`hf search` completed.** All eleven protocols through FeliCa, found the card, returned.
   The script advanced to the next command. That cannot happen if the firmware hung inside
   it.
2. **The wedge hit during `hf 14a info`**, which had already printed its full output.
3. **Nobody pressed the button.** The device was replugged instead. A busy device is
   indistinguishable from a hung one, so it is not even established that the firmware was
   hung rather than stuck in something the button would have cleared.

Best current suspect is not the protocol sweep. The magic-capability probes (`Gen 1a`,
`Gen 4 GDM / USCUID` wakeups, which send non-standard raw sequences) ran **twice within a
few seconds**, once inside `hf search` and again in `hf 14a info`. The FeliCa FPGA bitstream
swap is a second candidate, but the sweep visibly finished, which weakens it.

**Confidence: low. n = 1.**

**Working rule:** use `hf 14a info` and `lf search` for routine discovery. They are faster
and they tell you which probe produced which answer. That is the reason, not fear.
`hf search` is fine to run. Press the button before reaching for the cable if anything stops
responding.

To settle it properly, run `tools/hf-search-stability-test.sh`. It interleaves four command
patterns over many trials and tells hung from busy. It has not been run yet.

### A hung device still looks connected

During the wedge the board stayed enumerated. No USB disconnect in `dmesg`, `/dev/ttyACM0`
still present. USB CDC lives below the application layer, so enumeration survives an ARM
hang.

**`hw ping` is the liveness test. `lsusb` is not.**

---

## Warnings you should expect

Both fire every session on healthy hardware. Neither is a problem.

```
[!] ARM firmware does not match the source at the time the client was compiled
[!] Make sure to flash a correct and up-to-date version
      -> the client noticing the vendor's -dirty patches. Ignore.

[!] Contradicting measures seem to indicate you're running a
    PM3GENERIC firmware on a RDV4
      -> a PM3-calibrated heuristic misfiring on non-PM3 hardware.
         It is neither. Do NOT rebuild as PM3RDV4.
```

The second one, if you care why: `cmdhw.c` back-computes an approximate VDD from the LF peak
voltage and the measured Q, then compares it against the constant `8840`. The comments say
that number was calibrated by measuring real RDV4 and non-RDV4 Proxmark3 boards. The PM5
drives its LF antenna harder than either, so the inferred VDD sails over the threshold. It
is not detecting a real mismatch. It is a constant with no meaning on this board.

### What a healthy device looks like

`hw version` then `hw tune`. Everything in this image is correct and expected, including
both warnings and the entire nonsensical `[ Hardware ]` block.

![hw version and hw tune on a healthy PM5](proxmark5-screenshots/01-hw-version-tune.png)

Top to bottom: `Firmware... PM3 GENERIC` and the Xilinx `2s30vq100` string, both misleading.
The `[ Hardware ]` block reporting `ARM7TDMI`, `8K bytes`, `907% used`, all garbage. The
firmware-mismatch warning. LF 22.34 V and HF 39.22 V, both healthy. The
`PM3GENERIC firmware on a RDV4` heuristic misfiring.

Exact figures in that capture: LF `125.00 kHz 22.34 V`, `134.83 kHz 16.95 V`,
`121.21 kHz optimal 23.09 V`. HF `13.56 MHz 39.22 V`.

**Voltages drift between runs.** An earlier run gave LF 22.85 V and HF 40.31 V. Normal, and
it depends on what is near the coils.

**The optimal frequency moves too.** It is the peak of a swept measurement on a grid of clock
divisors, `freq = 12000 / (divisor + 1)` kHz. Near the LF peak the only values it can report
are 123.71, 122.45, 121.21 and 120.00 kHz, divisors 97 to 99, about 1.2 kHz apart. One run
peaked at 120.00 kHz / 23.18 V, the next at 121.21 kHz / 23.09 V. One grid step and 0.09 V.
That is noise, not a change in the antenna. Same formula gives 125.00 kHz for divisor 95 and
134.83 kHz for divisor 88.

The client's own pass marks are in `cmdhw.c:908-911`: LF unusable below 2 V, marginal below
10 V. HF unusable below 3 V, marginal below 5 V. This device clears all four by a mile.

---

## Verified working

Full loop on both bands, on owned blank test cards.

### Low frequency, T5577

| # | Command | Result |
|---|---|---|
| 1 | `lf t55xx detect` | T55x7, `Block0 000880E8`, no password |
| 2 | `lf search` | Baseline: no tags, chipset T55xx |
| 3 | `lf em 410x clone --id DEADBEEF01` | Encoded `FFEFB4DD FBDF0062` |
| 4 | `lf search` | Read back `EM 410x ID DEADBEEF01` |
| 5 | `lf t55xx dump` | Blocks 01/02 match the write byte for byte |
| 6 | `lf t55xx wipe` | All blocks zeroed, `Block0 000880E0` |

**The clone rewrites block 0, not just the data.** It went from `000880E8` (ASK, RF/32) to
`00148040` (ASK, RF/64). Writing a config you cannot read back is how people "brick" a
T5577. `lf t55xx wipe` is the undo button. Keep spare blanks.

### High frequency, Gen1a magic

| # | Command | Result |
|---|---|---|
| 1 | `hf 14a info` | UID `6A0B1F5E`, ATQA 0004, SAK 08, MIFARE Classic 1K |
| 2 | `hf mf info` | Gen 1a backdoor, Fudan based, weak PRNG, default keys |
| 3 | `hf mf autopwn` | 32/32 keys in 2 seconds, all from the dictionary |
| 4 | `hf mf cview` | Full card read through the backdoor, no keys needed |
| 5 | `hf mf csetuid` | Changed to 11223344 and back, BCC recalculated correctly |

Block 0 decodes as UID `6A0B1F5E`, BCC `20`, SAK `08`, ATQA `0400`, then
`6263646566676869` filler, ASCII `bcdefghi`. BCC is the XOR of the UID bytes:
`6A ^ 0B ^ 1F ^ 5E = 20`. It checked out again after each UID change.

### Emulation

| # | Command | Result |
|---|---|---|
| 1 | `hf mf eload -f hf-mf-6A0B1F5E-dump.bin --1k` | 64 blocks, 1024 bytes |
| 2 | `hf mf eview` | Byte-identical to `cview` off the physical card |

`eview` needs no card and no reader, so it verifies the load half on its own.

Full emulation ran the same day: `hf mf sim --1k -u DEADBEEF -i -v` against an Android
phone, with the physical Gen1a off the bench. **Emulate a UID no physical card owns.** If
the reader selects `DEADBEEF`, it can only be the Proxmark. Emulate the same UID as the card
sitting next to it and you have proved nothing.

```
Rdr |52(7)                       |    | WUPA
Tag |04 00                       |    |              emulator answers ATQA
Rdr |93 20                       |    | ANTICOLL
Tag |DE AD BE EF 22              |    |              the fake UID, + BCC 22
Rdr |93 70 DE AD BE EF 22 B9 9C  | ok | SELECT_UID   reader selects it
Tag |08 B6 DD                    | ok |              SAK 08
Rdr |60 04 D1 3D                 | ok | AUTH-A(4)
Tag |EC 94 ED 2F                 | !! |              tag nonce, encrypted from here
```

`DE ^ AD ^ BE ^ EF = 22`, so the emulator computed a correct BCC. The reader went past
anticollision into the CRYPTO1 handshake and got a nonce back. That is a real MIFARE Classic
emulation, not UID spoofing. 2004 bytes, 162 frames, 48 from the emulated tag.

![hf mf sim starting with UID deadbeef](proxmark5-screenshots/04-emulation-start.png)

`Enforcing Mifare 1K ATQA/SAK` and `4B UID: deadbeef` are what you want to see before you
present a reader.

![emulation trace showing the phone selecting DEADBEEF](proxmark5-screenshots/05-emulation-trace.png)

`Tag |DE AD BE EF 22` over and over, as the phone re-selects a card that does not physically
exist.

`hf mf sim` traces its own session. After the button press the client reports
`Emulator stopped. Tracing: 1  trace length: 2004`, and `trace list -t 14a` reads it back.
The trace is the evidence, so losing the terminal does not lose the result.

**Never put a timeout on a step a human paces.** Learned twice. Both the sniff and the sim
were driven by a helper that screenshotted and closed the window on a fixed timer, which
fired before the operator had finished and destroyed the live output. Run user-paced
commands detached with no timer, capture the result afterwards. The client's session log in
`~/.proxmark3/logs/` outlives a killed window and saved the result both times.

---

## Sniffing

Reader flat on the table, the Proxmark's HF antenna on the reader, the card on top of the
Proxmark antenna. The Proxmark sits inside the field. The capture runs until you press the
button.

**Pass `-i`.** Without it `hf 14a sniff` returns immediately, so any following `trace list`
in the same script runs against a still-capturing device and reports `0 bytes`. Either pass
`-i`, or run the sniff as its own invocation and read the trace back separately. The trace
lives in device memory and survives the client exiting.

![sniff failing because -i was omitted](proxmark5-screenshots/02-sniff-failure-no-i-flag.png)

That is the failure. `trace list` runs the instant the sniff is issued, times out, then
`0 bytes` and `trace is empty, nothing to save`.

Three more things that cost real time:

- **A sniffing device looks exactly like a hung one.** It answers nothing, including
  `hw ping`, while USB stays enumerated. **Press the button before you reach for the cable.**
  A failing `hw ping` means hung *or* busy.
- **Find the reader's coil before you try to capture.** Touch a card the reader definitely
  reads, a contactless bank card works, to different spots until it reacts. Then put the
  target card exactly there. Blind placement produced three empty captures in a row.
- **"The phone won't read the card" does not mean there is no RF.** Android's buzz is tag
  dispatch, which only fires when the OS thinks an app can handle the tag. Underneath, the
  NFC controller polls continuously whenever the screen is on and unlocked, and any
  ISO14443-A card in range answers. The successful capture got 240 frames while the phone
  showed nothing at all.

Verified run against a Gen1a on an Android phone: 3174 bytes, **240 frames, 184 reader and
56 tag**. Archived as `captures/sniff-capture.trace`.

```
Rdr |52(7)                       |    | WUPA          reader wakes any card
Tag |04 00                       |    |               ATQA
Rdr |93 20                       |    | ANTICOLL      request UID
Tag |6A 0B 1F 5E 20              |    |               UID + BCC
Rdr |93 70 6A 0B 1F 5E 20 25 53  | ok | SELECT_UID    select it
Tag |08 B6 DD                    | ok |               SAK + CRC
Rdr |50 00 57 CD                 | ok | HALT
```

That is the whole of ISO14443-A discovery in seven frames, and it matches what
`hf 14a info` summarises. ATQA is `04 00` on the wire and `00 04` in `info`. Byte order, not
a discrepancy.

**Ignore every annotation after an AUTH.** Once `60 04` (AUTH-A block 4) goes out, CRYPTO1
encrypts everything including the parity bits, so a passive sniffer sees parity errors (`!`)
on every following frame. That is the signature of encrypted traffic, not corruption. The
client keeps trying to decode ciphertext as plaintext commands and produces confident
nonsense like `WRITEBLOCK(170)` and `READ RANGE (166-234)`. **No write occurred.** Confirmed
by re-reading block 0 afterwards and diffing against the pre-sniff dump: byte-identical,
keys still default.

**A sniffer catches everything in range.** This run picked up 6 `ECP1` frames and a
`MAGSAFE WUPA`, Apple's Enhanced Contactless Polling and MagSafe polling, from an iPhone
charging nearby that had nothing to do with the test.

**Reader and tag capture asymmetrically**, here 184 to 56. A card's load modulation is far
weaker than a reader's field, so the reader side comes through more cleanly. Repeated
lift-and-replace cycles are what land a clean tag response.

![captured ISO14443-A trace](proxmark5-screenshots/03-sniff-trace.png)

Read it as pairs. Every `WUPA` from `Rdr` should draw an `04 00` from `Tag`, every
`SELECT_UID` an `08 B6 DD`. A missing `Tag` line is a poll cycle that did not couple. The
`!` marks after each `AUTH-A(4)` are encrypted traffic, not errors.

---

## What is still blocked

| Capability | State |
|---|---|
| Sniffing | Works |
| Emulation | Works |
| UHF | Blocked. No `uhf` command, no EPC Gen2, no ISO18000 anywhere in the client. Needs vendor software, a UHF antenna and EPC Gen2 tags |
| BLE / Wi-Fi | Blocked on PM5 ARM firmware. See below |

### Wireless

The blocker is not where you would guess. Two things that are commonly assumed to be missing
are already there.

**The client has four transports, not one.** `client/src/uart/uart_posix.c:112-121` and
`uart_win32.c:114-115` parse these port-name prefixes:

| Prefix | Transport |
|---|---|
| `tcp:` | TCP, IPv4 and IPv6, optional `,bind=` local endpoint |
| `udp:` | UDP, IPv4 and IPv6, same `,bind=` option |
| `bt:` | Bluetooth Classic RFCOMM (`comms.c:899`), for the RDV4's HC-05 Blueshark |
| `socket:` | Unix domain socket |

This is shipped and first-class. `proxmark3.c:226-236` even gives TCP and UDP sessions their
own prompt decorations.

**The BWM firmware is public and fully documented.**
`RfidResearchGroup/Proxmark5_BWM_esp32` carries `DEV.md`, an 1800-line manual linked from
the README, covering BLE, Wi-Fi, OTA, the full UART command list and worked host-side
configuration examples. From it:

- ESP32-C2. Espressif part **ESP8684**. The BWM README's "ES8684" is a typo.
- It is a **UART passthrough bridge**. Host UART in, out over BLE SPP, Wi-Fi TCP server, TCP
  client, UDP server, UDP client or MQTT.
- BLE SPP is service UUID `0xAE86` plus battery service `0x180F`. Bonding is off by default.
  Turn it on and the static PIN is `123456`, changeable by command.
- Wi-Fi is STA only, no AP mode, and has no defaults at all. SSID, password, TCP port and
  MQTT host are all set at runtime over the UART command protocol
  (`APP_CMD_SET_WIFI_CONNECT_CFG_SSID` 2023, `APP_CMD_SET_TCP_SERVER_PORT` 2205,
  `APP_CMD_SET_TO_WIFI_FORWARD_MODE` 2001, `APP_CMD_START_WIFI_CONNECT_TASK` 2048).

**The missing piece is the PM5 ARM firmware.** In the vendor's words, development note 23:

> The communication driver between BWM and PM5_ARM is currently on the TODO list, therefore,
> operating PM5 via BWM is not supported at this time. (Communication between ARM and BWM is
> protocol-based, unlike RDV4 which is transparent.)

Note the parenthetical. The RDV4 had a transparent UART bridge. PM5 to BWM is a *protocol*,
for flow control between a fast UART and slow BLE. Nobody is bolting that on in an evening.
It is a driver that has to be written on the ARM side, and it is not in mainline or in PR
#3449.

**So fitting the module gets you a battery, not a wireless link.** But the host side is
probably already there. Once vendor firmware lands, put the module in Wi-Fi TCP-server mode
and try `./pm3 tcp:<module-ip>:<port>`. Upstream's own `doc/uart_notes.md` anticipates
exactly this, naming "a USART-to-Wi-Fi bridge" as a future way to connect the host. Retry
after any firmware release rather than assuming it is still impossible.

BLE is the harder half. `bt:` is Bluetooth Classic RFCOMM and the module is BLE, so that
path needs a host-side BLE-SPP shim or new client code either way.

---

## Installing the BWM module

Worth doing even with the wireless link unusable, because **the battery alone unlocks
untethered standalone mode.** `hw status` reports the installed mode as
`LF HID26 standalone - aka SamyRun`.

1. Gather the PM5 host, the accessory board and the lithium battery.
2. Pull the antenna cover outward.
3. Lift the upper decorative cover. A row of clips holds it. A flat tool or a fingernail
   gets it off.
4. Install the small board into the reserved slot. Steady **vertical** pressure so you do not
   damage the connector. Confirm it is fully seated and locked by both clips.
5. Peel the backing off the adhesive on the back of the battery.
6. Stick the battery on its marked position, power connector facing outward so it does not
   press against the cable.
7. Connect the battery to the small board.
8. Press the power button. The indicator should light. If it does not, charge briefly over
   Type-C to wake the battery.
9. Refit both covers.

Power down by holding the button until the LED shows a running pattern, then releasing.

Connectors: `BTB_10P` carries power path, UART and I2C. `HEADER_5P` is debug and flashing.
You do not need `HEADER_5P` to install, only to reflash the ESP32.

The other two ICs are a TI `BQ27427YZFR` fuel gauge and an `AW32001ECSR` charger, so battery
reporting is real hardware, not an estimate.

**Reflashing the BWM is not the same question as flashing the PM5.** The ESP32-C2 has
published, buildable, OTA-capable firmware in a public repo. Different risk profile entirely.

If you move to the PM5 branch, note that development note 20 says standalone mode is
**disabled** in that build to make debugging easier, and a long button press powers the
device down instead. The battery's standalone benefit is specific to the vendor image today.

---

## Quick reference

```
# start
cd ~/proxmark3 && ./pm3

# health. hw ping is the liveness test, not lsusb
hw ping / hw version / hw status / hw tune

# discovery
lf search
hf 14a info

# LF, T5577
lf t55xx detect | dump | wipe
lf em 410x clone --id <10 hex> | reader | sim --id <id>

# HF, MIFARE Classic
hf mf info | autopwn | cview | csetuid -u <uid>
hf mf eload -f <dump> | eview | sim --1k -u <uid>

# traces
hf 14a sniff -i  ->  trace list -t 14a  ->  trace save -f <name>

# scripting: keep stateful commands in ONE session
./client/proxmark3 /dev/ttyACM0 -s cmds.txt
```

### Files on disk

```
client       ~/proxmark3            (pinned at 6df95a2dc)
dumps        ~/hf-mf-<UID>-*        ~/lf-t55xx-*
session log  ~/pm3-session.log
prefs        ~/.proxmark3/
```

---

*All testing performed on owned blank test cards.*
