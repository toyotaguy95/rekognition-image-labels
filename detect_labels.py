"""Label a photo in S3 with Amazon Rekognition and save a copy with boxes drawn on it."""
import argparse
from io import BytesIO

import boto3
from PIL import Image

from common import draw_boxes


def detect_labels(bucket, photo, max_labels, min_confidence):
    client = boto3.client("rekognition")
    response = client.detect_labels(
        Image={"S3Object": {"Bucket": bucket, "Name": photo}},
        MaxLabels=max_labels,
        MinConfidence=min_confidence,
    )
    return response["Labels"]


def group_boxes(labels, min_confidence):
    """Rekognition can return one box under several names (Person, Adult, Woman).
    Group those names so each box is drawn once."""
    groups = {}
    for label in labels:
        for instance in label["Instances"]:
            if instance["Confidence"] < min_confidence:
                continue  # a label can pass the cutoff while one of its boxes does not
            box = instance["BoundingBox"]
            key = tuple(round(box[k], 3) for k in ("Left", "Top", "Width", "Height"))
            group = groups.setdefault(key, {"box": box, "names": [], "confidence": instance["Confidence"]})
            group["names"].append(label["Name"])
    return [(g["box"], f"{' / '.join(g['names'])} ({g['confidence']:.1f}%)") for g in groups.values()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bucket", help="S3 bucket name")
    parser.add_argument("photo", help="exact name of the photo in the bucket")
    parser.add_argument("--max-labels", type=int, default=50)
    parser.add_argument("--min-confidence", type=float, default=90)
    parser.add_argument("--output", default="result.png")
    args = parser.parse_args()

    labels = detect_labels(args.bucket, args.photo, args.max_labels, args.min_confidence)
    for label in labels:
        print(f"{label['Name']:<20} {label['Confidence']:6.2f}%  boxes: {len(label['Instances'])}")

    data = boto3.client("s3").get_object(Bucket=args.bucket, Key=args.photo)["Body"].read()
    draw_boxes(Image.open(BytesIO(data)), group_boxes(labels, args.min_confidence), args.output)
    print(f"Labels detected: {len(labels)}. Saved {args.output}")


if __name__ == "__main__":
    main()
