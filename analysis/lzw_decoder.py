"""Minimal pure-Python TIFF-variant LZW decoder.

Only needed if you're decoding these GeoTIFFs in an environment without
GDAL/rasterio/imagecodecs available (e.g. a locked-down sandbox). If you
have rasterio, just use that instead — this exists purely as a
dependency-free fallback and was validated byte-for-byte against a
known-good decode.
"""


def lzw_decode(data: bytes) -> bytes:
    """Decode TIFF-variant LZW-compressed bytes (MSB-first bit packing,
    'early change' code-width bump, matching the TIFF6 spec)."""
    CLEAR = 256
    EOI = 257
    out = bytearray()

    bitpos = 0
    nbits = len(data) * 8

    def read_code(width):
        nonlocal bitpos
        if bitpos + width > nbits:
            return None
        val = 0
        bp = bitpos
        for _ in range(width):
            byte = data[bp // 8]
            bit = 7 - (bp % 8)
            val = (val << 1) | ((byte >> bit) & 1)
            bp += 1
        bitpos += width
        return val

    def init_table():
        table = [bytes([i]) for i in range(256)]
        table.append(None)  # 256 CLEAR
        table.append(None)  # 257 EOI
        return table

    table = init_table()
    code_width = 9
    old_code = None

    while True:
        code = read_code(code_width)
        if code is None or code == EOI:
            break
        if code == CLEAR:
            table = init_table()
            code_width = 9
            old_code = None
            code = read_code(code_width)
            if code is None or code == EOI:
                break
            entry = table[code]
            out.extend(entry)
            old_code = code
            continue
        if code < len(table) and table[code] is not None:
            entry = table[code]
        elif code == len(table):
            entry = table[old_code] + table[old_code][0:1]
        else:
            raise ValueError(f"Bad LZW code {code} table_len={len(table)}")
        out.extend(entry)
        if old_code is not None:
            new_entry = table[old_code] + entry[0:1]
            table.append(new_entry)
            length = len(table)
            if length == 511:
                code_width = 10
            elif length == 1023:
                code_width = 11
            elif length == 2047:
                code_width = 12
        old_code = code
    return bytes(out)
