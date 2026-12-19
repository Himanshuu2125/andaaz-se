import time

T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:4.0f}s]", *a, flush=True)
