# SPDX-FileCopyrightText: 2008-present Uche Ogbuji & Oori Data <info@oori.dev>
#
# SPDX-License-Identifier: Apache-2.0
# amara.uxml.xmlstring
'''
XML-specific byte-string heuristics.

Pure-Python port of the historical `cxmlstring` C extension. It is the default
implementation; an optional compiled accelerator (`amara.cmodules.cxmlstring`)
can shadow it when built, but for a check that runs once per input source the
Python version (~200ns/call) is more than fast enough — see the package note.
'''

# XML 1.0 whitespace (S production): tab, LF, CR, space
_XMLSPACE = frozenset((0x09, 0x0A, 0x0D, 0x20))

# First-four-byte signatures that, per XML 1.0 Appendix F (encoding autodetection),
# already imply the document opens with '<' or '<?xml' — no decoding needed.
_XML_SIGNATURES = frozenset((
    0x3C3F786D,  # '<?xm'           UTF-8 / ASCII / compatible
    0x003C003F,  # '<?'             UTF-16BE, no BOM
    0x3C003F00,  # '<?'             UTF-16LE, no BOM
    0x4C6FA794,  # '<?xm'           EBCDIC
    0x0000003C,  # '<'              UCS-4, big-endian (1234)
    0x3C000000,  # '<'              UCS-4, little-endian (4321)
    0x00003C00,  # '<'              UCS-4, unusual (2143)
    0x003C0000,  # '<'              UCS-4, unusual (3412)
))

# Four-byte BOMs flagging a UTF-32 family encoding
_UTF32_BOMS = frozenset((0x0000FEFF, 0xFFFE0000, 0x0000FFFE, 0xFEFF0000))


def isxml(data: bytes) -> bool:
    '''
    Heuristic: do these bytes look like a (possibly well-formed) XML document?

    Follows the encoding-guessing rules in XML 1.0 Appendix F: sniff the encoding
    from the first four bytes (BOM / UTF-16 / UTF-32 / EBCDIC), decode, skip
    leading XML whitespace, and require the first real character to be '<'.

    `data` must be a bytes-like object, not str — mirroring the historical C API.

    >>> isxml(b'<?xml version="1.0"?><a/>')
    True
    >>> isxml(b'   \\n <root/>')
    True
    >>> isxml(b'not xml')
    False
    '''
    if not isinstance(data, (bytes, bytearray)):
        raise TypeError(f'isxml expects a bytes-like object, got {type(data).__name__}')

    encoding = 'utf-8'  # XML default when no BOM/declaration says otherwise
    if len(data) >= 4:
        ch = (data[0] << 24) | (data[1] << 16) | (data[2] << 8) | data[3]
        if ch in _XML_SIGNATURES:
            return True
        if ch in _UTF32_BOMS:
            encoding = 'utf-32'  # codec consumes the BOM and picks byte order
        elif (ch & 0xFFFFFF00) == 0xEFBBBF00:
            encoding, data = 'utf-8', data[3:]  # strip UTF-8 BOM (Python keeps it otherwise)
        elif (ch & 0xFFFF0000) in (0xFEFF0000, 0xFFFE0000):
            encoding = 'utf-16'  # codec consumes the BOM and picks byte order

    try:
        text = data.decode(encoding)
    except (UnicodeDecodeError, LookupError):
        # Autodetected encoding doesn't fit → not parseable as XML
        return False

    first = next((c for c in text if ord(c) not in _XMLSPACE), '')
    return first == '<'
