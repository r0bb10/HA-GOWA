"""Read bounded PNG uploads without following user-controlled symlinks."""

import os
import stat
from pathlib import PurePosixPath

IMAGE_DIRECTORY = PurePosixPath("/share/turni")
MAX_IMAGE_SIZE = 10 * 1024 * 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def read_image(image_path: str) -> bytes:
    """Validate and read in the executor, using descriptor-relative nofollow opens."""
    path = PurePosixPath(image_path)
    if (
        not path.is_absolute()
        or ".." in path.parts
        or not path.is_relative_to(IMAGE_DIRECTORY)
        or path.suffix.lower() != ".png"
    ):
        raise ValueError
    # Anchor every component at /, including share and turni. Rejecting all
    # symlinks also avoids resolve()/open() replacement races.
    directory = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for component in path.parts[1:-1]:
            child = os.open(
                component,
                os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                dir_fd=directory,
            )
            os.close(directory)
            directory = child
        descriptor = os.open(
            path.name,
            os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
            dir_fd=directory,
        )
        try:
            info = os.fstat(descriptor)
            if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_IMAGE_SIZE:
                raise ValueError
            with os.fdopen(descriptor, "rb", closefd=False) as image:
                data = image.read(MAX_IMAGE_SIZE + 1)
            if len(data) > MAX_IMAGE_SIZE or not data.startswith(PNG_SIGNATURE):
                raise ValueError
            return data
        finally:
            os.close(descriptor)
    finally:
        os.close(directory)
