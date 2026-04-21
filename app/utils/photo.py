import os
import uuid
from werkzeug.utils import secure_filename
from flask import current_app

def save_photo(photo_file, folder='profile_photos'):
    """
    Save uploaded photo with support for all image types
    
    Args:
        photo_file: FileStorage object from form
        folder: Subfolder within uploads directory
    
    Returns:
        str: Filename of saved photo or None if error
    """
    if not photo_file or photo_file.filename == '':
        return None
    
    # Create uploads directory if it doesn't exist
    uploads_dir = os.path.join(current_app.root_path, 'static', 'uploads', folder)
    os.makedirs(uploads_dir, exist_ok=True)
    
    # Generate unique filename
    file_ext = os.path.splitext(secure_filename(photo_file.filename))[1].lower()
    unique_filename = f"{uuid.uuid4().hex}{file_ext}"
    filepath = os.path.join(uploads_dir, unique_filename)
    
    try:
        # Save file directly without PIL processing
        photo_file.save(filepath)
        return unique_filename
        
    except Exception as e:
        current_app.logger.error(f"Error saving photo: {str(e)}")
        return None

def delete_photo(filename, folder='profile_photos'):
    """
    Delete a photo file. Filename is sanitized to prevent path traversal.
    
    Args:
        filename: Name of the file to delete (must be a safe basename; path components stripped)
        folder: Subfolder within uploads directory
    """
    if not filename:
        return
    # Prevent path traversal: use only the base name, no directory components
    safe_name = os.path.basename(filename)
    if safe_name != filename or '..' in filename:
        current_app.logger.warning(f"Rejected suspicious filename in delete_photo: {filename!r}")
        return
    try:
        uploads_dir = os.path.join(current_app.root_path, 'static', 'uploads', folder)
        filepath = os.path.join(uploads_dir, safe_name)
        # Ensure resolved path stays inside uploads_dir (prevent path traversal)
        real_uploads = os.path.realpath(uploads_dir)
        real_file = os.path.realpath(filepath)
        if not real_file.startswith(real_uploads + os.sep) and real_file != real_uploads:
            current_app.logger.warning(f"Path traversal attempt blocked in delete_photo: {filename!r}")
            return
        if os.path.exists(filepath):
            os.remove(filepath)
    except Exception as e:
        current_app.logger.error(f"Error deleting photo: {str(e)}")

def get_photo_url(filename, folder='profile_photos'):
    """
    Get the URL for a photo
    
    Args:
        filename: Name of the photo file
        folder: Subfolder within uploads directory
    
    Returns:
        str: URL for the photo or default avatar URL
    """
    if not filename:
        return '/static/images/default-avatar.svg'
    
    return f'/static/uploads/{folder}/{filename}'

def save_valid_id_file(id_file, folder='valid_ids'):
    """
    Save uploaded valid ID file (supports images and PDFs)
    
    Args:
        id_file: FileStorage object from form
        folder: Subfolder within uploads directory
    
    Returns:
        str: Filename of saved file or None if error
    """
    if not id_file or id_file.filename == '':
        return None
    
    # Create uploads directory if it doesn't exist
    uploads_dir = os.path.join(current_app.root_path, 'static', 'uploads', folder)
    os.makedirs(uploads_dir, exist_ok=True)
    
    # Generate unique filename
    file_ext = os.path.splitext(secure_filename(id_file.filename))[1].lower()
    unique_filename = f"{uuid.uuid4().hex}{file_ext}"
    filepath = os.path.join(uploads_dir, unique_filename)
    
    try:
        # Save file
        id_file.save(filepath)
        return unique_filename
        
    except Exception as e:
        current_app.logger.error(f"Error saving valid ID file: {str(e)}")
        return None

def delete_valid_id_file(filename, folder='valid_ids'):
    """
    Delete a valid ID file. Filename is sanitized to prevent path traversal.
    
    Args:
        filename: Name of the file to delete (must be a safe basename)
        folder: Subfolder within uploads directory
    """
    if not filename:
        return
    safe_name = os.path.basename(filename)
    if safe_name != filename or '..' in filename:
        current_app.logger.warning(f"Rejected suspicious filename in delete_valid_id_file: {filename!r}")
        return
    try:
        uploads_dir = os.path.join(current_app.root_path, 'static', 'uploads', folder)
        filepath = os.path.join(uploads_dir, safe_name)
        real_uploads = os.path.realpath(uploads_dir)
        real_file = os.path.realpath(filepath)
        if not real_file.startswith(real_uploads + os.sep) and real_file != real_uploads:
            current_app.logger.warning(f"Path traversal attempt blocked in delete_valid_id_file: {filename!r}")
            return
        if os.path.exists(filepath):
            os.remove(filepath)
    except Exception as e:
        current_app.logger.error(f"Error deleting valid ID file: {str(e)}")

def get_valid_id_file_url(filename, folder='valid_ids'):
    """
    Get the URL for a valid ID file
    
    Args:
        filename: Name of the file
        folder: Subfolder within uploads directory
    
    Returns:
        str: URL for the file or None
    """
    if not filename:
        return None
    
    return f'/static/uploads/{folder}/{filename}'


