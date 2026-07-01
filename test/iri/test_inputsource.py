import io  # noqa: E401
import os
import inspect
# import sys  # noqa: F401
# import warnings  # noqa: F401
# from amara import iri  # noqa: F401
from amara.iri.inputsource import inputsource, factory, inputsourcetype
# from amara.iri import IriError  # noqa: F401
def module_path(local_function):
   ''' returns the module path without the use of __file__.  Requires a function defined 
   locally in the module.
   from http://stackoverflow.com/questions/729583/getting-file-path-of-imported-module'''
   return os.path.abspath(inspect.getsourcefile(local_function))

#hack to locate test resource (data) files regardless of from where pytest was run
RESOURCEPATH = os.path.normpath(os.path.join(module_path(lambda _: None), '../../resource/'))


def test_string_is():
    inp = inputsource('abc')
    assert inp.stream.__class__ == io.StringIO
    assert inp.iri is None
    assert inp.stream.read() == 'abc'


def test_factory_string_is():
    inpl = factory('abc')
    for inp in inpl:
        assert inp.stream.__class__ == io.StringIO
        assert inp.iri is None
        assert inp.stream.read() == 'abc'


def test_stringlist_is():
    inpl = factory(['abc', 'def', 'ghi'])
    inp = inpl[0]
    assert inp.stream.__class__ == io.StringIO
    assert inp.iri is None
    assert inp.stream.read() == 'abc'
    inp = inpl[1]
    assert inp.stream.__class__ == io.StringIO
    assert inp.iri is None
    assert inp.stream.read() == 'def'
    inp = inpl[2]
    assert inp.stream.__class__ == io.StringIO
    assert inp.iri is None
    assert inp.stream.read() == 'ghi'


def test_file_is():
    fname = os.path.join(RESOURCEPATH, 'spam.txt')
    inp = inputsource(open(fname))
    assert inp.iri is None
    assert inp.stream.read() == 'monty\n'


def test_factory_file_is():
    fname = os.path.join(RESOURCEPATH, 'spam.txt')
    inpl = factory(open(fname))
    for inp in inpl:
        assert inp.iri is None
        assert inp.stream.read() == 'monty\n'


def test_stringio_is():
    inp = inputsource(io.StringIO('abc'))
    assert inp.iri is None
    assert inp.stream.read() == 'abc'


def test_bytesio_is():
    inp = inputsource(io.BytesIO('abc'.encode('utf-8')))
    assert inp.iri is None
    assert inp.stream.read() == b'abc'


def test_filelist_is():
    files = [ open(os.path.join(RESOURCEPATH, f)) for f in ('spam.txt', 'eggs.txt') ]
    inpl = factory(files)
    inp = inpl[0]
    assert inp.iri is None
    assert inp.stream.read() == 'monty\n'
    inp = inpl[1]
    assert inp.iri is None
    assert inp.stream.read() == 'python\n'


# --- opt-in source-kind detection (detect=True), gated off by default ---

def test_detect_off_treats_existing_path_as_content():
    # Default (detect=False): a string is literal content even if a file of that
    # name exists — acceptability never depends on filesystem/content guessing.
    fname = os.path.join(RESOURCEPATH, 'spam.txt')
    inp = inputsource(fname)
    assert inp.stream.read() == fname  # the path string itself, not the file's bytes


def test_detect_opens_existing_file():
    fname = os.path.join(RESOURCEPATH, 'spam.txt')
    inp = inputsource(fname, detect=True)
    assert inp.stream.read() == b'monty\n'  # opened (streamopenmode defaults to 'rb')
    assert inp.iri is not None


def test_detect_literal_content_when_not_file_or_uri():
    inp = inputsource('<a/>', detect=True)
    assert inp.stream.read() == '<a/>'
    assert inp.iri is None


def test_detect_sourcetype_classification():
    # Pure classification (no network): URI vs existing file vs literal content
    fname = os.path.join(RESOURCEPATH, 'spam.txt')
    assert inputsource._detect_sourcetype('http://example.org/x') == inputsourcetype.iri
    assert inputsource._detect_sourcetype('urn:isbn:1') == inputsourcetype.iri
    assert inputsource._detect_sourcetype(fname) == inputsourcetype.filename
    assert inputsource._detect_sourcetype('<a/>') == inputsourcetype.string
    assert inputsource._detect_sourcetype('just some text') == inputsourcetype.string


def test_zip_is():
    zf = open(os.path.join(RESOURCEPATH, 'speggs.zip'), 'rb')
    inpl = factory(zf, zipcheck=True)
    inp = next(inpl)
    assert inp.iri is None
    assert inp.stream.read() == b'python\n'
    inp = next(inpl)
    assert inp.iri is None
    assert inp.stream.read() == b'monty\n'

