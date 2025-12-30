import os
import uuid
from pathlib import Path
from typing import BinaryIO
from fastapi import UploadFile
import aiofiles

class FileHandler:
    def __init__(self, upload_dir: str = "uploads"):
        self.upload_dir = Path(upload_dir)
        self.upload_dir.mkdir(exist_ok=True)
    
    async def save_upload_file(self, upload_file: UploadFile) -> str:
        """Save uploaded file and return file path"""
        file_extension = Path(upload_file.filename or "").suffix
        unique_filename = f"{uuid.uuid4()}{file_extension}"
        file_path = self.upload_dir / unique_filename
        
        async with aiofiles.open(file_path, 'wb') as f:
            content = await upload_file.read()
            await f.write(content)
        
        return str(file_path)
    
    def delete_file(self, file_path: str) -> bool:
        """Delete file from filesystem"""
        try:
            Path(file_path).unlink()
            return True
        except FileNotFoundError:
            return False
