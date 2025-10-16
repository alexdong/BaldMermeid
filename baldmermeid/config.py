"""Configuration management for MagicPlan backup."""

import os
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field


class BackupConfig(BaseModel):
    """Backup configuration settings."""

    api_key: str = Field(..., description="MagicPlan API key")
    customer_id: str = Field(..., description="MagicPlan customer ID")
    data_dir: Path = Field(
        default=Path("./data"), 
        description="Local directory for backup data"
    )
    api_base_url: str = Field(
        default="https://cloud.magicplan.app/api/v2",
        description="MagicPlan API base URL"
    )

    class Config:
        """Pydantic config."""
        arbitrary_types_allowed = True

    @classmethod
    def from_env(cls, data_dir: Optional[Path] = None) -> "BackupConfig":
        """Create config from environment variables."""
        api_key = os.getenv("MAGICPLAN_API_KEY")
        customer_id = os.getenv("MAGICPLAN_CUSTOMER_ID")

        if not api_key:
            raise ValueError(
                "MAGICPLAN_API_KEY environment variable is required. "
                "Set it with: export MAGICPLAN_API_KEY=your_api_key"
            )

        if not customer_id:
            raise ValueError(
                "MAGICPLAN_CUSTOMER_ID environment variable is required. "
                "Set it with: export MAGICPLAN_CUSTOMER_ID=your_customer_id"
            )

        return cls(
            api_key=api_key,
            customer_id=customer_id,
            data_dir=data_dir or Path("./data"),
            api_base_url=os.getenv("MAGICPLAN_API_BASE_URL", cls.model_fields["api_base_url"].default)
        )

    def validate_config(self) -> None:
        """Validate configuration settings."""
        if not self.api_key:
            raise ValueError("API key is required")

        if not self.customer_id:
            raise ValueError("Customer ID is required")

        if not self.api_base_url:
            raise ValueError("API base URL is required")

        # Ensure data directory is absolute
        self.data_dir = self.data_dir.resolve()