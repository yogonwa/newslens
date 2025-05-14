from PIL import Image
from . import MultiRegionCropper, CropRegion, CropMetadata
from typing import List, Tuple, Optional

class FoxNewsCropper(MultiRegionCropper):
    """
    Fox News-specific cropping implementation
    Modularized region parameters for header, banner, and body.
    """
    
    # Region parameters for clarity and maintainability (DPR 1.5)
    HEADER_TOP = 56                # 75 * 0.75
    HEADER_HEIGHT = 240            # 320 * 0.75
    BANNER_TOP = 296               # 395 * 0.75
    BANNER_HEIGHT = 412            # 550 * 0.75
    BODY_TOP_BANNER_PRESENT = 708  # 945 * 0.75
    BODY_HEIGHT_BANNER_PRESENT = 1260  # 1680 * 0.75
    BODY_TOP_NO_BANNER = 56        # 75 * 0.75
    BODY_HEIGHT_NO_BANNER = 1500   # 2000 * 0.75
    FINAL_HEIGHT = 1500            # 2000 * 0.75
    FINAL_WIDTH = 2250             # 3000 * 0.75

    def __init__(self):
        super().__init__(source_key="foxnews.com")
        # These are kept for backward compatibility, but use class attributes above
        self.header_top = self.HEADER_TOP
        self.header_height = self.HEADER_HEIGHT
        self.banner_top = self.BANNER_TOP
        self.banner_height = self.BANNER_HEIGHT
        self.body_top_banner_present = self.BODY_TOP_BANNER_PRESENT
        self.body_height_banner_present = self.BODY_HEIGHT_BANNER_PRESENT
        self.body_top_no_banner = self.BODY_TOP_NO_BANNER
        self.body_height_no_banner = self.BODY_HEIGHT_NO_BANNER
        self.final_height = self.FINAL_HEIGHT
        self.final_width = self.FINAL_WIDTH
    
    def crop(self, image: Image.Image, banner_present: Optional[bool] = None) -> Tuple[Image.Image, CropMetadata]:
        """
        Crop Fox News screenshot to 3000x2000px, omitting banner if present.
        Args:
            image: PIL Image to crop
            banner_present: True to remove banner, False/None to keep all above-the-fold
        Returns:
            Cropped image and metadata
        """
        full_width, full_height = image.size
        left, right = self._center_horizontally(full_width)
        regions = []
        region_descriptions = []
        if banner_present:
            # Crop header
            header = image.crop((left, self.header_top, right, self.header_top + self.header_height))
            # Crop body (below banner)
            body = image.crop((left, self.body_top_banner_present, right, self.body_top_banner_present + self.body_height_banner_present))
            regions = [header, body]
            region_descriptions = ["header", "main_content"]
            # Stitch header and body
            stitched = self.stitch_regions(regions)
        else:
            # Crop single region (header + body, no banner to remove)
            cropped = image.crop((left, self.body_top_no_banner, right, self.body_top_no_banner + self.body_height_no_banner))
            stitched = cropped
            region_descriptions = ["above_the_fold"]
        # Create metadata
        metadata = self._create_metadata(
            image=image,
            regions=region_descriptions,
            result_height=stitched.height
        )
        return stitched, metadata

    def get_regions(self) -> List[CropRegion]:
        """
        Default: header and main content, for compatibility. Not used in new crop logic.
        """
        return [
            CropRegion(
                top=self.header_top,
                height=self.header_height,
                description="header"
            ),
            CropRegion(
                top=self.body_top_banner_present,
                height=self.body_height_banner_present,
                description="main_content"
            )
        ]
    
    def stitch_regions(self, regions: List[Image.Image]) -> Image.Image:
        """
        Stitch regions together with white background.
        Args:
            regions: List of cropped image regions
        Returns:
            Stitched image with white background between regions
        """
        if not regions:
            raise ValueError("No regions to stitch")
        # Calculate total height
        total_height = sum(region.height for region in regions)
        # Create new image with white background
        stitched = Image.new("RGB", (self.target_width, total_height), (255, 255, 255))
        # Stitch regions together
        current_y = 0
        for region in regions:
            stitched.paste(region, (0, current_y))
            current_y += region.height
        return stitched
    
    def validate_crop(self, cropped: Image.Image, metadata: CropMetadata) -> bool:
        """
        Validate Fox News-specific crop requirements.
        Args:
            cropped: The cropped PIL Image
            metadata: Metadata about the crop operation
        Returns:
            bool indicating if crop meets Fox News requirements
        """
        # First check base requirements
        if not self._validate_base_requirements(cropped, metadata):
            return False
        # Accept either stitched or single-region output
        return True 