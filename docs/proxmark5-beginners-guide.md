# Proxmark5: A Beginner's Guide

*For people who have never touched a Proxmark before. August 2026.*

Everything here was run on real hardware. The numbers are from real sessions, the command
syntax is checked against the client source, and where something is unproven it says so.

---

## Read this part first

The Proxmark5 reads, analyzes, clones and emulates RFID credentials. Badges, fobs, the cards
that open doors. That makes it dual-use, and this guide assumes one of these is true:

- The card is yours.
- The card belongs to a client who gave you **written** authorization to test it.
- The card is a blank test card you bought for the purpose.

Cloning a badge you do not own is a crime nearly everywhere. "I was learning" is not a
defense. Buy a bag of test cards before you do anything else: T5577 for LF, "magic" MIFARE
Classic Gen1a for HF. They cost a few dollars and you can practice the entire workflow on
them without touching anything sensitive.

---

## 1. What the Proxmark5 actually is

A software-defined radio built for the frequencies RFID lives on. A fixed-function cloner
knows five card types. This gives you the RF layer, so you can watch the actual bits move
between a card and a reader.

It launched on Indiegogo 12 May 2026 from the RFID Research Group, the team behind the
Proxmark3 RDV4 and the Iceman firmware the whole ecosystem runs on. The campaign raised
$1,036,645 from 3,036 backers.

| Subsystem | What it is | Why you care |
|---|---|---|
| MCU | Arterytek AT32F435, 288 MHz | Runs the protocol logic. Much faster than the RDV4's ARM7 |
| FPGA | GOWIN, open-source toolchain | Handles modulation and demodulation. No more mid-session bitstream swaps between LF and HF |
| LF range | 125 kHz to 500 kHz, adjustable | The RDV4 was locked to 125/134 kHz |
| HF | 13.56 MHz | MIFARE, iCLASS, DESFire, NTAG, FeliCa |
| UHF | 860-960 MHz | Inventory and logistics tags. New to the platform |
| Wireless | Wi-Fi + BLE, needs the battery add-on | Untethered and relay work |
| Connectivity | Dual USB-C | One for the host client, one for expansion |
| Expansion | XT30 + CEP | Swappable antennas and future modules |
| Sampling | 10-bit ADC | The resolution behind every trace and `data plot` you look at |

That table is quoted from proxmark5.com's spec matrix. The board also has antenna indicator
LEDs showing which band is energised, which is useful, but that one is an observation from
the hardware rather than a published spec.

**The important thing:** the PM5 is deliberately backward-compatible with Proxmark3 RDV4
firmware and runs the Iceman fork. Virtually every Proxmark3 tutorial, cheat sheet, forum
post and video applies to your PM5. A decade of community knowledge transfers over. When you
search for help, search for "proxmark3" too.

### Firmware reality check

**There is no PM5 target in mainline.** `common_arm/Makefile.hal` on
`RfidResearchGroup/proxmark3` master defines exactly four platforms:

| PLATFORM | Device | FPGA |
|---|---|---|
| `PM3RDV4` (default) | Proxmark3 RDV4 | Xilinx xc2s30 |
| `PM3GENERIC` | Generic Proxmark3 | Xilinx xc2s30 |
| `PM3ICOPYX` | iCopy-X | Xilinx XC3S100E |
| `PM3ULTIMATE` | Proxmark3 Ultimate | Xilinx XC2S50 |

All four are AT91SAM7S (ARM7TDMI) with a Xilinx FPGA. The PM5 is a Cortex-M4 with a GOWIN
part. Different instruction set, different FPGA vendor.

**So do not flash mainline onto a PM5.** Clone mainline, run `make all`, and you get RDV4
firmware. Wrong image for this board.

