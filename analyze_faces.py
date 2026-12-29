"""Find faces in a photo on this computer and show the expression on each one.

Rekognition reports what an expression looks like. It cannot know what the
person really feels."""
import argparse
from io import BytesIO

import boto3
from PIL import Image

from common import draw_boxes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("photo", help="path to a .jpg or .png under 5 MB")
    parser.add_argument("--output", default="faces_result.png")
    args = parser.parse_args()

    with open(args.photo, "rb") as f:
        data = f.read()
    # Without EMOTIONS here, Rekognition returns only the basic face details
    faces = boto3.client("rekognition").detect_faces(
        Image={"Bytes": data}, Attributes=["DEFAULT", "EMOTIONS", "SMILE"])["FaceDetails"]

    boxes = []
    for number, face in enumerate(faces, 1):
        emotions = sorted(face["Emotions"], key=lambda e: -e["Confidence"])
        print(f"Face {number}: smiling = {face['Smile']['Value']} ({face['Smile']['Confidence']:.1f}%)")
        for emotion in emotions[:3]:
            print(f"  {emotion['Type']:<10} {emotion['Confidence']:5.1f}%")
        boxes.append((face["BoundingBox"], f"{emotions[0]['Type']} ({emotions[0]['Confidence']:.1f}%)"))
    draw_boxes(Image.open(BytesIO(data)), boxes, args.output)
    print(f"Faces found: {len(faces)}. Saved {args.output}")


if __name__ == "__main__":
    main()
