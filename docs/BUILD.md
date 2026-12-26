# Build and offline reproduction

The source checks, ARM64 compile and final image assembly are separate operations. No command in this guide connects to a phone. Use an ordinary Linux account on a case-sensitive filesystem. Keep firmware, intermediate outputs and private inputs outside the Git repository.

## Reproduce this build from Gate

This shortcut takes the exact prior Gate image as the only binary input. It reuses its compiled components and reads the new menu and media controls from this repository. For this exact input, the packer substitutes `p1otg` for the local workstation identifier in the eng build labels. It validates the public result against the separate property hash. Android release, patch levels and firmware safeguards stay unchanged. It does not compile TWRP. Use Linux, Python 3.9+ and liblz4 1.10.0. Place the input in a private directory outside the checkout. No root, Android SDK, phone or network connection is needed.

```bash
python3 -B tools/reproduce_p1.py \
  --gate "$HOME/p1-local/P1-Gate-vendor_boot.img" \
  --out "$HOME/p1-local/twrp-3.7.1_12-0-RMX3870IN-ritam48-vendor_boot.img"
```

Omit the last option to check the result entirely in memory. The script requires the exact 64 MiB Gate hash, validates the original recovery file list and rejects unplanned changes. It verifies the full OTG checksum before creating a new file. It refuses to overwrite an existing path. The reference hashes are in section 3. These checks establish reproducibility only. See the [limited hardware scope](TESTING.md).

## 1. Choose the operation

| Goal | Required inputs |
| --- | --- |
| Check the public repository | This tree, Python 3.9 or newer, Git, Bash, Dash, awk and standard Linux utilities |
| Reproduce the P1 recovery image | This tree, matching stock `vendor_boot.img`, private runtime ZIP with its reference pair, GNU `readelf` and `liblz4.so.1` version 1.10.0 |
| Compile recovery and libtar | This tree in a matching TWRP checkout, stock `vendor_boot.img`, liblz4, the Android Linux x86-64 toolchain and Android build prerequisites |
| Assemble with locally compiled targets | Same as the reference operation plus the work directory from the ARM64 build. The private runtime can omit its reference pair. |

