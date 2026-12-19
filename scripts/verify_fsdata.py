#!/usr/bin/env python3
import re, zlib, sys
src = open('upstream/u-boot-2016/failsafe/httpd-fsdata.c').read()
nums = [int(x, 16) for x in re.findall(r'0x([0-9a-fA-F]+),', src)]
data = bytes(nums)
i = 0
streams = 0
while True:
    i = data.find(b'\x1f\x8b', i)
    if i < 0:
        break
    try:
        d = zlib.decompressobj(31).decompress(data[i:])
        streams += 1
        if b'ZWRT U-Boot' in d:
            print('web page in fsdata: OK', len(d))
            sys.exit(0)
    except Exception as e:
        print('gunzip error at', i, e)
    i += 1
print('FAIL: web page not in fsdata; streams:', streams)
sys.exit(1)
