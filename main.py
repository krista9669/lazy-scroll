import os
import time
from contextlib import ExitStack

import cv2
import mediapipe as mp
import numpy as np
import pyautogui

# =====================================================
# LAZY SCROLL - CONFIGURATION
# =====================================================

def _env_number(name, default, cast=float):
    """Read a numeric setting from the environment, falling back safely."""
    try:
        return cast(os.getenv(name, default))
    except (TypeError, ValueError):
        print(f"Ignoring invalid {name}={os.getenv(name)!r}; using {default}.")
        return default


CAMERA_INDEX = _env_number("LAZY_SCROLL_CAMERA", 0, int)

# Hand settings (override with LAZY_SCROLL_* environment variables)
PINCH_THRESHOLD = _env_number("LAZY_SCROLL_PINCH", 0.05)
SCROLL_SENSITIVITY = _env_number("LAZY_SCROLL_SENSITIVITY", 600)
SMOOTHING = 0.35
HAND_DEADZONE = 0.002
MAX_SCROLL_AMOUNT = 120
HAND_SCROLL_INTERVAL = 0.025

# Blink settings
BLINK_THRESHOLD = _env_number("LAZY_SCROLL_BLINK", 0.21)
DOUBLE_BLINK_INTERVAL = 0.50
MIN_BLINK_DURATION = 0.04
MAX_BLINK_DURATION = 0.80

# Safety
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.01


mp_hands = mp.solutions.hands
mp_face_mesh = mp.solutions.face_mesh
mp_drawing = mp.solutions.drawing_utils

# =====================================================
# APPLICATION STATE
# =====================================================

mode = "HAND"

previous_y = None
smooth_movement = 0
pending_hand_scroll = 0

eyes_closed = False
eye_close_time = 0
last_blink_time = 0
pending_single_blink = False

last_hand_scroll_time = 0
BLINK_SCROLL_AMOUNT = 3


# =====================================================
# UTILITY: EYE ASPECT RATIO
# =====================================================

def calculate_ear(landmarks, eye_points, width, height):

    points = []

    for index in eye_points:

        landmark = landmarks[index]

        points.append([
            landmark.x * width,
            landmark.y * height
        ])

    points = np.array(points)

    vertical_1 = np.linalg.norm(points[1] - points[5])
    vertical_2 = np.linalg.norm(points[2] - points[4])

    horizontal = np.linalg.norm(points[0] - points[3])

    if horizontal == 0:
        return 0

    ear = (vertical_1 + vertical_2) / (2.0 * horizontal)

    return ear


# =====================================================
# HAND PINCH SCROLLING
# =====================================================

def hand_scroll(frame, results):

    global previous_y, smooth_movement, pending_hand_scroll
    global last_hand_scroll_time

    height, width = frame.shape[:2]

    if not results.multi_hand_landmarks:

        previous_y = None
        smooth_movement = 0
        pending_hand_scroll = 0

        return "SHOW YOUR HAND"

    hand = results.multi_hand_landmarks[0]

    # Thumb tip and index finger tip
    thumb = hand.landmark[4]
    index = hand.landmark[8]

    # Calculate distance between fingertips
    distance = np.sqrt(
        (thumb.x - index.x) ** 2 +
        (thumb.y - index.y) ** 2
    )

    # Draw hand landmarks
    mp_drawing.draw_landmarks(
        frame,
        hand,
        mp_hands.HAND_CONNECTIONS
    )

    middle_x = (thumb.x + index.x) / 2
    middle_y = (thumb.y + index.y) / 2

    cv2.circle(
        frame,
        (int(middle_x * width), int(middle_y * height)),
        10,
        (0, 255, 0),
        -1
    )

    # Pinch detected
    if distance < PINCH_THRESHOLD:

        if previous_y is not None:

            movement = previous_y - middle_y

            smooth_movement = (
                (1 - SMOOTHING) * smooth_movement +
                SMOOTHING * movement
            )

            if abs(smooth_movement) > HAND_DEADZONE:

                pending_hand_scroll += (
                    smooth_movement * SCROLL_SENSITIVITY
                )
                pending_hand_scroll = max(
                    -MAX_SCROLL_AMOUNT,
                    min(MAX_SCROLL_AMOUNT, pending_hand_scroll)
                )

            current_time = time.monotonic()
            if (
                int(pending_hand_scroll) != 0 and
                current_time - last_hand_scroll_time >= HAND_SCROLL_INTERVAL
            ):
                amount = max(
                    -MAX_SCROLL_AMOUNT,
                    min(MAX_SCROLL_AMOUNT, int(pending_hand_scroll))
                )

                pyautogui.scroll(amount)
                pending_hand_scroll -= amount
                last_hand_scroll_time = current_time

        previous_y = middle_y

        return "PINCH DETECTED - MOVE HAND"

    previous_y = None
    smooth_movement = 0
    pending_hand_scroll = 0

    return "PINCH TO SCROLL"


