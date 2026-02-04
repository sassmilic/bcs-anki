"""Configuration management for BCS-Anki."""

import os
from pathlib import Path
from typing import Optional

import yaml
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings with support for config file and environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="BCS_ANKI_",
        env_file=".env",
        extra="ignore",
    )

    # API Configuration
    openai_api_key: str = Field(default="", description="OpenAI API key")
    image_generation_model: str = Field(
        default="dall-e-3", description="Model for image generation"
    )
    image_size: str = Field(default="1024x1024", description="Size of generated images")

    # Stock Image API
    stock_image_api: str = Field(
        default="unsplash", description="Stock image API to use (unsplash, pexels, pixabay)"
    )
    stock_image_api_key: str = Field(default="", description="Stock image API key")

    # Paths
    anki_media_folder: str = Field(default="", description="Path to Anki media folder")
    output_folder: str = Field(default="./output", description="Output folder for CSV files")
    temp_image_folder: str = Field(
        default="./temp_images", description="Temporary folder for images"
    )
    log_file: str = Field(default="./processing.log", description="Log file path")

    # Processing
    rate_limit_delay_seconds: float = Field(
        default=2.0, description="Delay between API calls in seconds"
    )
    tags: str = Field(default="bcs naski", description="Tags to add to all cards")

    # LLM Configuration
    llm_model: str = Field(default="gpt-4o", description="LLM model for text generation")

    @field_validator("openai_api_key", mode="before")
    @classmethod
    def get_openai_key(cls, v: str) -> str:
        """Get OpenAI API key from environment if not set."""
        if not v:
            return os.environ.get("OPENAI_API_KEY", "")
        return v

    @field_validator("stock_image_api_key", mode="before")
    @classmethod
    def get_stock_api_key(cls, v: str) -> str:
        """Get stock image API key from environment if not set."""
        if not v:
            # Try common environment variable names
            for env_var in ["UNSPLASH_API_KEY", "PEXELS_API_KEY", "PIXABAY_API_KEY"]:
                key = os.environ.get(env_var, "")
                if key:
                    return key
        return v

    def ensure_directories(self) -> None:
        """Create necessary directories if they don't exist."""
        Path(self.output_folder).mkdir(parents=True, exist_ok=True)
        Path(self.temp_image_folder).mkdir(parents=True, exist_ok=True)
        # Create log file directory if needed
        log_path = Path(self.log_file)
        if log_path.parent != Path("."):
            log_path.parent.mkdir(parents=True, exist_ok=True)


def load_config(config_path: Optional[str] = None) -> Settings:
    """Load configuration from file and environment.

    Args:
        config_path: Path to YAML or JSON config file

    Returns:
        Settings object with merged configuration
    """
    config_data = {}

    if config_path:
        config_file = Path(config_path)
        if config_file.exists():
            with open(config_file) as f:
                if config_file.suffix in (".yaml", ".yml"):
                    config_data = yaml.safe_load(f) or {}
                elif config_file.suffix == ".json":
                    import json

                    config_data = json.load(f)
    else:
        # Try default config locations
        for default_path in ["config.yaml", "config.yml", "config.json"]:
            if Path(default_path).exists():
                return load_config(default_path)

    # Create settings with config file data as defaults
    settings = Settings(**config_data)
    settings.ensure_directories()
    return settings


def create_default_config(output_path: str = "config.yaml") -> None:
    """Create a default configuration file.

    Args:
        output_path: Path where to save the config file
    """
    default_config = """# BCS-Anki Flashcard Generator Configuration

# API Configuration
# openai_api_key: "sk-..."  # Or use environment variable OPENAI_API_KEY
image_generation_model: "dall-e-3"  # Options: dall-e-2, dall-e-3
image_size: "1024x1024"

# Stock Image API (choose one)
stock_image_api: "unsplash"  # Options: unsplash, pexels, pixabay
# stock_image_api_key: "..."  # Or use environment variable (UNSPLASH_API_KEY, etc.)

# Paths
# anki_media_folder: "/path/to/Anki2/User/collection.media"
output_folder: "./output"
temp_image_folder: "./temp_images"
log_file: "./processing.log"

# Processing
rate_limit_delay_seconds: 2  # Delay between API calls
tags: "bcs naski"  # Tags to add to all cards

# LLM for definitions/sentences
llm_model: "gpt-4o"  # Model for generating definitions and sentences
"""
    with open(output_path, "w") as f:
        f.write(default_config)
