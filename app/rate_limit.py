import os
import time
from collections import defaultdict, deque
from ipaddress import ip_address

from fastapi import HTTPException, Request

attempts = defaultdict(deque)


async def limit_auth(request: Request):
    now = time.monotonic()
    for key in list(attempts):
        if not attempts[key] or attempts[key][-1] <= now - 60:
            del attempts[key]
    key = request.client.host if request.client else "unknown"
    if key == os.getenv("TRUSTED_PROXY"):
        forwarded = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
        try:
            key = str(ip_address(forwarded))
        except ValueError:
            raise HTTPException(400, "Invalid proxy client address")
    bucket = attempts[key]
    while bucket and bucket[0] <= now - 60:
        bucket.popleft()
    if len(bucket) >= 10:
        raise HTTPException(
            429, "Too many authentication attempts", headers={"Retry-After": "60"}
        )
    bucket.append(now)
