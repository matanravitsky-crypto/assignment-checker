"""DEFLATE (RFC 1951) read token by token, for a stream that zlib can't finish (rescue.py).

zlib gives the bytes or an error. To go on after a damaged stretch we need what is inside: each literal and each copy
("12 bytes from 340 back") with the bit it starts at, so the rest can be put back in its true place.
"""
from __future__ import annotations

_LEN = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258]
_LEN_BITS = [0] * 8 + [1] * 4 + [2] * 4 + [3] * 4 + [4] * 4 + [5] * 4 + [0]
_DIST = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145,
         8193, 12289, 16385, 24577]
_DIST_BITS = [0, 0, 0, 0] + [k for k in range(1, 14) for _ in (0, 1)]
_ORDER = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15]


class Broken(ValueError):
    """The bits here are not DEFLATE."""


def _table(lengths: list[int]):
    longest = max(lengths, default=0)
    if not longest:
        return None, 0
    count = [0] * (longest + 1)
    for n in lengths:
        if n:
            count[n] += 1
    left = 1
    for n in range(1, longest + 1):
        left = left * 2 - count[n]
        if left < 0:
            raise Broken("too many codes")
    if left > 0 and sum(count) > 1:
        raise Broken("codes missing")
    following, code = [0] * (longest + 2), 0
    for n in range(1, longest + 1):
        code = (code + (count[n - 1] if n > 1 else 0)) << 1
        following[n] = code
    table = [None] * (1 << longest)
    for symbol, n in enumerate(lengths):
        if n:
            start = int(format(following[n], f"0{n}b")[::-1], 2)
            following[n] += 1
            table[start::1 << n] = [(symbol, n)] * (1 << (longest - n))
    return table, (1 << longest) - 1


_FIXED = (_table([8] * 144 + [9] * 112 + [7] * 24 + [8] * 8), _table([5] * 32))


def _bits(raw: bytes, at: int, n: int) -> int:
    if at + n > len(raw) * 8:
        raise Broken("past the end")
    return (int.from_bytes(raw[at >> 3:(at >> 3) + 5], "little") >> (at & 7)) & ((1 << n) - 1)


def header(raw: bytes, at: int) -> tuple[bool, object, int]:
    """(is it the last block, its code tables or the number of stored bytes, the bit its data starts at)"""
    last, kind = bool(_bits(raw, at, 1)), _bits(raw, at + 1, 2)
    at += 3
    if kind == 0:
        at = (at + 7) & ~7
        n = _bits(raw, at, 16)
        if n ^ _bits(raw, at + 16, 16) != 0xFFFF:
            raise Broken("stored length")
        return last, n, at + 32
    if kind == 1:
        return last, _FIXED, at
    if kind == 3:
        raise Broken("block type")
    literals, distances, order = _bits(raw, at, 5) + 257, _bits(raw, at + 5, 5) + 1, _bits(raw, at + 10, 4) + 4
    at += 14
    if literals > 286 or distances > 30:
        raise Broken("table sizes")
    small = [0] * 19
    for i in range(order):
        small[_ORDER[i]] = _bits(raw, at, 3)
        at += 3
    table, mask = _table(small)
    if table is None:
        raise Broken("no codes")
    lengths: list[int] = []
    while len(lengths) < literals + distances:
        entry = table[_bits(raw, at, min(15, len(raw) * 8 - at)) & mask]
        if entry is None:
            raise Broken("unknown code")
        symbol, n = entry
        at += n
        if symbol < 16:
            lengths.append(symbol)
        elif symbol == 16:
            if not lengths:
                raise Broken("nothing to repeat")
            lengths += [lengths[-1]] * (3 + _bits(raw, at, 2))
            at += 2
        elif symbol == 17:
            lengths += [0] * (3 + _bits(raw, at, 3))
            at += 3
        else:
            lengths += [0] * (11 + _bits(raw, at, 7))
            at += 7
    if len(lengths) != literals + distances or not lengths[256]:
        raise Broken("code lengths")
    return last, (_table(lengths[:literals]), _table(lengths[literals:])), at


def _body(raw: bytes, at: int, tables, tokens: list) -> int:
    (lit, lit_mask), (dist, dist_mask) = tables
    byte, skip, end = at >> 3, at & 7, len(raw) * 8
    buffer = int.from_bytes(raw[byte:byte + 64], "little") >> skip
    have, byte, add = 512 - skip, byte + 64, tokens.append
    while True:
        if have < 64:
            buffer |= int.from_bytes(raw[byte:byte + 64], "little") << have
            have, byte = have + 512, byte + 64
        entry = lit[buffer & lit_mask]
        if entry is None or at + entry[1] > end:
            raise Broken("literal")
        symbol, used = entry
        if symbol < 256:
            add((at, symbol))
            buffer >>= used
            have -= used
            at += used
            continue
        if symbol == 256:
            return at + used
        symbol -= 257
        if symbol > 28:
            raise Broken("length")
        rest, extra = buffer >> used, _LEN_BITS[symbol]
        length = _LEN[symbol] + (rest & ((1 << extra) - 1))
        rest, used = rest >> extra, used + extra
        entry = dist[rest & dist_mask] if dist else None
        if entry is None or entry[0] > 29:
            raise Broken("distance")
        symbol, n = entry
        rest, used, extra = rest >> n, used + n, _DIST_BITS[symbol]
        add((at, length, _DIST[symbol] + (rest & ((1 << extra) - 1))))
        used += extra
        buffer >>= used
        have -= used
        at += used


def tokens(raw: bytes) -> list[tuple]:
    """Every token of a zlib stream: (bit, byte value) or (bit, length, distance). Stops quietly where it can't go on."""
    found: list[tuple] = []
    at, last = 16, False
    try:
        while not last:
            last, tables, at = header(raw, at)
            if isinstance(tables, int):
                found += [(at + 8 * i, b) for i, b in enumerate(raw[at >> 3:(at >> 3) + tables])]
                at += tables * 8
            else:
                at = _body(raw, at, tables, found)
    except Broken:
        pass
    return found
