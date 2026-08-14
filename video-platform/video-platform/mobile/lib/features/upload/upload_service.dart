import 'dart:io';
import 'package:dio/dio.dart';
import '../../core/api_client.dart';
import '../../models/video_model.dart';

class UploadService {
  final Dio _dio = ApiClient.instance.dio;

  Future<void> uploadVideo(
    PendingUpload upload, {
    String? checksum,
    void Function(double progress)? onProgress,
  }) async {
    final file = File(upload.filePath);
    if (!await file.exists()) {
      throw Exception('Video file not found: ${upload.filePath}');
    }
    final fileSize = await file.length();

    // 1. Request presigned upload URL and generate the video record in PENDING state
    final presignedRes = await _dio.post('/videos/presigned-url', data: {
      'vendorId': upload.vendorId,
      'category': upload.category,
      'durationSeconds': upload.durationSeconds,
      'fileSize': fileSize,
      'deviceId': upload.deviceId,
    });

    final videoId = presignedRes.data['videoId'] as String;
    final uploadUrl = presignedRes.data['uploadUrl'] as String;

    // 2. PUT the raw video bytes to S3/Mock storage.
    // We use a new Dio instance to avoid sending our backend Bearer token to AWS S3.
    final uploadDio = Dio();
    await uploadDio.put(
      uploadUrl,
      data: file.openRead(),
      options: Options(
        headers: {
          Headers.contentLengthHeader: fileSize,
          Headers.contentTypeHeader: 'video/mp4',
        },
      ),
      onSendProgress: (sent, total) {
        if (total > 0) onProgress?.call(sent / total);
      },
    );

    // 3. Confirm to the backend that the S3 upload succeeded.
    await _dio.post('/videos/$videoId/confirm', data: {
      'checksum': checksum,
    });
  }
}
