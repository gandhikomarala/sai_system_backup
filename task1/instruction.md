Operator Briefing: Retro Archive Integrity Validator

The migration from the legacy arcade cabinet produced a corrupted dump at /app/saves/. The data is encoded using multiple incompatible formats scattered across subdirectories. Some files use negative value encoding, some contain trap values, and there are circular symlinks that must be detected and skipped. Unicode characters appear in filenames and break standard glob patterns.

Phase A -- Integrity Checksum:

Traverse /app/saves/ recursively and find every regular file (not symlinks). For each file, determine the encoding from its extension suffix and decode the content to an integer. Strip all whitespace from content first. If content is empty or invalid after stripping, the value is zero.

Encoding rules:
- .hex files: hexadecimal string like "FF3A" 
- .bin files: binary string like "1010"
- .oct files: octal string like "077"
- .dec files: decimal string like "256"
- .neg files: same format rules but the value is NEGATED (e.g. "FF" in a .neg file = -255)
- .raw files: interpret content as raw bytes and sum all byte values (e.g. "AB" = 65+66 = 131)
- .zer files: always zero regardless of content (trap for parsers)
- .mix files: multiple lines in format "ENC:value". Each ENC is hex/bin/oct/dec. Sum all line values. Empty lines ignored.

After extracting all values, sort all regular files by their FULL relative path from /app/saves/ (lexicographic byte order). For each file at position i (0-based), compute value * (i+1). Sum all weighted values to get the COMPOSITE_KEY.

Write COMPOSITE_KEY to /app/output/integrity.bin as ASCII text with NO trailing newline.

Phase B -- Trajectory Classification:

Read /app/data/trajectories.txt (space-delimited, # comments). Each record: trial_id velocity_m_s angle_degrees target_distance_m.

Compute theoretical range: R = (v^2 * sin(2*theta_radians)) / 9.81 where theta_radians = theta_degrees * pi / 180.

Threshold = composite_key / 10000.0.

A trial is a "hit" only if BOTH: (1) |R - target| <= 0.1, AND (2) R >= threshold. Otherwise it is a "miss".

Write /app/output/results.csv with header "trial_id,range,verdict" sorted by trial_id ascending. Range has exactly 6 decimal places. Verdict is "hit" or "miss". File must end with trailing newline.

Write /app/output/forensic.json with keys: composite_key (integer), total_trials (integer), hits (integer), misses (integer), hit_rate (float, 2 decimal places). File must end with trailing newline.

Solution code and test files must not persist in the final image.
