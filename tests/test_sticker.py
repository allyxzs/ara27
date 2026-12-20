"""Functional sticker tests (Pillow is a declared dependency)."""
import ast
import io
import unittest
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]


def load_sticker():
    source = (ROOT / "ara27" / "services.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "sticker"]
    ns = {"io": io, "Image": Image, "ImageOps": ImageOps}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "services.py", "exec"), ns)
    return ns["sticker"]


def png_bytes(size, color):
    out = io.BytesIO()
    Image.new("RGBA", size, color).save(out, format="PNG")
    return out.getvalue()


class StickerTests(unittest.TestCase):
    def test_output_is_512_webp_under_cap(self):
        result = load_sticker()(png_bytes((800, 400), (255, 0, 0, 255)))
        self.assertLessEqual(len(result), 100_000)
        with Image.open(io.BytesIO(result)) as image:
            self.assertEqual(image.format, "WEBP")
            self.assertEqual(image.size, (512, 512))

    def test_small_image_is_centered_on_transparent_canvas(self):
        result = load_sticker()(png_bytes((10, 10), (0, 255, 0, 255)))
        with Image.open(io.BytesIO(result)) as image:
            rgba = image.convert("RGBA")
            self.assertEqual(rgba.getpixel((0, 0))[3], 0)
            self.assertGreater(rgba.getpixel((256, 256))[1], 200)


if __name__ == "__main__":
    unittest.main()
