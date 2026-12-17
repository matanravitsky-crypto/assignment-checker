"""Brings back the writing of a student's damaged PDF, in memory; the student's file is never changed.

In the damaged works (damaged.py) a few hundred bytes inside a compressed page were overwritten, yet pages of writing
disappeared. The bytes after the damage are sound, but DEFLATE writes "copy 12 bytes from 340 back", and once the damaged
stretch came out longer or shorter than it was, every later copy takes the wrong bytes. So the rest is put back in its true
place: the one shift at which the text after the damage reads as drawing commands again.

`mend(doc)` returns {page: True when all but a sliver of it came back}. A page that came back only in part is drawn with
what there is and stays in damaged.pages, so a person still looks at it. What can't be known is left out, never invented:
a missing digit is filled only when the pen's place just before it says which one it is.

Proof for a shift: at a wrong one, tens of numbers in the checked stretch are malformed ("446.813.69"); it is taken only
when none is, where EXPECTED or more would be by chance.

Pictures have no grammar to check against. Only one that zlib gives up on in the middle (everything below is black: LA4
0312) is resumed, at the next sound block, and set against the picture's end. Real works and times: README.md.
"""
from __future__ import annotations

import bisect
import hashlib
import math
import random
import re
import time
import zlib

import pymupdf

from moodle import paths

from . import inflate

CACHE = "Rescued pages"   # in this computer's work folder, never OneDrive
LIMIT_S = 90              # for one stream; what was found by then is used
STRETCH = 1200            # tokens checked for a shift
KNOWN = 2400              # bytes of them that must be known
EXPECTED = 35             # malformed numbers such a stretch would have at a wrong shift
LOST = 0.03               # a page with more of its drawing commands lost than this is not whole
LOST_ROWS = 0.004         # the same for a picture's rows
GAP = 20.0                # a pen line over missing pieces is not drawn longer than this
_WINDOW = 33000

_SIGNS = [rb"\d*\.\d*\.[\d.]*", rb"\d{7,}", rb"\.\d{9,}", rb"[cmlhfSQqvy]\d", rb"\d[a-zA-Z]", rb" \. ", rb"\d-",
          rb"(?<=[ \r\n])0\d", rb"\.[ \r\n]"]
_FIRST = re.compile(rb"\d\.\d*\.\d|\.\d{12,}")

_TOKEN = re.compile(rb"\((?:\\.|[^\\()\0])*\)|<<|>>|[^\s()\[\]]+|[\[\]]|[()]")
_NUMBER = re.compile(rb"[+-]?(?:\d+\.?\d*|\.\d+)\Z")
_DECIMALS = re.compile(rb"[+-]?\d+\.[\d\0]{1,9}\Z")
_NEED = {b"m": 2, b"l": 2, b"c": 6, b"v": 4, b"y": 4, b"re": 4, b"cm": 6, b"rg": 3, b"RG": 3, b"g": 1, b"G": 1, b"w": 1,
         b"k": 4, b"K": 4}
