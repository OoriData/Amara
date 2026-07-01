# SPDX-FileCopyrightText: 2008-present Uche Ogbuji & Oori Data <info@oori.dev>
#
# SPDX-License-Identifier: Apache-2.0
# amara.uxml
'''
Parse an input source with MicroXML (or full XML) into an Amara 3 tree

>>> from amara.uxml import parse
>>> top = parse('<a><b i="1.1">+2+</b></a>')

Warning: if you pass a string, make sure it's a byte string,
not a Unicode object. You might also want to wrap it with
amara.iri.inputsource.text if it's not obviously XML
(to avoid e.g. its getting confused for a file name)
'''

from amara.uxml import tree
from amara.uxml.xmlstring import looks_like_xml as looks_like_xml

TB = tree.treebuilder()
parse = TB.parse


# `isxml` byte-string heuristic: prefer the optional compiled accelerator, but
# always fall back to the pure-Python implementation so the symbol is defined.
try:
    from amara.cmodules.cxmlstring import isxml as isxml  # optional C accelerator (not built by default)
except ImportError:
    from amara.uxml.xmlstring import isxml as isxml

