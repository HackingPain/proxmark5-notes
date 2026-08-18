# Changelog

Provenance for the two documents. Kept separate from them so the documents themselves read
as reference material rather than as a running commentary on their own drafts.

---

## 2026-08-17

### Verification pass

Every external claim in both documents was re-checked against a primary source: the client
source at the pinned commit `6df95a2dc`, the GitHub API for repo, PR and issue state, the
Debian and Kali package trackers, proxmark5.com, and the vendor's BWM repository. Every
device-specific number was re-checked against `logs/`, `captures/` and the screenshots.

Confirmed correct:

| Claim | Checked against |
|---|---|
| Base commit `6df95a2dc` = 2025-10-30, "ident a payment card" | GitHub API |
| Mainline has exactly 4 platforms, all Xilinx, no PM5 | `common_arm/Makefile.hal` @ master |
| PR branch defines `PM5` / `-DCHIP_AT32F435_37`, with the i2c TODO | `xianglin1998:proxmark5` |
| `BigBuf.c:81` is the `_stack_start - __bss_end__` sizing line | source @ pinned commit |
| `comms.c:899` is the `bt:` check, and `bt:` is RFCOMM | source @ pinned commit |
| `hf search` sweeps exactly 11 protocols, in the order listed | `cmdhf.c`, CryptoRF is commented out |
| `hf 14a info` silent with no card: DEBUG-level log at `cmdhf14a.c:2626` | source @ pinned commit |
| `libnewlib-dev` absent from Debian testing/sid, present up to trixie | packages.debian.org |
| udev rule sets `ID_MM_DEVICE_IGNORE=1` and `SYMLINK+="pm3-%n"` for `9ac4:4b8f` | `driver/77-pm3-usb-device-blacklist-dialout.rules` |
| Every command and flag used in either document | CLI parser definitions @ pinned commit |
| proxmark5.com specs: AT32F435 288 MHz, GOWIN, LF 125-500 kHz, HF 13.56 MHz, UHF 860-960 MHz, dual USB-C, CEP+XT30 | proxmark5.com |
| Campaign: $1,036,645 from 3,036 backers, launched 12 May 2026 | Indiegogo updates, proxmark.com |
| 6 ECP1 frames, 1 MAGSAFE WUPA, the 7-frame discovery block, the `WRITEBLOCK(170)` misannotation | `logs/pm3-session.log` |
| T5577 figures `000880E8` -> `00148040` -> `000880E0`, blocks `FFEFB4DD`/`FBDF0062` | log + `captures/*.json` |
| Autopwn: 32/32 keys, all `D`, "execution time: 2 seconds" | `logs/pm3-session.log` |

### Corrections

Eight claims did not survive. The last two were the most consequential, because neither was
a misquoted external fact. Both were our own reasoning, contradicted by primary sources that
had not been read closely enough.

| Was | Now |
|---|---|
| "No TCP or Wi-Fi transport in the client at all" | The client has `tcp:`, `udp:`, `bt:` and `socket:` |
| BWM repo "documents physical installation only" | `DEV.md` is a full 1800-line firmware manual |
| Sniff capture "252 frames" | 240 frames, 184 reader + 56 tag, counted from the log |
| PR #3449 "122 commits" | 131 commits, still an open draft |
| #3460 described as ongoing | Closed 2026-08-13; the author confirmed mainline lacks PM5 support |
| "Kali ships v4.18994, two years stale" | Kali moved to `4.21611-0kali1`, which mismatches the other way |
| ProxSpace `runme64.ps1` | It ships `runme64.bat`. No `.ps1` exists |
| ESP32-C2 "ES8684" | ESP8684. The vendor README has the typo |
| `Contradicting measures` "correctly detects a mismatch" | A PM3-calibrated VDD constant misfiring on non-PM3 hardware |
| "`hf search` hangs the firmware" | **Withdrawn.** The log shows `hf search` completing and returning. The wedge began during the following `hf 14a info`. n = 1, cause unestablished, and nobody pressed the button before replugging |
| "Never flash this device, overwriting is permanent, no way to recover" | **Withdrawn.** Mainline must not be flashed, but the PM5 branch is flashed routinely and the vendor documents J-Link-free ISP recovery. The real cost is losing this unit's unreproducible shipped image |

Smaller fixes: the macOS Homebrew block now matches upstream's actual commands and carries a
PM5 warning; the real `hw tune` thresholds are documented; the `hw tune` peak-frequency drift
is explained as a divisor-grid artifact rather than presented as a fixed number.

### Share-safe pass

Reviewed before handing the archive to anyone else.

- A note about one person's real access credential was removed from `memory/`. The generic
  version of that hazard, which is the useful part, stays in section 6 of the guide with no
  reference to whose badge it is.
- `logs/pm3-session.log` was scrubbed again. The first pass removed the credential values.
  This one removed the surrounding narrative and the credential type, so the log no longer
  indicates what kind of card it was.
- The device's SPI flash UID was withheld. It is a per-device serial that also appears in the
  USB descriptor.
- Session UUIDs were stripped from tool paths in the log and painted out of the two
  screenshots that showed them.
- `LICENSE` added: CC BY 4.0 for documentation, MIT for `tools/`.

Deliberately kept: the `nemo` username and `nb-01` hostname, both burner aliases, the
test-card UIDs, and every technical finding.

### Tooling

- `tools/hf-search-stability-test.sh` added. Four interleaved arms, many trials each,
  distinguishes hung from busy by trying the button before any replug. Syntax-checked, never
  run, needs the hardware.
- `tools/mkhtml.py` added. Generates both HTML documents from the markdown so the two formats
  cannot drift. Verified by a sentence-level diff: runbook 229 chunks, guide 383 chunks, zero
  missing.

### Still open

PR #3449 has not merged. Re-check it, and re-check whether any release adds PM5 ARM-side
support for the BWM.

---

## 2026-08-16

First setup and verification session. LF, HF, sniffing and emulation all brought up and
confirmed on real hardware. Both documents written from that session.
