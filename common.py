"""Drawing helper shared by the photo, video and face scripts."""
import matplotlib

matplotlib.use("Agg")  # save to a file, so it also works over SSH with no display
import matplotlib.patches as patches
import matplotlib.pyplot as plt

COLORS = ["#d62728", "#1f77b4", "#2a7f2a", "#9467bd", "#b35900", "#c2187a"]


def draw_boxes(img, boxes, output):
    """Draw (bounding_box, text) pairs on a PIL image and save it.
    Rekognition gives box positions as fractions (0 to 1) of the image size."""
    fig, ax = plt.subplots(figsize=(10, 10 * img.height / img.width))
    ax.imshow(img)
    ax.axis("off")
    placed = []
    for i, (box, text) in enumerate(boxes):
        color = COLORS[i % len(COLORS)]
        x, y = box["Left"] * img.width, box["Top"] * img.height
        ax.add_patch(patches.Rectangle(
            (x, y), box["Width"] * img.width, box["Height"] * img.height,
            linewidth=2.5, edgecolor=color, facecolor="none"))
        gap = img.width * 0.007
        tag = ax.text(x, y - gap, text, color="white", fontsize=12,
                      bbox=dict(facecolor=color, edgecolor="none", pad=2))
        # Move the text up until it no longer covers an earlier one
        while any(tag.get_window_extent().overlaps(other) for other in placed):
            y -= gap
            tag.set_position((x, y - gap))
        placed.append(tag.get_window_extent().padded(6))
    fig.savefig(output, dpi=110, bbox_inches="tight", pad_inches=0)
    plt.close(fig)
