# Image, video and face analysis with Amazon Rekognition

Small Python scripts that use Amazon Rekognition to find objects, read expressions and recognize faces, then save a picture with the results drawn on it.

| Script | What it does |
|---|---|
| `detect_labels.py` | Labels a photo stored in S3 |
| `detect_video_labels.py` | Labels a video stored in S3 and shows when each thing appears |
| `detect_live.py` | Labels a live webcam feed |
| `analyze_faces.py` | Finds faces and describes the expression on each one |
| `recognize_faces.py` | Recognizes people you have enrolled |

## Photo labels

| Input | Result |
|---|---|
| ![Cyclist and dog on a desert trail](images/input.jpg) | ![Same photo with boxes around the person, bicycle, dog and glove](images/result.png) |

Rekognition returned 22 labels at 90% confidence or higher. These are the ones it could place in the photo:

| Label | Confidence |
|---|---|
| Person (also Adult, Female, Woman) | 99.5% |
| Glove | 96.9% |
| Bicycle | 96.6% |
| Dog | 91.3% |

Others, such as Wilderness, Trail and Walking, describe the whole scene, so they have no box.

## Video labels

![Street with boxes around cars, a person and a building](images/video_result.png)

Video takes longer than a photo, so the script starts a job and checks on it until it is done. The 10-second test clip took about a minute or two. Some of the 18 labels it found:

| Label | Best confidence | Seen |
|---|---|---|
| Building | 99.2% | 0.5s to 9.5s |
| Car | 97.0% | 0.5s to 9.0s |
| Person | 92.4% | 0.5s to 8.5s |
| Fire Hydrant | 82.5% | 6.0s |

"Seen" is the first and last time a label appeared. It may not have been visible the whole time in between.

## Live camera

![Street with boxes around cars and buildings](images/live_result.png)

The script sends one frame every 2 seconds, not every frame, and stops after 30 calls to keep the cost down. I tested it by playing a video file as if it were a camera. I have not tested it with a real webcam yet.

The picture above also shows a mistake: Rekognition labeled a patch of clouds "Building" at 80% confidence. A higher `--min-confidence` removes weak guesses like that.

## Facial expressions

![Two astronauts, both labeled HAPPY](images/faces_result.png)

Rekognition rated both faces HAPPY, at 99.7% and 100.0%. It describes what an expression looks like, not what the person really feels.

## Face recognition

| Enrolled photo | Search result |
|---|---|
| ![NASA portrait of Christina Koch](images/portrait.jpg) | ![One astronaut labeled Christina, the other labeled Unknown](images/recognize_result.png) |

I enrolled one astronaut from her official portrait, then searched a different photo of two astronauts. It matched her and left the other person as Unknown.

Face data is sensitive. Only enroll people who have agreed to it, and run `delete` when you are done.

## How photo labeling works

1. The script asks Rekognition to label a photo, giving it the S3 bucket and file name.
2. Rekognition reads the photo from S3 using the caller's permissions.
3. The script downloads the same photo, draws the boxes, and saves the result.

## Run it

You need Python 3, an AWS account, and AWS credentials set up with a default region. The bucket must be in the same region as Rekognition.

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Photo
aws s3 cp images/input.jpg s3://YOUR-BUCKET/input.jpg
python detect_labels.py YOUR-BUCKET input.jpg

# Video (H.264 .mp4 or .mov)
aws s3 cp images/street.mp4 s3://YOUR-BUCKET/street.mp4
python detect_video_labels.py YOUR-BUCKET street.mp4

# Live camera. Run this on the computer that has the camera
python detect_live.py
# Or test it with a video file
python detect_live.py --source images/street.mp4

# Facial expressions
python analyze_faces.py images/faces_input.jpg

# Face recognition
python recognize_faces.py enroll Christina images/portrait.jpg
python recognize_faces.py search images/faces_input.jpg
python recognize_faces.py delete
```

Add `--help` to any script to see its options. Rekognition charges per image and per minute of video, so check the [current prices](https://aws.amazon.com/rekognition/pricing/).

Permissions each script needs:

| Script | Permissions |
|---|---|
| `detect_labels.py` | `rekognition:DetectLabels`, `s3:GetObject` |
| `detect_video_labels.py` | `rekognition:StartLabelDetection`, `rekognition:GetLabelDetection`, `s3:GetObject` |
| `detect_live.py` | `rekognition:DetectLabels` |
| `analyze_faces.py` | `rekognition:DetectFaces` |
| `recognize_faces.py` | `rekognition:CreateCollection`, `IndexFaces`, `DetectFaces`, `SearchFacesByImage`, `DeleteCollection` |

Uploading and deleting the files also needs `s3:PutObject` and `s3:DeleteObject`.

## Problems I hit

- **Access denied, even after adding policies.** My IAM user has a policy that denies almost everything without MFA. An explicit deny beats any allow, so the fix was to use temporary credentials with MFA, not to add more permissions.
- **"Unable to get object metadata from S3".** It sounds like a permissions problem, but first the bucket was empty, and then the file name didn't match.
- **The dog and bicycle were missing.** With a limit of 10 labels, scenery filled the list. I raised the limit and filtered by confidence instead.

## Clean up

```bash
aws s3 rm s3://YOUR-BUCKET/input.jpg
aws s3 rm s3://YOUR-BUCKET/street.mp4
python recognize_faces.py delete
```

## Credits

- Based on the Rekognition project in Tech With Lucy's [5 Beginner AWS Cloud Projects](https://learn.zerotocloud.co/courses/5-beginner-aws-cloud-projects) course. I added command-line options, confidence filtering, grouped labels, and saving the result to a file. The course suggests the video, live camera, expression and face recognition features as next steps.
- Photo: [St. George dog and bicycle](https://commons.wikimedia.org/wiki/File:St._George_dog_and_bicycle_(Unsplash).jpg) by Greg Rakozy, CC0, cropped.
- Video: [Hyperlapse Frisco main St and Coleman Blvd](https://commons.wikimedia.org/wiki/File:Hyperlapse_Frisco_main_St_and_Coleman_Blvd_-_July_2026.webm), Wikimedia Commons, CC0, resized and converted.
- Astronaut photos: NASA, public domain, resized and cropped. [Portrait](https://commons.wikimedia.org/wiki/File:Christina_M._Hammock_portrait.jpg) of Christina Koch, and [Anne McClain and Christina Koch](https://commons.wikimedia.org/wiki/File:ISS-59_Anne_McClain_and_Christina_Koch_pose_for_a_portrait_inside_the_Kibo_lab.jpg) on the International Space Station. NASA does not endorse this project.
