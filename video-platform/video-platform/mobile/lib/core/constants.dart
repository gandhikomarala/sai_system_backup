class AppConstants {
  // Point this at your backend. Use 10.0.2.2 for the Android emulator
  // talking to a backend running on your host machine's localhost.
  static const String apiBaseUrl = "http://10.0.2.2:4000/api";

  static const int recordingBuzzerSeconds = 30 * 60; // 30 minutes

  static const List<String> categories = [
    "Kitchen",
    "Bedroom",
    "Bathroom",
    "Garden",
    "Office",
    "Others",
  ];

  // -- S3 Upload Configuration --
  // Default MIME type for video uploads
  static const String defaultContentType = "video/mp4";

  // Maximum file size in bytes (5 GB) - must match backend MAX_UPLOAD_SIZE_BYTES
  static const int maxUploadSizeBytes = 5 * 1024 * 1024 * 1024;

  // Maximum video duration in seconds (30 minutes)
  static const int maxDurationSeconds = 1800;

  // Number of retry attempts for failed uploads
  static const int maxUploadRetries = 5;

  // Delay between retry attempts in seconds (exponential backoff base)
  static const int retryBaseDelaySeconds = 2;

  // SHA-256 hash chunk size for file digest calculation (64 MB)
  static const int hashChunkSizeBytes = 64 * 1024 * 1024;
}
