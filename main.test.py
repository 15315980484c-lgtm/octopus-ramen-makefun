"""Tests for the octopus ramen entry generator (stdlib only)."""

import ast
import os
import struct
import tempfile
import unittest

import main

HERE = os.path.dirname(os.path.abspath(__file__))
ONE_MIB = 1024 * 1024


def png_dimensions(data):
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    assert data[12:16] == b"IHDR"
    return struct.unpack(">II", data[16:24])


class EntryTest(unittest.TestCase):
    def test_render_is_square_png_within_size_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "entry.png")
            data = main.render(path)
            with open(path, "rb") as fh:
                self.assertEqual(fh.read(), data)
        self.assertEqual(png_dimensions(data), (1024, 1024))
        self.assertLessEqual(len(data), ONE_MIB)

    def test_render_is_deterministic(self):
        self.assertEqual(main.png_bytes(main.draw_scene()),
                         main.png_bytes(main.draw_scene()))

    def test_committed_entry_matches_generator(self):
        committed = os.path.join(HERE, "entry.png")
        if not os.path.exists(committed):
            self.skipTest("no committed entry.png copy")
        with open(committed, "rb") as fh:
            data = fh.read()
        self.assertEqual(png_dimensions(data), (1024, 1024))
        self.assertLessEqual(len(data), ONE_MIB)
        self.assertEqual(data, main.png_bytes(main.draw_scene()))

    def test_scene_has_rich_colour(self):
        canvas = main.draw_scene()
        colours = set()
        for i in range(0, len(canvas.buf), 3 * 997):  # sample the raster
            colours.add(bytes(canvas.buf[i:i + 3]))
        self.assertGreater(len(colours), 24)

    def test_main_uses_only_stdlib_and_writes_to_output(self):
        with open(os.path.join(HERE, "main.py"), encoding="utf-8") as fh:
            source = fh.read()
        tree = ast.parse(source)
        imports = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module.split(".")[0])
        self.assertLessEqual(imports, {"math", "os", "struct", "zlib"})
        self.assertIn('"/output/entry.png"', source)


if __name__ == "__main__":
    unittest.main()
