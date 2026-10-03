import io
import json

from PIL import Image
import pytest

from leaflab.quality.judging import write_packet


def preview():
    image = Image.new('RGB', (48, 36), 'green')
    exif = Image.Exif()
    exif[270] = 'private disease label and source filename'
    stream = io.BytesIO()
    image.save(stream, format='JPEG', exif=exif)
    return stream.getvalue()


def pool():
    return [dict(judgment_id='Q01_N01', query_id='Q01', text='green leaves with visible veins',
                 predicates=['green leaf', 'visible veins'], condition='R', similarity=0.9,
                 source='plantvillage', item_id='private', rank=1)]


def test_packet_has_only_neutral_fields_and_metadata_free_pixels(tmp_path):
    destination = tmp_path / 'neutral'
    result = write_packet(pool(), lambda _: preview(), destination)
    record = json.loads((destination / 'packet.json').read_text())
    assert result['image_count'] == 1
    assert set(record['items'][0]) == {'judgment_id', 'query_id', 'text', 'predicates', 'image', 'display_size'}
    assert not any(word in (destination / 'packet.json').read_text() for word in ('private', 'plantvillage', 'similarity', 'condition'))
    with Image.open(destination / 'Q01_N01.jpg') as image:
        assert image.size == (48, 36)
        assert not image.getexif()


def test_existing_packet_refuses_before_reading_images(tmp_path):
    destination = tmp_path / 'neutral'
    destination.mkdir()
    with pytest.raises(ValueError, match='exists'):
        write_packet(pool(), lambda _: pytest.fail('reader called'), destination)


def test_unsafe_or_duplicate_id_refused_before_creation(tmp_path):
    rows = pool()
    rows[0]['judgment_id'] = '../private'
    with pytest.raises(ValueError):
        write_packet(rows, lambda _: pytest.fail('reader called'), tmp_path / 'neutral')
    assert not (tmp_path / 'neutral').exists()
    with pytest.raises(ValueError):
        write_packet(pool() * 2, lambda _: pytest.fail('reader called'), tmp_path / 'neutral')


def test_bound_failure_retains_incomplete_packet_without_fake_judgments(tmp_path):
    destination = tmp_path / 'neutral'
    with pytest.raises(ValueError, match='size'):
        write_packet(pool(), lambda _: preview(), destination, maximum_bytes=1)
    assert destination.exists()
    assert not (destination / 'packet.json').exists()
