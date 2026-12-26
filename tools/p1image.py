#!/usr/bin/env python3
"""Offline image utilities for the RMX3870IN reference hardware."""
import ctypes
import hashlib
import stat
import struct

EXEPATH = "system/bin/recovery"
SUMS = "ramdisk-files.sha256sum"
LIST = "ramdisk-files.txt"
BLOCK = 8 * 1024 * 1024
LABEL = b"RMX3870 TWRP 3.7.1_12-0 SD and Data preview"
PART = 67108864
PAGE = 4096
STOCK = "d8cae282d4425621f29b6d3c0d132db17d7bc675ad9e6f1f1e4a7349ef830c9d"
PLATFORM = "ebb1b415436d3a271cb682afe577849e0d2a96323e4b0d3f987a632d6d7fa1f4"
DTB = "6143775c158f020bdcfe7b763c471c7d9ec446cc5bc34c827b3d21456e2444d8"
CMD = b"bootopt=64S3,32N2,64N2 buildvariant=user"


def need(cond, why):
    if not cond:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def align(n, multiple=PAGE):
    return n + (-n % multiple)


def padded(data, multiple=PAGE):
    return data + bytes(-len(data) % multiple)


def get(path, size, expected):
    need(path.is_file() and path.stat().st_size == size, f"Missing or wrong file size for {path}")
    raw = path.read_bytes()
    need(len(raw) == size and sha(raw) == expected, f"Unexpected SHA-256 for {path}")
    return raw


def parse(raw):
    magic, ver, page, k, r, n, cmd, t, board, hs, ds, addr, ts, count, step, cs = (
        struct.unpack_from("<8s5I2048sI16sIIQ4I", raw)
    )
    need((magic, ver, page, hs) == (b"VNDRBOOT", 4, PAGE, 2128), "Wrong header")
    need((k, r, t, addr) == (0x40080000, 0x51100000, 0x47C80000, 0x47C80000), "Load addresses")
    need(
        (ds, ts, count, step, cs) == (228611, 216, 2, 108, 0) and not any(board),
        "Unexpected layout",
    )
    d = PAGE + align(n)
    tab = d + align(ds)
    end = tab + align(ts)
    need(end <= len(raw), "Image ends inside vendor boot payload")
    dtb, table = raw[d : d + ds], raw[tab : tab + ts]
    need(sha(dtb) == DTB, "Unexpected device tree blob")
    parts = []
    pos = 0
    for idx, label in enumerate((b"", b"recovery")):
        size, off, kind, name, *ids = struct.unpack_from("<III32s16I", table, idx * step)
        need(0 < size <= n - off and off == pos, "Unexpected ramdisk boundaries")
        need(
            kind == idx + 1 and name.rstrip(b"\x00") == label and not any(ids),
            "Unexpected fragment",
        )
        fragment = raw[PAGE + off : PAGE + off + size]
        need(fragment[:4] == bytes.fromhex("02214c18"), "Unexpected ramdisk compression")
        parts.append(fragment)
        pos += size
    need(n == pos, "Ramdisk size differs from table")
    return dict(
        head=raw[:hs],
        cmd=cmd.rstrip(b"\0"),
        dtb=dtb,
        table=table,
        end=end,
        platform=parts[0],
        recovery=parts[1],
    )


def record(tag, fields):
    fields = padded(fields, 8)
    return struct.pack(">QQ", tag, len(fields)) + fields


def add_local_checksum(payload, salt, fingerprint, label):
    """Build a new AVB 1.0 hash footer. The source uses an unsigned local
    descriptor with algorithm NONE and zero flags. This is a checksum only.
    No OEM signature is generated and no external verification policy changes.
    """
    size = len(payload)
    need(size % PAGE == 0 and size + 2 * PAGE <= PART, "Size is outside this partition layout")
    name = b"vendor_boot"
    h = hashlib.sha256(salt)
    h.update(payload)
    digest = h.digest()
    key = b"com.android.build.vendor_boot.fingerprint"
    hdesc = record(
        2,
        struct.pack(">Q32s4I60x", size, b"sha256", len(name), len(salt), len(digest), 0)
        + name
        + salt
        + digest,
    )
    prop = record(
        0, struct.pack(">QQ", len(key), len(fingerprint)) + key + b"\0" + fingerprint + b"\0"
    )
    records = hdesc + prop
    length = len(records)
    aux = padded(records, 64)
    header = struct.pack(
        ">4sIIQQI11QII48s80x",
        b"AVB0",
        1,
        0,
        0,
        len(aux),
        0,
        0,
        0,
        0,
        0,
        length,
        0,
        length,
        0,
        0,
        length,
        0,
        0,
        0,
        label,
    )
    local = header + aux
    foot = struct.pack(">4sIIQQQ28x", b"AVBf", 1, 0, size, size, len(local))
    need(len(header) == 256 and len(local) == 640, "Unexpected local metadata size")
    return b"".join([payload, local, bytes(PART - size - len(local) - len(foot)), foot])


