"""Exact integer tile permutations. No resizing, generated pixels or inference."""
import io


def validate_order(order):
    if (type(order) is not list or len(order) != 9
            or any(type(value) is not int for value in order)
            or sorted(order) != list(range(9))):
        raise ValueError('Tile order must be an exact permutation of nine integer source positions')
    return list(order)


def tile_geometry(width, height):
    if (type(width) is not int or type(height) is not int
            or min(width, height) < 96 or width*height > 20_000_000):
        raise ValueError('Tile Lab needs an oriented image at least96 by96 within20 million pixels')
    tw, th = width//3, height//3
    return dict(tile_size=[tw, th], grid_size=[tw*3, th*3],
                grid_bounds=[0, 0, tw*3, th*3],
                omitted_right=width-tw*3, omitted_bottom=height-th*3)


def tile_metadata(order, width, height):
    return dict(tile_order=validate_order(order), **tile_geometry(width, height))


def tile_input(raw, order):
    from PIL import Image, ImageOps
    positions = validate_order(order)
    with Image.open(io.BytesIO(raw)) as opened:
        source = ImageOps.exif_transpose(opened).convert('RGB')
    geometry = tile_geometry(*source.size)
    tw, th = geometry['tile_size']
    output = Image.new('RGB', tuple(geometry['grid_size']))
    for destination, original in enumerate(positions):
        x, y = original % 3*tw, original//3*th
        tile = source.crop((x, y, x+tw, y+th))
        output.paste(tile, (destination % 3*tw, destination//3*th))
    encoded = io.BytesIO()
    output.save(encoded, format='PNG')
    return encoded.getvalue()
