"""Label a video in S3 with Amazon Rekognition Video.

Video takes a while to analyze, so this works in two steps: start a job, then
check on it until it is done. The video must be an H.264 .mp4 or .mov file."""
import argparse
import os
import tempfile
import time

import boto3
import cv2
from PIL import Image

from common import draw_boxes
from detect_labels import group_boxes


def analyze_video(client, bucket, video, min_confidence, timeout):
    """Start the job, wait for it, and return every (timestamp, label) result."""
    job_id = client.start_label_detection(
        Video={"S3Object": {"Bucket": bucket, "Name": video}},
        MinConfidence=min_confidence,
    )["JobId"]
    print(f"Started job {job_id[:12]}...")

    deadline = time.time() + timeout
    while True:
        page = client.get_label_detection(JobId=job_id, SortBy="TIMESTAMP")
        if page["JobStatus"] == "SUCCEEDED":
            break
        if page["JobStatus"] == "FAILED":
            raise SystemExit(f"Job failed: {page.get('StatusMessage')}")
        if time.time() > deadline:
            raise SystemExit(f"Still running after {timeout} seconds. Try a shorter video or a longer --timeout.")
        time.sleep(5)

    results = page["Labels"]
    while "NextToken" in page:  # long results come back in pages
        page = client.get_label_detection(JobId=job_id, SortBy="TIMESTAMP", NextToken=page["NextToken"])
        results += page["Labels"]
    return results


def summarize(results):
    """For each label: best confidence, and the first and last second it was seen."""
    summary = {}
    for item in results:
        name, seconds = item["Label"]["Name"], item["Timestamp"] / 1000
        row = summary.setdefault(name, {"best": 0, "first": seconds, "last": seconds})
        row["best"] = max(row["best"], item["Label"]["Confidence"])
        row["last"] = seconds
    return summary


def save_busiest_frame(bucket, video, results, min_confidence, output):
    """Draw the boxes on the moment that has the most of them."""
    by_time = {}
    for item in results:
        by_time.setdefault(item["Timestamp"], []).append(item["Label"])
    timestamp, boxes = max(
        ((t, group_boxes(labels, min_confidence)) for t, labels in by_time.items()),
        key=lambda pair: len(pair[1]))

    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "video.mp4")
        boto3.client("s3").download_file(bucket, video, path)
        capture = cv2.VideoCapture(path)
        capture.set(cv2.CAP_PROP_POS_MSEC, timestamp)
        ok, frame = capture.read()
        capture.release()
    if not ok:
        raise SystemExit("Could not read that frame from the video.")
    draw_boxes(Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)), boxes, output)
    print(f"Saved the frame at {timestamp / 1000:.1f}s with {len(boxes)} boxes to {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bucket", help="S3 bucket name")
    parser.add_argument("video", help="exact name of the video in the bucket")
    parser.add_argument("--min-confidence", type=float, default=80)
    parser.add_argument("--timeout", type=int, default=600, help="seconds to wait for the job")
    parser.add_argument("--output", default="video_result.png")
    args = parser.parse_args()

    results = analyze_video(boto3.client("rekognition"), args.bucket, args.video, args.min_confidence, args.timeout)
    if not results:
        raise SystemExit("No labels found.")
    summary = summarize(results)
    for name, row in sorted(summary.items(), key=lambda pair: -pair[1]["best"]):
        print(f"{name:<22} best {row['best']:5.1f}%  seen {row['first']:5.1f}s to {row['last']:5.1f}s")
    print(f"Labels detected: {len(summary)}")
    save_busiest_frame(args.bucket, args.video, results, args.min_confidence, args.output)


if __name__ == "__main__":
    main()
