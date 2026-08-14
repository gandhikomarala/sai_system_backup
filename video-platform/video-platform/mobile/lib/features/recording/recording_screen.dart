import 'package:flutter/material.dart';
import 'package:camera/camera.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:uuid/uuid.dart';
import 'recording_controller.dart';
import '../tagging/category_selector.dart';
import '../upload/upload_queue.dart';
import '../../models/video_model.dart';

class RecordingScreen extends StatefulWidget {
  const RecordingScreen({super.key});

  @override
  State<RecordingScreen> createState() => _RecordingScreenState();
}

class _RecordingScreenState extends State<RecordingScreen> {
  final _controller = RecordingController();
  final _uploadQueue = UploadQueue();
  bool _ready = false;
  String _vendorId = 'REPLACE_WITH_REAL_VENDOR_ID';

  @override
  void initState() {
    super.initState();
    _controller.addListener(() => setState(() {}));
    _uploadQueue.addListener(() => setState(() {}));
    _bootstrap();
  }

  Future<void> _bootstrap() async {
    await Permission.camera.request();
    await Permission.microphone.request();
    await Permission.location.request();
    await _uploadQueue.loadFromDisk();
    await _controller.initCamera();
    final prefs = await SharedPreferences.getInstance();
    setState(() {
      _vendorId = prefs.getString('vendor_id') ?? 'REPLACE_WITH_REAL_VENDOR_ID';
      _ready = true;
    });
  }

  Future<void> _onStartStop() async {
    if (_controller.state == RecordingState.recording) {
      final path = await _controller.stopRecording();
      await _handleTaggingAndQueue(path);
    } else {
      await _controller.startRecording();
    }
  }

  Future<void> _handleTaggingAndQueue(String path) async {
    final category = await pickCategory(context);
    if (category == null) return; // recording stays on-device, untagged, until the user retries

    final deviceId = await _deviceId();
    await _uploadQueue.enqueue(PendingUpload(
      id: const Uuid().v4(),
      filePath: path,
      category: category,
      durationSeconds: _controller.elapsedSeconds,
      vendorId: _vendorId,
      deviceId: deviceId,
    ));

    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Recording queued for upload')),
      );
    }
  }

  Future<String> _deviceId() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString('device_id') ?? 'unknown-device';
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (!_ready || _controller.cameraController == null) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }

    final recording = _controller.state == RecordingState.recording;
    final pendingCount = _uploadQueue.items.where((i) => i.status.name != 'done').length;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Record'),
        actions: [
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 12),
            child: Center(child: Text('Queue: $pendingCount')),
          ),
        ],
      ),
      body: Stack(
        children: [
          Positioned.fill(child: CameraPreview(_controller.cameraController!)),
          Positioned(
            top: 16,
            left: 0,
            right: 0,
            child: Center(
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                decoration: BoxDecoration(
                  color: Colors.black54,
                  borderRadius: BorderRadius.circular(20),
                ),
                child: Text(
                  _controller.formattedElapsed,
                  style: const TextStyle(color: Colors.white, fontSize: 20, fontWeight: FontWeight.bold),
                ),
              ),
            ),
          ),
          if (_controller.buzzerFired)
            Positioned(
              top: 70,
              left: 0,
              right: 0,
              child: Center(
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                  color: Colors.orange,
                  child: const Text('30 minutes completed', style: TextStyle(color: Colors.white)),
                ),
              ),
            ),
          Positioned(
            bottom: 32,
            left: 0,
            right: 0,
            child: Center(
              child: FloatingActionButton.large(
                backgroundColor: recording ? Colors.red : Colors.white,
                onPressed: _onStartStop,
                child: Icon(recording ? Icons.stop : Icons.fiber_manual_record, color: Colors.red),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
