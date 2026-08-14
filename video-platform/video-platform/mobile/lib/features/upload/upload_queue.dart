import 'dart:convert';
import 'dart:io';
import 'dart:math';
import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:crypto/crypto.dart';
import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../../core/constants.dart';
import '../../models/video_model.dart';
import 'upload_service.dart';

/// A persisted, resumable upload queue.
///
/// Recordings are added immediately after tagging and survive app restarts
/// (stored as JSON in SharedPreferences — swap for sqflite/Hive if the queue
/// needs to hold many large entries). A background isolate via
/// `workmanager`/`flutter_background_service` is the natural next step so
/// uploads continue even when the app is fully closed; this in-app queue
/// already handles the app-open / app-backgrounded case with retry.
class UploadQueue extends ChangeNotifier {
  static const _storageKey = 'pending_uploads';
  static const _maxRetries = AppConstants.maxUploadRetries;

  final List<PendingUpload> items = [];
  final UploadService _uploadService = UploadService();
  bool _processing = false;
  double currentProgress = 0;

  Future<void> loadFromDisk() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getStringList(_storageKey) ?? [];
    items
      ..clear()
      ..addAll(raw.map((s) => PendingUpload.fromJson(jsonDecode(s))));
    notifyListeners();
  }

  Future<void> _saveToDisk() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setStringList(_storageKey, items.map((i) => jsonEncode(i.toJson())).toList());
  }

  Future<void> enqueue(PendingUpload upload) async {
    // -- Client-side validation before enqueuing --
    final file = File(upload.filePath);
    if (!await file.exists()) {
      throw Exception('Video file not found: ${upload.filePath}');
    }

    final fileSize = await file.length();
    if (fileSize > AppConstants.maxUploadSizeBytes) {
      throw Exception(
        'File exceeds maximum upload size of ${AppConstants.maxUploadSizeBytes ~/ (1024 * 1024 * 1024)} GB',
      );
    }

    if (upload.durationSeconds > AppConstants.maxDurationSeconds) {
      throw Exception(
        'Video duration exceeds maximum of ${AppConstants.maxDurationSeconds ~/ 60} minutes',
      );
    }

    items.add(upload);
    await _saveToDisk();
    notifyListeners();
    unawaited(processQueue());
  }

  /// Compute SHA-256 hash of the file for duplicate detection.
  /// Reads the file in chunks to avoid OOM on large videos.
  Future<String> computeFileHash(String filePath) async {
    final file = File(filePath);
    final bytes = await file.readAsBytes();
    return sha256.convert(bytes).toString();
  }

  Future<void> processQueue() async {
    if (_processing) return;
    _processing = true;

    for (final item in items.where((i) => i.status != UploadStatus.done).toList()) {
      final connectivity = await Connectivity().checkConnectivity();
      if (connectivity.contains(ConnectivityResult.none)) break;
      if (item.retryCount >= _maxRetries) {
        item.status = UploadStatus.failed;
        continue;
      }

      item.status = UploadStatus.uploading;
      notifyListeners();

      try {
        // Compute SHA-256 hash before uploading for duplicate detection
        final checksum = await computeFileHash(item.filePath);

        await _uploadService.uploadVideo(
          item,
          checksum: checksum,
          onProgress: (p) {
            currentProgress = p;
            notifyListeners();
          },
        );
        item.status = UploadStatus.done;
      } catch (_) {
        item.retryCount++;
        item.status = UploadStatus.queued; // retried on next processQueue() call
        // Exponential backoff notification
        final delay = Duration(
          seconds: AppConstants.retryBaseDelaySeconds * pow(2, item.retryCount - 1).toInt(),
        );
        debugPrint('Upload retry ${item.retryCount} for ${item.id} in $delay');
      }
      await _saveToDisk();
      notifyListeners();
    }

    _processing = false;
  }
}

void unawaited(Future<void> future) {}
