#!/bin/bash
set -e

mkdir -p /app/saves/a /app/saves/sub/deep /app/saves/sub/deeper /app/data /app/output

python3 << 'PYEOF'
import os

base = '/app/saves'
data_dir = '/app/data'
output_dir = '/app/output'

# Regular encoding files
files_data = [
    ("a/x.hex", "FF"),
    ("a/y.neg", "FF"),
    ("a/z.bin", "11111111"),
    ("a/w.raw", "AB"),
    ("a/v.dec", "100"),
    ("a/hidden.zer", "TRAP"),
    ("a/file with spaces.hex", "AA"),
    ("a/-flag-start.dec", "50"),
    ("a/dollar$sign.oct", "77"),
    ("a/borderline.neg", "garbage"),  # invalid content -> 0 after negation
    ("sub/deep/nested.hex", "BB"),
    ("sub/deep/another.raw", "XY"),
    ("sub/deep/empty.raw", ""),        # empty -> 0
    ("sub/deeper/triple.mix", "hex:FF\ndec:10\n"),
    ("sub/deeper/final.bin", "101010"),
    ("sub/deeper/leading.dec", "007"),  # leading zeros -> decimal 7
    ("sub/deeper/long.mix", "hex:1A\nbin:11\noct:7\nbad:xyz\n"),
]

for path, content in files_data:
    full = os.path.join(base, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, 'w') as f:
        f.write(content)

# Circular symlinks
os.symlink(os.path.join(base, "a"), os.path.join(base, "loop_a"))
os.symlink(os.path.join(base, "sub"), os.path.join(base, "a/loop_sub"))

# Unicode filename
uni = os.path.join(base, "a/unicode_\u00e9file.dec")
with open(uni, 'w') as f:
    f.write("77")

# Trajectories with some hits
traj = """t01 10 45 50
t02 20 30 35
t03 15 60 20
t04 30 45 92
t05 5 15 1.3
t06 14 45 19.98
t07 25 45 63.71
t08 8 45 6.52
t09 40 45 163.1
t10 3 45 0.92
"""

with open(os.path.join(data_dir, 'trajectories.txt'), 'w') as f:
    f.write(traj)
PYEOF

echo "Setup complete"
