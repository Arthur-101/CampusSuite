"""
Utility functions for file processing in subjects app.
"""
from io import BytesIO
from django.core.files.uploadedfile import InMemoryUploadedFile
from PIL import Image
import os


def convert_image_to_webp(uploaded_file, quality=85):
    """
    Convert PNG/JPG/JPEG images to WebP format.
    
    Args:
        uploaded_file: Django uploaded file object
        quality: WebP quality (1-100), default 85
        
    Returns:
        Converted file as InMemoryUploadedFile, or original file if not convertible
    """
    if not uploaded_file:
        return uploaded_file
    
    # Get file extension
    filename = uploaded_file.name.lower()
    ext = filename.split('.')[-1] if '.' in filename else ''
    
    # Only convert PNG, JPG, JPEG
    if ext not in ['png', 'jpg', 'jpeg']:
        return uploaded_file
    
    try:
        # Open the image
        img = Image.open(uploaded_file)
        
        # Handle RGBA images (PNG with transparency)
        if img.mode in ('RGBA', 'LA', 'P'):
            # WebP supports transparency, keep it
            if img.mode == 'P':
                img = img.convert('RGBA')
        elif img.mode != 'RGB':
            img = img.convert('RGB')
        
        # Convert to WebP
        output = BytesIO()
        img.save(output, format='WEBP', quality=quality, optimize=True)
        output.seek(0)
        
        # Create new filename with .webp extension
        base_name = '.'.join(filename.split('.')[:-1])
        new_filename = f"{base_name}.webp"
        
        # Create new InMemoryUploadedFile
        new_file = InMemoryUploadedFile(
            file=output,
            field_name=uploaded_file.field_name if hasattr(uploaded_file, 'field_name') else None,
            name=new_filename,
            content_type='image/webp',
            size=output.getbuffer().nbytes,
            charset=None
        )
        
        return new_file
        
    except Exception as e:
        # If conversion fails, return original file
        print(f"Image conversion failed: {e}")
        # Reset file pointer in case it was read
        if hasattr(uploaded_file, 'seek'):
            uploaded_file.seek(0)
        return uploaded_file
