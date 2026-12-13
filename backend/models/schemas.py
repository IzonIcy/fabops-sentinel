# Pydantic models for request/response data
# these make sure the data is the right shape (lowkey pydantic is goated fr fr)
# ngl this took me way too long to understand

from pydantic import BaseModel
from typing import Optional


class JobCreate(BaseModel):
    """what the frontend sends when starting a new print job"""

    machine_id: int
    job_name: str
    material: Optional[str] = None  # idk maybe they dont wanna specify lol
    estimated_duration: Optional[int] = None  # in minutes (always wrong tbh)


# this is what the frontend sends when it wants us to check an image
class FrameAnalysis(BaseModel):
    """the AI is gonna analyze this bad boy - fingers crossed lol"""

    job_id: int
    image: str  # base64 encoded image from the camera (very long string btw)


