#!/usr/bin/env python3
"""Assumption-driven payload-bandwidth and bandwidth-delay calculator."""
import argparse

def estimate(raw_gbps, efficiency, latency_ns, transaction_bytes):
    if raw_gbps <= 0 or latency_ns < 0 or transaction_bytes <= 0:
        raise ValueError("invalid rate, latency or transaction size")
    if not 0 < efficiency <= 1:
        raise ValueError("efficiency must be in (0, 1]")
    payload_gbps = raw_gbps * efficiency
    bdp_bytes = payload_gbps * latency_ns  # decimal GB/s multiplied by ns
    outstanding = int((bdp_bytes + transaction_bytes - 1) // transaction_bytes)
    return payload_gbps, bdp_bytes, outstanding

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw-gbps", type=float, default=256.0)
    p.add_argument("--efficiency", type=float, default=0.72)
    p.add_argument("--latency-ns", type=float, default=180.0)
    p.add_argument("--transaction-bytes", type=int, default=256)
    a = p.parse_args()
    payload, bdp, n = estimate(a.raw_gbps, a.efficiency, a.latency_ns, a.transaction_bytes)
    print(f"raw={a.raw_gbps:.2f} GB/s; payload={payload:.2f} GB/s")
    print(f"BDP={bdp:.1f} bytes; minimum outstanding estimate={n} x {a.transaction_bytes} B")
    print("Illustrative only: excludes queueing, bank conflicts, protocol variation and thermal effects.")
