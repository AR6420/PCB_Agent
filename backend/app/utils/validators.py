from fastapi import HTTPException, UploadFile
from typing import List

def validate_file_size(file: UploadFile, max_size: int):
    """Validate file size"""
    if hasattr(file, 'size') and file.size and file.size > max_size:
        raise HTTPException(
            status_code=413,
            detail=f"File size {file.size} exceeds maximum allowed size {max_size}"
        )

def validate_file_type(file: UploadFile, allowed_extensions: List[str]):
    """Validate file type by extension"""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")
    
    file_extension = file.filename.lower().split('.')[-1]
    if f".{file_extension}" not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"File type .{file_extension} not supported. Allowed types: {allowed_extensions}"
        )
