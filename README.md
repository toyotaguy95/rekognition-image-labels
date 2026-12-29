# Image labels with Amazon Rekognition

A small Python script that sends a photo stored in S3 to Amazon Rekognition, prints what it finds, and saves a copy with a box around each object.

| Input | Result |
|---|---|
| ![Cyclist and dog on a desert trail](images/input.jpg) | ![Same photo with boxes around the person, bicycle, dog and glove](images/result.png) |

## Results

Rekognition returned 22 labels at 90% confidence or higher. These are the ones it could place in the photo:

| Label | Confidence |
|---|---|
| Person (also Adult, Female, Woman) | 99.5% |
| Glove | 96.9% |
| Bicycle | 96.6% |
| Dog | 91.3% |

Others, such as Wilderness, Trail and Walking, describe the whole scene, so they have no box.

## How it works

1. The script asks Rekognition to label a photo, giving it the S3 bucket and file name.
2. Rekognition reads the photo from S3 using the caller's permissions.
3. The script downloads the same photo, draws the boxes, and saves the result.

## Run it

You need Python 3, an AWS account, and AWS credentials set up with a default region. The bucket must be in the same region as Rekognition.

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

aws s3 cp images/input.jpg s3://YOUR-BUCKET/input.jpg
python detect_labels.py YOUR-BUCKET input.jpg
```

Options: `--min-confidence 90`, `--max-labels 50`, `--output result.png`

Permissions the script needs:

- `rekognition:DetectLabels`
- `s3:GetObject` on the bucket's objects

## Problems I hit

- **Access denied, even after adding policies.** My IAM user has a policy that denies almost everything without MFA. An explicit deny beats any allow, so the fix was to use temporary credentials with MFA, not to add more permissions.
- **"Unable to get object metadata from S3".** It sounds like a permissions problem, but first the bucket was empty, and then the file name didn't match.
- **The dog and bicycle were missing.** With a limit of 10 labels, scenery filled the list. I raised the limit and filtered by confidence instead.

## Clean up

```bash
aws s3 rm s3://YOUR-BUCKET/input.jpg
```

## Credits

- Based on the Rekognition project in Tech With Lucy's [5 Beginner AWS Cloud Projects](https://learn.zerotocloud.co/courses/5-beginner-aws-cloud-projects) course. I added command-line options, confidence filtering, grouped labels, and saving the result to a file.
- Photo: [St. George dog and bicycle](https://commons.wikimedia.org/wiki/File:St._George_dog_and_bicycle_(Unsplash).jpg) by Greg Rakozy, CC0, cropped.
