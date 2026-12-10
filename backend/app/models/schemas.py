from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

ItemType = Literal["lost", "found"]
ItemStatus = Literal["open", "matched", "claimed", "resolved"]
ItemCategory = Literal[
    "electronics",
    "wallet_bag",
    "keys",
    "documents",
    "accessories",
    "clothing",
    "pets",
    "other",
]


class UserProfileSyncIn(BaseModel):
    """Optional overrides when syncing a Firebase user profile."""

    display_name: Optional[str] = Field(default=None, max_length=100)


class UserProfileOut(BaseModel):
    """Public/authenticated user profile stored in Firestore."""

    uid: str
    email: Optional[str] = None
    display_name: Optional[str] = None
    photo_url: Optional[str] = None
    email_verified: bool = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class LocationData(BaseModel):
    """Geographic coordinates and human-readable location label."""

    lat: float = Field(..., ge=-90, le=90)
    lng: float = Field(..., ge=-180, le=180)
    address: str = Field(..., min_length=2, max_length=250)


class VerificationQuestionIn(BaseModel):
    """Hidden question & expected answer defined by the finder."""

    question: str = Field(..., min_length=4, max_length=300)
    expected_answer: str = Field(..., min_length=1, max_length=300)


class ImageUploadOut(BaseModel):
    """Response after uploading an item image and generating AI tags."""

    image_url: str
    suggested_tags: List[str] = Field(default_factory=list)


class ItemCreateIn(BaseModel):
    """Payload to create a lost or found item report."""

    type: ItemType
    title: str = Field(..., min_length=3, max_length=120)
    category: ItemCategory = "other"
    description: str = Field(..., min_length=10, max_length=2000)
    ai_tags: List[str] = Field(default_factory=list, max_length=12)
    image_url: Optional[str] = Field(default=None, max_length=1000)
    location: LocationData
    event_timestamp: datetime
    finder_private_notes: Optional[str] = Field(default=None, max_length=1000)
    verification_questions: List[VerificationQuestionIn] = Field(default_factory=list, max_length=5)


class ItemStatusUpdateIn(BaseModel):
    """Payload to update an item's status."""

    status: ItemStatus


class ItemOut(BaseModel):
    """Public item representation (never exposes private verification answers)."""

    id: str
    type: ItemType
    user_id: str
    user_name: Optional[str] = None
    title: str
    category: ItemCategory
    description: str
    ai_tags: List[str] = Field(default_factory=list)
    image_url: Optional[str] = None
    location: LocationData
    event_timestamp: datetime
    status: ItemStatus = "open"
    has_verification_questions: bool = False
    match_count: int = 0
    created_at: datetime


MatchStatus = Literal["pending", "verification_in_progress", "verified", "dismissed"]


class MatchScoreBreakdown(BaseModel):
    """Detailed AI & spatio-temporal match scores."""

    image: float
    text: float
    location: float
    time: float
    total: float


class MatchOut(BaseModel):
    """Hydrated match record comparing a lost item and a found item."""

    id: str
    lost_item: ItemOut
    found_item: ItemOut
    scores: MatchScoreBreakdown
    distance_km: float
    time_delta_hours: float
    status: MatchStatus = "pending"
    created_at: datetime


ClaimStatus = Literal["pending_review", "approved", "rejected"]


class SuggestQuestionsIn(BaseModel):
    """Input to AI-generate verification questions for a found item."""

    title: str = Field(..., min_length=2, max_length=120)
    category: ItemCategory = "other"
    description: str = Field(default="", max_length=2000)
    finder_private_notes: Optional[str] = Field(default="", max_length=1000)
    image_url: Optional[str] = Field(default=None, max_length=1000)


class SuggestedQuestionOut(BaseModel):
    question: str
    suggested_answer: str


class PublicQuestionOut(BaseModel):
    """Question presented to the claimant (expectedAnswer stripped)."""

    id: str
    question: str


class ClaimAnswerIn(BaseModel):
    id: str
    answer: str = Field(..., min_length=1, max_length=500)


class ClaimCreateIn(BaseModel):
    match_id: str
    answers: List[ClaimAnswerIn] = Field(default_factory=list)
    additional_proof: Optional[str] = Field(default=None, max_length=1000)


class ClaimDecisionIn(BaseModel):
    decision: Literal["approved", "rejected"]
    handoff_note: Optional[str] = Field(default=None, max_length=500)


class ClaimOut(BaseModel):
    id: str
    match_id: str
    lost_item_id: str
    found_item_id: str
    lost_item_title: str = ""
    found_item_title: str = ""
    claimant_id: str
    claimant_name: Optional[str] = None
    finder_id: str
    questions: List[PublicQuestionOut] = Field(default_factory=list)
    submitted_answers: List[ClaimAnswerIn] = Field(default_factory=list)
    additional_proof: Optional[str] = None
    ai_confidence: float = 0.0
    ai_reasoning: str = ""
    status: ClaimStatus = "pending_review"
    handoff_contact: Optional[str] = None
    handoff_note: Optional[str] = None
    created_at: datetime


class NotificationOut(BaseModel):
    """In-app notification record."""

    id: str
    user_id: str
    type: str
    match_id: Optional[str] = None
    title: str
    message: str
    read: bool = False
    created_at: datetime



