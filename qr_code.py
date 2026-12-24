"""QR codes for short texts, such as Steam's login address (byte mode, level L, up to 106 bytes)."""

# For versions 1 to 5, which need only one block: data and correction bytes, alignment center.
SIZES = ((19, 7, 0), (34, 10, 18), (55, 15, 22), (80, 20, 26), (108, 26, 30))
MASKS = (
    lambda x, y: (x + y) % 2 == 0,
    lambda x, y: y % 2 == 0,
    lambda x, y: x % 3 == 0,
    lambda x, y: (x + y) % 3 == 0,
    lambda x, y: (x // 3 + y // 2) % 2 == 0,
    lambda x, y: x * y % 2 + x * y % 3 == 0,
    lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
    lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0,
)


def _multiply(a, b):
    """In the field of 256 elements that QR codes use."""
    result = 0
    while b:
        if b & 1:
            result ^= a
        a = a << 1 ^ (0x11d if a & 0x80 else 0)
        b >>= 1
    return result


def _correction(data, length):
    """The Reed-Solomon bytes for one block."""
    divisor, root = [1], 1
    for _ in range(length):
        divisor = [a ^ _multiply(b, root) for a, b in zip(divisor + [0], [0] + divisor)]
        root = _multiply(root, 2)
    rest = list(data) + [0] * length
    for at in range(len(data)):
        factor = rest[at]
        for offset, value in enumerate(divisor):
            rest[at + offset] ^= _multiply(value, factor)
    return rest[len(data):]


def _codewords(data, room, correction):
    bits = f"0100{len(data):08b}" + "".join(f"{byte:08b}" for byte in data)
    bits += "0" * min(4, room * 8 - len(bits))
    bits += "0" * (-len(bits) % 8)
    words = [int(bits[at:at + 8], 2) for at in range(0, len(bits), 8)]
    words += [(0xec, 0x11)[at % 2] for at in range(room - len(words))]
    return words + _correction(words, correction)


def _frame(side, center):
    """{(x, y): dark} of everything that is the same in every code of this size."""
    fixed = {}
    for left, top in ((0, 0), (side - 7, 0), (0, side - 7)):
        for x in range(left - 1, left + 8):
            for y in range(top - 1, top + 8):
                if 0 <= x < side and 0 <= y < side:
                    ring = max(abs(x - left - 3), abs(y - top - 3))
                    fixed[x, y] = ring not in (2, 4)
    for at in range(8, side - 8):
        fixed[at, 6] = fixed[6, at] = at % 2 == 0
    if center:
        for x in range(-2, 3):
            for y in range(-2, 3):
                fixed[center + x, center + y] = max(abs(x), abs(y)) != 1
    return fixed


def _format(side, mask):
    """Both copies of the 15 bits that name the level and the mask."""
    value = rest = 0b01000 | mask
    for _ in range(10):
        rest = rest << 1 ^ (rest >> 9) * 0x537
    bits = [((value << 10 | rest) ^ 0x5412) >> at & 1 == 1 for at in range(15)]
    first = [(8, y) for y in (0, 1, 2, 3, 4, 5, 7, 8)] + [(x, 8) for x in (7, 5, 4, 3, 2, 1, 0)]
    second = [(side - 1 - at, 8) for at in range(8)] + [(8, side - 7 + at) for at in range(7)]
    return dict(zip(first, bits)) | dict(zip(second, bits)) | {(8, side - 8): True}


def _penalty(rows):
    """How hard a code is to read, by the rules of the standard."""
    side, score = len(rows), 0
    for line in rows + [list(column) for column in zip(*rows)]:
        text = "".join("1" if dark else "0" for dark in line)
        for run in text.replace("10", "1 0").replace("01", "0 1").split():
            score += len(run) - 2 if len(run) >= 5 else 0
        for at in range(side - 10):
            score += 40 * (text[at:at + 11] in ("10111010000", "00001011101"))
    for y in range(side - 1):
        for x in range(side - 1):
            score += 3 * (rows[y][x] == rows[y][x + 1] == rows[y + 1][x] == rows[y + 1][x + 1])
    share = sum(map(sum, rows)) * 100 / side ** 2
    return score + int(abs(share - 50) / 5) * 10


def matrix(text, mask=None):
    """Rows of True for dark squares, without the light border a code needs around it."""
    data = text.encode()
    version = next((at for at, size in enumerate(SIZES) if len(data) + 2 <= size[0]), None)
    if version is None:
        raise ValueError("The text is too long for a QR code of this size")
    room, correction, center = SIZES[version]
    side = 21 + 4 * version
    fixed = _frame(side, center)
    taken = fixed.keys() | _format(side, 0).keys()
    free = []
    for right in (x for x in range(side - 1, 0, -2)):
        right -= right <= 6                       # the timing column is skipped
        upward = (right + 1) & 2 == 0
        for step in range(side):
            y = side - 1 - step if upward else step
            free += [(x, y) for x in (right, right - 1) if (x, y) not in taken]
    bits = "".join(f"{word:08b}" for word in _codewords(data, room, correction)).ljust(len(free), "0")

    def draw(number):
        dark = fixed | _format(side, number)
        for (x, y), bit in zip(free, bits):
            dark[x, y] = (bit == "1") != MASKS[number](x, y)
        return [[dark[x, y] for x in range(side)] for y in range(side)]

    if mask is not None:
        return draw(mask)
    return min(map(draw, range(8)), key=_penalty)
