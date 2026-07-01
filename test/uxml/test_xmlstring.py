# SPDX-FileCopyrightText: 2008-present Uche Ogbuji & Oori Data <info@oori.dev>
#
# SPDX-License-Identifier: Apache-2.0
# Tests for amara.uxml.xmlstring.isxml (pure-Python XML byte-string heuristic)
import pytest

from amara.uxml import isxml as isxml_exported
from amara.uxml import looks_like_xml
from amara.uxml.xmlstring import isxml
from amara.iri.inputsource import inputsource


def test_isxml_is_exported_from_package():
    # `from amara.uxml import isxml` must resolve (was a silently-undefined symbol)
    assert isxml_exported is isxml


def test_plain_utf8_xml():
    assert isxml(b'<?xml version="1.0" encoding="UTF-8"?><root/>')
    assert isxml(b'<root>hi</root>')


def test_leading_whitespace_skipped():
    assert isxml(b'   \n\t <root/>')
    assert isxml(b'\r\n<?xml version="1.0"?><a/>')


def test_non_xml():
    assert not isxml(b'hello world')
    assert not isxml(b'   plain text')
    assert not isxml(b'')
    assert not isxml(b'{ "json": true }')


def test_utf8_bom_stripped():
    assert isxml('﻿<root/>'.encode('utf-8'))


def test_utf16_with_bom():
    assert isxml('<root/>'.encode('utf-16'))  # BOM present → byte order known


def test_utf16_no_bom_needs_xml_declaration():
    # Without a BOM, UTF-16 is only detectable via the leading '<?' signature
    # (matching XML 1.0 Appendix F and the historical C heuristic).
    assert isxml('<?xml version="1.0"?><a/>'.encode('utf-16-le'))
    assert isxml('<?xml version="1.0"?><a/>'.encode('utf-16-be'))
    # A bare '<root/>' in BOM-less UTF-16 is genuinely ambiguous → not detected
    assert not isxml('<root/>'.encode('utf-16-be'))


def test_utf32_with_bom():
    assert isxml('<root/>'.encode('utf-32'))


def test_undecodable_bytes_are_not_xml():
    # A lone high byte is not valid UTF-8 and shouldn't masquerade as XML
    assert not isxml(b'\xff\xfe\xfd\xfc not xml')


def test_str_input_rejected():
    with pytest.raises(TypeError):
        isxml('<root/>')


# --- looks_like_xml: content classification, separate from source acceptability ---

def test_looks_like_xml_bytes_and_str():
    assert looks_like_xml(b'<a/>')
    assert looks_like_xml('  <a/>')
    assert not looks_like_xml(b'abc')
    assert not looks_like_xml('abc')


def test_looks_like_xml_reads_inputsource_without_consuming():
    # A plain string is an acceptable source (content-agnostic) but is NOT xml
    src = inputsource.text('abc')
    assert not looks_like_xml(src)
    assert src.stream.read() == 'abc'  # stream rewound, not consumed

    xsrc = inputsource.text('<a/>')
    assert looks_like_xml(xsrc)
    assert xsrc.stream.read() == '<a/>'


def test_looks_like_xml_on_data_bytes_source():
    src = inputsource.data(b'<a/>')
    assert looks_like_xml(src)
    assert src.stream.read() == b'<a/>'


def test_looks_like_xml_rejects_unknown_type():
    with pytest.raises(TypeError):
        looks_like_xml(1234)


# --- named factories declare intent; acceptability is independent of isxml ---

def test_text_factory_accepts_non_xml_string():
    # The whole point: 'abc' is a valid input source though it isn't XML
    src = inputsource.text('abc')
    assert src.stream.read() == 'abc'
    assert src.iri is None


def test_data_factory_wraps_bytes():
    src = inputsource.data(b'<a/>')
    assert src.stream.read() == b'<a/>'
