import argparse
import asyncio
import logging
import sys
from src.core.config import PipelineConfig
from src.agents.orchestrator import VideoGenerationOrchestrator

def setup_logger():
    logger = logging.getLogger("PipelineLogger")
    logger.setLevel(logging.DEBUG)
    
    # Clean console logging
    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] [%(filename)s:%(lineno)d]: %(message)s",
        datefmt="%H:%M:%S"
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    return logger

async def main():
    parser = argparse.ArgumentParser(description="Viral Short Video Generation Orchestrator CLI")
    parser.add_argument(
        "--story", 
        type=str, 
        default="An explorer named Leo finds a glowing amber crystal in a forgotten jungle temple, triggering ancient traps.",
        help="Raw text story or topic to convert into a short."
    )
    parser.add_argument(
        "--mode", 
        type=str, 
        choices=["mock", "live"],
        help="Override pipeline execution mode ('mock' or 'live')."
    )
    args = parser.parse_args()

    # Load configuration
    config = PipelineConfig()
    
    # Apply override mode if provided
    if args.mode:
        config.raw_data["pipeline"]["mode"] = args.mode

    # Configure logs
    logger = setup_logger()
    logger.info("Initializing Short Video Generation Pipeline...")
    logger.info(f"Execution Mode: {config.get('pipeline.mode')}")
    logger.info(f"Output Directory: {config.get('pipeline.output_directory')}")
    logger.info(f"Aspect Ratio: {config.get('render.aspect_ratio')}")

    # Run Orchestrator
    orchestrator = VideoGenerationOrchestrator(config)
    result = await orchestrator.execute_pipeline(args.story)

    # Output Summary
    logger.info("\n================ Pipeline Execution Summary ================")
    logger.info(f"Job ID: {result.job_id}")
    logger.info(f"Final Status: {result.status}")
    if result.status == "COMPLETED":
        logger.info(f"Output Reel Render Path: {result.output_video_path}")
        logger.info("Ready for publication.")
    else:
        logger.info(f"Error Message: {result.error_message}")
    logger.info("============================================================\n")

if __name__ == "__main__":
    asyncio.run(main())