_PEN = {b"m", b"l", b"c", b"v", b"y"}
_PAINT = {b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*", b"S", b"s", b"n"}
_ALONE = {b"q", b"Q", b"h", b"W", b"W*", b"BT", b"ET"} | _PAINT
_OTHER = set(b"gs cs CS sc SC scn SCN Do i j J M d ri Tf Td TD Tm T* Tj TJ Tc Tw Tz TL Tr Ts ' \" sh BMC EMC BDC BX EX MP DP"
             .split())
_FILL = [(re.compile(rb"(?<=[\s\d][a-zA-Z])\0(?=[-.\d\0])"), b" "), (re.compile(rb"(?<=\d)\0(?=[a-zA-Z]\*?[\s\0])"), b" "),
         (re.compile(rb"(?<=\.\d\d)(\d*)\0(?=-?\d{1,4}\.\d)"), rb"\1 "),
         (re.compile(rb"(?<=\s)(-?\d{1,4})\0(?=\d{2,}\s)"), rb"\1.")]


# ---------- the bytes ----------
def _write(before: bytearray, place: int, tokens: list, first: int, n: int | None = None) -> bytearray | None:
    """What tokens[first:first+n] say when they start at `place` in the true text; 0 is an unknown byte."""
    base = max(0, place - _WINDOW)
    out = bytearray(memoryview(before)[base:place])
    out += bytes(place - base - len(out))
    start = len(out)
    for t in tokens[first:None if n is None else first + n]:
        if len(t) == 2:
            out.append(t[1])
            continue
        at = len(out) - t[2]
        if at < 0:
            return None
        if t[2] >= t[1]:
            out += out[at:at + t[1]]
        else:
            out += (out[at:] * (t[1] // t[2] + 1))[:t[1]]
    return out[start:]


def _place(before: bytearray, tokens: list, first: int, upto: int, wrong: re.Pattern, stop: float) -> int | None:
    """Where the tokens from `first` belong, when the text proves it."""
    best, low = None, len(before)
    for place in range(low, upto):
        if place % 256 == 0 and time.monotonic() > stop:
            return None
        for n in (40, 160, STRETCH):  # nearly every wrong place shows within a few numbers
            text = _write(before, place, tokens, first, n)
            if text is None or wrong.search(text):
                break
        else:
            known = len(text) - text.count(0)
            if best is None or known > best[0]:
                best = (known, place)
    if best is None or best[0] < KNOWN:
        return None
    pick, bad, known = random.Random(1), 0, 0
    for _ in range(80):
        text = _write(before, pick.randrange(low, upto), tokens, first, STRETCH)
        if text is not None:
            bad, known = bad + len(wrong.findall(text)), known + len(text) - text.count(0)
    return best[1] if known and bad / known * best[0] >= EXPECTED else None


def _text(raw: bytes, stop: float) -> tuple[bytes, bool] | None:
    """(a page's drawing commands with 0 for every unknown byte, did we reach the end); None when nothing is wrong."""
    tokens = inflate.tokens(raw)
    read, starts = bytearray(), []
    for t in tokens:
        starts.append(len(read))
        if len(t) == 2:
            read.append(t[1])
        elif t[2] > len(read):
            read += bytes(t[1])
        elif t[2] >= t[1]:
            at = len(read) - t[2]
            read += read[at:at + t[1]]
        else:
            read += (read[len(read) - t[2]:] * (t[1] // t[2] + 1))[:t[1]]
    seen = _FIRST.search(read)
    if not seen:
        return None
    sound = bytes(read[:max(0, seen.start() - 400)])
    wrong = re.compile(b"|".join(s for s in _SIGNS if not re.search(s, sound)) or rb"(?!)")  # only what this page never does
    seen = wrong.search(read)
    if not seen:
        return None
    bits = [t[0] for t in tokens]
    at = bisect.bisect(starts, seen.start()) - 1
    text, damage = bytearray(read[:starts[max(0, at - 60)]]), bits[at] >> 3
    while True:
        place = first = None
        for skip in [*range(150, 1500, 225), *range(1500, 9000, 400), *range(9000, 16000, 1000)]:
            first = bisect.bisect_left(bits, (damage + skip) * 8)
            if first >= len(tokens) - 150 or time.monotonic() > stop:
                return bytes(text), len(raw) - damage < 400
            place = _place(text, tokens, first, len(text) + skip * 4 + 5000, wrong, stop)
            if place is not None:
                break
        if place is None:
            return bytes(text), False
        shift = place - starts[first]
        for earlier in range(bisect.bisect_left(bits, damage * 8), first, 25):  # the same shift, from as early as it holds
            if starts[earlier] + shift < len(text):
                continue
            more = _write(text, starts[earlier] + shift, tokens, earlier, first - earlier + STRETCH)
            if more is not None and not wrong.search(more):
                first, place = earlier, starts[earlier] + shift
                break
        more = _write(text, place, tokens, first) or bytearray()
        seen = wrong.search(more)
        text += bytes(place - len(text))
        if not seen:
            return bytes(text + more), True
        at = bisect.bisect(starts, seen.start() + starts[first]) - 1  # a second damaged stretch
        text += more[:max(0, starts[max(first, at - 60)] - starts[first])]
        damage = bits[at] >> 3


# ---------- the drawing commands ----------
def _digits(number: bytes, near: float) -> bytes | None:
    """A number with unknown digits before its point, when the pen's place just before says what they are."""
    if len(number) > 14:
        return None
    whole, point, rest = number.partition(b".")
    for v in (int(near), int(near) - 1, int(near) + 1):
        want = b"%d" % v
        if point:
            if len(want) == len(whole) and all(a in (0, b) for a, b in zip(whole, want)):
                return want + b"." + rest.replace(b"\0", b"0")
        elif len(number) > len(want) + 1 and number[len(want)] == 0 and number[:len(want)] == want:
            return want + b"." + number[len(want) + 1:].replace(b"\0", b"0")
    return None


def _commands(text: bytes) -> tuple[bytes, int, int]:
    """(the commands that are fully known, how many were kept, how many were lost)"""
    for pattern, new in _FILL:
        text = pattern.sub(new, pattern.sub(new, text))
    out: list[bytes] = []
    args: list = []
    drawing, depth, pen, hole, kept, lost = False, 0, None, False, 0, 0
    for found in _TOKEN.finditer(text):
        word = found.group()
        if b"\0" in word:
            if _DECIMALS.match(word):
                args.append(word.replace(b"\0", b"0"))
            elif len(word) > 24:
                args, hole, lost = [], True, lost + 1 + len(word) // 40
            else:
                args.append(word)
            continue
        if word[:1] in b"/([]<>)" or _NUMBER.match(word) or word in (b"true", b"false"):
            args.append(word)
            continue
        if word in _PEN and pen and len(args) == _NEED[word]:
            args = [_digits(a, pen[k % 2]) if b"\0" in a else a for k, a in enumerate(args)]
        else:
            args = [None if b"\0" in a else a for a in args]
        if word in _ALONE:
            if word == b"q":
                depth += 1
            elif word == b"Q":
                if not depth:
                    args = []
                    continue
                depth -= 1
            if word != b"h" or drawing:
                out.append(word)
            if word in _PAINT:
                drawing = hole = False
        elif word in _NEED:
            need = _NEED[word]
            if None in args or len(args) != need or not all(_NUMBER.match(a) for a in args):
                lost, hole = lost + 1, True
                if word == b"cm":  # what follows belongs somewhere unknown: off the page
                    out.append(b"1 0 0 1 100000 100000 cm")
                elif word == b"m":
                    drawing = False
            else:
                kept += 1
                if word in _PEN:
                    to = float(args[-2]), float(args[-1])
                    if word != b"m" and (not drawing or (hole and pen and math.dist(pen, to) > GAP)):
                        out.append(b" ".join([*args[-2:], b"m"]))
                    else:
                        out.append(b" ".join([*args, word]))
                    drawing, hole, pen = True, False, to
                else:
                    out.append(b" ".join([*args, word]))
                    drawing = drawing or word == b"re"
        elif word in _OTHER:
            if None not in args:
                out.append(b" ".join([*args, word]))
        else:
            lost += 1
        args = []
    return b"\n".join([*out, b"n", *[b"Q"] * depth]), kept, lost


def _page(raw: bytes, stop: float) -> tuple[bytes, bool] | None:
    found = _text(raw, stop)
    if found is None or re.search(rb"\sBI\s", found[0]):  # a picture inside the commands: not read here
        return None
    commands, kept, lost = _commands(found[0])
    return commands, found[1] and lost <= LOST * max(1, kept)


# ---------- pictures ----------
def _picture(raw: bytes, size: int, stop: float) -> tuple[bytes, bool] | None:
    z, top, at = zlib.decompressobj(), bytearray(), 0
    for step in (4096, 1):
        keep = z.copy()
        while at < len(raw):
            try:
                top += z.decompress(raw[at:at + step])
            except zlib.error:
                z = keep
                break
            at, keep = at + step, z.copy()
        else:
            return None
    if len(raw) - at < 64 or len(top) >= size:  # only the checksum is wrong: nothing is hidden
        return None
    for byte in range(at, min(len(raw) - 64, at + 400_000)):
        if time.monotonic() > stop:
            return None
        for bit in range(byte * 8, byte * 8 + 8):
            v = (int.from_bytes(raw[byte:byte + 4], "little") >> (bit & 7)) & 0x1FFF
            if (v >> 1) & 3 != 2 or (v >> 3) & 31 > 29 or (v >> 8) & 31 > 29:
                continue
            try:
                inflate.header(raw, bit)
            except inflate.Broken:
                continue
            rest = raw[byte:]
            rest = (int.from_bytes(rest, "little") >> (bit & 7)).to_bytes(len(rest), "little")
            z = zlib.decompressobj(-15, zdict=b"\xff" * 32768)  # what it copies from the hole is paper
            try:
                low = z.decompress(rest)
            except zlib.error:
                continue
            if z.eof and 0 < len(low) <= size - len(top):
                hole = size - len(top) - len(low)
                return bytes(top) + b"\x80" * hole + low, hole <= LOST_ROWS * size
    return None


def _size(doc: pymupdf.Document, xref: int) -> int | None:
    """The bytes of a picture"""
    if doc.xref_get_key(xref, "DecodeParms")[0] != "null" or doc.xref_get_key(xref, "Filter")[1].strip("[] ") != "/FlateDecode":
        return None
    try:
        width, height, bits = (int(doc.xref_get_key(xref, k)[1]) for k in ("Width", "Height", "BitsPerComponent"))
        space = doc.xref_get_key(xref, "ColorSpace")
        text = doc.xref_object(int(space[1].split()[0])) if space[0] == "xref" else space[1]
        icc = re.search(r"/ICCBased\s+(\d+)", text)
        if icc:
            colors = int(doc.xref_get_key(int(icc.group(1)), "N")[1])
        else:
            colors = next(n for name, n in (("Indexed", 1), ("RGB", 3), ("CMYK", 4), ("Gray", 1)) if name in text)
    except (ValueError, StopIteration, RuntimeError):
        return None
    return (width * colors * bits + 7) // 8 * height


# ---------- the document ----------
def _kept(key: str):
    path = paths.work_dir() / CACHE / key
    try:
        data = path.read_bytes()
        return None if data[:1] == b"-" else (zlib.decompress(data[1:]), data[:1] == b"1")
    except (OSError, zlib.error):
        return False


def _keep(key: str, result) -> None:
    path = paths.work_dir() / CACHE / key
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(f".{random.random()}.tmp")
        tmp.write_bytes(b"-" if result is None else (b"1" if result[1] else b"0") + zlib.compress(result[0]))
        tmp.replace(path)
    except OSError:
        pass


def _version() -> bytes:
    from pathlib import Path
    return hashlib.sha1(Path(__file__).read_bytes() + Path(inflate.__file__).read_bytes()).digest()


def stream(doc: pymupdf.Document, xref: int, picture: bool) -> bool:
    """Puts one damaged stream right. True when all but a sliver came back."""
    size = _size(doc, xref) if picture else 0
    if size is None:
        return False
    raw = doc.xref_stream_raw(xref)
    key = hashlib.sha1(_version() + repr((picture, size)).encode() + raw).hexdigest()
    result = _kept(key)  # a page is opened several times on its way to a grade, and again on the site
    if result is False:
        stop = time.monotonic() + LIMIT_S
        result = _picture(raw, size, stop) if picture else _page(raw, stop)
        _keep(key, result)
    if result is None:
        return False
    doc.update_stream(xref, result[0])
    return result[1]


def mend(doc: pymupdf.Document) -> dict[int, bool]:
    """Puts the damaged pages of an open PDF right, as far as they can be. {page, from 0: did all of it come back}; empty
    for a sound file. Never raises: a page it can't help stays as it is."""
    from . import damaged
    out: dict[int, bool] = {}
    if not doc.is_pdf:
        return out
    done: dict[int, bool] = {}
    for number, xrefs in damaged.streams(doc).items():
        whole = []
        for xref in xrefs:
            if xref not in done:
                try:
                    picture = doc.xref_get_key(xref, "Subtype")[1] == "/Image"
                    done[xref] = (picture or xref in doc[number].get_contents()) and stream(doc, xref, picture)
                except (RuntimeError, ValueError, IndexError, MemoryError):
                    done[xref] = False
            whole.append(done[xref])
        out[number] = bool(whole) and all(whole)
    return out
