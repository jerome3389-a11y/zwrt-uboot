#!/usr/bin/env python3
import re, zlib, sys
src = open('upstream/u-boot-2016/failsafe/httpd-fsdata.c').read()
arrays = re.findall(r'char (data_\w+)\[\] = \{(.*?)\};', src, re.S)
print('arrays:', len(arrays))
for name, body in arrays:
    nums = [int(x, 16) for x in re.findall(r'0x([0-9a-fA-F]+),', body)]
    data = bytes(nums)
    if data[:2] != b'\x1f\x8b':
        continue
    try:
        decoder = zlib.decompressobj(31)
        d = decoder.decompress(data)
        d += decoder.flush()
        if not decoder.eof:
            raise zlib.error('incomplete gzip stream')
    except Exception as e:
        print(name, 'gunzip error', e, data[:16].hex())
        continue
    print(name, len(data), '->', len(d))
    if b'ZWRT U-Boot' in d:
        print('web page in fsdata: OK')
        sys.exit(0)
print('FAIL: web page not in fsdata')
sys.exit(1)
