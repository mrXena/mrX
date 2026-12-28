"""Check benchmark units and ELF load/run memory accounting."""

from pathlib import Path
import json
import struct
import tempfile
import unittest

from benchmark.report import samples, summary
from benchmark.run import windows_package
from benchmark.size import footprint


class BenchmarkTests(unittest.TestCase):
    def test_installed_windows_package(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / ".package/win.json"
            manifest.parent.mkdir()

            def installed(files, **origin):
                data = dict(package_version="1.0.1", files=files, **origin)
                manifest.write_text(json.dumps(data), encoding="utf-8")
                return windows_package(root)

            files = {"platform/irq.c": "a" * 64, "platform/clock.c": "b" * 64}
            pin = installed(files, commit="c" * 40)
            self.assertEqual((pin["version"], pin["commit"]), ("1.0.1", "c" * 40))
            local = installed(dict(reversed(files.items())), source=str(root))
            self.assertEqual(local["source"], "local")
            self.assertIsNone(local["commit"])
            self.assertEqual(pin["files_sha256"], local["files_sha256"])
            files["platform/irq.c"] = "d" * 64
            self.assertNotEqual(local["files_sha256"],
                                installed(files, source=str(root))["files_sha256"])

    def test_windows_baseline_guard(self):
        port = dict(version="1.0.1", source="git", commit="a" * 40, files_sha256="b" * 64)
        data = {"schema": 1, "builds": {"win64": {"platform_windows": port}},
                "metrics": {}, "sizes": {}}
        self.assertIn(port["commit"], summary(data, data))
        with self.assertRaisesRegex(ValueError, "regenerate"):
            summary(data, dict(data, builds={"win64": {}}))
        for key in port:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "mismatch: " + key):
                old = {"platform_windows": {**port, key: "changed"}}
                summary(data, dict(data, builds={"win64": old}))

    def test_batch_calibration_percentiles_and_throughput(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "samples.csv"
            path.write_text("tsc_hz,500000000,0,0\noverhead_ticks,5,0,0\nsamples,100,0,0\n"
                            + "".join(f"fifo.test,{i + 5},2,10\n" for i in range(100)),
                            encoding="ascii")
            _, metrics = samples(path)
            row = metrics["fifo.test"]
            self.assertEqual((row["min"], row["p50"], row["p95"], row["p99"], row["max"]),
                             (0, 49, 94, 98, 99))
            self.assertAlmostEqual(row["MB/s"], 10000 / 49.5)
            with path.open("a", encoding="ascii") as stream:
                stream.write("fifo.test,7,2,10\n")
            with self.assertRaisesRegex(ValueError, "Inconsistent"):
                samples(path)

    def test_size_baseline_guard(self):
        data = {"schema": 1, "builds": {"arm": "gcc"}, "metrics": {},
                "sizes": {"arm": {"flash_bytes": 10}}}
        self.assertIn("(+2)", summary(data, dict(data, sizes={"arm": {"flash_bytes": 8}})))
        with self.assertRaisesRegex(ValueError, "mismatch"):
            summary(data, dict(data, builds={"arm": "clang"}))

    def test_initialized_data_counts_twice_bss_only_in_ram(self):
        image = bytearray(256)
        image[:6] = b"\x7fELF\x01\x01"
        struct.pack_into("<I", image, 28, 52)
        struct.pack_into("<HH", image, 42, 32, 2)
        struct.pack_into("<6I", image, 52, 1, 128, 0x08000000, 0x08000000, 30, 30)
        struct.pack_into("<6I", image, 84, 1, 160, 0x20000000, 0x08000020, 8, 64)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "image.elf"
            path.write_bytes(image)
            symbols = "20000010 00000020 b __heap\n20000008 00000008 b __heap_info\n"
            self.assertEqual(footprint(path, symbols), {
                "flash_bytes": 40, "ram_bytes": 64,
                "static_ram_bytes": 32, "heap_reserved_bytes": 32})
            for invalid in ("", symbols * 2, "20000030 00000020 b __heap"):
                with self.assertRaises(ValueError):
                    footprint(path, invalid)
