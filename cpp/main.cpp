#include <bit>
#include <iostream>
#include <string>
#include <fstream>
#include <variant>
#include <vector>
#include <cstdint>
#include <cstring>
#include <Windows.h>


using namespace std;
using Offset32 = uint32_t;
using Offset16 = uint16_t;

template<typename T>
T read_be(istream& in) {
    static_assert(is_trivially_copyable_v<T>, "T must be trivially copyable");

    T val;
    if (!in.read(reinterpret_cast<char*>(&val), sizeof(T))) {
        throw runtime_error("Failed to read from stream");
    }

    if constexpr (endian::native == endian::little) {
        return byteswap(val);
    }

    return val;
}

struct Tag {
    char value[4];

    bool is(const char* str) const {
        return memcmp(value, str, 4) == 0;
    }
};

// struct __attribute__((packed)) TableRecord {
struct TableRecord {
    Tag tableTag;
    uint32_t checksum;
    Offset32 offset;
    uint32_t length;
};

struct EncodingRecord {
    uint16_t platformID;
    uint16_t encodingID;
    Offset32 subtableOffset;
};

struct CmapFormat4 {
    uint16_t format;
    uint16_t length;
    uint16_t language;
    uint16_t segCountX2;
    uint16_t searchRange;
    uint16_t entrySelector;
    uint16_t rangeShift;
    vector<uint16_t> endCode;
    uint16_t reservedPad;
    vector<uint16_t> startCode;
    vector<int16_t> idDelta;
    vector<uint16_t> idRangeOffset;
    vector<uint16_t> glyphIdArray;

    static CmapFormat4 readFrom(istream& file) {
        CmapFormat4 fmt;

        fmt.format = read_be<uint16_t>(file);
        fmt.length = read_be<uint16_t>(file);
        fmt.language = read_be<uint16_t>(file);
        fmt.segCountX2 = read_be<uint16_t>(file);
        fmt.searchRange = read_be<uint16_t>(file);
        fmt.entrySelector = read_be<uint16_t>(file);
        fmt.rangeShift = read_be<uint16_t>(file);

        size_t segCount = fmt.segCountX2 / 2;

        fmt.endCode.resize(segCount);
        for (auto& val : fmt.endCode) val = read_be<uint16_t>(file);

        fmt.reservedPad = read_be<uint16_t>(file);

        fmt.startCode.resize(segCount);
        for (auto& val : fmt.startCode) val = read_be<uint16_t>(file);

        fmt.idDelta.resize(segCount);
        for (auto& val : fmt.idDelta) val = read_be<int16_t>(file);

        fmt.idRangeOffset.resize(segCount);
        for (auto& val : fmt.idRangeOffset) val = read_be<uint16_t>(file);

        size_t glyphArrayCount = (fmt.length - (16 + segCount * 8)) / 2;

        fmt.glyphIdArray.resize(glyphArrayCount);
        for (auto& val : fmt.glyphIdArray) val = read_be<uint16_t>(file);

        return fmt;
    }
};

struct GlyphFlag {
    bool on_curve_point;
    bool x_short_vector;
    bool y_short_vector;
    bool repeat_flag;
    bool x_is_same_or_positive_x_short_vector;
    bool y_is_same_or_positive_y_short_vector;
    bool overlap_simple;
    bool reserved;

    static GlyphFlag readFrom(istream& file) {
        GlyphFlag flag;
        uint8_t flagByte = read_be<uint8_t>(file);
        flag.on_curve_point = flagByte & 0x01;
        flag.x_short_vector = flagByte & 0x02;
        flag.y_short_vector = flagByte & 0x04;
        flag.repeat_flag = flagByte & 0x08;
        flag.x_is_same_or_positive_x_short_vector = flagByte & 0x10;
        flag.y_is_same_or_positive_y_short_vector = flagByte & 0x20;
        flag.overlap_simple = flagByte & 0x40;
        flag.reserved = flagByte & 0x80;

        return flag;
    }
};

struct Point {
    int16_t x;
    int16_t y;
    bool onCurve;

    Point() : x(0), y(0), onCurve(false) {}
    explicit Point(bool onCurve_) : x(0), y(0), onCurve(onCurve_) {}
};

