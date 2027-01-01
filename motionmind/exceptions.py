"""
MotionMind AI - Custom Exceptions
"""


class MotionMindError(Exception):
    """Base exception for MotionMind AI errors."""
    pass


class ConfigurationError(MotionMindError):
    """Raised when configuration is invalid."""
    pass


class WorkflowError(MotionMindError):
    """Raised when workflow operations fail."""
    pass


class ConnectionError(MotionMindError):
    """Raised when ComfyUI connection fails."""
    pass


class GenerationError(MotionMindError):
    """Raised when video/image generation fails."""
    pass


class TimeoutError(MotionMindError):
    """Raised when generation times out."""
    pass


class OutputError(MotionMindError):
    """Raised when output handling fails."""
    pass


class JobNotFoundError(MotionMindError):
    """Raised when a job ID is not found."""
    pass


class ModelNotFoundError(MotionMindError):
    """Raised when required model files are missing."""
    pass