# =====================================================
# BLINK DETECTION AND SCROLLING
# =====================================================

def blink_scroll(frame, results):

    global eyes_closed
    global eye_close_time
    global last_blink_time
    global pending_single_blink

    height, width = frame.shape[:2]

    current_time = time.monotonic()

    if not results.multi_face_landmarks:

        eyes_closed = False
        eye_close_time = 0
        pending_single_blink = False
        last_blink_time = 0

        return "FACE NOT DETECTED"

    face = results.multi_face_landmarks[0]

    landmarks = face.landmark

    # Eye landmark indices
    left_eye = [362, 385, 387, 263, 373, 380]
    right_eye = [33, 160, 158, 133, 153, 144]

    # Calculate EAR for both eyes
    left_ear = calculate_ear(
        landmarks,
        left_eye,
        width,
        height
    )

    right_ear = calculate_ear(
        landmarks,
        right_eye,
        width,
        height
    )

    ear = (left_ear + right_ear) / 2

    currently_closed = ear < BLINK_THRESHOLD

    # ---------------------------------------------
    # STEP 1: Detect eye closing
    # ---------------------------------------------

    if currently_closed and not eyes_closed:

        eyes_closed = True
        eye_close_time = current_time

    # ---------------------------------------------
    # STEP 2: Detect eye opening
    # ---------------------------------------------

    elif not currently_closed and eyes_closed:

        eyes_closed = False

        blink_duration = current_time - eye_close_time

        if MIN_BLINK_DURATION <= blink_duration <= MAX_BLINK_DURATION:

            if (
                pending_single_blink and
                current_time - last_blink_time <= DOUBLE_BLINK_INTERVAL
            ):

                # Second blink detected
                pyautogui.scroll(BLINK_SCROLL_AMOUNT)

                pending_single_blink = False
                last_blink_time = 0

                return "DOUBLE BLINK - SCROLL UP"

            else:

                # Wait to see whether another blink occurs
                pending_single_blink = True
                last_blink_time = current_time

    # ---------------------------------------------
    # STEP 3: Process a single blink
    # ---------------------------------------------

    if pending_single_blink:

        if current_time - last_blink_time > DOUBLE_BLINK_INTERVAL:

            pyautogui.scroll(-BLINK_SCROLL_AMOUNT)

            pending_single_blink = False
            last_blink_time = 0

            return "SINGLE BLINK - SCROLL DOWN"

    # ---------------------------------------------
    # STEP 4: Display debugging information
    # ---------------------------------------------

    eye_status = "CLOSED" if currently_closed else "OPEN"

    cv2.putText(
        frame,
        f"EAR: {ear:.3f} (closed below {BLINK_THRESHOLD:.2f})",
        (20, 165),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (0, 255, 255),
        2
    )

    cv2.putText(
        frame,
        f"EYES: {eye_status}",
        (20, 195),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (0, 255, 0),
        2
    )

    cv2.putText(
        frame,
        "Hover over page | Single: down after 0.5s | Double: up",
        (20, 255),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        (255, 255, 255),
        1
    )

    if pending_single_blink:

        remaining = max(
            0,
            DOUBLE_BLINK_INTERVAL -
            (current_time - last_blink_time)
        )

        cv2.putText(
            frame,
            f"WAITING: {remaining:.1f}s",
            (20, 225),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 0),
            2
        )

    if currently_closed:
        return "BLINK DETECTED"

    return "READY - BLINK TO SCROLL"


