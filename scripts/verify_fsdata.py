#!/usr/bin/env python3
import re, gzip, sys
src = open('upstream/u-boot-2016/failsafe/httpd-fsdata.c').read()
nums = [int(x, 16) for x in re.findall(r'0x([0-9a-fA-F]+)', src)]
data = bytes(nums)
i = 0; streams=0; texts=[]
while True:
    i = data.find(b'\x1f\x8b', i)
    if i < 0:
        break
    try:
        d = gzip.GzipFile(fileobj=__import__('io').BytesIO(data[i:])).read(); streams+=1; texts.append(d)
        if b'ZWRT U-Boot' in d:
            print('web page in fsdata: OK', len(d))
            sys.exit(0)
    except Exception:
        pass
    i += 1
print('FAIL: web page not in fsdata; decompressed streams:', streams)
for t in texts[:5]: print(t[:120])
sys.exit(1)