**PM5 support is real, but it is an unmerged draft.** There is no separate Proxmark5
repository, which is why proxmark5.com links straight to `RfidResearchGroup/proxmark3`. The
work is [PR #3449](https://github.com/RfidResearchGroup/proxmark3/pull/3449), "Proxmark5 &
Proxmark3 Hardware abstraction layer", branch `xianglin1998:proxmark5`. As of 2026-08-17 it
is open, marked draft, not merged: 131 commits across 316 files, committed to daily. That
branch defines `PLATFORM=PM5` with `-DCHIP_AT32F435_37`. The target exists. It is just not
finished.

**Expect rough edges.** You are running community firmware on hardware that shipped weeks
ago. Things will be missing or half-implemented. That is not you doing it wrong.

If your device shipped pre-flashed and works, **do not reflash it just to be current.** Run
`hw version`, write down what it says, leave it alone until you have a reason. That is about
not throwing away an unreproducible vendor image for no gain. It is not fear of bricking.
Section 5 has the detail.

The rest of this guide's *usage* content applies unchanged, because the client and the
commands are the same. Only the *build* step is PM5-specific.

### Your PM5 will not say it is a PM5

Do not be alarmed. The device presents the legacy Proxmark3 USB ID (`9ac4:4b8f`, product
string `proxmark3`) and `hw version` reports `PM3 GENERIC`. That is deliberate backward
compatibility, and it is convenient, because existing udev rules and drivers already cover
it.

The `[ Hardware ]` block in `hw version` reports nonsense on PM5: `ARM7TDMI`, `8K bytes` of
SRAM, `907% used`. The 907% is the tell. Ignore the whole block. `hw status` gives you the
honest picture. Section 14 works through the evidence.

---

## 2. The mental model that makes everything click

A Proxmark is **two pieces of software that must stay in sync**:

1. **Firmware** runs on the device. It drives the antennas and the radio.
2. **Client** runs on your computer. It gives you a prompt, sends commands, shows results.

You flash firmware rarely. You live in the client. If the two do not match, the client warns
you loudly at startup and things misbehave in confusing ways. **When something is weird,
check that they match before you debug anything else.**

On PM5 you fix a mismatch by rebuilding the *client*, not by flashing the *firmware*.

The client is a REPL. A prompt where you type commands, like a shell:

```
[usb] pm3 --> hw version
```

That is the whole interface. There is no official GUI worth using.

---

## 3. Installing the client

Pick your OS. All roads lead to the same client binary.

> **PM5 owners, read this before you pick a path.** Every packaged install below (Kali's
> `apt`, Homebrew, ProxSpace's prebuilt binaries) gives you *mainline* at whatever version
> that channel carries, and most of them drop mainline **firmware images** and a
> `pm3-flash-all` script next to the client. You want neither. You want a client-only build
> pinned to your device's own base commit, and no firmware image on disk at all. The Linux
> path is the only one of the three that gives you that cleanly.

### Linux, easiest and what most people use

The Kali package tracks mainline releases, not your device. Through most of 2026 it shipped
`v4.18994` from September 2024, which fails against current firmware and produces a false
`Antenna tuning failed`. On 2026-08-17 Kali moved to `4.21611-0kali1`.

That does not solve it. `v4.21611` is dated April 2026, which is *newer* than the commit this
device's firmware was built from. It mismatches in the other direction. The requirement is
not "a recent client". It is **"a client built at your firmware's base commit"**, and no
distro package can satisfy that. Build from source.

```bash
# dependencies for a CLIENT-ONLY build (Debian/Ubuntu/Kali)
sudo apt update
sudo apt install --no-install-recommends git ca-certificates build-essential \
  pkg-config libreadline-dev libbz2-dev liblz4-dev libbluetooth-dev \
  libpython3-dev libssl-dev libgd-dev qtbase5-dev
```

**Two package traps on current Kali:**

- `libnewlib-dev` and `libnewlib-arm-none-eabi` have **no installation candidate**. Debian
  moved to picolibc. The package is now `picolibc-arm-none-eabi`. Plenty of older guides,
  including the upstream Linux install doc, still list the newlib name.
- **apt aborts the entire transaction when one package name fails to resolve.** Paste a list
  with a dead name in it and nothing at all gets installed. It is easy to miss in the wall of
  output. Look for `Error: Package '...' has no installation candidate`.

`gcc-arm-none-eabi` and picolibc are only needed to build *firmware*. Leave them out.
`pkg-config` is already provided by `pkgconf` on Kali.

Then clone and build:

```bash
git clone https://github.com/RfidResearchGroup/proxmark3.git ~/proxmark3
cd ~/proxmark3

make client -j$(nproc)     # client only, no firmware image produced
```

> **`make client`, not `make all`.** `make all` also builds RDV4 firmware. It will not flash
> itself, but there is no reason to keep a wrong-target image in your build tree next to
> `pm3-flash-all`.

**Do not run `sudo make install`.** Leave the distro package in place as a known-working
fallback and avoid two clients fighting over `/usr/bin`. Run `./pm3` from inside the repo.

Two Linux gotchas before you build:

```bash
# 1. join dialout so you can use the serial port without sudo
sudo usermod -aG dialout $USER
# log out and back in

# 2. ModemManager can grab the port
sudo systemctl disable --now ModemManager
```

ModemManager causes a large share of "my Proxmark will not flash" posts. **Check whether you
actually need step 2 first.** The Kali package installs a udev rule that already sets
`ID_MM_DEVICE_IGNORE=1` for the Proxmark USB IDs, including the `9ac4:4b8f` the PM5 uses. If
`/dev/pm3-0` appears when you plug in, ModemManager is already handled. Leave it running.

### macOS

The upstream Homebrew route:

```bash
xcode-select --install
brew install xquartz
brew tap RfidResearchGroup/proxmark3
brew install proxmark3            # or --HEAD for latest non-stable, if that fails
```

MacPorts carries it as `proxmark3-iceman` if you prefer.

> **This exact path cost a PM5 owner their afternoon.** Issue
> [#3460](https://github.com/RfidResearchGroup/proxmark3/issues/3460): brew-installed
> `v4.21611`, followed the standard instructions, ran `pm3-flash-all` against a Proxmark5.
> Flash failed at the bootloader with `Unexpected reply 0x00fe NACK`, and the PR author
> closed it with "the main branch does not yet support PM5". The formula installs firmware
> images and the flasher alongside the client, and gives you no way to pin the client to your
> device's base commit.
>
> **On a PM5, build from source on macOS too.** Use
> `macOS-Compile-From-Source-Instructions.md` from the repo's `doc/` folder, with the
> `git checkout <base-commit>` and `make client` steps from section 14. Never run
> `pm3-flash-all` unless you know exactly which image you are writing.

Many write-ups start that block with `brew install --cask gcc-arm-embedded`. That is an ARM
cross-compiler, needed only for *firmware*. Skip it.

### Windows

Two options:

- **ProxSpace**, recommended for beginners. A self-contained MinGW environment maintained by
  Gator96100. Download from `github.com/Gator96100/ProxSpace/releases`, extract to a path
  with **no spaces** (`C:\ProxSpace`), run **`runme64.bat`**, then clone and build inside
  that shell with the same `make` commands as Linux. There is no `.ps1` launcher, it ships a
  `.bat`. ProxSpace also offers precompiled binaries, which are mainline builds complete with
  firmware images. On a PM5, build it yourself and use `make client`.
- **WSL2**: build exactly as on Linux, but you need `usbipd-win` to pass the USB device
  through. More moving parts. Skip it for your first time.

Check Device Manager -> Ports for your COM port. If the device shows as unknown on older
Windows, the driver is in the repo's `driver/` folder.

### Verify it built

```bash
./pm3 --version
```

---

## 4. First connection

Plug in over USB-C, using the client/host port:

```bash
cd ~/proxmark3 && ./pm3
```

The client auto-detects the port. If it cannot:

```bash
./pm3 /dev/ttyACM0        # Linux
./pm3 /dev/tty.usbmodem*  # macOS
pm3.exe COM3              # Windows
```

You land at `[usb] pm3 -->`. Run these four:

```
hw ping
```
The simplest round trip. **This, not `lsusb`, is your liveness test.** Section 15 explains
why that matters.

```
hw version
```
Firmware and client versions. **Confirm they match.** Ignore the `[ Hardware ]` block.

```
hw status
```
Memory, FPGA mode, flash, sampling config, standalone mode.

```
hw tune
```
The most important diagnostic on the device. It measures LF and HF antenna voltage and tells
you whether they work. Run it with no card on the antenna.

The client grades the result itself, using thresholds hardcoded in `client/src/cmdhw.c`:

| Band | `unusable` below | `marginal` below | otherwise |
|---|---|---|---|
| LF | 2 V | 10 V | `ok` |
| HF | 3 V | 5 V | `ok` |

Those are the real bars. A healthy tuned antenna clears them by a wide margin. Very low
readings mean a disconnected antenna, a damaged one, or a bad connection at the XT30.

For reference, a healthy PM5: LF 22.85 V at 125 kHz with the sweep peaking at 120.00 kHz /
23.18 V, HF 40.31 V at 13.56 MHz. A second run the same day, the one below, gave LF 22.34 V,
peak 121.21 kHz / 23.09 V, HF 39.22 V.

**Both the voltages and the peak frequency move between runs. Both are fine.** `hw tune`
sweeps a grid of clock divisors, `freq = 12000 / (divisor + 1)` kHz, so near the LF peak the
only frequencies it can report are 123.71, 122.45, 121.21 and 120.00 kHz. Landing on a
neighbour is one grid step, not a change in your hardware. Same formula gives the standard
125.00 kHz for divisor 95 and 134.83 kHz for divisor 88.

![hw version and hw tune on a healthy PM5](proxmark5-screenshots/01-hw-version-tune.png)

Everything in that image is expected, including both warnings and the entirely nonsensical
`[ Hardware ]` block.

If `hw tune` looks bad, fix it before troubleshooting anything else, because every read
failure downstream traces back to it. **But rule out a client version mismatch first.** A
mismatched client makes `hw tune` fail outright with `Antenna tuning failed` on perfectly
good antennas. Section 15.

### Client mechanics worth knowing

- **Tab completion** works. Use it constantly.
- **`-h` on any command** shows help and examples: `lf t55xx write -h`
- **`help`** lists the full command tree.
- The **hints system** suggests next steps after commands. Leave it on while learning.
- **`quit`** or **`exit`**. An open session holds the serial port, and nothing else can talk
  to the device until you quit.

---

## 5. Flashing firmware

Three facts, in order of importance.

**1. Do not flash mainline onto a PM5.** Master does not support the hardware and the
bootloader rejects the image ([#3460](https://github.com/RfidResearchGroup/proxmark3/issues/3460)).
The PR author is explicit: *"only the client and firmware of this PR can support PM5."*

**2. The PM5 branch is flashable, and people flash it every day.** PR #3449 built with
`PLATFORM=PM5` is the normal development workflow. Testers file bugs against freshly-built
images. The author ships FPGA bitstream fixes to apply with `hw fpga config`, which is a
PM5-branch command and does not exist in the mainline client.

**3. A PM5 is hard to brick.** From the PR's development notes: *"The Proxmark5 does not
require J-Link or similar tools for unbricking. Simply connect it via USB, power it on, and
hold the button for 6 seconds to enter ISP mode."* You then flash bootrom + fullimage with
Artery's AT32 ISP tool over USB. No debug probe, no soldering.

**What you actually lose by flashing** is your unit's shipped vendor image. It ends in
`-dirty`, corresponds to no public commit, and cannot be read off the board to back up. A
one-way door for *that image*. Good reason not to flash casually. Not a reason to be afraid
of the device.

Modes, for when you need them:

| Mode | How |
|---|---|
| Flash mode | Hold the button, connect USB, wait 3 seconds until `LED_B` and `LED_D` light, release |
| ISP recovery | Hold the button 6 to 8 seconds with USB in the port on the **button side**, not CEP. Flash bootrom + fullimage as HEX with the Artery AT32 ISP tool, then replug |

The rest of this section is generic Proxmark flashing:

```bash
./pm3-flash-all              # bootloader + full image
./pm3-flash-fullimage        # application image only
```

**Bootloader mode on Proxmark hardware:** hold the button while plugging in USB, then
release. The device enumerates in bootloader mode and the flasher can talk to it.

**Entering bootloader mode proves nothing about the image.** In #3460 the flasher found the
device, reported `Available memory on this board: 32K bytes`, and *then* failed with
`Unexpected reply 0x00fe NACK`. A device that enters bootloader mode and answers the flasher
is still not a device that should be flashed with that image.

**Never unplug mid-flash.** That is how devices get bricked. If a flash fails, retry in
bootloader mode before panicking.

**Stable vs development builds:** the Iceman project has both. Start on stable. The
development branch has the newest protocol support and the newest bugs. You do not need
bleeding edge to learn.

---

## 6. Your first real reads

### Use targeted commands, not `auto`

```
lf search      # scan the low-frequency band
hf 14a info    # probe ISO14443-A specifically
```

**Skip `auto`.** It is advertised as the do-everything discovery command, chaining LF and HF
scans plus extra probing. On a mature RDV4 it is a reasonable first move. On PM5 running
early firmware it is reported to hang, produce garbage, and give inconsistent results between
runs.

That makes sense. `auto` switches bands rapidly and reconfigures the FPGA repeatedly, so it
exercises the most PM5-specific, least-tested paths in the firmware, in a batch where you
cannot tell which sub-step failed. Revisit it in a few firmware releases. You lose almost
nothing by not using it.

`hf search` is the same pattern scoped to one band. It sweeps eleven protocols in sequence
(ThinFilm, Topaz, LTO-CM, ISO14443-A, LEGIC, TEXKOM, Fuji/Xerox, ISO14443-B, ISO15693,
iCLASS, FeliCa), reconfiguring the front end for each.

**Prefer `hf 14a info` anyway**, because it is faster and it tells you which probe produced
which answer. `hf search` is fine to run. `lf search` is reliable. If anything stops
responding, press the button on the device before you reach for the USB cable.

### How to physically hold the card

This trips up every beginner. RFID coupling is directional and distance-sensitive.

- **LF (125 kHz):** flat against the LF coil, centered. LF is forgiving on alignment and weak
  on range, so contact is best.
- **HF (13.56 MHz):** flat against the HF antenna. HF is fussier. If a read fails, shift the
  card 5 mm and try again before concluding anything.
- **Move slowly.** Many "the card is not reading" problems are the card being pulled away
  mid-transaction.
- **One card at a time.** Keep the other one well away from the board.
- Watch the antenna LEDs. They tell you which band is energized.

### Low frequency walkthrough, EM410x

EM410x is the simplest LF tag type and a good first target. You do not need a source card:
invent an ID and write it to a blank.

Put a T5577 on the LF antenna:

```
lf t55xx detect
```

You want `Chip type... T55x7` and `Password set... No`. Take a baseline:

```
lf search
```

On a blank that reports no known tags but does identify `Chipset... T55xx`. Now write:

```
lf em 410x clone --id DEADBEEF01
```

**Use a deliberately fake ID.** You will never confuse it with a real credential later.
Verify:

```
lf search
lf em 410x reader
```

Both should report `EM 410x ID DEADBEEF01`. That is a complete read, write, verify cycle, and
it is the core loop of the whole tool.

Inspect what changed:

```
lf t55xx detect
lf t55xx dump
```

**Run those two in the same session.** Separate invocations produce an empty dump. Section 15.

**The clone rewrites block 0, the config block, not just the data.** It goes from `000880E8`
(ASK, RF/32) to `00148040` (ASK, RF/64). This is the single most common way people "brick" a
T5577: they write a config the reader cannot read back.

Which is what the undo button is for:

```
lf t55xx wipe
```

Keep several blanks around. If you misconfigure one and it stops responding correctly, wipe
it and start over.

Other LF commands:

```
lf hid reader          # HID Prox cards
lf indala reader       # Indala
lf t55xx info          # decode the config block
lf config              # sampling: frequency, bits per sample, decimation
lf tune                # live LF antenna readout
lf em 410x sim --id <id>   # emulate an EM410x tag
```

> **Hazard: clear every real credential off the bench before you run T5577 writes.**
>
> A great many real access badges are not genuine HID or Indala cards. They are T5577 chips
> programmed to emulate one, and they very often ship with no password set. `lf t55xx detect`
> tells you: `Chip type... T55x7` plus `Password set... No`.
>
> Such a card is writable by anything in RF range, including you, by accident. Run
> `lf t55xx wipe` with your work badge near the antenna and you have destroyed your own
> building access. The device cannot tell the difference between your blank and your badge.
>
> Keep real credentials in another room, not in a pocket near the bench. LF coupling is short
> range, but the antennas are close together, and a card sitting on the HF antenna can still
> answer an LF read.

### High frequency walkthrough, MIFARE Classic

MIFARE Classic is the most common HF card you will meet and its crypto is thoroughly broken,
which makes it the standard teaching example. Use a card you own.

```
hf 14a info
```

UID, ATQA/SAK, and the client's best guess at the card type. **Write the UID down** before
you change anything. Then:

```
hf mf info
```

Richer than `hf 14a info`. It tries default keys, decodes block 0, fingerprints the chip
vendor, reports magic capabilities and PRNG strength. On a factory magic card every sector
opens with `FFFFFFFFFFFF`.

```
hf mf autopwn
```

The full key-recovery pipeline: dictionary attack, then the appropriate cryptographic
attacks, then a dump if it succeeds. The most-used HF command in the client and the reason
people buy this device. On a factory-default magic card it finishes in about two seconds off
the dictionary alone, with `D` in the result column for every key.

Dumps land as `hf-mf-<UID>-dump.bin`, `.json`, and `-key.bin`.

On a Gen1a "magic" card you also get backdoor commands that need no keys at all:

```
hf mf cview                    # read the whole card through the backdoor
hf mf csetuid -u 11223344      # rewrite the UID
hf mf cload -f <dumpfile>      # write a dump to the card
```

`csetuid` recalculates the BCC for you. The BCC is the XOR of the UID bytes, so for UID
`6A0B1F5E` it is `6A ^ 0B ^ 1F ^ 5E = 20`. Check the client's work by hand.

Other HF commands worth knowing:

```
hf mf chk       # check specific keys against sectors
hf mf fchk      # fast dictionary check across all sectors
hf mf dump      # dump using known keys
hf mf restore   # write a dump back to a normal card
hf mf eload     # load a dump into emulator memory
hf mf eview     # inspect emulator memory
hf mf sim       # emulate a card from a dump
hf mfu info     # MIFARE Ultralight / NTAG
hf iclass info  # HID iCLASS
hf 15 info      # ISO15693
```

**Set your expectations.** Modern credentials (DESFire EV2/EV3, iCLASS SE/Seos) are not
trivially cloned. Autopwn will not defeat them. The Proxmark5 lets you *analyze* them. It
does not break AES. If a client's badge resists everything, that is a finding in their
favour, and you should report it that way.

---

## 7. Sniffing and emulating

Reading a card is one mode. The other two are where the research value is.

### Sniffing

Sniffing captures the live conversation between a real card and a real reader. You need a
reader, and an NFC-capable phone is the cheapest one you already own.

Arrangement: reader flat on the table, the Proxmark's HF antenna on the reader, the card on
top of the Proxmark antenna. The Proxmark sits inside the field.

```
hf 14a sniff -i
```

**Pass `-i`.** Without it the client fires the command and returns immediately. Fine
interactively, fatal in a script, because the following `trace list` runs while the device is
still capturing and reports `0 bytes`. With `-i` the console blocks until the capture ends.

Present the card as normal. The capture runs until you press the button on the device. Then:

```
trace list -t 14a
trace save -f mycapture
```

The trace shows each frame, its timing, and the client's annotation of what the command
means. This is how you learn what a protocol actually does, and how you find implementation
flaws rather than known-broken crypto.

![captured ISO14443-A trace](proxmark5-screenshots/03-sniff-trace.png)

Read it as pairs. Each `WUPA` from `Rdr` should draw an `04 00` from `Tag`, each
`SELECT_UID` an `08 B6 DD`. A missing `Tag` line means that poll cycle did not couple. The
whole of card discovery is seven frames:

```
Rdr |52(7)                       |    | WUPA          wake any card
Tag |04 00                       |    |               ATQA
Rdr |93 20                       |    | ANTICOLL      send me your UID
Tag |6A 0B 1F 5E 20              |    |               UID + BCC
Rdr |93 70 6A 0B 1F 5E 20 25 53  | ok | SELECT_UID    select it
Tag |08 B6 DD                    | ok |               SAK + CRC
Rdr |50 00 57 CD                 | ok | HALT
```

**Ignore every annotation after an AUTH frame.** Once `60 04` (AUTH-A block 4) goes out,
CRYPTO1 encrypts everything including the parity bits, so a passive sniffer shows parity
errors (`!`) on every following frame. That is the signature of encrypted traffic, not
corruption. The client keeps trying to decode ciphertext as plaintext commands and emits
confident nonsense like `WRITEBLOCK(170)`. **No write occurred.** If in doubt, re-read the
card and diff it against a dump taken beforehand.

**Two things that will save you an hour.** A sniffing device answers nothing at all,
including `hw ping`, while staying enumerated on USB, so it is indistinguishable from a hang.
Press the button before you reach for the cable. And find the reader's coil before you try to
capture anything, by touching a card you know it reads to different spots until it reacts.
Blind placement produces empty captures.

### Emulating

```
hf mf eload -f hf-mf-<UID>-dump    # load a dump into emulator memory
hf mf eview                        # confirm it loaded, no reader needed
hf mf sim --1k -u <uid>            # emulate it
hf 14a sim -t 1 --uid <uid>        # emulate a bare UID
lf em 410x sim --id <id>           # LF equivalent
```

`hf mf eview` verifies the load half of the workflow with no second device. To confirm the
emulation itself you need something to read it. A phone works.

**Emulate a UID no physical card owns.** That is the difference between a test that proves
something and a test that proves nothing. Emulate the same UID as the card on your bench and
you cannot tell which one the reader selected. Pick something obviously synthetic and take
the real card off the bench first.

```
hf mf sim --1k -u DEADBEEF -i -v
```

`-i` blocks the console until you abort. `-v` logs reader interactions as they arrive.

![hf mf sim starting with UID deadbeef](proxmark5-screenshots/04-emulation-start.png)

`Enforcing Mifare 1K ATQA/SAK` and `4B UID: deadbeef` are what you want to see before
presenting a reader. Then the proof, a reader selecting a card that does not exist:

![emulation trace showing a phone selecting DEADBEEF](proxmark5-screenshots/05-emulation-trace.png)

Note `Tag |DE AD BE EF 22`. That `22` is a correctly computed BCC
(`DE ^ AD ^ BE ^ EF`), so the emulator is building valid frames rather than replaying bytes.
The `AUTH-A(4)` further down, answered by a tag nonce, shows it going past anticollision into
the CRYPTO1 handshake. That is a real MIFARE Classic emulation, not a UID spoof.

`hf mf sim` traces its own session. After the abort the client reports
`Emulator stopped. Tracing: 1  trace length: <n>`, and `trace list -t 14a` reads it back. The
evidence survives even if you lose the terminal window.

**Standalone modes** run a pre-programmed behavior with no computer attached, useful for
field capture. They are compiled into the firmware. `hw status` tells you which one is
installed. See `armsrc/Standalone/` in the repo.

---

## 8. Wireless, battery, UHF and Flipper Zero

Read this section as a list of things that do not work yet with public software.

Wireless on the PM5 needs the battery add-on, the BWM, which is ESP32-C2 based (Espressif
part **ESP8684**, though the vendor's README writes it "ES8684"). In principle it lets you
drive the device over BLE or Wi-Fi instead of USB, which is what makes relay work and awkward
physical positions practical.

Where each piece actually stands:

- **The client has four transports, not one.** It parses `tcp:`, `udp:`, `bt:` and `socket:`
  port-name prefixes (`client/src/uart/uart_posix.c`, `uart_win32.c`). TCP and UDP do IPv4
  and IPv6 and take an optional `,bind=` local endpoint. Network sessions even get their own
  prompt decoration. A `tcp:` link is a shipped feature.
- **`bt:` is Bluetooth Classic RFCOMM**, built for the RDV4's HC-05 Blueshark. The BWM is
  **BLE**, a different protocol, so that prefix will not reach it.
- **The BWM firmware is public and thoroughly documented.**
  `RfidResearchGroup/Proxmark5_BWM_esp32` carries `DEV.md`, an 1800-line manual linked from
  its README, covering BLE, Wi-Fi, OTA, the whole UART command set and worked host-side
  configuration examples. The module is a UART passthrough bridge that forwards over BLE SPP
  (service UUID `0xAE86`, bonding off by default, static PIN `123456` when enabled), Wi-Fi
  TCP server or client, UDP, or MQTT. Wi-Fi is STA-only with no defaults at all: SSID,
  password and port are set at runtime by UART command.
- **The missing piece is the PM5's own ARM firmware.** In that design the "host" driving the
  module over UART is the Proxmark, not your PC. Nothing in mainline knows how to configure
  the BWM or speak across it, and neither does draft PR #3449.

**So fitting the module gets you a battery, not a wireless client.** Worth doing anyway,
because the battery is what unlocks untethered standalone mode. When vendor firmware appears,
expect the host side to already work: put the module in Wi-Fi TCP-server mode and
`./pm3 tcp:<ip>:<port>` is the natural connection. Upstream's own `doc/uart_notes.md`
anticipates exactly this, naming "a USART-to-Wi-Fi bridge" as a future way to connect the
host. Retry after any firmware release rather than assuming it is still impossible.

**UHF is in the same position, only more so.** The 860-960 MHz band is the PM5's headline new
capability, and the client source contains no `uhf` command, no EPC Gen2 and no ISO18000
anywhere. There is nothing to drive it with. You will also need a UHF antenna and EPC Gen2
tags when software appears.

The PM5 also pairs with a Flipper Zero over USB-C, using the Flipper as a portable front-end,
via `RfidResearchGroup/Proxmark5_FlipperZero_FAP`. New and evolving. Check the current
release notes rather than the campaign page.

Learn the wired workflow first. Right now it is the only one.

---

## 9. Where your files go

The client keeps a working directory at `~/.proxmark3/` on Unix. Logs and preferences live
there. Dumps go to your home directory by default, in `.bin`, `.eml` and `.json` so they
interoperate with libnfc, the MIFARE Classic Tool Android app and other tooling.

```
prefs show          # see your client preferences
prefs set ...       # change them: colors, hints, save paths
```

The repo also ships extensive key dictionaries and Lua/Python scripts:

```
script list
script run <name>
```

---

## 10. Troubleshooting

| Symptom | Most likely cause |
|---|---|
| Client cannot find the device | Wrong port. On Linux, ModemManager holding it, or you are not in `dialout` |
| `serial port ... is claimed by another process` | Another `pm3` session is open. Only one process can hold the port. `fuser -v /dev/ttyACM0` names it |
| Connects but commands fail oddly | Firmware/client version mismatch. Run `hw version` |
| `hw tune` reports `Antenna tuning failed` | Usually a version mismatch, not a bad antenna. Rebuild the client at the matching commit before suspecting hardware |
| `hw version` shows nonsense hardware (`907% used`) | Normal on PM5. Ignore the `[ Hardware ]` block |
| Device stops responding but still shows in `lsusb` | USB CDC survives an ARM hang. Press the button, then replug. `hw ping` is the real liveness test |
| `lf t55xx dump` returns empty tables | `detect` and `dump` ran in separate sessions. Use one session or a `-s` script |
| `hf 14a info` prints nothing | Normal with no card present. It logs at DEBUG and returns |
| "Waiting for Proxmark to appear" during flash | Not in bootloader mode. Hold the button while plugging in |
| Cards never read | Run `hw tune`. Check the antenna is seated in the XT30 |
| Reads intermittently | Card alignment and distance. Move slowly, shift position |
| T5577 stopped responding | Misconfigured blocks. `lf t55xx wipe` and retry |
| `hf mf autopwn` fails | The card may not be MIFARE Classic, or may be a hardened variant |
| Build fails: package has no installation candidate | Section 3. `libnewlib-dev` is gone on Kali, and apt installs nothing when any name fails |
| Build fails on Linux | Missing a dev package. Re-check the dependency list |

The two community hubs are the **RFID Hacking Discord**, fastest help, and **r/proxmark3**.
The repo's `doc/` folder is unusually good, especially `doc/cheatsheet.md` and
`doc/T5577_Guide.md`.

---

## 11. Suggested first session, about an hour

1. Build the client. (20 min)
2. `./pm3`, then `hw ping`, `hw version`, `hw status`, `hw tune`. Confirm the antennas read
   healthy. (5 min)
3. T5577 on the LF antenna. `lf t55xx detect` and `lf search` for a baseline. (5 min)
4. `lf em 410x clone --id DEADBEEF01`, read it back, confirm the ID matches. (10 min)
5. `lf t55xx detect` + `lf t55xx dump` in one session, then `lf t55xx wipe` and confirm it is
   blank. Now you know how to recover. (5 min)
6. MIFARE Classic test card on the HF antenna. `hf 14a info`, then `hf mf info`. (5 min)
7. `hf mf autopwn`. Watch what it does. Find the dump it produced. (10 min)
8. `hf 14a sniff -i` while presenting the card to any reader you own, then `trace list -t 14a`
   and read the frames. This is the part that turns you from a cloner into a researcher.
   (10 min)

Do that once and you have exercised every major capability class: diagnose, read, write,
verify, recover, analyze.

---

## 12. Quick reference

```
# Diagnostics
hw ping / hw version / hw status / hw tune
# hw ping is the liveness test, not lsusb

# Discovery
lf search
hf 14a info
# avoid `auto` on early PM5 firmware

# LF
lf em 410x reader | clone --id <id> | sim --id <id>
lf hid reader | clone -w H10301 --fc <fc> --cn <cn>
lf t55xx detect | info | dump | wipe
lf config / lf tune

# HF
hf 14a info | reader | sniff -i | sim -t 1 --uid <uid>
hf mf info | autopwn | chk | fchk | dump | restore | cload | sim
hf mf cview | csetuid -u <uid>          # Gen1a magic backdoor
hf mf eload -f <dump> | eview           # emulator memory
hf mfu info | dump
hf iclass info | dump
hf 15 info

# Traces & data
trace list -t 14a | trace save -f <name>
data plot / data load

# Meta
help / <command> -h / script list / prefs show / quit

# Scripting: keep stateful commands in ONE session
./client/proxmark3 /dev/ttyACM0 -s cmds.txt
```

---

## 13. Where to go next

- **Repo docs:** `github.com/RfidResearchGroup/proxmark3`, especially `doc/cheatsheet.md`,
  `doc/T5577_Guide.md`, `doc/magic_cards_notes.md`, `doc/trace_notes.md`
- **Community:** the RFID Hacking Discord, r/proxmark3, the Proxmark forum
- **Reading:** Wiegand is the thing to understand next if you are doing access-control work.
  It is the layer above the RF, and it is where most real-world weaknesses live. The client
  has `wiegand` commands for encoding and decoding.

The device is deep. Nobody learns it in a weekend. But the loop of *identify, read, write,
verify* is small, and once you have done it on a card you own, everything else is a variation
on that theme.

---

## 14. A real setup, start to finish

What follows is one actual unit, set up on a Kali laptop in August 2026. The numbers are real
and the mistakes are real.

### The device shipped pre-flashed

`hw version` reported:

```
Bootrom  Iceman/master/v4.20728-94-g6df95a2dc-dirty-suspect  2025-12-10
OS       Iceman/master/v4.20728-94-g6df95a2dc-dirty-suspect  2026-05-26
```

Three things follow:

1. **`-dirty` means it was built from a tree with uncommitted modifications.** No public
   commit corresponds to this image. It cannot be rebuilt from GitHub.
2. **There is no way to back it up.** The client cannot read the ARM image off the board. So
   overwriting it loses that image for good, even though the device itself stays recoverable.
3. **The base commit is public.** `6df95a2dc` exists in mainline, dated 30 Oct 2025, commit
   message "ident a payment card". The vendor branched there and patched.

The third point is the useful one. It tells you exactly which client to build.

### Proving the hardware is a PM5 despite what it says

The device claims to be a Proxmark3 everywhere you look, and the `[ Hardware ]` block
actively misleads:

```
firmware.................. PM3 GENERIC
[ FPGA ] fpga_pm3_hf.ncd image 2s30vq100      <- a Xilinx Spartan-II part
--= Embedded Processor: ARM7TDMI
--= Internal SRAM size: 8K bytes
--= Unknown 32K bytes ( 907% used )
```

`907%` is obvious nonsense, and `ARM7TDMI` is exactly as trustworthy. This block is
firmware-side, not a stale-client artifact: a client built at the exact base commit returns
byte-identical values. No client fixes it.

The decisive evidence is in `hw status`:

```
BigBuf_size............. 498984
```

`armsrc/BigBuf.c:81` sizes that buffer as `_stack_start - __bss_end__`, meaning all remaining
SRAM. No AT91SAM7S part has more than 64 KB of SRAM total, so a 487 KB buffer is physically
impossible on a Proxmark3. Roughly 512 KB matches the AT32F435 in the published PM5 spec.

The device contradicts itself: it cannot have 8 KB of SRAM and a 487 KB buffer inside it.
BigBuf is computed from real linker symbols in memory the firmware actually uses. The chip ID
is a decode of a single register. **The buffer wins.**

Two corroborating details: `hw status` reports FPGA `mode... All-In-One`, which mainline never
prints and which matches the single-bitstream GOWIN design, and the USB transfer rate of
1024000 bytes/s is higher than an AT91SAM7S sustains.

The vendor's own development notes back both conclusions. Note 21: *"Proxmark5's SRAM is much
larger than RDV4's (8 times larger), so Bigbuf will also be much larger."* Note 6: *"The
client-side logic for identifying the chip capacity of the AT32F435 is not yet complete."*
That second one is the `907% used` line.

### The build that works

```bash
sudo apt install --no-install-recommends -y \
  libreadline-dev libbz2-dev libbluetooth-dev libgd-dev qtbase5-dev

git clone https://github.com/RfidResearchGroup/proxmark3.git ~/proxmark3
cd ~/proxmark3
git checkout 6df95a2dc9a8e529037ebe75256e8dee5555f60d

make client -j$(nproc)
cd ~/proxmark3 && ./pm3
```

Resulting versions, as close as you get without the vendor's tree:

```
device: Iceman/master/v4.20728-94-g6df95a2dc-dirty-suspect
client: Iceman/HEAD/v4.20728-94-g6df95a2dc-suspect
```

`HEAD` vs `master` is the detached checkout. `-dirty` is the vendor's patches.

### Two warnings that fire every session

```
[!] ARM firmware does not match the source at the time the client was compiled
[!] Make sure to flash a correct and up-to-date version
```

That is the client noticing the vendor's `-dirty` patches. It is comparing against mainline,
which is the one image you must not put on this board. Ignore it.

```
[!] Contradicting measures seem to indicate you're running a PM3GENERIC
    firmware on a RDV4
```

Printed by `hw tune`. It is neither PM3GENERIC nor RDV4. **Do not "fix" it by rebuilding as
`PLATFORM=PM3RDV4`.**

The mechanism, if you care: `cmdhw.c` back-computes an approximate VDD from the LF peak
voltage and the measured Q, then compares it against the constant `8840`. The comments say
that number came from measuring real RDV4 and non-RDV4 Proxmark3 boards. The PM5 drives its
LF antenna harder than either, so the inferred VDD sails past the threshold. It is not
detecting a real mismatch. It is a constant with no meaning on this board.

### Verification results

Both bands passed a complete loop on owned blank test cards.

**LF, on a T5577:** `detect` (Block0 `000880E8`, no password), baseline `lf search` (nothing),
`lf em 410x clone --id DEADBEEF01` (encoded `FFEFB4DD FBDF0062`), `lf search` read back
`EM 410x ID DEADBEEF01`, `lf t55xx dump` confirmed blocks 01/02 matched the write byte for
byte, `lf t55xx wipe` returned it to blank.

**HF, on a Gen1a magic card** (UID `6A0B1F5E`, Fudan-based, weak PRNG, ATQA 0004 / SAK 08):
`hf mf info`, then `hf mf autopwn` recovered all 32 keys in 2 seconds, all from the
dictionary, then `hf mf cview` read the card through the backdoor, then `hf mf csetuid`
changed the UID to 11223344 and restored it with correct BCC recalculation both ways.

**Sniffing:** 3174 bytes, 240 frames, 184 reader and 56 tag, against a Gen1a on an Android
phone.

**Emulation:** `hf mf sim --1k -u DEADBEEF -i -v` with the physical card off the bench. The
phone selected `DE AD BE EF`, BCC `22`, then went into the CRYPTO1 handshake. 2004 bytes, 162
frames, 48 from the emulated tag.

**Antennas:** LF 22.85 V at 125 kHz, peak 23.18 V at 120.00 kHz. HF 40.31 V at 13.56 MHz.
Both `ok`.

---

## 15. Everything that went wrong, and the fix

### `hw tune` failed on perfectly good antennas

**Symptom:** `Antenna tuning failed` after counting down from 20 to 10. Reproducible.

**Cause:** the packaged Kali client (`v4.18994`, September 2024) against May 2026 firmware.
The transport was fine, `hw ping` returned in 12 ms, but structured responses had drifted over
two years of protocol changes.

**Fix:** build the client at `6df95a2dc`. Tune worked immediately, healthy on both bands.

**Lesson:** a client mismatch looks exactly like a hardware fault. Rule it out before you
suspect the antenna. On PM5 you fix a mismatch by rebuilding the client.

### apt silently installed nothing

**Symptom:** a long `apt install` ended with
`Error: Package 'libnewlib-dev' has no installation candidate`, and nothing was installed.

**Cause:** `libnewlib-dev` no longer exists on current Kali, and **apt aborts the entire
transaction when a single name fails to resolve.** Easy to read the wall of output and assume
the rest went through.

**Fix:** drop it. It is a firmware-build dependency and a client-only build does not need it.
`picolibc-arm-none-eabi` is the current name if you ever do.

### `lf t55xx dump` returned empty block tables

**Symptom:** `dump` printed the Page 0 and Page 1 headers with no rows underneath, on a card
that was demonstrably working.

**Cause:** T55xx commands read the chip config that `lf t55xx detect` caches **for that
session only**. Running them as two separate client invocations loses the cache in between.

**Fix:** one session.

```bash
printf 'lf t55xx detect\nlf t55xx dump\n' > cmds.txt
./client/proxmark3 /dev/ttyACM0 -s cmds.txt
```

**Lesson:** this applies to any stateful command pair, and it bites hardest when scripting.

### The device wedged, and still looked perfectly connected

**Symptom:** `[!!] UART:: write time-out`, then every command including `hw ping` returned
`cannot communicate with the Proxmark3`.

**The misleading part:** the board stayed enumerated in `lsusb`, `dmesg` showed no USB
disconnect, `/dev/ttyACM0` was still there, and no process held the port. USB CDC lives below
the application layer, so **enumeration survives an ARM hang.**

**Cause: not established.** The obvious suspect was the `hf search` that ran just before it.
The log does not support that. `hf search` swept all eleven protocols, found the card, and
returned. The script then advanced and ran `hf 14a info`, which printed its full output. Only
then came `UART:: write time-out` and `failed to set device debug loglevel`.

The better suspect is the magic-capability wakeup probes (`Gen 1a`, `Gen 4 GDM / USCUID`,
which send non-standard raw sequences). They ran twice within a few seconds, once inside
`hf search` and again in `hf 14a info`. That is testable, and untested.

Also worth noting what was never checked: **nobody pressed the button.** The device was
replugged. Given what the next section says, it is not even certain the firmware was hung
rather than stuck in something the button would have cleared.

**Fix:** press the button. If that does not work, unplug and replug. That resets the ARM and
is safe.

**Working rule:** prefer `hf 14a info` and `lf search` because they are faster and more
legible, not because `hf search` is proven harmful. **One data point is not a bug report.**

**Lesson:** `hw ping` is the liveness test. `lsusb` is not.

### `serial port /dev/ttyACM0 is claimed by another process`

**Cause:** an interactive `./pm3` left open in another terminal. Only one process can hold the
port.

**Fix:** `quit` the other session. Find it with `fuser -v /dev/ttyACM0`.

### `hf 14a info` printed nothing at all

**Not a fault.** With no card on the antenna, `infoHF14A()` at `client/src/cmdhf14a.c:2626` logs
"iso14443a card select failed" at DEBUG level and returns, which prints nothing at the default
log level. This was briefly mistaken for a version-mismatch symptom. Place a card, or use
`lf search` if you want an explicit "nothing found".

### Sniff captured nothing, four times running

Four separate causes, each producing an identical, uninformative
`Recorded activity ( 0 bytes )`. You will probably hit them in this order.

**1. Missing `-i`.** The client returned immediately after issuing `hf 14a sniff`, so the
`trace list` on the next line of the script ran against a still-capturing device.

![sniff failing because -i was omitted](proxmark5-screenshots/02-sniff-failure-no-i-flag.png)

`trace list -t 14a` executes straight after the sniff, times out, then
`Recorded activity ( 0 bytes )` and `trace is empty, nothing to save`. Fix: pass `-i`, or run
the sniff as its own invocation and read the trace back separately. The trace lives in device
memory and survives the client exiting.

**2. A timeout on a human-paced step.** Automation closed the terminal after a fixed wait,
before the operator had finished positioning cards. **Never put a timer on a step a person is
pacing.** The client's own session log in `~/.proxmark3/logs/` outlives a killed window and
will often have the result anyway.

**3. Blind antenna placement.** The reader's coil was never located, so the Proxmark was never
in the field. What finally worked: touch a card the reader definitely reads, a contactless
bank card, to different spots until it reacts. Then put the target card exactly there.

**4. Assuming "the reader cannot read this card" means there is nothing to capture.** It does
not. On Android the buzz is *tag dispatch*, which only fires when the OS decides an app can
handle the tag. Underneath, the NFC controller polls continuously whenever the screen is on
and unlocked, and any ISO14443-A card in range answers. The capture that finally worked got
240 frames while the phone showed nothing at all.

### The device stopped answering, but it was only busy

`hw ping` returned `cannot communicate with the Proxmark3`, the board stayed enumerated, and
`dmesg` showed no disconnect. Identical to the wedge above. It was not one. `hf 14a sniff` and
`hf mf sim` both put the ARM in a loop that answers nothing until the button aborts it.

**Press the button before you reach for the USB cable.** A failing `hw ping` means the
firmware is hung *or* busy in a blocking operation, and from the host those look the same. The
button costs nothing and tells you which.
