from dataclasses import dataclass
import struct

@dataclass
class MaxpTable:
    version: int
    num_glyphs: int
    max_points: int
    max_contours: int
    max_composite_points: int
    max_composite_contours: int
    max_zones: int
    max_twilight_points: int
    max_storage: int
    max_function_defs: int
    max_instruction_defs: int
    max_stack_elements: int
    max_size_of_instructions: int
    max_component_elements: int
    max_component_depth: int

def read_maxp(f, offset):
    f.seek(offset)
    data = f.read(4)
    if len(data) < 4:
        raise EOFError("End of file reached")
    major_version, minor_versions = struct.unpack(">HBx", data)

    minor_version = (minor_versions >> 4) * 10 + minor_versions & 0x0F
    version = major_version + minor_version / 10 ** (minor_version // 10 + 1)

    if version == 0.5:
        data = f.read(2)
        if len(data) < 2:
            raise EOFError("End of file reached")
        num_glyphs = struct.unpack(">H", data)
        maxp_table = MaxpTable(version, num_glyphs)

    elif version == 1.0:
        data = f.read(28)
        data = struct.unpack(">HHHHHHHHHHHHHH", data)
        maxp_table = MaxpTable(version, *data)

    return maxp_table
