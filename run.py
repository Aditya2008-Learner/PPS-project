#!/usr/bin/env python3
import os
import sys

# Ensure working directory is the project directory
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)
sys.path.insert(0, BASE_DIR)

from app import main

if __name__ == "__main__":
    main()
