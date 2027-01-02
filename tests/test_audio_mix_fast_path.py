"""Exact PCM parity of bounded constant and variable-gain blocks."""
from array import array
import random
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from anime_engine import audio_mixer as mixer
from test_project_audio_mix import MixFixture, pcm_file
from anime_engine.timeline import Project


def scalar(accum, values, position, count, clip, offset, length):
    """Legacy accumulation equation retained as an independent oracle."""
    for i in range(count):
        gain = clip.gain
        p = offset + i
        if clip.fade_in_samples and p < clip.fade_in_samples:
            gain *= p / (clip.fade_in_samples - 1)
        if clip.fade_out_samples and length - 1 - p < clip.fade_out_samples:
            gain *= (length - 1 - p) / (clip.fade_out_samples - 1)
        a = values[i * clip.channels] * gain
        b = values[i * clip.channels + clip.channels - 1] * gain
        accum[position + i * 2] += a
        accum[position + i * 2 + 1] += b


class BoundedAccumulationTests(unittest.TestCase):
    def test_exact_float_parity_across_interior_and_fade_boundaries(self):
        rng = random.Random(43)
        length = 16_000
        # Include offset clip slots, source tails, block boundaries, both
        # channel layouts, signed extremes and binary64/non-dyadic gains.
        for channels in (1, 2):
            for gain in (0.0, 0.1, 0.125, 1/3, 0.5, 0.999999999, 1.0):
                for offset, count in (
                    (0, 5), (1, mixer.BLOCK), (4095, 113),
                    (4096, mixer.BLOCK), (6000, mixer.BLOCK),
                    (length-4096, 4096), (length-9, 9),
                ):
                    with self.subTest(channels=channels, gain=gain, offset=offset):
                        clip = SimpleNamespace(channels=channels, gain=gain,
                                               fade_in_samples=4096,
                                               fade_out_samples=4096)
                        # Existing overlap can include either sign.
                        expected = [rng.randrange(-16384, 16384) / 3
                                    for _ in range((count + 6) * 2)]
                        actual = list(expected)
                        values = array("h", (rng.randrange(-32768, 32768)
                                             for _ in range(count * channels)))
                        values[0] = -32768
                        values[-1] = 32767
                        scalar(expected, values, 4, count, clip, offset, length)
                        mixer._accumulate(actual, values, 4, count, clip, offset, length)
                        self.assertEqual(actual, expected)

    def test_envelope_exact_parity_adjacent_fades_and_partial_blocks(self):
        rng = random.Random(245)
        for length, fade_in, fade_out in ((12000, 6000, 6000),
                                            (8000, 0, 8000),
                                            (8000, 8000, 0),
                                            (8000, 0, 0)):
            for channels in (1, 2):
                for offset, count in ((0, 4096), (3905, 1000),
                                      (5999, 2000), (length - 1, 1)):
                    with self.subTest(length=length, fade_in=fade_in,
                                      fade_out=fade_out, offset=offset,
                                      channels=channels):
                        clip = SimpleNamespace(channels=channels, gain=.19,
                                               fade_in_samples=fade_in,
                                               fade_out_samples=fade_out)
                        values = array("h", (rng.randrange(-32768, 32768)
                                             for _ in range(count * channels)))
                        expected = [rng.random() * 65535 - 32768
                                    for _ in range(count * 2 + 8)]
                        actual = list(expected)
                        scalar(expected, values, 4, count, clip, offset, length)
                        mixer._accumulate(actual, values, 4, count, clip, offset, length)
                        self.assertEqual(actual, expected)

    def test_constant_gain_interior(self):
        clip = SimpleNamespace(channels=1, gain=.25, fade_in_samples=4,
                               fade_out_samples=4)
        result = [0.0] * 10
        mixer._accumulate(result, array("h", [-32768, 0, 32767]),
                          2, 3, clip, 5, 12)
        self.assertEqual(result, [0., 0., -8192., -8192., 0., 0.,
                                  8191.75, 8191.75, 0., 0.])


class ExactMixPathTest(MixFixture):
    def test_complete_and_range_pcm_are_byte_identical(self):
        rng = random.Random(192)
        pcm_file(self.a, 1, [rng.randrange(-32768, 32768) for _ in range(mixer.RATE*2)])
        pcm_file(self.b, 2, [rng.randrange(-32768, 32768) for _ in range(mixer.RATE*4)])
        self.doc["canvas"]["fps"] = 29
        self.doc["audio_clips"][0]["gain"] = .1
        self.doc["audio_clips"][1]["gain"] = .9
        self.write()
        p = Project(self.manifest)
        for suffix, kwargs in (
            ("full", {}),
            ("range", {"start_sample": 4095, "end_sample": 25701}),
        ):
            baseline = self.root / f"{suffix}-scalar.wav"
            candidate = self.root / f"{suffix}-fast.wav"
            with patch.object(mixer, "_accumulate", scalar):
                mixer.write_mix(p, baseline, **kwargs)
            mixer.write_mix(p, candidate, **kwargs)
            self.assertEqual(baseline.read_bytes(), candidate.read_bytes())


if __name__ == "__main__":
    unittest.main()
