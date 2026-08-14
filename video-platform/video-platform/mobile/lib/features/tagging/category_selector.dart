import 'package:flutter/material.dart';
import '../../core/constants.dart';

/// Blocking dialog — a category MUST be picked before the video can be
/// queued for upload. Returns null only if the user backs out entirely,
/// in which case the caller should NOT queue the upload.
Future<String?> pickCategory(BuildContext context) {
  return showDialog<String>(
    context: context,
    barrierDismissible: false,
    builder: (context) => AlertDialog(
      title: const Text('Select environment'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: AppConstants.categories
            .map((c) => ListTile(
                  title: Text(c),
                  onTap: () => Navigator.of(context).pop(c),
                ))
            .toList(),
      ),
    ),
  );
}