The [TWRP minimal manifest](https://github.com/minimal-manifest-twrp/platform_manifest_twrp_aosp/tree/twrp-12.1) is the starting point. The original full revision manifest was unavailable for this export. Branches can move. The file hashes in [before.sha256](../config/before.sha256) identify the 13 checked upstream files. Use an existing compatible checkout when available. A clean sync at a later commit may need a reviewed rebase.

## 2. Check the public files

Run from the repository root. This can also be done before moving the tree into Android.

```bash
python3 -B tools/verify.py
```

The checks cover the patch file lists, firmware inventory, XML, shell syntax, storage flags, consent page, ABI declarations and host simulations. Git checkouts also receive a tracked-file scan. The checks do not compile Android.

## 3. Reproduce P1 TWRP without rebuilding Android

Skip this section if you only need the public source. The shell examples use a private directory in your home folder. Adjust these paths to your actual files. Either the matching untouched stock `vendor_boot.img` or the byte-identical `RESTORE-vendor_boot.img` from the reference kit can supply `STOCK`.

```bash
PRIVATE="$HOME/p1-local"
STOCK="$PRIVATE/RESTORE-vendor_boot.img"
RUNTIME="$PRIVATE/RMX3870-P1-PRIVATE-runtime.zip"
python3 -B tools/extract.py --stock "$STOCK" --check
python3 -B tools/repack.py --stock "$STOCK" --runtime "$RUNTIME"
```

The same private runtime used for P1 Gate works for P1 TWRP. The default run works in memory. It selects the original compiled pair, reconstructs the CPIO archive, verifies the entire image and exits. To also save a local copy, repeat the last command with `--out "$PRIVATE/twrp-3.7.1_12-0-RMX3870IN-ritam48-vendor_boot.img"`. The output must be new and outside the repository. No output is written if the complete reference hash differs.

| Reference | SHA-256 |
| --- | --- |
| Stock 67,108,864-byte vendor_boot | `d8cae282d4425621f29b6d3c0d132db17d7bc675ad9e6f1f1e4a7349ef830c9d` |
| P1 TWRP 67,108,864-byte vendor_boot | `dabc8813e5af5f27dd3f0b7d7278307c319764d2535bc2546d3084f25710dec1` |
| P1 Gate 67,108,864-byte vendor_boot | `28415c331312d246e2399491d0fd5f3a883bed4fd1d1a6a4df57eb5161a5e037` |
| ARM64 recovery | `e85dbc7c856605b3977f10561427a0ecdecda12dec256c388f0015e3dbc4702c` |
| ARM64 libtar.so | `2c53b74216363c1a941e1450210ed9cafdc922be4d89fdbf45351af89cc9f9d8` |

### Where the private runtime comes from

The private ZIP contains 3,263 unchanged runtime files, an optional pair of reference ARM64 build outputs and a note. This includes TWRP resources, compiled libraries, vendor services, build properties and the display library. The package can contain local build identifiers. It stays outside the public repository. Original firmware alone cannot supply this runtime.

A developer who already has the exact Gate image can regenerate the ZIP locally. Use a fresh output path.

```bash
python3 -B tools/runtime.py --image "$PRIVATE/P1-Gate-vendor_boot.img" \
  --out "$PRIVATE/runtime-regenerated.zip"
```

Alternatively, pass `--root /path/to/matching/staged/recovery/root` in place of `--image ...`. Each required regular file must match the ramdisk inventory. A generic build directory usually lacks the integrated vendor services. Add `--no-reference` to omit the original compiled pair if you will supply your own via `--artifacts`. Neither method contacts an external server. The repacker never extracts ZIP entries to host paths.

## 4. Prepare a matching checkout for compilation

Skip the initial sync on an existing checkout. See [Android host requirements](https://source.android.com/docs/setup/start/requirements) for build host prerequisites. For a new workspace, the example uses two jobs.

```bash
mkdir -p "$HOME/twrp-p1"
cd "$HOME/twrp-p1"
repo init --depth=1 -u https://github.com/minimal-manifest-twrp/platform_manifest_twrp_aosp.git -b twrp-12.1
repo sync -c -j2
```

Install this repository as `device/realme/RE5C86L1` under the Android root. Do not merge it into a pre-existing tree with conflicting files. Keep an older tree backed up outside the checkout. If starting from an unpacked source ZIP in Downloads, run the following from the checkout root. The subshell stops if the destination exists.

```bash
(
  set -eu
  src="$HOME/Downloads/android_device_realme_RE5C86L1"
  dst="device/realme/RE5C86L1"
  test -f "$src/BoardConfig.mk"
  test ! -e "$dst"
  test ! -L "$dst"
  mkdir -p device/realme
  cp -aT "$src" "$dst"
)
```

Confirm the copy succeeded. For a known working checkout, save its pinned manifest privately with `repo manifest -r -o "$HOME/p1-manifest.xml"` from the Android root. Review remotes and local paths before sharing a manifest.

## 5. Build the two ARM64 targets

Start from the checkout root. Set `STOCK` and `RUNTIME` as in section 3 if opening another shell. No other build may use the same checkout during this step.

```bash
cd device/realme/RE5C86L1
python3 -B tools/build.py
python3 -B tools/extract.py --stock "$STOCK"
python3 -B tests/test_storage.py
python3 -B tools/build.py --build
```

Run one line at a time. Stop at the first failure. The storage test also requires a host C++17 compiler named `g++`. `tools/build.py` without `--build` only checks source compatibility. The extractor fills 327 Git-ignored files and refuses to overwrite differing files. Run it before compilation.

The helper generates the verification client with the checkout's AIDL compiler, saves the affected sources, temporarily applies the changes and invokes `lunch twrp_RE5C86L1-eng` and `m -j2 recovery libtar`. It uses the established `ALLOW_MISSING_DEPENDENCIES=true` configuration. The final dependency checks remain essential. Avoid applying the patches by hand before running the helper.

The build writes to Android's `out/` directory and a private `p1-build-*` directory **beside the checkout**. Use the exact printed path. It contains `recovery`, `libtar.so`, source backups, generated interfaces, the log and a report. The helper restores the temporarily patched sources and checks the result. If a crash or power loss interrupts it, compare the saved originals against your working files before any new build. Keep local edits and review any leftover `system/vold/P1OwnerAidl` directory.

## 6. Package a fresh build

Run from the device directory. Replace the example work path with the path printed in section 5.

```bash
WORK="/path/to/p1-build-xxxxxxxx"
python3 -B tools/repack.py --stock "$STOCK" --runtime "$RUNTIME" \
  --artifacts "$WORK" --out "$WORK/P1-local-vendor_boot.img"
```

The helper requires both new binaries, checks AArch64 imports and validates the rebuilt ramdisk. The local output may differ from the historical reference. Its local checksum provides no OEM signature. A successful pack does not demonstrate bootability or decryption. The generic Android `vendorbootimage` target omits parts of this integration. Keep its output separate.

## Common failures

| Message or symptom | Action |
| --- | --- |
| Checkout missing | Mount the disk holding the checkout and confirm the path ends in `device/realme/RE5C86L1`. |
| Different source revision or link patch mismatch | Inspect the affected upstream file and its history. Rebase the change and review the new output before updating any hash. |
| Unexpected stock size or hash | Check the firmware region and build. Use the complete original partition image, without truncation or custom recovery changes. |
| Private runtime differs | Locate the matching staged runtime or donor. A stock ramdisk lacks the required TWRP files. |
| Stale ARM64 output or missing KeyMint symbols | Inspect both targets, generated headers and `build.log`. Keep the two outputs from the same build together. |
| Wrong LZ4 version | The historical compressor was liblz4 1.10.0. Use an isolated host with that version for byte reproduction. |
