#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check Moto stock module CRCs against a GKI ABI snapshot or built Module.symvers."""

import argparse
import os
import subprocess
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path


def kernel_symbols(path):
    if path.suffix == ".xml":
        for _, node in ET.iterparse(path):
            if node.tag == "elf-symbol" and "crc" in node.attrib:
                yield node.attrib["name"], int(node.attrib["crc"], 16)
            node.clear()
    else:
        for line in path.read_text().splitlines():
            crc, name, *_ = line.split()
            yield name, int(crc, 16)


def module_symbols(module, option):
    result = subprocess.run(
        ["modprobe", option, str(module)],
        check=False,
        capture_output=True,
        text=True,
        env={**os.environ, "LC_ALL": "C"},
    )
    if option == "--show-exports" and "No data available" in result.stderr:
        return
    result.check_returncode()
    for line in result.stdout.splitlines():
        crc, name = line.split()
        yield name, int(crc, 16)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kernel", type=Path)
    parser.add_argument("modules", type=Path)
    args = parser.parse_args()
    kernel = dict(kernel_symbols(args.kernel))
    modules = sorted(args.modules.rglob("*.ko"))
    if not kernel or not modules:
        parser.error("Expected kernel symbols and stock .ko files")
    exports = defaultdict(set)
    imports = defaultdict(set)
    for module in modules:
        for name, crc in module_symbols(module, "--show-exports"):
            exports[name].add(crc)
        for name, crc in module_symbols(module, "--show-modversions"):
            imports[name, crc].add(module.name)
    if not imports:
        parser.error("No module version records")
    matched = linked = unknown = mismatched = 0
    for (name, crc), users in sorted(imports.items()):
        if kernel.get(name) == crc:
            matched += 1
        elif name not in kernel and crc in exports.get(name, set()):
            linked += 1
        elif name in kernel or name in exports:
            mismatched += 1
            print(f"CRC mismatch {name} {crc:#010x} in {sorted(users)}")
        else:
            unknown += 1
            print(f"Unresolved {name} {crc:#010x} in {sorted(users)}")
    print(f"Modules {len(modules)}, distinct imports {len(imports)}")
    print(f"Kernel {matched}, vendor {linked}, unknown {unknown}, mismatch {mismatched}")
    if mismatched or (unknown and args.kernel.suffix != ".xml"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
