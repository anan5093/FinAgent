#!/usr/bin/env python3
"""Utility script to recursively delete all __pycache__ directories and compile files."""

import os
import shutil
import sys


def remove_pycache(start_path: str):
    """Walk directories starting from start_path and remove pycache/bytecode."""
    deleted_dirs_count = 0
    deleted_files_count = 0

    print(f"Starting cleanup in: {start_path}")

    # Walk directories top-down so we can safely delete subdirectories
    for root, dirs, files in os.walk(start_path, topdown=False):
        # 1. Remove __pycache__ folders
        for dir_name in list(dirs):
            if dir_name == "__pycache__":
                dir_path = os.path.join(root, dir_name)
                try:
                    shutil.rmtree(dir_path)
                    print(f"Deleted directory: {dir_path}")
                    deleted_dirs_count += 1
                except Exception as exc:
                    print(f"Error deleting directory {dir_path}: {exc}", file=sys.stderr)

        # 2. Remove stray .pyc and .pyo files
        for file_name in files:
            if file_name.endswith((".pyc", ".pyo")):
                file_path = os.path.join(root, file_name)
                try:
                    os.remove(file_path)
                    print(f"Deleted file: {file_path}")
                    deleted_files_count += 1
                except Exception as exc:
                    print(f"Error deleting file {file_path}: {exc}", file=sys.stderr)

    print("-" * 50)
    print(f"Cleanup finished. Removed {deleted_dirs_count} directories and {deleted_files_count} files.")


if __name__ == "__main__":
    # Target the directory of this script
    script_dir = os.path.dirname(os.path.abspath(__file__))
    remove_pycache(script_dir)
