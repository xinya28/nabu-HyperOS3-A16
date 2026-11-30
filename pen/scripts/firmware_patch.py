#!/usr/bin/env python3
"""Firmware repair specs and CRC helpers for the Novatek NT36523 pen fix.

The repair replaces three NDS32 instructions in the pen-report formatter:

    movi55 r0, 0            ; the formatter zeroed the button field
    sbi    r0, [r6+0x4c]    ; r6 = report buffer, +0x4c = button byte
    lbi    r0, [r2+0x41]    ; r2 = pen object, +0x41 = battery id

with

    lhi    r0, [r2+0x40]    ; low byte = decoded buttons, high byte = battery id
    sbi    r0, [r6+0x4c]
    srli45 r0, 8            ; restore the battery value the next branch expects

Both sequences are ten bytes, so nothing shifts.  The edit invalidates the
cascade-header CRCs, which this module recomputes (CRC-32/MPEG-2, init
0xffffffff, no reflection, no final xor).

Two builds of the same formatter are known:

  * novatek_nt36523_k82_fw01.bin      fw_ver 0x19  (what josb25 validated)
  * novatek_nt36523_k82_fw01_pen.bin  fw_ver 0x35  (what nabu actually runs)
"""

import hashlib
import struct

SIZE = 196608
OLD = bytes.fromhex("84001003004c00010041")
NEW = bytes.fromhex("020100201003004c9208")
ILM_OFFSET = 0x200
HEADER_BASES = (0, 0x100)


def crc32_mpeg2(data):
    crc = 0xFFFFFFFF
    for byte in data:
        crc ^= byte << 24
        for _ in range(8):
            crc = ((crc << 1) ^ (0x04C11DB7 if crc & 0x80000000 else 0)) & 0xFFFFFFFF
    return crc


def sha256(data):
    return hashlib.sha256(data).hexdigest()


SPECS = {
    # deployed image: the driver requests this name at every boot
    "8b845514621ebfd95759a0919f3aa3d825314abb478a7cad1c3fb4c6872b70b5": {
        "name": "novatek_nt36523_k82_fw01_pen.bin",
        "fw_ver": 0x35,
        "start": 0x15B70,
        "output_sha256": "e2e6b55d0ea64b08e428beabdb4beebc78add91a9765328f159b699b0f5bfdf8",
        "deployed": True,
        "validated_on_device": False,
    },
    # non-pen main firmware; same code, same patch, but nabu never flashes it
    "d66d15f3dff35292e42e0d301bf53a7fcea6b6fc1b93bca90bb66d765bcfba9b": {
        "name": "novatek_nt36523_k82_fw01.bin",
        "fw_ver": 0x19,
        "start": 0x15924,
        "output_sha256": "851066943c2c0a77a53efb9b9892563c1c3f2a9ab24c8bb0bad5b561a53624d8",
        "deployed": False,
        "validated_on_device": True,
        "note": "identical to josb25's input; patch reproduces their published output",
    },
}


class FirmwareError(Exception):
    pass


def header_report(blob):
    """Validate every cascade header and section CRC; return a summary list."""
    if not (blob[0x20] & 2):
        raise FirmwareError("not a cascade-layout firmware")
    out = []
    for base in HEADER_BASES:
        header_crc, = struct.unpack_from("<I", blob, base + 0xFC)
        if crc32_mpeg2(blob[base:base + 0xFC]) != header_crc:
            raise FirmwareError("header CRC mismatch at 0x%03X" % base)
        entry = {"base": "0x%03X" % base, "header_crc": "%08x" % header_crc,
                 "sections": []}
        for index in range(2):
            offset, _, size = struct.unpack_from("<III", blob, base + index * 12)
            crc, = struct.unpack_from("<I", blob, base + 0x18 + index * 4)
            if offset + size + 1 > len(blob):
                raise FirmwareError("section outside firmware")
            if crc32_mpeg2(blob[offset:offset + size + 1]) != crc:
                raise FirmwareError("section CRC mismatch at 0x%03X[%d]" % (base, index))
            entry["sections"].append({"offset": "0x%X" % offset, "size": size,
                                      "crc": "%08x" % crc})
        out.append(entry)
    return out


def patch_blob(blob, spec):
    """Return (patched_blob, manifest). Raises FirmwareError on any surprise."""
    original = bytes(blob)
    blob = bytearray(original)
    if len(blob) != SIZE:
        raise FirmwareError("size %d, expected %d" % (len(blob), SIZE))
    fingerprint = sha256(original)
    if fingerprint not in SPECS:
        raise FirmwareError("unsupported firmware sha256 %s" % fingerprint)
    if fingerprint != _fingerprint_of(spec):
        raise FirmwareError("spec/firmware mismatch")

    before = header_report(blob)
    start = spec["start"]
    if bytes(blob[start:start + len(OLD)]) != OLD:
        raise FirmwareError("instruction window at 0x%05X does not match" % start)

    offset, _, size = struct.unpack_from("<III", blob, 0)
    if offset != ILM_OFFSET:
        raise FirmwareError("unexpected ILM offset 0x%X" % offset)

    blob[start:start + len(NEW)] = NEW
    ilm_crc = crc32_mpeg2(blob[offset:offset + size + 1])
    for base in HEADER_BASES:
        struct.pack_into("<I", blob, base + 0x18, ilm_crc)
        struct.pack_into("<I", blob, base + 0xFC, crc32_mpeg2(blob[base:base + 0xFC]))

    after = header_report(blob)
    result = sha256(bytes(blob))
    if result != spec["output_sha256"]:
        raise FirmwareError("patched hash %s != expected %s" % (result, spec["output_sha256"]))

    changed = [i for i, (a, b) in enumerate(zip(original, blob)) if a != b]
    manifest = {
        "firmware": spec["name"],
        "fw_ver": "0x%02X" % spec["fw_ver"],
        "input_sha256": fingerprint,
        "output_sha256": result,
        "instruction_offset": "0x%05X" % start,
        "old_instructions": OLD.hex(),
        "new_instructions": NEW.hex(),
        "changed_byte_offsets": ["0x%05X" % i for i in changed],
        "changed_byte_count": len(changed),
        "headers_before": before,
        "headers_after": after,
    }
    return bytes(blob), manifest


def _fingerprint_of(spec):
    for fp, candidate in SPECS.items():
        if candidate is spec:
            return fp
    raise FirmwareError("spec not registered")
