from pydantic import BaseModel
from typing import Any, Literal, Optional

class SearchResult(BaseModel):
    type: Literal["license","entity","permit","address"]
    id: str
    label: str
    subtitle: Optional[str] = None
    score: float | None = None

class GeoJSONFeature(BaseModel):
    type: Literal["Feature"] = "Feature"
    geometry: dict
    properties: dict

class GeoJSONFeatureCollection(BaseModel):
    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: list[GeoJSONFeature]

class ScoreReason(BaseModel):
    points: int
    code: str
    detail: str

class ScoreResponse(BaseModel):
    subject_type: Literal["license","entity","address"]
    subject_id: str
    score_total: int
    components: dict[str,int]
    reasons: list[ScoreReason]
    algo_version: str
    as_of: str