struct GlyphHeader {
    int16_t numberOfContours;
    int16_t xMin;
    int16_t yMin;
    int16_t xMax;
    int16_t yMax;
};

struct GlyphTable {};

struct Contour {
    vector<Point> points;
    bool overlapSimple = false;
};

struct SimpleGlyphTable : GlyphTable {
    uint16_t instructionLength;
    vector<uint8_t> instructions;
    vector<Contour> contours;
};

template<typename CoordType>
void readCoordinates(
    vector<Contour>& contours, 
    vector<uint16_t> endPtsOfContours, 
    const vector<GlyphFlag>& flags, 
    istream& file, 
    bool GlyphFlag::*short_vector, 
    bool GlyphFlag::*same_or_positive, 
    CoordType Point::*coord_member
);

struct GlyphDataBlock {
    uint32_t codepoint;
    GlyphHeader glyphHeader;
    GlyphTable glyphTable;

    static GlyphDataBlock readBlock(
        istream& file, 
        Offset32 glyfOffset, 
        Offset32 glyphOffset, 
        Offset32 nextGlyphOffset, 
        char32_t char32
    ) {
        GlyphDataBlock glyphDataBlock;
        glyphDataBlock.codepoint = static_cast<uint32_t>(char32);

        // aliasing
        auto& glyphHeader = glyphDataBlock.glyphHeader;
        auto& glyphTable = glyphDataBlock.glyphTable;
        auto& numberOfContours = glyphHeader.numberOfContours;

        file.seekg(glyfOffset + glyphOffset);
        numberOfContours = read_be<int16_t>(file);
        glyphHeader.xMin = read_be<int16_t>(file);
        glyphHeader.yMin = read_be<int16_t>(file);
        glyphHeader.xMax = read_be<int16_t>(file);
        glyphHeader.yMax = read_be<int16_t>(file);

        int endPtsIndex = 0;
        if (numberOfContours > 0) {
            SimpleGlyphTable simpleGlyphTable;
            // aliasing
            auto& instructionLength = simpleGlyphTable.instructionLength;
            auto& instructions = simpleGlyphTable.instructions;
            auto& contours = simpleGlyphTable.contours;

            vector<uint16_t> endPtsOfContours;
            endPtsOfContours.resize(numberOfContours);
            for (auto& val : endPtsOfContours) val = read_be<uint16_t>(file);

            instructionLength = read_be<uint16_t>(file);
            for (auto& val : instructions) val = read_be<uint8_t>(file);

            size_t numPoints = endPtsOfContours.back() + 1;
            uint8_t tempCoor, numRepeat = 0;
            Point repeatPoint;
            GlyphFlag repeatFlag;

            vector<GlyphFlag> flags;

            int pointIndex = 0;
            for (int contourIndex = 0; pointIndex < endPtsOfContours[contourIndex]; ++contourIndex) {
                Contour contour;
                auto& points = contour.points;
                for (; pointIndex <= endPtsOfContours[contourIndex]; ++pointIndex) {
                    if (numRepeat > 0) {
                        points.push_back(repeatPoint);
                        flags.push_back(repeatFlag);
                        --numRepeat;
                    }
                    else {
                        GlyphFlag flag = GlyphFlag::readFrom(file);
                        flags.push_back(flag);
                        points.emplace_back(flag.on_curve_point);
                        if (flag.overlap_simple) contour.overlapSimple = true;
                        if (flag.repeat_flag) {
                            numRepeat = read_be<uint8_t>(file);
                            repeatPoint = points.back();
                            repeatFlag = flags.back();
                        }
                    }
                }
                contours.push_back(contour);
            }

            readCoordinates(contours, endPtsOfContours, flags, file, 
                &GlyphFlag::x_short_vector, 
                &GlyphFlag::x_is_same_or_positive_x_short_vector, 
                &Point::x);

            readCoordinates(contours, endPtsOfContours, flags, file, 
                &GlyphFlag::y_short_vector, 
                &GlyphFlag::y_is_same_or_positive_y_short_vector, 
                &Point::y);
            
            glyphTable = simpleGlyphTable;
        }
        return glyphDataBlock;
    }
};

struct GlyfTable {
    vector<GlyphDataBlock> glyphDataBlock;
};

int getGlyphId(char32_t character, CmapFormat4 format4);

