"""Invented strings: span integrity, not semantic or image truth."""
import copy
import hashlib

import pytest

from leaflab.assistant.statement_units import (
    StatementError, build_statement_table, validate_statement_table,
)


def test_complete_spans_punctuation_tail_and_residuals():
    raw = 'Leaf?!  Marks; veins, yellow.\n  Tail\t'
    table = build_statement_table(raw)
    assert [u['text'] for u in table['units']] == [
        'Leaf?!', '  Marks; veins, yellow.', '\n  Tail\t']
    assert [u['id'] for u in table['units']] == ['u001', 'u002', 'u003']
    assert table['raw_text_sha256'] == hashlib.sha256(raw.encode()).hexdigest()
    assert validate_statement_table(table, raw) == table
    spans = sorted(table['units'] + table['residuals'], key=lambda s: s['start'])
    assert ''.join(raw[s['start']:s['end']] for s in spans) == raw
    assert build_statement_table('One. \t\n')['residuals'] == [
        dict(start=4, end=7, text=' \t\n')]


def test_unicode_exact_bytes_and_no_abbreviation_repair():
    value = build_statement_table('é Dr. leaf, stem; tail')
    assert [u['text'] for u in value['units']] == ['é Dr.', ' leaf, stem; tail']
    assert value['character_count'] == 22 and value['utf8_bytes'] == 23
    assert build_statement_table('x'*32768)['utf8_bytes'] == 32768
    assert len(build_statement_table('x.'*8)['units']) == 8


@pytest.mark.parametrize('raw,code', [
    (None, 'invalid_text'), (True, 'invalid_text'), ('\ud800', 'invalid_text'),
    ('', 'no_units'), (' \t', 'no_units'), ('x'*32769, 'raw_limit'),
    ('é'*16385, 'raw_limit'), ('x.'*9, 'unit_limit'),
])
def test_bounded_input_without_repair(raw, code):
    with pytest.raises(StatementError) as error:
        build_statement_table(raw)
    assert error.value.code == code and error.value.__context__ is None


@pytest.mark.parametrize('change', ['offset', 'bool', 'id', 'text', 'sha', 'tail', 'extra'])
def test_reconstruction_refuses_tamper(change):
    raw = 'Leaf. Tail'
    table = copy.deepcopy(build_statement_table(raw))
    if change == 'offset': table['units'][0]['end'] = 4
    if change == 'bool': table['units'][0]['start'] = False
    if change == 'id': table['units'][1]['id'] = 'u001'
    if change == 'text': table['units'][0]['text'] = 'Stem.'
    if change == 'sha': table['raw_text_sha256'] = '0'*64
    if change == 'tail': table['units'].pop()
    if change == 'extra': table['extra'] = None
    with pytest.raises(StatementError, match='coverage_invalid'):
        validate_statement_table(table, raw)


def test_builtin_text_only():
    class Text(str):
        pass
    with pytest.raises(StatementError):
        build_statement_table(Text('Leaf.'))
