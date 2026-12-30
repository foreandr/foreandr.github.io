"""Small binary files for the browser. Numbers keep four significant figures, are stored as the change
from the year before in as few bytes as they need, then deflated. The page unpacks them natively."""
import math, struct, zlib
def var(xs):
    b = bytearray()
    for x in xs:
        x = x << 1 if x >= 0 else (-x << 1) - 1
        while x > 127: b.append(x & 127 | 128); x >>= 7
        b.append(x)
    return bytes(b)
def squeeze(b): z = zlib.compressobj(9, zlib.DEFLATED, -15, 9); return z.compress(b) + z.flush()
def table(y0, n, rows, sig=4):
    """rows: {two-letter code: [n values or None]}. Per place: code, exponent, then runs of gap, length, first value and changes."""
    head, body = bytearray(), []
    for c in sorted(rows):
        v = rows[c]; top = max((abs(x) for x in v if x is not None), default=0)
        e = 0 if not top else math.floor(math.log10(top)) - sig + 1; m = 10.0 ** e; ks = [None if x is None else round(x / m) for x in v]; out = []; i = 0; last = 0
        while i < n:
            j = i
            while j < n and ks[j] is None: j += 1
            if j == n: break
            k = j
            while k < n and ks[k] is not None: k += 1
            out += [j - i, k - j]
            for t in range(j, k): out.append(ks[t] - last); last = ks[t]
            i = k
        head += c.encode() + struct.pack("b", e); body.append(var([len(out)] + out))
    return squeeze(struct.pack("<HHH", y0, n, len(rows)) + bytes(head) + b"".join(body))
def points(cols):
    """cols: list of int lists (stored as changes) or string lists (stored as lines)."""
    out = []
    for c in cols: out.append("\n".join(c).encode() if c and isinstance(c[0], str) else var([a - b for a, b in zip(c, [0] + c[:-1])]))
    return squeeze(struct.pack("<II", len(cols), len(cols[0])) + struct.pack("<%dI" % len(out), *map(len, out)) + b"".join(out))
def untable(b):
    b = zlib.decompress(b, -15); y0, n, k = struct.unpack("<HHH", b[:6]); p = 6 + 3 * k; pos = p; out = {}
    def nxt():
        nonlocal pos; x = s = 0
        while True:
            c = b[pos]; pos += 1; x |= (c & 127) << s; s += 7
            if c < 128: return x >> 1 if not x & 1 else -(x + 1 >> 1)
    for i in range(k):
        c = b[6 + 3 * i:8 + 3 * i].decode(); m = 10.0 ** struct.unpack("b", b[8 + 3 * i:9 + 3 * i])[0]; v = [None] * n; left = nxt(); t = last = 0
        while left > 0:
            t += nxt(); r = nxt(); left -= 2 + r
            for _ in range(r): last += nxt(); v[t] = last * m; t += 1
        out[c] = v
    return y0, n, out

def orbits(rows, at):
    """Satellites: whole minutes for the epoch, with the position moved along the orbit to match, so nothing is lost by rounding."""
    import datetime
    o = []
    for r in rows:
        t = datetime.datetime.fromisoformat(r["EPOCH"]).replace(tzinfo=datetime.timezone.utc).timestamp() / 60; m = round(t); ma = (r["MEAN_ANOMALY"] + r["MEAN_MOTION"] * 360 * (m - t) / 1440) % 360
        o.append((r["NORAD_CAT_ID"], m, round(r["MEAN_MOTION"] * 1e6), round(r["ECCENTRICITY"] * 1e6), round(r["INCLINATION"] * 100), round(r["RA_OF_ASC_NODE"] * 100), round(r["ARG_OF_PERICENTER"] * 100), round(ma * 100), round(r["BSTAR"] * 1e6), r["OBJECT_NAME"]))
    o.sort(); names = [x[9] for x in o]; star = all(n.startswith("STARLINK-") for n in names)
    return points([[x[i] for x in o] for i in range(9)] + [[n[9:] for n in names] if star else names, [str(round(at)), "STARLINK-" if star else ""] + [""] * (len(o) - 2 if len(o) > 2 else 0)])
