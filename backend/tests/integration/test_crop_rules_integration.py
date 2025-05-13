import pytest
from PIL import Image
from backend.scrapers.crop_rules.cnn import CNNCropper
from backend.scrapers.crop_rules.nyt import NYTimesCropper
from backend.scrapers.crop_rules.fox import FoxNewsCropper
from backend.scrapers.crop_rules.usatoday import USATodayCropper
from backend.scrapers.crop_rules.wapo import WaPostCropper
from backend.scrapers.crop_rules import CropMetadata
import os
## Cropper logic and visual output integration test (uses real images, 
# outputs cropped images for inspection)
# Use parent directory for images and crop_outputs
TEST_IMAGE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "images"))
CROP_OUTPUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "crop_outputs"))
os.makedirs(CROP_OUTPUT_DIR, exist_ok=True)

@pytest.mark.parametrize("cropper_cls, image_file", [
    (CNNCropper, "cnn.jpg"),
    (NYTimesCropper, "nytimes.jpg"),
    (FoxNewsCropper, "fox.jpg"),
    (USATodayCropper, "usatoday.jpg"),
    (WaPostCropper, "wapo.jpg"),
])
def test_crop_and_validate(cropper_cls, image_file):
    image_path = os.path.join(TEST_IMAGE_DIR, image_file)
    image = Image.open(image_path)
    cropper = cropper_cls()
    cropped, metadata = cropper.crop(image)
    assert cropped.width == cropper.target_width
    assert cropped.height > 0
    assert isinstance(metadata, CropMetadata)
    assert cropper.validate_crop(cropped, metadata)

    # Save output for visual inspection
    output_path = os.path.join(CROP_OUTPUT_DIR, f"{cropper_cls.__name__}_{image_file}")
    cropped.save(output_path)


def test_crop_error_handling():
    cropper = CNNCropper()
    # Create a tiny image that will fail validation
    image = Image.new("RGB", (100, 100), color="white")
    with pytest.raises(Exception):
        cropper.crop(image) 