char32_t getFirstChar(const string& input);

int main() {
    // Set console to UTF-8
    SetConsoleOutputCP(CP_UTF8);
    SetConsoleCP(CP_UTF8);

    // read in the font file
    const string filename = "C:\\Users\\baoer\\OneDrive\\Desktop\\classes\\Programming\\Font\\simkai.ttf";
    ifstream file(filename, ios::binary | ios::ate);
    if (!file) {
        cerr <<  "Failed to open file: " << filename << endl;
        return 1;
    }

    // read table directory
    file.seekg(4, ios::beg);

    uint16_t numTables = read_be<uint16_t>(file);
    cout << "numTables: " << numTables << endl;

    // read table records
    file.seekg(6, ios::cur);

    Offset32 cmapOffset, headOffset, locaOffset, glyfOffset;
    vector<TableRecord> tableRecord(numTables);
    for (int i = 0; i < numTables; ++i) {
        TableRecord& record = tableRecord[i];

        file.read(record.tableTag.value, 4);
        record.checksum = read_be<uint32_t>(file);
        record.offset = read_be<Offset32>(file);
        record.length = read_be<uint32_t>(file);
        if (record.tableTag.is("cmap")) {
            cmapOffset = record.offset;
        } else if (record.tableTag.is("head")) {
            headOffset = record.offset;
        } else if (record.tableTag.is("loca")){
            locaOffset = record.offset;
        } else if (record.tableTag.is("glyf")) {
            glyfOffset = record.offset;
        }
    }

    // read indexToLocFormat in head table
    constexpr Offset32 indexToLocFormatOffset = 50;
    file.seekg(headOffset + indexToLocFormatOffset);
    int16_t indexToLocFormat = read_be<int16_t>(file);
    int locaEntrySize;
    if (indexToLocFormat) locaEntrySize = 4;
    else locaEntrySize = 2;

    // read cmap
    file.seekg(cmapOffset + 2);
    uint16_t numEncodingTables = read_be<uint16_t>(file);

    Offset32 format4Offset;
    vector<EncodingRecord> encodingRecord(numEncodingTables);
    for (int i = 0; i < numEncodingTables; ++i) {
        EncodingRecord& record = encodingRecord[i];

        record.platformID = read_be<uint16_t>(file);
        record.encodingID = read_be<uint16_t>(file);
        record.subtableOffset = read_be<Offset32>(file);
        if (record.platformID == 3 && record.encodingID == 1) {
            format4Offset = record.subtableOffset;
        }
    }

    // read format4
    file.seekg(cmapOffset + format4Offset);
    auto format4 = CmapFormat4::readFrom(file);

// liu = 0x5218;
// heng = 0x6052;
// yi = 0x4E00;

    const string prompt = "Enter a char (q to quit): ";
    char32_t inputChar = promptForChar(prompt);
    cout << "code point: " << static_cast<uint32_t>(inputChar) << endl;

    int16_t glyphId;
    Offset32 glyphOffset, nextGlyphOffset;
    GlyfTable glyfTable;
    while (inputChar != 'q') {
        // read loca
        glyphId = getGlyphId(inputChar, format4);

        glyphOffset = getGlyphOffset(file, locaOffset, glyphId, locaEntrySize);
        nextGlyphOffset = getGlyphOffset(file, locaOffset, glyphId + 1, locaEntrySize);

        // read glyf
        GlyphDataBlock glyphDataBlock = GlyphDataBlock:: readBlock(file, glyfOffset, glyphOffset, nextGlyphOffset, inputChar);

        for (auto& glyphDataBlock.glyphTable) {
            cout << endl;
        }
        // cout << "[[";
        // endPtsIndex = 0;
        // for (int i = 0; i < numPoints; ++i) {
        //     cout << "(" << points[i].x << ", " << points[i].y << ", " << points[i].onCurve << ")";
        //     if (i == endPtsOfContours[endPtsIndex]) {
        //         ++endPtsIndex;
        //         if (endPtsIndex == endPtsOfContours.size()) {
        //             cout << "]]" << endl;
        //         } else cout << "], [";
        //     } else cout << ", ";
        // }
        inputChar = promptForChar(prompt);
        cout << "code point: " << static_cast<uint32_t>(inputChar) << endl;
    }

    return 0;
}

