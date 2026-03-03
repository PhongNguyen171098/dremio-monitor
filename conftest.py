"""
pytest configuration — adds project root to sys.path so imports work correctly.
"""
import sys
import os

# Ensure the project root is on the path when running tests from any directory
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
