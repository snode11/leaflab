"""Complete syntactic spans of immutable decoded text, not atomic claims."""
import hashlib
import json

POLICY_ID = 'description_statement_units_v1'


class StatementError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__('Statement units unavailable: '+code+'.')


def _primitive(value):
    if type(value) in (str, int, bool) or value is None:
        return True
    if type(value) is list:
        return all(_primitive(v) for v in value)
    if type(value) is dict:
        return all(type(k) is str and _primitive(v) for k, v in value.items())
    return False


def build_statement_table(text):
    if type(text) is not str:
        raise StatementError('invalid_text')
    raw = None
    try:
        raw = text.encode('utf-8')
    except UnicodeError:
        pass
    if raw is None:
        raise StatementError('invalid_text')
    if len(raw) > 32768:
        raise StatementError('raw_limit')
    digest = hashlib.sha256(raw).hexdigest()
    start = i = 0
    spans = []
    while i < len(text):
        if text[i] in '.!?':
            i += 1
            while i < len(text) and text[i] in '.!?':
                i += 1
            spans.append((start, i))
            start = i
        else:
            i += 1
    if start < len(text):
        spans.append((start, len(text)))
    units, residuals = [], []
    for start, end in spans:
        part = text[start:end]
        if part.strip():
            units.append(dict(id=f'u{len(units)+1:03d}', start=start, end=end,
                              text=part, raw_text_sha256=digest))
        else:
            residuals.append(dict(start=start, end=end, text=part))
    if not units:
        raise StatementError('no_units')
    if len(units) > 8:
        raise StatementError('unit_limit')
    return dict(schema_version=1, policy_id=POLICY_ID, raw_text_sha256=digest,
                character_count=len(text), utf8_bytes=len(raw), units=units, residuals=residuals)


def validate_statement_table(table, text):
    expected = build_statement_table(text)
    # JSON byte equality distinguishes bool from int as well as closing every key.
    if not _primitive(table) or json.dumps(table, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise StatementError('coverage_invalid')
    return expected
