"""Model respons untuk dokumentasi otomatis (/docs)."""
from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel


class PredictResponse(BaseModel):
    id: str
    filename: str
    predicted_class: str
    confidence: float
    probabilities: Dict[str, float]
    model_name: str
    model_version: str
    duration_s: float
    processing_time_ms: float
    level_db: float
    noise_limit_db: float
    status: str
    location_name: Optional[str] = None
    recorded_at: Optional[datetime] = None
    created_at: datetime


class RecordingItem(BaseModel):
    id: str
    filename: str
    source: str
    duration_s: float
    true_label: Optional[str] = None
    predicted_class: str
    confidence: float
    model_name: str
    processing_time_ms: Optional[float] = None
    level_db: Optional[float] = None
    status: Optional[str] = None
    location_name: Optional[str] = None
    recorded_at: Optional[datetime] = None
    created_at: datetime


class RecordingsPage(BaseModel):
    page: int
    limit: int
    total: int
    items: List[RecordingItem]
