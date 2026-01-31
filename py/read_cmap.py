from dataclasses import dataclass
import struct

@dataclass
class EncodingRecord:
    platform_id: int
    encoding_id: int
    subtable_offset: int

@dataclass
class CmapHeader:
    version: int
    num_tables: int
    encoding_records: list[EncodingRecord]

@dataclass
class CmapSubtable:
    pass

@dataclass
class Format4(CmapSubtable):
    format: int
    length: int
    language: int
    seg_count_x_2: int
    search_range: int
    entry_selector: int
    range_shift: int
    end_code: list[int]
    reserved_pad: int
    start_code: list[int]
    id_delta: list[int]
    id_range_offset: list[int]
    glyph_id_array: list[int]

@dataclass
class CmapTable:
    cmap_header: CmapHeader
    encoding_tables: list[CmapSubtable]

def read_cmap(f, offset, cmap_length):
    f.seek(offset)
    cmap_data = f.read(cmap_length)
    pos = 0

    version, num_tables = struct.unpack(">2H", cmap_data[pos:pos + 4])
    pos += 4
    unpacked = struct.unpack(f">{"HHI" * num_tables}", cmap_data[pos:pos + num_tables * 8])
    pos += num_tables * 8
    encoding_records = [EncodingRecord(*unpacked[i:i+3]) for i in range(0, len(unpacked), 3)]
    cmap_header = CmapHeader(version, num_tables, encoding_records)

    encoding_tables = []
    for record in encoding_records:
        if record.platform_id == 3:
            if record.encoding_id == 1:
                format4 = read_format4(f, offset + record.subtable_offset)
                encoding_tables.append(format4)

    return CmapTable(cmap_header, encoding_tables)

def read_format4(f, offset):
    f.seek(offset)
    format, length = struct.unpack(">2H", f.read(4))
    format4_bytes = f.read(length - 4)
    pos = 0

    (
        language, 
        seg_count_x_2, 
        search_range, 
        entry_selector, 
        range_shift, 
    ) = struct.unpack(">5H", format4_bytes[pos:pos + 10])
    pos += 10
    if seg_count_x_2 % 2 != 0:
        raise ValueError(f"seg_count_x_2({seg_count_x_2}) is not even")
    seg_count = seg_count_x_2 // 2
    unpacked = struct.unpack(f">{seg_count}H", format4_bytes[pos:pos + seg_count * 2])
    pos += seg_count * 2
    end_code = [unpacked[i] for i in range(len(unpacked))]
    if end_code[-1] != 0xFFFF:
        raise ValueError(f"Expected end characterCode for the last segment to be 0xFFFF, got {end_code[-1]}")

    reserved_pad = int.from_bytes(format4_bytes[pos:pos + 2], byteorder="big", signed=False)
    pos += 2
    if reserved_pad != 0:
        raise ValueError(f"Expected reserved_pad to be 0, got {reserved_pad}")

    unpacked = struct.unpack(f">{seg_count}H", format4_bytes[pos:pos + seg_count * 2])
    pos += seg_count * 2
    start_code = [unpacked[i] for i in range(len(unpacked))]

    unpacked = struct.unpack(f">{seg_count}h", format4_bytes[pos:pos + seg_count * 2])
    pos += seg_count * 2
    id_delta = [unpacked[i] for i in range(len(unpacked))]

    unpacked = struct.unpack(f">{seg_count}H", format4_bytes[pos:pos + seg_count * 2])
    pos += seg_count * 2
    id_range_offset = [unpacked[i] for i in range(len(unpacked))]

    glyph_id_array_offset = 16 + 8 * seg_count
    glyph_id_array_byte_length = length - glyph_id_array_offset
    glyph_id_array_count = glyph_id_array_byte_length // 2

    unpacked = struct.unpack(f">{glyph_id_array_count}H", format4_bytes[pos:pos + glyph_id_array_byte_length])
    pos += glyph_id_array_byte_length
    glyph_id_array = [unpacked[i] for i in range(len(unpacked))]

    if pos != length - 4:
        raise ValueError(f"Expected pos to be {length}, got {pos}")

    return Format4(
        format, 
        length, 
        language, 
        seg_count_x_2, 
        search_range, 
        entry_selector, 
        range_shift, 
        end_code, 
        reserved_pad, 
        start_code, 
        id_delta, 
        id_range_offset, 
        glyph_id_array, 
    )
