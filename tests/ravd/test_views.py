from __future__ import annotations

from functools import partial

from PIL import Image
import pytest
import torch
import torch.nn.functional as F

from experiments.ravd import views


def test_preprocessing_id_changes_only_the_teacher_sizes():
    expected = (
        "ravd-exif-transpose-rgb-uint8/255-float32;overview+row-major-3x3;"
        "origins=0,1/4,1/2;extent=1/2;left,top=floor;right,bottom=ceil;"
        "direct-square-bilinear-student224-teacher448;"
        "global-bicubic-short448-long=floor-clamp[0,1]-center=round-half-even;"
        "align_corners=False;antialias=True;mean=(0.485, 0.456, 0.406);std=(0.229, 0.224, 0.225)"
    )
    assert views.preprocessing_id(448) == views.PREPROCESSING_ID == expected
    assert views.preprocessing_id(224) == expected.replace("teacher448", "teacher224").replace("short448", "short224")


def test_default_teacher_tensors_match_explicit_448_bit_for_bit():
    image = Image.frombytes("RGB", (11, 7), bytes(range(231)))
    pixels = views.to_float_tensor(image)
    for make_view, source in ((views.teacher_views, image), (views.teacher_center_crop, pixels)):
        default, explicit = make_view(source), make_view(source, 448)
        assert default.dtype == explicit.dtype == torch.float32
        assert torch.equal(default.view(torch.int32), explicit.view(torch.int32))


def test_grid_boxes_odd_dimensions_in_row_order():
    boxes = views.grid_boxes(101, 77)
    assert boxes == [
        (0, 0, 101, 77),
        (0, 0, 51, 39), (25, 0, 76, 39), (50, 0, 101, 39),
        (0, 19, 51, 58), (25, 19, 76, 58), (50, 19, 101, 58),
        (0, 38, 51, 77), (25, 38, 76, 77), (50, 38, 101, 77),
    ]
    for left, top, right, bottom in boxes[1:]:
        assert 2 * (right - left) >= 101
        assert 2 * (bottom - top) >= 77


def test_grid_boxes_single_pixel_and_exact_large_coordinates():
    assert views.grid_boxes(1, 1) == [(0, 0, 1, 1)] * 10
    width = 2**54 + 1
    assert views.grid_boxes(width, 1)[2] == (2**52, 0, 3 * 2**52 + 1, 1)


def test_exif_orientation_6_rotates_the_rgb_pixels(tmp_path):
    sensor = Image.frombytes("RGB", (3, 2), bytes(range(18)))
    exif = Image.Exif()
    exif[274] = 6
    path = tmp_path / "sensor.png"
    sensor.save(path, exif=exif)
    expected = sensor.transpose(Image.Transpose.ROTATE_270)
    actual = views.load_oriented_rgb(path)
    assert actual.mode == "RGB"
    assert actual.size == expected.size == (2, 3)
    assert actual.tobytes() == expected.tobytes()


def test_rgb_conversion_and_uint8_scaling(tmp_path):
    path = tmp_path / "gray.png"
    Image.frombytes("L", (2, 1), bytes([0, 255])).save(path)
    oriented = views.load_oriented_rgb(path)
    assert oriented.mode == "RGB"
    assert oriented.tobytes() == bytes([0, 0, 0, 255, 255, 255])
    rgb = Image.frombytes("RGB", (2, 1), bytes([0, 23, 255, 173, 128, 17]))
    expected = torch.tensor([[[0, 173]], [[23, 128]], [[255, 17]]], dtype=torch.float32) / 255
    torch.testing.assert_close(views.to_float_tensor(rgb), expected, atol=0, rtol=0)


def _pattern(height, width):
    y, x = torch.meshgrid(torch.arange(height), torch.arange(width), indexing="ij")
    return torch.stack((x >= width // 2, y >= height // 2, (x + 3 * y) % 5 < 2)).float()


@pytest.mark.parametrize("size", [7, 32])
def test_direct_view_uses_entire_non_square_box(size):
    tensor = _pattern(21, 45)
    expected = F.interpolate(tensor[None, :, 3:18, 6:40], size=(size, size), mode="bilinear",
                             antialias=True, align_corners=False)[0]
    actual = views.direct_view(tensor, (6, 3, 40, 18), size)
    assert actual.shape == (3, size, size)
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)
    assert actual[0, 0, 0] == 0
    assert actual[1, -1, -1] > 0.99
    assert actual.min() == expected.min() == 0
    assert actual.max() == expected.max()


def test_direct_view_reproduces_exact_bilinear_values_and_unit_interval_endpoints():
    pixels = torch.tensor([0.0, 1.0]).view(1, 2, 1).expand(3, 2, 4).contiguous()
    actual = views.direct_view(pixels, (0, 0, 4, 2), 4)
    expected = torch.tensor([0.0, 0.25, 0.75, 1.0]).view(1, 4, 1).expand(3, 4, 4)
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)
    assert actual.min() == 0 and actual.max() == 1


@pytest.mark.parametrize(("source", "resized", "offset"), [
    ((400, 401), (448, 449), (0, 0)),  # 0.5 rounds to 0
    ((403, 400), (451, 448), (2, 0)),  # 1.5 rounds to 2
    ((300, 302), (448, 450), (0, 1)),  # 450.986... truncates to 450
    ((39, 39), (448, 448), (0, 0)),
])
def test_teacher_center_crop_resizes_clamps_and_uses_rounded_origin(source, resized, offset):
    tensor = _pattern(*source)
    reference = F.interpolate(tensor[None], size=resized, mode="bicubic",
                              antialias=True, align_corners=False)[0]
    assert reference.min() < 0 and reference.max() > 1
    top, left = offset
    expected = reference.clamp(0, 1)[:, top:top + 448, left:left + 448]
    actual = views.teacher_center_crop(tensor)
    assert actual.shape == (3, 448, 448)
    assert actual.min() == 0 and actual.max() == 1
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)


@pytest.mark.parametrize(("make_views", "size"), [(views.student_views, 224), (views.teacher_views, 448)])
def test_all_aligned_views_use_imagenet_normalization(make_views, size):
    image = Image.new("RGB", (19, 11), (17, 128, 241))
    actual = make_views(image)
    assert actual.shape == (10, 3, size, size)
    assert actual.dtype == torch.float32
    mean = torch.tensor([0.485, 0.456, 0.406])
    std = torch.tensor([0.229, 0.224, 0.225])
    constant = (torch.tensor([17, 128, 241]) / 255 - mean) / std
    torch.testing.assert_close(actual, constant[None, :, None, None].expand_as(actual),
                               rtol=0, atol=1e-6)


@pytest.mark.parametrize(("make_views", "size"), [
    (views.student_views, 224), (views.teacher_views, 448), (partial(views.teacher_views, size=224), 224),
])
def test_aligned_view_order_and_full_overview(make_views, size):
    width, height = 8, 4
    image = Image.frombytes("RGB", (width, height), bytes(range(3 * width * height)))
    actual = make_views(image)
    assert actual.shape == (10, 3, size, size)
    pixels = views.to_float_tensor(image)
    boxes = [(0, 0, 8, 4)] + [(x, y, x + 4, y + 2) for y in (0, 1, 2) for x in (0, 2, 4)]
    for i, box in enumerate(boxes):
        expected = views.normalize(views.direct_view(pixels, box, size))
        torch.testing.assert_close(actual[i], expected, rtol=0, atol=0)