def check_footer(raw, size):
    need(len(raw) == PART, "Expected a 64 MiB partition image")
    footer = struct.unpack_from(">4sIIQQQ", raw, PART - 64)
    need(footer == (b"AVBf", 1, 0, size, size, 640), "Footer mismatch")
    head = raw[size : size + 256]
    need(
        struct.unpack_from(">4sIIQQI", head) == (b"AVB0", 1, 0, 0, 384, 0),
        "Expected an unsigned local checksum header",
    )
    need(not any(head[32:64]) and not any(head[112:128]), "Unexpected signature or flags")
    off = size + 256
    tag, rest, covered, algo, nl, sl, dl, flags = struct.unpack_from(">QQQ32s4I", raw, off)
    need(
        (tag, rest, covered, algo.rstrip(b"\0"), nl, sl, dl, flags)
        == (2, 176, size, b"sha256", 11, 16, 32, 0),
        "Unexpected hash descriptor",
    )
    p = off + 132
    need(raw[p : p + nl] == b"vendor_boot", "Unexpected local partition name")
    p += nl
    h = hashlib.sha256(raw[p : p + sl])
    h.update(memoryview(raw)[:covered])
    need(h.digest() == raw[p + sl : p + sl + dl], "Local payload checksum mismatch")
    return h.hexdigest()


