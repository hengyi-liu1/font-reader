from dataclasses import dataclass, replace
from typing import Self
import struct

@dataclass
class GlyphHeader:
    number_of_contours: int
    x_min: int
    y_min: int
    x_max: int
    y_max: int

    @classmethod
    def from_bytes(cls, data: bytes) -> Self:
        if len(data) != 10:
            raise ValueError(f"Expected 10 bytes, got {len(data)}")
        return cls(*struct.unpack(">5h", data))

@dataclass
class SimpleGlyphFlag:
    ON_CURVE_POINT: bool
    X_SHORT_VECTOR: bool
    Y_SHORT_VECTOR: bool
    REPEAT_FLAG: bool
    X_IS_SAME_OR_POSITIVE_X_SHORT_VECTOR: bool
    Y_IS_SAME_OR_POSITIVE_Y_SHORT_VECTOR: bool
    OVERLAP_SIMPLE: bool
    Reserved: bool = False

    @classmethod
    def from_byte(cls, flag_byte: bytes) -> Self:
        if len(flag_byte) != 1:
            raise ValueError("flag_byte must be exactly one byte")

        flag_int = flag_byte[0]

        return cls(
            ON_CURVE_POINT = bool(flag_int & 0x01),
            X_SHORT_VECTOR = bool(flag_int & 0x02),
            Y_SHORT_VECTOR = bool(flag_int & 0x04),
            REPEAT_FLAG = bool(flag_int & 0x08),
            X_IS_SAME_OR_POSITIVE_X_SHORT_VECTOR = bool(flag_int & 0x10),
            Y_IS_SAME_OR_POSITIVE_Y_SHORT_VECTOR = bool(flag_int & 0x20),
            OVERLAP_SIMPLE = bool(flag_int & 0x40),
            Reserved = bool(flag_int & 0x80), 
        )

@dataclass
class SimpleGlyphTable:
    end_pts_of_contours: list[int] | None
    instruction_length: int
    instructions: list[int]
    flags: list[SimpleGlyphFlag] | None
    x_coordinates: list[int] | None
    y_coordinates: list[int] | None

    @classmethod
    def from_required(
            cls, 
            instruction_length: int, 
            instructions: list[int],
        ) -> Self:
        return cls(
            end_pts_of_contours=None,
            instruction_length=instruction_length,
            instructions=instructions,
            flags=None,
            x_coordinates=None,
            y_coordinates=None,
        )


@dataclass
class CompositeGlyphTable:
    # TODO
    pass

@dataclass
class GlyphDataBlock:
    glyph_header: GlyphHeader | None
    glyph_table: SimpleGlyphTable | CompositeGlyphTable | None

@dataclass
class GlyfTable:
    glyph_data_blocks: list[GlyphDataBlock]

def read_glyf(f, offset, length, num_glyphs, offsets):
    f.seek(offset)
    glyf_table_data = f.read(length)

    glyph_data_blocks = []
    for i in range(num_glyphs):
        data = glyf_table_data[offsets[i] : offsets[i + 1]]
        glyph_length = offsets[i + 1] - offsets[i]
        pos = 0
        if glyph_length == 0:
            glyph_header = None
            number_of_contours = 0
        else:
            glyph_header = GlyphHeader.from_bytes(data[pos : pos + 10])
            pos += 10
            number_of_contours = glyph_header.number_of_contours

        if number_of_contours > 0:     # Simple Glyph
            end_pts_of_contours = list(
                struct.unpack(
                    f">{number_of_contours}H", 
                    data[pos : pos + 2 * number_of_contours], 
                )
            )
            pos += 2 * number_of_contours

            instruction_length = int.from_bytes(
                data[pos : pos + 2], byteorder="big", signed=False
            )
            pos += 2

            instructions = list(
                struct.unpack(
                    f">{instruction_length}B", 
                    data[pos: pos + instruction_length], 
                )
            )

            flags = []
            num_points = end_pts_of_contours[-1] + 1
            counter = 0
            while counter < num_points:
                flag_byte = data[pos : pos + 1]
                pos += 1
                simple_glyph_flag = SimpleGlyphFlag.from_byte(flag_byte)
                flags.append(simple_glyph_flag)
                counter += 1

                if simple_glyph_flag.REPEAT_FLAG:
                    repeat_data = data[pos : pos + 1]
                    pos += 1
                    num_repeat = int.from_bytes(
                        repeat_data, byteorder='big', signed=False
                    )
                    for i in range(num_repeat):
                        flags.append(replace(simple_glyph_flag))
                    counter += num_repeat

            x_coordinates = [0]
            for i in range(num_points):
                if flags[i].X_SHORT_VECTOR:
                    delta_x_abs_value = int.from_bytes(
                        data[pos: pos + 1], byteorder="big", signed=False
                    )
                    pos += 1
                    delta_x = (-1) ** (flags[i].X_IS_SAME_OR_POSITIVE_X_SHORT_VECTOR + 1) * delta_x_abs_value
                    x = x_coordinates[i] + delta_x
                elif flags[i].X_IS_SAME_OR_POSITIVE_X_SHORT_VECTOR:
                    x = x_coordinates[i]
                else:
                    delta_x = int.from_bytes(data[pos : pos + 2], byteorder="big", signed=True)
                    pos += 2
                    x = x_coordinates[i] + delta_x
                x_coordinates.append(x)
            x_coordinates = x_coordinates[1:]

            y_coordinates = [0]
            for i in range(num_points):
                if flags[i].Y_SHORT_VECTOR:
                    delta_y_abs_value = int.from_bytes(data[pos: pos + 1], byteorder="big", signed=False)
                    pos += 1
                    delta_y = (-1) ** (flags[i].Y_IS_SAME_OR_POSITIVE_Y_SHORT_VECTOR + 1) * delta_y_abs_value
                    y = y_coordinates[i] + delta_y
                elif flags[i].Y_IS_SAME_OR_POSITIVE_Y_SHORT_VECTOR:
                    y = y_coordinates[i]
                else:
                    delta_y = int.from_bytes(data[pos : pos + 2], byteorder="big", signed=True)
                    pos += 2
                    y = y_coordinates[i] + delta_y
                y_coordinates.append(y)
            y_coordinates = y_coordinates[1:]

            simple_glyph_table = SimpleGlyphTable(
                end_pts_of_contours, 
                instruction_length, 
                instructions, 
                flags, 
                x_coordinates, 
                y_coordinates, 
            )
            glyph_table = simple_glyph_table

        elif number_of_contours < 0:    # Composite Glyph
            # TODO
            raise Exception("TODO")

        elif number_of_contours == 0:
            if pos < glyph_length:
                instruction_length = int.from_bytes(
                    data[pos : pos + 2], byteorder="big", signed=False
                )
                pos += 2

                instructions = list(
                    struct.unpack(
                        f">{instruction_length}B", 
                        data[pos: pos + instruction_length], 
                    )
                )
                glyph_table = SimpleGlyphTable.from_required(instruction_length, instructions)
            elif pos == glyph_length:
                glyph_table = None
            else:
                raise ValueError(f"Too many bytes read. Expected: {glyph_length}, actual: {pos}")

        glyph_data_blocks.append(GlyphDataBlock(glyph_header, glyph_table))

    return GlyfTable(glyph_data_blocks)
