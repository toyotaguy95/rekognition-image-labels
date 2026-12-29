"""Label a live webcam feed with Amazon Rekognition. Press q in the window to quit.

Every call costs money, so this sends one frame every few seconds, not every
frame, and stops after --max-calls. Run it on the computer that has the camera."""
import argparse
import time
from concurrent.futures import ThreadPoolExecutor

import boto3
import cv2

from detect_labels import group_boxes


def label_frame(client, frame, min_confidence):
    ok, jpeg = cv2.imencode(".jpg", frame)
    if not ok:
        raise RuntimeError("Could not turn the frame into a JPEG")
    response = client.detect_labels(
        Image={"Bytes": jpeg.tobytes()}, MaxLabels=50, MinConfidence=min_confidence)
    return response["Labels"]


def draw(frame, boxes):
    height, width = frame.shape[:2]
    for box, text in boxes:
        x, y = int(box["Left"] * width), int(box["Top"] * height)
        right, bottom = x + int(box["Width"] * width), y + int(box["Height"] * height)
        cv2.rectangle(frame, (x, y), (right, bottom), (0, 0, 255), 2)
        (text_width, text_height), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        text_y = max(y, text_height + 10)  # keep the text inside the top of the picture
        cv2.rectangle(frame, (x, text_y - text_height - 10), (x + text_width + 6, text_y), (0, 0, 255), -1)
        cv2.putText(frame, text, (x + 3, text_y - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    return frame


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default="0", help="camera number, or a video file to test with")
    parser.add_argument("--interval", type=float, default=2, help="seconds between calls to AWS")
    parser.add_argument("--max-calls", type=int, default=30, help="stop after this many calls")
    parser.add_argument("--min-confidence", type=float, default=80)
    parser.add_argument("--no-window", action="store_true", help="for a computer with no display")
    parser.add_argument("--output", help="save the last labeled frame here")
    args = parser.parse_args()

    is_camera = args.source.isdigit()
    capture = cv2.VideoCapture(int(args.source) if is_camera else args.source)
    if not capture.isOpened():
        raise SystemExit(f"Could not open {args.source}. Is a camera connected to this computer?")
    fps = capture.get(cv2.CAP_PROP_FPS) or 30

    client = boto3.client("rekognition")
    boxes, pending, sent_frame, last_labeled = [], None, None, None
    calls, last_call = 0, float("-inf")

    # The call to AWS runs in the background so the picture does not freeze
    with ThreadPoolExecutor(max_workers=1) as pool:
        while True:
            ok, frame = capture.read()
            now = time.time()
            if pending and (pending.done() or not ok):
                labels = pending.result()
                pending = None
                boxes = group_boxes(labels, args.min_confidence)
                last_labeled = draw(sent_frame, boxes)
                print(f"Call {calls}: " + ", ".join(f"{l['Name']} {l['Confidence']:.0f}%" for l in labels[:8]))
            if not ok or (calls >= args.max_calls and not pending):
                break
            if not pending and calls < args.max_calls and now - last_call >= args.interval:
                sent_frame = frame.copy()
                pending = pool.submit(label_frame, client, sent_frame.copy(), args.min_confidence)
                calls, last_call = calls + 1, now
            if not args.no_window:
                cv2.imshow("Rekognition live (q to quit)", draw(frame, boxes))
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
            if not is_camera:
                time.sleep(1 / fps)  # play a file at normal speed, like a camera

    capture.release()
    if not args.no_window:
        cv2.destroyAllWindows()
    if args.output and last_labeled is not None:
        cv2.imwrite(args.output, last_labeled)
        print(f"Saved {args.output}")
    print(f"Calls to AWS: {calls}")


if __name__ == "__main__":
    main()
