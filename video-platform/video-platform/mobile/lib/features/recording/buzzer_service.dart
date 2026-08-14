import 'package:audioplayers/audioplayers.dart';

/// Plays the 30-minute alert sound. Kept as its own class so the alert
/// mechanism (sound, vibration, both) can change without touching the
/// recording timer logic.
class BuzzerService {
  final AudioPlayer _player = AudioPlayer();

  Future<void> playBuzzer() async {
    await _player.play(AssetSource('sounds/buzzer.mp3'));
  }

  void dispose() {
    _player.dispose();
  }
}
