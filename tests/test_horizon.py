import unittest
from unittest.mock import Mock

from horizon import (
    MAX_PITCH,
    MAX_ROLL,
    PITCH_SPEED,
    ROLL_SPEED,
    Attitude,
    HorizonApp,
    clip_half_plane,
    clip_segment_to_circle,
    circle_polygon,
    rotate_point,
)


class AttitudeTests(unittest.TestCase):
    def test_starts_level(self):
        attitude = Attitude()
        self.assertEqual(attitude.pitch, 0)
        self.assertEqual(attitude.roll, 0)

    def test_pitch_up_and_down(self):
        attitude = Attitude()
        attitude.update(1, pitch_input=1)
        self.assertAlmostEqual(attitude.pitch, PITCH_SPEED)
        attitude.update(1, pitch_input=-1)
        self.assertAlmostEqual(attitude.pitch, 0)

    def test_roll_right_and_left(self):
        attitude = Attitude()
        attitude.update(1, roll_input=1)
        self.assertAlmostEqual(attitude.roll, ROLL_SPEED)
        attitude.update(1, roll_input=-1)
        self.assertAlmostEqual(attitude.roll, 0)

    def test_pitch_is_limited(self):
        attitude = Attitude()
        attitude.update(10, pitch_input=1)
        self.assertEqual(attitude.pitch, MAX_PITCH)
        attitude.update(20, pitch_input=-1)
        self.assertEqual(attitude.pitch, -MAX_PITCH)

    def test_roll_is_limited(self):
        attitude = Attitude()
        attitude.update(10, roll_input=1)
        self.assertEqual(attitude.roll, MAX_ROLL)
        attitude.update(20, roll_input=-1)
        self.assertEqual(attitude.roll, -MAX_ROLL)

    def test_reset(self):
        attitude = Attitude(pitch=12, roll=-30)
        attitude.reset()
        self.assertEqual(attitude, Attitude())


class GeometryTests(unittest.TestCase):
    def test_rotates_point_in_screen_coordinates(self):
        x, y = rotate_point((1, 0), 90)
        self.assertAlmostEqual(x, 0)
        self.assertAlmostEqual(y, 1)

    def test_clips_segment_to_circle(self):
        clipped = clip_segment_to_circle((-2, 0), (2, 0), 1)
        self.assertIsNotNone(clipped)
        start, end = clipped
        self.assertAlmostEqual(start[0], -1)
        self.assertAlmostEqual(end[0], 1)

    def test_rejects_segment_outside_circle(self):
        self.assertIsNone(clip_segment_to_circle((-2, 2), (2, 2), 1))

    def test_clips_circle_into_sky_and_ground(self):
        circle = circle_polygon(1, 360)
        sky = clip_half_plane(circle, 0, keep_above=True)
        ground = clip_half_plane(circle, 0, keep_above=False)
        self.assertTrue(all(point[1] <= 1e-9 for point in sky))
        self.assertTrue(all(point[1] >= -1e-9 for point in ground))
        self.assertTrue(any(abs(point[1]) < 1e-9 for point in sky))
        self.assertTrue(any(abs(point[1]) < 1e-9 for point in ground))


class DrawTests(unittest.TestCase):
    def test_draws_extreme_attitudes(self):
        app = HorizonApp.__new__(HorizonApp)
        app.canvas = Mock()
        app.canvas.winfo_width.return_value = 960
        app.canvas.winfo_height.return_value = 720
        app.attitude = Attitude(pitch=MAX_PITCH, roll=MAX_ROLL)
        app.draw()
        self.assertGreater(app.canvas.create_polygon.call_count, 0)
        self.assertGreater(app.canvas.create_line.call_count, 0)
        self.assertGreater(app.canvas.create_text.call_count, 0)
        for call in app.canvas.create_line.call_args_list:
            self.assertNotIn("joint", call.kwargs)


if __name__ == "__main__":
    unittest.main()
