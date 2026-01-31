from dataclasses import dataclass
from typing import Any
import struct

from read_head import *
from read_maxp import *
from read_loca import *
from read_glyf import *
from read_cmap import *

@dataclass
class TableRecord:
    table_tag: str    # Tag
    checksum: int       # uint32
    offset: int         # Offset32
    length: int         # uint32

@dataclass
class TTFFile:
    sfnt_version: int       # uint32
    num_tables: int         # uint16
    search_range: int       # uint16
    entry_selector: int     # uint16
    range_shift: int        # uint16
    table_records: list[TableRecord]    # TableRecord
    tables: dict[str, Any]  # Font Tables

def read_ttf(filename):
    with open(filename, "rb") as f:
        table_directory = f.read(12)
        (
            sfnt_version, 
            num_tables, 
            search_range, 
            entry_selector, 
            range_shift
        ) = struct.unpack(">I4H", table_directory)

        table_records = []
        table_dic = {}
        for _ in range(num_tables):
            data = f.read(16)
            table_record = TableRecord(*struct.unpack(">4s3I", data))
            table_record.table_tag = table_record.table_tag.decode('ascii')
            table_dic[table_record.table_tag] = table_record
            table_records.append(table_record)

        tables = {}
        if ("head" in table_dic):
            tables["head"] = read_head(f, table_dic["head"].offset)
        if ("maxp" in table_dic):
            tables["maxp"] = read_maxp(f, table_dic["maxp"].offset)
        if ("loca" in table_dic):
            tables["loca"] = read_loca(f, table_dic["loca"].offset, table_dic["loca"].length, tables["head"].index_to_loc_format, tables["maxp"].num_glyphs)
        if ("glyf" in table_dic):
            tables["glyf"] = read_glyf(f, table_dic["glyf"].offset, table_dic["glyf"].length, tables["maxp"].num_glyphs, tables["loca"].offsets)
        if ("cmap" in table_dic):
            tables["cmap"] = read_cmap(f, table_dic["cmap"].offset, table_dic["cmap"].length)
    return TTFFile(*struct.unpack(">I4H", table_directory), table_records, tables)


def get_glyph_id_by_unicode(unicode, cmap_table):
    for subtable in cmap_table.encoding_tables:
        if subtable.format == 4:
            cmap_subtable_format4 = subtable
            break
    end_code = cmap_subtable_format4.end_code
    seg_count = cmap_subtable_format4.seg_count_x_2 // 2
    start_code = cmap_subtable_format4.start_code
    id_range_offset = cmap_subtable_format4.id_range_offset
    id_delta = cmap_subtable_format4.id_delta
    glyph_id_array = cmap_subtable_format4.glyph_id_array

    start = 0
    end = seg_count - 1
    while end >= start + 2:
        index = (start + end) // 2
        if unicode > end_code[index]:
            start = index
        elif unicode < end_code[index]:
            end = index
        else:
            start = index
            end = index
            break

    if unicode <= end_code[start]:
        index = start
    elif unicode <= end_code[end]:
        index = end
    else:
        raise ValueError(f"Expected unicode to be less than or equal to {end_code[end]}, got {unicode}")

    if unicode < start_code[index]:
        raise ValueError(f"Expected unicode to be greater than or equal to {start_code[index]}, got {unicode}")
    print("Char code: " + str(unicode))
    if id_range_offset[index] == 0:
        glyph_id = (unicode + id_delta[index]) % 65536
        if glyph_id < 0:
            glyph_id += 65536
        return glyph_id
    else:
        index = unicode - start_code[index] + id_range_offset[index] // 2 - (seg_count - (index + 1))
        if glyph_id_array[index] == 0:
            return 0
        else:
            return (glyph_id_array[index] + id_delta[index]) % 65536

def get_glyph_by_id(glyph_id, glyf_table):
    glyph_data_block = glyf_table.glyph_data_blocks[glyph_id]
    if type(glyph_data_block.glyph_table) == SimpleGlyphTable:
        end_pts_of_contours = glyph_data_block.glyph_table.end_pts_of_contours
        flags = glyph_data_block.glyph_table.flags
        x_coordinates = glyph_data_block.glyph_table.x_coordinates
        y_coordinates = glyph_data_block.glyph_table.y_coordinates
        num_points = end_pts_of_contours[-1] + 1
        result = []
        contour_counter = 0
        contour = []
        for i in range(num_points):
            if i < end_pts_of_contours[contour_counter]:
                contour.append((x_coordinates[i], y_coordinates[i], flags[i].ON_CURVE_POINT))
            else:
                contour.append((x_coordinates[i], y_coordinates[i], flags[i].ON_CURVE_POINT))
                result.append(contour)
                contour_counter += 1
                contour = []

        return result

    elif type(glyph_data_block.glyph_table) == CompositeGlyphTable:
        # TODO Implement composite glyph
        pass
    else: # None
        return None


ttf_file = read_ttf("C:\\Users\\baoer\\OneDrive\\Desktop\\classes\\Programming\\Font\\simkai.ttf")
char = input("Enter a character (q to quit): ")
while len(char) != 1:
    char = input("Please enter exactly one character (q to quit): ")
while char != "q":
    glyph_id = get_glyph_id_by_unicode(ord(char), ttf_file.tables["cmap"])
    print("Glyph ID for " + char + " is: " + str(glyph_id))
    result = get_glyph_by_id(glyph_id, ttf_file.tables["glyf"])
    print(result)
    char = input("Enter a character (q to quit): ")
    while len(char) != 1:
        char = input("Please enter exactly one character (q to quit): ")
