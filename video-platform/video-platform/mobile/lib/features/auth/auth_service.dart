import 'package:dio/dio.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../../core/api_client.dart';

class AuthService {
  final Dio _dio = ApiClient.instance.dio;

  Future<String?> requestOtp(String phone) async {
    final res = await _dio.post('/auth/otp/request', data: {'phone': phone});
    // Backend returns devCode only when OTP_DEV_BYPASS=true, for local testing.
    return res.data['devCode'];
  }

  Future<void> verifyOtp(String phone, String code, String deviceId) async {
    final res = await _dio.post('/auth/otp/verify', data: {
      'phone': phone,
      'code': code,
      'deviceId': deviceId,
    });
    await ApiClient.instance.saveSession(
      accessToken: res.data['accessToken'],
      refreshToken: res.data['refreshToken'],
    );

    // Persist vendorId for video uploads metadata
    final user = res.data['user'];
    if (user != null && user['vendorId'] != null) {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString('vendor_id', user['vendorId'] as String);
    }
  }
}
