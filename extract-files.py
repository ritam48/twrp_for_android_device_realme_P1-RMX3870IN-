#!/usr/bin/env python3
"""Extract only the RMX3870IN recovery build inputs from stock vendor_boot v4."""
import argparse
import ctypes as ct
import hashlib
from pathlib import Path
import stat
import struct
import tempfile

ROOT = Path(__file__).resolve().parent
STOCK = "d8cae282d4425621f29b6d3c0d132db17d7bc675ad9e6f1f1e4a7349ef830c9d"
BLOCK = 8 * 1024 * 1024


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unpack(blob):
    """Read the stock Android legacy LZ4 stream."""
    require(blob.startswith(bytes.fromhex("02214c18")), "Expected legacy LZ4")
    decode = ct.CDLL("liblz4.so.1").LZ4_decompress_safe
    decode.argtypes = [ct.c_char_p, ct.c_void_p, ct.c_int, ct.c_int]
    decode.restype = ct.c_int
    buf = ct.create_string_buffer(BLOCK)
    data = bytearray()
    pos = 4
    while pos < len(blob):
        size, = struct.unpack_from("<I", blob, pos)
        pos += 4
        require(0 < size <= len(blob) - pos, "Invalid LZ4 block")
        n = decode(blob[pos:pos+size], buf, size, BLOCK)
        require(0 < n <= BLOCK, "Cannot decompress ramdisk")
        data.extend(buf[:n])
        pos += size
    return data


def regular_files(data):
    """Index regular files only. No archive path is unpacked directly."""
    pos = 0
    while True:
        h = data[pos:pos+110]
        require(len(h) == 110 and h[:6] == b"070701", "Expected newc archive")
        mode, size, namesz = (int(h[i:i+8], 16) for i in (14, 54, 94))
        pos += 110
        name = data[pos:pos+namesz-1].decode()
        if name == "TRAILER!!!":
            return
        pos = (pos + namesz + 3) & ~3
        require(pos + size <= len(data), "Truncated cpio entry")
        if stat.S_ISREG(mode):
            yield name, data[pos:pos+size]
        pos = (pos + size + 3) & ~3


def extract(path):
    require(path.is_file() and path.stat().st_size == 67108864, "Expected a 64 MiB stock image")
    raw = path.read_bytes()
    require(digest(raw) == STOCK, "Wrong image. Expected RMX3870IN U.R4T2.20a2fcf_14a36")
    expected = {}
    for line in (ROOT / "proprietary-files.txt").read_text().splitlines():
        if line and not line.startswith("#"):
            sha, name = line.split("  ", 1)
            require(name.startswith("prebuilt/") and name not in expected, "Invalid inventory")
            expected[name] = sha
    require(len(expected) == 327, "Incomplete stock inventory")

    # The pinned header has one header page followed by ramdisk, DTB and table.
    page, = struct.unpack_from("<I", raw, 12)
    size, = struct.unpack_from("<I", raw, 24)
    dtb_size, = struct.unpack_from("<I", raw, 2100)
    dtb = page + (size + page - 1) // page * page
    table = dtb + (dtb_size + page - 1) // page * page
    files = {"prebuilt/dtb/vendor_boot.dtb": raw[dtb:dtb+dtb_size]}
    for index, fragment in enumerate(("platform", "recovery")):
        length, offset, kind = struct.unpack_from("<III", raw, table + index * 108)
        require(kind == index + 1 and offset + length <= size, "Wrong vendor ramdisk table")
        start = page + offset
        for name, data in regular_files(unpack(raw[start:start+length])):
            item = f"prebuilt/{fragment}/{name}"
            if item in expected:
                require(".." not in Path(item).parts and item not in files, "Unsafe entry")
                files[item] = data
    require(files.keys() == expected.keys(), "Missing stock input")
    for name, data in files.items():
        require(digest(data) == expected[name], "Checksum mismatch for " + name)

    # Stage all files before installing them. Never replace an existing prebuilt tree.
    dest = ROOT / "prebuilt"
    require(not dest.exists() and not dest.is_symlink(), "Move the existing prebuilt directory first")
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        for name, data in files.items():
            out = Path(temp) / name
            out.parent.mkdir(parents=True, exist_ok=True)
            with out.open("xb") as stream:
                stream.write(data)
        (Path(temp) / "prebuilt").rename(dest)
    print(f"Verified and extracted {len(files)} firmware inputs.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vendor_boot", type=Path, help="Original Android 15 vendor_boot.img")
    try:
        extract(parser.parse_args().vendor_boot.expanduser())
    except (ValueError, OSError, struct.error) as error:
        raise SystemExit("Stopped: " + str(error))
