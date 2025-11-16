"""
This module defines the custom exception hierarchy for the application.
It defines two exception classes (CoreException, DataException) for structured exception handling.
"""

__all__ = ["CoreException", "DataException"]


class CoreException(Exception):
    """
    Exception raised for errors related to core application logic.
    """
    def __init__(self, message: str = "A core logic exception occurred.") -> None:
        """
        Initialize the exception with a message.

        Args:
            message (str): The error message.
        """
        super().__init__(message)


class DataException(Exception):
    """
    Exception raised for errors related to data handling or processing.
    """
    def __init__(self, message: str = "A data handling exception occurred.") -> None:
        """
        Initialize the exception with a message.

        Args:
            message (str): The error message.
        """
        super().__init__(message)