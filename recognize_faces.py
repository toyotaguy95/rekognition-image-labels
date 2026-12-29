"""Recognize people you have enrolled in a Rekognition face collection.

    python recognize_faces.py enroll Christina portrait.jpg
    python recognize_faces.py search group.jpg
    python recognize_faces.py delete

Only enroll people who have agreed to it. Face data is stored in your AWS
account until you run delete."""
import argparse
from io import BytesIO

import boto3
from PIL import Image

from common import draw_boxes


def read(path):
    with open(path, "rb") as f:
        return f.read()


def enroll(client, collection, name, photo):
    try:
        client.create_collection(CollectionId=collection)
    except client.exceptions.ResourceAlreadyExistsException:
        pass
    # Rekognition stores a list of numbers that describes the face, not the photo
    records = client.index_faces(
        CollectionId=collection, Image={"Bytes": read(photo)},
        ExternalImageId=name, MaxFaces=1, QualityFilter="AUTO")["FaceRecords"]
    if not records:
        raise SystemExit("No clear face found in that photo.")
    print(f"Enrolled {name}")


def crop_face(img, box, margin=0.3):
    """Cut out one face with some space around it."""
    left, top = box["Left"] * img.width, box["Top"] * img.height
    width, height = box["Width"] * img.width, box["Height"] * img.height
    face = img.crop((
        int(max(0, left - width * margin)), int(max(0, top - height * margin)),
        int(min(img.width, left + width * (1 + margin))), int(min(img.height, top + height * (1 + margin)))))
    buffer = BytesIO()
    face.save(buffer, "JPEG", quality=95)
    return buffer.getvalue()


def search(client, collection, photo, threshold, output):
    data = read(photo)
    img = Image.open(BytesIO(data)).convert("RGB")
    faces = client.detect_faces(Image={"Bytes": data})["FaceDetails"]
    boxes = []
    # A search only looks at the largest face in a picture, so search each face separately
    for number, face in enumerate(faces, 1):
        try:
            matches = client.search_faces_by_image(
                CollectionId=collection, Image={"Bytes": crop_face(img, face["BoundingBox"])},
                FaceMatchThreshold=threshold, MaxFaces=1)["FaceMatches"]
        except client.exceptions.InvalidParameterException:
            matches = []  # too small or blurry to compare
        if matches:
            text = f"{matches[0]['Face']['ExternalImageId']} ({matches[0]['Similarity']:.1f}%)"
        else:
            text = "Unknown"
        print(f"Face {number}: {text}")
        boxes.append((face["BoundingBox"], text))
    draw_boxes(img, boxes, output)
    print(f"Faces found: {len(faces)}. Saved {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--collection", default="rekognition-demo-faces")
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("enroll", help="add one person")
    p.add_argument("name", help="letters, numbers and _ . - only, no spaces")
    p.add_argument("photo")
    p = commands.add_parser("search", help="look for enrolled people in a photo")
    p.add_argument("photo")
    p.add_argument("--threshold", type=float, default=95, help="lowest similarity that counts as a match")
    p.add_argument("--output", default="recognize_result.png")
    commands.add_parser("delete", help="delete the collection and all its face data")
    args = parser.parse_args()

    client = boto3.client("rekognition")
    if args.command == "enroll":
        enroll(client, args.collection, args.name, args.photo)
    elif args.command == "search":
        search(client, args.collection, args.photo, args.threshold, args.output)
    else:
        client.delete_collection(CollectionId=args.collection)
        print(f"Deleted {args.collection}")


if __name__ == "__main__":
    main()
