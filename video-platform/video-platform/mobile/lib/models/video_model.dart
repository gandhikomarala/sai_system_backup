enum UploadStatus { queued, uploading, failed, done }

/// One recorded video sitting on-device, waiting to be (or having been)
/// uploaded. Persisted so an app kill/restart doesn't lose the queue.
class PendingUpload {
  final String id;
  final String filePath;
  final String category;
  final int durationSeconds;
  final String vendorId;
  final String deviceId;
  UploadStatus status;
  int retryCount;

  PendingUpload({
    required this.id,
    required this.filePath,
    required this.category,
    required this.durationSeconds,
    required this.vendorId,
    required this.deviceId,
    this.status = UploadStatus.queued,
    this.retryCount = 0,
  });

  Map<String, dynamic> toJson() => {
        'id': id,
        'filePath': filePath,
        'category': category,
        'durationSeconds': durationSeconds,
        'vendorId': vendorId,
        'deviceId': deviceId,
        'status': status.name,
        'retryCount': retryCount,
      };

  factory PendingUpload.fromJson(Map<String, dynamic> json) => PendingUpload(
        id: json['id'],
        filePath: json['filePath'],
        category: json['category'],
        durationSeconds: json['durationSeconds'],
        vendorId: json['vendorId'],
        deviceId: json['deviceId'],
        status: UploadStatus.values.byName(json['status']),
        retryCount: json['retryCount'] ?? 0,
      );
}
