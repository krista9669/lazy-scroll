import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np

import main


class LazyScrollTests(unittest.TestCase):
    def setUp(self):
        main.previous_y = None
        main.smooth_movement = 0
        main.pending_hand_scroll = 0
        main.last_hand_scroll_time = 0
        main.eyes_closed = False
        main.eye_close_time = 0
        main.last_blink_time = 0
        main.pending_single_blink = False

    def tearDown(self):
        main.previous_y = None
        main.smooth_movement = 0
        main.pending_hand_scroll = 0
        main.last_hand_scroll_time = 0
        main.eyes_closed = False
        main.eye_close_time = 0
        main.last_blink_time = 0
        main.pending_single_blink = False

    def test_calculate_ear_open_eye_is_above_closed_eye(self):
        open_landmarks = [
            SimpleNamespace(x=x, y=y)
            for x, y in [
                (0.2, 0.5), (0.3, 0.45), (0.4, 0.45),
                (0.5, 0.5), (0.4, 0.55), (0.3, 0.55),
            ]
        ]
        closed_landmarks = [
            SimpleNamespace(x=x, y=y)
            for x, y in [
                (0.2, 0.5), (0.3, 0.495), (0.4, 0.495),
                (0.5, 0.5), (0.4, 0.505), (0.3, 0.505),
            ]
        ]
        open_eye = main.calculate_ear(open_landmarks, [0, 1, 2, 3, 4, 5], 100, 100)
        closed_eye = main.calculate_ear(closed_landmarks, [0, 1, 2, 3, 4, 5], 100, 100)
        self.assertGreater(open_eye, closed_eye)

    def test_hand_mode_without_hand_resets_tracking(self):
        main.previous_y = 0.5
        main.smooth_movement = 10
        results = SimpleNamespace(multi_hand_landmarks=None)

        status = main.hand_scroll(np.zeros((480, 640, 3), dtype=np.uint8), results)

        self.assertEqual(status, "SHOW YOUR HAND")
        self.assertIsNone(main.previous_y)
        self.assertEqual(main.smooth_movement, 0)

    @patch("main.mp_face_mesh.FaceMesh")
    @patch("main.mp_hands.Hands")
    @patch("main.cv2.VideoCapture")
    def test_camera_failure_releases_camera_without_creating_detectors(
        self, video_capture, hand_detector, face_detector
    ):
        camera = MagicMock()
        camera.isOpened.return_value = False
        video_capture.return_value = camera

        main.main()

        camera.release.assert_called_once_with()
        hand_detector.assert_not_called()
        face_detector.assert_not_called()

    @patch("main.cv2.destroyAllWindows")
    @patch("main.cv2.waitKey", return_value=ord("q"))
    @patch("main.cv2.imshow")
    @patch("main.mp_face_mesh.FaceMesh")
    @patch("main.mp_hands.Hands")
    @patch("main.cv2.VideoCapture")
    def test_quit_closes_camera_and_detectors(
        self, video_capture, hand_detector, face_detector, _imshow, _wait_key, _destroy
    ):
        camera = MagicMock()
        camera.isOpened.return_value = True
        camera.read.return_value = (
            True,
            np.zeros((480, 640, 3), dtype=np.uint8),
        )
        video_capture.return_value = camera

        hands = MagicMock()
        hands.process.return_value = SimpleNamespace(multi_hand_landmarks=None)
        hand_detector.return_value = hands
        face_mesh = MagicMock()
        face_detector.return_value = face_mesh

        main.main()

        camera.release.assert_called_once_with()
        hands.close.assert_called_once_with()
        face_mesh.close.assert_called_once_with()

    @patch("main.pyautogui.scroll")
    @patch("main.time.monotonic", return_value=1.0)
    @patch("main.mp_drawing.draw_landmarks")
    def test_hand_pinch_scroll_is_clamped(self, _draw, _time, scroll):
        hand = SimpleNamespace(
            landmark=[
                SimpleNamespace(x=0.5, y=0.5)
                for _ in range(9)
            ]
        )
        hand.landmark[4].x = 0.5
        hand.landmark[4].y = 0.5
        hand.landmark[8].x = 0.52
        hand.landmark[8].y = 0.5
        results = SimpleNamespace(multi_hand_landmarks=[hand])
        frame = np.zeros((480, 640, 3), dtype=np.uint8)

        main.hand_scroll(frame, results)
        main.smooth_movement = 1.0
        main.previous_y = 0.5
        main.hand_scroll(frame, results)

        scroll.assert_called_once_with(main.MAX_SCROLL_AMOUNT)
        self.assertEqual(main.pending_hand_scroll, 0)

    @patch("main.pyautogui.scroll")
    @patch("main.time.monotonic", side_effect=[5.0, 5.01, 5.04])
    @patch("main.mp_drawing.draw_landmarks")
    def test_hand_scroll_keeps_movement_during_throttle(self, _draw, _time, scroll):
        hand = SimpleNamespace(
            landmark=[
                SimpleNamespace(x=0.5, y=0.5)
                for _ in range(9)
            ]
        )
        hand.landmark[4].y = 0.5
        hand.landmark[8].y = 0.5
        hand.landmark[4].x = 0.5
        hand.landmark[8].x = 0.52
        results = SimpleNamespace(multi_hand_landmarks=[hand])
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        main.previous_y = 0.5
        main.last_hand_scroll_time = 5.0

        main.hand_scroll(frame.copy(), results)
        hand.landmark[4].y = 0.49
        hand.landmark[8].y = 0.49
        main.hand_scroll(frame.copy(), results)
        hand.landmark[4].y = 0.48
        hand.landmark[8].y = 0.48
        main.hand_scroll(frame.copy(), results)

        self.assertEqual(scroll.call_count, 1)
        self.assertGreater(scroll.call_args.args[0], 0)
        self.assertLess(main.pending_hand_scroll, 1)

    @patch("main.pyautogui.scroll")
    @patch("main.time.monotonic", side_effect=[10.0, 10.1, 10.61])
    @patch("main.calculate_ear", side_effect=[0.1, 0.1, 0.3, 0.3, 0.3, 0.3])
    def test_single_blink_scrolls_down_after_double_blink_window(
        self, _ear, _time, scroll
    ):
        results = SimpleNamespace(
            multi_face_landmarks=[SimpleNamespace(landmark=[])]
        )
        frame = np.zeros((480, 640, 3), dtype=np.uint8)

        statuses = [
            main.blink_scroll(frame.copy(), results)
            for _ in range(3)
        ]

        self.assertEqual(statuses[-1], "SINGLE BLINK - SCROLL DOWN")
        scroll.assert_called_once_with(-main.BLINK_SCROLL_AMOUNT)

    @patch("main.pyautogui.scroll")
    @patch("main.time.monotonic", side_effect=[10.0, 10.1, 10.2, 10.3])
    @patch(
        "main.calculate_ear",
        side_effect=[0.1, 0.1, 0.3, 0.3, 0.1, 0.1, 0.3, 0.3],
    )
    def test_double_blink_scrolls_up(self, _ear, _time, scroll):
        results = SimpleNamespace(
            multi_face_landmarks=[SimpleNamespace(landmark=[])]
        )
        frame = np.zeros((480, 640, 3), dtype=np.uint8)

        statuses = [
            main.blink_scroll(frame.copy(), results)
            for _ in range(4)
        ]

        self.assertEqual(statuses[-1], "DOUBLE BLINK - SCROLL UP")
        scroll.assert_called_once_with(main.BLINK_SCROLL_AMOUNT)

    @patch("main.pyautogui.scroll")
    @patch("main.time.monotonic", side_effect=[10.0, 10.1, 10.7, 10.8])
    @patch("main.calculate_ear", side_effect=[0.1, 0.1, 0.3, 0.3, 0.3, 0.3])
    def test_face_loss_cancels_pending_single_blink(self, _ear, _time, scroll):
        face_results = SimpleNamespace(
            multi_face_landmarks=[SimpleNamespace(landmark=[])]
        )
        no_face_results = SimpleNamespace(multi_face_landmarks=None)
        frame = np.zeros((480, 640, 3), dtype=np.uint8)

        main.blink_scroll(frame.copy(), face_results)
        main.blink_scroll(frame.copy(), face_results)
        lost_face_status = main.blink_scroll(frame.copy(), no_face_results)
        returned_face_status = main.blink_scroll(frame.copy(), face_results)

        self.assertEqual(lost_face_status, "FACE NOT DETECTED")
        self.assertEqual(returned_face_status, "READY - BLINK TO SCROLL")
        scroll.assert_not_called()


if __name__ == "__main__":
    unittest.main()
