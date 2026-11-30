Do you ever get tired scrolling the docs while studying?

Me too. We have sem exams, I got a little too lazy to keep reaching for my trackpad while reading long articles and docs, so I spent some time building a touchless scroller in Python and it is so fun to play with. Loved making and using this little project.

It just uses my regular laptop webcam and has two modes I can switch between:

Hand Pinch Mode: I pinch my thumb and index finger together to grab the page in mid-air, then move slightly up or down to scroll. Honestly feels like an invisible joystick once you get the hang of it.

Blink Mode: For when my hands are completely busy—one deliberate blink scrolls down, and a quick double-blink scrolls back up.

Put it together using OpenCV, MediaPipe, and PyAutoGUI, plus a bit of smoothing so the camera jitter doesn't make the screen shake. It runs super light in the background.

## Run

Create or activate your Python environment, install the dependencies, and start the app:

```powershell
python -m pip install -r requirements.txt
python main.py
```

Use `H` for hand mode, `B` for blink mode, and `Q` or `Esc` to quit. The app
starts in hand mode, so press `B` while the camera window is focused. For blink
scrolling, move the mouse pointer over the page you want to scroll, then switch
back to that page; the app keeps running in blink mode. A single blink scrolls
down after 0.5 seconds (to allow a second blink); a double blink within that
window scrolls up.

To use a webcam other than camera 0:

```powershell
$env:LAZY_SCROLL_CAMERA = "1"
python main.py
```

On Windows, the app uses the DirectShow camera backend. If no camera image appears,
confirm the app has camera permission in Windows Privacy & Security settings.