class Codec:
    """Decode and encode Android legacy LZ4 (8 MiB independent blocks)."""

    def __init__(self):
        lib = ctypes.CDLL("liblz4.so.1")
        common = [ctypes.c_char_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
        self.dec = lib.LZ4_decompress_safe
        self.dec.argtypes = common
        self.dec.restype = ctypes.c_int
        self.enc = lib.LZ4_compress_HC
        self.enc.argtypes = common + [ctypes.c_int]
        self.enc.restype = ctypes.c_int
        self.limit = lib.LZ4_compressBound(BLOCK)
        self.buf = ctypes.create_string_buffer(self.limit)
        lib.LZ4_versionString.restype = ctypes.c_char_p
        self.version = lib.LZ4_versionString().decode()

    def unpack(self, raw):
        need(raw[:4] == bytes.fromhex("02214c18"), "Unexpected LZ4 header")
        parts, pos = [], 4
        while pos < len(raw):
            (n,) = struct.unpack_from("<I", raw, pos)
            pos += 4
            need(
                0 < n <= self.limit and pos + n <= len(raw) and len(parts) < 19,
                "Invalid compressed block",
            )
            k = self.dec(raw[pos : pos + n], self.buf, n, BLOCK)
            need(0 < k <= BLOCK and (k == BLOCK or pos + n == len(raw)), "Invalid block contents")
            parts.append(self.buf[:k])
            pos += n
        return b"".join(parts)

    def pack(self, data):
        result = bytearray.fromhex("02214c18")
        for pos in range(0, len(data), BLOCK):
            block = data[pos : pos + BLOCK]
            n = self.enc(block, self.buf, len(block), self.limit, 12)
            need(0 < n <= self.limit, "LZ4 compression failed")
            result.extend(struct.pack("<I", n))
            result.extend(self.buf[:n])
        return bytes(result)


def index_cpio(data, total=3731):
    """Parse the known newc archive without extracting paths to disk."""
    pos, index = 0, {}
    while pos < len(data):
        h = data[pos : pos + 110]
        need(len(h) == 110 and h[:6] == b"070701", "Bad newc header")
        mode, links, size, namesz = (int(h[6 + 8 * i : 14 + 8 * i], 16) for i in (1, 4, 6, 11))
        field = data[pos + 110 : pos + 110 + namesz]
        need(0 < namesz <= 4096 and len(field) == namesz and field[-1] == 0, "Invalid cpio name")
        name = field[:-1].decode()
        start = align(pos + 110 + namesz, 4)
        end = align(start + size, 4)
        need(
            end <= len(data) and name not in index and len(index) <= total,
            "CPIO size or duplicate name",
        )
        if name == "TRAILER!!!":
            need(size == 0 and len(index) == total and not any(data[end:]), "Bad cpio end")
            return index, end
        if name in (EXEPATH, SUMS):
            need(stat.S_ISREG(mode) and links == 1, "Unexpected recovery entry type")
        index[name] = (pos, start, start + size, end, mode)
        pos = end
    raise ValueError("No cpio trailer")


def content(data, index, name):
    need(name in index, "Missing entry " + name)
    _, a, b, _, _ = index[name]
    return data[a:b]


def check_list(data, idx, expected, count=3398):
    lines = content(data, idx, SUMS).splitlines()
    need(len(lines) == count, "Unexpected recovery manifest length")
    seen = set()
    view = memoryview(data)
    for line in lines:
        need(line[64:68] == b"  ./", "Recovery manifest line format")
        name = line[68:].decode()
        need(name in idx and name not in seen, "Unexpected manifest entry " + name)
        seen.add(name)
        _, a, b, _, mode = idx[name]
        need(
            stat.S_ISREG(mode) and sha(view[a:b]) == line[:64].decode(), "Hash mismatch in " + name
        )
    need(
        EXEPATH in seen and sha(content(data, idx, EXEPATH)) == expected,
        "Unexpected recovery executable",
    )


def repack(a, codec, updated, log, fingerprint):
    recovery = codec.pack(updated)
    need(codec.unpack(recovery) == updated, "LZ4 round trip failed")
    packed = a["platform"] + recovery
    head, table = bytearray(a["head"]), bytearray(a["table"])
    struct.pack_into("<I", head, 24, len(packed))
    struct.pack_into("<I", table, 108, len(recovery))
    body = b"".join([padded(bytes(head)), padded(packed), padded(a["dtb"]), padded(bytes(table))])
    salt = hashlib.sha256(LABEL + bytes.fromhex(sha(body))).digest()[:16]
    result = add_local_checksum(body, salt, fingerprint, LABEL)
    c = parse(result)
    need(
        c["end"] == len(body) and c["recovery"] == recovery and len(result) == PART,
        "Wrong output layout",
    )
    need(
        c["cmd"] == a["cmd"] and c["platform"] == a["platform"] and c["dtb"] == a["dtb"],
        "Stock components changed",
    )
    for field, off in [("head", 24), ("table", 108)]:
        x, y = a[field], c[field]
        need(x[:off] == y[:off] and x[off + 4 :] == y[off + 4 :], "Changed " + field)
    check_footer(result, c["end"])
    log("Stock PLATFORM ramdisk, DTB, addresses and boot arguments match exactly.")
    log(
        "Unsigned local AVB checksum verified. No OEM signature. Used "
        + str(c["end"])
        + " bytes before footer area."
    )
    log("64 MiB candidate SHA-256  " + sha(result))
    return result


PROP = "prop.default"

FIELDS = {
    "ro.build.version.release": "15",
    "ro.build.version.security_patch": "2025-10-01",
    "ro.vendor.build.security_patch": "2025-10-01",
    "ro.board.api_level": "30",
}
SOURCES = {
    PROP: "acc69dc24f8f36ff33db349dfe9a2589a385a326fe82c616c21af15768290c84",
    "vendor/build.prop": "e4d7722c3b5f401474e856ec23b9e12b5708a93b3b28d5db909f4f2ce5666b6a",
    "system/build.prop": "fa9930a9af2f8e00dc12d07e5d9f9efd26b08cb2a7b266c9d5ac9c12c9dee330",
}


def values(blob, name):
    return [s.split("=", 1)[1] for s in blob.decode().splitlines() if s.startswith(name + "=")]


def verified_os(stock, codec):
    body = codec.unpack(stock["recovery"])
    idx, _ = index_cpio(body, 761)
    files = {k: content(body, idx, k) for k in SOURCES}
    need(all(sha(v) == SOURCES[k] for k, v in files.items()), "Stock recovery properties changed")
    chosen = {}
    for k, val in FIELDS.items():
        src = "system/build.prop" if k.startswith("ro.build.") else "vendor/build.prop"
        actual = values(files[src], k)
        need(actual == [val] and actual == values(files[PROP], k), "Inconsistent stock field " + k)
        chosen[k] = actual[0]
    return chosen
