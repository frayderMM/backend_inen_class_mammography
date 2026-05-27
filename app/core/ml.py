from app.ai.pipeline import Pipeline
import logging

logger = logging.getLogger(__name__)

class MLManager:
    _instance = None
    _pipeline = None

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = MLManager()
        return cls._instance

    def initialize(self):
        if self._pipeline is None:
            logger.info("Initializing AI Pipeline...")
            try:
                self._pipeline = Pipeline()
                logger.info("AI Pipeline initialized successfully.")
            except Exception as e:
                logger.error(f"Failed to initialize AI Pipeline: {e}")
                raise e

    @property
    def pipeline(self) -> Pipeline:
        if self._pipeline is None:
            self.initialize()
        return self._pipeline

ml_manager = MLManager.get_instance()