# =====================================================
# USER INTERFACE
# =====================================================

def draw_interface(frame, status):

    height, width = frame.shape[:2]

    # Header
    cv2.rectangle(
        frame,
        (0, 0),
        (width, 85),
        (30, 30, 30),
        -1
    )

    cv2.putText(
        frame,
        "LAZY SCROLL",
        (20, 32),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.85,
        (255, 255, 255),
        2
    )

    cv2.putText(
        frame,
        f"MODE: {mode}",
        (20, 62),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (0, 255, 255),
        2
    )

    # Status
    cv2.putText(
        frame,
        status,
        (20, 125),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (0, 255, 0),
        2
    )

    # Instructions
    cv2.putText(
        frame,
        "H: Hand Mode | B: Blink Mode | Q: Quit",
        (20, height - 20),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (255, 255, 255),
        1
    )

    return frame


# =====================================================
# MAIN APPLICATION
# =====================================================

def main():

    global mode
    global previous_y
    global smooth_movement
    global pending_hand_scroll
    global eyes_closed
    global eye_close_time
    global pending_single_blink
    global last_blink_time
    global last_hand_scroll_time

    mode = "HAND"
    previous_y = None
    smooth_movement = 0
    pending_hand_scroll = 0
    eyes_closed = False
    eye_close_time = 0
    pending_single_blink = False
    last_blink_time = 0
    last_hand_scroll_time = 0

    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0.01

    if os.name == "nt":
        camera = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_DSHOW)
    else:
        camera = cv2.VideoCapture(CAMERA_INDEX)

    with ExitStack() as cleanup:
        cleanup.callback(camera.release)

        if not camera.isOpened():
            print(f"ERROR: Could not access webcam camera {CAMERA_INDEX}.")
            if os.name == "nt":
                print("Check Windows camera permissions and camera index.")
            return

        camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

        hands = mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            model_complexity=1,
            min_detection_confidence=0.65,
            min_tracking_confidence=0.65
        )
        cleanup.callback(hands.close)

        face_mesh = mp_face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.65,
            min_tracking_confidence=0.65
        )
        cleanup.callback(face_mesh.close)

        print("\n====================================")
        print("          LAZY SCROLL")
        print("====================================")
        print("H - Hand Pinch Mode")
        print("B - Blink Mode")
        print("Q - Quit")
        print("====================================\n")

        try:
            while True:
                success, frame = camera.read()

                if not success:
                    print("Unable to read webcam frame.")
                    break

                frame = cv2.flip(frame, 1)
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                rgb.flags.writeable = False

                if mode == "HAND":
                    results = hands.process(rgb)
                    status = hand_scroll(frame, results)
                else:
                    results = face_mesh.process(rgb)
                    status = blink_scroll(frame, results)

                frame = draw_interface(frame, status)
                cv2.imshow("Lazy Scroll", frame)

                key = cv2.waitKey(1) & 0xFF
                key = chr(key).lower() if 0 <= key < 256 else ""

                if key == "h":
                    mode = "HAND"
                    previous_y = None
                    smooth_movement = 0
                    pending_hand_scroll = 0
                    last_hand_scroll_time = 0
                    print("Switched to Hand Mode")

                elif key == "b":
                    mode = "BLINK"
                    eyes_closed = False
                    eye_close_time = 0
                    pending_single_blink = False
                    last_blink_time = 0
                    print("Switched to Blink Mode")

                elif key in ("q", "\x1b"):
                    print("Closing Lazy Scroll...")
                    break

        except KeyboardInterrupt:
            print("Application interrupted.")
        finally:
            cv2.destroyAllWindows()


# =====================================================
# ENTRY POINT
# =====================================================

if __name__ == "__main__":

    main()