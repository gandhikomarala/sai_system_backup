import 'package:dio/dio.dart';
import 'package:crypto/crypto.dart';

class BackgroundUploadService {
  final Dio _dio = Dio();

  Future<void> uploadLargeVideo(String filePath, String category) async {
    // 1. Get SHA-256 for duplicate prevention
    final file = File(filePath);
    final hash = sha256.convert(await file.readAsBytes()).toString();

    // 2. Initiate Multipart with Backend
    final initRes = await _api.post(
        '/upload/initiate', data: {'filename': 'video.mp4'});
    final String uploadId = initRes.data['uploadId'];
    final String s3Key = initRes.data['s3Key'];

    // 3. Chunk & Upload
    const int chunkSize = 5 * 1024 * 1024; // 5MB
    final int totalSize = await file.length();
    int partNumber = 1;

    for (int start = 0; start < totalSize; start += chunkSize) {
      int end = (start + chunkSize > totalSize) ? totalSize : start + chunkSize;

      // Get signed URL for this specific part
      final urlRes = await _api.get('/upload/part-url', query: {
        's3Key': s3Key,
        'uploadId': uploadId,
        'partNumber': partNumber
      });

      // Upload chunk directly to S3
      await _dio.put(
        urlRes.data['url'],
        data: file.openRead(start, end),
        options: Options(headers: {Headers.contentLengthHeader: end - start}),
      );
      partNumber++;
    }

    // 4. Finalize
    await _api.post('/upload/complete', data: {'s3Key': s3Key, 'hash': hash});
  }
}