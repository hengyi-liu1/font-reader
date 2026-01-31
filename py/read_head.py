from dataclasses import dataclass
import struct

@dataclass
class HeadTable:
    index_to_loc_format: int

def read_head(f, offset):
    f.seek(offset)
    data = f.read(54)
    (index_to_loc_format,) = struct.unpack("> xx xx xxxx xxxx xxxx xx xx xxxxxxxx xxxxxxxx xx xx xx xx xx xx xx h xx", data)
    head_table = HeadTable(index_to_loc_format)
    return head_table
