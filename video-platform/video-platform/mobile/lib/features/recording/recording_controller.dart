import 'dart:async';
import 'package:camera/camera.dart';
import 'package:flutter/foundation.dart';
import '../../core/constants.dart';
import 'buzzer_service.dart';

enum RecordingState { idle, recording, stopped }

/// Owns the camera controller, the elapsed-time ticker, and the 30-minute
/// buzzer trigger. Exposed as a ChangeNotifier so the screen just listens
/// and rebuilds — no camera/timer logic lives in the widget tree.
class RecordingController extends ChangeNotifier {
  CameraController? cameraController;
  final BuzzerService _buzzer = BuzzerService();

  RecordingState state = RecordingState.idle;
  int elapsedSeconds = 0;
  bool buzzerFired = false;
  String? lastVideoPath;

  Timer? _ticker;

  Future<void> initCamera() async {
    final cameras = await availableCameras();
    final back = cameras.firstWhere(
      (c) => c.lensDirection == CameraLensDirection.back,
      orElse: () => cameras.first,
    );

    cameraController = CameraController(
      back,
      ResolutionPreset.veryHigh, // targets 1080p on capable hardware
      enableAudio: true,
    );
    await cameraController!.initialize();
    notifyListeners();
  }

  Future<void> startRecording() async {
    if (cameraController == null || !cameraController!.value.isInitialized) return;
    await cameraController!.startVideoRecording();

    state = RecordingState.recording;
    elapsedSeconds = 0;
    buzzerFired = false;
    notifyListeners();

    _ticker = Timer.periodic(const Duration(seconds: 1), (_) {
      elapsedSeconds++;
      if (!buzzerFired && elapsedSeconds >= AppConstants.recordingBuzzerSeconds) {
        buzzerFired = true;
        _buzzer.playBuzzer();
      }
      notifyListeners();
    });
  }

  /// Returns the local file path of the finished recording.
  Future<String> stopRecording() async {
    _ticker?.cancel();
    final file = await cameraController!.stopVideoRecording();
    state = RecordingState.stopped;
    lastVideoPath = file.path;
    notifyListeners();
    return file.path;
  }

  String get formattedElapsed {
    final m = (elapsedSeconds ~/ 60).toString().padLeft(2, '0');
    final s = (elapsedSeconds % 60).toString().padLeft(2, '0');
    return '$m:$s';
  }

  @override
  void dispose() {
    _ticker?.cancel();
    cameraController?.dispose();
    _buzzer.dispose();
    super.dispose();
  }
}
