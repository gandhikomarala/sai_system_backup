import logging
from src.core.interfaces import IUploaderEngine

logger = logging.getLogger("PipelineLogger")

class UploaderEngine(IUploaderEngine):
    def __init__(self, config):
        self.config = config

    async def publish_video(self, video_path: str, title: str, metadata: dict) -> bool:
        """Mock uploader printing mock API target posts."""
        logger.info(f"[Uploader] Initiating upload flow for: {video_path}")
        logger.info(f"[Uploader] Title: {title}")
        logger.info(f"[Uploader] Tagging metadata: {metadata}")
        logger.info("[Uploader] Dispatched mock request successfully to YouTube Shorts, Reels, and TikTok API.")
        return True
