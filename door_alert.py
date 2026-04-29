"""
Door Alert System - Jayden's Home Security
==========================================
Watches webcam for motion and sends iPhone push notifications.

SETUP:
1. pip install opencv-python requests
2. Sign up FREE at https://ntfy.sh (no account needed)
3. Install "ntfy" app on iPhone 11, subscribe to your topic
4. Edit the CONFIG section below
"""

import cv2
import requests
import time
import threading
from datetime import datetime

# ─────────────── CONFIG ───────────────
NTFY_TOPIC = "jayden-door-alert-xyz123"  # ← Change this to something unique (your secret)
NTFY_SERVER = "https://ntfy.sh"          # Free, no account needed

CAMERA_INDEX = 0                          # 0 = default webcam, try 1 if wrong camera
MOTION_SENSITIVITY = 1500                 # Lower = more sensitive (try 500–3000)
COOLDOWN_SECONDS = 15                     # Min seconds between alerts (avoid spam)
SHOW_PREVIEW = False                      # Set False to run headless/in background

# Optional: Draw a zone box so only your door triggers alerts
# Set all to None to use the full frame
ZONE_X1, ZONE_Y1 = None, None           # Top-left corner (pixels)
ZONE_X2, ZONE_Y2 = None, None           # Bottom-right corner (pixels)
# Example for left-side door: ZONE_X1, ZONE_Y1, ZONE_X2, ZONE_Y2 = 0, 0, 400, 720
# ──────────────────────────────────────


last_alert_time = 0
alert_count = 0


def send_alert(motion_level):
    """Send push notification to iPhone via ntfy.sh"""
    global last_alert_time, alert_count
    
    now = time.time()
    if now - last_alert_time < COOLDOWN_SECONDS:
        return  # Still in cooldown
    
    last_alert_time = now
    alert_count += 1
    timestamp = datetime.now().strftime("%H:%M:%S")
    
    try:
        requests.post(
            f"{NTFY_SERVER}/{NTFY_TOPIC}",
            data=f"🚨 Motion detected at your door! ({timestamp})".encode("utf-8"),
            headers={
                "Title": "Door Alert",
                "Priority": "high",
                "Tags": "rotating_light,door",
            },
            timeout=5
        )
        print(f"[{timestamp}] ✅ Alert #{alert_count} sent! (motion level: {motion_level:.0f})")
    except Exception as e:
        print(f"[{timestamp}] ❌ Failed to send alert: {e}")


def main():
    print("=" * 50)
    print("  Door Alert System Starting...")
    print("=" * 50)
    print(f"  Camera index : {CAMERA_INDEX}")
    print(f"  ntfy topic   : {NTFY_TOPIC}")
    print(f"  Sensitivity  : {MOTION_SENSITIVITY}")
    print(f"  Cooldown     : {COOLDOWN_SECONDS}s")
    print()
    print("  📱 iPhone setup:")
    print(f"     1. Install 'ntfy' from App Store (free)")
    print(f"     2. Open app → Subscribe to: {NTFY_TOPIC}")
    print(f"     3. Enable notifications for the app")
    print()
    print("  Press Q in the preview window to quit.")
    print("=" * 50)

    cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_DSHOW)
    if not cap.isOpened():
        print(f"❌ Cannot open camera {CAMERA_INDEX}. Try changing CAMERA_INDEX to 1.")
        return

    # Warm up camera
    time.sleep(1)
    ret, frame = cap.read()
    if not ret:
        print("❌ Cannot read from camera.")
        return

    h, w = frame.shape[:2]
    
    # Set zone (defaults to full frame if not configured)
    x1 = ZONE_X1 if ZONE_X1 is not None else 0
    y1 = ZONE_Y1 if ZONE_Y1 is not None else 0
    x2 = ZONE_X2 if ZONE_X2 is not None else w
    y2 = ZONE_Y2 if ZONE_Y2 is not None else h
    using_zone = (ZONE_X1 is not None)

    print(f"  Camera resolution: {w}x{h}")
    if using_zone:
        print(f"  Detection zone: ({x1},{y1}) to ({x2},{y2})")
    else:
        print("  Detection zone: Full frame")
    print()

    bg_subtractor = cv2.createBackgroundSubtractorMOG2(
        history=300,
        varThreshold=50,
        detectShadows=False
    )

    print("  ✅ Watching for motion... (allow 3–5 seconds to calibrate)")

    while True:
        ret, frame = cap.read()
        if not ret:
            print("❌ Lost camera feed.")
            break

        # Crop to zone
        roi = frame[y1:y2, x1:x2]

        # Detect motion
        gray = cv2.GaussianBlur(roi, (21, 21), 0)
        fg_mask = bg_subtractor.apply(gray)
        _, thresh = cv2.threshold(fg_mask, 25, 255, cv2.THRESH_BINARY)
        motion_level = cv2.countNonZero(thresh)

        motion_detected = motion_level > MOTION_SENSITIVITY

        if motion_detected:
            threading.Thread(
                target=send_alert,
                args=(motion_level,),
                daemon=True
            ).start()

        if SHOW_PREVIEW:
            display = frame.copy()

            # Draw detection zone
            color = (0, 0, 255) if motion_detected else (0, 255, 0)
            cv2.rectangle(display, (x1, y1), (x2, y2), color, 2)

            # Status text
            status = "🔴 MOTION!" if motion_detected else "🟢 Watching"
            cv2.putText(display, status, (10, 30),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
            cv2.putText(display, f"Level: {motion_level:.0f} / {MOTION_SENSITIVITY}", (10, 60),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1)
            cv2.putText(display, f"Alerts sent: {alert_count}", (10, 85),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1)

            # Cooldown bar
            elapsed = time.time() - last_alert_time
            if elapsed < COOLDOWN_SECONDS:
                ratio = elapsed / COOLDOWN_SECONDS
                cv2.rectangle(display, (10, 95), (10 + int(200 * ratio), 105), (0, 200, 255), -1)
                cv2.rectangle(display, (10, 95), (210, 105), (100, 100, 100), 1)

            cv2.imshow("Door Alert - Press Q to quit", display)

            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        else:
            time.sleep(0.03)  # ~30fps equivalent when headless

    cap.release()
    if SHOW_PREVIEW:
        cv2.destroyAllWindows()
    print("\n  Door Alert System stopped.")


if __name__ == "__main__":
    main()