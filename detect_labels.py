"""Label a photo in S3 with Amazon Rekognition and save a copy with boxes drawn on it."""
import argparse
from io import BytesIO

import boto3
import matplotlib

matplotlib.use("Agg")  # save to a file, so it also works over SSH with no display
import matplotlib.patches as patches
import matplotlib.pyplot as plt
from PIL import Image

COLORS = ["#d62728", "#1f77b4", "#2a7f2a", "#9467bd", "#b35900", "#c2187a"]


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
    boxes = {}
    for label in labels:
        for instance in label["Instances"]:
            if instance["Confidence"] < min_confidence:
                continue  # a label can pass the cutoff while one of its boxes does not
            b = instance["BoundingBox"]
            key = tuple(round(b[k], 3) for k in ("Left", "Top", "Width", "Height"))
            boxes.setdefault(key, []).append((label["Name"], instance["Confidence"]))
    return boxes


def draw_boxes(bucket, photo, labels, min_confidence, output):
    data = boto3.client("s3").get_object(Bucket=bucket, Key=photo)["Body"].read()
    img = Image.open(BytesIO(data))
    fig, ax = plt.subplots(figsize=(10, 10 * img.height / img.width))
    ax.imshow(img)
    ax.axis("off")
    placed = []
    boxes = group_boxes(labels, min_confidence)
    for i, ((left, top, width, height), names) in enumerate(boxes.items()):
        color = COLORS[i % len(COLORS)]
        x, y = left * img.width, top * img.height
        ax.add_patch(patches.Rectangle(
            (x, y), width * img.width, height * img.height,
            linewidth=2.5, edgecolor=color, facecolor="none"))
        text = " / ".join(name for name, _ in names) + f" ({names[0][1]:.1f}%)"
        tag = ax.text(x, y - 8, text, color="white", fontsize=12,
                      bbox=dict(facecolor=color, edgecolor="none", pad=2))
        # Move the text up until it no longer covers an earlier one
        while any(tag.get_window_extent().overlaps(other) for other in placed):
            y -= 10
            tag.set_position((x, y - 8))
        placed.append(tag.get_window_extent())
    fig.savefig(output, dpi=110, bbox_inches="tight", pad_inches=0)
    plt.close(fig)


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
    draw_boxes(args.bucket, args.photo, labels, args.min_confidence, args.output)
    print(f"Labels detected: {len(labels)}. Saved {args.output}")


if __name__ == "__main__":
    main()
