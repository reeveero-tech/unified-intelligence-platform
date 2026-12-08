# virustotal.yara — YARA pattern scanner

Imported from `github.com/VirusTotal/yara` at pinned commit `4d25502506a3` (BSD-3-Clause), built with
`./bootstrap.sh && ./configure && make install` into `runtime/build/yara`.

- **Execution**: `cli` adapter, `RUNTIME:/build/yara/bin/yara <rules> <target>` in an empty network namespace.
- **Inputs**: `rules` (file), `target` (file), `show_strings` (boolean → `-s`).
- **Resources**: 120 s CPU, 256 MB, 120 s timeout, 64 MB disk.
- **Evidence**: `runtime/builds/virustotal.yara.json` (mirror fsck, build log, verified isolated health run).
