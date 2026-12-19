# Overlay files

Each file here replaces the upstream path at build time (pinned commit).
Upstream updates: bump pin, diff each overlay file against new upstream.

| Overlay | Upstream path | Why |
|---|---|---|
| src/tools/elftombn.py, mbn_tools.py | u-boot-2016/tools/ | missing upstream, from chenxin527/uboot-qsdk12.5-build |
| web/index.html | u-boot-2016/failsafe/fsdata/index.html | minimal four-action page |
| src/failsafe/makefsdata | u-boot-2016/failsafe/makefsdata | Build gzip from raw deflate to avoid IO::Compress::Gzip FHCRC issues across Perl versions |
