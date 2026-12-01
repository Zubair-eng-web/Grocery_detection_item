from app.detection.clip_refine import refine, square_box


def test_square_box_inside_image():
    a, b, c, d = square_box((10, 10, 110, 60), 200, 100)
    assert 0 <= a < c <= 200 and 0 <= b < d <= 100


def test_refine_empty_is_safe():
    assert refine(None, []) == []