char32_t promptForChar(string prompt) {
    cout << prompt;
    string line;
    getline(cin, line);
    return getFirstChar(line);
}

int getGlyphId(char32_t character, CmapFormat4 format4) {
        int32_t codepoint = static_cast<int32_t>(character);
        size_t segCount = format4.segCountX2 / 2;

        int16_t start, end, i;
        start = 0;
        end = segCount;
        i = (start + end) / 2;
        while (end > start + 1) {
            if (codepoint > format4.endCode[i]) start = i;
            else if (codepoint < format4.endCode[i]) end = i;
            else break;
            i = (start + end) / 2;
        }
        if (format4.endCode[start] >= codepoint) i = start;
        else if (format4.endCode[end] >= codepoint) i = end;
        else {
            throw invalid_argument("This charactor's code point is greater than all endCode.");
        }

        if (format4.startCode[i] > codepoint) {
            throw invalid_argument("No segment matches the charactor's code point.");
        }

        int glyphId;
        if (format4.idRangeOffset[i] == 0) {
            glyphId = (((codepoint + format4.idDelta[i]) % 65536) + 65536) % 65536;
        }
        else {
            glyphId = *(format4.idRangeOffset[i]/2
            + (codepoint - format4.startCode[i])
            + &format4.idRangeOffset[i]);
        }

        return glyphId;
}

template<typename CoordType>
void readCoordinates(vector<Contour>& contours, 
                     const vector<uint16_t> endPtsOfContours, 
                     const vector<GlyphFlag>& flags, 
                     istream& file, 
                     bool GlyphFlag::*short_vector, 
                     bool GlyphFlag::*same_or_positive, 
                     CoordType Point::*coord_member) 
{
    int pointIndex = 0;
    Point previousPoint;  
    for (auto& contour : contours) {
        for (auto& point : contour.points) {
            if (flags[pointIndex].*short_vector) {
                uint8_t delta = read_be<uint8_t>(file);
                if (flags[pointIndex].*same_or_positive) {
                    if (pointIndex == 0) point.*coord_member = delta;
                    else point.*coord_member = previousPoint.*coord_member + delta;
                } else {
                    if (pointIndex == 0) point.*coord_member = -delta;
                    else point.*coord_member = previousPoint.*coord_member - delta;
                }
            } else {
                if (flags[pointIndex].*same_or_positive) {
                    if (pointIndex == 0) point.*coord_member = 0;
                    else point.*coord_member = previousPoint.*coord_member;
                } else {
                    int16_t delta = read_be<int16_t>(file);
                    if (pointIndex == 0) point.*coord_member = delta;
                    else point.*coord_member = previousPoint.*coord_member + delta;
                }
            }
            previousPoint = point;
            ++pointIndex;
        }
    }
}

// Function to decode first UTF-8 codepoint
char32_t getFirstChar(const string& input) {
    const unsigned char* bytes = reinterpret_cast<const unsigned char*>(input.c_str());

    if (bytes[0] < 0x80) {
        // 1-byte ASCII
        return bytes[0];
    } else if ((bytes[0] & 0xE0) == 0xC0) {
        // 2-byte
        return ((bytes[0] & 0x1F) << 6) |
               (bytes[1] & 0x3F);
    } else if ((bytes[0] & 0xF0) == 0xE0) {
        // 3-byte
        return ((bytes[0] & 0x0F) << 12) |
               ((bytes[1] & 0x3F) << 6) |
               (bytes[2] & 0x3F);
    } else if ((bytes[0] & 0xF8) == 0xF0) {
        // 4-byte
        return ((bytes[0] & 0x07) << 18) |
               ((bytes[1] & 0x3F) << 12) |
               ((bytes[2] & 0x3F) << 6) |
               (bytes[3] & 0x3F);
    } else {
        // Invalid UTF-8
        return 0xFFFD; // Replacement character
    }
}

Offset32 getGlyphOffset(istream& file, Offset32 locaOffset, int glyphId, int locaEntrySize) {
    file.seekg(locaOffset + glyphId * locaEntrySize);
    if (locaEntrySize == 2) {
        return static_cast<Offset32>(read_be<Offset16>(file));
    } else {
        return read_be<Offset32>(file);
    }
}