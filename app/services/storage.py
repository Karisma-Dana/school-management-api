import os 
import uuid 
import boto3
from botocore.client import Config
from botocore.exceptions import ClientError 
from fastapi import HTTPException, UploadFile, status



RUSTFS_ENDPOINT = os.getenv("S3_ENDPOINT", "http://192.168.0.70:9000")
RUSTFS_ACCESS_KEY = os.getenv("S3_ACCESS_KEY")
RUSTFS_SECRET_KEY = os.getenv("S3_SECRET_KEY")
RUSTFS_BUCKET = os.getenv("S3_BUCKET_NAME", "school-app")



s3_client = boto3.client(
    's3',
    endpoint_url=RUSTFS_ENDPOINT,
    aws_access_key_id=RUSTFS_ACCESS_KEY,
    aws_secret_access_key=RUSTFS_SECRET_KEY,
    region_name='us-east-1',
    config=Config(
        signature_version='s3v4',
        s3={'addressing_style': 'path'},
    )
)

ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

MAX_FILE_SIZE = 2 * 1024 * 1024 

async def upload_photo(file: UploadFile, nis: str) -> str:
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="format mush be JPG, PNG, or WEBP",
        )

    file_bytes = await file.read()
    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ukuran foto maksimal 2 MB",
        )

    ext = ALLOWED_IMAGE_TYPES[file.content_type]
    object_key = f"profiles/students/{nis}_{uuid.uuid4().hex[:8]}{ext}"

    try:
        s3_client.put_object(
            Bucket=RUSTFS_BUCKET,
            Key=object_key,
            Body=file_bytes,
            ContentType=file.content_type,
        )
    except ClientError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"failed to uploaf file to storage: {str(e)}"
        )

    return object_key

def delate_photo (object_key: str | None) -> None:
    if not object_key:
        return
    try:
        s3_client.delete_object(Bucket=RUSTFS_BUCKET, Key=object_key)
    except ClientError:
        pass

def generate_presigned_url(object_key: str |None, expires_in: int = 3600) -> str | None:
    if not object_key:
        return None
    try:
        return s3_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": RUSTFS_BUCKET, "Key": object_key},
            ExpiresIn=expires_in,
        )
    except ClientError:
        return None