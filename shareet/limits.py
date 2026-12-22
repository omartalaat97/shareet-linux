"""When a recording must stop by itself: it ran long enough, or the disk is nearly full."""

LOW_DISK_BYTES = 500 * 1024 * 1024  # keep room so the MP4 index can still be written
DISK_CHECK_SECONDS = 5
MAX_MINUTES = [0, 5, 10, 15, 30, 60, 120]  # 0 = no limit


def stop_reason(recorded_seconds, max_minutes, free_bytes):
    """Returns "time", "disk" or None."""
    if max_minutes and recorded_seconds >= max_minutes * 60:
        return "time"
    if free_bytes < LOW_DISK_BYTES:
        return "disk"
    return None
