#!/usr/bin/env python3
"""Apply the pen side-button repair to a decoded Novatek NT36523 firmware blob.

Usage:
    python3 patch_firmware.py --input fw.bin --output fw.patched.bin [--manifest m.json]

The input must be one of the builds listed in firmware_patch.SPECS; anything else
is refused instead of patched on a guess.
"""

import argparse
import json
import sys

import firmware_patch as fw


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="196608-byte firmware blob")
    ap.add_argument("--output", required=True, help="where to write the patched blob")
    ap.add_argument("--manifest", help="optional JSON report")
    args = ap.parse_args()

    blob = open(args.input, "rb").read()
    fingerprint = fw.sha256(blob)
    spec = fw.SPECS.get(fingerprint)
    if spec is None:
        known = "\n  ".join("%s  %s (fw_ver 0x%02X)"
                            % (s, v["name"], v["fw_ver"]) for s, v in fw.SPECS.items())
        sys.exit("refusing: unsupported firmware sha256 %s\nknown builds:\n  %s\n"
                 "Do not apply these offsets to another firmware version."
                 % (fingerprint, known))

    patched, manifest = fw.patch_blob(blob, spec)
    open(args.output, "wb").write(patched)

    print("firmware : %s (fw_ver 0x%02X)" % (spec["name"], spec["fw_ver"]))
    print("window   : 0x%05X  %s -> %s" % (spec["start"], fw.OLD.hex(), fw.NEW.hex()))
    print("input    : %s" % manifest["input_sha256"])
    print("output   : %s" % manifest["output_sha256"])
    print("changes  : %d bytes (9 instruction + 16 CRC)" % manifest["changed_byte_count"])
    print("crc after: ilm=%s hdr0=%s hdr1=%s"
          % (manifest["headers_after"][0]["sections"][0]["crc"],
             manifest["headers_after"][0]["header_crc"],
             manifest["headers_after"][1]["header_crc"]))
    if args.manifest:
        open(args.manifest, "w", encoding="utf-8").write(json.dumps(manifest, indent=2) + "\n")
        print("manifest : %s" % args.manifest)


if __name__ == "__main__":
    try:
        main()
    except fw.FirmwareError as error:
        sys.exit("refusing: %s" % error)
