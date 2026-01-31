from dataclasses import dataclass
import struct

@dataclass
class LocaTable:
    offsets: list[int]

def read_loca(f, offset, length, index_to_loc_format, num_glyphs):
    f.seek(offset)
    offset_size = 2 ** index_to_loc_format * 2
    if (num_glyphs + 1) * offset_size != length:
        raise ValueError(
            f"num_glyphs({num_glyphs}) and index_to_loc_format"
            f"({index_to_loc_format}) conflics with length({length})"
        )
    data = f.read(length)

    fmt = f">{num_glyphs + 1}{"I" if index_to_loc_format else "H"}"
    offsets = list(struct.unpack(fmt, data))

    return LocaTable(offsets)
