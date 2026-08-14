import 'package:flutter/material.dart';
import 'core/api_client.dart';
import 'features/auth/auth_screen.dart';
import 'features/recording/recording_screen.dart';

void main() {
  runApp(const VideoPlatformApp());
}

class VideoPlatformApp extends StatelessWidget {
  const VideoPlatformApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Video Platform',
      theme: ThemeData(colorSchemeSeed: Colors.indigo, useMaterial3: true),
      home: const _SessionGate(),
    );
  }
}

class _SessionGate extends StatelessWidget {
  const _SessionGate();

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<bool>(
      future: ApiClient.instance.hasSession(),
      builder: (context, snapshot) {
        if (!snapshot.hasData) {
          return const Scaffold(body: Center(child: CircularProgressIndicator()));
        }
        return snapshot.data! ? const RecordingScreen() : const AuthScreen();
      },
    );
  }
}
