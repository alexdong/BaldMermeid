"""Data models for MagicPlan API responses."""

from datetime import datetime
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, Field


class FileDetail(BaseModel):
    """File detail information nested in FileInfo."""
    
    url: str
    hash: str
    size: int


class FileInfo(BaseModel):
    """File metadata from MagicPlan API."""

    id: str
    project_id: str
    filename: str
    filetype: str
    file: FileDetail
    generated_by: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    user_created: Optional[datetime] = None
    user_modified: Optional[datetime] = None


class ProjectSummary(BaseModel):
    """Summary project information from projects list."""

    id: str
    name: str
    external_reference_id: Optional[str] = None
    thumbnail_url: Optional[str] = None
    assignee: Optional[Dict[str, Any]] = None
    user_created: Optional[datetime] = None
    user_modified: Optional[datetime] = None
    archived_at: Optional[datetime] = None


class Address(BaseModel):
    """Address information for a project."""
    
    street: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    postal_code: Optional[str] = None
    latitude: Optional[str] = None
    longitude: Optional[str] = None


class Project(BaseModel):
    """Full project details."""

    id: str
    name: str
    plan_id: Optional[str] = None
    external_reference_id: Optional[str] = None
    thumbnail_url: Optional[str] = None
    cloud_url: Optional[str] = None
    assignee: Optional[Dict[str, Any]] = None
    user: Optional[Dict[str, Any]] = None
    team: Optional[Dict[str, Any]] = None
    address: Optional[Address] = None
    user_created: Optional[datetime] = None
    user_modified: Optional[datetime] = None
    archived_at: Optional[datetime] = None
    description: Optional[str] = None
    settings: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None


class RoomFeature(BaseModel):
    """Room feature like doors, windows, furniture."""

    type: str
    dimensions: Optional[Dict[str, Union[int, float]]] = None
    position: Optional[Dict[str, Union[int, float]]] = None
    properties: Optional[Dict[str, Any]] = None


class Room(BaseModel):
    """Room details extracted from plan."""

    id: str
    name: str
    area: Optional[float] = None
    dimensions: Optional[Dict[str, Union[int, float]]] = None
    features: List[RoomFeature] = Field(default_factory=list)
    properties: Optional[Dict[str, Any]] = None


class Floor(BaseModel):
    """Floor information from plan."""

    id: str
    name: str
    level: Optional[int] = None
    rooms: List[Room] = Field(default_factory=list)
    elements: Optional[Dict[str, Any]] = None


class PlanData(BaseModel):
    """Plan spatial data section."""
    
    description: Optional[str] = None
    living_area: Optional[float] = None
    floor_count: Optional[int] = None
    room_count: Optional[int] = None
    floors: Optional[List[Dict[str, Any]]] = Field(default_factory=list)


class Plan(BaseModel):
    """Project plan with floors and spatial data."""

    id: str  # This is the plan ID, not project ID
    name: Optional[str] = None
    team: Optional[Dict[str, Any]] = None
    user_created: Optional[datetime] = None
    user_modified: Optional[datetime] = None
    unit: Optional[str] = None
    plan_data: Optional[PlanData] = None


class ProjectsIndex(BaseModel):
    """Index of all projects."""

    projects: List[ProjectSummary]
    total_count: int
    last_updated: datetime = Field(default_factory=datetime.now)


class FilesIndex(BaseModel):
    """Index of project files."""

    files: List[FileInfo]
    total_count: int
    project_id: str
    last_updated: datetime = Field(default_factory=datetime.now)


class RoomsIndex(BaseModel):
    """Index of project rooms."""

    rooms: List[Room]
    total_count: int
    project_id: str
    last_updated: datetime = Field(default_factory=datetime.now)


class SyncLog(BaseModel):
    """Sync operation log entry."""

    timestamp: datetime = Field(default_factory=datetime.now)
    operation: str
    status: str  # success, error, partial
    project_id: Optional[str] = None
    message: Optional[str] = None
    error_details: Optional[str] = None


class SyncMetadata(BaseModel):
    """Backup sync metadata."""

    logs: List[SyncLog] = Field(default_factory=list)
    last_full_sync: Optional[datetime] = None
    total_projects: int = 0
    total_files: int = 0


class PageInfo(BaseModel):
    """Pagination information from API responses."""
    
    current_page: int
    page_size: int
    total_pages: int
    total_count: int
    next_page: Optional[int] = None
    prev_page: Optional[int] = None
    next_page_url: Optional[str] = None
    prev_page_url: Optional[str] = None


class APIInfo(BaseModel):
    """API configuration and metadata."""

    customer_id: str
    api_base_url: str = "https://cloud.magicplan.app/api/v2"
    api_version: str = "v2"
    last_sync: Optional[datetime] = None
    total_requests: int = 0
    total_projects_discovered: int = 0
    total_pages_processed: int = 0