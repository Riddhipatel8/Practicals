import azure.functions as func
import logging
import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import the blob trigger function
from blob_trigger_function import app

# Configure logging
logging.basicConfig(level=logging.INFO)

# Export the app for the Azure Functions runtime
__all__ = ['app']
