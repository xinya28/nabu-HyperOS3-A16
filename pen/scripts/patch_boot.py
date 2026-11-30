#!/usr/bin/env python3
"""Patch the built-in Novatek firmware inside a nabu boot image.

The kernel links its Novatek firmware blobs into the image and firmware_class
checks that built-in table before /vendor/firmware, so an overlay cannot replace
them.  This tool edits the blob itself, which the touch driver then flashes into
the controller on the next boot.

By default only the firmware the driver actually requests
(novatek_nt36523_k82_fw01_pen.bin) is patched.  Pass --all to patch every known
build present in the image.

Usage:
    python3 patch_boot.py --input boot.img --output boot-pen.img [--all] [--manifest m.json]
    python3 patch_boot.py --input Image --raw --output Image.patched
"""

import argparse
import gzip
import hashlib
import json
import struct
import sys

import firmware_patch as fw

PROBE_HEADER = bytes.fromhex("0002000000000000")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def split_boot(data):
    if data[:8] != b"ANDROID!":
        return None, None
    version = struct.unpack("<I", data[40:44])[0]
    kernel_size = struct.unpack("<I", data[8:12])[0]
    offset = 4096 if version >= 3 else struct.unpack("<I", data[36:40])[0]
    return data[offset:offset + kernel_size], offset


def decompress(payload):
    if payload[:2] == b"\x1f\x8b":
        return gzip.decompress(payload), "gzip"
    if payload[:4] == b"\x04\x22\x4d\x18":
        try:
            import lz4.frame  # type: ignore
        except ImportError:
            sys.exit("kernel is lz4-compressed; install python-lz4 or pass a raw Image")
        return lz4.frame.decompress(payload), "lz4"
    return payload, "none"


def candidates(buf):
    """Yield offsets of plausible Novatek 196608-byte firmware blobs."""
    pos = 0
    while True:
        pos = buf.find(PROBE_HEADER, pos)
        if pos < 0:
            return
        if pos % 8 == 0 and pos + fw.SIZE <= len(buf):
            head = buf[pos:pos + 32]
            if head[12:16] == b"\x00\x20\x02\x00" and head[16:20] == b"\x00\x00\x02\x00":
                yield pos
        pos += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--raw", action="store_true", help="input is a raw kernel Image")
    ap.add_argument("--all", action="store_true", help="patch every known build found")
    ap.add_argument("--manifest")
    args = ap.parse_args()

    data = bytearray(open(args.input, "rb").read())
    if args.raw:
        payload, payload_off = bytes(data), 0
    else:
        payload, payload_off = split_boot(bytes(data))
        if payload is None:
            sys.exit("not an Android boot image (use --raw for a kernel Image)")
    payload, compression = decompress(payload)
    if compression not in ("none",):
        sys.exit("kernel payload is %s-compressed; this tool only edits a raw Image"
                 % compression)

    found = []
    for off in candidates(payload):
        digest = sha256(payload[off:off + fw.SIZE])
        spec = fw.SPECS.get(digest)
        found.append((off, digest, spec))

    if not found:
        sys.exit("no Novatek NT36523 firmware found in %s" % args.input)

    known = [(o, s) for o, d, s in found if s]
    if not known:
        sys.exit("found %d Novatek blobs but none match a supported build:\n  %s"
                 % (len(found), "\n  ".join("0x%08X %s" % (o, d) for o, d, _ in found)))

    targets = known if args.all else [(o, s) for o, s in known if s["deployed"]]
    if not targets:
        sys.exit("the deployable build (%s) is not present in this image"
                 % [v["name"] for v in fw.SPECS.values() if v["deployed"]][0])

    original = bytes(data)
    reports = []
    for off, spec in targets:
        patched, manifest = fw.patch_blob(payload[off:off + fw.SIZE], spec)
        data[payload_off + off:payload_off + off + fw.SIZE] = patched
        manifest["image_offset"] = "0x%X" % (payload_off + off)
        reports.append(manifest)
        print("patched %-38s fw_ver 0x%02X at image offset 0x%08X"
              % (spec["name"], spec["fw_ver"], payload_off + off))
        print("        blob %s -> %s" % (manifest["input_sha256"][:16],
                                         manifest["output_sha256"][:16]))

    skipped = [(o, d) for o, d, s in found if s and (o, s) not in targets]
    for off, digest in skipped:
        print("skipped blob at 0x%08X (%s...) — not the deployable build" % (off, digest[:16]))

    changed = [i for i, (a, b) in enumerate(zip(original, data)) if a != b]
    expected = sum(m["changed_byte_count"] for m in reports)
    if len(changed) != expected:
        sys.exit("unexpected: %d bytes differ, expected %d" % (len(changed), expected))
    for i in changed:
        if not any(payload_off + off <= i < payload_off + off + fw.SIZE for off, _ in targets):
            sys.exit("byte 0x%X changed outside the patched firmware" % i)

    open(args.output, "wb").write(data)
    print("wrote %s" % args.output)
    print("total changed bytes: %d (all inside the patched firmware)" % len(changed))
    print("output sha256: %s" % sha256(bytes(data)))

    if args.manifest:
        doc = {
            "input": {"path": args.input, "sha256": sha256(original)},
            "output": {"path": args.output, "sha256": sha256(bytes(data))},
            "kernel_payload_offset": "0x%X" % payload_off,
            "firmwares": reports,
            "total_changed_bytes": len(changed),
        }
        open(args.manifest, "w", encoding="utf-8").write(json.dumps(doc, indent=2) + "\n")


if __name__ == "__main__":
    try:
        main()
    except fw.FirmwareError as error:
        sys.exit("refusing: %s" % error)
