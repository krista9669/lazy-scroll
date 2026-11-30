# Lazy Scroll (Working On)

A webcam-based desktop scrolling utility. OpenCV captures video, MediaPipe
detects gestures, and PyAutoGUI sends scroll events.

## Requirements

- Python 3.9–3.12 (MediaPipe 0.10.21 has no install for 3.13+)
- Webcam
- Windows (primary tested platform)

## Installation

From PowerShell in the project directory:

```powershell
py -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run

```powershell
.\venv\Scripts\python.exe main.py
```

The app starts in Hand mode.

## Controls

| Key | Action |
| --- | --- |
| `H` | Hand mode |
| `B` | Blink mode |
| `Q` or `Esc` | Quit |

Focus the preview window to change modes. Scrolling is sent to the location
under the mouse pointer; place it over the page or document to scroll.

- **Hand mode:** pinch your thumb and index finger, then move your hand
  vertically. Release the pinch to stop.
- **Blink mode:** a single blink scrolls down after 0.5 seconds. A second blink
  within that interval scrolls up.

## Camera selection

Camera index `0` is used by default. To select another camera in PowerShell:

```powershell
$env:LAZY_SCROLL_CAMERA = "1"
.\venv\Scripts\python.exe main.py
```

On Windows, the app uses the DirectShow camera backend. If the camera is
unavailable, check Windows camera permissions and close other apps using it.

## Tuning

Set these environment variables before running to adjust behavior
(PowerShell example: `$env:LAZY_SCROLL_SENSITIVITY = "900"`):

| Variable | Default | Effect |
| --- | --- | --- |
| `LAZY_SCROLL_CAMERA` | `0` | Camera index |
| `LAZY_SCROLL_PINCH` | `0.05` | Pinch distance; raise if pinches are missed |
| `LAZY_SCROLL_SENSITIVITY` | `600` | Hand scroll speed |
| `LAZY_SCROLL_BLINK` | `0.21` | Eye openness below which a blink counts; raise if blinks are missed |

Invalid values are ignored and the default is used.

## Safety

Moving the mouse into a screen corner triggers the PyAutoGUI failsafe and
stops the app immediately.

## Tests

```powershell
.\venv\Scripts\python.exe -m unittest discover -v
```
